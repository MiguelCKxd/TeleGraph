"""Delayed network replies with a deterministic UI queue and synthetic dialogs."""
import asyncio
import queue
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from tg_ascii.backend import Chat
from tg_ascii.desktop import Desktop


class RefreshTests(IsolatedAsyncioTestCase):
    def setUp(self):
        app = self.app = object.__new__(Desktop)
        app.ui_account, app.active, app.stage = 'a', None, 'ready'
        app.closed = app.closing = False
        app.demo = True
        app.preferences = NS(values={})
        app.chats, app.folder_records = [], ['saved folder']
        app.service = NS(backend=NS(chats=AsyncMock(return_value=[Chat(1, 'Latest')]),
                                     folders=AsyncMock(return_value=['latest'])))
        app.worker = NS(events=queue.SimpleQueue(), submit=Mock())
        app.render_chats, app.update_folder_picker, app.status, app.show_error = (Mock() for _ in range(4))

    def capture(self):
        self.app.refresh()
        return self.app.worker.submit.call_args.args

    def pump(self):
        events = self.app.worker.events
        while not events.empty():
            callback, result = events.get()
            callback(result)

    async def test_slow_folders_do_not_hold_back_first_chat_list(self):
        app = self.app
        resume = asyncio.Event()
        async def slow():
            await resume.wait()
            return ['late']
        app.service.backend.folders.side_effect = slow
        operation, loaded, _ = self.capture()
        task = asyncio.create_task(operation)
        for _ in range(10):
            await asyncio.sleep(0)
        self.pump()
        before = list(app.chats)
        self.assertTrue(app._refresh_pending)
        resume.set()
        result = await task
        self.pump()
        loaded(result)
        self.assertEqual([row.id for row in before], [1])
        self.assertEqual(app.folder_records, ['late'])
        self.assertFalse(app._refresh_pending)

    async def test_folder_timeout_keeps_cached_folders_and_successful_chats(self):
        app = self.app
        app.service.backend.folders.side_effect = TimeoutError('fixture')
        operation, loaded, failed = self.capture()
        try:
            result = await operation
        except TimeoutError as error:
            failed(error)
        else:
            self.pump()
            loaded(result)
        self.assertEqual([row.name for row in app.chats], ['Latest'])
        self.assertEqual(app.folder_records, ['saved folder'])
        self.assertFalse(app._refresh_pending)

    async def test_a_b_a_cannot_restore_an_old_snapshot_or_report_an_old_error(self):
        app = self.app
        first = app.service.backend
        old, stale, _ = self.capture()
        stale_result = await old
        app.ui_account, app.service.backend = 'b', NS()
        other, _, _ = self.capture()
        other.close()
        app.ui_account, app.service.backend = 'a', first
        first.chats.return_value = [Chat(2, 'New visit')]
        new, loaded, _ = self.capture()
        result = await new
        self.pump()
        loaded(result)
        stale(stale_result)
        self.assertEqual([row.id for row in app.chats], [2])

    async def test_failed_dialog_request_reaps_its_folder_task(self):
        started, stopped, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        async def dialogs():
            await started.wait()
            raise ConnectionError('fixture')
        async def folders():
            started.set()
            try:
                await release.wait()
            finally:
                stopped.set()
        self.app.service.backend.chats.side_effect = dialogs
        self.app.service.backend.folders.side_effect = folders
        request, _, failed = self.capture()
        try:
            with self.assertRaises(ConnectionError) as caught:
                await request
            failed(caught.exception)
            self.assertTrue(stopped.is_set())
            self.assertFalse(self.app._refresh_pending)
        finally:
            release.set()
