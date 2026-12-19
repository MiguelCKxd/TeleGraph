"""3.6: on the watch the open account does not wait for the other saved accounts to connect."""
import asyncio
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase

from tg_ascii.accounts import Accounts


class Service:
    def __init__(self):
        self.credentials = None

    async def connect(self, *args):
        return 'ready'


class RestoreInBackground(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.accounts = Accounts(root=folder.name, factory=lambda *a, **k: Service())
        self.release = asyncio.Event()
        self.restored = 0

        async def register(key):
            return None

        async def restore_saved():
            await self.release.wait()
            self.restored += 1
        self.accounts.service = lambda key: self.service
        self.service = Service()
        self.accounts.register = register
        self.accounts.restore_saved = restore_saved

    async def test_default_waits_for_the_other_accounts(self):
        connecting = asyncio.ensure_future(self.accounts.connect())
        await asyncio.sleep(0.01)
        self.assertFalse(connecting.done())
        self.release.set()
        self.assertEqual(await connecting, 'ready')
        self.assertEqual(self.restored, 1)

    async def test_watch_opens_first_and_restores_after(self):
        self.accounts.restore_in_background = True
        self.assertEqual(await asyncio.wait_for(self.accounts.connect(), 1), 'ready')
        self.assertEqual(self.restored, 0)
        self.release.set()
        for _ in range(3):
            await asyncio.sleep(0)
        self.assertEqual(self.restored, 1)
        self.assertEqual(self.accounts._restore_tasks, set())
