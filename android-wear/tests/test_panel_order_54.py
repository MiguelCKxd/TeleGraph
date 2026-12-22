"""Swapping two panes is independent of the width, the visible sections and the chat."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

from tg_ascii.preferences import Preferences
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.presentation import validated


class PanelOrder(IsolatedAsyncioTestCase):
    async def test_layout_round_trip(self):
        for invalid in (None, '', 'false', 1, [], {}):
            self.assertIs(validated({'swap_panels': invalid})['swap_panels'], False)
        for platform in ('Android', 'iOS'):
            with self.subTest(platform=platform), TemporaryDirectory() as directory:
                core = Core(Path(directory), platform)
                core.loop.close()
                core.loop = asyncio.get_running_loop()
                core.prefs = Preferences(core.root)
                core.accounts = SimpleNamespace(current='fixture', entries={'fixture': {}}, services={})
                core.stage = 'ready'
                core.keep_connected = Mock()
                core.publish_wear_appearance = Mock()
                self.assertFalse(core.appearance()['presentation']['swap_panels'])
                await core.api_appearance({'side_width': 317, 'presentation_changes': {
                    'split_sections': 'chats,settings'}}, account='fixture')
                for swapped in (True, False):
                    await core.api_appearance({'presentation_changes': {'swap_panels': swapped}}, account='fixture')
                    look = await core.api_native_look()
                    self.assertIs(look['presentation']['swap_panels'], swapped)
                    self.assertEqual(set(look['presentation']['split_sections'].split(',')), {'settings', 'chats'})
                    self.assertEqual(core.appearance()['side_width'], 317)
                await core.api_appearance({'presentation_changes': {'swap_panels': True}}, account='fixture')
                await core.api_appearance({'side_width': 0}, account='fixture')
                self.assertTrue(core.appearance()['presentation']['swap_panels'])
