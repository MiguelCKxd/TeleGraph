"""5.0.1.1: a chat opened while Telegram could not be read no longer stays empty until a new message.

Its failed read is tried again a few seconds later while online, and at once when the connection
comes back; a chat no longer on screen is not read again."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from tg_ascii.backend import Message
from tg_ascii_mobile.core import Core


CHAT = 42                # the chat on screen
OTHER_ID, LATER_ID = 5, 9  # message ids of the page that finally arrives
FAST = (0.01, 0.01, 0.01)  # the retry waits, shortened so the test runs in milliseconds
FAILURE = ConnectionError('Telegram could not be read')


def message(ident):
    return Message(ident, 'Ana', 'hola', '10:00')


class HistoryRetryTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = Core(Path(folder.name), 'iOS')
        self.addCleanup(self.core.loop.close)
        self.core.loop = asyncio.get_running_loop()
        self.backend = NS(history=AsyncMock(), mark_read=AsyncMock(), read_max={})
        self.core.accounts = NS(current='a', services={'a': NS(backend=self.backend)})
        self.core.stage = 'ready'
        self.core.connection = 'online'
        self.core.open_peer = CHAT
        self.core.HISTORY_RETRY_DELAYS = FAST
        self.events = []
        self.core.emit = lambda kind, data: self.events.append((kind, data))

    async def wait(self, seconds=0.05):
        await asyncio.sleep(seconds)
        for _ in range(5):
            await asyncio.sleep(0)

    def kinds(self):
        return [kind for kind, _ in self.events]

    async def test_a_failed_read_is_tried_again_while_online(self):
        self.backend.history.side_effect = [FAILURE, [message(OTHER_ID)]]
        await self.core.reload_history(CHAT)
        self.assertEqual(self.kinds(), ['history_error'])
        await self.wait()
        self.assertEqual(self.kinds(), ['history_error', 'history'])
        self.assertEqual([m['id'] for m in self.events[-1][1]['messages']], [OTHER_ID])
        self.assertNotIn(CHAT, self.core._history_waiting)

    async def test_retries_stop_after_a_few_failures(self):
        self.backend.history.side_effect = FAILURE
        await self.core.reload_history(CHAT)
        await self.wait(0.2)
        self.assertEqual(self.backend.history.await_count, 1 + len(self.core.HISTORY_RETRY_DELAYS))

    async def test_offline_waits_for_the_connection(self):
        self.core.connection = 'connecting'
        self.backend.history.side_effect = [FAILURE, [message(LATER_ID)]]
        await self.core.reload_history(CHAT)
        await self.wait()
        self.assertEqual(self.backend.history.await_count, 1)
        self.core.connection = 'online'
        self.core.history_when_online()
        await self.wait()
        self.assertEqual(self.kinds()[-1], 'history')

    async def test_a_chat_left_is_not_read_again(self):
        self.backend.history.side_effect = FAILURE
        await self.core.reload_history(CHAT)
        self.core.open_peer = None
        await self.wait()
        self.assertEqual(self.backend.history.await_count, 1)

    async def test_opened_before_connecting_is_read_once_online(self):
        self.core.accounts = NS(current='a', services={})  # no backend yet
        await self.core.api_open(CHAT)
        self.assertIn(CHAT, self.core._history_waiting)
        self.core.accounts = NS(current='a', services={'a': NS(backend=self.backend)})
        self.core.peer_styles = Mock(prepare=Mock(), rows=lambda core, peer, rows: [{'id': m.id} for m in rows])
        self.backend.history.return_value = [message(LATER_ID)]
        self.core.refresh_header = AsyncMock()
        self.core.history_when_online()
        await self.wait()
        self.assertEqual(self.kinds()[-1], 'history')

    async def test_an_empty_chat_read_successfully_is_not_read_again(self):
        self.backend.history.return_value = []
        await self.core.reload_history(CHAT)
        await self.wait()
        self.assertEqual(self.kinds(), ['history'])
        self.assertEqual(self.backend.history.await_count, 1)

    async def test_nothing_is_retried_while_locked(self):
        self.core.locked = True
        self.backend.history.side_effect = FAILURE
        await self.core.reload_history(CHAT)
        await self.wait()
        self.assertEqual(self.backend.history.await_count, 1)
        self.assertFalse(self.core.__dict__.get('_history_waiting'))
