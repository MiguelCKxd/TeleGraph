"""3.5.1: desktop download pause, resume, remove and delete_file."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest

from tg_ascii.desktop_downloads import DownloadQueue


class FakeWorker:
    def __init__(self, loop):
        self.loop = loop
        self.events = NS(put=lambda item: loop.call_soon_threadsafe(lambda: item[0](item[1])))

    def submit(self, coro, ok, err):
        task = self.loop.create_task(coro)
        task.add_done_callback(lambda t: ok(t.result()) if not t.cancelled() and not t.exception() else None)
        return task


class DesktopDownloadManagement351Tests(unittest.IsolatedAsyncioTestCase):
    async def test_pause_resume_remove_and_delete_file(self):
        loop = asyncio.get_running_loop()
        worker = FakeWorker(loop)
        queue = DownloadQueue(worker)
        self.addCleanup(queue.close)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / 'movie.mp4'
            part = root / '.movie.mp4.tg-part'
            started = asyncio.Event()
            gate = asyncio.Event()

            async def op(progress, retry):
                if not part.exists():
                    part.write_bytes(b'part1')
                    progress(5, 10)
                    started.set()
                    await gate.wait()
                dest.write_bytes(part.read_bytes() + b'part2')
                progress(10, 10)
                return dest

            job = queue.add(('a', 1, str(dest)), 'movie.mp4', op, lambda: True)
            job.partial_path = part
            await started.wait()
            queue.pause(job)
            await asyncio.sleep(0.02)
            self.assertEqual(job.state, 'paused')
            self.assertTrue(part.is_file())
            gate.set()
            queue.resume(job)
            for _ in range(50):
                if job.state == 'done':
                    break
                await asyncio.sleep(0.01)
            self.assertEqual(job.state, 'done')
            self.assertEqual(dest.read_bytes(), b'part1part2')

            # remove() removes from list without deleting file on disk.
            queue.remove(job)
            self.assertNotIn(job, queue.jobs)
            self.assertTrue(dest.is_file())

            # delete_file() removes file on disk and removes from list.
            job2 = queue.add(('a', 2, str(dest)), 'movie.mp4', op, lambda: True)
            for _ in range(50):
                if job2.state == 'done':
                    break
                await asyncio.sleep(0.01)
            queue.delete_file(job2)
            self.assertNotIn(job2, queue.jobs)
            self.assertFalse(dest.exists())

    async def test_resume_while_the_old_attempt_is_still_stopping_is_ignored(self):
        # Pausing used to report 'paused' at once. A resume in the gap started a
        # second attempt; the first one's cleanup then treated the job as
        # cancelled, deleted the shared partial file and freed the slot.
        loop = asyncio.get_running_loop()
        queue = DownloadQueue(FakeWorker(loop))
        self.addCleanup(queue.close)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest, part = root / 'movie.mp4', root / '.movie.mp4.tg-part'
            started, attempts = asyncio.Event(), []

            async def op(progress, retry):
                attempts.append(retry)
                part.write_bytes(part.read_bytes() + b'x' if part.exists() else b'x')
                if len(attempts) == 1:
                    started.set()
                    try:
                        await asyncio.Event().wait()
                    finally:
                        await asyncio.sleep(0.02)  # The backend still closing its file.
                dest.write_bytes(part.read_bytes())
                return dest

            job = queue.add(('a', 1, str(dest)), 'movie.mp4', op, lambda: True)
            job.partial_path = part
            await started.wait()
            queue.pause(job)
            self.assertEqual(job.state, 'pausing')
            queue.resume(job)  # Too early: must not start a second attempt.
            self.assertEqual(job.state, 'pausing')
            for _ in range(100):
                if job.state == 'paused':
                    break
                await asyncio.sleep(0.005)
            self.assertEqual(job.state, 'paused')
            self.assertEqual(attempts, [False])
            self.assertEqual(part.read_bytes(), b'x')
            queue.resume(job)
            for _ in range(100):
                if job.state == 'done':
                    break
                await asyncio.sleep(0.005)
            self.assertEqual((job.state, attempts), ('done', [False, True]))
            self.assertEqual(dest.read_bytes(), b'xx')
            self.assertFalse(part.exists())

    async def test_a_job_paused_before_its_attempt_starts_never_downloads(self):
        loop = asyncio.get_running_loop()
        calls = []

        class Deferred(FakeWorker):
            def submit(self, coro, ok, err):
                self.pending = coro

        worker = Deferred(loop)
        queue = DownloadQueue(worker)
        self.addCleanup(queue.close)

        async def op(progress, retry):
            calls.append(retry)
            return None

        job = queue.add(('a', 3, '/tmp/never'), 'never.bin', op, lambda: True)
        self.assertEqual(job.state, 'running')
        queue.pause(job)
        await worker.pending
        await asyncio.sleep(0)
        self.assertEqual((job.state, calls), ('paused', []))


class DeleteConfirmationTests(unittest.TestCase):
    def test_deleting_a_saved_download_asks_first(self):
        from unittest.mock import Mock, patch
        from tg_ascii import desktop_downloads
        center = desktop_downloads.DownloadCenter.__new__(desktop_downloads.DownloadCenter)
        center.window, center.queue = None, Mock()
        job = NS(state='done', path=Path('/tmp/kept.pdf'), kind='download', name='kept.pdf')
        with patch('tg_ascii.app_dialogs.messagebox.askyesno', return_value=False) as ask:
            center.confirm_delete(job)
        ask.assert_called_once()
        center.queue.delete_file.assert_not_called()
        with patch('tg_ascii.app_dialogs.messagebox.askyesno', return_value=True):
            center.confirm_delete(job)
        center.queue.delete_file.assert_called_once_with(job)


class DownloadHistory351Tests(unittest.IsolatedAsyncioTestCase):
    async def test_saved_failed_and_cancelled_downloads_are_kept_per_account(self):
        from tg_ascii.download_history import DownloadHistory
        loop = asyncio.get_running_loop()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            history = DownloadHistory(root / 'download-history.json')
            queue = DownloadQueue(FakeWorker(loop), history=history)
            self.addCleanup(queue.close)
            saved = root / 'report.pdf'

            async def ok(progress, retry):
                saved.write_bytes(b'pdf')
                return saved

            async def boom(progress, retry):
                raise OSError('disk full')

            jobs = [queue.add(('a', 1, 'x'), 'report.pdf', ok, lambda: True),
                    queue.add(('a', 2, 'y'), 'broken.zip', boom, lambda: True),
                    queue.add(('b', 3, 'z'), 'other.txt', ok, lambda: True),
                    queue.add(('a', 4, 'p'), 'preview.jpg', ok, lambda: True, kind='preview')]
            for _ in range(100):
                if all(job.state in ('done', 'failed') for job in jobs):
                    break
                await asyncio.sleep(0.005)
            rows = DownloadHistory(root / 'download-history.json').rows('a')  # A second window's view.
            self.assertEqual([(row['name'], row['state']) for row in rows],
                             [('broken.zip', 'failed'), ('report.pdf', 'done')])
            self.assertEqual(rows[1]['path'], str(saved))
            self.assertEqual(rows[0]['path'], '')
            history.clear('a')
            self.assertEqual(history.rows('a'), [])
            self.assertEqual([row['name'] for row in history.rows('b')], ['other.txt'])
            self.assertTrue(saved.is_file())  # Clearing the history never deletes files.


class DownloadHistoryWindow351Tests(unittest.TestCase):
    def test_window_lists_the_account_rows_and_clears_after_confirming(self):
        try:
            import tkinter as tk
            from tkinter import ttk
            root = tk.Tk()
        except Exception as error:
            self.skipTest(str(error))
        root.withdraw()
        self.addCleanup(root.destroy)
        from unittest.mock import patch
        from tg_ascii.download_history import DownloadHistory, open_download_history
        with TemporaryDirectory() as tmp:
            prefs = NS(values={}, path=Path(tmp) / 'preferences.json')
            DownloadHistory(Path(tmp) / 'download-history.json').record('a', 'song.mp3', Path(tmp) / 'song.mp3', 'done')

            def dialog(title, size):
                window = tk.Toplevel(root)
                frame = ttk.Frame(window); frame.pack(fill='both', expand=True)
                return window, frame

            app = NS(root=root, dialog=dialog, ui_account='a', preferences=prefs, demo=False, show_error=lambda e: None,
                     worker=NS(events=NS(put=lambda item: None), submit=lambda *a: None))
            with patch('tg_ascii.app_lock.is_locked', return_value=False):
                window = open_download_history(app)
                table = next(w for w in window.winfo_children()[0].winfo_children() if isinstance(w, ttk.Treeview))
                self.assertEqual([table.item(i)['values'][1] for i in table.get_children()], ['song.mp3'])
                with patch('tg_ascii.app_dialogs.messagebox.askyesno', return_value=True):
                    clear = next(w for w in window.winfo_children()[0].winfo_children()[0].winfo_children()
                                 if str(w.cget('text')) in ('Clear history', 'Borrar historial'))
                    clear.invoke()
                self.assertEqual(table.get_children(), ())
