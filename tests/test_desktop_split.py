"""Section transitions with a real desktop tree and isolated demo account."""
import gc
import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from tg_ascii.desktop_split import normalize, settings
from tg_ascii.preferences import Preferences


class SplitTests(unittest.TestCase):
    def test_split_contract(self):
        for invalid in (None, '', 4, ['chats'], 'typo'):
            self.assertEqual(normalize(invalid), '')
        self.assertEqual(normalize('settings,news,settings,unknown'), 'chats,news,settings')
        self.assertEqual(Preferences.validated({'split_sections': 'contacts'})['split_sections'],
                         'chats,contacts')

    def test_preference_reader_does_not_need_ui_or_a_display(self):
        with patch.dict(sys.modules, {'tg_ascii.desktop_split': None, 'tkinter': None}):
            values = Preferences.validated({'split_sections': 'news,contacts'})
        self.assertEqual(values['split_sections'], 'chats,contacts,news')

    def test_real_section_switches(self):
        gc.collect()
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'TG_ASCII_DATA_DIR': folder}):
            from tg_ascii.desktop import Desktop
            root.geometry('1150x740')
            root.attributes('-alpha', 0.0)
            app = Desktop(root, demo=True)
            errors = []
            app.show_error = errors.append
            root.report_callback_exception = lambda _, error, tb: errors.append(error)

            def wait(until):
                limit = time.monotonic() + 10
                while True:
                    root.update()
                    self.assertFalse(errors, errors)
                    if until():
                        return
                    self.assertLess(time.monotonic(), limit)
                    time.sleep(.015)

            try:
                wait(lambda: bool(app.chats) and not app.busy and app._split.wide())
                frame = tk.Frame(root)
                read = settings(frame, {'split_sections': 'settings,calls'})
                self.assertEqual(read(), {'split_sections': 'chats,calls,settings'})
                frame.destroy()
                app.preferences.values['split_sections'] = 'chats,settings,news'
                app.editor.bind('<KeyPress>', lambda _: 'break')
                first = app.chats[0]
                app.open_resolved(first)
                wait(lambda: app.active == first.id and not app._history_loading)
                token = app._history_request_token
                app.editor.delete('1.0', 'end')
                app.editor.insert('end', 'Unsent draft')
                for page in (app.settings_page, app.news_page):
                    app.notebook.select(page)
                    wait(lambda: app._split.visible())
                    self.assertIs(app._history_request_token, token)
                    self.assertEqual(app.active, first.id)
                app.notebook.select(app.call_page)
                wait(lambda: app.active is None)
                self.assertFalse(app.chat_visible())
                self.assertIsNone(app._history_request_token)
                self.assertEqual(app.drafts[first.id][0], 'Unsent draft')
                app.notebook.select(app.chat_page)
                wait(lambda: app.active == first.id and not app._history_loading)
                self.assertIsNot(app._history_request_token, token)
                self.assertEqual(app.editor.get('1.0', 'end-1c'), 'Unsent draft')
                app.notebook.select(app.news_page)
                wait(lambda: app._split.visible())
                root.geometry('660x740')
                wait(lambda: app.active is None)
                self.assertFalse(app._split.visible())
                root.geometry('1150x740')
                wait(lambda: app.active == first.id and not app._history_loading)
                self.assertEqual(app.editor.get('1.0', 'end-1c'), 'Unsent draft')
                app.notebook.select(app.chat_page)
                wait(lambda: app._split.visible())
                dialog = tk.Toplevel(root)
                dialog.withdraw()
                app._split.contact_window(dialog)
                self.assertIsNone(app.active)
                app._app_locked = True
                dialog.destroy()
                root.update()
                self.assertIsNone(app.active)
                app._app_locked = False
                app._split.refresh()
                wait(lambda: app.active == first.id and not app._history_loading)
                app.notebook.select(app.call_page)
                wait(lambda: app.active is None)
                app._split_return = ('other', app.service.backend, first.id)
                app.notebook.select(app.chat_page)
                wait(lambda: app._split_return is None)
                self.assertIsNone(app.active)
                app.open_resolved(first)
                wait(lambda: app.active == first.id and not app._history_loading)
                app.notebook.select(app.call_page)
                wait(lambda: app.active is None)
                app.open_resolved(app.chats[1])
                wait(lambda: app.active != first.id and not app._history_loading)
                self.assertIsNone(app._split_return)
                app.close_active_chat()
                app.notebook.select(app.settings_page)
                root.update()
                self.assertIsNone(app.active)
                self.assertIsNone(app._split_return)
            finally:
                app.busy = False
                app.close()
                root.mainloop()
                app.worker.thread.join(timeout=3)


def tearDownModule():
    gc.collect()
