"""A failed or cancelled Save As must not truncate an existing document."""
import asyncio
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

from tg_ascii import desktop_downloads as downloads


class SaveAsTests(IsolatedAsyncioTestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = root / 'source.bin'
        self.target = root / 'target.bin'
        self.source.write_bytes(b'new')
        self.target.write_bytes(b'old')
        self.job = NS(path=self.source, valid=Mock(return_value=True), name='test')
        self.center = downloads.DownloadCenter.__new__(downloads.DownloadCenter)
        self.center.window = None
        self.center.app = NS(worker=NS(submit=self.submit), show_error=Mock())
        self.task = None
        self.enterContext(patch('tg_ascii.app_dialogs.filedialog.asksaveasfilename',
                                return_value=str(self.target)))

    def submit(self, coro, ok, error):
        async def run():
            try:
                ok(await coro)
            except Exception as exc:
                error(exc)
        self.task = asyncio.create_task(run())

    async def test_disk_full_does_not_replace_destination(self):
        def short_copy(source, destination):
            Path(destination).write_bytes(b'n')
            raise OSError('disk full')
        with patch.object(downloads.shutil, 'copyfile', side_effect=short_copy):
            self.center.save_as(self.job)
            if self.task is not None:
                await self.task
        self.assertEqual(self.target.read_bytes(), b'old')
        self.assertEqual(set(self.target.parent.iterdir()), {self.source, self.target})
        self.center.app.show_error.assert_called_once()

    async def test_copy_off_tk_and_recheck_after_account_change(self):
        thread = threading.get_ident()
        copied = []
        def copy(source, destination):
            copied.append(threading.get_ident())
            Path(destination).write_bytes(b'new')
            self.job.valid.return_value = False
        with patch.object(downloads.shutil, 'copyfile', side_effect=copy):
            self.center.save_as(self.job)
            if self.task is not None:
                await self.task
        self.assertEqual(len(copied), 1)
        self.assertNotEqual(copied[0], thread)
        self.assertEqual(self.target.read_bytes(), b'old')
        self.assertEqual(set(self.target.parent.iterdir()), {self.source, self.target})

    async def test_cancel_during_copy_waits_for_cleanup_without_commit(self):
        entered, release = threading.Event(), threading.Event()
        def copy(source, destination):
            entered.set()
            release.wait(1)
            Path(destination).write_bytes(b'new')
        with patch.object(downloads.shutil, 'copyfile', side_effect=copy):
            self.center.save_as(self.job)
            try:
                self.assertIsNotNone(self.task)
                self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                self.task.cancel()
                await asyncio.sleep(0)
            finally:
                release.set()
            with self.assertRaises(asyncio.CancelledError):
                await self.task
        self.assertEqual(self.target.read_bytes(), b'old')
        self.assertEqual(set(self.target.parent.iterdir()), {self.source, self.target})

    async def test_accepted_copy_commits(self):
        self.center.save_as(self.job)
        if self.task is not None:
            await self.task
        self.assertEqual(self.target.read_bytes(), b'new')
        self.assertEqual(self.source.read_bytes(), b'new')
        self.assertEqual(set(self.target.parent.iterdir()), {self.source, self.target})
