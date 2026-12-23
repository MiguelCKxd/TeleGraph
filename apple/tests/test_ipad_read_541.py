"""Simulate delayed openings with the actual mobile API, without a network or a device."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from tg_ascii.backend import Message
from tg_ascii.peer_tools import HistoryPage
from tg_ascii_mobile.core import Core


class PaneReads(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = c = Core(Path(folder.name), 'iOS')
        c.loop.close()
        c.loop = asyncio.get_running_loop()
        self.b = b = SimpleNamespace(mark_read=AsyncMock(), read_discussion=AsyncMock(),
                                    forum_mark_read=AsyncMock(), forum_topic=AsyncMock(return_value={'id': 8}))
        c.accounts = SimpleNamespace(current='A', entries=[], services={'A': SimpleNamespace(backend=b)})
        c.stage = 'ready'
        c.clear_notifications = Mock()
        c.refresh_header = c.learn_read_inbox = AsyncMock()
        c.note_read_inbox = Mock()
        self.started, self.release = asyncio.Event(), asyncio.Event()
        self.msg = Message(10, 'Synthetic', 'Test', '')
        b.discussion_message = AsyncMock(return_value={'peer': 19, 'root_id': 8, 'root': Message(8, 'Q', 'Post', '')})
        b.discussion_history = b.forum_history = self.late

    async def late(self, *args):
        self.started.set()
        await self.release.wait()
        return HistoryPage([self.msg])

    async def test_close_topic_during_first_page(self):
        task = asyncio.create_task(self.core.api_forum_open(7, 8, account='A'))
        await self.close_during(task)
        self.b.forum_mark_read.assert_not_awaited()

    async def test_close_post_by_source_before_group_is_known_to_view(self):
        task = asyncio.create_task(self.core.api_comments(7, 8))
        await self.close_during(task)
        self.b.read_discussion.assert_not_awaited()

    async def close_during(self, task):
        await asyncio.wait_for(self.started.wait(), 1)
        await self.core.api_close(7, account='A')
        self.release.set()
        result, = await asyncio.gather(task, return_exceptions=True)
        await asyncio.sleep(0)
        self.assertIsNone(self.core.open_discussion)
        self.assertIsInstance(result, ValueError)

    async def test_close_by_source_after_server_resolved_before_swift_receives(self):
        self.release.set()
        await self.core.api_comments(7, 8)
        await self.core.api_close(7, account='A')
        await asyncio.sleep(0)
        self.assertIsNone(self.core.open_discussion)
        self.b.read_discussion.assert_not_awaited()

    async def test_close_old_chat_does_not_cancel_next_topic(self):
        self.core.open_peer = 5
        task = asyncio.create_task(self.core.api_forum_open(7, 8, account='A'))
        await asyncio.wait_for(self.started.wait(), 1)
        await self.core.api_close(5, account='A')
        self.release.set()
        await task
        await asyncio.sleep(0)
        self.assertEqual(self.core.open_discussion, ('A', 7, 8))
        self.b.forum_mark_read.assert_awaited_once_with(7, 8, 10)

    async def test_background_on_arrival(self):
        task = asyncio.create_task(self.core.api_comments(7, 8))
        await asyncio.wait_for(self.started.wait(), 1)
        self.core.in_background = True
        self.release.set()
        await task
        await asyncio.sleep(0)
        self.b.read_discussion.assert_not_awaited()

    async def test_scene_reopened_without_read(self):
        await self.reopen(True)

    async def test_floating_reopened_without_read(self):
        await self.reopen(False)

    async def reopen(self, scene):
        c = self.core
        c.histories[7] = [self.msg]
        c.refresh_history = self.late
        async def open_pane(read):
            if scene:
                await c.api_open(7, window=True, account='A', read=read)
            else:
                await c.api_window_open(7, 'A', read=read)
        await open_pane(True)
        await asyncio.wait_for(self.started.wait(), 1)
        if scene:
            await c.api_close(7, window=True, account='A')
        else:
            await c.api_window_close(7, 'A')
        await open_pane(False)
        self.release.set()
        # Wait for the real reload coroutine, including its gather, before checking.
        while pending := [t for t in asyncio.all_tasks() if t.get_coro().__name__ == 'reload_and_read']:
            await asyncio.wait_for(asyncio.gather(*pending), 1)
        self.b.mark_read.assert_not_awaited()
        await open_pane(True)
        while pending := [t for t in asyncio.all_tasks() if t.get_coro().__name__ == 'reload_and_read']:
            await asyncio.wait_for(asyncio.gather(*pending), 1)
        self.b.mark_read.assert_awaited_once_with(7, 10)

    async def test_floating_cold_offline_restore(self):
        c = self.core
        c.accounts.services['A'].backend = None
        c.refresh_history = AsyncMock()
        await c.api_window_open(7, 'A', read=False)
        await c.api_window_open(8, 'A', read=False)
        await c.api_window_close(8, 'A')
        c.accounts.services['A'].backend = self.b
        c.refresh_history.assert_not_awaited()
        c.connection = "online"
        c.history_when_online()
        await asyncio.sleep(0)
        c.refresh_history.assert_awaited_once_with(7)
        self.b.mark_read.assert_not_awaited()
