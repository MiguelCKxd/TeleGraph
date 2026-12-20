"""Dots are a drawing inside existing chat rows, never a new child widget."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tg_ascii.chat_separators import rule_image, configure_chat_separators


class SeparatorDrawing(unittest.TestCase):
    def test_dot_spacing_and_alpha(self):
        default = rule_image({}, '#000000')
        self.assertEqual(default.getpixel((0, 0)), (255, 255, 255, 26))
        self.assertEqual(default.getpixel((1, 0))[3], 0)
        self.assertEqual(default.getpixel((3, 0))[3], 26)
        solid = rule_image({'separators': 'solid', 'separator_inset': 117,
                            'separator_color': '#ff4523', 'separator_intensity': 100}, '#000000')
        self.assertEqual(solid.getpixel((116, 0))[3], 0)
        self.assertTrue(all(solid.getpixel((x, 0)) == (255, 69, 35, 255) for x in range(117, 166)))
        self.assertEqual(rule_image({}, '#ffffff').getpixel((0, 0)), (0, 0, 0, 26))
        for hidden in ({'separators': 'none'}, {'separator_intensity': 0}):
            self.assertIsNone(rule_image(hidden, '#ffffff').getbbox())

    def test_automatic_margin_follows_text_and_single_image_is_reused(self):
        root, style = SimpleNamespace(), Mock()
        style.layout.side_effect = lambda name, *args: [('Treeitem.padding', {'children': [('Treeitem.text', {})]})]
        with patch('tg_ascii.chat_separators.ImageTk.PhotoImage', return_value=Mock()):
            configure_chat_separators(root, style, {}, '#000000')
            name, layout = style.layout.call_args.args
            self.assertEqual(name, 'Chats.Treeview.Item')
            self.assertEqual(layout[0][1]['children'][-1][0], 'Tgas.ChatSeparator')
            configure_chat_separators(root, style, {'separator_inset': 50}, '#ffffff')
            self.assertEqual(style.layout.call_args.args[1][-1][0], 'Tgas.ChatSeparator')
            configure_chat_separators(root, style, {'separators': 'none'}, '#000000')
            self.assertNotIn('Tgas.ChatSeparator', str(style.layout.call_args.args[1]))
        self.assertEqual(style.element_create.call_count, 1)
