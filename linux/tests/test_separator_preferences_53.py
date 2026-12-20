"""Chat list separators are independent from buttons, menus and other dividers."""
import unittest
from tempfile import TemporaryDirectory

from tg_ascii.preferences import Preferences
from tg_ascii.interface_store import APPEARANCE_KEYS


class SeparatorPreferences(unittest.TestCase):
    def test_round_trip_and_validation(self):
        defaults = dict(separators='dashed', separator_intensity=10, separator_inset=0, separator_color='')
        chosen = dict(separators='solid', separator_intensity=0, separator_inset=160, separator_color='#f0a240')
        self.assertTrue(set(defaults).issubset(APPEARANCE_KEYS))
        invalid = dict(separators='other', separator_intensity=False, separator_inset=161, separator_color='red')
        self.assertEqual({k: Preferences.validated(invalid)[k] for k in defaults}, defaults)
        with TemporaryDirectory() as folder:
            prefs = Preferences(folder)
            prefs.save({'divider_color': '#eeeeee', **chosen})
            values = Preferences(folder).values
            self.assertEqual({key: values[key] for key in defaults}, chosen)
            self.assertEqual(values['divider_color'], '#eeeeee')
