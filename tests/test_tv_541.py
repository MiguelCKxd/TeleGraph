"""Synthetic Apple TV bridge regressions. No transport, account or stored profile."""
import asyncio
import json
from datetime import datetime, timezone
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from telethon import types as t, utils
from tg_ascii_mobile import store_restrictions, tv
from tg_ascii_mobile.core import Core


class TVBridge541(IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.rows = []
        async def history(*args, **kwargs):
            for message in self.rows:
                yield message
        self.client = NS(iter_messages=history, get_entity=AsyncMock(return_value=t.User(7)),
                         get_messages=AsyncMock())
        self.link = NS(connectionID=lambda: 'qa', share_connection_=Mock(return_value=True))
        self.backend = NS(client=self.client, notification_policy=AsyncMock(return_value={'enabled': True, 'preview': True}))
        self.core = NS(tv_link=self.link, account='a', stage='ready', backend=self.backend, locked=False,
                       in_background=False, text=str, chats=[NS(id=7, name='Synthetic')],
                       accounts=NS(identities={'a': 70}), prefs=NS(values={}), lock_record=lambda: None,
                       reply_from_notification=AsyncMock(return_value='sent'),
                       message_scope=lambda *_: (None, None), watch_appearance=lambda: dict(
                           name='QA', bg='#000000', text='#ffffff', strong='#ffffff', font='', scale=1,
                           brand_logo=dict(variant='title-short', theme='dark', color='blue')))

    def packet(self):
        return json.loads(self.link.share_connection_.call_args.args[0])

    async def test_animation_preference_and_full_display_name(self):
        appearance = self.core.watch_appearance()
        appearance.update(name='A' * 64, reduce_animations=True)
        self.core.watch_appearance = lambda: appearance
        await tv.share_chat(self.core, 7, 'a')
        self.assertEqual(self.packet()['appearance']['name'], 'A' * 64)
        self.assertIs(self.packet()['appearance'].get('reduce_animations'), True)

    async def test_cancelled_share_releases_intent_without_touching_other_peers(self):
        started = asyncio.Event()
        async def waiting(entity, **kwargs):
            if entity.id == 7:
                started.set()
                await asyncio.Event().wait()
            yield NS(raw_text='ok', media=None)
        self.client.iter_messages = waiting
        slow = asyncio.create_task(tv.share_chat(self.core, 7, 'a'))
        await asyncio.wait_for(started.wait(), 2)
        try:
            self.core.chats.append(NS(id=8, name='Synthetic'))
            self.client.get_entity.return_value = t.User(8)
            await tv.share_chat(self.core, 8, 'a')
        finally:
            slow.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await slow
        self.link.share_connection_.assert_called_once()
        self.assertEqual(self.packet()['id'], 8)
        self.assertFalse(getattr(self.core, '_tv_shares', None))

    async def test_only_visible_text_and_its_positions_are_shared(self):
        def message(ident, **kw):
            return t.Message(ident, t.PeerUser(7), date=self.now, message=str(ident), **kw)
        self.rows = [message(5, mentioned=True, media_unread=True),
                     message(4, entities=[t.MessageEntitySpoiler(0, 1)], mentioned=True, media_unread=True),
                     message(3, media=t.MessageMediaPhoto(spoiler=True)),
                     message(2, media=t.MessageMediaPaidMedia(1, [])), message(1)]
        await tv.share_chat(self.core, 7, 'a')
        self.assertEqual(self.packet()['messages'], ['1', '5'])
        self.assertEqual(self.packet()['pending_mentions'], [1])
        self.assertNotIn('media_days', self.packet())

    async def test_channel_and_post_rechecked_after_news_preview(self):
        channel = t.Channel(7, 'QA', t.ChatPhotoEmpty(), self.now, broadcast=True)
        post = t.Message(8, t.PeerChannel(7), date=self.now, message='Sample')
        self.core.restriction = lambda *items: Core.restriction(self.core, *items)
        self.client.get_entity.return_value = channel
        self.client.get_messages.return_value = post
        with patch.object(store_restrictions, 'STORE', 'appstore'):
            for target in (channel, post):
                target.restriction_reason = [t.RestrictionReason('ios', 'qa', 'hidden')]
                with self.subTest(target=type(target).__name__), self.assertRaises(ValueError):
                    await tv.share_news(self.core, 'a', utils.get_peer_id(channel), 8)
                target.restriction_reason = []
            self.link.share_connection_.assert_not_called()
            self.backend._capability_config = {'ignore_restriction_reasons': ['qa']}
            post.restriction_reason = [t.RestrictionReason('ios', 'qa', 'ignored')]
            await tv.share_news(self.core, 'a', utils.get_peer_id(channel), 8)
            self.link.share_connection_.assert_called_once()

    async def test_latest_intent_wins_when_earlier_opt_in_arrives_last(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def delayed(*args, **kwargs):
            started.set()
            await release.wait()
            yield NS(raw_text='old', media=None)
        self.client.iter_messages = delayed
        previous = asyncio.create_task(tv.share_chat(self.core, 7, 'a', allow_replies=True))
        await asyncio.wait_for(started.wait(), 2)
        async def fresh(*args, **kwargs):
            yield NS(raw_text='new', media=None)
        self.client.iter_messages = fresh
        try:
            await tv.share_chat(self.core, 7, 'a', allow_replies=False)
        finally:
            release.set()
        with self.assertRaises(ValueError):
            await previous
        self.link.share_connection_.assert_called_once()
        self.assertEqual(self.packet()['messages'], ['new'])
        self.assertFalse(self.core._tv_reply_chats)

    async def test_account_changed_before_history_stops_fetch(self):
        async def switched(peer):
            self.core.account = 'b'
            return t.User(7)
        self.client.get_entity.side_effect = switched
        self.client.iter_messages = Mock(wraps=self.client.iter_messages)
        with self.assertRaises(ValueError):
            await tv.share_chat(self.core, 7, 'a')
        self.client.iter_messages.assert_not_called()
        self.link.share_connection_.assert_not_called()

    async def test_account_preview_disabled_while_waiting_for_server_policy(self):
        await tv.share_chat(self.core, 7, 'a', allow_replies=True)
        tv.notify_shared_chat(self.core, 'a', self.backend, 7, NS(id=8, outgoing=False, service=False, media=None))
        granted = self.packet()['notice']
        async def changed(*args, **kwargs):
            self.core.notify_pref = lambda name, key: (name, key) != ('notify_preview', 'a')
            return {'enabled': True, 'preview': True}
        self.backend.notification_policy.side_effect = changed
        await tv.answer_tv_request(self.core, 'qa', granted, str(uuid4()), 'Sample')
        self.core.reply_from_notification.assert_not_awaited()
        self.assertEqual(self.packet()['status'], 'unavailable')

    async def test_phone_reports_expired_grant_even_if_tv_still_displays_it(self):
        await tv.share_chat(self.core, 7, 'a', allow_replies=True)
        first = self.packet()['export_token']
        tv.notify_shared_chat(self.core, 'a', self.backend, 7, NS(id=8, outgoing=False, service=False, media=None))
        for peer in range(8, 32):
            self.core.chats.append(NS(id=peer, name='QA'))
            self.client.get_entity.return_value = t.User(peer)
            await tv.share_chat(self.core, peer, 'a')
        self.assertEqual(len(self.core._tv_export_grants), 24)
        self.assertNotIn(first, self.core._tv_reply_chats)
        self.assertEqual(self.packet().get('revoked_token'), first)
        self.assertFalse(self.core._tv_notices)

    async def test_size_error_is_distinct_from_disconnection(self):
        self.rows = [NS(raw_text='\x01' * 1000, media=None)] * 50
        self.link.share_connection_.side_effect = lambda value, _: len(value.encode()) <= 262144
        with self.assertRaisesRegex(ValueError, '256'):
            await tv.share_chat(self.core, 7, 'a')
        self.link.share_connection_.assert_not_called()
        self.assertFalse(getattr(self.core, '_tv_export_grants', None))

    async def test_large_valid_utf8_payload_and_failed_replacement(self):
        self.rows = [NS(raw_text='🛰' * 1000, media=None)] * 50
        await tv.share_chat(self.core, 7, 'a', allow_replies=True)
        grant = self.packet()['export_token']
        self.assertLessEqual(len(self.link.share_connection_.call_args.args[0].encode()), 262144)
        self.assertEqual(len(self.packet()['messages']), 50)
        self.link.share_connection_.return_value = False
        with self.assertRaises(ValueError):
            await tv.share_chat(self.core, 7, 'a')
        self.assertEqual(self.core._tv_reply_chats, {grant})
