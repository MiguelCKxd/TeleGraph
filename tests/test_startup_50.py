"""Backwards-compatible compact snapshots. A stale service and missing posts are harmless."""
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import patch

from telethon import types
from tg_ascii.backend import Chat, Message
from tg_ascii import offline_store, news_feed
from tg_ascii.tl_codec import encode_record, decode_record


class Snapshot(TestCase):
    def test_existing_and_compact_records_round_trip_including_nondefault_values(self):
        chat = Chat(1, 'Name', 3, True, 'channel', archived=True, forum=True, member=False)
        msg = Message(8, 'Name', 'Text', '19:50', True, raw_text='', custom_emojis=((5, '🐈'),),
                      keyboard_applicable=False, protected=True, date=datetime(2026, 12, 14, tzinfo=timezone.utc))
        for item in (chat, msg):
            full = encode_record(item)
            compact = encode_record(item, compact=True)
            self.assertLess(len(compact), len(full))
            for record in (full, compact):
                after = json.loads(json.dumps(dict(record, future_field=7)))
                self.assertEqual(decode_record(type(item), after), item)
        # A non-default null, false or zero must not be discarded by truthiness.
        self.assertIs(encode_record(msg, compact=True)['keyboard_applicable'], False)
        self.assertIs(encode_record(chat, compact=True)['member'], False)
        with TemporaryDirectory() as root:
            offline_store.write(Path(root), 'a', [chat], [], {1: [msg]})
            self.assertEqual(offline_store.read(Path(root), 'a'), ([chat], [], {1: [msg]}))


class Sponsored(IsolatedAsyncioTestCase):
    async def test_watch_does_not_wait_for_stalled_sponsored_read(self):
        cancelled = asyncio.Event()

        async def slow(*args):
            try:
                await asyncio.Future()
            finally:
                cancelled.set()

        async def client(*args, **kwargs):
            msg = types.Message(8, types.PeerChannel(1), message='Local', date=datetime.now(timezone.utc))
            return SimpleNamespace(messages=[msg], chats=[])

        with patch.object(news_feed, '_sponsored', slow):
            page = await asyncio.wait_for(news_feed.news_page(client, 'added', sponsored_timeout=.01), 1)
        self.assertTrue(cancelled.is_set())
        self.assertEqual([r['id'] for r in page['rows']], [8])
        self.assertEqual(page['sponsored'], [])


class SavedSession(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from unittest.mock import AsyncMock, Mock
        from tg_ascii.desktop_service import DesktopService
        root = self.enterContext(TemporaryDirectory())
        self.client = Mock(session=SimpleNamespace(auth_key=SimpleNamespace(key=b'x' * 256)),
                           connect=AsyncMock(), disconnect=AsyncMock(),
                           is_user_authorized=AsyncMock(return_value=False))
        self.preview = Mock()

        def service():
            instance = DesktopService(root=root, client_factory=lambda *a, **k: self.client)
            instance.on_saved_session = self.preview
            self.addAsyncCleanup(instance.close)
            return instance

        self.service = service
        self.credentials = (12345, 'a' * 32)

    async def test_rejected_transport_key_stays_ineligible_across_restarts_until_signed_in(self):
        service = self.service()
        self.assertEqual(await service.connect(self.credentials), 'phone')
        self.preview.assert_called_once()
        self.preview.reset_mock()
        await service.close()
        restarted = self.service()
        self.client.connect.side_effect = ConnectionError()
        with self.assertRaises(ConnectionError):
            await restarted.connect(self.credentials)
        self.preview.assert_not_called()
        self.assertFalse(restarted.offline_start)
        self.client.connect.side_effect = None
        self.client.is_user_authorized.return_value = True
        restarted.backend = None
        with patch('tg_ascii.desktop_service.TelegramBackend') as backend, \
                patch('tg_ascii.pending_actions.attach'), patch('tg_ascii.recovery.Recovery.start'):
            from unittest.mock import AsyncMock
            backend.return_value.close = AsyncMock()
            self.assertEqual(await restarted.connect(self.credentials), 'ready')
        self.preview.assert_not_called()
        await restarted.close()
        self.client.is_user_authorized.return_value = False
        self.assertEqual(await self.service().connect(self.credentials), 'phone')
        self.preview.assert_called_once()

    async def test_preview_error_cannot_force_offline_authorization(self):
        self.preview.side_effect = OSError('optional view unavailable')
        service = self.service()
        self.assertEqual(await service.connect(self.credentials), 'phone')
        self.client.is_user_authorized.assert_awaited_once()
        self.assertFalse(service.offline_start)
