"""Saved Messages 2.0. All peers, messages, profiles and responses are local."""
import asyncio
import os
from pathlib import Path
import tempfile
import time
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii import desktop_saved as saved, saved_dialogs as api
from tg_ascii.backend import Message
from tg_ascii.desktop_saved_tags import TagEditor, catalogue

ME = 120
PEER = -1001234567099


def account(root, user=ME):
    return NS(backend=NS(account_profile=NS(user_id=user, premium=True)), root=Path(root))


def source(ident, pinned=False):
    return dict(id=ident, name='Desk', preview='Forwarded', pinned=pinned,
                self=ident == ME, anonymous=ident == 2666000, date=1000000000)


def row(ident):
    return dict(message=Message(ident, 'Desk', 'Receipt', '13:10'), saved_tags=['❤'], legacy_reactions=False)


class SavedStateTests(unittest.TestCase):
    def test_order_only_contains_pins(self):
        rows = [source(ME, True), source(PEER, True), source(88)]
        self.assertEqual(saved.move_pinned(rows, PEER, -1), [PEER, ME])
        self.assertIsNone(saved.move_pinned(rows, ME, -1))
        self.assertIsNone(saved.move_pinned(rows, PEER, 1))
        self.assertIsNone(saved.move_pinned(rows, 88, -1))
        self.assertEqual([r['id'] for r in rows], [ME, PEER, 88])

    def test_default_scoped_to_account_not_active_slot(self):
        with tempfile.TemporaryDirectory() as root:
            app = NS(service=account(root), active=ME, ui_account=1)
            self.assertFalse(saved.view_preference(app))
            callback = saved.menu_entries(app)[0][1]
            self.assertTrue(saved.view_preference(app, True))
            first = app.service
            app.service = account(root, 9)
            app.active = 9
            self.assertFalse(saved.view_preference(app))
            saved.view_preference(app, True)
            callback()
            self.assertTrue(saved.view_preference(app))
            saved.view_preference(app, False)
            app.service = first
            self.assertTrue(saved.view_preference(app))
            self.assertFalse(saved.menu_entries(app))

    def test_catalogue_and_private_sources(self):
        data = dict(tags=[dict(value='❤', count=2, title='Work')], defaults=['❤', '⭐'])
        self.assertEqual(list(catalogue(data, ['500'], True)), ['❤', '500', '⭐'])
        self.assertEqual(list(catalogue(data, ['500'], False)), ['❤', '500'])
        self.assertNotEqual(saved.source_title(source(ME)), 'Desk')
        self.assertNotEqual(saved.source_title(source(2666000)), 'Desk')


class SavedWindowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, {'TG_ASCII_DATA_DIR': directory.name})
        env.start()
        self.addCleanup(env.stop)
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.addCleanup(self.close)
        self.root.geometry('510x530')
        self.errors = []
        self.root.report_callback_exception = lambda cls, exc, tb: self.errors.append(exc)
        self.app = NS(root=self.root, ui_account=1, active=ME, service=account(directory.name),
                      title=tk.StringVar(master=self.root), worker=NS(submit=self.submit),
                      busy=False, text_display=lambda text, *_: text, jump_message=Mock(), messages=[],
                      show_contact_profile=Mock(), dialog=self.dialog, show_error=self.errors.append,
                      emoji_art=Mock(), request_message_render=Mock(), field=self.field, demo=False)
        chat = self.app.chat_conversation = ttk.Frame(self.root)
        chat.pack(fill='both', expand=True)
        self.app.header_details = ttk.Label(chat, text='Saved Messages')
        self.app.header_details.pack(fill='x')
        self.editor = ttk.Entry(chat)
        self.editor.pack(side='bottom', fill='x')
        self.editor.insert(0, 'Draft')
        self.update()
        for name, result in dict(
            saved_dialogs=dict(dialogs=[source(ME, True), source(PEER, True), source(88)], next='page2', me=ME),
            saved_history=dict(messages=[row(22), row(19)], next=19, me=ME),
            saved_pin=True, saved_order=True, saved_tag_title=True, saved_tag=dict(saved_tags=['❤', '⭐']),
            saved_message_tags=dict(saved_tags=['❤'], legacy_reactions=False),
            saved_tags=dict(tags=[dict(value='❤', title='Work', count=3), dict(value='700', title='Art', count=2)],
                            defaults=['⭐'], premium=True)).items():
            mock = AsyncMock(return_value=result)
            p = patch.object(api, name, mock)
            p.start()
            self.addCleanup(p.stop)

    def close(self):
        try:
            self.root.destroy()
        except tk.TclError as exc:
            if "can't delete Tcl command" not in str(exc):
                raise
            self.root.tk.call('destroy', '.')
        if self.errors:
            raise self.errors[0]

    def update(self, seconds=0):
        end = time.monotonic() + seconds
        while True:
            self.root.update()
            if time.monotonic() >= end:
                return
            time.sleep(.015)

    @staticmethod
    def submit(operation, done, failed):
        try:
            result = asyncio.run(operation)
        except Exception as exc:
            failed(exc)
        else:
            done(result)

    def dialog(self, text, size):
        window = tk.Toplevel(self.root)
        window.geometry(size)
        frame = ttk.Frame(window)
        frame.pack(fill='both', expand=True)
        return window, frame

    @staticmethod
    def field(parent, *args, **kwargs):
        value = tk.StringVar(master=parent)
        value.entry = ttk.Entry(parent, textvariable=value)
        value.entry.pack(fill='x')
        return value

    def browser(self):
        saved.sync_browser(self.app)
        saved.title_clicked(self.app)
        self.update()
        b = saved.active_browser(self.app)
        self.assertIsNotNone(b)
        self.assertEqual(b.tree.get_children(), (str(ME), str(PEER), '88'))
        return b

    def test_toggle_preference_header_and_draft(self):
        b = self.browser()
        self.assertGreaterEqual(b.frame.winfo_y(), self.app.header_details.winfo_height())
        self.assertFalse(saved.view_preference(self.app))
        saved.title_clicked(self.app)
        saved.sync_browser(self.app)
        self.assertIsNone(saved.active_browser(self.app))
        saved.menu_entries(self.app)[1][1]()
        self.update()
        self.assertTrue(saved.view_preference(self.app))
        saved.title_clicked(self.app)
        saved.sync_browser(self.app)
        self.assertIsNone(saved.active_browser(self.app))
        self.app.active = PEER
        saved.sync_browser(self.app)
        saved.title_clicked(self.app)
        self.app.show_contact_profile.assert_called_once()
        self.app.active = ME
        saved.sync_browser(self.app)
        self.update()
        self.assertIsNotNone(saved.active_browser(self.app))
        saved.sync_browser(self.app, reveal=True)
        self.assertIsNone(saved.active_browser(self.app))
        self.assertEqual(self.editor.get(), 'Draft')
        self.assertFalse(self.app._saved_views)

    def test_query_and_status_released_before_background_gc(self):
        browser = self.browser()
        variables = browser.query, browser.status
        browser.destroy()
        for variable in variables:
            self.assertIsNone(variable._tk)
            self.assertFalse(self.root.getboolean(self.root.tk.call('info', 'exists', str(variable))))

    def test_pin_order_and_source_paging(self):
        b = self.browser()
        backend = self.app.service.backend
        b.tree.selection_set(str(PEER))
        b.move(-1)
        api.saved_order.assert_awaited_once_with(backend, [PEER, ME])
        b.pin(b.rows[1])
        api.saved_pin.assert_awaited_once_with(backend, PEER, False)
        api.saved_dialogs.return_value = dict(dialogs=[source(88), source(99)], next='', me=ME)
        b.load(more=True)
        api.saved_dialogs.assert_awaited_with(backend, 'page2')
        self.assertEqual(len(b.rows), 4)
        b.tree.selection_set(str(PEER))
        b.open()
        api.saved_history.assert_awaited_with(backend, PEER, 0, '', [])
        api.saved_history.return_value = dict(messages=[row(19), row(18)], next=0, me=ME)
        b.load(more=True)
        api.saved_history.assert_awaited_with(backend, PEER, 19, '', [])
        self.assertEqual(b.tree.get_children(), ('22', '19', '18'))
        b.back()
        self.assertEqual(b.tree.selection(), (str(PEER),))
        self.assertEqual(len(b.rows), 4)
        b.open()
        b.tree.selection_set('18')
        b.open()
        self.app.jump_message.assert_called_once_with(18, ME)
        self.assertIsNone(saved.active_browser(self.app))

    def test_search_tags_and_stale_reply(self):
        b = self.browser()
        b.query.set('first')
        b.query.set('last')
        b.start_search()
        api.saved_history.assert_awaited_once_with(self.app.service.backend, None, 0, 'last', [])
        t = TagEditor(self.app, browser=b)
        self.update()
        t.choose('❤')
        t.choose('700')
        t.apply()
        self.assertEqual(b.filters, ['❤', '700'])
        api.saved_history.assert_awaited_with(self.app.service.backend, None, 0, 'last', ['❤', '700'])
        self.assertIn('Work', b.tree.item('22', 'text'))
        b.back()
        self.assertTrue(b.is_dialogs())
        delayed = []
        self.app.worker.submit = lambda coro, done, fail: delayed.append((asyncio.run(coro), done))
        b.query.set('first')
        b.start_search()
        b.query.set('second')
        b.start_search()
        result, done = delayed.pop()
        done(dict(result, messages=[row(12)]))
        result, done = delayed.pop()
        done(result)
        self.assertEqual(b.tree.get_children(), ('12',))
        self.app.service = account(self.app.service.root, 77)
        self.app.active = 77
        saved.sync_browser(self.app)
        self.assertFalse(b.valid())
        self.assertFalse(b.frame.winfo_exists())

    def test_editor_legacy_and_premium_changes(self):
        b = self.browser()
        b.tree.selection_set(str(PEER))
        b.open()
        t = TagEditor(self.app, message=b.rows[0]['message'], browser=b, initial=b.rows[0])
        self.update()
        self.assertEqual(t.selected, ['❤'])
        t.choose('⭐')
        api.saved_tag.assert_awaited_once_with(self.app.service.backend, 22, '⭐', True)
        self.assertEqual(b.rows[0]['saved_tags'], ['❤', '⭐'])
        t.tree.selection_set('❤')
        with patch('tg_ascii.desktop_saved_tags.simpledialog.askstring', side_effect=['x' * 13, 'Music']):
            t.rename_selected()
            api.saved_tag_title.assert_not_awaited()
            t.rename_selected()
            api.saved_tag_title.assert_awaited_once_with(self.app.service.backend, '❤', 'Music')
        t.window.destroy()
        api.saved_message_tags.return_value = dict(saved_tags=[], legacy_reactions=True)
        t = TagEditor(self.app, message=b.rows[0]['message'])
        self.assertFalse(t.loaded)
        t.choose('⭐')
        self.assertEqual(api.saved_tag.await_count, 1)
        self.app.service.backend.account_profile.premium = False
        saved.changed(self.app, 1, 'premium', False)
        self.update(.6)
        self.assertFalse(t.window.winfo_exists())
        self.assertFalse(b.tags_button.winfo_manager())

    def test_profile_tab_lazy_invalidation_and_filter_scope(self):
        self.app.active = PEER
        window, frame = self.dialog('Profile', '440x380')
        b = saved.SavedBrowser(self.app, frame, peer=PEER, window=window)
        self.update()
        api.saved_history.assert_awaited_once_with(self.app.service.backend, PEER, 0, '', [])
        api.saved_dialogs.assert_not_called()
        for _ in range(10):
            saved.changed(self.app, 1, 'saved_changed', None)
            saved.changed(self.app, 2, 'saved_changed', None)
        self.update(.6)
        self.assertEqual(api.saved_history.await_count, 2)
        b.frame.pack_forget()
        self.update()
        saved.changed(self.app, 1, 'message', (PEER, None))
        self.assertFalse(b.dirty)
        saved.changed(self.app, 1, 'message', (ME, None))
        self.assertTrue(b.dirty)
        self.assertIsNone(b.change_job)
        b.frame.pack(fill='both', expand=True)
        self.update()
        self.assertEqual(api.saved_history.await_count, 3)
        api.saved_tags.assert_awaited_once_with(self.app.service.backend)
        api.saved_tags.reset_mock()
        b.tag_filter()
        api.saved_tags.assert_awaited_once_with(self.app.service.backend, PEER)
        self.app._saved_views[-1].window.destroy()
        b.tree.selection_set('22')
        b.open()
        self.app.jump_message.assert_called_once_with(22, ME)
        self.assertFalse(window.winfo_exists())
        self.assertFalse(self.app._saved_views)

    def test_timeline_titles_only_for_tagged_saved_messages(self):
        message = row(24)['message']
        message.reactions = (('❤', 1, True),)
        self.app.messages = [message]
        saved.sync_browser(self.app)
        api.saved_tags.assert_not_called()
        message.saved_tags = ('❤',)
        for _ in range(10):
            saved.sync_browser(self.app)
        api.saved_tags.assert_awaited_once_with(self.app.service.backend)
        self.assertEqual(saved.tag_titles(self.app, message), {'❤': 'Work'})
        self.app.history = tk.Text(self.root)
        saved.insert_tags(self.app, message)
        self.assertIn('❤ Work', self.app.history.get('1.0', 'end'))
        self.app.active = PEER
        saved.sync_browser(self.app)
        self.assertFalse(saved.tag_titles(self.app, message))
        self.assertFalse(self.app._saved_labels)

    def test_desktop_window_text_bubbles_header_and_shared_tabs(self):
        """Use real Desktop widgets, backed only by its demo backend and synthetic coroutines."""
        from tg_ascii.desktop import Desktop
        from tg_ascii.shared_media import SharedMediaBrowser
        from tg_ascii.contact_profile import ContactProfile
        self.app.chat_conversation.destroy()
        self.root.geometry('1100x760')
        app = Desktop(self.root, demo=True)
        self.root.report_callback_exception = lambda cls, exc, tb: self.errors.append(exc)

        def stop():
            app.demo = app.closing = True
            if hasattr(app.worker, 'stop'):
                app.worker.stop()
            for job in self.root.tk.call('after', 'info'):
                self.root.after_cancel(job)
        self.addCleanup(stop)

        def wait(predicate):
            end = time.monotonic() + 8
            while not predicate() and time.monotonic() < end and not self.errors:
                self.update(.025)
            self.assertTrue(predicate())

        wait(lambda: getattr(app, 'stage', None) == 'ready' and hasattr(app, 'chat_list'))
        backend = app.service.backend
        backend.chat_header = AsyncMock(return_value=dict(status='', mini=False, commands=[], emoji=None))
        backend.avatar = AsyncMock(return_value=None)
        backend.presence = AsyncMock(return_value=None)
        backend.client = NS()
        backend.older_messages = AsyncMock(return_value=[])
        backend.wallpaper = AsyncMock(return_value=None)
        backend.account_profile = NS(user_id=ME, premium=True)
        backend.profile = AsyncMock(side_effect=lambda peer: dict(**dict(backend.demo_profile,
                                   id=peer, name='Desk', is_user=True, is_self=peer == ME)))
        backend.search_messages = AsyncMock(return_value=[])
        backend.message_palettes = AsyncMock(return_value={})
        app.show_error = self.errors.append
        app.demo = False
        app.active = ME
        note = row(22)['message']
        note.reactions = (('❤', 1, True),)
        note.saved_tags = ('❤',)
        app.messages = [note]
        app.preferences.values['bubbles'] = True
        app.render_messages(False)
        wait(lambda: getattr(app, '_saved_labels', {}).get('❤') == 'Work')
        app.render_messages(False)
        self.update(.08)
        canvas = app.bubble_view
        self.assertTrue(any('Work' in canvas.itemcget(item, 'text')
                            for item in canvas.find_withtag('reaction:22') if canvas.type(item) == 'text'))
        app.preferences.values['bubbles'] = False
        app.render_messages(False)
        self.update(.08)
        self.assertIn('Work', app.history.get('1.0', 'end'))
        with patch.object(ContactProfile, 'load_art'), patch.object(app, 'extend_profile'):
            app.header_avatar.event_generate('<ButtonRelease-1>')
            wait(lambda: any(hasattr(w, '_contact_profile') for w in app.popups))
            own = next(w._contact_profile for w in app.popups if hasattr(w, '_contact_profile'))
            wait(lambda: hasattr(own, 'order'))
            self.assertEqual(own.peer, ME)
            self.assertNotIn('saved', own.order)
            own.window.destroy()
            app.header_name.event_generate('<ButtonRelease-1>')
            wait(lambda: saved.active_browser(app) and saved.active_browser(app).rows)
            self.assertEqual(app.active, ME)
            app.header_name.event_generate('<ButtonRelease-1>')
            self.assertIsNone(saved.active_browser(app))
            app.search_chat()
            wait(lambda: saved.active_browser(app) and saved.active_browser(app).rows)
            saved.leave_browser(app)
            profile = ContactProfile(app, PEER, standalone=True)
            wait(lambda: hasattr(profile, 'order'))
            self.assertIn('saved', profile.order)
            api.saved_history.assert_not_called()
            profile.select('saved')
            wait(lambda: 'saved' in profile.extra_panes and profile.extra_panes['saved'].rows)
            api.saved_history.assert_awaited_once_with(backend, PEER, 0, '', [])
            profile.window.destroy()
        media = SharedMediaBrowser(app, True, PEER)
        self.update(.1)
        self.assertIsNone(media.saved)
        media.tabs.select(media.kinds.index('saved'))
        wait(lambda: media.saved and media.saved.rows)
        self.assertFalse(media.query.entry.master.winfo_manager())
        media.tabs.select(0)
        self.update()
        self.assertTrue(media.query.entry.master.winfo_manager())
        self.assertTrue(media.footer.winfo_manager())
        media.window.destroy()
        self.assertFalse(app._saved_views)

    def test_pencil_renames_without_toggling_and_closes_with_browser(self):
        b = self.browser()
        b.tree.selection_set(str(PEER))
        b.open()
        t = TagEditor(self.app, message=b.rows[0]['message'], browser=b, initial=b.rows[0])
        self.update()
        t.tree.selection_set('❤')
        x, y, width, height = t.tree.bbox('❤', 'edit')
        with patch('tg_ascii.desktop_saved_tags.simpledialog.askstring', return_value='Library'):
            t.toggle(NS(type=tk.EventType.ButtonRelease, x=x + width // 2, y=y + height // 2))
        api.saved_tag_title.assert_awaited_once_with(self.app.service.backend, '❤', 'Library')
        api.saved_tag.assert_not_called()
        self.assertEqual(t.selected, ['❤'])
        saved.leave_browser(self.app)
        self.assertFalse(t.window.winfo_exists())
        self.assertFalse(self.app._saved_views)

    def test_context_column_no_background_reads_and_recovery(self):
        from tg_ascii.desktop_modern import DesktopModern
        from tg_ascii.desktop_plus import DesktopPlus
        from tg_ascii.read_visibility import visible_message_ids
        b = self.browser()
        self.app.messages = [row(22)['message']]
        self.assertFalse(DesktopPlus.chat_visible(self.app))
        self.assertEqual(visible_message_ids(self.app), [])
        DesktopModern.load_older(self.app)
        b.tree.selection_set(str(PEER))
        x, y, width, height = b.tree.bbox(str(PEER), 'actions')
        with patch.object(saved, 'popup_menu') as popup:
            event = NS(x=x + width // 2, y=y + height // 2, state=0, type=tk.EventType.ButtonRelease)
            b.clicked(event)
            popup.assert_called_once()
            actions = popup.call_args.args[1]
            self.assertEqual(len(actions), 3)  # Open, unpin, move up.
        self.assertIsNone(b.peer)
        api.saved_history.side_effect = TimeoutError()
        b.open()
        self.assertFalse(b.loading)
        self.assertFalse(b.rows)
        api.saved_history.side_effect = None
        b.load()
        self.assertEqual(b.tree.get_children(), ('22', '19'))
        saved.changed(self.app, 1, 'saved_changed', None)
        api.saved_dialogs.return_value = dict(dialogs=[], me=ME, next='')
        b.back()
        self.assertEqual(b.tree.get_children(), ())
        self.assertFalse(b.cursor)

    def test_confirmed_edit_reuses_server_copy_without_a_second_message_read(self):
        message = row(24)['message']
        confirmed = row(24)['message']
        confirmed.reactions = (('❤', 1, True), ('⭐', 1, True))
        confirmed.saved_tags = ('❤', '⭐')
        self.app.messages = [message]
        editor = TagEditor(self.app, message=message, initial=row(24))

        async def change(*_):
            saved.changed(self.app, 1, 'saved_changed', None)
            saved.changed(self.app, 1, 'edit', (ME, confirmed))
            return {'saved_tags': list(confirmed.saved_tags)}

        api.saved_tag.side_effect = change
        editor.choose('⭐')
        self.update(.6)
        self.assertEqual(editor.selected, ['❤', '⭐'])
        self.assertEqual(message.reactions, ())  # Only the normal edit handler updates the timeline.
        api.saved_message_tags.assert_not_called()
        api.saved_tag.assert_awaited_once()
        editor.window.destroy()
