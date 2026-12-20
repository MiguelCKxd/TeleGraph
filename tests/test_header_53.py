"""Cross-client state for the 5.3 chat header, using synthetic profiles only."""
import asyncio
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import time
import unittest
from unittest.mock import Mock

from tg_ascii.preferences import Preferences
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.presentation import validated


class Header(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.core = core = Core(Path(directory.name), 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        core.prefs = Preferences(core.root)
        self.user = NS(id=12, emoji_status=NS(document_id=9123456789123456789, until=None))
        self.backend = NS(client=Mock(), account_profile=NS(user=self.user))
        core.accounts = NS(current='a', services={'a': NS(backend=self.backend)}, entries={'a': {'user_id': 12},
            'b': {'user_id': 34}}, failures={}, labels={'a': 'Alice', 'b': 'Bob'})
        core.locked = False
        core.emit = Mock()

    async def test_preference_migration_persistence_and_independent_gradients(self):
        default = validated({})
        self.assertEqual(default['list_title_mode'], 'app')
        self.assertTrue(default['list_status'])
        self.assertFalse(default['chat_top_gradient'])
        self.assertEqual(validated({'list_title_mode': 'bad'})['list_title_mode'], 'app')
        core = self.core
        saved = await core.api_appearance({'presentation': {'list_title': ' My\n title ', 'top_gradient': True}})
        self.assertEqual(saved['presentation']['list_title_mode'], 'custom')
        self.assertFalse(saved['presentation']['chat_top_gradient'])
        for mode in ('app', 'chats', 'account', 'custom'):
            changed = {'list_title_mode': mode, 'list_status': False, 'chat_top_gradient': True}
            await core.api_appearance({'presentation_changes': changed})
            options = core.appearance()['presentation']
            self.assertEqual(options['list_title'], 'My title')
            self.assertTrue(options['top_gradient'])
            self.assertEqual({key: options[key] for key in changed}, changed)

    async def test_only_active_unlocked_profile_and_no_requests(self):
        core = self.core
        current, other = core.account_list()
        self.assertEqual(current['emoji_status'], '9123456789123456789')
        self.assertNotIn('emoji_status', other)
        core.locked = True
        self.assertNotIn('emoji_status', core.account_list()[0])
        core.locked = False
        self.user.id = 34
        self.assertFalse(any('emoji_status' in item for item in core.account_list()))
        self.assertFalse(self.backend.client.mock_calls)

    async def test_events_respect_account_identity_clear_and_expiry(self):
        core = self.core
        core.on_change('b', 'emoji_status', (12, None))
        self.assertIsNotNone(self.user.emoji_status)
        core.on_change('a', 'emoji_status', (34, None))
        self.assertIsNotNone(self.user.emoji_status)
        until = int(time.time()) + 600
        core.on_change('a', 'emoji_status', (12, NS(document_id=42, until=until)))
        core.emit.assert_any_call('accounts', core.account_list())
        self.assertEqual(core.account_list()[0]['emoji_status_until'], until)
        self.user.emoji_status.until = int(time.time()) - 1
        self.assertNotIn('emoji_status', core.account_list()[0])
        core.on_change('a', 'emoji_status', (12, None))
        self.assertIsNone(self.user.emoji_status)
        self.assertNotIn('emoji_status', core.account_list()[0])
