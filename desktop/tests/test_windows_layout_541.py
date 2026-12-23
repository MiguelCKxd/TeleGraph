"""Tk geometry regressions, with a transparent Tk host and no live application."""
from types import SimpleNamespace as NS
import tkinter as tk
from tkinter import ttk
from unittest import TestCase
from unittest.mock import Mock

from tg_ascii.desktop_downloads import DownloadCenter
from tg_ascii.i18n import get_language, set_language
from tg_ascii.scrolling import Viewport


class DownloadLayoutTests(TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        # A withdrawn canvas can defer window geometry until it is mapped.
        self.root.overrideredirect(True)
        self.root.attributes('-alpha', 0.0)
        self.root.geometry('1x1+0+0')
        self.root.deiconify()
        self.root.update()
        self.addCleanup(self.root.destroy)
        self.addCleanup(set_language, get_language())
        set_language('es')
        self.style = ttk.Style(self.root)
        self.style.theme_use('clam')

    def check_controls(self, width, points):
        self.style.configure('TButton', font=('Arial', points), padding=(7, 4))
        viewport = Viewport(self.root, minimum=(320, 260))
        viewport.content.configure(padding=12)
        viewport.place(x=0, y=0, width=width + 15, height=400)
        app = NS(root=self.root, dialog=lambda *_: (self.root, viewport.content), worker=Mock(), demo=True)
        center = DownloadCenter(app)
        try:
            center.show()
            bar = center.delete_button.master
            self.root.update_idletasks()
            buttons = bar.winfo_children()
            self.assertEqual(len(buttons), 9)
            cropped = [str(b.cget('text')) for b in buttons if b.winfo_width() < b.winfo_reqwidth()
                       or b.winfo_x() + b.winfo_width() > bar.winfo_width()
                       or b.winfo_y() + b.winfo_height() > bar.winfo_height()]
            self.assertFalse(cropped, cropped)
            self.assertTrue(all(b.winfo_ismapped() for b in buttons))
            if width == 320 and points == 16:
                button = center.delete_button
                button.event_generate('<FocusIn>')
                self.root.update_idletasks()
                bottom = button.winfo_rooty() + button.winfo_height()
                self.assertLessEqual(bottom, viewport.canvas.winfo_rooty() + viewport.canvas.winfo_height() + 1)
            self.assertLessEqual(bar.winfo_width(), max(width, max(b.winfo_reqwidth() for b in buttons)))
        finally:
            center.close()
            viewport.destroy()

    def test_all_actions_fit_at_narrow_and_large_sizes(self):
        for size in (10, 16, 24, 40):
            for width in (320, 720, 1280):
                with self.subTest(width=width, points=size):
                    self.check_controls(width, size)


def tearDownModule():
    # Destroy interpreter cycles on the Tk thread before later I/O tests
    # create workers that can trigger the cyclic collector.
    import gc
    gc.collect()
