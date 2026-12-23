"""The watch's chat history (3.5.0 build 11): a failed read is reported instead of an empty chat,
the chat survives memory trimming while the watch reads it, and earlier pages can be requested."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS, SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from tg_ascii.backend import Message
from tg_ascii_mobile.core import Core


def message(ident, text='hola', out=False):
    return Message(ident, 'Tú' if out else 'Ana', text, '10:00', outgoing=out)


class WatchHistoryTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = Core(Path(folder.name), 'iOS')
        self.addCleanup(self.core.loop.close)
        self.backend = NS(history=AsyncMock(), mark_read=AsyncMock(), read_max={},
                          client=NS(get_messages=AsyncMock()), resolve_missing_senders=AsyncMock(),
                          message=lambda raw: raw)
        self.core.accounts = NS(current='b', services={'b': NS(backend=self.backend)})
        self.core.stage = 'ready'
        self.core.watch_forum = AsyncMock(return_value=False)
        self.core.is_forum_chat = Mock(return_value=False)
        self.events = []
        self.core.emit = lambda kind, data: self.events.append((kind, data))

    async def ask(self, **extra):
        return await self.core.watch_request(dict(op='messages', account='b', peer=42, **extra))

    async def test_failed_read_reaches_the_watch_instead_of_an_empty_chat(self):
        self.backend.history.side_effect = ConnectionError('Sin conexión')
        with self.assertRaises(ConnectionError):
            await self.ask()
        self.assertIn('history_error', [kind for kind, _ in self.events])
        self.assertNotIn(42, self.core.companion_peers)

    async def test_failed_refresh_keeps_messages_already_known(self):
        self.core.histories[42] = [message(5)]
        self.backend.history.side_effect = ConnectionError('Sin conexión')
        rows = await self.ask()
        self.assertEqual([row['id'] for row in rows], [5])

    async def test_empty_chat_is_an_empty_list(self):
        self.backend.history.return_value = []
        self.assertEqual(await self.ask(), [])

    async def settle(self):
        for _ in range(3):
            await asyncio.sleep(0)

    async def test_latest_page_marks_read_and_is_returned(self):
        self.backend.history.return_value = [message(6, out=True), message(7)]
        rows = await self.ask()
        self.assertEqual([(row['id'], row['out']) for row in rows], [(6, True), (7, False)])
        await self.settle()
        self.backend.mark_read.assert_awaited_once_with(42, 7)

    async def test_answer_does_not_wait_for_telegram_to_mark_read(self):
        # 3.6: marking as read is one more round trip to Telegram; the watch gets its page first.
        release = asyncio.Event()

        async def slow(peer, ident):
            await release.wait()
        self.backend.mark_read.side_effect = slow
        self.backend.history.return_value = [message(7)]
        rows = await asyncio.wait_for(self.ask(), 1)
        self.assertEqual([row['id'] for row in rows], [7])
        release.set()
        await self.settle()
        self.backend.mark_read.assert_awaited_once_with(42, 7)

    async def test_refresh_with_nothing_new_does_not_mark_again(self):
        self.backend.history.return_value = [message(7)]
        await self.ask()
        await self.ask()  # the watch asks again every 15 s
        await self.settle()
        self.backend.mark_read.assert_awaited_once_with(42, 7)
        self.backend.history.return_value = [message(7), message(8)]
        await self.ask()
        await self.settle()
        self.assertEqual(self.backend.mark_read.await_args.args, (42, 8))
        self.assertEqual(self.backend.mark_read.await_count, 2)

    async def test_failed_mark_is_tried_again_on_the_next_refresh(self):
        self.backend.mark_read.side_effect = [ConnectionError('Sin conexión'), None]
        self.backend.history.return_value = [message(7)]
        await self.ask()
        await self.settle()
        await self.ask()
        await self.settle()
        self.assertEqual(self.backend.mark_read.await_count, 2)

    async def test_chat_read_by_the_watch_is_not_trimmed_meanwhile(self):
        self.backend.history.return_value = [message(7)]

        async def other_chats_arrive(peer, ident):
            for other in range(1000, 1000 + 400):
                self.core.histories[other] = [message(1)]
            self.core.trim_histories()
        self.backend.mark_read.side_effect = other_chats_arrive
        rows = await self.ask()
        self.assertEqual([row['id'] for row in rows], [7])

    async def test_earlier_page_reads_before_the_oldest_message(self):
        self.backend.client.get_messages.return_value = [message(4), message(3)]
        rows = await self.ask(before=5)
        self.backend.client.get_messages.assert_awaited_once_with(42, offset_id=5, limit=25)
        self.assertEqual([row['id'] for row in rows], [3, 4])
        self.backend.mark_read.assert_not_awaited()

    async def test_earlier_page_rejects_invalid_cursor(self):
        for before in (0, -3, '5', 2.5):
            with self.subTest(before=before), self.assertRaises(ValueError):
                await self.ask(before=before)


class WearHistoryScreenTests(IsolatedAsyncioTestCase):
    """Wear OS chat screen: refreshed pages keep what was loaded above, errors are shown, and
    'Older messages' keeps the page it asked for."""

    def app(self, messages=()):
        from tg_ascii_watch.app import TgAsciiWatch
        app = SimpleNamespace(active_account='a', screen='chat', open_peer=7, topic=None, navigation=1,
                              core=SimpleNamespace(locked=False),
                              messages=list(messages), show_chat=Mock(), toast=Mock(), history_loaded=False,
                              chat_error='', loading_older=False, no_older=False)
        app.on_event = lambda event: TgAsciiWatch.on_event(app, event)
        app.load_older = lambda: TgAsciiWatch.load_older(app)
        return app

    async def test_refresh_keeps_earlier_pages_and_marks_loaded(self):
        app = self.app([{'id': i} for i in range(1, 11)])
        app.on_event({'type': 'history', 'account': 'a', 'data': {'peer': 7, 'messages': [{'id': i} for i in range(6, 13)]}})
        self.assertEqual([m['id'] for m in app.messages], list(range(1, 13)))
        self.assertTrue(app.history_loaded)

    async def test_error_is_shown_only_when_nothing_is_on_screen(self):
        app = self.app()
        app.on_event({'type': 'history_error', 'account': 'a', 'data': {'peer': 7, 'error': 'Sin conexión'}})
        self.assertEqual(app.chat_error, 'Sin conexión')
        kept = self.app([{'id': 1}])
        kept.on_event({'type': 'history_error', 'account': 'a', 'data': {'peer': 7, 'error': 'Sin conexión'}})
        self.assertEqual(kept.chat_error, '')

    async def test_older_page_is_kept_even_with_a_full_screen(self):
        from tg_ascii_watch.app import KEEP
        app = self.app([{'id': i} for i in range(1000, 1000 + KEEP)])
        app.call = AsyncMock(return_value=[{'id': i} for i in range(975, 1000)])
        tasks = []
        app.loop = SimpleNamespace(create_task=lambda coro: tasks.append(asyncio.ensure_future(coro)))
        app.load_older()
        await tasks[0]
        request = app.call.await_args.kwargs['request']
        self.assertEqual((request['op'], request['before']), ('messages', 1000))
        self.assertEqual(app.messages[0]['id'], 975)
        self.assertEqual(len(app.messages), KEEP)
        self.assertFalse(app.no_older)

    async def test_no_more_older_messages_and_errors(self):
        app = self.app([{'id': 5}])
        app.call = AsyncMock(return_value=[])
        tasks = []
        app.loop = SimpleNamespace(create_task=lambda coro: tasks.append(asyncio.ensure_future(coro)))
        app.load_older()
        await tasks[-1]
        self.assertTrue(app.no_older)
        app.call = AsyncMock(side_effect=ConnectionError('offline'))
        app.load_older()
        await tasks[-1]
        app.toast.assert_called_once()
        self.assertFalse(app.loading_older)

    async def test_late_page_does_not_reopen_an_inactive_chat(self):
        for state in ('hidden', 'locked', 'profile', 'other_account'):
            with self.subTest(state=state):
                app = self.app([{'id': 5}])
                tasks = []
                started, release = asyncio.Event(), asyncio.Event()

                async def fetch(*args, **kwargs):
                    started.set()
                    await release.wait()
                    return [{'id': 4}]

                app.call = fetch
                app.loop = SimpleNamespace(create_task=lambda coro: tasks.append(asyncio.create_task(coro)))
                app.load_older()
                await asyncio.wait_for(started.wait(), 2)
                app.show_chat.reset_mock()
                if state == 'other_account':
                    app.active_account = 'b'
                elif state == 'profile':
                    app.screen = 'profile'
                elif state == 'locked':
                    app.core.locked = True
                else:
                    app._hidden = True
                release.set()
                await tasks[-1]
                app.show_chat.assert_not_called()
                if state == 'hidden':
                    self.assertEqual(app._pending_redraw, (app.navigation, False))
                elif state == 'other_account':
                    self.assertEqual(app.messages, [{'id': 5}])
