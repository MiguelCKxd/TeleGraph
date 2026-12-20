import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from telethon import functions, types
from tg_ascii.bot_apps import origin, launch, public_link


class DesktopMiniApps(unittest.IsolatedAsyncioTestCase):
    def test_external_only_links_to_public_bot(self):
        user = types.User(1, username='SampleBot', bot=True, bot_has_main_app=True)
        self.assertEqual(public_link(user), 'https://t.me/SampleBot?startapp')
        user.username = 'other.example/path'
        self.assertIsNone(public_link(user))
        user.username = None
        user.usernames = [types.Username('OldBot', active=False), types.Username('ActiveBot', active=True)]
        self.assertEqual(public_link(user), 'https://t.me/ActiveBot?startapp')
        user.deleted = True
        self.assertIsNone(public_link(user))
        for url in ['https://localhost/', 'http://remote.example/', 'https://127.0.0.1/',
                    'https://user:pass@remote.example/', 'https://test.local/']:
            with self.assertRaises(ValueError):
                origin(url)

    async def test_check_current_bot_and_main_app_before_launching(self):
        user = types.User(10, username='SampleBot', bot=True, bot_has_main_app=True, access_hash=100)
        client = AsyncMock(return_value=SimpleNamespace(url='https://test.example/app'))
        client.get_entity.return_value = user
        await launch(client, 10, True)
        self.assertIsInstance(client.await_args.args[0], functions.messages.RequestMainWebViewRequest)
        with self.assertRaises(ValueError):
            await launch(client, 11, True)
        user.bot_has_main_app = False
        with self.assertRaises(ValueError):
            await launch(client, 10, True)
        self.assertEqual(client.await_count, 1)
