"""Desktop alignment is presentational only, including RTL and animated data."""
import gc
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from tg_ascii import rtl_ui
from tg_ascii.backend import Message
from tg_ascii.bubbles import BubbleView
from tg_ascii.desktop_alignment import LABELS, OPTIONS, list_line, menu_style, physical_anchor
from tg_ascii.desktop_modern import DesktopModern
from tg_ascii.interface_store import APPEARANCE_KEYS
from tg_ascii.preferences import Preferences
from tg_ascii.tree_fit import _measure


def tearDownModule():
    gc.collect()


class DesktopAlignment(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.prefs = Preferences(self.folder)
        self.app = NS(preferences=self.prefs, ui_account='a', active=1, demo=True, font_family='Arial',
                      reply_cache={}, quick_react=Mock(), message_actions=Mock(), reply_message=Mock(),
                      message_accent=lambda msg: ('#123abc',), text_display=lambda text, *args: text,
                      draw_bubble_wallpaper=Mock(), service=Mock(), wallpapers={})
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        self.root._lock_app_owner = self.app

    def test_roundtrip(self):
        self.assertEqual(len(LABELS), 8)
        self.assertTrue(set(LABELS) <= set(APPEARANCE_KEYS))
        self.assertTrue(all(self.prefs.values[key] == 'auto' for key in LABELS))
        for option in (*OPTIONS, None, 'invalid', []):
            self.prefs.save(dict.fromkeys(LABELS, option))
            values = Preferences(self.folder).values
            for key in LABELS:
                self.assertEqual(values[key], option if option in tuple(OPTIONS) else 'auto')

    def test_rtl_is_automatic_and_fixed_choices_are_physical(self):
        widget = tk.Text(self.root)
        text = 'مرحبًا، Ana 😀'
        widget.insert('1.0', text)
        with patch.object(rtl_ui, 'rtl_language', return_value=True):
            rtl_ui.align_text(widget)
            self.assertEqual(widget.tag_cget(rtl_ui.TEXT_TAG, 'justify'), 'right')
            widget._tg_alignment = 'left'
            rtl_ui.align_text(widget)
            self.assertEqual(widget.tag_cget(rtl_ui.TEXT_TAG, 'justify'), 'left')
            widget._tg_message_alignment = 'center'
            rtl_ui.align_message(widget, '1.0', 'end', text)
            self.assertEqual(widget.tag_cget('_tg_message_fixed', 'justify'), 'center')
            self.assertEqual(widget.get('1.0', 'end-1c'), text)
            label = ttk.Label(self.root)
            label.configure(anchor=physical_anchor(label, 'left'))
            rtl_ui.apply_widget(label)
            self.assertEqual(str(label.cget('anchor')), 'w')

    def test_panel_and_app_menu_do_not_change_native_style(self):
        self.assertEqual(menu_style(self.root, 'TButton'), 'TButton')
        style = ttk.Style(self.root)
        default = style.lookup('TButton', 'anchor')
        for side, label_anchor in (('left', 'nw'), ('right', 'ne'), ('center', 'n')):
            self.prefs.save({'align_sheet': side, 'align_menu': side})
            panel = ttk.LabelFrame(self.root, text='Example')
            rtl_ui.apply_widget(panel)
            self.assertEqual(str(panel.cget('labelanchor')), label_anchor)
            expected = {'left': 'w', 'center': 'center', 'right': 'e'}[side]
            self.assertEqual(style.lookup(menu_style(panel, 'TButton'), 'anchor'), expected)
            self.assertEqual(style.lookup('TButton', 'anchor'), default)

    def test_tree_lines_keep_wrapping_and_width(self):
        tree = ttk.Treeview(self.root)
        original = 'Hello\nUseful text\n'
        self.assertEqual(list_line(tree, original, 224, None), original)
        middle = list_line(tree, original, 224, 'center')
        right = list_line(tree, original, 224, 'right')
        self.assertGreater(len(middle), len(original))
        self.assertGreater(len(right), len(middle))
        face = _measure(tree)['font']
        for aligned in (middle, right):
            self.assertEqual('\n'.join(line.lstrip() for line in aligned.split('\n')), original)
            for line in aligned.splitlines():
                self.assertLessEqual(face.measure(line), 224)

    def test_alignment_moves_text_and_not_the_bubble(self):
        self.prefs.save({'bubbles': True, 'animated_emoji': False, 'bubble_tails': True})
        canvas = BubbleView(self.root, self.app, width=400, height=400)
        canvas.winfo_width = canvas.winfo_height = lambda: 400
        text = 'Longer text here\nShort'
        for outgoing in (True, False):
            rows = [Message(1, 'Example', text, '12:00', outgoing=outgoing, sender_id=1)]
            xs, starts = [], []
            for side in ('auto', 'left', 'center', 'right'):
                self.prefs.save({'align_message': side})
                canvas.render(rows)
                items = canvas.find_withtag('message:1')
                body = next(i for i in items if canvas.type(i) == 'text' and canvas.itemcget(i, 'text') == 'Short')
                xs.append(canvas.coords(body)[0])
                starts.append(canvas.bbox('message:1')[0])
                self.assertEqual(rows[0].text, text)
            self.assertEqual(len(set(starts)), 1)
            self.assertEqual(xs[0], xs[1])
            self.assertLess(xs[1], xs[2])
            self.assertLess(xs[2], xs[3])

    def test_status_uses_accent_immediately_and_ignores_title_color(self):
        self.prefs.save({'accent_color': '#ff2299', 'title_color': '#112233'})
        badge = ttk.Label(self.root)
        badge._status_badge = True
        self.app._emoji_text_color = {('a', 8): (False, True), ('a', 9): (False, False)}
        self.app.emoji_art = Mock()
        self.app.request_photo = Mock()
        self.app.status_tint = lambda doc, key: DesktopModern.status_tint(self.app, doc, key)
        DesktopModern.label_emoji(self.app, badge, 8, 'a', self.app.service.backend)
        self.assertEqual(str(badge.cget('foreground')), '#ff2299')
        callback = self.app.emoji_art.call_args.args[3]
        callback('fixture')
        self.assertEqual(self.app.request_photo.call_args.kwargs['tint'], '#ff2299')
        self.assertIsNone(self.app.status_tint(9, 'a'))
        self.assertIsNone(self.app.status_tint(8, 'b'))
        self.app.ui_account = 'b'
        callback('stale')
        self.app.request_photo.assert_called_once()

    def test_file_alone_cannot_bypass_status_flags(self):
        self.prefs.save({'animated_emoji': False})
        key = ('a', 'emoji', 11, False)
        self.app.preview_cache = {key: 'image'}
        self.app.fetch_art = Mock()
        DesktopModern.emoji_art(self.app, 11, 'a', self.app.service.backend, Mock())
        self.assertNotIn(key, self.app.preview_cache)
        self.app.preview_cache[key] = 'image'
        self.app._emoji_text_color = {('a', 11): (False, False)}
        DesktopModern.emoji_art(self.app, 11, 'a', self.app.service.backend, Mock())
        self.assertEqual(self.app.preview_cache[key], 'image')

    def test_custom_emoji_and_neighboring_spans_stay_together(self):
        from telethon.types import MessageEntityCustomEmoji
        self.prefs.save({'bubbles': True, 'animated_emoji': False})
        self.app.canvas_emoji = Mock()
        canvas = BubbleView(self.root, self.app, width=400, height=400)
        canvas.winfo_width = canvas.winfo_height = lambda: 400
        text = 'A much wider first line\nB🙂C'
        rows = [Message(1, 'Example', text, '12:00', sender_id=1,
                        entities=[MessageEntityCustomEmoji(text.index('🙂'), 2, 88)])]
        points = []
        for side in ('left', 'center', 'right'):
            self.prefs.save({'align_message': side})
            canvas.render(rows)
            x = {canvas.itemcget(i, 'text'): canvas.coords(i)[0]
                 for i in canvas.find_withtag('message:1') if canvas.type(i) == 'text'}
            points.append((x['B'], x['◇'], x['C']))
            self.assertLess(x['B'], x['◇'])
            self.assertLess(x['◇'], x['C'])
        for before, after in zip(points, points[1:]):
            shifts = {b - a for a, b in zip(before, after)}
            self.assertEqual(len(shifts), 1)
            self.assertGreater(shifts.pop(), 0)
