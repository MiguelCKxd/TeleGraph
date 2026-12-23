"""Resumable desktop exports with in-memory Telegram fixtures and no network."""
import asyncio
from pathlib import Path
import queue
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import TelegramClient, types
from tg_ascii import desktop_downloads as downloads
from tg_ascii.backend import TelegramBackend
from tg_ascii.fast_download import BLOCK_SIZE as BLOCK


class CheckpointTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.target = Path(self.enterContext(TemporaryDirectory())) / 'video.bin'
        self.target.write_bytes(b'original')
        self.client = TelegramClient(None, 1, 'fixture')
        self.backend = TelegramBackend(self.client)
        self.client._call = self.request
        self.backend.media_message = AsyncMock(side_effect=lambda *_: self.message)
        self.message = self.document(1)
        self.requests = []
        self.hold = asyncio.Event()
        self.enterContext(patch('tg_ascii.fast_download.worker_count_for', return_value=1))
        self.worker = NS(loop=asyncio.get_running_loop(), events=queue.SimpleQueue(),
                         submit=lambda coro, *_: asyncio.create_task(coro))
        self.manager = downloads.DownloadQueue(self.worker)
        self.addCleanup(self.manager.close)
        center = NS(queue=self.manager, has_indicator=lambda: True, update_indicator=Mock(), show=Mock())
        self.app = NS(_download_center=center, service=NS(backend=self.backend), ui_account='a',
                      show_error=Mock())

    def document(self, ident):
        media = types.Document(ident, 2, b'x', None, 'application/octet-stream',
                               2 * BLOCK, self.client.session.dc_id, [])
        return NS(id=10, media=media, filename='video.bin', protected=False)

    async def request(self, sender, req, **kwargs):
        self.requests.append(req.offset)
        if req.offset == BLOCK and not self.hold.is_set():
            self.hold.set()
            await asyncio.Event().wait()
        return NS(bytes=bytes([self.message.media.id]) * req.limit)

    async def finish(self):
        async with asyncio.timeout(3):
            while self.worker.events.empty():
                await asyncio.sleep(.001)
        fn, data = self.worker.events.get_nowait()
        fn(data)

    async def pause(self):
        job = downloads.enqueue(self.app, self.message, 10, self.target)
        await asyncio.wait_for(self.hold.wait(), 3)
        self.manager.pause(job)
        await self.finish()
        self.assertEqual(job.state, 'paused')
        self.assertEqual(job.partial_path.stat().st_size, BLOCK)
        self.assertEqual(self.target.read_bytes(), b'original')
        self.requests.clear()
        return job

    async def test_changed_media_on_resume_cannot_mix_two_documents(self):
        job = await self.pause()
        self.message = self.document(2)
        self.manager.resume(job)
        await self.finish()
        self.assertEqual(job.state, 'done')
        content = self.target.read_bytes()
        self.assertEqual((content[0], content[BLOCK]), (2, 2))
        self.assertEqual(self.requests, [0, BLOCK])
        self.assertTrue(content == b'\x02' * (2 * BLOCK))

    async def test_same_document_resumes_at_verified_prefix(self):
        job = await self.pause()
        self.manager.resume(job)
        await self.finish()
        self.assertEqual((job.state, self.requests), ('done', [BLOCK]))
        self.assertTrue(self.target.read_bytes() == b'\x01' * (2 * BLOCK))

    async def test_old_sibling_is_neither_imported_nor_deleted(self):
        other = self.target.with_name('.video.bin.tg-part')
        other.write_bytes(b'z' * BLOCK)
        self.hold.set()
        job = downloads.enqueue(self.app, self.message, 10, self.target)
        await self.finish()
        self.assertEqual(job.state, 'done')
        self.assertEqual(self.requests, [0, BLOCK])
        self.assertTrue(other.read_bytes() == b'z' * BLOCK)
        self.assertTrue(self.target.read_bytes() == b'\x01' * (2 * BLOCK))

    async def test_queue_closed_before_add_does_not_open_an_empty_window(self):
        self.manager.close()
        self.app._download_center.has_indicator = lambda: False
        with patch.object(downloads, 'center', return_value=self.app._download_center):
            self.assertIsNone(downloads.enqueue(self.app, self.message, 10, self.target))
        self.app._download_center.show.assert_not_called()

    async def test_duplicate_leaves_pause_resumable(self):
        job = await self.pause()
        duplicate = downloads.enqueue(self.app, self.message, 10, self.target)
        if duplicate is not job:
            await self.finish()
        self.assertIs(duplicate, job)
        self.app._download_center.show.assert_called_once()

    async def test_queue_pressure_cannot_evict_pause(self):
        job = await self.pause()
        with patch.object(downloads, 'MAX_JOBS', 1):
            with self.assertRaises(ValueError):
                self.manager.add(('b',), 'other', AsyncMock(), lambda: True)
        self.assertIn(job, self.manager.jobs)
        self.manager.cancel(job)
        self.assertFalse(job.partial_path.exists())

    async def test_shutdown_while_backend_is_rolling_back(self):
        job = downloads.enqueue(self.app, self.message, 10, self.target)
        await asyncio.wait_for(self.hold.wait(), 3)
        self.manager.close()
        await self.finish()
        self.assertEqual(self.target.read_bytes(), b'original')
        self.assertFalse(job.partial_path.exists())

    async def test_cancel_between_worker_and_tk_cannot_restore_paused_state(self):
        job = downloads.enqueue(self.app, self.message, 10, self.target)
        await asyncio.wait_for(self.hold.wait(), 3)
        self.manager.pause(job)
        async with asyncio.timeout(3):
            while self.worker.events.empty():
                await asyncio.sleep(.001)
        self.manager.cancel(job)
        await self.finish()
        self.assertEqual(job.state, 'cancelled')
        self.assertFalse(job.partial_path.exists())
