"""Desktop window regressions with synthetic local accounts only."""
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from tg_ascii.desktop import Desktop
from tg_ascii.scrolling import Viewport
from tg_ascii.startup_accounts import show_account_chooser


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class ChooserTests(TestCase):
    def chooser(self, count):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        if root.tk.call('tk', 'windowingsystem') == 'aqua':
            root.attributes('-alpha', 0)
        root.geometry('520x500+0+0')
        view = Viewport(root)
        view.pack(fill='both', expand=True)
        keys = [f'synthetic{i}' for i in range(count)]
        app = NS(viewport=view, container=view.content, preferences=NS(values={}, save=Mock()),
                 font_family='Menlo', busy=False, clear=Mock(), status=Mock(), start_chosen_account=Mock(),
                 service=NS(entries={k: {} for k in keys}, labels={k: k for k in keys}, current=keys[-1]))
        with patch('tg_ascii.startup_accounts.account_picture', return_value=''):
            show_account_chooser(app, True)
        tree = next(w for w in descendants(view.content) if isinstance(w, ttk.Treeview))
        root.deiconify()
        root.update()
        return app, root, tree

    def test_selected_account_is_visible_even_beyond_first_six_rows(self):
        app, root, tree = self.chooser(25)
        self.assertEqual(tree.selection(), (app.service.current,))
        self.assertEqual(tree.focus(), app.service.current)
        self.assertTrue(tree.bbox(app.service.current))
        tree.yview_moveto(0)
        root.update()
        self.assertEqual(tree.yview()[0], 0)
        self.assertTrue(tree.bbox('synthetic0'))

    def double(self, root, tree, y):
        for i in range(2):
            tree.event_generate('<ButtonPress-1>', x=15, y=y, time=1000+i*70)
            tree.event_generate('<ButtonRelease-1>', x=15, y=y, time=1020+i*70)
            root.update()

    def test_empty_space_below_accounts_never_starts_last_login(self):
        app, root, tree = self.chooser(2)
        y = tree.winfo_height() - 9
        self.assertFalse(tree.identify_row(y))
        self.double(root, tree, y)
        app.start_chosen_account.assert_not_called()
        app.preferences.save.assert_not_called()

    def test_double_click_starts_exact_row_once(self):
        app, root, tree = self.chooser(2)
        _, y, _, h = tree.bbox('synthetic0')
        self.double(root, tree, y+h//2)
        app.start_chosen_account.assert_called_once_with('synthetic0', True)


class DockTests(TestCase):
    def setUp(self):
        app = self.app = object.__new__(Desktop)
        app.demo = True
        app.stage = 'ready'
        app.closed = app.closing = False
        app.root, app.background = Mock(), NS(ready=True)
        app.preferences = NS(values={'background_notifications': True})
        app.popups = [Mock()]
        app._app_windows = [NS(root=Mock(), closed=False)]
        self.jobs = []
        app.root.after.side_effect = lambda delay, fn: self.jobs.append(fn)
        for w in (app.root, app.popups[0], app._app_windows[0].root):
            w.state.return_value = 'normal'
            w.withdraw.side_effect = lambda w=w: setattr(w.state, 'return_value', 'withdrawn')
            w.deiconify.side_effect = lambda w=w: setattr(w.state, 'return_value', 'normal')

    @patch('tg_ascii.desktop_tools.sys.platform', 'darwin')
    def test_reopen_before_tray_ready_has_last_word(self):
        self.app.window_close()
        self.app.reopen_window()
        for job in self.jobs:
            job()
        self.assertEqual(self.app.root.state(), 'normal')

    @patch('tg_ascii.desktop_tools.sys.platform', 'darwin')
    def test_two_close_events_do_not_lose_dialog_and_linked_window(self):
        app = self.app
        app.window_close()
        app.window_close()
        for job in self.jobs:
            job()
        app.reopen_window()
        self.assertEqual(app.popups[0].state(), 'normal')
        self.assertEqual(app._app_windows[0].root.state(), 'normal')


def tearDownModule():
    # Destroy interpreter cycles on the Tk thread before later I/O tests
    # create workers that can trigger the cyclic collector.
    import gc
    gc.collect()
