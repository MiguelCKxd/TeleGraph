"""Offline Windows regressions. Real files and transfer code, synthetic document bytes."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
import queue
import tempfile
import threading
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import TelegramClient, types
from tg_ascii import desktop_downloads as dd
from tg_ascii.backend import TelegramBackend
from tg_ascii.fast_download import BLOCK_SIZE as BLOCK


class WindowsFiles(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / 'vídeo con espacios.mp4'
        self.path.write_bytes(b'original')
        self.tasks = []
        self.worker = NS(loop=asyncio.get_running_loop(), events=queue.SimpleQueue(), submit=self.submit)
        self.client = TelegramClient(None, 1, 'fixture')
        self.backend = TelegramBackend(self.client)
        self.client._call = self.request
        self.requested = []
        self.message = self.make_message(11)
        self.backend.media_message = AsyncMock(side_effect=lambda *args: self.message)
        self.app = NS(worker=self.worker, service=NS(backend=self.backend), ui_account='a', show_error=Mock())
        self.center = dd.DownloadCenter.__new__(dd.DownloadCenter)
        self.center.window, self.center.app = None, self.app
        self.queue = self.center.queue = dd.DownloadQueue(self.worker)
        self.app._download_center = self.center
        self.center.has_indicator = lambda: True
        self.center.update_indicator = Mock()
        self.enterContext(patch('tg_ascii.fast_download.worker_count_for', return_value=1))

    def make_message(self, doc):
        payload = types.Document(doc, 2, b'x', datetime.now(timezone.utc), 'video/mp4',
                                 2 * BLOCK, self.client.session.dc_id, [])
        return NS(id=5, media=payload, filename=self.path.name, protected=False)

    async def request(self, sender, req, **kwargs):
        self.requested.append(req.offset)
        return NS(bytes=bytes([req.location.id]) * req.limit)

    def submit(self, coro, ok, fail):
        async def run():
            try:
                result = await coro
            except Exception as error:
                self.worker.events.put((fail, error))
            else:
                self.worker.events.put((ok, result))
        task = asyncio.create_task(run())
        self.tasks.append(task)
        return task

    async def drain(self):
        await asyncio.wait_for(asyncio.gather(*self.tasks, return_exceptions=True), 5)
        while not self.worker.events.empty():
            callback, result = self.worker.events.get()
            callback(result)

    def start(self):
        return dd.enqueue(self.app, self.message, 7, self.path)

    async def paused(self):
        gate = asyncio.Event()
        async def interrupted(sender, req, **kwargs):
            if req.offset:
                gate.set()
                await asyncio.Event().wait()
            return await self.request(sender, req)
        self.client._call = interrupted
        job = self.start()
        await asyncio.wait_for(gate.wait(), 3)
        self.queue.pause(job)
        await self.drain()
        self.assertEqual(job.state, 'paused')
        self.assertEqual(job.partial_path.stat().st_size, BLOCK)
        self.client._call = self.request
        self.requested.clear()
        return job

    async def test_unrelated_partial_is_not_read_or_deleted(self):
        legacy = self.path.with_name('.' + self.path.name + '.tg-part')
        legacy.write_bytes(b'X' * BLOCK)
        job = self.start()
        await self.drain()
        self.assertEqual(job.state, 'done', job.error)
        self.assertEqual(self.requested, [0, BLOCK])
        self.assertEqual(self.path.read_bytes()[:1], bytes([11]))
        self.assertEqual(legacy.stat().st_size, BLOCK)

    async def test_resume_rechecks_document_even_if_size_and_message_match(self):
        job = await self.paused()
        self.message = self.make_message(22)
        self.queue.resume(job)
        await self.drain()
        self.assertEqual(job.state, 'done', job.error)
        self.assertEqual(self.requested, [0, BLOCK])
        self.assertEqual(set(self.path.read_bytes()), {22})

    async def test_same_document_resumes_at_verified_prefix(self):
        job = await self.paused()
        self.queue.resume(job)
        await self.drain()
        self.assertEqual(job.state, 'done', job.error)
        self.assertEqual(self.requested, [BLOCK])
        self.assertFalse(job.partial_path.exists())

    async def test_closing_while_pausing_cleans_after_writer_stops(self):
        entered = asyncio.Event()
        async def slow(sender, req, **kwargs):
            if req.offset:
                entered.set()
                await asyncio.Event().wait()
            return await self.request(sender, req)
        self.client._call = slow
        job = self.start()
        await asyncio.wait_for(entered.wait(), 3)
        self.queue.pause(job)
        self.queue.close()
        await self.drain()
        self.assertEqual(self.path.read_bytes(), b'original')
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    async def test_second_job_cannot_consume_first_jobs_partial(self):
        first = await self.paused()
        self.message = self.make_message(22)
        self.app.ui_account = 'b'
        second = self.start()
        await self.drain()
        self.assertEqual(second.state, 'done', second.error)
        self.assertEqual(set(self.path.read_bytes()), {22})
        self.assertNotEqual(first.partial_path, second.partial_path)
        self.assertTrue(first.partial_path.exists())
        self.queue.close()
        self.assertFalse(first.partial_path.exists())

    async def test_queue_pressure_does_not_evict_a_paused_job(self):
        job = await self.paused()
        with patch.object(dd, 'MAX_JOBS', 1):
            self.message = self.make_message(22)
            self.assertIsNone(self.start())
            self.app.show_error.assert_called_once()
        self.assertIn(job, self.queue.jobs)
        self.queue.close()
        self.assertFalse(job.partial_path.exists())

    async def save_as(self, copy):
        source = self.folder / 'source'
        source.write_bytes(b'new')
        job = NS(valid=lambda: True, path=source, name='file')
        with patch('tg_ascii.app_dialogs.filedialog.asksaveasfilename', return_value=str(self.path)), \
                patch.object(dd.shutil, 'copyfile', side_effect=copy):
            self.center.save_as(job)
            await self.drain()
        self.assertEqual(set(self.folder.iterdir()), {source, self.path})

    async def test_save_ignores_job_deleted_while_picker_is_open(self):
        source = self.folder / 'source'
        source.write_bytes(b'new')
        job = dd.Download(('a',), 'file', None, lambda: True, path=source, state='done')
        job.saved_identity = dd.file_identity(source)
        self.queue.jobs.append(job)
        def pick(**kwargs):
            self.queue.delete_file(job)
            return str(self.path)
        with patch('tg_ascii.app_dialogs.filedialog.asksaveasfilename', side_effect=pick):
            self.center.save_as(job)
            await self.drain()
        self.assertEqual(self.path.read_bytes(), b'original')
        self.assertFalse(self.tasks)

    async def test_full_disk_during_save_as_does_not_truncate_previous_file(self):
        def fail(src, dst):
            Path(dst).write_bytes(b'part')
            raise OSError('disk full')
        await self.save_as(fail)
        self.app.show_error.assert_called_once()
        self.assertEqual(self.path.read_bytes(), b'original')

    async def test_save_as_copies_off_ui_thread(self):
        caller, threads = threading.get_ident(), []
        def copy(src, dst):
            threads.append(threading.get_ident())
            Path(dst).write_bytes(Path(src).read_bytes())
        await self.save_as(copy)
        self.assertEqual(self.path.read_bytes(), b'new')
        self.assertEqual(len(threads), 1)
        self.assertNotEqual(caller, threads[0])
