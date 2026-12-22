"""Desktop tails use the original canvas groups and wallpaper coordinates."""
from datetime import datetime, timedelta
import gc
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock

from PIL import Image

from tg_ascii.appearance import TAIL_INSET, gradient_surface, tail_outline
from tg_ascii.backend import Message
from tg_ascii.bubbles import BubbleView, tail_positions
from tg_ascii.day_separators import day_headers
from tg_ascii.incoming_layer import visible_tile
from tg_ascii.interface_store import APPEARANCE_KEYS
from tg_ascii.preferences import Preferences
from tg_ascii.sender_runs import positions


def row(ident, seconds=0, **kwargs):
    kwargs.setdefault('date', datetime(2026, 12, 1, 12) + timedelta(seconds=seconds))
    kwargs.setdefault('sender_id', 1)
    return Message(ident, 'Example', 'sample text', '12:00', **kwargs)


def runs(*messages):
    return tail_positions(messages, day_headers(messages))


class GroupTests(TestCase):
    def test_strict_interval_and_legacy_grouping(self):
        for seconds in (0, 599, 600, 899, 900, 901):
            messages = [row(1), row(2, seconds)]
            self.assertEqual(positions(messages)[0][1], seconds > 900)
            self.assertEqual(runs(*messages)[0], (True, seconds >= 600, -1 if seconds >= 600 else 0))
        self.assertEqual(runs(row(1), row(2), row(3), row(4, outgoing=True)),
                         [(True, False, 0), (False, False, 0), (False, True, -1), (True, True, 1)])

    def test_group_boundaries(self):
        self.assertEqual(runs(), [])
        for change in (dict(sender_id=2), dict(outgoing=True),
                       dict(forward_from='Forwarded'), dict(date=None)):
            self.assertEqual(runs(row(1), row(2, **change))[0], (True, True, -1))
        midnight = datetime(2026, 12, 2)
        self.assertEqual(runs(row(1, date=midnight-timedelta(seconds=1)),
                              row(2, date=midnight))[0], (True, True, -1))

    def test_sticker_joins_reactions_do_not_remove_the_tail(self):
        self.assertEqual(runs(row(1), row(2, media_kind='sticker')),
                         [(True, False, 0), (False, True, 0)])
        self.assertEqual(runs(row(1, reactions=(('♥', 2, False),))), [(True, True, -1)])
        for change in (dict(service=True), dict(media_kind='video_note'), dict(media_kind='expired'),
                       dict(media=NS(document=NS(attributes=[NS(round_message=True)])))):
            self.assertEqual(runs(row(1), row(2, **change), row(3)),
                             [(True, True, -1), (True, True, 0), (True, True, -1)])


class ShapeTests(TestCase):
    def test_mirrored_sides_preserve_radius_and_fit_gutter(self):
        for radius in (0, 1, 13, 14, 16, 24, 48):
            right = tail_outline(0, 0, 200, 100, radius, 1)
            left = tail_outline(0, 0, 200, 100, radius, -1)
            self.assertEqual(left, [(200-x, y) for x, y in right])
            self.assertEqual(right[0], (0, radius))
            self.assertTrue(all(0 <= x <= 200 + TAIL_INSET and 0 <= y <= 100 for x, y in right))
            self.assertGreater(max(x for x, y in right), 204)
            self.assertEqual((200, 100) in right, radius < 14)

    def test_four_stop_edges_stay_in_message_group(self):
        colors = ('#112233', '#fdf000', '#1010ff', '#00ff88')
        for side in (-1, 1):
            canvas = Mock()
            gradient_surface(canvas, 0, 0, 400, 90000, {'stops': colors}, 18, 'msg:1', side)
            self.assertLessEqual(canvas.tag_lower.call_count, 32)
            canvas.create_image.assert_not_called()
            edge = [call for call in canvas.create_polygon.call_args_list
                    if any(x < 0 or x > 400 for x, y in call.args[0])]
            self.assertEqual(len(edge), 1)
            self.assertEqual(edge[0].kwargs['fill'], colors[0] if side < 0 else colors[-1])
            self.assertEqual(edge[0].kwargs['tags'], 'msg:1')

    def test_adaptive_gradient_and_wallpaper_keep_original_coordinates(self):
        field = Image.linear_gradient('L').rotate(90).convert('RGB')
        for colors in (('#24568a', None), ('#112233', '#fdf000', '#1010ff', '#00ff88')):
            args = field, (0, 0, 256, 256, 200), (24, -50000, 160, 50100), colors, 16
            plain = visible_tile(*args)
            tail = visible_tile(*args, tail=True)
            self.assertEqual(tail.size, (160 + TAIL_INSET, 100))
            self.assertEqual(plain.crop((0, 0, 160, 80)).tobytes(),
                             tail.crop((TAIL_INSET, 0, tail.width, 80)).tobytes())
            self.assertEqual(tail.getpixel((1, 20))[-1], 0)
            self.assertGreater(tail.getpixel((3, 99))[-1], 0)
            selected = visible_tile(*args, selected=True, tail=True)
            self.assertEqual(selected.getpixel((3, 99))[-1], 0)

    def test_canvas_reevaluates_last_on_append_delete_and_toggle(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        folder = Path(directory.name)
        prefs = Preferences(folder)
        self.assertFalse(prefs.values['bubble_tails'])
        self.assertIn('bubble_tails', APPEARANCE_KEYS)
        prefs.save({'bubbles': True, 'animated_emoji': False, 'bubble_tails': True,
                    'bubble_radius': 16, 'bubble_out_color': '#112233', 'bubble_out_end_color': '#aa00aa'})
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        app = NS(preferences=Preferences(folder), ui_account='a', active=1, demo=True, font_family='Arial',
                 reply_cache={}, quick_react=Mock(), message_actions=Mock(), reply_message=Mock(),
                 message_accent=lambda msg: ('#123abc',), text_display=lambda text, *args: text,
                 draw_bubble_wallpaper=Mock(), service=Mock(), wallpapers={})
        canvas = BubbleView(root, app, width=400, height=400)
        canvas.winfo_width = canvas.winfo_height = lambda: 400
        rows = [row(1), row(2), row(3, outgoing=True)]
        canvas.render(rows[:1])
        self.assertEqual(canvas._nodes[1]['tail'], -1)
        canvas.render(rows)
        self.assertNotIn('tail', canvas._nodes[1])
        self.assertEqual(canvas._nodes[2]['tail'], -1)
        self.assertEqual(canvas._nodes[3]['tail'], 1)
        canvas.render(rows[:1])
        self.assertEqual(canvas._nodes[1]['tail'], -1)
        app.preferences.save({'bubble_tails': False})
        canvas.render(rows)
        self.assertFalse(any('tail' in node for node in canvas._nodes.values()))
        app.preferences.save({'bubble_tails': True, 'bubbles': False})
        canvas.render(rows)
        self.assertFalse(any('tail' in node for node in canvas._nodes.values()))
        app._chat_by_id = {1: NS(kind='group')}
        canvas.sender_avatar = Mock()
        app.preferences.save({'bubble_tails': False, 'bubbles': True})
        group = [row(1), row(2, 720)]
        canvas.render(group)
        self.assertEqual(canvas.sender_avatar.call_count, 1)
        canvas.sender_avatar.reset_mock()
        app.preferences.save({'bubble_tails': True})
        canvas.render(group)
        self.assertEqual(canvas.sender_avatar.call_count, 2)
        self.assertEqual(canvas._nodes[1]['tail'], -1)
        self.assertEqual(canvas._nodes[2]['tail'], -1)
        self.assertFalse(app.service.mock_calls)


def tearDownModule():
    gc.collect()
