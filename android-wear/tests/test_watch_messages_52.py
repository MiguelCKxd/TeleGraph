"""Both Apple Watch transports share limits, freshness and entity handling."""
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon import types as t
from tg_ascii_mobile.watch_messages import can_edit, metadata, perform


class WatchMessageTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.row = NS(id=5, peer_id=t.PeerUser(7), media=None, out=True, message='😀 pie', chat=None,
                      date=datetime.now(UTC), entities=[t.MessageEntityBold(3, 3)])
        self.client = NS(_self_id=9, get_messages=AsyncMock(return_value=self.row),
                         edit_message=AsyncMock(), download_media=AsyncMock(return_value=b'hello'))
        self.request = dict(op='message_edit', peer=7, id=5, original='😀 pie', text='otro 😀 pie')

    async def perform(self, restricted=False):
        return await perform(self.client, self.request, lambda: None, lambda _: restricted)

    async def test_preserve_telegram_offsets_and_original_entities(self):
        self.assertTrue(metadata(self.row, 7, self.client)['editable'])
        self.assertEqual(await self.perform(), {'ok': True})
        entity = self.client.edit_message.await_args.kwargs['formatting_entities'][0]
        self.assertEqual((entity.offset, entity.length), (8, 3))
        self.assertEqual(self.row.entities[0].offset, 3)

    async def test_reject_stale_wrong_peer_or_restricted_edit(self):
        with self.assertRaises(ValueError):
            await self.perform(restricted=True)
        self.row.message = 'Updated'
        with self.assertRaises(ValueError):
            await self.perform()
        self.row.message = self.request['original']
        self.row.peer_id = t.PeerUser(10)
        with self.assertRaises(ValueError):
            await self.perform()
        self.client.edit_message.assert_not_awaited()

    async def test_no_secret_requests(self):
        self.request['peer'] = -2_000_000_000_001
        with self.assertRaises(ValueError):
            await self.perform()
        self.client.get_messages.assert_not_awaited()

    async def test_ttl_protected_oversized_and_normal_previews(self):
        self.request['op'] = 'message_thumbnail'
        size = t.PhotoSize('m', 180, 90, 10000)
        self.row.media = t.MessageMediaPhoto(photo=NS(sizes=[size]))
        self.assertEqual(await self.perform(), {'image': 'aGVsbG8='})
        self.assertIs(self.client.download_media.await_args.kwargs['thumb'], size)
        self.client.download_media.reset_mock()
        size.size = 50000
        self.assertEqual(await self.perform(), {})
        size.size = 200
        self.row.media.ttl_seconds = 5
        self.assertEqual(await self.perform(), {})
        self.row.media.ttl_seconds = None
        self.row.noforwards = True
        self.assertFalse(metadata(self.row, 7, self.client)['editable'])
        self.assertNotIn('edit_caption', metadata(self.row, 7, self.client))
        self.assertEqual(await self.perform(), {})
        self.client.download_media.assert_not_awaited()

    async def test_account_changed_before_mutation(self):
        check = Mock(side_effect=[None, PermissionError()])
        with self.assertRaises(PermissionError):
            await perform(self.client, self.request, check, lambda _: False)
        self.client.edit_message.assert_not_awaited()

    async def test_saved_messages_and_expiry(self):
        self.row.date -= timedelta(days=100)
        self.assertTrue(can_edit(self.row, 9, self.client))
        self.assertFalse(can_edit(self.row, 7, self.client))
        self.row.out = False
        self.assertFalse(can_edit(self.row, 9, self.client))
