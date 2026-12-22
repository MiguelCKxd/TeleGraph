"""Cold iOS launch can attach a native UI after the first scene activation."""
import asyncio
import importlib.util
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii_mobile import notify_native
from tg_ascii_mobile.core import Core


class ForegroundTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.ui = NS(applicationState=2)
        self.observers = {}

        def listen(name, sender, queue, callback):
            self.assertNotIn(name, self.observers)
            self.observers[name] = callback
            return object()

        classes = {
            'UIApplication': NS(sharedApplication=self.ui),
            'NSNotificationCenter': NS(defaultCenter=NS(addObserverForName_object_queue_usingBlock_=listen)),
            'NSOperationQueue': NS(mainQueue=object()),
        }
        modules = {
            'toga': NS(App=object), 'toga.style': NS(Pack=object),
            'rubicon.objc': NS(ObjCClass=classes.__getitem__, objc_id=object, Block=lambda fn, *_: fn),
        }
        self.enterContext(patch.dict(sys.modules, modules))
        spec = importlib.util.spec_from_file_location('tg_ascii_mobile.activation_test',
                                                       Path(notify_native.__file__).with_name('app.py'))
        shell = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shell)
        self.app = shell.TgAsciiMobile()
        self.app._system, self.app._port = 'iOS', 12345
        core = self.core = self.app.core = Core(Path(self.enterContext(TemporaryDirectory())), 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        core.accounts = NS(current='one', services={'one': NS(backend=NS(client=object()))}, identities={'one': 1})
        core.stage, core.in_background = 'ready', True
        core.keep_connected = Mock()
        core.feature = Mock(return_value=False)
        core.siri_vocabulary.sync = Mock()
        core.native_notify_refresh = Mock()
        core.sync_incoming_call_notification = Mock()
        core.publish_wear_appearance = Mock()
        core.clear_notifications = Mock()
        core.resume = AsyncMock(return_value=12345)
        core.reload_and_read = AsyncMock()
        core.refresh_header = AsyncMock()
        self.enterContext(patch('tg_ascii.news_feed._sponsored', AsyncMock(return_value=([], {}))))
        self.feed = self.enterContext(patch('tg_ascii.news_feed.news_page', AsyncMock(
            return_value={'status': 'ok', 'sponsored': [], 'rows': [{'text': 'test', 'channel': 'QA'}]})))

    async def flush(self):
        # Drain run_coroutine_threadsafe submissions, tasks and done callbacks.
        for _ in range(4):
            await asyncio.sleep(0)

    async def blocked(self):
        with self.assertRaises(PermissionError):
            await self.core.api_open(7, account='one')
        with self.assertRaises(PermissionError):
            await self.core.api_news_page('one', 'added')
        self.core.reload_and_read.assert_not_called()
        self.feed.assert_not_called()

    async def loaded(self):
        self.assertFalse(self.core.in_background)
        chat = await self.core.api_open(7, account='one')
        news = await self.core.api_news_page('one', 'added')
        self.assertEqual(chat['peer'], 7)
        self.assertEqual(news['rows'][0]['text'], 'test')
        self.core.reload_and_read.assert_awaited_once()

    async def test_already_active_before_native_interface_attaches(self):
        await self.blocked()
        self.ui.applicationState = 0
        self.app.install_ios_foreground_observer()
        self.app.install_ios_foreground_observer()
        await self.flush()
        self.core.resume.assert_not_called()
        self.core.native_notify_refresh.assert_called_once()
        await self.loaded()

    async def test_push_launch_waits_for_actual_activation_and_ignores_duplicates(self):
        self.app.install_ios_foreground_observer()
        await self.flush()
        await self.blocked()
        self.ui.applicationState = 1
        self.observers['UIApplicationWillEnterForegroundNotification'](None)
        await self.flush()
        await self.blocked()
        self.ui.applicationState = 0
        for _ in range(3):
            self.observers['UIApplicationDidBecomeActiveNotification'](None)
        await self.flush()
        self.core.native_notify_refresh.assert_called_once()
        await self.loaded()

    async def test_queued_push_before_activation_and_locked_account(self):
        self.core.in_background = False
        self.core.locked = True
        self.core.loop.call_soon_threadsafe(setattr, self.core, 'in_background', True)
        self.ui.applicationState = 0
        self.app.install_ios_foreground_observer()
        await self.flush()
        self.assertFalse(self.core.in_background)
        self.assertTrue(self.core.locked)
        await self.blocked()

    async def test_last_window_hidden_wins(self):
        self.core.host_windows_visible = False
        self.ui.applicationState = 0
        self.app.install_ios_foreground_observer()
        await self.flush()
        self.assertTrue(self.core.in_background)
        self.core.native_notify_refresh.assert_not_called()
        await self.blocked()

    async def test_late_server_repair_does_not_resurrect_hidden_app(self):
        gate = asyncio.Event()
        async def repair():
            await gate.wait()
            return self.app._port
        self.core.resume = repair
        self.app.install_ios_foreground_observer()
        self.ui.applicationState = 0
        self.app.resumed()
        await self.flush()
        self.assertFalse(self.core.in_background)
        self.ui.applicationState = 2
        await self.core.api_app_hidden()
        gate.set()
        await self.flush()
        await self.blocked()
