"""5.0: account changes go one at a time, and no call manager is built on the account being left."""
import asyncio
import contextlib
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from tg_ascii_mobile import core as core_module
from tg_ascii_mobile.core import Core


class SlowAccounts:
    """accounts.select that waits for the test, recording who is current at each step."""

    def __init__(self):
        self.current = 'one'
        self.started = []
        self.release = asyncio.Event()

    async def select(self, key):
        self.started.append(key)
        await self.release.wait()
        self.current = key
        return 'ready'


class AccountSwitchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        core = Core.__new__(Core)
        core.accounts = SlowAccounts()
        core.stage = 'ready'
        core._account_switch = asyncio.Lock()
        core.switching_account = False
        core.siri_vocabulary = SimpleNamespace(changing_account=lambda _core: contextlib.nullcontext())
        for name in ('close_media_requests', 'cancel_current_voice', 'save_snapshot', 'close_call_manager',
                     'switch_finished'):
            setattr(core, name, AsyncMock())
        core.disconnect_tv = Mock()
        self.addCleanup(setattr, core_module.native_dialogs, 'cancel', core_module.native_dialogs.cancel)
        core_module.native_dialogs.cancel = Mock()
        self.core = core

    async def test_a_second_switch_waits_for_the_first(self):
        first = asyncio.create_task(self.core.api_account_select('two'))
        second = asyncio.create_task(self.core.api_account_select('three'))
        await asyncio.sleep(0.05)
        # Only the first is inside accounts.select; the second has not started closing anything.
        self.assertEqual(self.core.accounts.started, ['two'])
        self.assertTrue(self.core.switching_account)
        self.core.accounts.release.set()
        self.assertEqual(await first, 'ready')
        self.assertEqual(await second, 'ready')
        self.assertEqual(self.core.accounts.started, ['two', 'three'])
        self.assertEqual(self.core.accounts.current, 'three')
        self.assertFalse(self.core.switching_account)
        self.assertEqual(self.core.switch_finished.await_count, 2)

    async def test_the_call_manager_waits_while_switching(self):
        self.core.accounts.services = {'one': SimpleNamespace(backend=SimpleNamespace(client=object()))}
        self.core.native_call_available = Mock(return_value=True)
        self.core.call_manager = None
        self.core.call_manager_lock = asyncio.Lock()
        self.core.switching_account = True
        await self.core.enable_call_manager()
        self.assertIsNone(self.core.call_manager)
        self.core.native_call_available.assert_not_called()

    async def test_the_flag_is_cleared_when_the_switch_fails(self):
        async def broken(key):
            raise ValueError('account')
        self.core.accounts.select = broken
        with self.assertRaises(ValueError):
            await self.core.api_account_select('two')
        self.assertFalse(self.core.switching_account)
        self.assertFalse(self.core._account_switch.locked())


if __name__ == '__main__':
    unittest.main()
