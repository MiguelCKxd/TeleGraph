"""List data and preferences, independent of the installed account and the device."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from tg_ascii.preferences import Preferences
from tg_ascii_mobile.core import Core, verification_icon
from tg_ascii_mobile.presentation import DEFAULTS, validated


class ListAppearance(unittest.IsolatedAsyncioTestCase):
    async def test_order_and_style_round_trip_without_affecting_the_other_appearance_options(self):
        with TemporaryDirectory() as root:
            core = Core(Path(root), 'iOS')
            core.loop.close()
            core.loop = asyncio.get_running_loop()
            core.prefs = Preferences(core.root)
            core.accounts = SimpleNamespace(current='fixture', services={}, entries={'fixture': {}})
            core.stage = 'ready'
            core.keep_connected = Mock()
            core.apply_settings_changes = AsyncMock()
            core.publish_wear_appearance = Mock()
            requested = dict(tab_order='news,calls,chats,settings', tab_style='custom', tab_search=True,
                             tab_labels=False, tab_color='#e732bd', telegram_blur=True, peer_colors=False,
                             pinned_background=True, top_gradient=True, list_size=121, list_avatar_size=75)
            await core.api_appearance({'presentation': requested}, account='fixture')
            await core.api_appearance({'presentation_changes': {'archive_row': False}}, account='fixture')
            actual = core.appearance()['presentation']
            self.assertEqual({key: actual[key] for key in requested}, requested)
            self.assertFalse(actual['archive_row'])
            reset = await core.api_appearance({'presentation': {}}, account='fixture')
            self.assertEqual(reset['presentation'], DEFAULTS)
            self.assertFalse(reset['presentation']['pinned_background'])
            self.assertFalse(reset['presentation']['tab_search'])
            self.assertEqual(reset['presentation']['tab_style'], 'current')
            self.assertTrue(reset['presentation']['peer_colors'])

    def test_bad_values_and_duplicate_ids_revert_to_the_safe_order(self):
        for value in (None, {}, 1, 'chats,chats', 'chats,settings,', 'chats,unknown', 'news,calls', 's' * 1000):
            self.assertEqual(validated({'tab_order': value})['tab_order'], '')
        self.assertEqual(validated({'tab_order': 'settings,news'})['tab_order'], 'settings,news')
        self.assertEqual(validated({'tab_order': 'chats,contacts'})['tab_order'], 'chats,contacts')
        invalid = dict(pinned_background='yes', top_gradient=1, tab_search=2, telegram_blur=1, tab_labels=0,
                       tab_color='url(example)', tab_style='system', peer_colors='no')
        self.assertEqual(validated(invalid), DEFAULTS)

    def test_third_party_badge_preserves_document_identity_and_is_not_a_check_mark(self):
        for value in (0, -1, True, 2 ** 63, '', None):
            self.assertIsNone(verification_icon(SimpleNamespace(verified=True, bot_verification_icon=value)))
        self.assertIsNone(verification_icon(None))
        self.assertEqual(verification_icon(SimpleNamespace(bot_verification_icon=2 ** 63 - 1)), '9223372036854775807')
