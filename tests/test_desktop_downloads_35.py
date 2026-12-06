"""3.5 desktop download manager: indicator, previews and showing the file."""
import asyncio
from pathlib import Path
import queue
import tempfile
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii import desktop_downloads as downloads
from tg_ascii.desktop_downloads import Download, DownloadCenter, indicator_text, reveal_in_folder


class Worker:
    def __init__(self):
        self.loop = asyncio.get_running_loop()
        self.events = queue.SimpleQueue()
        self.tasks = []

    def submit(self, coroutine, success, failed):
        task = self.loop.create_task(coroutine)
        self.tasks.append(task)
        return task

    def drain(self):
        while not self.events.empty():
            callback, value = self.events.get_nowait()
            callback(value)


def job(name, state, current=0, total=0, kind='download'):
    item = Download((name,), name, None, lambda: True, kind=kind)
    item.state, item.current, item.total = state, current, total
    return item


class SharedModelTests(TestCase):
    def test_snapshot_uses_the_mobile_state_names(self):
        self.assertEqual(job('a', 'running', 5, 10).snapshot(),
                         {'name': 'a', 'state': 'downloading', 'kind': 'download', 'bytes': 5, 'total': 10, 'percent': 50})
        self.assertEqual(job('a', 'done', 10, 10).snapshot()['state'], 'ready')
        self.assertEqual(job('a', 'done', 10, 10).snapshot()['percent'], 100)
        self.assertIsNone(job('a', 'running', 5, 0).snapshot()['percent'])  # unknown size
        for state in ('queued', 'cancelling', 'cancelled', 'failed'):
            self.assertEqual(job('a', state).snapshot()['state'], state)

    def test_indicator_names_only_the_newest_active_download(self):
        self.assertEqual(indicator_text([job('old.pdf', 'done')]), '')
        text = indicator_text([job('first.zip', 'running', 1, 4), job('second.mp4', 'running', 3, 4), job('x', 'failed')])
        self.assertEqual(text, '⬇ second.mp4 · 75%  (+1)')
        self.assertIn(downloads.caption('Queued', 'En cola'), indicator_text([job('a', 'running', 1, 2), job('b', 'queued')]))
        long = indicator_text([job('n' * 80 + '.bin', 'running', 1, 2)])
        self.assertLess(len(long), 60)

    def test_show_in_folder_selects_the_file_per_system(self):
        path = Path('/tmp/a b/file.pdf')
        with patch.object(downloads.subprocess, 'Popen') as popen:
            with patch.object(downloads.sys, 'platform', 'darwin'):
                reveal_in_folder(path)
            with patch.object(downloads.sys, 'platform', 'win32'):
                reveal_in_folder(path)
            with patch.object(downloads.sys, 'platform', 'linux'):
                reveal_in_folder(path)
        commands = [call.args[0] for call in popen.call_args_list]
        self.assertEqual(commands[0], ['/usr/bin/open', '-R', str(path)])
        self.assertEqual(commands[1], ['explorer', '/select,', str(path)])
        self.assertEqual(commands[2], ['xdg-open', str(path.parent)])


class CenterTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.root.withdraw()
        self.folder = tempfile.TemporaryDirectory()
        self.worker = Worker()
        self.status = ttk.Label(self.root, text='status')
        self.status.pack(fill='x')
        self.app = NS(root=self.root, ui_account='a', service=NS(backend=object()), worker=self.worker,
                      show_error=Mock(), closed=False, closing=False, status_label=self.status)

        def dialog(title, size):
            window = tk.Toplevel(self.root)
            frame = ttk.Frame(window)
            frame.pack()
            return window, frame
        self.app.dialog = dialog
        self.center = DownloadCenter(self.app)
        self.queue = self.center.queue

    async def asyncTearDown(self):
        self.center.close()
        await asyncio.gather(*self.worker.tasks, return_exceptions=True)
        self.root.destroy()
        self.folder.cleanup()

    async def settle(self):
        for _ in range(8):
            await asyncio.sleep(0)
            self.worker.drain()

    def operation(self, gate, name):
        async def run(progress, retry):
            progress(1, 4)
            await gate.wait()
            path = Path(self.folder.name) / name
            path.write_bytes(b'ok')
            return path
        return run

    async def test_status_bar_follows_newest_and_hides_when_done(self):
        first_gate, second_gate = asyncio.Event(), asyncio.Event()
        self.queue.add(('a', 1), 'first.pdf', self.operation(first_gate, 'first.pdf'), lambda: True)
        self.queue.add(('a', 2), 'second.pdf', self.operation(second_gate, 'second.pdf'), lambda: True)
        await self.settle()
        self.center.refresh()
        self.root.update()
        self.assertEqual(self.center.indicator.winfo_manager(), 'pack')
        self.assertTrue(self.center.indicator.cget('text').startswith('⬇ second.pdf · 25%'))
        self.assertIsNone(self.center.window)  # navigating stays possible: no window popped
        second_gate.set()
        await self.settle()
        self.center.refresh()
        self.assertTrue(self.center.indicator.cget('text').startswith('⬇ first.pdf'))
        first_gate.set()
        await self.settle()
        self.center.refresh()
        self.root.update()
        self.assertEqual(self.center.indicator.winfo_manager(), '')
        self.center.indicator.invoke()  # still there while hidden: opens the queue
        self.assertEqual(len(self.center.tree.get_children()), 2)

    async def test_preview_cannot_be_shown_in_a_folder_but_a_download_can(self):
        gate = asyncio.Event()
        gate.set()
        saved = self.queue.add(('a', 1), 'saved.pdf', self.operation(gate, 'saved.pdf'), lambda: True)
        preview = self.queue.add(('a', 2), 'photo.media', self.operation(gate, 'photo.media'), lambda: True, kind='preview')
        await self.settle()
        self.center.show()
        self.center.tree.selection_set(str(id(preview)))
        self.center.selection_changed()
        self.assertEqual(str(self.center.folder_button.cget('state')), 'disabled')
        self.assertIn(downloads.caption('preview', 'vista previa'), self.center.tree.item(str(id(preview)), 'values')[0])
        self.center.tree.selection_set(str(id(saved)))
        self.center.selection_changed()
        self.assertEqual(str(self.center.folder_button.cget('state')), 'normal')
        with patch.object(downloads, 'reveal_in_folder') as reveal:
            self.center.action(self.center.reveal)
        reveal.assert_called_once_with(saved.path)
        saved.path.unlink()
        with patch.object(downloads, 'reveal_in_folder') as reveal:
            self.center.action(self.center.reveal)
        reveal.assert_not_called()
        self.app.show_error.assert_called_once()

    async def test_closing_hides_and_releases_the_indicator(self):
        self.queue.add(('a', 1), 'file.bin', self.operation(asyncio.Event(), 'file.bin'), lambda: True)
        await self.settle()
        self.center.refresh()
        indicator = self.center.indicator
        self.center.close()
        self.assertIsNone(self.center.indicator)
        self.assertFalse(indicator.winfo_exists())


class EnqueueTests(IsolatedAsyncioTestCase):
    async def test_main_window_does_not_pop_the_queue_and_previews_never_do(self):
        shown = []
        center = NS(queue=NS(add=Mock(return_value='job')), has_indicator=lambda: True,
                    show=lambda: shown.append(1), update_indicator=Mock())
        app = NS(ui_account='a', service=NS(backend=object()), closed=False, closing=False, show_error=Mock())
        with patch.object(downloads, 'center', return_value=center), \
                patch('tg_ascii.app_lock.is_locked', return_value=False):
            self.assertEqual(downloads.enqueue(app, NS(id=1, filename='x.pdf'), 5, Path('/tmp/x.pdf')), 'job')
            center.has_indicator = lambda: False  # a separate chat window
            downloads.enqueue(app, NS(id=1, filename='y.pdf'), 5, Path('/tmp/y.pdf'), kind='preview')
            self.assertEqual(shown, [])
            downloads.enqueue(app, NS(id=1, filename='z.pdf'), 5, Path('/tmp/z.pdf'))
        self.assertEqual(shown, [1])
        self.assertEqual(center.queue.add.call_args_list[1].kwargs['kind'], 'preview')
