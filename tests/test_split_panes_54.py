"""Closing the right pane is a real close, even if an earlier load is still running."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from tg_ascii.backend import Message
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.presentation import TABS, validated


class SplitView(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = core = Core(Path(folder.name), 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        self.backend = SimpleNamespace(typing=AsyncMock(), mark_read=AsyncMock())
        core.accounts = SimpleNamespace(current='one', entries=[], services={'one': SimpleNamespace(backend=self.backend)})
        core.learn_read_inbox = AsyncMock()
        core.note_read_inbox = lambda *args: None
        core.open_peer = 7
        core.histories[7] = [Message(91, 'QA', 'Hello', '')]
        core.refresh_history = AsyncMock()
        core.in_background = False

    def test_sections(self):
        for bad in [None, 42, False, [], '', 'unknown', 'not,chats'*100]:
            self.assertEqual(validated({'split_sections': bad})['split_sections'], '')
        for raw, expected in [('settings,settings,xyz','chats,settings'),('contacts,chats','chats,contacts'),
                              (','.join(reversed(TABS)), ','.join(TABS)),('chats','chats')]:
            self.assertEqual(validated({'split_sections':raw})['split_sections'], expected)

    async def test_history_does_not_wait_for_unknown_read_mark(self):
        from unittest.mock import patch
        from tg_ascii_mobile.core import shared_inbox
        started, posted, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        async def hold(*_):
            started.set()
            await release.wait()
            return 90
        async def publish(peer):
            posted.set()
        core = self.core
        core.refresh_history = publish
        core.learn_read_inbox = lambda peer, backend: shared_inbox(core, backend, peer, 10)
        with patch("tg_ascii_mobile.core.read_inbox_of", side_effect=hold) as read:
            load = asyncio.create_task(core.reload_and_read(7, revision=core.open_revision))
            await asyncio.wait_for(started.wait(), 1)
            await asyncio.wait_for(posted.wait(), 1)
            anchor = asyncio.create_task(shared_inbox(core, self.backend, 7, 15))
            await asyncio.sleep(0)
            self.backend.mark_read.assert_not_awaited()
            core.in_background = True
            release.set()
            await load
            self.assertEqual(await anchor, 90)
            read.assert_awaited_once()
            self.backend.mark_read.assert_not_awaited()
            self.assertFalse(core._inbox_reads)

    async def test_close_when_history_is_loading(self):
        core = self.core
        started, finish = asyncio.Event(), asyncio.Event()

        async def hold(_):
            started.set()
            await finish.wait()
        core.refresh_history = hold
        load = asyncio.create_task(core.reload_and_read(7, revision=core.open_revision))
        await asyncio.wait_for(started.wait(), 2)
        await core.api_close(account='one')
        self.assertFalse(core.reading_message('one', 7, core.histories[7][0]))
        self.assertFalse(await core.api_read(7))
        self.assertFalse(await core.api_typing(7))
        self.backend.typing.assert_not_awaited()
        core.open_peer = 7
        finish.set()
        await load
        self.backend.mark_read.assert_not_awaited()
        await core.reload_and_read(7, revision=core.open_revision)
        self.backend.mark_read.assert_awaited_once_with(7, 91)
        await core.api_typing(7)
        self.backend.typing.assert_awaited_once_with(7, True)

    async def test_preview_and_independent_window(self):
        core = self.core
        core.preview = True
        await core.reload_and_read(7, revision=core.open_revision)
        self.backend.mark_read.assert_not_awaited()
        self.assertFalse(await core.api_typing(7))
        with self.assertRaises(ValueError):
            await core.api_close(7, account='two')
        self.assertEqual(core.open_peer, 7)
        core.window_peers.add(7)
        await core.api_close(7, account='one')
        await core.reload_and_read(7, source='window')
        self.backend.mark_read.assert_awaited_once_with(7, 91)
        await core.api_close(7, window=True)
        await core.reload_and_read(7, source='window')
        self.assertEqual(self.backend.mark_read.await_count, 1)
