"""5.1 desktop review: account switches, refresh scope and chat opening."""
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.desktop import Desktop
from tg_ascii.desktop_features import DesktopFeatures


class RefreshScopeTests(IsolatedAsyncioTestCase):
    def app(self, backend):
        return NS(ui_account='a', busy=False, demo=False, closed=False, closing=False, chats=[], active=None,
                  service=NS(backend=backend, recover=AsyncMock()), worker=Mock(), status=Mock(),
                  update_folder_picker=Mock(), render_chats=Mock(), show_error=Mock(),
                  connection_offline=Mock(return_value=False))

    async def test_new_account_refresh_is_not_held_back_by_the_previous_one(self):
        first = NS(chats=AsyncMock(return_value=[]), folders=AsyncMock(return_value=[]))
        second = NS(chats=AsyncMock(return_value=[]), folders=AsyncMock(return_value=[]))
        app = self.app(first)
        Desktop.refresh(app)
        old = app.worker.submit.call_args.args
        app.ui_account, app.service.backend = 'b', second
        Desktop.refresh(app)
        self.assertEqual(app.worker.submit.call_count, 2)
        new = app.worker.submit.call_args.args
        # The late answer for the first account neither renders nor unlocks.
        old[1](await old[0])
        app.render_chats.assert_not_called()
        self.assertTrue(app._refresh_pending)
        Desktop.refresh(app)
        self.assertEqual(app.worker.submit.call_count, 2)
        with patch('tg_ascii.preload.maybe_start'), patch('tg_ascii.offline_store.schedule_save'):
            new[1](await new[0])
        app.render_chats.assert_called_once()
        self.assertFalse(app._refresh_pending)


class AccountSwitchTests(TestCase):
    def app(self):
        app = object.__new__(Desktop)
        app.busy, app.stage, app.ui_account = False, 'ready', 'a'
        app.root = Mock(_context_menu=None)
        app.popups, app.account_states, app.account_unread = [], {}, {}
        app.active, app.messages, app.chats, app.drafts, app.attachment = 5, [], ['chat-a'], {}, None
        app.folder_records, app.archive_view = ['folder-of-a'], True
        app.stash_account = lambda: DesktopFeatures.stash_account(app)
        app.save_custom_draft = Mock()
        app.editor = Mock(); app.editor.get.return_value = ''
        app.cancel_qr = Mock(); app.login_stage = Mock(); app.show_error = Mock(); app.update_account_picker = Mock()
        app.service = NS(current='a', select=Mock(side_effect=lambda key: ('select', key)), add=Mock())
        app.calls = []
        app.call = lambda operation, done, status, failed, **kw: app.calls.append((operation, done, failed, kw))
        return app

    def test_a_second_switch_waits_for_the_first_even_after_the_grace(self):
        import tg_ascii.preload as preload, tg_ascii.desktop_downloads as downloads
        stop_preload, stop_downloads = preload.stop, downloads.stop
        preload.stop = downloads.stop = lambda app: None
        try:
            app = self.app()
            Desktop.switch_account(app, 'b')
            self.assertTrue(app.calls[0][3]['grace'])
            app.busy = False  # The busy grace has expired; the switch still runs.
            Desktop.switch_account(app, 'c')
            self.assertEqual(len(app.calls), 1)
            app.service.current = 'b'
            app.calls[0][1]('ready')
            self.assertEqual(app.ui_account, 'b')
            # Folders of the previous account do not follow it.
            self.assertEqual(app.folder_records, [])
            self.assertFalse(app.archive_view)
            self.assertEqual(app.account_states['a']['folders'], ['folder-of-a'])
            Desktop.switch_account(app, 'c')
            self.assertEqual(len(app.calls), 2)
            # A failed switch unlocks too and restores the account on screen.
            app.calls[1][2](ConnectionError('offline'))
            self.assertEqual(app.service.current, 'b')
            Desktop.switch_account(app, None)
            self.assertFalse(app.calls[2][3]['grace'])  # A new account has no client yet.
        finally:
            preload.stop, downloads.stop = stop_preload, stop_downloads


class MonitorTests(TestCase):
    def screen(self):
        return NS(winfo_screenwidth=lambda: 1440, winfo_screenheight=lambda: 900)

    def test_a_point_on_another_monitor_keeps_its_own_area(self):
        from tg_ascii import monitors
        with patch.object(monitors.sys, 'platform', 'darwin'):
            self.assertEqual(monitors.area(self.screen(), 100, 100), (0, 0, 1440, 900))
            self.assertEqual(monitors.area(self.screen(), 1600, 300), (1440, 0, 2880, 900))
            self.assertEqual(monitors.area(self.screen(), -200, 300), (-1440, 0, 0, 900))

    def test_menus_on_a_second_monitor_stay_there(self):
        from tg_ascii.app_dialogs import menu_position
        self.assertEqual(menu_position(2800, 850, 320, 300, 1440, 900, origin=(1440, 0)), (2560, 600))
        self.assertEqual(menu_position(-100, 100, 320, 300, 1440, 900, origin=(-1440, 0)), (-320, 100))
        self.assertEqual(menu_position(1400, 880, 320, 300, 1440, 900), (1120, 600))


class UnbindTests(TestCase):
    def test_removing_one_handler_keeps_the_others(self):
        import tkinter as tk
        from tg_ascii.ui_work import unbind_one
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        try:
            root.withdraw()
            first = root.bind('<<Probe>>', lambda _: None, add='+')
            second = root.bind('<<Probe>>', lambda _: None, add='+')
            unbind_one(root, '<<Probe>>', first)
            script = root.bind('<<Probe>>')
            self.assertNotIn(first, script)
            self.assertIn(second, script)
            unbind_one(root, '<<Probe>>', second)
            self.assertEqual(root.bind('<<Probe>>').strip(), '')
            unbind_one(root, '<<Probe>>', None)
        finally:
            root.destroy()


class ReadingPositionTests(TestCase):
    def view(self, first, last, height=600):
        return NS(yview=lambda: (first, last), winfo_height=lambda: height)

    def test_near_the_end_is_measured_in_pixels(self):
        from tg_ascii.scrolling import near_bottom
        self.assertTrue(near_bottom(self.view(.5, 1.0)))
        # A long chat: 2% of 100 000 px is far above the newest message.
        self.assertFalse(near_bottom(self.view(.974, .98)))
        # A short chat: the same fraction is a few pixels away.
        self.assertTrue(near_bottom(self.view(.65, .98)))

    def test_text_view_keeps_the_message_being_read(self):
        import tkinter as tk
        from tg_ascii.scrolling import text_anchor, restore_text_anchor
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        try:
            text = tk.Text(root, height=6)
            text.pack()
            for ident in range(80):
                text.mark_set(f'message_{ident}', 'end-1c')
                text.mark_gravity(f'message_{ident}', 'left')
                text.insert('end', f'message {ident}\nbody\n')
            root.update()
            text.yview_moveto(.5)
            root.update()
            anchor = text_anchor(text)
            text.insert('end', 'new\n' * 40)  # Messages arriving below.
            text.yview_moveto(.5)
            restore_text_anchor(text, anchor, 0)
            root.update()
            self.assertEqual(text_anchor(text), anchor)
        finally:
            root.destroy()


class EditKeepsFormattingTests(TestCase):
    def test_edit_dialog_sends_the_formatting_back(self):
        import tkinter as tk
        from telethon import types as tl
        from tg_ascii.desktop_actions import DesktopActions
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        try:
            root.withdraw()
            frame = tk.Frame(root)
            calls = []
            backend = Mock()
            backend.edit_existing = lambda *args, **kwargs: calls.append((args, kwargs))
            app = NS(dialog=lambda *_: (root, frame), busy=False, ui_account='a',
                     service=NS(backend=backend), active=1, messages=[],
                     call=lambda coro, done, status: None)
            message = NS(id=5, raw_text='hola mundo', text='hola mundo', media=None,
                         entities=(tl.MessageEntityBold(offset=5, length=5),))
            with patch('tg_ascii.chat_capabilities.chat_capabilities') as capabilities:
                capabilities.return_value.allows_message.return_value = True
                DesktopActions.edit_message_dialog(app, backend, 'a', 1, message)
                from tkinter import ttk
                save = [w for w in frame.winfo_children() if isinstance(w, ttk.Button)][-1]
                save.invoke()
            (peer, ident, text, file), kwargs = calls[0]
            self.assertEqual((ident, text), (5, 'hola mundo'))
            bold = kwargs['entities']
            self.assertEqual([(type(e), e.offset, e.length) for e in bold],
                             [(tl.MessageEntityBold, 5, 5)])
        finally:
            root.destroy()


class PasteImageTests(TestCase):
    def test_copied_picture_is_attached(self):
        import asyncio, gc, tempfile
        # Tk roots of earlier tests must be freed here, on the main thread: a collection that
        # happens inside the worker thread of asyncio.to_thread aborts the interpreter.
        gc.collect()
        from PIL import Image
        from tg_ascii.desktop_modern import DesktopModern as Owner
        folder = tempfile.mkdtemp()
        dropped = []

        class Worker:
            def submit(self, coro, done, failed):
                try:
                    done(asyncio.run(coro))
                except Exception as exc:
                    failed(exc)

        app = NS(busy=False, active=7, stage='ready', demo=False, ui_account='a',
                 preview_dir=folder, worker=Worker(), dropped_files=dropped.append)
        picture = Image.new('RGB', (4, 4), 'red')
        with patch('PIL.ImageGrab.grabclipboard', return_value=picture):
            Owner.paste_clipboard_files(app)
        self.assertEqual(len(dropped), 1)
        self.assertTrue(dropped[0][0].endswith('.png'))
        with Image.open(dropped[0][0]) as saved:
            self.assertEqual(saved.size, (4, 4))
        with patch('PIL.ImageGrab.grabclipboard', side_effect=OSError('no clipboard')):
            Owner.paste_clipboard_files(app)
        self.assertEqual(len(dropped), 1)
        self.assertFalse(app._clipboard_paste)


class MessageDirectionTests(TestCase):
    def test_direction_comes_from_the_first_strong_letter(self):
        from tg_ascii.rtl_ui import text_direction
        self.assertEqual(text_direction('مرحبا hello'), 'rtl')
        self.assertEqual(text_direction('123 שלום'), 'rtl')
        self.assertEqual(text_direction('hola مرحبا'), 'ltr')
        self.assertIsNone(text_direction('👍 123'))

    def test_hebrew_message_is_right_aligned_in_an_english_interface(self):
        import tkinter as tk
        from tg_ascii.rtl_ui import align_message
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        try:
            text = tk.Text(root)
            text.insert('end', 'שלום עולם\nhello\n')
            with patch('tg_ascii.rtl_ui.rtl_language', return_value=False):
                align_message(text, '1.0', '1.end', 'שלום עולם')
                align_message(text, '2.0', '2.end', 'hello')
            self.assertIn('_tg_message_rtl', text.tag_names('1.0'))
            self.assertEqual(text.tag_cget('_tg_message_rtl', 'justify'), 'right')
            self.assertNotIn('_tg_message_rtl', text.tag_names('2.0'))
            self.assertEqual(text.get('1.0', '1.end'), 'שלום עולם')
        finally:
            root.destroy()


class ReadVisibilityTests(TestCase):
    def test_date_above_an_unread_message_does_not_read_it(self):
        import tkinter as tk
        from tg_ascii.read_visibility import _bubble_ids
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        try:
            canvas = tk.Canvas(root, width=300, height=200)
            canvas.pack()
            canvas.create_rectangle(10, 10, 290, 150, tags=('message:1',))
            canvas.create_text(150, 185, text='Hoy', tags=('message:2', 'day_divider'))
            canvas.create_rectangle(10, 230, 290, 300, tags=('message:2',))
            root.update()
            self.assertEqual(_bubble_ids(canvas), [1])
        finally:
            root.destroy()


class OlderPageRetryTests(TestCase):
    def test_waiting_at_the_top_retries_when_the_app_is_free(self):
        from tg_ascii.desktop_modern import DesktopModern
        scheduled = []
        app = NS(demo=False, messages=[NS(id=5)], busy=True, ui_account='a', active=1, service=NS(backend=None),
                 root=NS(after=lambda delay, callback: scheduled.append(callback) or 'timer'),
                 _canvas_chat_view=True, _allow_history_load=True,
                 bubble_view=NS(yview=lambda: (0.0, 0.3), winfo_ismapped=lambda: True))
        app.load_older = Mock(side_effect=lambda: DesktopModern.load_older(app))
        DesktopModern.load_older(app)
        self.assertEqual(len(scheduled), 1)
        DesktopModern.load_older(app)  # One retry at a time.
        self.assertEqual(len(scheduled), 1)
        app.busy = False
        app._history_loading = ('a', 1)
        scheduled.pop()()
        app.load_older.assert_called_once()
        self.assertEqual(len(scheduled), 1)  # Still opening: tried again later.
        app.active = 2  # Another chat: the old retry does nothing.
        app.load_older.reset_mock()
        scheduled.pop()()
        app.load_older.assert_not_called()


if __name__ == '__main__':
    import unittest
    unittest.main()
