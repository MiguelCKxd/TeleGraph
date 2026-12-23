"""A native task/scene is acknowledged only after the platform host accepts the account-bound chat."""
import asyncio
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tg_ascii_mobile import ios_windows
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.native_ui import WindowVisibility


class WindowLaunchTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.core = Core(Path(directory.name), 'iOS')
        self.addCleanup(self.core.loop.close)
        self.core.accounts = SimpleNamespace(current='owner', services={'owner': SimpleNamespace(backend=object())})
        self.core.stage = 'ready'

    async def test_host_refusal_and_synchronous_success(self):
        core = self.core
        self.assertEqual(await core.api_system_window(7, 'owner'), {'opened': False})
        for result in (False, True):
            core.native_window = lambda peer, title, account, done: done(result)
            self.assertEqual(await core.api_system_window(7, 'owner'), {'opened': result})

    async def test_do_not_acknowledge_after_switch_or_lock(self):
        for change in (lambda: setattr(self.core.accounts, 'current', 'other'), lambda: setattr(self.core, 'locked', True)):
            self.core.accounts.current = 'owner'
            pending = asyncio.get_running_loop().create_future()
            self.core.native_window = lambda peer, title, account, done: pending.set_result(done)
            request = asyncio.create_task(self.core.api_system_window(7, 'owner'))
            callback = await pending
            change()
            callback(True)
            with self.assertRaisesRegex(ValueError, 'account changed'):
                await request

    async def test_only_the_last_host_backgrounds_and_locks_the_app(self):
        core = self.core
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        resume = Mock()
        core.lock_info = lambda: dict(enabled=True, delay=0, biometric=False, biometric_available=False)
        core.lock = Mock(side_effect=lambda: setattr(core, 'locked', True))
        core.sync_incoming_call_notification = Mock()
        core.keep_connected = Mock()
        visibility = WindowVisibility(core, resume)
        visibility.changed('scene', True)
        visibility.changed('main', False)
        self.assertFalse(await core.api_app_hidden())
        self.assertFalse(core.in_background)
        visibility.changed('scene', False)
        await asyncio.sleep(.01)
        self.assertTrue(core.in_background)
        self.assertTrue(core.locked)
        core.lock.assert_called_once()
        stamp = core.hidden_at
        self.assertTrue((await core.api_app_visible())['locked'])
        await core.api_app_hidden()
        self.assertEqual(stamp, core.hidden_at)
        # Reopening only the secondary scene resumes the app via the normal shell lifecycle.
        visibility.changed('scene', True)
        resume.assert_called_once()
        self.assertTrue(core.host_windows_visible)


class SceneBridgeTests(unittest.TestCase):
    """Drive the production scene delegate and activation completion with stand-ins for UIKit's objects."""

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.native = True
        self.core = SimpleNamespace(root=Path(directory.name), port=8765, token='test', account='owner', locked=False,
                                    loop=Mock(), native_interface_enabled=lambda: self.native)
        self.app = SimpleNamespace(core=self.core, on_ui_thread=lambda work: work(), chat_window_visibility=Mock())
        self.classes = {}
        self.delegates = {}

        class Base:
            def __init_subclass__(cls, **kwargs):
                super().__init_subclass__()
                self.delegates[cls.__name__] = cls

        def lookup(name):
            if name in ('UIResponder', 'NSObject'):
                return Base
            return self.classes.setdefault(name, Mock())

        objc = SimpleNamespace(ObjCClass=lookup, ObjCProtocol=lambda value: value, objc_property=lambda: None,
                               objc_method=lambda f: f, SEL=lambda s: s, objc_id=object, Block=lambda fn, *args: fn)
        modules = patch.dict(sys.modules, {'rubicon.objc': objc, 'rubicon.objc.runtime': SimpleNamespace(libobjc=Mock())})
        modules.start()
        self.addCleanup(modules.stop)
        self.application = lookup('UIApplication').sharedApplication
        self.application.supportsMultipleScenes = True
        self.application.openSessions.allObjects.return_value = []
        self.native_host = lookup('TGNativeRoot')
        self.native_host.finishChatController_completion_.side_effect = lambda controller, done: done()
        self.glass = Mock()
        changes = [patch.object(ios_windows, '_installed', False), patch.object(ios_windows, '_windows', {}),
                   patch.object(ios_windows, '_glass_windows', {}), patch.dict(sys.modules, {'tg_ascii_mobile.ios_webview': SimpleNamespace(inline_configuration=Mock())}),
                   patch('tg_ascii_mobile.ios_liquid_glass.attach', return_value=self.glass)]
        for change in changes:
            change.start()
            self.addCleanup(change.stop)
        ios_windows.install(self.app)
        self.scene = Mock()
        self.scene.ptr.value = 12
        self.session = self.scene.session
        self.session.persistentIdentifier = 'scene'
        self.window = lookup('UIWindow').alloc.return_value.initWithWindowScene_.return_value
        self.window.windowScene = self.scene
        self.delegate = self.delegates['TGChatSceneDelegate']()
        self.activity = SimpleNamespace(activityType='org.tgas.chat', title='Ana',
                                        userInfo=SimpleNamespace(objectForKey_={'peer': '201', 'account': 'owner'}.get))
        self.options = SimpleNamespace(userActivities=SimpleNamespace(count=1, anyObject=lambda: self.activity))

    def test_native_scene_uses_its_own_controller_and_web_switch_waits_for_cleanup(self):
        confirm = Mock()
        self.core.native_window(201, 'Ana', 'owner', confirm)
        confirm.assert_not_called()
        self.delegate.scene_willConnectToSession_options_(self.scene, self.session, self.options)
        self.native_host.chatControllerWithPort_token_peer_account_.assert_called_once_with(8765, 'test', 201, 'owner')
        self.assertIs(self.window.rootViewController, self.native_host.chatControllerWithPort_token_peer_account_.return_value)
        confirm.assert_called_once_with(True)
        self.assertIsNone(self.app.qr_chat_window(201, 'owner'))  # Mock scene is not foreground-active yet.
        self.scene.activationState = 0
        self.assertIs(self.app.qr_chat_window(201, 'owner'), self.window)
        self.assertIsNone(self.app.qr_chat_window(201, 'another'))

        cleanups = []
        self.native_host.finishChatController_completion_.side_effect = lambda _, done: cleanups.append(done)
        self.native = False
        self.app.reload_ios_chat_windows()
        self.classes['WKWebView'].alloc.assert_not_called()
        cleanups.pop()()
        web = ios_windows._windows[12][1]
        web.loadRequest_.assert_called_once()
        self.classes['NSURL'].URLWithString.assert_called_with('http://127.0.0.1:8765/?t=test&platform=iOS&top=0&bottom=0&chat=201&window=1&account=owner')
        self.native = True
        self.core.port = 8766
        self.app.reload_ios_chat_windows(port_changed=True)
        self.native_host.chatControllerWithPort_token_peer_account_.assert_called_with(8766, 'test', 201, 'owner')
        self.glass.detach.assert_called_once()

    def test_unavailable_native_controller_requests_floating_fallback(self):
        self.native_host.chatControllerWithPort_token_peer_account_.return_value = None
        confirm = Mock()
        self.core.native_window(201, 'Ana', 'owner', confirm)
        self.delegate.scene_willConnectToSession_options_(self.scene, self.session, self.options)
        confirm.assert_called_once_with(False)
        self.application.requestSceneSessionDestruction_options_errorHandler_.assert_called_once()
        self.assertFalse(ios_windows._windows)

    def test_disconnect_rechecks_owner_on_the_core_loop(self):
        # Account A closes its web scene. The core services the queued close
        # only after switching to B, which has the very same peer open.
        self.native = False
        self.delegate.scene_willConnectToSession_options_(self.scene, self.session, self.options)
        with TemporaryDirectory() as folder:
            real = Core(Path(folder), 'iOS')
            self.addCleanup(real.loop.close)
            real.accounts = SimpleNamespace(current='owner', entries=[], services={})
            self.core.api_close = real.api_close
            with patch('asyncio.run_coroutine_threadsafe') as enqueue:
                self.delegate.sceneDidDisconnect_(self.scene)
            queued = enqueue.call_args.args[0]
            real.accounts.current = 'B'
            real.window_peers.add(201)
            with self.assertRaisesRegex(ValueError, 'account changed'):
                asyncio.run(queued)
            self.assertIn(201, real.window_peers)
