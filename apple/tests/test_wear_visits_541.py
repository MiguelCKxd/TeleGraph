"""Wear OS, local data and fake controls. Delayed responses must respect the current visit."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

import tg_ascii_watch.app as wear
from tg_ascii_watch.app import TgAsciiWatch as Watch
from tg_ascii_mobile.core import Core
from tg_ascii.drafts import DraftStore


def bind(app, *names):
    for name in names:
        setattr(app, name, getattr(Watch, name).__get__(app))
    return app


class Chat(IsolatedAsyncioTestCase):
    def setUp(self):
        self.tasks = []
        self.app = bind(NS(navigation=1, screen='chats', active_account='account', chats=[], run=Mock(), voice=None,
                           core=NS(account='account', locked=False, connection='online', native_voice=None),
                           loop=NS(create_task=self.tasks.append, call_later=Mock()), show_chat=Mock(),
                           label=Mock(), button=Mock(), page=Mock(), toast=Mock(), call=AsyncMock(),
                           close_chat=Mock(), open_topics=Mock(), look={}, show_chats=Mock()),
                        'open_chat', 'on_event', 'start_voice', 'cancel_voice', 'send_voice', 'draw_voice',
                        'back_from_voice', 'resume_display', 'open_stories', 'draw_stories', 'open_story')
        self.app.open_chat({'id': 42, 'name': 'QA', 'kind': 'group', 'poll_votes': 3})
        self.opened = self.app.run.call_args.kwargs['done']
        self.app.show_chat.reset_mock()
        self.app.screen = 'chat'
        self.addCleanup(lambda: [work.close() for work in self.tasks])

    async def test_open_late_after_card_and_while_hidden(self):
        app = self.app
        app.screen = 'contact_card'
        self.opened({'messages': [{'id': 5}]})
        self.assertEqual(app.messages, [{'id': 5}])
        app.show_chat.assert_not_called()
        app.screen, app._hidden = 'chat', True
        self.opened({'messages': [{'id': 6}]})
        app.show_chat.assert_not_called()
        app.resume_display()
        app.show_chat.assert_called_once()

    async def test_cancel_during_voice_stop_does_not_send_or_cancel_new_take(self):
        app = self.app
        app.show_chat.side_effect = lambda **kwargs: setattr(app, "screen", "chat")
        app.start_voice()
        app.voice['recording'] = True
        app.send_voice()

        async def finish(method, **params):
            if method == 'voice_stop':
                app.cancel_voice()
                app.start_voice()
                return {'key': 'qa.ogg', 'duration': 2, 'preview': 'qa.ogg'}

        app.call.side_effect = finish
        await self.tasks.pop()  # Send, with cancellation before the recorder returns.
        self.assertEqual([c.args[0] for c in app.call.await_args_list], ['voice_stop', 'discard_files'])
        self.assertEqual(app.call.await_args.kwargs['keys'], ['qa.ogg'])
        self.assertIsNotNone(app.voice)

    async def test_voice_cancel_retains_poll_and_mention_actions_and_stops_before_capture(self):
        app = self.app
        app.chat_ready = True
        app.show_chat.side_effect = lambda **kwargs: setattr(app, 'screen', 'chat')
        self.assertTrue(app._compact.current() and app._polls.current())
        app.start_voice()
        app.cancel_voice()
        await self.tasks.pop()
        self.assertTrue(app._compact.current() and app._polls.current())
        app.call.assert_not_awaited()

    async def test_returned_story_list_cannot_replace_chats_or_render_an_error_after_back(self):
        app = self.app
        app.show_chats.side_effect = lambda: setattr(app, 'screen', 'chats')
        for error in (None, OSError('synthetic')):
            async def late(*args, **kwargs):
                app.show_chats()
                if error:
                    raise error
                return {'groups': [], 'account': 'account'}

            app.call = AsyncMock(side_effect=late)
            app.open_stories()
            app.page.reset_mock()
            await self.tasks.pop()
            app.call.assert_awaited_once()
            app.page.assert_not_called()
            self.assertEqual(app.screen, 'chats')

    async def test_story_reply_only_once_and_new_input_survives_old_success(self):
        app = self.app
        app.story_groups = [{'peer': 42, 'name': 'QA', 'own': False, 'kind': 'user', 'read_max': 1,
                             'stories': [{'id': 1, 'kind': 'photo', 'caption': '', 'reaction': None}]}]
        app.text_input = Mock(return_value=NS(value='first'))
        app.react_story = Mock()
        app.run.reset_mock()
        with patch.object(wear.toga, 'ImageView'), patch.object(wear.toga, 'Box'):
            app.open_story(0, 0)
        field = app.text_input.return_value
        field.on_confirm()
        field.on_confirm()
        field.value = 'second'
        app.run.call_args.kwargs['done']({'ok': True})
        self.assertEqual((app.run.call_count, field.value), (1, 'second'))
        field.on_confirm()
        self.assertEqual(app.run.call_count, 2)
        app.run.call_args.kwargs['failed']('offline')
        field.on_confirm()
        self.assertEqual(app.run.call_count, 3)

    async def test_oversize_story_reply_never_reaches_a_truncating_transport(self):
        app = self.app
        app.story_groups = [{'peer': 42, 'name': 'QA', 'own': False, 'kind': 'user', 'read_max': 1,
                             'stories': [{'id': 1, 'kind': 'photo', 'caption': '', 'reaction': None}]}]
        app.text_input = Mock(return_value=NS(value='x' * 4097))
        app.react_story = Mock()
        app.run.reset_mock()
        with patch.object(wear.toga, 'ImageView'), patch.object(wear.toga, 'Box'):
            app.open_story(0, 0)
        field = app.text_input.return_value
        field.on_confirm()
        app.run.assert_not_called()
        app.toast.assert_called_once()
        self.assertEqual(len(field.value), 4097)
        field.value = 'x' * 4096
        field.on_confirm()
        self.assertEqual(app.run.call_args.kwargs['request']['text'], field.value)

    async def test_reply_does_not_erase_a_regular_chat_draft_never_loaded_in_the_watch_field(self):
        app = self.app
        with TemporaryDirectory() as folder:
            core = Core(Path(folder), 'Wear OS')
            core.loop.close()
            core.loop = asyncio.get_running_loop()
            core.accounts = NS(current='account', services={'account': NS(backend=NS())})
            core.stage = 'ready'
            core.outbox = NS(add=Mock())
            core.schedule_draft_sync = Mock()
            record = {'text': 'keep', 'formats': [(0, 4, 'bold', '')], 'reply': 3}
            core.set_draft(42, record)
            self.opened({'draft': core.draft_record(42), 'messages': []})
            app.main_window = NS(content=None)
            app.saved_position = lambda key: None
            app.colour = lambda color: color
            app.chat_title = Watch.chat_title.__get__(app)
            app.chat_ready = True
            field = NS()

            def make_field(**opts):
                field.value, field.on_confirm = opts['value'], opts['on_confirm']
                return field

            app.text_input = make_field
            app.run.reset_mock()
            with patch.object(wear.toga, 'Box'), patch.object(wear, 'restore_chat_scroll'):
                Watch.show_chat(app)
            self.assertEqual(field.value, '')
            field.value = 'fresh'
            field.on_confirm(field)
            args = dict(app.run.call_args.kwargs)
            args.pop('failed')
            await core.api_send(**args)
            core.outbox.add.assert_called_once()
            saved = DraftStore(core.root / 'mobile').get('account', 42) or {}
            self.assertEqual((saved.get('text'), saved.get('reply'), saved.get('formats')),
                             ('keep', 3, record['formats']))

    async def test_messages_and_translations_evict_together(self):
        app = self.app
        app.screen = 'contact_card'
        for i in range(600):
            app.on_event({'type': 'message', 'data': {'peer': 42, 'message': {'id': i, 'text': 'QA'}}})
            app.translations[str(i)] = 'x' * 4096
        self.assertEqual(len(app.messages), wear.KEEP)
        self.assertEqual(len(app.translations), wear.KEEP)
        app.on_event({'type': 'history', 'data': {'peer': 42, 'messages': []}})
        self.assertFalse(app.translations)

    async def test_no_avatar_io_for_hidden_page(self):
        app = self.app
        cache = NS(images={}, retry={}, loading=set(), scope=('account', 42, app.navigation))
        app.load_sender = Watch.load_sender.__get__(app)
        app._senders = app._picture_page = cache
        app._chat_pictures = {7: (None, [])}
        app._hidden = True
        app.core.avatar_file = AsyncMock(return_value=None)
        app.core.loop = asyncio.get_running_loop()
        await Watch.load_sender(app, 7, 'account', 42, cache)
        app.core.avatar_file.assert_not_awaited()
        app.resume_display()
        app.show_chat.assert_not_called()
        await self.tasks.pop()
        app.core.avatar_file.assert_awaited_once_with(7)


class SmallScreen(TestCase):
    def test_long_unread_title_even_without_a_preview(self):
        title = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ  [98765]'
        for width, scale in ((144, 1.8), (160, 1.5), (192, 1.3), (227, 1)):
            with self.subTest(width=width), patch.dict(wear.SCREEN, width=width, font_scale=scale):
                app = NS(screen='chats', look={}, font_points=lambda x: x)
                widget = Mock()
                Watch.wrap_button(app, widget, title, 11)
                native = widget._impl.native
                caption = native.setText.call_args.args[0]
                self.assertGreaterEqual(native.setMaxLines.call_args.args[0], len(caption.splitlines()))
                self.assertLessEqual(max(map(len, caption.splitlines())) * wear.POINT_WIDTH * 11 * scale,
                                     width - 2 * wear.SIDE)


class Ownership(IsolatedAsyncioTestCase):
    async def test_unscoped_actions_checked_on_core_loop_before_use(self):
        for method in ('edit', 'secret_discard', 'secret_start', 'secret_info', 'secret_ttl', 'secret_rekey', 'close'):
            with self.subTest(method=method):
                jobs = []
                core = NS(account='a', locked=False, stage='ready', call=AsyncMock(), loop=asyncio.get_running_loop())
                app = bind(NS(active_account='a', loop=NS(create_task=jobs.append), core=core, toast=Mock()),
                           'run', 'call')
                done = Mock()
                app.run(method, peer=42, done=done)
                core.account = 'b'  # The worker has switched. Its stage event still waits in the UI queue.
                await jobs.pop()
                core.call.assert_not_awaited()
                done.assert_not_called()
                app.toast.assert_not_called()
                core.account = 'a'
                app.run(method, peer=42, done=done)
                await jobs.pop()
                core.call.assert_awaited_once_with(method, {'peer': 42})
                done.assert_called_once()

    async def test_resync_cancels_an_orphaned_recorder(self):
        jobs = []
        app = NS(voice={'recording': True}, show_note=Mock(), run=Mock(), navigation=9, refresh=AsyncMock(),
                 screen='voice', loop=NS(create_task=jobs.append))
        Watch.resync_events(app)
        await jobs.pop()
        self.assertIsNone(app.voice)
        app.run.assert_called_once_with('voice_cancel', capture=wear.VOICE)

    async def test_stale_failure_is_not_shown_to_next_account(self):
        jobs = []
        async def change(*args, **kwargs):
            app.active_account = 'b'
            raise ValueError('old-account')

        app = NS(active_account='a', loop=NS(create_task=jobs.append), toast=Mock(), call=change)
        Watch.run(app, 'chats', failed=Mock())
        await jobs.pop()
        app.toast.assert_not_called()
