import asyncio
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii_mobile.core import Core
from tg_ascii_mobile import runtime


class AndroidReplyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        c = self.core = Core(Path(temporary.name), 'Android')
        self.addCleanup(c.loop.close)
        b = SimpleNamespace(notification_policy=AsyncMock(return_value={'enabled':True,'preview':False,'sound':False}))
        c.accounts = SimpleNamespace(current='qa',entries={'qa':{}},identities={'qa':321},services={'qa':SimpleNamespace(backend=b)})
        c.prefs = SimpleNamespace(values={'notifications':True,'notify_preview':False})
        c.native_notify = Mock()
        self.message = SimpleNamespace(outgoing=False,service=False,read=False,sender='QA',id=123)

    async def test_native_action_for_foreground_and_background_in_both_shells(self):
        c = self.core
        c.subscribers.add(Queue())
        for version in ('Android','Wear OS'):
            for background in (True,False):
                c.system, c.in_background = version, background
                self.message.id += 1
                self.assertTrue(await c.notify('qa',42,self.message))
                args, options = c.native_notify.call_args
                self.assertEqual(args[:2],('qa',42))
                self.assertEqual(options,dict(reply_user=321,message_id=self.message.id))
                self.assertFalse(await c.notify('qa',42,self.message))
        self.assertEqual(c.native_notify.call_count,4)

    async def test_no_action_if_missing_identity_secret_or_locked(self):
        c=self.core
        c.in_background=True
        for mode,peer in [('secret',-2000000000200),('unknown',42),('lock',42)]:
            c.accounts.identities['qa'] = 321 if mode!='unknown' else None
            self.message.id+=1
            with patch.object(c,'lock_record',return_value={} if mode=='lock' else None):
                await c.notify('qa',peer,self.message)
            self.assertNotIn('reply_user',c.native_notify.call_args.kwargs)

    async def test_worker_permission_and_account_loop(self):
        class Guard:
            def isDeviceLocked(self):return self.locked
        guard=Guard()
        guard.locked=False
        manager=Mock()
        manager.areNotificationsEnabled.return_value=True
        context=SimpleNamespace(getSystemService=lambda key:guard if key=='keyguard' else manager)
        c=SimpleNamespace(loop=asyncio.get_running_loop(),reply_from_notification=AsyncMock(return_value='sent'))
        with patch.object(runtime,'_android_root'),patch.object(runtime,'_android_core',return_value=c):
            args=(context,12,-1000000000400,42,'¿中?','stable-action')
            self.assertEqual(await asyncio.to_thread(runtime.android_reply,*args),'sent')
            self.assertEqual(c.reply_from_notification.await_args.args,(12,-1000000000400,42,'¿中?','stable-action'))
            guard.locked=True
            self.assertEqual(await asyncio.to_thread(runtime.android_reply,*args),'locked')
            guard.locked=False
            manager.areNotificationsEnabled.return_value=False
            self.assertEqual(await asyncio.to_thread(runtime.android_reply,*args),'unavailable')
        self.assertEqual(c.reply_from_notification.await_count,1)
