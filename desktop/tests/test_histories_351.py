"""3.5.1: «Keep histories», and deleting one, several, a period or all download history entries."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from tg_ascii.download_history import DownloadHistory
from tg_ascii.history_retention import DAY, period_range, retention_seconds
from tg_ascii.preferences import Preferences


class DownloadHistoryRetention351Tests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.now, self.keep = [1_000_000], {'history_retention_days': 0}
        self.history = DownloadHistory(self.root / 'download-history.json', clock=lambda: self.now[0],
                                       retention=lambda: retention_seconds(self.keep))

    def add(self, name, account='a'):
        self.history.record(account, name, self.root / name, 'done')
        self.now[0] += DAY

    def test_unlimited_keeps_old_entries_and_a_limit_drops_them(self):
        for index in range(250):  # More than the old 200-entry cap.
            self.add(f'{index}.txt')
        self.assertEqual(len(self.history.rows('a')), 250)
        self.keep['history_retention_days'] = 30
        self.history.prune()
        self.keep['history_retention_days'] = 0
        self.assertEqual(len(self.history.rows('a')), 30)

    def test_delete_one_several_and_a_period_only_for_this_account(self):
        for name in ('one', 'two', 'three', 'four'):
            self.add(name)
        self.add('theirs', account='b')
        rows = self.history.rows('a')
        self.history.delete('a', rows[0])
        self.assertEqual([row['name'] for row in self.history.rows('a')], ['three', 'two', 'one'])
        self.history.delete_range('a', *period_range('week', self.now[0]))
        self.assertEqual(self.history.rows('a'), [])
        self.assertEqual([row['name'] for row in self.history.rows('b')], ['theirs'])


class RetentionPreference351Tests(unittest.TestCase):
    def test_setting_is_validated(self):
        self.assertEqual(Preferences.validated({'history_retention_days': 0})['history_retention_days'], 0)
        self.assertEqual(Preferences.validated({'history_retention_days': 3})['history_retention_days'], 90)
        self.assertEqual(Preferences.validated({})['history_retention_days'], 90)


class HistoryWindows351Tests(unittest.TestCase):
    def setUp(self):
        try:
            import tkinter as tk
            self.root = tk.Tk()
        except Exception as error:
            self.skipTest(str(error))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        from tg_ascii import i18n
        previous = i18n._language
        i18n.set_language('en')  # Other tests may leave Spanish on.
        self.addCleanup(i18n.set_language, previous)

    def dialog(self, title, size):
        import tkinter as tk
        from tkinter import ttk
        window = tk.Toplevel(self.root)
        frame = ttk.Frame(window); frame.pack(fill='both', expand=True)
        return window, frame

    @staticmethod
    def buttons(window):
        from tkinter import ttk
        found = {}
        def walk(widget):
            for child in widget.winfo_children():
                if isinstance(child, ttk.Button):
                    found[str(child.cget('text'))] = child
                walk(child)
        walk(window)
        return found

    def test_download_history_deletes_several_selected_entries(self):
        from tkinter import ttk
        from tg_ascii.download_history import open_download_history
        with TemporaryDirectory() as tmp:
            history = DownloadHistory(Path(tmp) / 'download-history.json')
            for name in ('a.txt', 'b.txt', 'c.txt'):
                history.record('a', name, Path(tmp) / name, 'done', 2048)
            app = NS(root=self.root, dialog=self.dialog, ui_account='a', demo=False, show_error=lambda e: None,
                     preferences=NS(values={}, path=Path(tmp) / 'preferences.json'),
                     worker=NS(events=NS(put=lambda item: None), submit=lambda *a: None))
            with patch('tg_ascii.app_lock.is_locked', return_value=False):
                window = open_download_history(app)
                table = next(w for w in window.winfo_children()[0].winfo_children() if isinstance(w, ttk.Treeview))
                # 3.5.1: each entry shows its date and its size.
                first = table.item(table.get_children()[0])['values']
                self.assertTrue(str(first[0]) and str(first[2]).startswith('2'))
                table.selection_set(table.get_children()[:2])
                self.root.update()
                buttons = self.buttons(window)
                self.assertIn('Delete by period…', buttons)
                buttons['Delete selected'].invoke()
                self.assertEqual([table.item(i)['values'][1] for i in table.get_children()], ['a.txt'])

    def test_notification_history_window_offers_the_new_actions(self):
        import asyncio
        from tg_ascii.notification_history import NotificationHistory, open_history
        journal = NotificationHistory(None)
        journal.record('submitted', 'push', 'x', 'Hello')

        def submit(coroutine, done, failed):
            done(asyncio.run(coroutine))
        app = NS(root=self.root, dialog=self.dialog, notification_history=journal, worker=NS(submit=submit),
                 preferences=NS(values={}))
        with patch('tg_ascii.app_lock.is_locked', return_value=False):
            open_history(app)
        window = [w for w in self.root.winfo_children()][-1]
        buttons = self.buttons(window)
        self.assertTrue({'Delete selected', 'Delete by period…', 'Clear history', 'Refresh'} <= set(buttons))
        with patch('tg_ascii.app_dialogs.messagebox.askyesno', return_value=True):
            buttons['Clear history'].invoke()
        self.assertEqual(journal.rows(), [])


if __name__ == '__main__':
    unittest.main()
