"""Small surfaces and large fonts with the actual Tk widgets. No visible window."""
import tkinter as tk
from tkinter import font, ttk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock

from tg_ascii.desktop_downloads import DownloadCenter
from tg_ascii.preload import Preloader


class CompactControls(TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        ttk.Style(self.root).theme_use('clam')
        font.nametofont('TkDefaultFont', root=self.root).configure(size=-24)
        self.top = tk.Frame(self.root, width=440, height=800)
        self.top.pack_propagate(False)
        self.top.place(x=0, y=0, width=440, height=800)
        viewport = tk.Frame(self.top)
        viewport.pack()
        self.app = NS(root=self.top, viewport=viewport, service=NS(backend=None), ui_account='a',
                      demo=True, worker=Mock(), dialog=lambda *_: (self.top, self.top))

    def test_skip_remains_reachable_during_preparation(self):
        loader = Preloader(self.app)
        loader.show()
        loader.total = 100
        button = next(w for w in loader.frame.winfo_children() if isinstance(w, ttk.Button))
        for fraction in (0, 9, 100):
            loader.done = fraction
            loader.progress()
            self.root.update_idletasks()
            self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth())
            self.assertLessEqual(button.winfo_x() + button.winfo_width(), loader.frame.winfo_width())
        button.invoke()
        self.assertTrue(loader.cancelled)

    def test_actions_remain_inside_dialog_on_shrink_and_grow(self):
        center = DownloadCenter(self.app)
        self.addCleanup(center.close)
        center.show()
        row = center.delete_button.master
        buttons = row.winfo_children()
        self.assertEqual(len(buttons), 9)
        for width in (720, 320, 440, 720):
            self.top.place_configure(width=width)
            self.root.update_idletasks()
            for b in buttons:
                self.assertGreaterEqual(b.winfo_width(), min(b.winfo_reqwidth(), row.winfo_width()))
                self.assertGreaterEqual(b.winfo_x(), 0)
                self.assertLessEqual(b.winfo_x() + b.winfo_width(), row.winfo_width())
                self.assertLessEqual(b.winfo_y() + b.winfo_height(), row.winfo_height())


def tearDownModule():
    # Destroy interpreter cycles on the Tk thread before later I/O tests
    # create workers that can trigger the cyclic collector.
    import gc
    gc.collect()
