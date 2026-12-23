"""Reordered and overlapping requests, with no network or private sessions."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon import types
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.download_manager import DownloadManager
from tg_ascii_mobile.media_queries import MediaQueries
from tg_ascii_mobile.server import Server


class OverlapTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.core = Core(Path(temporary.name), 'iOS')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.backend = NS(client=NS(get_entity=AsyncMock(return_value=NS())))
        self.core.accounts = NS(current='a', services={'a': NS(backend=self.backend), 'b': NS(backend=NS())})
        self.core.stage, self.core.emit = 'ready', Mock()
        self.start, self.release = asyncio.Event(), asyncio.Event()
        self.queries = MediaQueries()
        self.addAsyncCleanup(self.queries.close)
        doc = types.Document(8, 1, b'ref', datetime.now(timezone.utc), 'video/mp4', 8, 2, [])
        self.raw = NS(media=types.MessageMediaDocument(document=doc), file=NS(name='demo.mp4', size=8))
        self.backend.checked_message = AsyncMock(return_value=self.raw)

    async def pause(self):
        self.start.set()
        await asyncio.wait_for(self.release.wait(), 3)

    def query(self, number):
        return asyncio.create_task(self.queries.get('a', self.backend, 42, number))

    async def lookup(self, peer, *, ids):
        await self.pause()
        return [NS(id=i) for i in reversed(ids)]

    async def test_same_id_shared_even_after_dispatch(self):
        fetch = self.backend.client.get_messages = AsyncMock(side_effect=self.lookup)
        first = self.query(7)
        await asyncio.wait_for(self.start.wait(), 1)
        second = self.query(7)
        await asyncio.sleep(.04)
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await first
        self.release.set()
        self.assertEqual((await second).id, 7)
        fetch.assert_awaited_once_with(42, ids=[7])
        self.assertFalse(self.queries.reads)
        self.assertEqual((await self.query(7)).id, 7)
        self.assertEqual(fetch.await_count, 2)

    async def test_maximum_batch_and_cancellation(self):
        fetch = self.backend.client.get_messages = AsyncMock(side_effect=self.lookup)
        self.release.set()
        jobs = [self.query(i) for i in range(1, 103)]
        await asyncio.sleep(0)
        jobs[-1].cancel()
        await asyncio.gather(jobs.pop(), return_exceptions=True)
        self.assertEqual([x.id for x in await asyncio.gather(*jobs)], list(range(1, 102)))
        self.assertEqual(sorted(len(x.kwargs['ids']) for x in fetch.await_args_list), [1, 100])

    async def test_revoke_only_changed_item(self):
        self.backend.client.get_messages = AsyncMock(side_effect=self.lookup)
        stale, valid = self.query(3), self.query(4)
        await asyncio.wait_for(self.start.wait(), 1)
        self.queries.invalidate('b', 42, [4])
        self.queries.invalidate('a', 42, [3])
        self.release.set()
        with self.assertRaises(LookupError):
            await stale
        self.assertEqual((await valid).id, 4)

    async def test_video_open_concurrent_revoke_and_timeout(self):
        async def message(peer, ident, *args, **kwargs):
            if ident == 7:
                await self.pause()
            return self.raw, False

        self.core.media_message = message
        ranges = Server(self.core).video_ranges
        self.addCleanup(ranges.close)
        waiting = asyncio.create_task(ranges.source(42, 7, 'first'))
        await asyncio.wait_for(self.start.wait(), 1)
        other = await asyncio.wait_for(ranges.source(41, 3, 'second'), .6)
        ranges.revoke('a', 42, [7])
        self.release.set()
        with self.assertRaises(PermissionError):
            await waiting
        self.assertFalse(ranges.opening)
        self.assertEqual(list(ranges.views.values()), [other])
        def iterator(data):
            return NS(__anext__=AsyncMock(side_effect=[data]), close=AsyncMock())
        download = self.backend.client.iter_download = Mock(side_effect=[
            iterator(TimeoutError()), iterator(b'original')])
        self.assertEqual(await ranges.fetch(other, 0), b'original')
        self.assertEqual(download.call_count, 2)

    async def test_failed_story_is_retryable(self):
        server = Server(self.core)
        async def fail():
            raise ConnectionError
        task = asyncio.create_task(fail())
        task.expiry = Mock()
        server.story_downloads[7] = task
        with self.assertRaises(ConnectionError):
            await server.story_download(NS(), 7, task)
        self.assertNotIn(7, server.story_downloads)
        task.expiry.cancel.assert_called_once()

    async def test_delayed_header_does_not_change_other_account(self):
        async def full(request):
            await self.pause()
            return NS(full_chat=NS(slowmode_seconds=30, slowmode_next_send_date=None))
        self.backend.client = AsyncMock(side_effect=full)
        channel = types.Channel(id=5, title='fixture', photo=types.ChatPhotoEmpty(),
                                date=datetime.now(timezone.utc), megagroup=True, slowmode_enabled=True, access_hash=3)
        self.backend.chat_header = AsyncMock(return_value=dict(activity_entity=channel))
        reading = asyncio.create_task(self.core.refresh_header(42))
        await asyncio.wait_for(self.start.wait(), 1)
        self.core.accounts.current = 'b'
        self.release.set()
        await reading
        self.assertFalse(getattr(self.core, '_send_rules', {}))
        self.core.emit.assert_not_called()

    async def test_view_and_save_share_original_and_reject_truncation(self):
        async def transfer(media, path, **kwargs):
            await self.pause()
            path.write_bytes(b'original')
            return path
        self.core.media_message = AsyncMock(return_value=(self.raw, False))
        self.core.open_file_with_system = AsyncMock()
        self.backend.download_media = AsyncMock(side_effect=transfer)
        viewer = asyncio.create_task(self.core.media_file(42, 7, False))
        await asyncio.wait_for(self.start.wait(), 1)
        manager = DownloadManager(self.core)
        self.addAsyncCleanup(manager.close)
        job = manager.jobs[manager.start(42, 7, 'a')['id']]
        await asyncio.sleep(.04)
        self.release.set()
        await viewer
        await asyncio.wait_for(job.task, 2)
        self.assertEqual(job.state, 'ready')
        self.backend.download_media.assert_awaited_once()
        job.path.write_bytes(b'x')
        result = await manager.open(job.id, 'file', 'a')
        self.assertFalse(result['opened'])
        self.assertEqual(job.state, 'failed')
        self.core.open_file_with_system.assert_not_awaited()
