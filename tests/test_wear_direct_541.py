"""Wear OS 5.4.1. Exercise the Toga controller with fake controls and no Android runtime."""
import asyncio
import sys
import threading
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

import tg_ascii_watch.app as wear
from tg_ascii_watch.app import TgAsciiWatch as Watch, tr


class UI:
    """Bind the real controller without constructing an Activity."""
    def __init__(self):
        self.core = NS(locked=False, account='a', stage='ready', connection='online', native_voice={})
        self.active_account, self.stage, self.screen, self.navigation = 'a', 'ready', 'chats', 0
        self.open_peer = self.topic = self.voice = None
        self.look, self.chats, self.messages, self.display_name = {}, [], [], 'Demo'
        self.main_window = NS(content=None)
        self.run, self.toast, self.tasks = Mock(), Mock(), []
        self.loop = NS(create_task=self.tasks.append, call_later=Mock(side_effect=lambda *a: Mock()))
        self.logo_row = lambda: None
        self.saved_position = lambda key: None
        self.colour = lambda value: value
        self._page_key = None
        self.fresh_stories = Watch.fresh_stories
        self.open_notification_chat = Mock()
        self.buttons, self.pages = {}, []
        for method in ('show_note route show_kept_chats got_chats update_chat_list refresh_chat_list chat_list_context '
                       'open_list_chat show_chats open_chat show_chat chat_title set_outbox apply_message_change '
                       'message_text close_chat load_older on_event show_dates edit_message show_contact_card '
                       'start_secret_chat show_secret_info start_voice cancel_voice send_voice draw_voice '
                       'voice_failed back_from_voice open_stories draw_stories open_story react_story '
                       'show_accents show_logos open_news wrap_button update_chat_header').split():
            setattr(self, method, getattr(Watch, method).__get__(self))

    def font_points(self, size):
        return size * self.look.get("scale", 1)

    def button(self, text, action, **kwargs):
        self.buttons[text] = action
        return NS(text=text, action=action, style=NS())

    def text_input(self, **params):
        self.field = NS(**{'value': '', **params})
        return self.field

    def label(self, text, *args, **kwargs):
        return NS(text=text)

    def page(self, *rows, key=None):
        self._page_reused = key is not None and key == self._page_key
        self._page_key = key
        self.pages.append(rows)

    def open(self, **data):
        chat = dict(id=7, kind='group', name='Test', mentions=1, poll_votes=2)
        self.chats = [chat]
        self.open_chat(chat)
        self.buttons.clear()
        done = self.run.call_args.kwargs['done']
        done(dict(chat=chat, messages=[dict(id=20, text='test')], **data))
        self.run.reset_mock()

    def close(self):
        for task in self.tasks:
            task.close()


class ScreenTests(TestCase):
    def setUp(self):
        self.enterContext(patch.object(wear, 'restore_chat_scroll'))
        self.enterContext(patch.object(wear, 'toga', NS(Box=Mock(), ImageView=Mock(), Image=Mock(),
                                                      ScrollContainer=type('Scroll', (), {}))))
        self.app = UI()
        self.addCleanup(self.app.close)

    def test_real_connecting_note_does_not_block_cached_list_and_queued_tap(self):
        app = self.app
        app.stage = app.core.stage = 'loading'
        app.route()
        self.assertEqual(app.screen, 'note')
        app.run.call_args.kwargs['done']([dict(id=7, name='Demo')])
        self.assertEqual(app.screen, 'chats')
        app.buttons['Demo']()
        app.core.stage = 'ready'
        app.on_event(dict(type='stage', account='a', data=dict(stage='ready', account='a')))
        app.run.call_args.kwargs['done']([dict(id=7, name='Updated')])
        self.assertEqual((app.open_peer, app.open_name), (7, 'Updated'))

    def test_other_user_replaces_the_page_before_the_first_network_response(self):
        app = self.app
        app.open()
        app.story_groups, app.chat_draft, app.outbox = [dict(peer=1)], 'A', [dict(text='A')]
        app._picture_page = app._senders = object()
        app.core.account = 'b'
        before = len(app.pages)
        app.on_event(dict(type='stage', account='b', data=dict(stage='ready', account='b')))
        self.assertEqual(len(app.pages), before + 1)
        self.assertEqual(app.screen, 'note')
        self.assertFalse(any((app.chats, app.outbox, app.story_groups, app.chat_draft, app._picture_page)))
        app.on_event(dict(type='chat', account='b', data=dict(id=14, name='B')))
        self.assertEqual([x['id'] for x in app.chats], [14])

    def test_list_page_is_local_bounded_and_survives_back_and_shrink(self):
        app = self.app
        app.chats = [dict(id=i, name=f'D{i}') for i in range(83)]
        app.show_chats()
        self.assertIn(tr('Next'), app.buttons)
        first = app.buttons[tr('Next')]
        first()
        self.assertEqual(len(app._list_widgets[1]), 40)
        self.assertEqual(app._list_widgets[2][0][0], 40)
        first()
        self.assertEqual(app._list_widgets[2][0][0], 40)
        app.buttons[tr('Next')]()
        self.assertEqual(len(app._list_widgets[1]), 3)
        app.run.assert_not_called()
        app.buttons['D82']()
        self.assertEqual(app.open_peer, 82)
        app.close_chat()
        self.assertEqual(app._list_widgets[2][-1][0], 82)
        app.update_chat_list(app.chats[:40])
        self.assertEqual(app._list_widgets[2][0][0], 0)

    def test_recording_is_a_subpage_not_a_new_chat_visit(self):
        app = self.app
        app.open()
        app.start_voice()
        app.cancel_voice()
        self.assertTrue(app._compact.current())
        self.assertTrue(app._polls.current())

    def test_open_response_cannot_close_a_contact_card(self):
        app = self.app
        app.open_chat(dict(id=7, name='Test', kind='user'))
        done = app.run.call_args.kwargs['done']
        app.show_contact_card()
        done(dict(messages=[dict(id=2)]))
        self.assertEqual(app.screen, 'contact_card')
        self.assertTrue(app.chat_ready)

    def test_open_timer_cancelled_on_leave_and_history(self):
        app = self.app
        self.handles = []
        app.loop.call_later.side_effect = lambda *a: self.handles.append(Mock()) or self.handles[-1]
        for action in ('history', 'close'):
            app.open_chat(dict(id=7, name='Test', kind='group'))
            timer = app.loop.call_later.call_args.args[1]
            if action == 'history':
                app.on_event(dict(type='history', data=dict(peer=7, messages=[])))
            else:
                app.close_chat()
            timer()
            self.assertFalse(app.chat_error)
            self.assertTrue(self.handles[-1].cancel.called)

    def test_older_details_response_cannot_replace_the_new_selection(self):
        app = self.app
        app.open()
        app.messages = [dict(id=i, text=f'm{i}', out=True) for i in (1, 2)]
        app.show_dates(app.messages[0])
        old = app.run.call_args.kwargs['done']
        app.show_dates(app.messages[1])
        old(dict(read='12:30'))
        self.assertEqual(app.pages[-1][-1].text, 'm2')

    def test_header_supersedes_cached_permissions_and_keeps_draft(self):
        app = self.app
        app.open_chat(dict(id=7, name='Room', kind='channel'))
        done = app.run.call_args.kwargs['done']
        event = dict(type='header', account='a', data=dict(peer=7, can_send=False))
        app.on_event(event)
        done(dict(messages=[dict(id=7)], can_send=True))
        self.assertNotIn(tr('Enviar'), app.buttons)
        self.assertNotIn('🎤 ' + tr('Voice message'), app.buttons)
        app.on_event(dict(type='header', data=dict(peer=7, can_send=True)))
        app.field.value = 'draft'
        app.field.on_change(app.field)
        stale = app.buttons[tr('Enviar')]
        app.buttons.clear()
        app.run.reset_mock()
        app.on_event(event)
        stale()
        app.run.assert_not_called()
        self.assertEqual(app.chat_draft, 'draft')
        self.assertNotIn(tr('Enviar'), app.buttons)

    def test_read_only_open_has_no_voice_or_quick_reply(self):
        self.app.open(can_send=False)
        self.assertNotIn('👍', self.app.buttons)
        self.assertNotIn('🎤 ' + tr('Voice message'), self.app.buttons)

    def test_direct_quick_reply_does_not_discard_an_unseen_cloud_draft(self):
        self.app.open(draft=dict(text='test', files=['sample']))
        self.app.buttons['👍']()
        self.assertTrue(self.app.run.call_args.kwargs.get('preserve_draft'))

    def test_direct_overflow_keeps_the_field_and_does_not_enqueue(self):
        app = self.app
        app.open()
        app.field.value = 'X' * 4097
        app.buttons[tr('Enviar')]()
        app.run.assert_not_called()
        self.assertEqual(len(app.field.value), 4097)
        app.field.value = 'X' * 4096
        app.buttons[tr('Enviar')]()
        self.assertEqual(len(app.run.call_args.kwargs['text']), 4096)

    def test_outbox_event_beats_stale_snapshot_and_retains_sender(self):
        app = self.app
        app.open_chat(dict(id=7, name='Test', kind='group'))
        done = app.run.call_args.kwargs['done']
        item = dict(key='pending', text='test', sender_name='Channel')
        app.on_event(dict(type='outbox', data=dict(peer=7, items=[item])))
        done(dict(outbox=dict(items=[])))
        self.assertEqual([row.get('sender_name') for row in app.outbox], ['Channel'])

    def story(self):
        app = self.app
        app._stories_owner = 'a'
        app.story_groups = [dict(own=False, name='Test', peer=7, kind='user', read_max=1,
                                 stories=[dict(id=1, caption='Test', kind='photo', reaction=None)])]
        app.open_story(0)
        return app

    def test_story_reply_deduplicates_and_preserves_a_new_edit(self):
        app = self.story()
        app.field.value = 'One'
        app.field.on_confirm()
        app.buttons[tr('Enviar')]()
        app.field.value = 'Two'
        app.run.call_args.kwargs['done'](dict(ok=True))
        self.assertEqual((app.run.call_count, app.field.value), (1, 'Two'))

    def test_story_reply_does_not_let_the_bridge_truncate_text(self):
        app = self.story()
        app.field.value = 'Y' * 4097
        app.field.on_confirm()
        app.run.assert_not_called()
        self.assertEqual(len(app.field.value), 4097)

    def test_back_gesture_returns_from_editor_bot_and_news_settings(self):
        app = self.app
        app.show_chat, app.refresh_news = Mock(), Mock()
        app.loop.call_soon = lambda fn: fn()
        activity = Mock()
        dispatcher = NS(PRIORITY_DEFAULT=0)
        modules = {'android.os': NS(Build=NS(VERSION=NS(SDK_INT=35))), 'java': NS(dynamic_proxy=lambda base: object, jclass=Mock()),
                   'android.window': NS(OnBackInvokedCallback=object, OnBackInvokedDispatcher=dispatcher)}
        with patch.dict(sys.modules, modules):
            Watch.install_back(app, activity)
            for screen in ('edit_message', 'bot_link', 'news_settings'):
                app.screen = screen
                app._back.onBackInvoked()
        activity.moveTaskToBack.assert_not_called()
        self.assertEqual(app.show_chat.call_count, 2)
        app.refresh_news.assert_called_once()

    def test_round_caption_and_joined_emoji(self):
        with patch.dict(wear.SCREEN, width=160, font_scale=1.5):
            caption = 'abcdefghijklmnopqrstuvwx  [1234]'
            widget = Mock()
            self.app.wrap_button(widget, caption, 11)
            native = widget._impl.native
            lines = native.setText.call_args.args[0].splitlines()
            self.assertGreaterEqual(native.setMaxLines.call_args.args[0], len(lines))
            self.assertEqual(wear.round_wrap('👩🏽‍🚀', 48), '👩🏽‍🚀')

    def test_previous_predraw_is_detached_even_if_android_never_draws_the_old_page(self):
        observer, page = Mock(), Mock()
        page._impl.native.getViewTreeObserver.return_value = observer
        observer.isAlive.return_value = True
        first, second = Mock(), Mock()
        with patch.dict(sys.modules, {'java': NS(dynamic_proxy=lambda base: object, jclass=Mock())}):
            wear.after_layout(self.app, page, first)
            old = observer.addOnPreDrawListener.call_args.args[0]
            wear.after_layout(self.app, page, second)
            new = observer.addOnPreDrawListener.call_args.args[0]
            old.onPreDraw()
            new.onPreDraw()
        first.assert_not_called()
        second.assert_called_once()


    def test_story_reaction_preserves_reply_and_does_not_reload_thumbnail(self):
        app = self.story()
        app.field.value = 'draft'
        app.buttons['👍']()
        app.run.call_args.kwargs['done'](dict(reaction='👍'))
        self.assertEqual((app.field.value, len(app.tasks)), ('draft', 1))
        self.assertIn(tr('Remove reaction'), app.buttons)

    def test_first_list_event_beats_stale_snapshot(self):
        app = self.app
        app.screen = 'note'
        app.route()
        done = app.run.call_args.kwargs['done']
        app.on_event(dict(type='chats', account='a', data=[dict(id=1, name='new')]))
        done([dict(id=1, name='old')])
        self.assertEqual(app._list_widgets[2][0][1], 'new')

    def test_first_list_failure_can_retry_without_reconnecting_account(self):
        app = self.app
        app.screen = 'note'
        app.route()
        failed = app.run.call_args.kwargs.get('failed')
        self.assertIsNotNone(failed)
        failed('offline')
        app.buttons[tr('Reintentar')]()
        self.assertEqual(app.run.call_args.args, ('chats',))
        app.run.call_args.kwargs['done']([dict(id=1, name='online')])
        self.assertEqual(app.screen, 'chats')

    def test_rolling_window_allows_older_again_and_evicts_translations(self):
        app = self.app
        app.open()
        app.messages = [dict(id=i) for i in range(1, wear.KEEP + 1)]
        app.translations = {'1': 'evict', '2': 'keep'}
        app.no_older = True
        app.show_chat = Mock()
        app.on_event(dict(type='message', data=dict(peer=7, message=dict(id=wear.KEEP + 1))))
        self.assertFalse(app.no_older)
        self.assertEqual(app.translations, {'2': 'keep'})

    def test_quick_rows_retain_touch_targets_on_tiny_watches(self):
        with patch.dict(wear.SCREEN, width=144, font_scale=1.8):
            self.app.open()
            rows = [c.kwargs['children'] for c in wear.toga.Box.call_args_list
                    if c.kwargs['children'] and getattr(c.kwargs['children'][0], 'text', None) in wear.QUICK]
            self.assertEqual([len(x) for x in rows], [1] * 5)

    def test_android_label_limits_group_width_and_keeps_joined_emoji(self):
        widget = Mock()
        widget._impl.native.getResources().getDisplayMetrics.return_value.density = 2
        wear.toga.Label = Mock(return_value=widget)
        self.app.text_style, self.app.system_family = Mock(), lambda view, bold: view
        with patch.dict(wear.SCREEN, width=160, font_scale=1.5):
            text = '👩🏽‍🚀' * 3
            Watch.label(self.app, text, 36, inset_dp=32)
            widget._impl.native.setMaxWidth.assert_called_once_with(128)
            self.assertEqual(wear.toga.Label.call_args.args[0], text)


class InFlightTests(IsolatedAsyncioTestCase):
    async def test_cancel_during_stop_discards_only_that_file_and_never_queues_audio(self):
        app = UI()
        app.screen, app.open_peer = 'voice', 7
        app.voice = dict(recording=True, peer=7, account='a', topic=None)
        app.show_chat = Mock()
        calls = []

        async def call(method, **params):
            calls.append((method, params))
            if method == 'voice_stop':
                app.cancel_voice()
                return dict(key='fake.ogg', duration=1, preview='fake.ogg')

        app.call = call
        app.send_voice()
        await app.tasks.pop()
        self.assertEqual([m for m, _ in calls], ['voice_stop', 'discard_files'])
        self.assertEqual(calls[-1][1]['keys'], ['fake.ogg'])

    async def test_late_stories_list_and_error_do_not_cover_chats(self):
        for offline in (False, True):
            with self.subTest(offline=offline):
                app = UI()
                async def call(*args, **kwargs):
                    app.buttons['< ' + tr('Chats')]()
                    if offline:
                        raise ConnectionError('offline')
                    return dict(account='a', groups=[])
                app.call = call
                app.open_stories()
                await app.tasks.pop()
                self.assertEqual((app.screen, len(app.pages)), ('chats', 2))

    async def test_core_switch_between_queue_and_dispatch_blocks_edit(self):
        app = UI()
        app.core.loop = asyncio.get_running_loop()
        app.core.call = AsyncMock()
        app.core.account = 'b'
        with self.assertRaises(PermissionError):
            await Watch.call(app, 'edit', peer=7, id=1, text='test')
        app.core.call.assert_not_awaited()

    async def test_error_for_a_previous_account_is_not_toasted(self):
        app = UI()
        async def fail(*args, **kwargs):
            app.active_account = 'b'
            raise ValueError('old')
        app.call = fail
        Watch.run(app, 'chats', failed=app.toast)
        await app.tasks.pop()
        app.toast.assert_not_called()

    async def test_core_switch_during_pagination_drops_rows_before_stage_event(self):
        app = UI()
        app.screen, app.open_peer, app.loading_older = 'chat', 7, False
        app.messages = [dict(id=11)]
        app.show_chat = Mock()
        async def call(*args, **kwargs):
            app.core.account = 'b'
            return [dict(id=10, text='A')]
        app.call = call
        app.load_older()
        await app.tasks.pop()
        self.assertEqual(app.messages, [dict(id=11)])

    async def test_page_sorted_unique_and_strictly_older(self):
        app = UI()
        app.screen, app.open_peer, app.loading_older = 'chat', 7, False
        app.messages, app.show_chat = [dict(id=11)], Mock()
        app.call = AsyncMock(return_value=[dict(id=i) for i in [9, 8, 8, 14, 11, 0]])
        app.load_older()
        await app.tasks.pop()
        self.assertEqual([row['id'] for row in app.messages], [8, 9, 11])

    def avatars(self):
        app = UI()
        app.screen, app.open_peer = 'chat', 7
        app.core.loop, app.core.root = asyncio.get_running_loop(), Path('.')
        app._chat_pictures = {}
        app._senders = app._picture_page = NS(loading=set(), retry={}, images={}, initials={}, scope=('a', 7, 0))
        app.load_sender = Watch.load_sender.__get__(app)
        return app

    async def test_120_senders_exit_with_only_four_core_requests(self):
        app = self.avatars()
        started, release = asyncio.Event(), asyncio.Event()
        async def avatar(uid):
            if app.core.avatar_file.await_count >= 4:
                started.set()
            await release.wait()
            return None
        app.core.avatar_file = AsyncMock(side_effect=avatar)
        app._chat_pictures = {i: (None, []) for i in range(120)}
        tasks = [asyncio.create_task(app.load_sender(i, 'a', 7, app._senders)) for i in range(120)]
        try:
            await asyncio.wait_for(started.wait(), 2)
            app.screen = 'chats'
        finally:
            release.set()
            await asyncio.gather(*tasks)
        self.assertEqual(app.core.avatar_file.await_count, 4)
        self.assertFalse(app._senders.loading)

    async def test_cold_placeholders_off_main_once_per_uid_and_retry_reuses_them(self):
        app = self.avatars()
        app.core.avatar_file = AsyncMock(return_value=None)
        threads = []
        def generate(*args, **kwargs):
            threads.append(threading.get_ident())
            return 'test.png'
        with patch('tg_ascii.default_avatar.path', side_effect=generate), \
             patch('toga.Image', side_effect=lambda path: object()) as decode, \
             patch('toga.ImageView', side_effect=lambda image, **kwargs: NS(image=image)):
            for step in range(10):
                app._chat_pictures = {}
                for index in range(120):
                    Watch.sender_picture(app, dict(sender_id=index % 3), app._chat_pictures)
                await asyncio.gather(*(app.load_sender(uid, 'a', 7, app._senders) for uid in range(3)))
            self.assertEqual((len(threads), decode.call_count, app.core.avatar_file.await_count), (3, 3, 3))
            self.assertNotIn(threading.get_ident(), threads)
            self.assertTrue(all(v.image for _, views in app._chat_pictures.values() for v in views))

    async def test_hidden_sender_is_deferred_then_resumed(self):
        app = self.avatars()
        app._hidden = True
        app._chat_pictures = {2: (None, [])}
        app.core.avatar_file = AsyncMock(return_value=None)
        await app.load_sender(2, 'a', 7, app._senders)
        app.core.avatar_file.assert_not_awaited()
        Watch.resume_display(app)
        await asyncio.gather(*app.tasks)
        app.core.avatar_file.assert_awaited_once_with(2)

    async def test_close_cancels_the_earlier_page_in_flight(self):
        app = UI()
        app.screen, app.open_peer, app.loading_older = 'chat', 7, False
        app.messages, app.show_chat = [dict(id=11)], Mock()
        app.loop = asyncio.get_running_loop()
        started, stopped, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

        async def call(*args, **kwargs):
            started.set()
            try:
                await release.wait()
                return []
            finally:
                stopped.set()

        app.call = call
        app.load_older()
        await asyncio.wait_for(started.wait(), 1)
        try:
            app.close_chat()
            await asyncio.sleep(0)
            self.assertTrue(stopped.is_set())
        finally:
            release.set()
            await asyncio.sleep(0)

    async def test_unreadable_thumbnail_does_not_hide_news_or_back(self):
        app = UI()
        app.news_visit, app.news_section = 'test', 'added'
        app.draw_news = Mock()
        app.news_button, app.news_label = app.button, app.label
        app.call = AsyncMock(return_value=dict(status='ok', text='test', image='AAAA'))
        with patch('toga.Image', side_effect=ValueError('bad data')):
            Watch.load_news(app, 0, dict(channel='Channel', peer=3, id=1))
            try:
                await app.tasks.pop()
            except ValueError:
                self.fail('Bad image data escaped the News task')
        self.assertIn('test', [row.text for row in app.pages[-1]])
        self.assertIn(tr('Abrir canal'), app.buttons)

    async def test_unavailable_network_does_not_hold_the_initials_queue(self):
        app = self.avatars()
        release, ready = asyncio.Event(), asyncio.Event()
        async def lookup(uid):
            await release.wait()
            return None
        app.core.avatar_file = AsyncMock(side_effect=lookup)
        def decode(path):
            if path == 'image8':
                ready.set()
            return object()
        with patch('tg_ascii.default_avatar.path', side_effect=lambda root, uid, *a, **k: f'image{uid}'), \
             patch('toga.Image', side_effect=decode), \
             patch('toga.ImageView', side_effect=lambda image, **kwargs: NS(image=image)):
            for uid in range(1, 9):
                Watch.sender_picture(app, dict(sender_id=uid), app._chat_pictures)
            tasks = [asyncio.create_task(app.load_sender(i, 'a', 7, app._senders)) for i in range(1, 9)]
            try:
                await asyncio.wait_for(ready.wait(), 2)
                await asyncio.sleep(0)
                self.assertTrue(all(v.image for _, views in app._chat_pictures.values() for v in views))
                self.assertLessEqual(app.core.avatar_file.await_count, 4)
            finally:
                release.set()
                await asyncio.gather(*tasks)

    async def test_controller_to_core_preserves_the_unseen_direct_draft(self):
        from tempfile import TemporaryDirectory
        from tg_ascii_mobile.core import Core
        app = UI()
        with patch.object(wear, 'restore_chat_scroll'), patch.object(
                wear, 'toga', NS(Box=Mock(), ScrollContainer=type('Scroll', (), {}))):
            app.open(draft=dict(text='test', files=['sample']))
            app.buttons['👍']()
            core = Core(Path(self.enterContext(TemporaryDirectory())), 'Wear OS')
            self.addCleanup(core.loop.close)
            core.accounts = NS(current='a', services={'a': NS(backend=NS())})
            core.stage, core.outbox, core.set_draft = 'ready', Mock(), Mock()
            method, = app.run.call_args.args
            params = {k: v for k, v in app.run.call_args.kwargs.items() if k != 'failed'}
            await core.call(method, params)
            core.outbox.add.assert_called_once()
            core.set_draft.assert_not_called()
