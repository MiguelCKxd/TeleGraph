"""Partial files must always be contiguous even when faster lanes arrive first."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
import shutil
import tempfile
import threading
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from telethon import TelegramClient, types
from tg_ascii import fast_download
from tg_ascii.backend import TelegramBackend


BLOCK = fast_download.BLOCK_SIZE


class ParallelDownloads(IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.part = Path(folder.name) / '.movie.part'
        self.path = Path(folder.name) / 'movie.bin'
        self.path.write_bytes(b'previous')
        self.content = b''.join(bytes([n + 1]) * BLOCK for n in range(8)) + b'last'
        self.client = TelegramClient(None, 1, 'fixture')
        self.document = types.Document(1, 2, b'x', datetime.now(timezone.utc), 'application/octet-stream',
                                       len(self.content), self.client.session.dc_id, [])
        self.backend = TelegramBackend(self.client)
        self.client._call = self.request
        self.calls = []
        self.closed = []
        self.enterContext(patch('tg_ascii.fast_download.worker_count_for', return_value=4))

    async def request(self, sender, req, **kwargs):
        self.calls.append(req.offset)
        return NS(bytes=self.content[req.offset:req.offset + req.limit])

    async def transfer(self, progress=None):
        return await self.backend.download_media(self.document, self.path, progress, partial_path=self.part)

    async def test_no_trailing_requests_exact_size_and_partial_last_block(self):
        for size in (8 * BLOCK, 8 * BLOCK + 4):
            self.document.size = size
            self.calls.clear()
            await self.transfer()
            self.assertEqual(self.path.read_bytes(), self.content[:size])
            self.assertEqual(sorted(self.calls), list(range(0, size, BLOCK)))
            self.assertFalse(self.part.exists())

    async def test_interrupted_out_of_order_writes_keep_only_verified_prefix_then_resume(self):
        self.part.write_bytes(self.content[:2 * BLOCK])
        later = asyncio.Event()

        async def broken(sender, req, **kwargs):
            if req.offset == 3 * BLOCK:
                await later.wait()
                raise ConnectionResetError()
            return await self.request(sender, req, **kwargs)

        def progress(current, total):
            if current >= 6 * BLOCK:
                later.set()

        self.client._call = broken
        with self.assertRaises(ConnectionResetError):
            await asyncio.wait_for(self.transfer(progress), 2)
        self.assertEqual(self.path.read_bytes(), b'previous')
        size = self.part.stat().st_size
        self.assertGreaterEqual(size, 2 * BLOCK)
        self.assertLessEqual(size, 3 * BLOCK)
        self.assertEqual(self.part.read_bytes(), self.content[:size])
        self.client._call = self.request
        self.calls.clear()
        await self.transfer()
        self.assertEqual(self.path.read_bytes(), self.content)
        self.assertEqual(min(self.calls), size)

    async def test_short_chunk_is_not_published_or_counted_as_progress(self):
        async def short(sender, req, **kwargs):
            if req.offset == BLOCK:
                return NS(bytes=b'truncated')
            return await self.request(sender, req, **kwargs)

        self.client._call = short
        with self.assertRaises(OSError):
            await self.transfer()
        self.assertEqual(self.path.read_bytes(), b'previous')
        self.assertLessEqual(self.part.stat().st_size, BLOCK)
        self.assertEqual(self.part.read_bytes(), self.content[:self.part.stat().st_size])

    async def test_restart_after_hard_stop_cannot_publish_a_sparse_file(self):
        # Snapshot exactly what a second process would see if the first died
        # without running any cleanup after all except block 1 had landed.
        root = self.path.parent
        source = root / 'live'
        source.mkdir()
        self.path = source / self.path.name
        self.part = source / self.part.name
        self.path.write_bytes(b'previous')
        self.part.write_bytes(self.content[:BLOCK])
        self.document.size = 5 * BLOCK
        ready = asyncio.Event()

        async def hold_first(sender, req, **kwargs):
            if req.offset == BLOCK:
                await asyncio.Event().wait()
            return await self.request(sender, req, **kwargs)

        def progress(current, total):
            if current == 4 * BLOCK:
                ready.set()

        self.client._call = hold_first
        task = asyncio.create_task(self.transfer(progress))
        try:
            await asyncio.wait_for(ready.wait(), 2)
            snapshot = shutil.copytree(source, root / 'snapshot')
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

        self.part = snapshot / self.part.name
        self.path = snapshot / self.path.name
        self.assertEqual(self.path.read_bytes(), b'previous')
        self.client._call = self.request
        self.backend = TelegramBackend(self.client)
        self.calls.clear()
        await self.transfer()
        self.assertIn(BLOCK, self.calls)
        self.assertEqual(self.path.read_bytes(), self.content[:self.document.size])

    async def test_double_cancel_joins_disk_workers_before_closing_and_rolling_back(self):
        entered, release = threading.Event(), threading.Event()
        real_factory = fast_download._write_at_factory

        def delayed(stream):
            write = real_factory(stream)

            def writer(offset, data):
                if offset == 0:
                    entered.set()
                    release.wait(3)
                    self.closed.append(stream.closed)
                write(offset, data)
            return writer

        with patch.object(fast_download, '_write_at_factory', delayed):
            task = asyncio.create_task(self.transfer())
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 2))
                task.cancel()
                await asyncio.sleep(.01)
                task.cancel()
                await asyncio.sleep(.025)
                self.assertFalse(task.done())
            finally:
                release.set()
                await asyncio.gather(task, return_exceptions=True)
        self.assertTrue(task.cancelled())
        self.assertEqual(self.closed, [False])
        self.assertEqual(self.part.stat().st_size, 0)
        self.assertEqual(self.path.read_bytes(), b'previous')

    async def test_overlong_partial_cannot_skip_a_file_of_exact_block_size(self):
        self.document.size = 8 * BLOCK
        self.part.write_bytes(b'x' * (8 * BLOCK + 10))
        await self.transfer()
        self.assertEqual(self.path.read_bytes(), self.content[:self.document.size])

    async def test_disconnect_before_sender_is_borrowed_keeps_original_network_error(self):
        async def offline(dc_id):
            raise ConnectionResetError('offline')

        self.document.dc_id = 2
        self.client._borrow_exported_sender = offline
        with self.assertRaises(ConnectionResetError):
            await self.transfer()
        self.assertEqual(self.part.stat().st_size, 0)
        self.assertEqual(self.path.read_bytes(), b'previous')
