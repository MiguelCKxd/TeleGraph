"""Offline regression tests for the Wear window, including API 30 and delayed core responses."""
import asyncio
from concurrent.futures import Future
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

import tg_ascii_watch.app as wear
from tg_ascii_watch.app import TgAsciiWatch as Watch
from tg_ascii_mobile import runtime
from tg_ascii_mobile.core import Core


def bind(app, *names):
    for name in names:
        setattr(app, name, getattr(Watch, name).__get__(app))
    return app


class Launch(IsolatedAsyncioTestCase):
    async def test_first_frame_does_not_wait_or_fetch_before_worker_ready(self):
        for fail in (True, False):
            with self.subTest(fail=fail):
                core = NS(root=Path('unused'), subscribers=set(), started=Future(), START_TIMEOUT=3)
                window = Mock()
                app = NS(paths=NS(data=core.root), loop=asyncio.get_running_loop(), formal_name='QA',
                         update_screen_metrics=Mock(), adapt_chrome=Mock(), load_wear_look=Mock(),
                         show_note=Mock(), refresh=AsyncMock(), screen=None)
                with patch('tg_ascii_mobile.runtime.get_core', return_value=core) as get, \
                     patch('tg_ascii_mobile.app.device_locale', return_value='es'), \
                     patch.object(wear.toga, 'MainWindow', return_value=window):
                    Watch.startup(app)
                    window.show.assert_called_once()
                    await asyncio.sleep(0)
                    self.assertFalse(get.call_args.kwargs.get('wait', True))
                    app.refresh.assert_not_called()
                    if fail:
                        core.started.set_exception(OSError('synthetic'))
                    else:
                        core.started.set_result(9000)
                    for _ in range(8):
                        await asyncio.sleep(0)
                    if fail:
                        app.refresh.assert_not_called()
                        self.assertEqual(app.show_note.call_count, 2)
                    else:
                        app.refresh.assert_awaited_once()

    async def test_background_start_never_waits_under_the_shared_lock(self):
        checks = []

        class Fake:
            START_TIMEOUT = 1

            def __init__(self, *args):
                self.started = NS(result=lambda timeout: checks.append(runtime._lock.locked()))

            def start(self, wait=True):
                if wait:
                    self.started.result(timeout=1)

        with patch.object(runtime, '_running', None), patch('tg_ascii_mobile.core.Core', Fake):
            runtime.get_core(Path('unused'), 'Wear OS', 'es', background_notify=Mock())
        self.assertEqual(checks, [False])

    async def test_cached_rows_from_authenticated_session_while_connecting(self):
        with TemporaryDirectory() as folder:
            core = Core(Path(folder), 'Wear OS')
            core.loop.close()
            service = NS(saved_session=lambda: True)
            core.accounts = NS(current='a', services={'a': service}, identities={'a': 11})
            core._cached_session = service
            core._snapshot_owner, core._snapshot_identity = 'a', 11
            core.prefs = NS(values={'offline_copy': True})
            core.chats = [{'id': 42, 'name': 'QA'}]
            core.visible_chat_rows = lambda: core.chats
            app = bind(NS(stage='loading', navigation=1, active_account='a', display_name='QA', core=core,
                          chats=[], show_chats=Mock(), logo_row=Mock(), page=Mock(), label=Mock(), run=Mock()),
                       'show_note', 'show_kept_chats')
            for invalid in ('identity', 'lock', 'owner', 'left', 'none'):
                core.locked = False
                core.accounts.current = 'a'
                core._snapshot_identity = 99 if invalid == 'identity' else 11
                Watch.route(app)
                self.assertEqual(app.screen, 'note')
                rows = await core.call('chats', {})
                if invalid == 'lock':
                    core.locked = True
                if invalid == 'owner':
                    core.accounts.current = 'b'
                if invalid == 'left':
                    app.screen = 'logos'
                app.run.call_args.kwargs['done'](rows)
                self.assertEqual(app.show_chats.call_count, int(invalid == 'none'), invalid)
            self.assertEqual(app.chats, core.chats)

    async def test_foreground_recovers_only_a_disconnected_unlocked_watch(self):
        from tg_ascii_mobile.app import TgAsciiMobile
        activity = Mock()
        activity.getPackageName.return_value = 'org.tgas.wear'
        core = NS(api_app_visible=AsyncMock(), api_app_hidden=AsyncMock(), resume=AsyncMock(),
                  stage='ready', in_background=False, account='a', loop=asyncio.get_running_loop())
        app = NS(_impl=NS(native=activity), core=core, main_window=NS(), install_back=Mock(),
                 update_screen_metrics=lambda: False, resume_display=Mock(), active_account='a', colour=lambda c: c,
                 loop=core.loop, receive_wear_look=Mock(), screen='chat', show_locked=Mock())
        with patch.object(TgAsciiMobile, 'install_icon_switcher'), patch.object(TgAsciiMobile, 'install_android_opener'), \
             patch('tg_ascii_mobile.voice_native.install_android'), \
             patch('tg_ascii_mobile.notify_native.install_wear_notifications'), \
             patch.dict('sys.modules', {'android.graphics': NS(Color=Mock())}):
            Watch.adapt_chrome(app)
        for connection, locked, count in (('online', False, 0), ('offline', True, 0), ('offline', False, 1)):
            core.connection, core.locked = connection, locked
            core.api_app_visible.return_value = {'locked': locked}
            app.main_window.on_hide()
            app.main_window.on_show()
            app.main_window.on_show()
            for _ in range(6):
                await asyncio.sleep(0)
            self.assertEqual(core.resume.await_count, count)
        self.assertEqual(app.resume_display.call_count, 2)


class Back(TestCase):
    def test_api_30_to_36_and_nested_screens(self):
        for sdk in (30, 31, 32, 33, 36):
            with self.subTest(sdk=sdk):
                activity, bridge = Mock(), Mock()
                app = NS(loop=NS(call_soon=lambda f: f()), screen='chat', stage='ready', close_chat=Mock(),
                         cancel_voice=Mock(), refresh_news=Mock(), show_chat=Mock(), show_chats=Mock())
                modules = {'android.os': NS(Build=NS(VERSION=NS(SDK_INT=sdk))),
                           'java': NS(dynamic_proxy=lambda base: object, jclass=lambda name: object),
                           'android.window': None if sdk < 33 else NS(OnBackInvokedCallback=object,
                                                               OnBackInvokedDispatcher=NS(PRIORITY_DEFAULT=0)),
                           'org.tgas.launcher': NS(WatchBack=bridge)}
                with patch.dict('sys.modules', modules):
                    Watch.install_back(app, activity)
                if sdk < 33:
                    bridge.install.assert_called_once()
                    back = bridge.install.call_args.args[1].run
                else:
                    back = activity.getOnBackInvokedDispatcher().registerOnBackInvokedCallback.call_args.args[1].onBackInvoked
                back()
                app.close_chat.assert_called_once()
                for screen in ('edit_message', 'bot_link', 'message_dates'):
                    app.screen = screen
                    back()
                self.assertEqual(app.show_chat.call_count, 3)
                app.screen = 'news_settings'
                back()
                app.refresh_news.assert_called_once()
                app.screen = 'voice'
                back()
                app.cancel_voice.assert_called_once()
                activity.moveTaskToBack.assert_not_called()
                app.screen = 'chats'
                back()
                activity.moveTaskToBack.assert_called_once_with(True)
