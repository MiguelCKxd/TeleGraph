"""3.5.1: the device's own font as an option, and text size 10 at start-up."""
import unittest
from unittest.mock import patch


class SystemFontTests(unittest.TestCase):
    def setUp(self):
        try:
            import tkinter as tk
            self.root = tk.Tk()
        except Exception as error:  # No display.
            self.skipTest(str(error))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def test_system_font_uses_the_platform_interface_face(self):
        from tg_ascii import typography
        platform_face = typography.tkfont.nametofont('TkDefaultFont', root=self.root).actual('family')
        typography.configure_fonts(self.root, 'Courier', 10)  # The app replaces TkDefaultFont...
        self.root._font_configuration = None
        with patch.object(typography.sys, 'platform', 'linux'):
            family = typography.configure_fonts(self.root, typography.SYSTEM_FONT, 10)
        self.assertEqual(family, platform_face)  # ...but the original platform face is remembered.
        self.root._font_configuration = None
        with patch.object(typography.sys, 'platform', 'darwin'):
            self.assertEqual(typography.system_family(self.root, ()), '.AppleSystemUIFont')
        with patch.object(typography.sys, 'platform', 'win32'):
            self.assertEqual(typography.system_family(self.root, ('Arial', 'Segoe UI')), 'Segoe UI')

    def test_start_up_screens_use_size_10_unless_chosen(self):
        from tg_ascii.preferences import validated_font_size
        self.assertEqual(validated_font_size({})['font_size'], 10)
        self.assertEqual(validated_font_size({'font_size': 12})['font_size'], 10)  # Old default.
        self.assertEqual(validated_font_size({'font_size': 14})['font_size'], 14)
        self.assertEqual(validated_font_size({'font_size': 12, 'font_size_chosen': True})['font_size'], 12)


class Translations351Tests(unittest.TestCase):
    def test_placeholders_that_repeat_english_are_replaced(self):
        from tg_ascii import i18n
        previous = i18n.get_language()
        try:
            for code in ('ja', 'zh-Hans', 'el', 'eu', 'gl', 'an'):
                i18n.set_language(code)
                for key in ('Pack unavailable.', 'Invalid folder link.', 'No suggestions available.'):
                    self.assertNotEqual(i18n.tr(key), key, (code, key))
        finally:
            i18n.set_language(previous)

    def test_phone_hint_is_translated(self):
        from tg_ascii import auth, i18n
        previous = i18n.get_language()
        try:
            i18n.set_language('fr')
            with self.assertRaises(ValueError) as caught:
                auth.normalize_phone('600 000 000')
            self.assertIn('indicatif', str(caught.exception))
        finally:
            i18n.set_language(previous)
