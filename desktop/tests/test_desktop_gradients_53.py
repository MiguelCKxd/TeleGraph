"""Desktop gradient rendering keeps the same ttk metrics and canvas tags."""
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

from tg_ascii.appearance import _surface_image, configure_shapes, gradient_surface
from tg_ascii.themes import DARK


class DesktopGradientTests(unittest.TestCase):
    def test_accent_changes_pixels_only_and_can_be_cleared(self):
        image = _surface_image(12, '#eeeeee', '#002244', '#101820', gradient=('#aa0000', '#0000aa'))
        self.assertEqual(image.size, _surface_image(12, '#eeeeee', '#002244', '#101820').size)
        self.assertGreater(image.getpixel((20, 100))[0], image.getpixel((175, 100))[0])
        self.assertGreater(image.getpixel((175, 100))[2], image.getpixel((20, 100))[2])
        root, style, original = SimpleNamespace(), Mock(), [('Button.border', {})]
        style.layout.side_effect = lambda name, *args: original if not args else None
        with patch('tg_ascii.appearance.ImageTk.PhotoImage', side_effect=lambda *a, **k: Mock()):
            configure_shapes(root, style, {'accent_end_color': '#aa00aa'}, DARK)
            self.assertIn('Tgas.Accent.border', root._shape_elements)
            count = len(root._shape_photos)
            configure_shapes(root, style, {'accent_end_color': '#114477'}, DARK)
            self.assertEqual(len(root._shape_photos), count)
            configure_shapes(root, style, {}, DARK)
        self.assertIn(unittest.mock.call('TButton', original), style.layout.call_args_list)

    def test_message_gradient_uses_bounded_geometry_and_one_group(self):
        canvas = Mock()
        gradient_surface(canvas, 20, 10, 410, 50000, {'start': '#111111', 'end': '#ffaaaa'}, 20, 'msg:5')
        self.assertLessEqual(canvas.tag_lower.call_count, 32)
        self.assertGreater(canvas.create_polygon.call_count, 0)
        self.assertGreater(canvas.create_rectangle.call_count, 0)
        for call in canvas.create_polygon.call_args_list + canvas.create_rectangle.call_args_list:
            self.assertEqual(call.kwargs['tags'], 'msg:5')
        for call in canvas.create_polygon.call_args_list:
            for x, y in call.args[0]:
                self.assertTrue(20 <= x <= 430 and 10 <= y <= 50010)
        canvas.create_image.assert_not_called()
