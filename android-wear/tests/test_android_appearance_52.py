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

class TitleColourTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_title_survives_solid_and_gradient_accent_until_reset(self):
        import asyncio
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import Mock
        from tg_ascii.preferences import Preferences
        from tg_ascii_mobile.core import Core

        with TemporaryDirectory() as directory:
            core = Core(Path(directory), "Android")
            core.loop.close()
            core.loop = asyncio.get_running_loop()
            core.prefs = Preferences(core.root)
            core.accounts = SimpleNamespace(current="fixture", entries={"fixture": {}}, services={})
            core.stage = "ready"
            core.keep_connected = Mock()
            core.publish_wear_appearance = Mock()
            await core.api_appearance({"presentation_changes": {"title_color": "#fe14ad"}}, account="fixture")
            for end in ("", "#ef2345"):
                core.prefs.save({"accent_color": "#10a3ed", "accent_end_color": end})
                look = await core.api_native_look()
                self.assertEqual(look["presentation"]["title_color"], "#fe14ad")
                self.assertEqual(look["strong"], "#10a3ed")
                self.assertEqual("accent" in look.get("gradients", {}), bool(end))
            await core.api_appearance({"presentation_changes": {"title_color": ""}}, account="fixture")
            reset = await core.api_native_look()
            self.assertEqual(reset["presentation"]["title_color"], "")
            self.assertEqual(reset["strong"], "#10a3ed")
            self.assertEqual(reset["gradients"]["accent"], look["gradients"]["accent"])
            self.assertEqual(core.prefs.values["accent_end_color"], "#ef2345")
