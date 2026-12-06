"""Exercise the phone API down to Telegram's final call, using a local test client."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from telethon import types
from tg_ascii.backend import Chat
from tg_ascii.telegram_actions import TelegramActions
from tg_ascii_mobile.core import Core


class ChatListDeletionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = Core(Path(folder.name), 'Android')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.backend = TelegramActions()
        self.client = self.backend.client = SimpleNamespace(
            delete_messages=AsyncMock(), get_entity=AsyncMock(return_value=types.User(17)))
        self.core.accounts = SimpleNamespace(current='fixture', services={'fixture': SimpleNamespace(backend=self.backend)})
        self.core.on_change = Mock()

    def history(self, peer, outgoing):
        def get_messages(chat, *, ids):
            self.assertEqual(chat, peer)
            ref = types.PeerUser(peer) if peer > 0 else types.PeerChat(-peer)
            def message(ident):
                return SimpleNamespace(id=ident, peer_id=ref, out=outgoing[ident])
            return [message(i) for i in ids] if isinstance(ids, list) else message(ids)
        self.client.get_messages = AsyncMock(side_effect=get_messages)

    async def test_private_received_single_and_mixed_revoke_once(self):
        self.history(17, {1: False, 2: True})
        await self.core.call('delete', {'peer':17, 'id':1, 'everyone':True, 'account':'fixture'})
        self.client.delete_messages.assert_awaited_once_with(17, [1], revoke=True)
        self.client.delete_messages.reset_mock()
        await self.core.call('delete_many', {'peer':17, 'ids':[1, 2, 1], 'everyone':False, 'account':'fixture'})
        self.client.delete_messages.assert_awaited_once_with(17, [1, 2], revoke=False)

    async def test_private_large_selection_preserves_all_ids(self):
        ids = list(range(1, 122))
        self.history(17, {i: bool(i % 2) for i in ids})
        await self.core.call('delete_many', {'peer':17, 'ids':ids, 'everyone':True, 'account':'fixture'})
        self.client.delete_messages.assert_awaited_once_with(17, ids, revoke=True)

    async def test_single_and_multiple_group_removals_use_telegram_rights(self):
        self.history(-17, {1: False, 2: True})
        self.client.get_entity.return_value = SimpleNamespace(creator=False, admin_rights=None)
        for method, params in [('delete', {'id':1}), ('delete_many', {'ids':[1, 2]})]:
            with self.assertRaises(ValueError):
                await self.core.call(method, dict(params, peer=-17, everyone=True, account='fixture'))
        self.client.delete_messages.assert_not_awaited()
        self.client.get_entity.return_value.admin_rights = SimpleNamespace(delete_messages=True)
        await self.core.call('delete', {'peer':-17, 'id':1, 'everyone':True, 'account':'fixture'})
        self.client.delete_messages.assert_awaited_once_with(-17, [1], revoke=True)

    async def test_old_account_is_rejected_before_fetch_or_delete(self):
        self.history(17, {1:False})
        for method, params in [('delete', {'id':1}), ('delete_many', {'ids':[1]})]:
            with self.assertRaisesRegex(ValueError, 'account'):
                await self.core.call(method, dict(params, peer=17, everyone=True, account='previous'))
        self.client.get_messages.assert_not_awaited()
        self.client.delete_messages.assert_not_awaited()

    async def test_list_photo_distinguishes_removed_unknown_and_unlisted(self):
        entity = SimpleNamespace(photo=SimpleNamespace(photo_id=910))
        known = Chat(1, 'Known', entity=entity)
        removed = Chat(2, 'Removed', entity=SimpleNamespace(photo=None))
        offline = Chat(3, 'Offline')
        self.core.chats = [known, removed, offline]
        rows = await self.core.api_chats()
        self.assertEqual([row['photo'] for row in rows], ['910', '0', None])
        outsider = Chat(1, 'External', entity=SimpleNamespace(photo=SimpleNamespace(photo_id=42)))
        self.assertEqual(self.core.chat_json(outsider)['photo'], '910')
        self.assertIsNone(self.core.chat_json(Chat(8, 'Unlisted', entity=entity))['photo'])
