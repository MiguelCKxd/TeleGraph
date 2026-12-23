"""watchOS 5.4.1. Real dispatchers, fictional clients, no device or Telegram."""
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.backend import Message
from tg_ascii_mobile import opus_mux, watch_messages, watch_stories
from tg_ascii_mobile.core import Core

WATCH = Path(__file__).resolve().parents[1] / 'watch/python'


class Companion(IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ))
        core = self.core = Core(Path(self.enterContext(tempfile.TemporaryDirectory())), 'iOS')
        self.addCleanup(core.loop.close)
        core.accounts = NS(current='a', services={'a': NS(backend=NS(client=NS()))})
        core.stage = 'ready'
        core.outbox = Mock()
        core.watch_forum = AsyncMock(return_value=False)

    async def test_reply_does_not_remove_a_different_phone_draft(self):
        core = self.core
        core.draft_store.put('a', 8, {'text': 'unsent phone note'}, pending=False)
        core.emit_draft = Mock()
        core.schedule_draft_sync = Mock()
        await core.watch_request(dict(op='send', peer=8, text='OK', account='a'))
        self.assertEqual(core.outbox.add.call_args.args[0].text, 'OK')
        self.assertEqual((core.draft_store.get('a', 8) or {}).get('text'), 'unsent phone note')

    async def test_no_silent_truncation(self):
        self.core.forum_call = AsyncMock()
        self.core.api_send = AsyncMock()
        for extra in ({}, {'topic_id': 2}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                await self.core.watch_request(dict(op='send', peer=8, account='a', text='a' * 4096 + 'b', **extra))
        self.core.api_send.assert_not_awaited()
        self.core.forum_call.assert_not_awaited()

    async def test_story_reply_validates_full_text(self):
        client = NS(get_input_entity=AsyncMock())
        with self.assertRaisesRegex(ValueError, 'Invalid message'):
            await watch_stories.watch_stories_request(client, dict(op='story_reply', peer=8, id=1, text='x'*4097))
        client.get_input_entity.assert_not_awaited()

    async def test_cold_list_waits_for_shared_read(self):
        core = self.core
        data = []
        async def list_now():
            return data.copy()
        async def complete():
            await asyncio.sleep(0)
            data.append(dict(id=8, name='test', protected=True, forum_as_messages=True, preview='private'))
            core._dialogs_loaded = (core.account, id(core.backend), time.monotonic())
        core.api_chats = list_now
        core.refresh_chats = complete
        core.visible_chat_rows = lambda: data.copy()
        rows = await core.watch_request(dict(op='chats'))
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['forum_as_messages'] and rows[0]['protected'])
        self.assertEqual(rows[0]['preview'], '')

    async def test_confirmed_empty_list_stays_empty_without_a_second_fetch(self):
        self.core.api_chats = AsyncMock(return_value=[])
        self.core._dialogs_loaded = ('a', id(self.core.backend), time.monotonic())
        self.core.refresh_chats = AsyncMock()
        self.assertEqual(await self.core.watch_request(dict(op='chats')), [])
        self.core.refresh_chats.assert_not_awaited()

    async def test_switch_without_news_invalidates_the_old_watch_context(self):
        self.core.native_invalidate_watch_news = Mock()
        self.core.api_chats = AsyncMock(return_value=[dict(id=8, name='test')])
        await self.core.watch_request(dict(op='chats'))
        self.core.accounts.current = 'b'
        self.core.emit('stage', {})
        self.core.native_invalidate_watch_news.assert_called_once()

    async def test_offline_cold_list_is_not_authoritative_empty(self):
        self.core.api_chats = AsyncMock(return_value=[])
        self.core.refresh_chats = AsyncMock()
        with self.assertRaises(ConnectionError):
            await self.core.watch_request(dict(op='chats'))

    async def test_lock_during_audio_conversion_prevents_queueing(self):
        core = self.core
        core.api_send_voice = AsyncMock()
        source = Path(str(core.staging_path('watch-voice')) + '.caf')
        source.write_bytes(b'fake')
        def convert(path, target):
            target.write_bytes(b'fake')
            core.locked = True
            return 2.0
        with patch.object(opus_mux, 'caf_to_ogg', convert), self.assertRaises((PermissionError, ValueError)):
            await core.watch_voice(source, dict(op='voice', account='a', peer=8))
        core.api_send_voice.assert_not_awaited()
        self.assertFalse(source.exists() or source.with_suffix('.ogg').exists())

    async def test_lock_notifies_without_a_news_view(self):
        self.core.native_invalidate_watch_news = Mock()
        self.core.locked = True
        self.core.emit('lock', True)
        self.core.native_invalidate_watch_news.assert_called_once()

    async def test_older_topic_page_does_not_mark_read(self):
        self.core.forum_call = AsyncMock(return_value=[Message(6, 'n', 'x', '10:00')])
        items = await self.core.watch_request(dict(op='messages', account='a', peer=8, topic_id=4, before=7))
        self.assertEqual([x['id'] for x in items], [6])
        self.core.forum_call.assert_awaited_once_with('forum_history', 8, 4, limit=25, before=7, account='a')

    async def test_replacement_during_peer_lookup_cannot_send(self):
        async def swap(peer):
            self.core.accounts.services['a'].backend = NS()
            return False
        self.core.watch_forum = swap
        self.core.api_send = AsyncMock()
        with self.assertRaisesRegex(ValueError, 'account changed'):
            await self.core.watch_request(dict(op='send', account='a', peer=8, text='x'))
        self.core.api_send.assert_not_awaited()


class Standalone(IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ))
        with patch.object(sys, 'path', [str(WATCH), *sys.path]):
            import tgwatch
        self.module = tgwatch
        client = self.client = NS(_self_id=17, send_message=AsyncMock(), download_profile_photo=AsyncMock(return_value=b'fake'))
        self.enterContext(patch.object(tgwatch, '_client', client))
        self.enterContext(patch.object(tgwatch, '_ensure_client', AsyncMock(return_value=client)))
        self.enterContext(patch.dict(sys.modules, {'tgwatch.watch_messages': watch_messages}))

    async def test_own_topic_older_cursor_never_reads_newer_rows(self):
        from test_companion_forums import ForumTransport, PEER
        client = ForumTransport()
        client._self_id = 17
        with patch.object(self.module, '_client', client), patch.object(
                self.module, '_ensure_client', AsyncMock(return_value=client)):
            page = await self.module._handle(dict(op='messages', account='watch:17', peer=PEER, topic_id=7, before=80))
        self.assertEqual([row['id'] for row in page], [76])
        self.assertFalse(client.read)

    async def test_read_receipt_never_extends_beyond_selected_page(self):
        self.client.get_messages = AsyncMock(return_value=[NS(action=True, id=44)])
        self.client.get_input_entity = AsyncMock(side_effect=OSError())
        self.client.send_read_acknowledge = AsyncMock()
        await self.module._handle(dict(op='messages', account='watch:17', peer=8))
        self.client.send_read_acknowledge.assert_awaited_once_with(8, max_id=44)

    async def test_other_account_cannot_send_or_fetch_an_avatar(self):
        for op in ('send', 'avatar'):
            with self.subTest(op=op), self.assertRaisesRegex(PermissionError, 'account changed'):
                await self.module._handle(dict(op=op, account='watch:16', peer=8, text='test'))
        self.client.send_message.assert_not_awaited()
        self.client.download_profile_photo.assert_not_awaited()

    async def test_late_avatar_of_a_replaced_client(self):
        async def changed(*args, **kwargs):
            self.module._client = NS(_self_id=18)
            return b'old'
        self.client.download_profile_photo.side_effect = changed
        with self.assertRaisesRegex(PermissionError, 'account changed'):
            await self.module._handle(dict(op='avatar', account='watch:17', peer=8))

    async def test_own_connection_preserves_exact_text_or_refuses(self):
        body = dict(op='send', peer=8, account='watch:17', text='a'*4095+'🎁')
        await self.module._handle(body)
        self.assertEqual(self.client.send_message.await_args.args[1], body['text'])
        with self.assertRaises(ValueError):
            await self.module._handle(dict(body, text=body['text']+'x'))
        self.assertEqual(self.client.send_message.await_count, 1)

    async def test_protected_and_timed_text_never_enters_history_or_preview(self):
        for flags in (dict(noforwards=True), dict(ttl_period=60), dict(media=NS(ttl_seconds=1))):
            row = NS(**(dict(action=None, out=False, id=4, media=None, message='hidden', sender_id=8,
                             chat=NS(), get_sender=AsyncMock(return_value=None), is_group=False, is_channel=False,
                             edit_date=None, date=datetime.now(timezone.utc)) | flags))
            self.client.get_messages = AsyncMock(return_value=[row])
            self.client.get_input_entity = AsyncMock(side_effect=OSError())
            self.client.send_read_acknowledge = AsyncMock()
            rows = await self.module._handle(dict(op='messages', account='watch:17', peer=8))
            with self.subTest(flags=flags):
                self.assertNotIn('hidden', json.dumps(rows))
                self.assertTrue(rows[0]['protected'])
                self.assertNotIn('hidden', self.module._chat_preview(NS(entity=NS(), message=row)))


class Delegate(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from tg_ascii_mobile.app import TgAsciiMobile

        class NSObject:
            @classmethod
            def alloc(cls):
                return cls()

            def init(self):
                return self

        self.session = NS(activateSession=Mock(), updateApplicationContext_error_=Mock())
        classes = {'WCSession': NS(isSupported=True, defaultSession=self.session),
                   'NSDictionary': NS(dictionaryWithObject_forKey_=lambda text, key: NS(ptr={key: text}))}
        objc = NS(NSObject=NSObject, ObjCClass=classes.__getitem__, objc_method=lambda fn: fn,
                  objc_id=object, ObjCBlock=lambda callback, *signature: callback)
        runtime = NS(load_library=Mock())
        self.core = NS(loop=asyncio.get_running_loop(), locked=False, watch_request=AsyncMock())
        with patch.dict(sys.modules, {'rubicon.objc': objc, 'rubicon.objc.runtime': runtime}):
            TgAsciiMobile.install_watch_bridge(NS(core=self.core))

    async def call(self, body):
        answers = []
        message = NS(objectForKey_={'json': json.dumps(body)}.__getitem__)
        await asyncio.to_thread(self.session.delegate.session_didReceiveMessage_replyHandler_,
                                self.session, message, answers.append)
        self.assertEqual(len(answers), 1)
        return answers[0]['json']

    async def test_result_locked_between_core_and_reply(self):
        async def late(_):
            self.core.locked = True
            return [dict(id=4, text='secret')]
        self.core.watch_request.side_effect = late
        reply = await self.call(dict(op='messages', account='a', peer=8))
        self.assertNotIn('secret', reply)
        self.assertEqual(json.loads(reply)['code'], 'locked')

    async def test_switch_between_core_and_reply(self):
        self.core.account = 'a'
        async def late(_):
            self.core.account = 'b'
            return [dict(id=4, text='secret')]
        self.core.watch_request.side_effect = late
        reply = await self.call(dict(op='messages', account='a', peer=8))
        self.assertNotIn('secret', reply)
        self.assertEqual(json.loads(reply)['error'], 'The active account changed.')

    async def test_timeout_cancels_the_wait_for_a_reply(self):
        future = Mock()
        future.result.side_effect = TimeoutError()
        def schedule(coroutine, loop):
            coroutine.close()
            return future
        with patch.object(asyncio, 'run_coroutine_threadsafe', schedule):
            answer = await self.call(dict(op='send', account='a', peer=8, text='x'))
        self.assertIn('error', json.loads(answer))
        future.cancel.assert_called_once()

    async def test_large_pages_preserve_every_row_across_boundaries(self):
        rows = [dict(id=i, text='🎁' * 4096) for i in range(1, 26)]
        async def older(body):
            return [row for row in rows if row['id'] < body['before']]
        self.core.watch_request.side_effect = older
        received = []
        before = 26
        for _ in range(26):
            data = await self.call(dict(op='messages', account='a', peer=8, before=before))
            self.assertLessEqual(len(data.encode()), 48 * 1024)
            page = json.loads(data)
            if not page:
                break
            before = page[0]['id']
            received = page + received
        self.assertTrue(received == rows)

    async def test_watch_reset_contains_no_account_information(self):
        self.core.native_invalidate_watch_news()
        context = self.session.updateApplicationContext_error_.call_args.args[0]
        self.assertEqual(set(context), {'newsRevision', 'watchReset'})
        self.assertEqual(len(context['watchReset']), 32)
        self.core.native_invalidate_watch_news(reset=False)
        news = self.session.updateApplicationContext_error_.call_args.args[0]
        self.assertEqual(news['watchReset'], context['watchReset'])
        self.assertNotEqual(news['newsRevision'], context['newsRevision'])
