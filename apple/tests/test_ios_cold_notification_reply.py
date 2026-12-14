import asyncio
import importlib.util
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii_mobile import notify_native
from tg_ascii_mobile.notify_native import _IOSReplyActions


class ColdLaunchTests(unittest.TestCase):
    def test_presenter_installed_synchronously_before_window_or_webview(self):
        events = []
        class WindowReached(Exception):
            pass

        class TogaApp:
            pass

        def make_core(*args, **kwargs):
            events.append('core')
            return SimpleNamespace(port=12345)

        modules = {
            'toga': SimpleNamespace(App=TogaApp, MainWindow=Mock(side_effect=WindowReached)),
            'toga.style': SimpleNamespace(Pack=object),
            'tg_ascii_mobile.runtime': SimpleNamespace(get_core=make_core),
            'tg_ascii_mobile.ios_companions': SimpleNamespace(prepare_companions=lambda: None),
            'tg_ascii_mobile.launch_appearance': SimpleNamespace(
                launch_appearance=None, set_android_typeface=None, set_apple_typeface=None, set_launch_wallpaper=None),
        }
        source = Path(notify_native.__file__).with_name('app.py')
        spec = importlib.util.spec_from_file_location('tg_ascii_mobile.cold_start_test', source)
        shell = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, modules):
            spec.loader.exec_module(shell)
            app = shell.TgAsciiMobile()
            app.formal_name = 'QA'
            app.paths = SimpleNamespace(data=Path('.'))
            with patch.object(shell, 'system_name', return_value='iOS'), \
                    patch.object(shell, 'device_locale', return_value='es'), \
                    patch.object(notify_native, 'install_ios', side_effect=lambda app: events.append('delegate')), \
                    self.assertRaises(WindowReached):
                app.startup()
        self.assertEqual(events, ['core', 'delegate'])


class ColdActionTests(unittest.IsolatedAsyncioTestCase):
    async def test_duplicate_callbacks_share_the_same_send_and_completion(self):
        started = asyncio.Event()
        resume = asyncio.Event()
        async def send(*args, still_authorized):
            started.set()
            await resume.wait()
            self.assertTrue(still_authorized())
            return 'sent'

        client = SimpleNamespace(reply_from_notification=AsyncMock(side_effect=send))
        gate = _IOSReplyActions()
        args = (client, 42, 2, 7, 'Café', 'qa-card', time.monotonic() + 2)
        first = asyncio.create_task(gate.deliver(*args))
        await started.wait()
        second = asyncio.create_task(gate.deliver(*args))
        await asyncio.sleep(0)
        resume.set()
        self.assertEqual(await asyncio.gather(first, second), ['sent', 'sent'])
        self.assertEqual(await gate.deliver(*args), 'sent')
        client.reply_from_notification.assert_awaited_once()
        self.assertFalse(gate.pending)

    async def test_separate_messages_and_retry_after_lock(self):
        core = SimpleNamespace(reply_from_notification=AsyncMock(side_effect=['locked', 'sent', 'sent']))
        gate = _IOSReplyActions()
        deadline = time.monotonic() + 2
        for mid, expected in [(7, 'locked'), (7, 'sent'), (8, 'sent')]:
            self.assertEqual(await gate.deliver(core, 42, 2, mid, 'Café', 'qa-card', deadline), expected)
        self.assertEqual(core.reply_from_notification.await_count, 3)

    async def test_expired_or_stalled_startup_does_not_send_later(self):
        async def wait(*args, **kwargs):
            await asyncio.Event().wait()
        core = SimpleNamespace(reply_from_notification=AsyncMock(side_effect=wait))
        gate = _IOSReplyActions()
        args = (core, 42, 2, 7, 'Café', 'qa-card')
        self.assertEqual(await gate.deliver(*args, time.monotonic() - 1), 'offline')
        core.reply_from_notification.assert_not_awaited()
        self.assertEqual(await gate.deliver(*args, time.monotonic() + .02), 'offline')
        self.assertFalse(gate.sent)
        self.assertFalse(gate.pending)
