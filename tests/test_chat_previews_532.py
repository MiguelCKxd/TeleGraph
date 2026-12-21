"""Read-only chat previews, filter boundaries, status and media in the list."""
import asyncio
from types import SimpleNamespace as NS
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, Mock
from telethon import types as t
from tg_ascii.backend import Chat, Message
from tg_ascii.preferences import Preferences
from tg_ascii_mobile.core import Core, preview_details
from tg_ascii_mobile.presentation import validated


class Preview(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        c = self.core = Core(Path(directory.name), 'iOS')
        c.loop.close()
        c.loop = asyncio.get_running_loop()
        c.prefs = Preferences(c.root)
        self.client = Mock()
        self.backend = NS(client=self.client, message=lambda m: m, account_profile=NS(user=t.User(5)))
        self.other = NS(client=Mock(), account_profile=NS(user=t.User(6)))
        c.accounts = NS(current='a', services={'a': NS(backend=self.backend), 'b':NS(backend=self.other)},
            entries={'a': {'user_id': 5},'b': {'user_id': 6}}, failures={}, labels={'a': 'Alice', 'b': 'Bob'})
        c.locked = c.in_background = False
        c.emit = Mock()
        c.chats = [Chat(17, 'Example', unread=3, unread_mark=True)]
        c.histories = {}
        c.previews = {}
        c.open_peer = 900
        self.client.get_messages = AsyncMock(return_value=[Message(3, 'A', 'last', '10:55'),
            Message(2,'Me','earlier','10:53',outgoing=True), Message(1,'A','private','10:52',protected=True)])

    async def peek(self):
        return await self.core.api_telegram_panel('a', 'chat_preview', 17)

    async def page(self, before=None):
        args = {'header': True} if before is None else {'before': before}
        return await self.core.api_telegram_panel('a', 'chat_preview', 17, args=args)

    @staticmethod
    def message(ident):
        return Message(ident, 'M', str(ident), '10:55')

    async def test_dialog_entity_works_without_a_populated_peer_cache(self):
        self.core.chats[0].entity = t.User(17,access_hash=700)
        page = await self.page()
        self.assertTrue(page['messages'])
        self.client.get_messages.assert_awaited_once_with(t.InputPeerUser(17,700),limit=12)
        for entity in (t.User(17,min=True),t.User(81,access_hash=80),None):
            self.core.chats[0].entity = entity
            await self.page()
            self.client.get_messages.assert_awaited_with(17,limit=12)
        self.assertEqual(self.core.open_peer,900)
        self.assertEqual(self.core.histories,{})

    async def test_paging_is_exclusive_ordered_and_does_not_open_or_read(self):
        client = self.client
        ids = list(range(75, 0, -3))
        async def fetch(peer, *, limit, offset_id=0):
            self.assertEqual((peer, limit), (17, 12))
            return [self.message(i) for i in ids if not offset_id or i < offset_id][:limit]
        client.get_messages.side_effect = fetch
        last = await self.page()
        self.assertEqual(last['next_before'], 42)
        older = await self.page(last['next_before'])
        self.assertEqual(older['next_before'], 6)
        oldest = await self.page(older['next_before'])
        self.assertEqual(oldest['next_before'], 0)
        self.assertEqual([m['id'] for p in (oldest, older, last) for m in p['messages']], ids[::-1])
        self.assertNotIn('check_pin', older)
        self.assertNotIn('pinned', older)
        self.assertEqual(len(client.mock_calls), 3)
        self.assertEqual(self.core.open_peer, 900)
        self.assertEqual(self.core.histories, {})
        self.assertEqual(self.core.history_requests, {})
        self.assertEqual(self.core.chats[0].unread, 3)
        self.assertTrue(self.core.chats[0].unread_mark)
        self.core.emit.assert_not_called()

    async def test_cached_pages_stop_at_the_boundary_and_do_not_jump_over_a_gap(self):
        local = [self.message(i) for i in [3, *range(12, 39)]]
        self.core.histories[17] = local
        self.core.remember_preview(17, local[-1])
        newest = await self.page()
        self.assertEqual(newest['next_before'], 27)
        previous = await self.page(27)
        self.assertEqual([m['id'] for m in previous['messages']], list(range(15, 27)))
        self.assertEqual(previous['next_before'], 15)
        self.client.get_messages.assert_not_called()
        self.client.get_messages.return_value = [self.message(i) for i in (14, 13, 12, 9, 3)]
        tail = await self.page(15)
        self.assertEqual([m['id'] for m in tail['messages']], [3, 9, 12, 13, 14])
        self.assertEqual(tail['next_before'], 0)
        self.client.get_messages.assert_awaited_once_with(17, limit=12, offset_id=15)
        self.assertNotIn(9, [m.id for m in local])

    async def test_partial_cache_keeps_a_cursor_and_oldest_id_avoids_an_empty_fetch(self):
        self.core.histories[17] = [self.message(i) for i in (8, 9, 10)]
        self.core.remember_preview(17, self.core.histories[17][-1])
        self.assertEqual((await self.page())['next_before'], 8)
        self.assertEqual(await self.page(1), {'messages': [], 'next_before': 0})
        self.client.get_messages.assert_not_called()

    async def test_cursor_uses_hidden_ids_and_does_not_repeat_the_offset(self):
        blocked = [Message(i, 'M', 'hidden', '', protected=True) for i in range(50, 38, -1)]
        self.client.get_messages.return_value = blocked
        self.backend.message = Mock(side_effect=lambda m: m)
        data = await self.page(51)
        self.assertEqual(data, {'messages': [], 'next_before': 39})
        self.backend.message.assert_not_called()
        self.client.get_messages.return_value = [self.message(i) for i in (40, 39, 3, 0, 3, 6, 1)]
        data = await self.page(data['next_before'])
        self.assertEqual([m['id'] for m in data['messages']], [1, 3, 6])
        self.assertEqual(data['next_before'], 0)
        self.client.get_messages.return_value = [self.message(51)] * 12
        self.assertEqual(await self.page(51), {'messages': [], 'next_before': 0})

    async def test_exactly_one_full_page_does_not_request_an_empty_page(self):
        from telethon.helpers import TotalList
        raw = TotalList(self.message(i) for i in range(37, 25, -1))
        raw.total = len(raw)
        self.client.get_messages.return_value = raw
        page = await self.page()
        self.assertEqual(len(page['messages']), 12)
        self.assertEqual(page['next_before'], 0)

    async def test_partial_header_retries_the_original_page_without_reading_or_skipping(self):
        import json
        from tg_ascii_mobile.server import Server
        core = self.core
        local = [self.message(i) for i in range(2, 39, 2)]
        core.histories[17] = local
        core.remember_preview(17, local[-1])
        core.stage = 'ready'
        self.client.get_messages.side_effect = [TimeoutError(), [self.message(i) for i in range(38, 26, -1)]]
        # Exercise the actual iOS endpoint and its serialization, not only the
        # method behind the bridge. No socket or Telegram connection is used.
        writer = Mock(tg_keep=False, drain=AsyncMock())
        await Server(core).dispatch(writer, 'POST', '/api/telegram_panel',
            {'x-tg-token':core.token, 'x-tg-window-account':'a'}, {},
            json.dumps(dict(account='a', page='chat_preview', peer=17, args={'header':True})).encode())
        answer = json.loads(writer.write.call_args.args[0])
        self.assertTrue(answer['ok'])
        partial = answer['result']
        self.assertTrue(partial['partial'])
        self.assertEqual(partial['next_before'], 0)
        self.assertEqual([r['id'] for r in partial['messages']], list(range(16, 39, 2)))
        self.assertNotIn('check_pin', partial)
        fresh = await self.page()
        self.assertNotIn('partial', fresh)
        self.assertEqual([r['id'] for r in fresh['messages']], list(range(27, 39)))
        self.assertEqual(fresh['next_before'], 27)
        self.assertEqual(core.open_peer, 900)
        self.assertEqual(core.chats[0].unread, 3)
        self.assertTrue(core.chats[0].unread_mark)
        self.assertEqual(self.client.get_messages.await_count, 2)
        self.assertFalse(core.history_requests)
        core.emit.assert_not_called()

    async def test_older_partial_rechecks_latest_rows_and_applies_deletions_and_edits(self):
        core = self.core
        core.histories[17] = [self.message(i) for i in (2, 4, 6, 8, 10, 12)]
        async def offline(peer, **kwargs):
            core.histories[17] = [self.message(i) for i in (4, 6, 8, 10, 12)]
            core.record_history_change(peer, 'delete', {6})
            core.record_history_change(peer, 'edit', Message(4, 'M', 'updated', ''))
            core.record_history_change(peer, 'edit', Message(8, 'M', 'hidden', '', protected=True))
            raise ConnectionResetError()
        self.client.get_messages.side_effect = offline
        partial = await self.page(10)
        self.assertTrue(partial['partial'])
        self.assertEqual(partial['next_before'], 10)
        self.assertEqual([(r['id'], r['text']) for r in partial['messages']], [(4, 'updated')])
        self.client.get_messages.assert_awaited_once_with(17, limit=12, offset_id=10)
        self.assertFalse(core.history_requests)
        self.assertFalse(core._peek_jobs)
        core.emit.assert_not_called()

    async def test_partial_never_exposes_unavailable_or_expired_rows_or_crosses_accounts(self):
        core = self.core
        core.histories[17] = [self.message(1), self.message(3)]
        core.histories[17][0].ttl_period = 1
        core.histories[17][1].media = NS(spoiler=True)
        self.client.get_messages.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            await self.page()
        core.histories[17] = [self.message(1), self.message(3)]
        async def blocked(peer, **kwargs):
            core.chats[0].protected = True
            raise TimeoutError()
        self.client.get_messages.side_effect = blocked
        self.assertEqual(await self.page(), {'unavailable': True, 'messages': [], 'next_before': 0})
        core.chats[0].protected = False
        async def switch(peer, **kwargs):
            core.accounts.current = 'b'
            raise TimeoutError()
        self.client.get_messages.side_effect = switch
        with self.assertRaises(ValueError):
            await self.page()
        self.assertFalse(core.history_requests)

    async def test_cache_fallback_is_only_for_paged_transient_failures(self):
        from telethon import errors
        self.core.histories[17] = [self.message(1), self.message(3)]
        for error in (PermissionError(), errors.ChannelPrivateError(request=None), ValueError(), TypeError()):
            self.client.get_messages.side_effect = error
            with self.assertRaises(type(error)):
                await self.page()
        self.client.get_messages.side_effect = errors.FloodWaitError(request=None, capture=5)
        self.assertTrue((await self.page())['partial'])
        self.client.get_messages.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            await self.peek()
        with self.assertRaises(TimeoutError):
            await self.core.api_telegram_panel('a', 'chat_preview_pin', 17)
        self.assertFalse(self.core.history_requests)

    async def test_telegram_messages_exclude_temporary_and_protected_content(self):
        from datetime import datetime, timezone
        from tg_ascii.backend import TelegramBackend
        self.backend.message = TelegramBackend(self.client).message
        self.client.reset_mock()
        self.client.get_messages.return_value = [
            t.Message(id=i, peer_id=t.PeerUser(17), from_id=t.PeerUser(17),
                      date=datetime.now(timezone.utc), message=str(i),
                      noforwards=i == 18, ttl_period=30 if i == 17 else None)
            for i in [19, 18, 17, 16]]
        result = await self.page(20)
        self.assertEqual([m['id'] for m in result['messages']], [16, 19])
        self.client.get_messages.assert_awaited_once_with(17, limit=12, offset_id=20)
        self.assertEqual(len(self.client.mock_calls), 1)

    async def test_only_concurrent_requests_for_the_same_cursor_are_coalesced(self):
        async def fetch(peer, *, limit, offset_id):
            await asyncio.sleep(0)
            return [self.message(offset_id - 1)]
        self.client.get_messages.side_effect = fetch
        a, b, c = await asyncio.gather(self.page(29), self.page(29), self.page(17))
        self.assertEqual(a, b)
        self.assertEqual([a['messages'][0]['id'], c['messages'][0]['id']], [28, 16])
        self.assertEqual(self.client.get_messages.await_count, 2)
        self.assertFalse(self.core._peek_jobs)
        self.assertFalse(self.core.history_requests)

    async def test_edits_and_deletes_during_pagination_are_folded_without_history_updates(self):
        async def fetch(peer, **kwargs):
            self.core.record_history_change(peer, 'delete', {11})
            self.core.record_history_change(peer, 'edit', Message(10, 'M', 'updated', ''))
            return [self.message(11), self.message(10)]
        self.client.get_messages.side_effect = fetch
        data = await self.page(12)
        self.assertEqual([(m['id'], m['text']) for m in data['messages']], [(10, 'updated')])
        self.assertFalse(self.core.histories)
        self.assertFalse(self.core.history_requests)
        self.core.emit.assert_not_called()

    async def test_reject_invalid_anchors_and_unrelated_lookups(self):
        for value in (True, False, None, '8', 3.5, 0, -4, 2**31):
            with self.subTest(value=value), self.assertRaises(ValueError):
                await self.core.api_telegram_panel('a', 'chat_preview', 17, args={'before': value})
        for page, args, topic in (('chat_preview_pin', {'before': 8}, None),
                                  ('chat_preview', {'before': 8, 'header': True}, None),
                                  ('chat_preview', {'before': 8}, 20)):
            with self.assertRaises(ValueError):
                await self.core.api_telegram_panel('a', page, 17, topic_id=topic, args=args)
        self.client.get_messages.assert_not_called()

    async def test_paging_revokes_access_when_chat_changes_or_account_locks(self):
        async def revoke(*args, **kwargs):
            self.core.chats = [Chat(17, 'Example', entity=NS(noforwards=True))]
            return [self.message(35)]
        self.client.get_messages.side_effect = revoke
        self.backend.message = Mock(side_effect=AssertionError('Revoked message was converted'))
        self.assertEqual(await self.page(36), {'messages': [], 'next_before': 0, 'unavailable': True})
        self.assertTrue((await self.page())['unavailable'])
        self.assertEqual(self.client.get_messages.await_count, 1)
        self.core.chats = [Chat(17, 'Example')]
        async def lock(*args, **kwargs):
            self.core.locked = True
            return [self.message(35)]
        self.client.get_messages.side_effect = lock
        with self.assertRaises(ValueError):
            await self.page(36)
        self.assertFalse(self.core.history_requests)
        self.backend.message.assert_not_called()

    async def test_no_read_side_effects_or_parallel_fetch(self):
        a,b = await asyncio.gather(self.peek(), self.peek())
        self.assertEqual(a,b)
        self.assertEqual([m['id'] for m in a['messages']], [2,3])
        self.assertEqual(len(self.client.mock_calls), 1)
        self.client.get_messages.assert_awaited_once_with(17, limit=12)
        self.assertEqual(self.core.open_peer, 900)
        self.assertEqual(self.core.histories, {})
        self.assertEqual(self.core.chats[0].unread, 3)
        self.assertTrue(self.core.chats[0].unread_mark)
        self.core.emit.assert_not_called()

    async def test_history_shortcut_and_protected_chat(self):
        msg = Message(10, 'M', 'Hi', '01:01')
        self.core.histories[17] = [msg]
        self.core.remember_preview(17,msg)
        self.assertEqual((await self.peek())['messages'][0]['text'],'Hi')
        self.core.chats[0].protected = True
        self.assertFalse((await self.peek())['messages'])
        self.client.get_messages.assert_not_called()

    async def test_ownership_change_during_load(self):
        async def change(*args, **kwargs):
            self.core.accounts.current = 'b'
            return []
        self.client.get_messages.side_effect=change
        with self.assertRaises(ValueError):
            await self.peek()

    async def test_unavailable_preview(self):
        self.core.in_background=True
        with self.assertRaises(PermissionError):
            await self.peek()
        self.core.in_background=False
        self.core.chats=[]
        self.assertFalse((await self.peek())['messages'])
        self.client.get_messages.assert_not_called()

    async def test_status_uses_current_registration_no_session_switch(self):
        user=self.other.account_profile.user
        self.core.on_change('b','emoji_status',(6,NS(document_id=9123456789123456789,until=int(time.time())+180)))
        primary,second=self.core.account_list()
        self.assertNotIn('emoji_status',primary)
        self.assertEqual(second['emoji_status'],'9123456789123456789')
        self.assertFalse(self.other.client.mock_calls)
        self.assertFalse(self.client.mock_calls)
        self.assertEqual(self.core.account,'a')
        self.core.locked=True
        self.assertNotIn('emoji_status',self.core.account_list()[1])
        self.core.locked=False
        user.emoji_status.until=int(time.time())-1
        self.assertNotIn('emoji_status',self.core.account_list()[1])

    def test_format_ranges_collapse_newlines_and_hide_spoilers(self):
        raw='🌠   Hi\nsecret'
        msg=Message(7,'A',raw,'11:00',raw_text=raw,
            entities=[t.MessageEntityBold(5,2),t.MessageEntitySpoiler(8,6)])
        row=preview_details(msg)
        self.assertEqual(row['text'],'🌠 Hi ••••••')
        self.assertEqual(row['preview_formats'],[[3,5,'bold','']])
        self.assertNotIn('secret',str(row))

    def test_no_thumbnails_for_sensitive_media(self):
        msg=Message(8,'A','','11:00',media=NS(spoiler=True),media_kind='image')
        self.assertFalse(preview_details(msg)['preview_thumb'])
        msg.media.spoiler=False
        self.assertTrue(preview_details(msg)['preview_thumb'])
        msg.protected=True
        self.assertFalse(preview_details(msg)['preview_thumb'])

    def test_settings_validate_and_remain_independent(self):
        self.assertFalse(validated({})['header_stories'])
        self.assertEqual(validated({'account_menu_status':'bad'})['account_menu_status'],'badge')
        for mode in ('badge','photo','unicode'):
            p = validated({'header_stories':True,'account_menu_status':mode,'list_status':False})
            self.assertTrue(p['header_stories'])
            self.assertEqual(p['account_menu_status'],mode)
            self.assertFalse(p['list_status'])

    async def test_edits_and_deletes_patch_the_last_message_only(self):
        c = self.core
        c.schedule_save = Mock()
        earlier = Message(10, 'M', 'first', '01:01')
        latest = Message(11, 'M', 'last', '01:02')
        c.histories[17] = [earlier, latest]
        c.remember_preview(17, latest)
        c.on_change('a', 'edit', (17, Message(11, 'M', 'corrected', '01:02')))
        self.assertEqual(c.previews[17]['text'], 'corrected')
        self.assertEqual(c.histories[17][-1].text, 'corrected')
        self.assertTrue(any(call.args[0] == 'chat_patch' and call.args[1]['preview'] == 'corrected'
                            for call in c.emit.call_args_list))
        c.on_change('a', 'delete', (17, [11]))
        self.assertEqual(c.previews[17]['text'], 'first')
        c.histories.clear()
        c.on_change('a', 'delete', (None, [10]))
        self.assertNotIn(17, c.previews)
        self.assertEqual(c.chats[0].unread, 3)

    async def test_thumbnail_only_reuses_current_media_and_invalidates_on_replacement(self):
        c = self.core
        c.schedule_save = Mock()
        c._fetch_message = AsyncMock(return_value=None)
        def photo(revision):
            return Message(12, 'M', 'photo', '01:01', media_kind='image',
                           media=NS(photo=NS(id=revision), spoiler=False))
        first, second = photo(1), photo(2)
        c.remember_preview(17, first)
        cached, restricted = await c.media_message(17, 12, 'a', self.backend, thumbnail=True)
        self.assertIs(cached, first)
        self.assertFalse(restricted)
        c._fetch_message.assert_not_called()
        c.on_change('a', 'edit', (17, second))
        cached, _ = await c.media_message(17, 12, 'a', self.backend, thumbnail=True)
        self.assertIs(cached, second)
        c._fetch_message.assert_not_called()
        c.on_change('a', 'delete', (17, [12]))
        with self.assertRaises(LookupError):
            await c.media_message(17, 12, 'a', self.backend, thumbnail=True)
        c._fetch_message.assert_awaited_once()
        c.chats[0].protected = True
        c._remember_list_media(17, first)
        self.assertFalse(c._list_media)

    async def test_unicode_status_only_queries_an_existing_status(self):
        self.core.on_change('b', 'emoji_status', (6, NS(document_id=891, until=None)))
        attr = t.DocumentAttributeCustomEmoji(alt='🌕', stickerset=t.InputStickerSetEmpty())
        self.backend.custom_emoji_documents = AsyncMock(return_value=[NS(id=891, attributes=[attr])])
        self.core.remember_documents = Mock()
        panel = self.core.api_telegram_panel
        self.assertEqual(await panel('a', 'account_emoji', args={'id':'892'}), {'emoji':''})
        self.backend.custom_emoji_documents.assert_not_called()
        self.assertEqual(await panel('a', 'account_emoji', args={'id':'891'}), {'emoji':'🌕'})
        self.backend.custom_emoji_documents.assert_awaited_once_with([891])
        self.assertEqual(self.core.account, 'a')

    def test_replacing_attachment_rekeys_thumbnail_without_exposing_reference(self):
        def row(ident):
            # Real Telegram type so the media cache recognises both replacements.
            photo = t.Photo(ident, 123456789, b"private-reference", None, [], 1)
            msg = Message(10, 'M', 'photo', '01:01', media_kind='image', media=t.MessageMediaPhoto(photo=photo))
            return preview_details(msg)
        self.assertNotEqual(row(40)['preview_revision'], row(41)['preview_revision'])
        self.assertNotIn('private-reference', str(row(40)))
        self.assertNotIn('123456789', str(row(41)))

    async def test_native_header_uses_existing_channel_info_and_pin(self):
        c = self.core
        c.chats[0].kind = 'channel'
        c.chats[0].entity = NS(participants_count=51896)
        latest = Message(8, 'A', 'private', '10:52', raw_text='private',
                         entities=[t.MessageEntitySpoiler(0,7)])
        latest.pinned = True
        self.client.get_messages.return_value = [latest]
        result = await c.api_telegram_panel('a', 'chat_preview', 17, args={'header':True})
        self.assertIn('51896', result['status'].replace('.', '').replace(',', ''))
        self.assertFalse(result['check_pin'])
        self.assertEqual(result['pinned'][0]['preview_text'], '•••••••')
        self.assertEqual(len(self.client.mock_calls), 1)
        self.assertEqual(c.chats[0].unread, 3)

    async def test_native_pin_is_a_single_read_only_search(self):
        c = self.core
        self.client.get_messages.return_value = [Message(1,'A','pin','10:52')]
        data = await c.api_telegram_panel('a', 'chat_preview_pin', 17)
        self.assertEqual(data['pinned'][0]['preview_text'], 'pin')
        request = self.client.get_messages.await_args
        self.assertEqual(request.kwargs['limit'], 1)
        self.assertIsInstance(request.kwargs['filter'], t.InputMessagesFilterPinned)
        self.assertEqual(len(self.client.mock_calls), 1)
        c.chats[0].protected = True
        self.assertFalse((await c.api_telegram_panel('a', 'chat_preview_pin', 17)).get('pinned'))
        self.assertEqual(len(self.client.mock_calls), 1)
        c.emit.assert_not_called()

    async def test_protection_while_fetching_a_preview(self):
        for mode in ('protected', 'replace'):
            for page in ('chat_preview', 'chat_preview_pin'):
                with self.subTest(mode=mode, page=page):
                    c = self.core
                    c.chats = [Chat(17, 'Example', unread=3)]
                    async def protect(*args, **kwargs):
                        if mode == 'protected':
                            c.chats[0].protected = True
                        else:
                            c.chats = [Chat(17, 'Example', unread=3, entity=NS(noforwards=True))]
                        return [Message(91, 'A', 'private', '10:55')]
                    self.client.get_messages.side_effect = protect
                    result = await c.api_telegram_panel('a', page, 17)
                    self.assertFalse(result.get('messages'))
                    self.assertFalse(result.get('pinned'))
                    self.assertEqual(c.chats[0].unread, 3)
                    c.emit.assert_not_called()
