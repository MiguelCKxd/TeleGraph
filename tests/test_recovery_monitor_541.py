"""Loss of an in-flight transport request must not stop automatic recovery."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.recovery import Recovery


class MonitorTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = AsyncMock()
        self.client.is_connected = Mock(return_value=True)
        self.client._updates_error = None
        self.service = NS(client=self.client, root=Path(self.enterContext(TemporaryDirectory())),
                          on_change=Mock(), pending=NS(records=[1], flush=AsyncMock()))
        self.recovery = Recovery(self.service)
        self.addAsyncCleanup(self.recovery.stop)

    async def test_cancelled_rpc_is_not_monitor_shutdown(self):
        async def rpc(*_):
            if self.client.await_count == 1:
                future = asyncio.get_running_loop().create_future()
                future.cancel()
                await future
        self.client.side_effect = rpc
        with patch('tg_ascii.recovery.POLL_INTERVAL', .001), patch('tg_ascii.recovery.asyncio.sleep',
                new=self.tick):
            self.recovery.start()
            for _ in range(50):
                if self.service.pending.flush.await_count or self.recovery.task.done():
                    break
                await self.tick()
            self.assertFalse(self.recovery.task.done())
            self.assertEqual(self.recovery.state, 'online')
            self.assertEqual(self.client.await_count, 2)
            self.service.pending.flush.assert_awaited_once()
            self.assertEqual([c.args[-1] for c in self.service.on_change.call_args_list], ['offline', 'online'])

    async def tick(self, *_):
        loop = asyncio.get_running_loop()
        step = loop.create_future()
        loop.call_soon(lambda: None if step.done() else step.set_result(None))
        await step

    async def test_requested_shutdown_still_cancels(self):
        entered = asyncio.Event()
        async def rpc(*_):
            entered.set()
            await asyncio.Event().wait()
        self.client.side_effect = rpc
        with patch('tg_ascii.recovery.POLL_INTERVAL', .001):
            self.recovery.start()
            task = self.recovery.task
            await asyncio.wait_for(entered.wait(), 1)
            await self.recovery.stop()
        self.assertTrue(task.cancelled())
        self.client.connect.assert_not_awaited()
        self.service.pending.flush.assert_not_awaited()
        self.service.on_change.assert_not_called()

    async def test_recent_probe_does_not_hide_offline_state(self):
        self.recovery.last_check = asyncio.get_running_loop().time()
        self.recovery.emit('offline')
        with patch('tg_ascii.recovery.asyncio.sleep', new=self.tick):
            self.recovery.start()
            for _ in range(30):
                if self.service.pending.flush.await_count:
                    break
                await self.tick()
            self.assertEqual(self.recovery.state, 'online')
            self.client.assert_awaited_once()
            self.service.pending.flush.assert_awaited_once()
