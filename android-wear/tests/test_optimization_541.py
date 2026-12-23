"""Concurrent reads from real mobile entry points, without an account or a network."""
import asyncio
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from tg_ascii.backend import Message
from tg_ascii_mobile.core import Core


class MobileLoading(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        x = self.core = Core(Path(tmp.name), 'iOS')
        x.loop.close()
        x.loop = asyncio.get_running_loop()
        x.prefs = NS(values={'mobile_features': {'keep_loaded': True}})
        x.emit = lambda *args: None
        x.schedule_save = lambda: None
        x.stage, x.connection = 'ready', 'online'
        x.in_background = x.locked = False
        self.backend = NS(client=NS(), resolve_missing_senders=AsyncMock(), history=AsyncMock(return_value=[]))
        x.accounts = NS(current='one', services={'one': NS(backend=self.backend), 'two': NS(backend=NS())})
        x.histories[7] = [Message(11, 'Test', 'abc', '11:00', False)]
        x.history_fresh = {7: time.monotonic()}

    async def test_window_rejects_text_and_files_in_a_read_only_chat(self):
        core = self.core
        core._send_rules = {('one', 7): {'can_send': False}}
        core.api_send = AsyncMock()
        core.api_send_files = AsyncMock()
        core.refresh_history = AsyncMock()
        result = await core.api_window_open(7, 'one', read=False)
        self.assertFalse(result['can_send'])
        for keys in ([], ['image.jpg']):
            with self.assertRaises(PermissionError):
                await core.api_window_send(7, 'one', text='example', keys=keys)
        core.api_send.assert_not_awaited()
        core.api_send_files.assert_not_awaited()

    async def test_service_messages_do_not_stop_history_in_either_direction(self):
        from datetime import datetime, timezone
        from types import MethodType
        from telethon import types as tl
        from tg_ascii.messaging_features import MessagingFeatures
        core, backend = self.core, self.backend
        async def fetch(peer, *, limit, min_id=0, offset_id=201, reverse=False, **kwargs):
            def row(i):
                common = dict(id=i, peer_id=tl.PeerUser(7), date=datetime(2026, 1, 1, tzinfo=timezone.utc))
                if i == 120 or 40 <= i < 100:
                    return tl.MessageService(**common, action=tl.MessageActionPinMessage())
                return tl.Message(**common, message=str(i))
            return [row(i) for i in sorted(range(min_id + 1, offset_id), reverse=not reverse)[:limit]]
        backend.client.get_messages = fetch
        backend.message = lambda m: Message(m.id, 'qa', str(m.id), '00:00', False)
        backend.older_messages = MethodType(MessagingFeatures.older_messages, backend)
        backend.read_inbox = {7: 100}
        core.translation_state = lambda *a: {}
        core.peer_styles.rows = lambda core, peer, rows: [m.id for m in rows]
        self.assertTrue((await core.api_newer(7, 100, 'one'))['more'])
        self.assertTrue((await core.api_unread(7, 'one'))['more'])
        self.assertEqual((await core.api_older(7, 100, 'one'))['messages'], list(range(40, 100)))

    async def test_watch_skips_service_batch_and_reconciles_pending_mutations(self):
        core, backend = self.core, self.backend
        backend.message = lambda row: row
        core.patch_chat = lambda *args: None
        backend.read_max = {}
        backend.client.get_messages = AsyncMock(side_effect=[
            [Message(i, '', '', '', service=True) for i in range(39, 14, -1)],
            [Message(14, '', 'visible', '')]])
        self.assertEqual([row['id'] for row in await core.watch_older(7, 40, 'one')], [14])
        self.assertEqual(backend.client.get_messages.await_args.kwargs['offset_id'], 15)
        async def overlap(rows):
            core.on_change('one', 'delete', (7, [37]))
            core.on_change('one', 'edit', (7, Message(38, '', 'updated', '')))
        backend.resolve_missing_senders.side_effect = overlap
        backend.client.get_messages = AsyncMock(return_value=[Message(i, '', 'old', '') for i in (38, 37)])
        page = await core.watch_older(7, 40, 'one')
        self.assertEqual([(row['id'], row['text']) for row in page], [(38, 'updated')])

    async def test_cancel_one_reader_without_losing_shared_results(self):
        x = self.core
        for request, attribute, arguments in [(x.api_contacts, '_contacts', ()), (x.api_profile, '_profile', (9,))]:
            gate = asyncio.Event()
            entered = asyncio.Event()

            async def read(*args):
                entered.set()
                await gate.wait()
                return {'test': True}

            with patch.object(x, attribute, side_effect=read) as lookup:
                rows = [asyncio.create_task(request(*arguments)) for _ in range(8)]
                await asyncio.wait_for(entered.wait(), 2)
                rows[0].cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await rows[0]
                gate.set()
                self.assertEqual(await asyncio.gather(*rows[1:]), [{'test': True}] * 7)
                lookup.assert_awaited_once()

    async def test_edit_invalidates_outstanding_profile(self):
        x = self.core
        gate, entered = asyncio.Event(), asyncio.Event()

        async def old(peer):
            entered.set()
            await gate.wait()
            return {'name': 'old'}

        x._profile = old
        pending = asyncio.create_task(x.api_profile(9))
        await asyncio.wait_for(entered.wait(), 2)
        x.forget_contact('one', 9)
        x._profile = AsyncMock(return_value={'name': 'new'})
        self.assertEqual(await x.api_profile(9), {'name': 'new'})
        gate.set()
        with self.assertRaises(ValueError):
            await pending
        self.assertEqual(x.cached_detail(('profile', 9)), {'name': 'new'})

    async def test_incremental_history_is_shared_and_never_retried_on_a_different_account(self):
        x = self.core
        self.backend.client.get_messages = AsyncMock(return_value=[])
        await asyncio.gather(*(x.refresh_history(7) for _ in range(8)))
        self.backend.client.get_messages.assert_awaited_once()

        async def switch(*args, **kwargs):
            x.accounts.current = 'two'
            raise TimeoutError()

        self.backend.client.get_messages = AsyncMock(side_effect=switch)
        x.reload_history = AsyncMock()
        await x.reload_newer(7)
        self.backend.client.get_messages.assert_awaited_once()
        x.reload_history.assert_not_awaited()

    async def test_stalled_page_releases_all_waiters_then_manual_retry_succeeds(self):
        x = self.core
        x.HISTORY_PAGE_TIMEOUT = .04
        never = asyncio.Event()
        async def pending(*_):
            await never.wait()
            return []
        self.backend.history.side_effect = pending
        tasks = [asyncio.create_task(x.reload_history(7)) for _ in range(8)]
        try:
            done, _ = await asyncio.wait(tasks, timeout=.3)
            self.assertEqual(len(done), 8)
            self.assertTrue(all(isinstance(t.result(), TimeoutError) for t in done))
            self.assertEqual(self.backend.history.await_count, 1)
            self.assertEqual(x.histories[7][0].id, 11)
            self.assertFalse(x.history_requests)
            self.assertFalse(x._history_refreshing)
        finally:
            never.set()
            await asyncio.gather(*tasks)
        self.backend.history.side_effect = None
        await x.reload_history(7)
        self.assertEqual(self.backend.history.await_count, 2)

    async def test_late_error_does_not_replace_new_page_or_queue_retry(self):
        x = self.core
        x.open_peer = 7
        seen = []
        x.emit = lambda kind, _: seen.append(kind)
        async def old(*_):
            x.histories[7] = list(x.histories[7])
            raise OSError('old')
        self.backend.history.side_effect = old
        await x.reload_history(7)
        self.assertNotIn('history_error', seen)
        self.assertFalse(getattr(x, '_history_waiting', set()))

    async def test_retry_queued_before_disconnect_waits_for_network(self):
        x = self.core
        x.open_peer = 7
        x.HISTORY_RETRY_DELAYS = (.01,)
        x.retry_history_later(7)
        x.connection = 'offline'
        await asyncio.sleep(.05)
        self.backend.history.assert_not_awaited()
        self.assertIn(7, x._history_waiting)
        x.connection = 'online'
        x.refresh_header = AsyncMock()
        x.history_when_online()
        await asyncio.sleep(.05)
        self.backend.history.assert_awaited_once()

    async def test_retry_is_shared_and_not_run_behind_a_hidden_view(self):
        x = self.core
        x.open_peer = 7
        x.HISTORY_RETRY_DELAYS = (.01, .01, .01)
        for _ in range(3):
            x.retry_history_later(7)
        self.assertEqual(x._history_retries[7], 1)
        x.in_background = True
        await asyncio.sleep(.05)
        self.backend.history.assert_not_awaited()
        self.assertIn(7, x._history_waiting)
        x.in_background = False
        x.refresh_header = AsyncMock()
        x.history_when_online()
        await asyncio.sleep(.05)
        self.backend.history.assert_awaited_once()

    async def test_recovery_queued_before_switch_must_not_issue_requests_for_next_account(self):
        x = self.core
        x.open_peer = 7
        x._history_waiting = {7}
        x.refresh_header = AsyncMock()
        x.refresh_history = AsyncMock()
        x.history_when_online()
        x.accounts.current = 'two'
        await asyncio.sleep(0)
        x.refresh_history.assert_not_awaited()
        x.refresh_header.assert_not_awaited()

    async def test_live_changes_win_over_dialog_snapshot(self):
        x = self.core
        x.previews = {8: {'id': 42}, 9: {'id': 43}}

        async def dialogs():
            for peer in (7, 8, 9):
                yield NS(id=peer, message=NS(id=42, message='stale'))

        async def fetch():
            async for _ in self.backend.client.iter_dialogs():
                pass
            x.previews[7] = {'id': 99}
            x.previews.pop(8)
            return []

        self.backend.chats = AsyncMock(side_effect=fetch)
        self.backend.client.iter_dialogs = dialogs
        await x.refresh_chats()
        self.assertIs(self.backend.client.iter_dialogs, dialogs)
        self.assertEqual(x.previews[7]['id'], 99)
        self.assertNotIn(8, x.previews)
        self.assertEqual(x.previews[9]['text'], 'stale')
        x.refresh_chats = AsyncMock()
        await x.api_chats()
        await asyncio.sleep(0)
        x.refresh_chats.assert_not_awaited()
        x.accounts.current = 'two'
        await x.api_chats()
        await asyncio.sleep(0)
        x.refresh_chats.assert_awaited_once()

    async def test_history_can_start_with_stalled_avatars(self):
        x = self.core
        x.visible_chats = lambda: [NS(id=i) for i in range(1, 81)]
        x.history_fresh = dict.fromkeys(range(2, 81), 1)
        gate, started = asyncio.Event(), asyncio.Event()
        requested = []

        async def avatar(peer):
            requested.append(peer)
            await gate.wait()

        async def history(peer):
            self.assertEqual(peer, 1)
            started.set()

        x.avatar_file, x.reload_history = avatar, history
        task = asyncio.create_task(x._prepare_chats(lambda: True))
        try:
            await asyncio.wait_for(started.wait(), 2)
            self.assertLessEqual(len(requested), 2)
        finally:
            gate.set()
            await task
        self.assertEqual(sorted(requested), list(range(1, 81)))

    async def test_prefetch_is_consumed_once_and_refresh_always_uses_the_network(self):
        x = self.core
        x.NEWS_PREFETCH_DELAY = 0
        x._reader('one').translate = AsyncMock()

        async def page(*args, **kwargs):
            return dict(status='ok', rows=[dict(peer=-1000000011111, id=1, text='Test')])

        with patch('tg_ascii.news_feed.news_page', side_effect=page) as feed, \
                patch('tg_ascii.news_feed._sponsored', AsyncMock(return_value=([], {}))):
            x.in_background = True
            await x._prefetch_news('one')
            feed.assert_not_awaited()
            x.in_background = False
            await x._prefetch_news('one')
            self.assertEqual(feed.await_count, 2)
            self.assertEqual((await x.api_news_page('one', 'added'))['rows'][0]['text'], 'Test')
            self.assertEqual(feed.await_count, 2)
            await x.api_news_page('one', 'added')
            await x.api_news_page('one', 'for_you', refresh=True)
            self.assertEqual(feed.await_count, 4)
            self.assertFalse(x._reader('one').prepared)
