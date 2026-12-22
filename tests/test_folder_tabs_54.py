"""Folder gestures have no Telegram effects until a specific action is confirmed."""
import asyncio
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Record
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon import functions
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.presentation import validated
if __package__:
    from .test_folder_editor import FakeTelegram, ANA, BRUNO, FAMILY_FOLDER, WORK_FOLDER
else:
    from test_folder_editor import FakeTelegram, ANA, BRUNO, FAMILY_FOLDER, WORK_FOLDER


class FolderTabs(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.core = core = Core(Path(directory.name), 'Android')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        self.service = service = FakeTelegram()
        core.accounts = Record(current='one', entries=[], services={'one': Record(backend=service)})
        core.on_change = core.schedule_save = Mock()
        core.visible_chat_rows = Mock(return_value=[])
        core.chats = [Record(id=i, kind='user', contact=False, archived=False, muted=False,
                             unread=1, unread_mark=False) for i in [ANA, BRUNO, 777]]
        service.mark_read = AsyncMock()
        service.mute_chat = AsyncMock(return_value=True)
        service.premium_enabled = AsyncMock(return_value=False)
        self.folders = await core.api_folders(account='one')

    def test_preferences(self):
        for mode in ('actions', 'mixed', 'folders', 'telegram_android', None, 'auto', []):
            value = validated({'chat_swipe_mode': mode})['chat_swipe_mode']
            self.assertEqual(value, mode if mode in ('mixed', 'folders', 'telegram_android') else 'actions')

    async def test_order_and_legacy_clients(self):
        self.assertEqual(self.folders[0]['unread_count'], 2)
        self.assertFalse(self.folders[0]['can_share'])
        reorder = self.core.api_reorder_folders
        with self.assertRaisesRegex(ValueError, 'Premium'):
            await reorder([WORK_FOLDER, 0, FAMILY_FOLDER], 'one')
        self.service.premium_enabled.return_value = True
        result = await reorder([WORK_FOLDER, 0, FAMILY_FOLDER], 'one')
        self.assertEqual(result[0]['all_chats'], 1)
        await reorder([FAMILY_FOLDER, WORK_FOLDER], 'one')
        self.assertEqual(self.service.folder_order, [FAMILY_FOLDER, 0, WORK_FOLDER])
        await reorder([FAMILY_FOLDER, WORK_FOLDER], 'one')
        for bad in ([0, 0, WORK_FOLDER], [True, FAMILY_FOLDER], [], [WORK_FOLDER, 7]):
            with self.assertRaises(ValueError):
                await reorder(bad, 'one')
        writes = [a for a in self.service.client.await_args_list
                  if isinstance(a.args[0], functions.messages.UpdateDialogFiltersOrderRequest)]
        self.assertEqual(len(writes), 2)

    async def test_read_respects_membership_and_new_arrivals(self):
        async def receive(peer, last):
            self.core.previews[peer] = {'id':last + 1}
        self.core.previews[ANA] = {'id':55}
        self.core.chats[1].unread = 0
        self.core.chats[1].unread_mark = True
        self.service.mark_read.side_effect = receive
        self.service.set_chat_unread = AsyncMock()
        result = await self.core.api_folder_bulk(WORK_FOLDER, 'read', 'one')
        self.assertEqual((result['done'], result['failed']), (2, 0))
        self.service.client.get_messages.assert_not_awaited()
        self.service.mark_read.assert_awaited_once_with(ANA, 55)
        self.service.set_chat_unread.assert_awaited_once_with(BRUNO, False)
        self.assertEqual(self.core.chats[0].unread, 1)
        self.assertEqual(self.core.chats[2].unread, 1)

    async def test_membership_changed(self):
        self.service.filters = deepcopy(self.service.filters)
        self.service.filters[1].include_peers.clear()
        with self.assertRaisesRegex(ValueError, 'Folder changed'):
            await self.core.api_folder_bulk(WORK_FOLDER, 'mute', 'one')
        self.service.mute_chat.assert_not_awaited()

    async def test_partial_and_repeat(self):
        self.service.mute_chat.side_effect = [True, False, True]
        result = await self.core.api_folder_bulk(WORK_FOLDER, 'mute', 'one')
        self.assertEqual((result['done'], result['failed']), (1, 1))
        result = await self.core.api_folder_bulk(WORK_FOLDER, 'mute', 'one')
        self.assertEqual(self.service.mute_chat.await_count, 3)
        self.assertTrue(result['folders'][0]['muted_all'])
        self.assertFalse(self.core.chats[2].muted)

    async def test_stop_on_account_change(self):
        async def change(*args):
            self.core.accounts.current = 'two'
        self.service.mute_chat.side_effect = change
        with self.assertRaises(ValueError):
            await self.core.api_folder_bulk(WORK_FOLDER, 'unmute', 'other')
        with self.assertRaises(ValueError):
            await self.core.api_folder_bulk(WORK_FOLDER, 'mute', 'one')
        self.service.mute_chat.assert_awaited_once()
