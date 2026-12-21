"""Synthetic Tk routes for Telegram features. No accounts, sessions, payments or writes."""
import asyncio
import base64
import gc
import io
import sys
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon import types
from tg_ascii import desktop_cloud as cloud, desktop_mentions as mentions
from tg_ascii.account_profile import AccountProfile
from tg_ascii.backend import Chat, Message
from tg_ascii.desktop_forums import topic_label
from tg_ascii.scrolling import FlowFrame

PEER = -1000000038220


def widgets(parent):
    for child in parent.winfo_children():
        yield child
        yield from widgets(child)


class Worker:
    @staticmethod
    def submit(request, done, failed):
        try:
            result = asyncio.run(request)
        except Exception as error:
            failed(error)
        else:
            done(result)


class NativeTools(unittest.TestCase):
    def setUp(self):
        gc.collect()
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.root.geometry('390x310')
        self.errors = []
        self.root.report_callback_exception = lambda kind, exc, trace: self.errors.append(exc)
        self.addCleanup(self.close)
        client = NS(_self_id=8, get_me=AsyncMock())
        self.backend = NS(client=client, account_profile=AccountProfile(client))
        self.backend.account_profile.remember(types.User(8, premium=True))
        self.chat = Chat(PEER, 'Group', kind='group', entity=types.Channel(
            id=38220, title='Group', photo=types.ChatPhotoEmpty(), date=None, megagroup=True, creator=True))
        self.app = NS(root=self.root, ui_account='a', active=PEER, service=NS(backend=self.backend), busy=False,
                      demo=False, closed=False, closing=False, status=Mock(), dialog=self.dialog, worker=Worker(),
                      chats=[self.chat], preferences=NS(values={}), messages=[], jump_message=Mock(),
                      render_chats=Mock(), _chat_by_id={PEER:self.chat})
        self.panel = AsyncMock()
        module = patch.dict(sys.modules, {'tg_ascii.cloud_panel': NS(panel=self.panel)})
        module.start()
        self.addCleanup(module.stop)
        self.root.update()

    def dialog(self, title, size):
        top = tk.Toplevel(self.root)
        top.geometry('355x560')
        body = ttk.Frame(top)
        body.pack(fill='both', expand=True)
        return top, body

    def close(self):
        for child in list(self.root.winfo_children()):
            if isinstance(child, tk.Toplevel):
                child.destroy()
        for job in self.root.tk.call('after', 'info'):
            self.root.after_cancel(job)
        self.root.destroy()
        self.root.report_callback_exception = None
        self.app = self.panel = self.root = None
        if self.errors:
            raise self.errors[0]

    def click(self, panel, text):
        self.root.update()
        for item in widgets(panel.frame):
            if isinstance(item, ttk.Button) and item.cget('text') == text:
                item.invoke()
                self.root.update()
                return
        self.fail(f'Missing button {text}')

    def test_posts_sidebar_requires_live_plan_even_when_cached_account_was_premium(self):
        app = self.app
        app.chat_list = NS(master=ttk.Frame(self.root))
        app.chat_list.master.pack()
        app._public_posts = ttk.Button(self.root)
        app.search = tk.StringVar(self.root)
        app.service.entries = {'a': dict(premium=True), 'b': dict(premium=True)}
        app.service.services = {'a': NS(backend=self.backend)}

        def visible():
            cloud.refresh_posts_sidebar(app)
            return bool(app._public_posts.winfo_manager())

        self.assertFalse(visible())
        for i in range(24):
            app.search.set('term' + str(i))
            self.assertTrue(visible())
        app._switching_account = True
        self.assertFalse(visible())
        app._switching_account = False
        app.service.current = 'b'
        self.assertFalse(visible())
        app.ui_account = 'b'
        self.assertFalse(visible())
        client = NS(_self_id=9, get_me=AsyncMock())
        other = NS(client=client, account_profile=AccountProfile(client))
        app.service.backend = other
        app.service.services['b'] = NS(backend=other)
        other.account_profile.remember(types.User(9, premium=False))
        self.assertFalse(visible())
        for page in cloud.POST_PAGES:
            self.assertIsNone(cloud.show(app, page))
        other.account_profile.remember(types.User(9, premium=True))
        self.assertTrue(visible())
        other.account_profile.invalidate()
        self.assertFalse(visible())
        self.backend.client.get_me.assert_not_awaited()
        other.client.get_me.assert_not_awaited()
        self.panel.assert_not_awaited()

    def test_public_search_dialog_and_results_follow_plan_without_resubmitting(self):
        app = self.app
        window, frame = self.dialog('Search','')
        app.popups = [window]
        before = ttk.Button(frame, text='Open chat')
        before.pack()
        query = tk.StringVar(window, value='  text  ')
        cloud.posts_dialog_button(app, window, before, query, 4)
        button = frame.pack_slaves()[0]
        self.assertEqual(button.cget('text'), cloud.title('posts'))
        self.panel.return_value = dict(title='Posts', fields=[dict(label='Query', key='query')])
        button.invoke()
        ui = app._cloud_panel
        self.assertEqual(ui.inputs['query'](), 'text')
        app._cloud_return = (ui.scope, ui.account, ui.backend)
        self.backend.account_profile.remember(types.User(8, premium=False))
        cloud.refresh_posts_access(app)
        self.assertTrue(ui.closed)
        self.assertFalse(hasattr(app, '_cloud_return'))
        self.assertEqual(frame.pack_slaves(), [before])
        button.invoke()
        self.backend.account_profile.remember(types.User(8, premium=True))
        cloud.refresh_posts_access(app)
        self.assertEqual(frame.pack_slaves(), [button, before])
        self.assertEqual(query.get(), '  text  ')
        self.assertEqual(self.panel.await_count, 1)

    def test_tools_rejects_late_posts_after_plan_change(self):
        rows = [dict(title='Public', action=dict(page='posts', title='Find'))]
        self.panel.return_value = dict(title='Tools', rows=rows)
        ui = cloud.show(self.app, 'home')
        self.app.worker = Mock()
        ui.invoke(rows[0]['action'])
        job, done, failed = self.app.worker.submit.call_args.args
        self.backend.account_profile.remember(types.User(8, premium=False))
        with self.assertRaises(ValueError):
            asyncio.run(job)
        done(dict(open=dict(peer=19, id=35)))
        self.app.jump_message.assert_not_called()
        self.assertTrue(ui.closed)
        self.assertEqual(self.panel.await_count, 1)

    def test_explicit_free_search_appends_page_and_recovers_position(self):
        search = dict(title='Posts', fields=[dict(label='Query', key='query')], submit=dict(page='lookup', title='Find'))
        first = dict(title='Results', rows=[dict(title=str(i), action=dict(page='open', title='Open post'))
                                            for i in range(25)], more=dict(title='More results', page='lookup', args=dict(offset='p')))
        more = dict(title='Results', rows=[dict(title='26')])
        self.panel.side_effect = [search, first, more, dict(open=dict(peer=19, id=35))]
        panel = cloud.show(self.app, 'posts', prefill='term')
        self.assertEqual(self.panel.await_count, 1)
        self.assertEqual(self.panel.await_args.args, (self.backend, 'posts', 0, None, {}))
        self.assertEqual(panel.inputs['query'](), 'term')
        panel.editors[0].insert('end', '!')
        self.assertEqual(self.panel.await_count, 1)
        self.click(panel, 'Find')
        self.assertEqual(self.panel.await_args.args[-1], dict(query='term!'))
        panel.tree.selection_set('13')
        panel.tree.see('13')
        self.click(panel, 'More results')
        self.assertEqual(self.panel.await_args.args[-1], dict(offset='p'))
        self.assertEqual(len(panel.tree.get_children()), 26)
        self.assertEqual(panel.tree.selection(), ('13',))
        self.click(panel, 'Open post')
        self.assertTrue(panel.closed)
        self.app.jump_message.assert_called_once_with(35, 19)
        again = cloud.show(self.app, 'posts')
        self.root.update()
        self.assertEqual(self.panel.await_count, 4)
        self.assertEqual(again.tree.selection(), ('13',))
        again.back()
        self.assertEqual(again.inputs['query'](), 'term!')

    def test_form_values_only_on_submit_and_confirmation_cannot_replay(self):
        editor = dict(title='Edit rule', fields=[
            dict(key='body', kind='multiline', label='Hello', value='Text'),
            dict(key='send', kind='toggle', label='Enable', value=True),
            dict(key='date', kind='date', label='Start', value='2026-01-02'),
            dict(key='number', kind='number', label='Delay', value='8'),
            dict(key='group', kind='choice', label='People', value='b',
                 options=[dict(title='A', value='a'), dict(title='B', value='b')])],
            buttons=[dict(title='Recipients', page='pick', args=dict(id=14))],
            submit=dict(title='Apply rule', page='save', confirm='Confirm this change?', args=dict(id=12)))
        self.panel.side_effect = [editor, dict(title='Pick people'), dict(done=True, notice='Saved rule')]
        ui = cloud.show(self.app, 'business')
        ui.editors[0].insert('end', '\nTwo')
        self.click(ui, 'Recipients')
        self.assertEqual(self.panel.await_args.args[-1], dict(id=14))
        ui.back()
        with patch.object(cloud.messagebox, 'askyesno', side_effect=[False, True]) as confirm:
            self.click(ui, 'Apply rule')
            self.assertEqual(self.panel.await_count, 2)
            self.click(ui, 'Apply rule')
            self.assertEqual(confirm.call_count, 2)
        self.assertTrue(ui.closed)
        self.assertEqual(self.panel.await_args.args[-1], dict(id=12, body='Text\nTwo', send=True,
                                                              date='2026-01-02', number='8', group='b'))
        self.app.status.set.assert_called_with('Saved rule')
        self.assertEqual(self.panel.await_count, 3)

    def test_topic_month_leap_year_thumbnails_and_actions(self):
        from PIL import Image
        preview = io.BytesIO()
        with Image.new('RGB', (12, 12)) as photo:
            photo.save(preview, format='JPEG')
        thumb = 'data:image/jpeg;base64,' + base64.b64encode(preview.getvalue()).decode()
        day = dict(day=29, title='29 Feb', thumb=thumb, detail='2 photos',
                   action=dict(title='Show day', page='day', args=dict(day=29)))
        self.panel.side_effect = [dict(title='February', month='2024-02', rows=[day]),
                                  dict(title='Photos', rows=[dict(title='First', thumb=thumb)])]
        ui = cloud.show(self.app, 'calendar', PEER, 42)
        self.root.update()
        self.assertTrue(ui.images)
        self.click(ui, '29')
        self.assertEqual(self.panel.await_args.args, (self.backend,'day',PEER,42,dict(day=29)))
        self.assertEqual(ui.heading.cget('text'), 'Photos')
        ui.back()
        self.assertEqual(ui.heading.cget('text'), 'February')

    def test_calendar_follows_visible_month_and_keeps_saved_sources_separate(self):
        from datetime import datetime
        from tg_ascii.shared_media import open_calendar
        from tg_ascii.desktop_saved import SavedBrowser
        self.panel.side_effect = [dict(title='Gallery'), dict(title='First origin'), dict(title='Other origin')]
        gallery = NS(nearest=lambda _: 1)
        open_calendar(self.app, PEER, gallery, [NS(date=datetime(2024, 6, 8)), NS(date=datetime(2024, 4, 4))])
        self.assertEqual(self.panel.await_args.args[-1], {'month':'2024-04'})
        browser = NS(app=self.app, valid=lambda: True, me=8, peer=23)
        SavedBrowser.calendar(browser)
        self.assertEqual(self.panel.await_args.args, (self.backend,'calendar',8,None,{'saved_peer':23}))
        browser.peer = 42
        SavedBrowser.calendar(browser)
        self.assertEqual(self.panel.await_args.args[-1], {'saved_peer':42})

    def test_administration_refresh_does_not_repeat_decision_or_count_duplicates(self):
        request = dict(title='Approve', page='join', confirm='Approve Alice?', refresh=True, args=dict(person=23))
        self.panel.side_effect = [dict(title='Requests', rows=[dict(title='Alice', avatar=23, action=request)]),
                                  dict(done=True), dict(title='Requests', rows=[])]
        ui = cloud.show(self.app, 'admin', PEER)
        with patch.object(cloud.messagebox, 'askyesno', return_value=True):
            self.click(ui, 'Approve')
        self.assertEqual([call.args[1] for call in self.panel.await_args_list], ['admin','join','admin'])
        self.assertEqual(len(ui.stack), 1)
        self.assertFalse(ui.tree)

    def test_story_uses_the_validated_item_without_a_second_fetch(self):
        story = NS(id=15, media=types.MessageMediaPhoto(), caption='Protected story', noforwards=True)
        self.app.call, self.app.media_dialog = Mock(), Mock()
        self.panel.side_effect = [dict(title='My archive', rows=[dict(title='15',
                                   action=dict(page='story', title='View story'))]),
                                  dict(open=dict(peer=8, story=15, own=True, story_info=story))]
        ui = cloud.show(self.app, 'stories')
        self.click(ui, 'View story')
        self.app.call.assert_not_called()
        self.app.media_dialog.assert_called_once()
        self.assertIsNone(self.app.media_dialog.call_args.kwargs['story'])
        self.assertIs(self.app.media_dialog.call_args.kwargs['message'], story)

    def test_confirmed_search_cannot_retry_implicitly(self):
        original = dict(title='Results', buttons=[dict(title='Paid request', page='post_paid',
                        confirm='Confirm?', replace=True, args={'token':'scoped'})])
        self.panel.side_effect = [original, dict(title='Results', buttons=[dict(title='Click',
                                  page='action', refresh=True)]), dict(done=True)]
        ui = cloud.show(self.app, 'posts')
        with patch.object(cloud.messagebox, 'askyesno', side_effect=[False, True]):
            self.click(ui, 'Paid request')
            self.assertEqual(self.panel.await_count, 1)
            self.click(ui, 'Paid request')
        self.click(ui, 'Click')
        self.assertEqual([x.args[1] for x in self.panel.await_args_list], ['posts','post_paid','action'])

    def test_scope_switch_while_waiting_does_not_send_or_paint_a_response(self):
        self.app.worker = Mock()
        ui = cloud.show(self.app, 'shortcuts', PEER, scoped=True)
        ui.invoke(dict(page='save', title='Save'))
        self.app.worker.submit.assert_called_once()
        job, done, failed = self.app.worker.submit.call_args.args
        self.app.active = 25
        with self.assertRaises(ValueError):
            asyncio.run(job)
        self.panel.assert_not_awaited()
        done(dict(open=dict(peer=23, id=7)))
        self.app.jump_message.assert_not_called()
        self.assertFalse(ui.busy)

    def test_selector_by_channel_and_shortcut_only_for_human_chat(self):
        from tg_ascii import send_as
        self.app.media_controls = FlowFrame(self.root)
        self.app.editor = tk.Text(self.root)
        self.app.editor.pack()
        self.app.media_controls.pack(fill='x')
        send_as.choose(self.backend, PEER, 85, 'Test sender')
        cloud.install_composer(self.app)
        self.root.update()
        self.assertIn('Test sender', self.app._sender_button.cget('text'))
        self.assertIn(cloud.title('admin'), [label for label, _ in cloud.entries(self.app)])
        self.assertNotIn(cloud.title('stats'), [label for label, _ in cloud.entries(self.app)])
        self.backend._capability_full = {PEER:NS(can_view_stats=True, stats_dc=2)}
        self.assertIn(cloud.title('stats'), [label for label, _ in cloud.entries(self.app)])
        self.backend._capability_full[PEER].can_view_stats = False
        self.assertNotIn(cloud.title('stats'), [label for label, _ in cloud.entries(self.app)])
        self.app.active = 19
        self.app._chat_by_id[19] = Chat(19, 'Peer', kind='user', entity=types.User(19))
        cloud.sync_sender(self.app)
        self.assertTrue(self.app._sender_button.flow_hidden)
        self.assertTrue(cloud.can_use_shortcuts(self.app, 19))
        with patch.object(cloud, 'show') as open_panel:
            self.app.editor.focus_force()
            self.root.update()
            self.app.editor.event_generate('<KeyPress-slash>')
            self.root.update()
            open_panel.assert_called_once_with(self.app, 'shortcuts', 19, scoped=True)
            self.assertEqual(self.app.editor.get('1.0', 'end-1c'), '')
            self.app.editor.insert('end', 'preserve')
            self.app.editor.event_generate('<KeyPress-slash>')
            self.assertEqual(self.app.editor.get('1.0', 'end-1c'), 'preserve/')
            self.app.editor.delete('1.0', 'end')
            self.app._chat_by_id[19].entity.bot = True
            self.app.editor.event_generate('<KeyPress-slash>')
            self.assertEqual(self.app.editor.get('1.0', 'end-1c'), '/')
            self.assertEqual(open_panel.call_count, 1)
        self.app._chat_by_id[19].entity.bot = True
        self.assertFalse(cloud.can_use_shortcuts(self.app, 19))

    def test_mention_acknowledgment_only_when_visible_and_never_plays_audio(self):
        self.app.messages = [Message(i, 'Peer', str(i), '10', unseen_mention=True) for i in (1, 2, 3)]
        self.app.messages[1].media = NS(document=NS(attributes=[NS(voice=True)]))
        self.app.messages[2].media = NS(document=NS(attributes=[NS(round_message=True)]))
        self.chat.mentions = 3
        nav = mentions.MentionNavigator(self.app, self.root)
        nav.focused = lambda: True
        nav.sync()
        visible = []
        with patch('tg_ascii.mentions.action', AsyncMock(side_effect=[dict(id=1,count=3),
                    dict(id=None,count=2),dict(id=2,count=2,needs_playback=True)])) as request, \
                patch.object(mentions,'visible_message_ids',side_effect=lambda _: visible):
            nav.request('next')
            self.app.jump_message.assert_called_once_with(1, PEER)
            nav.revealed(1)
            nav.check()
            self.assertEqual(request.await_count, 1)
            visible[:] = [1,2,3]
            nav.check()
            self.assertEqual(request.await_args.kwargs['ids'], (1,))
            self.assertEqual(self.chat.mentions, 2)
            nav.request('next')
            nav.revealed(2)
            nav.check()
            self.assertEqual(request.await_count, 3)
            self.assertTrue(self.app.messages[1].unseen_mention)
            self.assertTrue(self.app.messages[2].unseen_mention)
            request.side_effect = [dict(id=None, count=1)]
            nav.focused = lambda: False  # The player has focus.
            lease = NS(account='a', peer=PEER, backend=self.backend, ident=2, message=self.app.messages[1],
                       active=lambda: True)
            self.assertTrue(nav.played(lease))
            self.assertFalse(nav.played(lease))
            self.assertFalse(self.app.messages[1].unseen_mention)
            self.assertTrue(self.app.messages[2].unseen_mention)
            self.assertEqual(request.await_args.kwargs['ids'], (2,))
            self.assertEqual(request.await_count, 4)

    def test_arriving_mentions_survive_an_in_flight_mark_all_in_forum(self):
        self.app.topic_id = 5
        self.app.topic = dict(id=5, mentions=1)
        self.chat.mentions = 4
        old = Message(10, 'A', 'Older', '10', unseen_mention=True)
        new = Message(11, 'B', 'Newer', '11', unseen_mention=True)
        self.app.messages = [old]
        nav = mentions.MentionNavigator(self.app, self.root)
        nav.focused = lambda: True
        nav.sync()

        async def answer(*args, **kwargs):
            self.app.topic['mentions'] += 1
            self.chat.mentions += 1
            self.app.messages.append(new)
            return dict(count=0)

        with patch('tg_ascii.mentions.action', side_effect=answer):
            nav.request('all')
        self.assertTrue(new.unseen_mention)
        self.assertFalse(old.unseen_mention)
        self.assertEqual(self.app.topic['mentions'], 1)
        self.assertEqual(self.chat.mentions, 4)

    def test_mention_badge_in_topic_and_explicit_confirmation(self):
        self.app.topic_id = 5
        self.app.topic = dict(id=5, mentions=2)
        self.chat.mentions = 6
        self.assertIn('@2', topic_label(self.app.topic)[1])
        nav = mentions.MentionNavigator(self.app, self.root)
        nav.focused = lambda: True
        nav.sync()
        with patch('tg_ascii.mentions.action', AsyncMock(return_value=dict(count=0))) as rpc, \
                patch.object(mentions,'popup_menu') as menu, \
                patch.object(mentions.messagebox, 'askyesno', side_effect=[False, True]):
            nav.menu()
            confirm = menu.call_args.args[1][0][1]
            confirm()
            rpc.assert_not_awaited()
            confirm()
            self.assertEqual(rpc.await_args.kwargs['topic_id'], 5)
            self.assertEqual(rpc.await_args.kwargs['action'], 'all')
            self.assertEqual(self.chat.mentions, 4)
            self.assertFalse(self.app.topic['mentions'])


class DirectSendTests(unittest.IsolatedAsyncioTestCase):
    async def test_author_snapshot_preserves_a_new_selection_and_failure_does_not_consume(self):
        from tg_ascii import send_as
        backend = NS()
        send_as.choose(backend, PEER, 12, 'first', once=True)
        async def deliver(backend, peer, who, task):
            return (who, await task)
        with patch.object(send_as, 'deliver', side_effect=deliver):
            captured = cloud.direct_sender(backend, PEER)
            send_as.choose(backend, PEER, 24, 'second', once=True)
            self.assertEqual(await captured(AsyncMock(return_value='text')), (12, 'text'))
            self.assertEqual(send_as.selection(backend, PEER), (24, 'second'))
            with self.assertRaises(TimeoutError):
                await cloud.direct_sender(backend, PEER)(AsyncMock(side_effect=TimeoutError()))
            self.assertEqual(send_as.selection(backend, PEER), (24, 'second'))
            self.assertEqual(await cloud.direct_sender(backend, PEER)(AsyncMock(return_value='ok')), (24, 'ok'))
            self.assertEqual(send_as.selection(backend, PEER), (None, ''))

    async def test_close_before_start_does_not_create_inner_request(self):
        from tg_ascii import send_as
        backend, send = NS(), AsyncMock()
        send_as.choose(backend, PEER, 12, 'first', once=True)
        job = cloud.direct_sender(backend, PEER)(send, PEER, 'text')
        job.close()
        send.assert_not_called()
        self.assertEqual(send_as.selection(backend, PEER), (12, 'first'))


def tearDownModule():
    gc.collect()
