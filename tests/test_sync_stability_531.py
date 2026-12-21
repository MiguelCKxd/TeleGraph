"""Simulate delayed Telegram replies without a session or live requests."""
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock

from telethon import types as t
from tg_ascii.backend import TelegramBackend
from tg_ascii.drafts import DraftManager, DraftStore


class DelayedDrafts(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = DraftStore(directory.name)
        self.backend = NS(save_draft=AsyncMock(), _protected_drafts=set())
        self.service = NS(entries={'a': {}}, services={'a': NS(backend=self.backend)})
        self.manager = DraftManager(NS(demo=False, service=self.service), self.store)
        for peer in (11, 12):
            self.store.put('a', peer, {'text': 'old'})

    async def test_use_latest_pending_content_even_if_next_peer_changed(self):
        async def edit(peer, *args):
            if self.backend.save_draft.await_count == 1:
                self.store.put('a', 23 - peer, {'text': 'new'})
        self.backend.save_draft.side_effect = edit
        await self.manager.sync_pending()
        self.assertEqual([call.args[1] for call in self.backend.save_draft.await_args_list], ['old', 'new'])
        self.assertFalse(self.store.pending_records())

    async def test_do_not_upload_a_removed_draft(self):
        async def remove(peer, *args):
            self.store.put('a', 23 - peer, {'text': ''}, pending=False)
        self.backend.save_draft.side_effect = remove
        await self.manager.sync_pending()
        self.backend.save_draft.assert_awaited_once()

    async def test_protection_while_another_chat_saves(self):
        async def protect(peer, *args):
            self.backend._protected_drafts.add(23 - peer)
        self.backend.save_draft.side_effect = protect
        await self.manager.sync_pending()
        self.backend.save_draft.assert_awaited_once()
        self.assertEqual(len(self.store.pending_records()['a']), 1)

    async def test_replaced_backend_does_not_ack_or_continue(self):
        async def replace(*args):
            self.service.services['a'].backend = NS(save_draft=AsyncMock())
        self.backend.save_draft.side_effect = replace
        await self.manager.sync_pending()
        self.assertEqual(len(self.store.pending_records().get('a', {})), 2)
        self.backend.save_draft.assert_awaited_once()
        self.service.services['a'].backend.save_draft.assert_not_awaited()


class TelegramResponses(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = AsyncMock()
        self.client.add_event_handler = Mock()
        self.client.get_input_entity.return_value = t.InputPeerChannel(9, 123)
        self.backend = TelegramBackend(self.client)
        self.backend.on_change = Mock()
        self.peer = -1000000000009

    async def test_new_quoted_topic_draft_during_peer_lookup_is_preserved(self):
        async def resolve(peer):
            draft = t.DraftMessage('remote', datetime.now(timezone.utc),
                                    reply_to=t.InputReplyToMessage(42, top_msg_id=7, quote_text='details'))
            self.backend.draft_event(t.UpdateDraftMessage(t.PeerChannel(9), draft, top_msg_id=7))
            return t.InputPeerChannel(9, 123)
        self.client.get_input_entity.side_effect = resolve
        with self.assertRaises(ValueError):
            await self.backend.save_draft(self.peer, 'local', topic_id=7, replace_unsupported=True)
        self.client.assert_not_awaited()
        self.assertIn((self.peer, 7), self.backend._protected_drafts)
        self.assertFalse(self.backend._draft_locks)

    async def test_refused_notification_write_never_invalidates_or_confirms(self):
        self.backend.invalidate_notification_policy = Mock()
        for method, args in (
            (self.backend.save_notification_settings, ('private', {'sound': t.NotificationSoundNone()})),
            (self.backend.profile_notify, (self.peer, {'silent': True})),
            (self.backend.mute_chat, (self.peer, True)),
        ):
            with self.subTest(method=method.__name__):
                self.backend.invalidate_notification_policy.reset_mock()
                self.client.return_value = False
                with self.assertRaises(ValueError):
                    await method(*args)
                self.backend.invalidate_notification_policy.assert_not_called()
                self.client.return_value = True
                await method(*args)
                self.backend.invalidate_notification_policy.assert_called_once()

    async def test_declined_channel_receipt_never_drops_the_count(self):
        from tg_ascii.unread_reactions import action
        self.client.return_value = False
        with self.assertRaises(ValueError):
            await action(self.backend, self.peer, 'seen', [43], count=1)

    async def test_abandoned_poll_lookup_leaves_the_cursor_intact(self):
        from tg_ascii.unread_poll_votes import action
        self.backend._poll_offsets = {(self.peer, 7): 51}
        self.client.return_value = NS(messages=[])
        guard = Mock(side_effect=[None, ValueError('Topic changed')])
        with self.assertRaises(ValueError):
            await action(self.backend, self.peer, topic_id=7, validate=guard)
        self.client.assert_awaited_once()
        self.assertEqual(self.backend._poll_offsets, {(self.peer, 7): 51})
