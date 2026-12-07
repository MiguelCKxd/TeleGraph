"""Offline protocol tests with real layer-236 TL types and isolated synthetic accounts."""
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from zipfile import ZipFile

from telethon import errors, functions as F, types as T, utils
from tg_ascii.chat_export import ChatExportError, export_chat

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def user(ident, **kw):
    return T.User(ident, first_name='User ' + str(ident), access_hash=ident * 3, **kw)


def channel(ident=3, **kw):
    return T.Channel(ident, 'Channel <safe>', T.ChatPhotoEmpty(), NOW, access_hash=100, **kw)


def message(ident, peer=T.PeerUser(2), sender=2, **kw):
    kw.setdefault('message', 'Message ' + str(ident))
    return T.Message(ident, peer, date=NOW, from_id=T.PeerUser(sender), **kw)


def doc(ident=31, size=6, dc=1, ref=b'file-reference'):
    return T.Document(ident, 901, ref, NOW, 'text/plain', size, dc,
                      [T.DocumentAttributeFilename('../../payload.html')])


class Client:
    def __init__(self, account=1, entity=None, pages=None):
        self.me = user(account, is_self=True)
        self.entity = entity or user(2)
        self.entities = {utils.get_peer_id(self.entity): self.entity, account: self.me}
        self.details = {}
        self.pages = pages or {}
        self.requests = []
        self.finishes = []
        self.ranges = [T.MessageRange(1, 100000)]
        self.session = NS(dc_id=1, takeout_id=None)
        self.takeout_id = 8321
        self.hook = None
        self.media = {}
        self.emoji = {}
        self.sender_pool = []
        self.limit = None

    async def get_input_entity(self, peer):
        if peer == 'me':
            return T.InputPeerSelf()
        return utils.get_input_peer(self.entities[utils.get_peer_id(peer)])

    async def _borrow_exported_sender(self, dc):
        self.sender_pool.append(('borrow', dc))
        return dc

    async def _return_exported_sender(self, sender):
        self.sender_pool.append(('return', sender))

    async def _call(self, sender, raw, **kw):
        assert isinstance(raw, F.InvokeWithTakeoutRequest)
        assert isinstance(raw.query, F.upload.GetFileRequest)
        assert kw['flood_sleep_threshold'] == 0
        return await self(raw, **kw)

    async def __call__(self, raw, *, flood_sleep_threshold):
        assert flood_sleep_threshold == 0
        q, split = raw, None
        if isinstance(q, F.InvokeWithTakeoutRequest):
            assert q.takeout_id == self.takeout_id
            q = q.query
            if isinstance(q, F.InvokeWithMessagesRangeRequest):
                split, q = q.range, q.query
        self.requests.append((q, split))
        if self.hook:
            result = self.hook(q, split)
            if result is not None:
                return result
        if isinstance(q, F.users.GetUsersRequest):
            assert isinstance(q.id[0], T.InputUserSelf)
            return [self.me]
        if isinstance(q, (F.users.GetFullUserRequest, F.messages.GetFullChatRequest, F.channels.GetFullChannelRequest)):
            if isinstance(q, F.users.GetFullUserRequest):
                ident = self.me.id if isinstance(q.id, T.InputUserSelf) else q.id.user_id
                key = 'user'
            elif isinstance(q, F.messages.GetFullChatRequest):
                ident, key = -q.chat_id, 'chat'
            else:
                ident, key = utils.get_peer_id(T.PeerChannel(q.channel.channel_id)), 'chat'
            entity = self.entities[ident]
            full = self.details.get(ident, NS())
            return NS(full_user=full, full_chat=full, users=[entity] if key == 'user' else [],
                      chats=[entity] if key == 'chat' else [])
        if isinstance(q, F.account.InitTakeoutSessionRequest):
            assert not isinstance(raw, F.InvokeWithTakeoutRequest)
            return NS(id=self.takeout_id)
        assert isinstance(raw, F.InvokeWithTakeoutRequest), type(q)
        if isinstance(q, F.messages.GetSplitRangesRequest):
            return self.ranges
        if isinstance(q, F.account.FinishTakeoutSessionRequest):
            self.finishes.append(q.success)
            return True
        if isinstance(q, (F.messages.GetHistoryRequest, F.messages.SearchRequest)):
            assert split is not None
            peer = self.me.id if isinstance(q.peer, T.InputPeerSelf) else utils.get_peer_id(q.peer)
            msgs = self.pages.get((peer, split.min_id), [])
            take = min(self.limit or 1000, q.limit)
            visible = [m for m in msgs if not q.offset_id or m.id < q.offset_id][:take]
            return NS(messages=visible, users=[self.me, user(2)], chats=[])
        if isinstance(q, F.upload.GetFileRequest):
            return NS(bytes=self.media[q.location.id][q.offset:q.offset + q.limit])
        if isinstance(q, F.messages.GetCustomEmojiDocumentsRequest):
            return [self.emoji[i] for i in q.document_id if i in self.emoji]
        raise AssertionError(type(q).__name__)


class ChatExportTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)
        self.out = self.tmp / 'chosen.zip'

    async def run_export(self, client, **kwargs):
        kwargs.setdefault('format', 'json')
        return await export_chat(client, utils.get_peer_id(client.entity), self.out, **kwargs)

    def json(self):
        with ZipFile(self.out) as z:
            return json.loads(z.read('messages.json'))

    async def test_complete_pagination_multiple_ranges_one_dialog_chronological(self):
        c = Client()
        c.pages = {(2, 1): [message(i) for i in range(330, 25, -1)],
                   (2, 40): [message(i) for i in range(55, 0, -1)]}
        c.ranges.append(T.MessageRange(40, 100))
        changes = []
        result = await self.run_export(c, progress=changes.append)
        self.assertEqual(list(range(1, 331)), [m['id'] for m in self.json()['messages']])
        self.assertEqual((330, 0, 'all'), (result['messages'], result['files'], result['scope']))
        self.assertEqual(c.finishes, [True])
        self.assertEqual(changes[0]['phase'], 'preparing')
        self.assertEqual(changes[-1]['phase'], 'finalizing')
        self.assertTrue(all(q.limit in (1, 100) for q, _ in c.requests if isinstance(q, F.messages.GetHistoryRequest)))
        init = next(q for q, _ in c.requests if isinstance(q, F.account.InitTakeoutSessionRequest))
        self.assertTrue(init.message_users)
        self.assertFalse(init.files or init.contacts or init.message_channels)
        self.assertEqual(list(self.tmp.iterdir()), [self.out])
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)

    async def test_public_only_search_and_own_sender_defense(self):
        c = Client(entity=channel(username='public'))
        p = T.PeerChannel(3)
        c.pages[utils.get_peer_id(p), 1] = [message(2, p, 2, out=True), message(1, p, 1)]
        await self.run_export(c)
        self.assertEqual('own', self.json()['scope'])
        self.assertEqual([1], [m['id'] for m in self.json()['messages']])
        self.assertFalse(any(isinstance(q, F.messages.GetHistoryRequest) for q, _ in c.requests))
        self.assertTrue(all(isinstance(q.from_id, T.InputPeerSelf) for q, _ in c.requests if isinstance(q, F.messages.SearchRequest)))

    async def test_lost_full_history_discards_other_messages_and_assets(self):
        c = Client(entity=channel(megagroup=True))
        p = T.PeerChannel(3)
        c.pages[utils.get_peer_id(p), 1] = [message(4, p, 2, media=T.MessageMediaDocument(document=doc())), message(2, p, 1)]
        c.media[31] = b'secret'
        c.limit = 1
        def deny(q, _):
            if isinstance(q, F.messages.GetHistoryRequest) and q.offset_id:
                raise errors.ChannelPrivateError(q)
        c.hook = deny
        res = await self.run_export(c, include_media=True)
        self.assertEqual((res['scope'], res['messages'], res['files']), ('own', 1, 0))
        with ZipFile(self.out) as z:
            self.assertEqual(z.namelist(), ['messages.json'])
            self.assertNotIn(b'secret', z.read('messages.json'))

    async def test_migration_both_directions_dedup_by_peer_and_bounds(self):
        old = T.Chat(15, 'Old', T.ChatPhotoEmpty(), 2, NOW, 1, migrated_to=T.InputChannel(3, 100))
        new = channel(megagroup=True)
        for selected in (old, new):
            c = Client(entity=selected)
            c.entities.update({-15: old, utils.get_peer_id(new): new})
            c.details[utils.get_peer_id(new)] = NS(migrated_from_chat_id=15, migrated_from_max_id=3)
            c.pages[(-15, 1)] = [message(i, T.PeerChat(15), 1) for i in (4, 3, 1)]
            c.pages[(utils.get_peer_id(new), 1)] = [message(1, T.PeerChannel(3), 1)]
            await self.run_export(c, overwrite=True)
            self.assertEqual([(m['source_peer'], m['id']) for m in self.json()['messages']],
                             [(-15, 1), (-15, 3), (utils.get_peer_id(new), 1)])
            init = next(q for q, _ in c.requests if isinstance(q, F.account.InitTakeoutSessionRequest))
            self.assertTrue(init.message_chats and init.message_megagroups)

    async def test_noforwards_ttl_and_write_without_media(self):
        c = Client(pages={(2, 1): [message(4, noforwards=True), message(3, ttl_period=20),
            message(2, media=T.MessageMediaPhoto(ttl_seconds=6)), message(1, media=T.MessageMediaDocument(document=doc()))]})
        res = await self.run_export(c)
        self.assertEqual(res['skipped_reasons'], {'protected': 1, 'expiring': 2})
        self.assertEqual([1], [m['id'] for m in self.json()['messages']])
        self.assertFalse(any(isinstance(q, F.upload.GetFileRequest) for q, _ in c.requests))

    async def test_private_secret_or_protected_rejected(self):
        for peer, detail in [(-2000000000123, None), (2, NS(noforwards_peer_enabled=True)), (2, NS(ttl_period=60))]:
            c = Client()
            c.details[2] = detail
            with self.assertRaises(ChatExportError) as caught:
                await export_chat(c, peer, self.out)
            self.assertEqual(caught.exception.code, 'protected')
            self.assertFalse(self.out.exists())
            self.assertFalse(c.finishes)

    async def test_media_cross_dc_dedupe_limits_html_escaping_and_external_refs(self):
        small, big = doc(dc=5), doc(92, 100, dc=5)
        c = Client(pages={(2, 1): [message(4, message='<script>alert(1)</script>', media=T.MessageMediaDocument(document=small)),
            message(3, media=T.MessageMediaDocument(document=small)), message(2, media=T.MessageMediaDocument(document=big)),
            message(1, entities=[T.MessageEntityCustomEmoji(0, 1, 42)])]})
        c.emoji = {42: doc(42, 3)}
        c.media = {31: b'abcdef', 42: b'123'}
        res = await self.run_export(c, format='html', include_media=True, max_file_bytes=10)
        self.assertEqual((res['files'], res['bytes'], res['skipped']), (2, 9, 1))
        self.assertEqual(c.sender_pool, [('borrow', 5), ('return', 5)])
        with ZipFile(self.out) as z:
            html = z.read('index.html').decode()
            self.assertIn('&lt;script&gt;', html)
            self.assertNotIn('<script>', html)
            self.assertIn('default-src', html)
            self.assertEqual(z.read('media/document-31.bin'), b'abcdef')
            self.assertEqual(set(z.namelist()), {'media/document-31.bin', 'media/document-42.bin', 'index.html'})
            self.assertNotIn('file-reference', html)

    async def test_both_formats_share_one_zip_and_one_copy_of_each_file(self):
        # 3.5.1: HTML and JSON chosen together in a single export.
        small = doc(dc=5)
        c = Client(pages={(2, 1): [message(2, message='<b>hola</b>', media=T.MessageMediaDocument(document=small)),
                                   message(1)]})
        c.media = {31: b'abcdef'}
        res = await self.run_export(c, format='both', include_media=True, max_file_bytes=10)
        self.assertEqual((res['format'], res['messages'], res['files']), ('both', 2, 1))
        with ZipFile(self.out) as z:
            self.assertEqual(sorted(z.namelist()), ['index.html', 'media/document-31.bin', 'messages.json'])
            self.assertIn('&lt;b&gt;hola&lt;/b&gt;', z.read('index.html').decode())
        self.assertEqual([1, 2], [m['id'] for m in self.json()['messages']])
        with self.assertRaises(ChatExportError):
            await self.run_export(Client(), format='zip')

    async def test_cancel_mid_file_preserves_existing_zip_and_temp_cleanup(self):
        payload = b'6' * (3 * 128 * 1024)
        c = Client(pages={(2, 1): [message(1, media=T.MessageMediaDocument(document=doc(size=len(payload), dc=3)))]})
        c.media = {31: payload}
        self.out.write_bytes(b'old')
        def stopped():
            return any(isinstance(q, F.upload.GetFileRequest) for q, _ in c.requests)
        with self.assertRaises(asyncio.CancelledError):
            await self.run_export(c, include_media=True, overwrite=True, cancelled=stopped)
        self.assertEqual(c.finishes, [None])
        self.assertEqual(self.out.read_bytes(), b'old')
        self.assertEqual(list(self.tmp.iterdir()), [self.out])
        self.assertEqual(c.sender_pool, [('borrow', 3), ('return', 3)])

    async def test_waits_and_access_errors_leave_nothing(self):
        for exception, expected in [(errors.TakeoutInitDelayError(None, 240), 'takeout_delay'),
                (errors.FloodWaitError(None, 55), 'flood_wait'), (errors.ChannelPrivateError(None), 'access_denied')]:
            c = Client()
            def hook(q, _):
                if isinstance(q, F.account.InitTakeoutSessionRequest):
                    raise exception
            c.hook = hook
            with self.assertRaises(ChatExportError) as caught:
                await self.run_export(c)
            self.assertEqual(caught.exception.code, expected)
            self.assertEqual(caught.exception.retry_after, getattr(exception, 'seconds', None))
            self.assertFalse(self.out.exists())

    async def test_does_not_replace_destination_created_concurrently(self):
        def progress(snapshot):
            if snapshot['phase'] == 'finalizing':
                self.out.write_bytes(b'another export')
        with self.assertRaises(ChatExportError) as caught:
            await self.run_export(Client(), progress=progress)
        self.assertEqual(caught.exception.code, 'destination_exists')
        self.assertEqual(self.out.read_bytes(), b'another export')

    async def test_repeated_offset_causes_atomic_abort(self):
        c = Client(pages={(2, 1): [message(6)]})
        def hook(q, _):
            if isinstance(q, F.messages.GetHistoryRequest) and q.offset_id:
                return NS(messages=[message(6)], users=[], chats=[])
        c.hook = hook
        with self.assertRaises(ChatExportError) as caught:
            await self.run_export(c)
        self.assertEqual(caught.exception.code, 'history_incomplete')
        self.assertFalse(self.out.exists())
        self.assertEqual(c.finishes, [None])

    async def test_account_busy_and_independent_account_task_cancellation(self):
        c = Client()
        entered, hold = asyncio.Event(), asyncio.Event()
        async def progress(update):
            if update['phase'] == 'messages':
                entered.set()
                await hold.wait()
        task = asyncio.create_task(self.run_export(c, progress=progress))
        await entered.wait()
        with self.assertRaises(ChatExportError) as caught:
            await self.run_export(Client())
        self.assertEqual(caught.exception.code, 'busy')
        second = self.tmp / 'other.zip'
        await export_chat(Client(account=11), 2, second)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(second.is_file())
        self.assertFalse(self.out.exists())
        self.assertEqual(c.finishes, [None])

    async def test_revalidate_chat_protection_or_account_before_publish(self):
        for mode, expected in [('protected', 'protected'), ('switch', 'account_changed')]:
            c = Client()
            def progress(snapshot):
                if snapshot['phase'] == 'finalizing':
                    if mode == 'protected':
                        c.details[2] = NS(noforwards_my_enabled=True)
                    else:
                        c.me = user(8, is_self=True)
            with self.assertRaises(ChatExportError) as caught:
                await self.run_export(c, progress=progress)
            self.assertEqual(caught.exception.code, expected)
            self.assertFalse(self.out.exists())
            self.assertEqual(c.finishes, [None])

    async def test_monoforum_uses_linked_broadcast_identity(self):
        c = Client(entity=channel(monoforum=True, linked_monoforum_id=17))
        linked = channel(17, broadcast=True)
        c.entities[utils.get_peer_id(linked)] = linked
        p = T.PeerChannel(3)
        own = message(3, p)
        own.from_id = T.PeerChannel(17)
        c.pages[utils.get_peer_id(p), 1] = [own, message(2, p)]
        await self.run_export(c)
        self.assertEqual([3], [r['id'] for r in self.json()['messages']])
        qs = [q for q, _ in c.requests if isinstance(q, F.messages.SearchRequest)]
        self.assertTrue(all(q.from_id.channel_id == 17 for q in qs))

    async def test_file_reference_refresh_preserves_offset_and_matching_id(self):
        size = 128 * 1024 + 501
        c = Client(pages={(2, 1): [message(1, media=T.MessageMediaDocument(document=doc(size=size)))]})
        c.media[31] = b'Z' * size
        offsets = []
        def hook(q, split):
            if isinstance(q, F.upload.GetFileRequest):
                offsets.append(q.offset)
                if q.offset and q.location.file_reference != b'new':
                    raise errors.FileReferenceExpiredError(q)
            if isinstance(q, F.messages.GetMessagesRequest):
                self.assertIsNotNone(split)
                self.assertEqual(q.id[0].id, 1)
                return NS(messages=[message(1, media=T.MessageMediaDocument(document=doc(size=size, ref=b'new')))])
        c.hook = hook
        result = await self.run_export(c, include_media=True)
        self.assertEqual(offsets, [0, 128 * 1024, 128 * 1024])
        self.assertEqual(result['bytes'], size)
        with ZipFile(self.out) as z:
            self.assertEqual(z.read('media/document-31.bin'), c.media[31])

    async def test_file_reference_unchanged_unavailable_or_location_gone(self):
        for mode in ('same', 'location', 'version'):
            c = Client(pages={(2, 1): [message(1, media=T.MessageMediaDocument(document=doc()))]})
            def hook(q, split):
                if isinstance(q, F.upload.GetFileRequest):
                    if mode == 'same':
                        raise errors.FileReferenceEmptyError(q)
                    if mode == 'version':
                        raise errors.BadRequestError(q, 'VERSION_INVALID')
                    raise errors.LocationInvalidError(q)
                if isinstance(q, F.messages.GetMessagesRequest):
                    return NS(messages=[message(1, media=T.MessageMediaDocument(document=doc()))])
            c.hook = hook
            result = await self.run_export(c, include_media=True, overwrite=True)
            self.assertEqual(result['skipped_reasons'], {'unavailable_media': 1})
            self.assertEqual(self.json()['messages'][0]['attachment']['status'], 'unavailable')
            self.assertEqual(result['files'], 0)

    async def test_refetch_rejects_protected_or_deleted_message(self):
        c = Client(pages={(2, 1): [message(1, media=T.MessageMediaDocument(document=doc()))]})
        def hook(q, split):
            if isinstance(q, F.upload.GetFileRequest):
                raise errors.FileReferenceExpiredError(q)
            if isinstance(q, F.messages.GetMessagesRequest):
                return NS(messages=[message(1, noforwards=True)])
        c.hook = hook
        with self.assertRaises(ChatExportError) as caught:
            await self.run_export(c, include_media=True)
        self.assertEqual(caught.exception.code, 'history_incomplete')
        self.assertFalse(self.out.exists())

    async def test_photo_uses_original_size_and_additional_live_photo_video(self):
        photo = T.Photo(55, 60, b'photo ref', NOW, [T.PhotoCachedSize('s', 2, 2, b'x'),
                        T.PhotoSizeProgressive('y', 4, 4, [3, 5])], 1)
        media = T.MessageMediaPhoto(photo=photo, video=doc(size=4), live_photo=True)
        c = Client(pages={(2, 1): [message(3, media=media)]})
        c.media = {31: b'film', 55: b'photo'}
        await self.run_export(c, include_media=True, max_file_bytes=4)
        row = self.json()['messages'][0]
        self.assertEqual(row['attachment']['status'], 'file_limit')
        self.assertEqual(row['additional_files'][0]['status'], 'saved')
        await self.run_export(c, include_media=True, max_file_bytes=9, overwrite=True)
        with ZipFile(self.out) as z:
            self.assertEqual(z.read('media/photo-55.jpg'), b'photo')
            self.assertEqual(z.read('media/document-31.bin'), b'film')

    async def test_overlap_with_new_restrictions_and_final_scope_downgrade(self):
        c = Client(pages={(2, 1): [message(1)], (2, 8): [message(1, noforwards=True)]})
        c.ranges.append(T.MessageRange(8, 77))
        with self.assertRaises(ChatExportError) as caught:
            await self.run_export(c)
        self.assertEqual(caught.exception.code, 'history_incomplete')
        self.assertFalse(self.out.exists())

        c = Client(entity=channel(megagroup=True))
        p = T.PeerChannel(3)
        c.pages[utils.get_peer_id(p), 1] = [message(2, p, 2), message(1, p, 1)]
        def progress(update):
            if update['phase'] == 'finalizing':
                c.entity.username = 'now_public'
        await self.run_export(c, progress=progress)
        self.assertEqual(self.json()['scope'], 'own')
        self.assertEqual([1], [m['id'] for m in self.json()['messages']])

    async def test_real_tl_serialize_every_nested_request(self):
        c = Client()
        def hook(q, split):
            if isinstance(q, F.messages.GetHistoryRequest):
                bytes(F.InvokeWithTakeoutRequest(1, F.InvokeWithMessagesRangeRequest(split, q)))
            else:
                bytes(q)
        c.hook = hook
        await self.run_export(c, include_media=True)
        self.assertEqual(c.finishes, [True])

    async def test_no_hard_links_available_uses_atomic_no_clobber(self):
        import errno
        from unittest.mock import patch
        # Android's application sandbox returns EACCES for hard links even
        # inside a writable private directory.
        with patch('tg_ascii.chat_export.os.link', side_effect=OSError(errno.EACCES, 'hard links denied')):
            await self.run_export(Client())
            self.out.write_bytes(b'preserved')
            from tg_ascii.chat_export import _publish
            other = self.tmp / 'next.zip'
            other.write_bytes(b'other')
            with self.assertRaises(FileExistsError):
                _publish(other, self.out, False)
            self.assertEqual(self.out.read_bytes(), b'preserved')

    async def test_other_accounts_input_peer_hash_not_reused_and_current_session_busy(self):
        c = Client()
        result = await export_chat(c, T.InputPeerUser(2, 999999), self.out, format='json')
        self.assertEqual(result['messages'], 0)
        qs = [q for q, _ in c.requests if isinstance(q, F.users.GetFullUserRequest)]
        self.assertTrue(all(q.id.access_hash == 6 for q in qs))
        c.session.takeout_id = 567
        with self.assertRaises(ChatExportError) as caught:
            await self.run_export(c, overwrite=True)
        self.assertEqual(caught.exception.code, 'busy')
        self.assertEqual(c.finishes, [True])
