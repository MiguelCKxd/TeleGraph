"""Wear OS: real UI routing and worker methods, synthetic state and Android callbacks."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.backend import Chat, Message
from tg_ascii_mobile.core import Core
from tg_ascii_watch import app as wear


def bind(app, *names):
    for name in names:
        setattr(app, name, getattr(wear.TgAsciiWatch, name).__get__(app))
    return app


def view():
    app = NS(navigation=1, active_account='a', stage='loading', screen=None, chats=[],
             core=NS(locked=False, stage='loading', account='a'), loop=asyncio.get_running_loop(),
             show_chats=Mock(), run=Mock(), open_chat=Mock(), toast=Mock(), open_peer=None,
             display_name='Demo', label=lambda text, *a, **k: text, logo_row=Mock(), page=Mock(),
             button=lambda text, action, **k: (text, action), voice=None, open_notification_chat=Mock())
    return bind(app, 'show_note', 'route', 'show_kept_chats', 'on_event', 'got_chats', 'open_list_chat')


class Lifecycle(IsolatedAsyncioTestCase):
    async def test_real_connecting_note_accepts_saved_chats_once_authorized(self):
        app = view()
        app.route()
        self.assertEqual(app.screen, 'note')
        done = app.run.call_args.kwargs['done']
        done([dict(id=5, name='safe')])
        self.assertEqual(app.chats, [dict(id=5, name='safe')])
        app.show_chats.assert_called_once()

    async def test_cached_rows_rejected_if_core_moves_ahead_of_ui(self):
        for change in (dict(locked=True), dict(account='b'), dict(stage='phone')):
            app = view()
            app.route()
            app.core.__dict__.update(change)
            app.run.call_args.kwargs['done']([dict(id=5, name='stale')])
            self.assertFalse(app.chats)
            app.show_chats.assert_not_called()

    async def test_new_account_cannot_inherit_list_stories_or_unsent_rows(self):
        app = view()
        app.screen = 'chats'
        app.stage = 'ready'
        app.core.account = 'b'
        app.chats = [dict(id=5, name='old')]
        app.story_groups, app._stories_owner = [dict(name='old')], 'a'
        app.translations, app.outbox, app.chat_draft = {'4': 'old'}, [dict(text='old')], 'old'
        app.pending_open = ('a', 5)
        app.on_event(dict(type='stage', account='b', data=dict(stage='loading', account='b')))
        self.assertEqual((app.chats, app.story_groups, app.translations, app.outbox, app.chat_draft,
                          app.pending_open), ([], [], {}, [], '', None))

    async def test_ready_list_rejected_after_lock_or_recent_relogin(self):
        for change in (dict(locked=True), dict(account='b'), dict(stage='phone')):
            app = view()
            app.stage = app.core.stage = 'ready'
            app.route()
            app.core.__dict__.update(change)
            app.run.call_args.kwargs['done']([dict(id=5, name='old')])
            app.show_chats.assert_not_called()
            self.assertFalse(app.chats)

    async def test_story_results_cannot_force_their_way_back_after_closing(self):
        for value in (dict(groups=[]), ConnectionError()):
            app = view()
            app.stage = app.core.stage = 'ready'
            app.draw_stories = Mock()
            app.call = AsyncMock(side_effect=[value])
            bind(app, 'open_stories')
            app.open_stories()
            app.screen = 'chats'
            await asyncio.sleep(0)
            app.draw_stories.assert_not_called()
            self.assertEqual(app.page.call_count, 1)

    async def test_late_open_does_not_close_the_detail_screen(self):
        app = view()
        app.show_chat = Mock()
        app.stage = app.core.stage = 'ready'
        wear.TgAsciiWatch.open_chat(app, {'id': 5, 'name': 'demo', 'kind': 'user'})
        app.screen = 'contact_card'
        app.run.call_args.kwargs['done']({'messages': [dict(id=4)]})
        self.assertEqual(app.messages, [dict(id=4)])
        self.assertEqual(app.show_chat.call_count, 1)

    async def test_notification_taken_during_a_profile_change_never_opens(self):
        app = view()
        app.stage = app.core.stage = 'ready'
        async def take(*args):
            app.core.account = 'b'
            return dict(account='a', peer=5)
        app.call = take
        wear.TgAsciiWatch.open_notification_chat(app)
        await asyncio.sleep(0)
        app.open_chat.assert_not_called()

    async def test_delayed_second_notification_is_not_lost(self):
        app = view()
        app.stage = app.core.stage = 'ready'
        started, release = asyncio.Event(), asyncio.Event()
        async def take(*args):
            if not started.is_set():
                started.set()
                await release.wait()
                return None
            return dict(account='a', peer=7)
        app.call = take
        bind(app, 'open_notification_chat')
        app.open_notification_chat()
        await asyncio.wait_for(started.wait(), 1)
        for _ in range(10):
            app.open_notification_chat()
        release.set()
        for _ in range(4):
            await asyncio.sleep(0)
        app.open_chat.assert_called_once_with({'id': 7, 'name': ''})

    async def test_first_qr_failure_leaves_loading_with_an_action(self):
        app = view()
        app.stage, app.screen = 'qr', 'login'
        app.show_phone, app.show_qr = Mock(), Mock()
        app.core.stage = 'phone'
        core = NS(accounts=NS(login_qr=AsyncMock(side_effect=ConnectionError())), qr_task=None,
                  system='Wear OS', loop=app.loop, emit=lambda kind, data: app.on_event(
                      dict(type=kind, account='a', data=data)))
        await Core.api_login_qr(core)
        await core.qr_task
        self.assertEqual(app.stage, 'phone')
        app.show_phone.assert_called_once()
        app.show_qr.assert_not_called()

    async def test_wear_qr_does_not_build_two_unused_representations(self):
        packets = []
        async def send(publish):
            publish('synthetic')
            return 'password'
        core = NS(accounts=NS(login_qr=send), qr_task=None, system='Wear OS',
                  loop=asyncio.get_running_loop(), emit=lambda *args: packets.append(args), after_login=Mock())
        with patch('tg_ascii_mobile.core.qr_svg') as svg, patch('tg_ascii_mobile.core.qr_matrix') as matrix:
            await Core.api_login_qr(core)
            await core.qr_task
        svg.assert_not_called()
        matrix.assert_not_called()
        self.assertEqual(packets, [('qr', {'url': 'synthetic'})])
        core.after_login.assert_called_once_with('password')

    async def test_foreground_channel_uses_native_delivery_and_deduplicates(self):
        core = Core(Path(self.enterContext(TemporaryDirectory())), 'Wear OS')
        self.addCleanup(core.loop.close)
        backend = NS(notification_policy=AsyncMock(return_value=dict(enabled=True, preview=True, sound=True)))
        core.accounts = NS(current='a', entries={'a': {}}, identities={'a': 41},
                           services={'a': NS(backend=backend)})
        core.prefs = NS(values={'notifications': True, 'notify_preview': True})
        core.stage, core.in_background, core.native_notify = 'ready', False, Mock()
        core.chats = [Chat(-5, 'channel', kind='channel')]
        main = asyncio.Queue()
        core.subscribers.add(main)
        message = Message(8, 'QA', 'demo', '10:00')
        for _ in range(2):
            await core.notify('a', -5, message)
        core.native_notify.assert_called_once()
        self.assertNotIn('reply_user', core.native_notify.call_args.kwargs)
        self.assertTrue(main.empty())

    async def test_counter_survives_four_lines_on_small_screen(self):
        with patch.dict(wear.SCREEN, width=160, font_scale=1.5):
            app = NS(screen='chats', look={}, font_points=lambda n: n)
            widget = Mock()
            wear.TgAsciiWatch.wrap_button(app, widget, 'W' * 26 + '  [1234]', 11)
            native = widget._impl.native
            caption = native.setText.call_args.args[0]
            self.assertGreaterEqual(native.setMaxLines.call_args.args[0], caption.count('\n') + 1)

    async def test_cancel_during_voice_stop_discards_staged_recording(self):
        app = view()
        bind(app, 'send_voice', 'cancel_voice', 'back_from_voice')
        app.screen, app.open_peer, app.show_chat = 'voice', 5, Mock()
        app.stage = app.core.stage = 'ready'
        app.voice = dict(recording=True, peer=5, topic=None, account='a')
        entered, release = asyncio.Event(), asyncio.Event()
        async def service(method, **params):
            if method == 'voice_stop':
                entered.set()
                await release.wait()
                return dict(key='fake.ogg', preview='fake.ogg', duration=2)
        app.call = AsyncMock(side_effect=service)
        app.send_voice()
        await asyncio.wait_for(entered.wait(), 1)
        app.cancel_voice()
        release.set()
        await asyncio.sleep(0)
        self.assertEqual([x.args[0] for x in app.call.await_args_list], ['voice_stop', 'discard_files'])
        self.assertEqual(app.call.await_args.kwargs['keys'], ['fake.ogg'])

    async def test_story_reply_double_tap_and_new_typing(self):
        app = view()
        app.stage = app.core.stage = 'ready'
        app.look, app.draw_stories, app.react_story = {}, Mock(), Mock()
        app.label = lambda text, *a, **k: NS(text=text)
        app.story_groups = [dict(peer=7, name='Demo', own=False, kind='user', read_max=5,
            stories=[dict(id=4, caption='demo', kind='photo', reaction=None)])]
        app.text_input = Mock(return_value=NS(value='first'))
        app.call, app.compact_buttons = AsyncMock(return_value={}), Mock(return_value=[])
        app.fresh_stories = wear.TgAsciiWatch.fresh_stories
        with patch.multiple(wear.toga, ImageView=Mock(), Box=Mock()):
            wear.TgAsciiWatch.open_story(app, 0)
        field = app.text_input.return_value
        field.on_confirm()
        field.on_confirm()
        field.value = 'second'
        app.run.call_args.kwargs['done']({'ok': True})
        self.assertEqual((app.run.call_count, field.value), (1, 'second'))
        field.on_confirm()
        self.assertEqual(app.run.call_args.kwargs['request']['text'], 'second')
        app.run.call_args.kwargs['failed']('offline')
        self.assertEqual(field.value, 'second')
        field.on_confirm()
        app.run.call_args.kwargs['done']({'ok': True})
        self.assertEqual(field.value, '')

    async def test_already_consumed_first_route_does_not_hide_newer_tap(self):
        app = view()
        app.stage = app.core.stage = 'ready'
        bind(app, 'open_notification_chat')
        def opened(row):
            app.navigation += 1
        app.open_chat.side_effect = opened
        async def take(*args):
            if app.call.await_count == 1:
                app.open_notification_chat()
                return dict(account='a', peer=5)
            return dict(account='a', peer=7)
        app.call = AsyncMock(side_effect=take)
        app.open_notification_chat()
        for _ in range(4):
            await asyncio.sleep(0)
        self.assertEqual(app.open_chat.call_args.args[0]['id'], 7)

    async def test_back_gesture_in_news_settings_returns_to_news(self):
        import sys
        app = view()
        app.screen, app.refresh_news = 'news_settings', Mock()
        activity = Mock()
        with patch.dict(sys.modules, {'android.os': NS(Build=NS(VERSION=NS(SDK_INT=35))), 'java': NS(dynamic_proxy=lambda base: object, jclass=Mock()),
                'android.window': NS(OnBackInvokedCallback=object, OnBackInvokedDispatcher=Mock())}):
            wear.TgAsciiWatch.install_back(app, activity)
        app._back.onBackInvoked()
        await asyncio.sleep(0)
        app.refresh_news.assert_called_once()
        activity.moveTaskToBack.assert_not_called()

    async def test_late_older_page_does_not_repopulate_a_locked_watch(self):
        app = view()
        app.messages = [dict(id=5)]
        app.open_peer, app.screen, app.loading_older, app.show_chat = 5, 'chat', False, Mock()
        async def load(*args, **kwargs):
            app.core.locked = True
            return [dict(id=4)]
        app.call = load
        wear.TgAsciiWatch.load_older(app)
        await asyncio.sleep(0)
        self.assertEqual(app.messages, [dict(id=5)])

    async def test_cancelled_qr_cannot_publish_after_restart(self):
        app = view()
        entered = asyncio.Event()
        async def late(publish):
            entered.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                publish('late')
                return 'password'
        core = NS(accounts=NS(login_qr=late), qr_task=None, system='Wear OS',
                  loop=app.loop, emit=Mock(), after_login=Mock())
        await Core.api_login_qr(core)
        await asyncio.wait_for(entered.wait(), 1)
        task = core.qr_task
        await Core.api_login_qr_cancel(core)
        await task
        core.emit.assert_not_called()
        core.after_login.assert_not_called()

    async def test_old_preview_with_unknown_spoilers_stays_out_of_title_and_talkback(self):
        core = Core(Path(self.enterContext(TemporaryDirectory())), 'Wear OS')
        self.addCleanup(core.loop.close)
        core.chats = [Chat(5, 'demo')]
        core.previews = {5: dict(text='PRIVATE')}
        core.accounts = NS(current='a', services={'a': NS(backend=None)}, identities={'a': 41})
        core.prefs = NS(values={'offline_copy': True})
        caption = wear.chat_rows(core.visible_chat_rows())[0][1]
        self.assertEqual(caption, 'demo')
        core.previews[5].update(preview_formats=[])
        self.assertEqual(wear.chat_rows(core.visible_chat_rows())[0][1], 'demo\nPRIVATE')
        core.previews[5].update(preview_formats=[[0, 7, 'spoiler']])
        self.assertNotIn('PRIVATE', wear.chat_rows(core.visible_chat_rows())[0][1])

    async def test_state_service_and_real_note_allow_only_matching_cached_identity(self):
        app = view()
        core = app.core = Core(Path(self.enterContext(TemporaryDirectory())), 'Wear OS')
        self.addCleanup(core.loop.close)
        service = NS(backend=None, saved_session=lambda: True)
        core.accounts = NS(current='a', services={'a': service}, identities={'a': 41})
        core.chats, core.prefs = [Chat(5, 'saved')], NS(values={'offline_copy': True})
        core._snapshot_owner, core._snapshot_identity, core._cached_session = 'a', 41, service
        for identity in (42, 41):
            core.accounts.identities['a'] = identity
            app.route()
            app.run.call_args.kwargs['done'](await core.call('chats', {}))
            self.assertEqual([row['id'] for row in app.chats], [5] if identity == 41 else [])
