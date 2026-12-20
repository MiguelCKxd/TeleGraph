"""Android reads the appearance before the async settings request has returned."""
import json
from pathlib import Path
import re
import unittest

from tg_ascii_mobile.presentation import DEFAULTS


class InitialAppearanceTests(unittest.TestCase):
    def test_all_initial_controls_have_the_same_default_as_the_core(self):
        kotlin = (Path(__file__).resolve().parents[1] / 'native/android/App/TGSettings.kt').read_text()
        defaults = kotlin.partition('private val PRESENTATION_DEFAULTS:')[2].partition('\n)')[0]
        initial = {key: json.loads(value) for key, value in
                   re.findall(r'"(\w+)" to ("[^"]*"|true|false|\d+)', defaults)}
        composition = kotlin.partition('private fun composition()')[2].partition('private fun swipes()')[0]
        controls = set(re.findall(r'(?:choose|number|toggle|shown)\("(\w+)"', composition))
        self.assertTrue({'list_avatar_size', 'archive_row'}.issubset(controls))
        self.assertNotIn('PRESENTATION_DEFAULTS.getValue(', kotlin)
        for key in sorted(controls):
            with self.subTest(key=key):
                self.assertIn(key, initial)
                self.assertEqual(initial[key], DEFAULTS[key])
                self.assertIs(type(initial[key]), type(DEFAULTS[key]))
