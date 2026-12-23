"""Wear OS local history through the actual core with an isolated fake transport."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from tg_ascii.backend import Message
from tg_ascii_mobile.core import Core


class OlderTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.core = Core(Path(self.enterContext(TemporaryDirectory())), 'Wear OS')
        self.addCleanup(self.core.loop.close)
        self.backend = NS(client=NS(get_messages=AsyncMock()), message=lambda row: row,
                          resolve_missing_senders=AsyncMock(), read_max={})
        self.core.accounts = NS(current='a', services={'a': NS(backend=self.backend)})
        self.core.stage = 'ready'
        self.core.watch_forum = AsyncMock(return_value=False)

    async def older(self, before=40):
        return await self.core.call('watch', dict(request=dict(op='messages', account='a', peer=7, before=before)))

    async def test_full_service_page_is_not_end_of_wear_history(self):
        self.backend.client.get_messages.side_effect = [
            [Message(i, '', 'test', '', service=True, protected=i == 15) for i in range(39, 14, -1)],
            [Message(14, '', 'older', '')]]
        page = await self.older()
        self.assertEqual([m['id'] for m in page], list(range(15, 40)))
        self.assertTrue(all(m['service'] for m in page))
        self.assertEqual(page[0]['text'], '🔒')
        first, = await self.older(page[0]['id'])
        self.assertEqual(first['text'], 'older')

    async def test_edit_delete_and_read_while_resolving_senders(self):
        self.backend.client.get_messages.return_value = [Message(i, '', 'old', '', outgoing=True) for i in (38, 37, 36)]
        async def resolve(rows):
            self.core.record_history_change(7, 'delete', [37])
            self.core.record_history_change(7, 'edit', Message(38, '', 'new', ''))
            self.core.record_history_change(7, 'read', 36)
        self.backend.resolve_missing_senders.side_effect = resolve
        rows = await self.older()
        self.assertEqual([(m['id'], m['text'], m['read']) for m in rows], [(36, 'old', True), (38, 'new', False)])
        self.assertFalse(self.core.history_requests)

    async def test_no_sender_query_after_switch_during_page_read(self):
        async def change(*args, **kwargs):
            self.core.locked = True
            return [Message(39, '', 'old', '')]
        self.backend.client.get_messages.side_effect = change
        with self.assertRaises(PermissionError):
            await self.older()
        self.backend.resolve_missing_senders.assert_not_awaited()
        self.assertFalse(self.core.history_requests)

    async def test_apple_companion_still_filters_service_rows(self):
        self.core.system = 'iOS'
        self.backend.client.get_messages.return_value = [Message(39, '', 'test', '', service=True)]
        self.assertEqual(await self.older(), [])
