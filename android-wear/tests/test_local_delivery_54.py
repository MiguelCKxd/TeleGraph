"""Large SSE snapshots, opening from memory and account-scoped folder reads."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from telethon import types
from tg_ascii.backend import Message
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.event_queue import EventQueue, MAX_EVENT_BYTES, unpack_event, wire_event
from tg_ascii_mobile.server import Server


def large_rows():
    # A single non-BMP character changes the storage cost of the entire JSON string.
    return [{'id': i, 'preview': ('https://example.org/article/' * 40) + ('🍎' if i == 7 else '')}
            for i in range(1500)]


class LocalDelivery54(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.core = Core(Path(directory.name), 'iOS')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.core.siri_vocabulary.sync = Mock()
        self.core.schedule_save = Mock()
        self.core.stage = 'ready'
        self.backend = SimpleNamespace(folders=AsyncMock(), read=AsyncMock(), history=AsyncMock())
        self.core.accounts = SimpleNamespace(current='A', services={'A': SimpleNamespace(backend=self.backend)})

    async def test_heavy_unicode_chats_followed_by_history_survive_on_the_wire(self):
        text, wire = EventQueue(), EventQueue()
        wire.wire_format = True
        self.core.subscribers.update((text, wire))
        rows = large_rows()
        history = {'peer': 7, 'messages': [{'id': 42, 'text': 'A\u0085B\u2028C\u2029🍎'}]}
        plain = json.dumps({'type': 'chats', 'data': rows, 'account': 'A'}, ensure_ascii=False)
        self.assertGreater(sys.getsizeof(plain), MAX_EVENT_BYTES)
        self.assertLess(len(plain.encode()), MAX_EVENT_BYTES)
        self.core.emit_event('chats', rows)
        self.core.emit_event('history', history)
        self.assertNotIn(text, self.core.subscribers)
        self.assertIsNone(text.get_nowait())
        self.assertIn(wire, self.core.subscribers)
        self.assertEqual(wire.qsize(), 2)
        self.assertLessEqual(wire.pending_bytes, MAX_EVENT_BYTES)
        first = wire.get_nowait()
        self.assertTrue(first.startswith(b'\0'))
        self.assertEqual(unpack_event(first), plain.encode())
        self.assertEqual(json.loads(unpack_event(first))['data'], rows)
        self.assertEqual(json.loads(unpack_event(wire.get_nowait())),
                         {'type': 'history', 'data': history, 'account': 'A'})
        self.assertEqual(wire.pending_bytes, 0)
        self.assertEqual(unpack_event(plain), plain.encode())

    async def test_real_sse_writes_json_in_order_and_releases_queue(self):
        sent = []

        class Writer:
            def write(self, data):
                sent.append(data)

            async def drain(self):
                if len(sent) >= 3:
                    raise ConnectionResetError

        serve = asyncio.create_task(Server(self.core).events(Writer(), {'x-tg-token': self.core.token}, {}))
        self.addCleanup(serve.cancel)
        await asyncio.sleep(0)
        queue, = self.core.subscribers
        self.assertTrue(queue.wire_format)
        rows = large_rows()
        self.core.emit_event('chats', rows)
        self.core.emit_event('history', {'peer': 7, 'messages': []})
        await asyncio.wait_for(serve, 3)
        self.assertEqual(len(sent), 3)
        for packet in sent[1:]:
            self.assertTrue(packet.startswith(b'data: {') and packet.endswith(b'\n\n'))
        self.assertEqual(json.loads(sent[1][6:])['data'], rows)
        self.assertEqual(json.loads(sent[2][6:])['type'], 'history')
        self.assertFalse(self.core.subscribers)
        self.assertEqual(queue.pending_bytes, 0)

    async def test_wire_limits_and_lock_discard_the_backlog(self):
        for queue in (EventQueue(byte_limit=100), EventQueue(maxsize=1)):
            queue.wire_format = True
            self.core.subscribers = {queue}
            self.core.emit_event('message', 'x' * 200)
            self.core.emit_event('message', 'another')
            self.assertIsNone(queue.get_nowait())
            self.assertEqual(queue.pending_bytes, 0)
            self.assertNotIn(queue, self.core.subscribers)
        queue = EventQueue()
        queue.wire_format = True
        self.core.subscribers = {queue}
        self.core.emit_event('chats', large_rows())
        self.assertGreater(queue.pending_bytes, 0)
        self.core.locked = True
        self.core.emit_event('lock', True)
        self.core.emit_event('history', {'peer': 7, 'messages': [{'text': 'hidden'}]})
        self.assertEqual(queue.qsize(), 1)
        self.assertEqual(json.loads(unpack_event(queue.get_nowait())), {'type': 'lock', 'data': True, 'account': None})
        self.assertEqual(queue.pending_bytes, 0)
        self.assertEqual(wire_event('small'), b'small')

    async def test_cache_is_read_only_for_the_active_regular_chat(self):
        core = self.core
        core.open_peer = 7
        core.open_discussion = None
        core.histories = {7: [Message(42, 'A', 'Synthetic link https://example.org/', '12:00')]}
        core.api_open = AsyncMock()
        core.api_read = AsyncMock()
        core.emit = Mock()
        cached = await core.api_history_cached('A', 7)
        self.assertEqual(cached['peer'], 7)
        self.assertEqual([row['id'] for row in cached['messages']], [42])
        for owner, peer in (('B', 7), (None, 7), ('A', 8), ('A', '7'), ('A', True)):
            self.assertIsNone(await core.api_history_cached(owner, peer))
        for field, value in (('in_background', True), ('locked', True), ('stage', 'loading'),
                             ('open_discussion', ('A', 7, 42)), ('open_peer', None)):
            original = getattr(core, field)
            setattr(core, field, value)
            self.assertIsNone(await core.api_history_cached('A', 7))
            setattr(core, field, original)
        core.histories.clear()
        self.assertIsNone(await core.api_history_cached('A', 7))
        core.histories[7] = []
        self.assertIsNone(await core.api_history_cached('A', 7))
        core.history_fresh = {7: True}
        self.assertEqual((await core.api_history_cached('A', 7))['messages'], [])
        for method in (core.api_open, core.api_read, self.backend.read, self.backend.history):
            method.assert_not_awaited()
        core.emit.assert_not_called()

    async def test_folders_cached_only_and_single_flight_even_after_one_waiter_cancels(self):
        started, finish = asyncio.Event(), asyncio.Event()
        async def fetch():
            started.set()
            await finish.wait()
            return [types.DialogFilter(2, types.TextWithEntities('Friends', []), [], [], [], contacts=True)]
        self.backend.folders.side_effect = fetch
        self.assertEqual(await self.core.api_folders(refresh=False, account='A'), [])
        self.backend.folders.assert_not_awaited()
        reads = [asyncio.create_task(self.core.api_folders(refresh=True, account='A')) for _ in range(4)]
        await asyncio.wait_for(started.wait(), 1)
        self.assertEqual(await self.core.api_folders(refresh=False, account='A'), [])
        reads[0].cancel()
        with self.assertRaises(asyncio.CancelledError):
            await reads[0]
        finish.set()
        results = await asyncio.wait_for(asyncio.gather(*reads[1:]), 2)
        self.assertEqual([result[0]['title'] for result in results], ['Friends'] * 3)
        self.assertEqual(await self.core.api_folders(refresh=False, account='A'), results[0])
        self.backend.folders.assert_awaited_once()
        with self.assertRaises(ValueError):
            await self.core.api_folders(refresh=True, account='B')
        self.assertEqual(await self.core.api_folders(refresh=True, account='A'), results[0])
        self.assertEqual(self.backend.folders.await_count, 2)
