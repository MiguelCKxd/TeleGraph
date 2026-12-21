"""Simulate app and connection changes across slow server operations."""
from types import SimpleNamespace as NS
import threading
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon import types as t
if __package__:
    from . import test_drafts
else:
    import test_drafts


class MobileDelays(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = test_drafts.MobileDraftTests.asyncSetUp
    asyncTearDown = test_drafts.MobileDraftTests.asyncTearDown

    async def test_old_ack_does_not_clear_new_connection_pending_state(self):
        async def change(*args):
            self.core.accounts.services['account'].backend = NS()
        self.backend.save_draft = AsyncMock(side_effect=change)
        store = self.core.draft_store
        store.put('account', 41, {'text': 'unsaved'})
        await self.core.sync_drafts('account', self.backend)
        self.assertTrue(store.get('account', 41)['pending'])

    async def test_queued_drafts_skip_protected_and_batch_disk_writes(self):
        threads = []
        store = self.core.draft_store
        for peer in (11, 12, 13):
            store.put('account', peer, {'text': 'saved', 'unsupported': peer == 11}, pending=True)
        self.backend.save_draft = AsyncMock()
        with patch.object(store, 'flush', side_effect=lambda: threads.append(threading.get_ident())):
            await self.core.sync_drafts('account', self.backend)
        self.assertEqual(self.backend.save_draft.await_count, 2)
        self.assertEqual(len(threads), 1)
        self.assertNotIn(threading.get_ident(), threads)
        self.assertTrue(store.get('account', 11)['pending'])

    def prepare_chat(self):
        self.core.open_peer = 42
        self.core.preview = False
        self.core.in_background = False
        self.core.chats = []
        self.core.dialog_badges = Mock(return_value={42: (0, 3)})
        self.backend.client = AsyncMock()
        self.backend.client.get_input_entity.return_value = t.InputPeerUser(42, 55)
        self.backend.client.return_value = NS(offset=0)

    async def test_navigation_during_lookup_cannot_mark_another_view(self):
        async def switch(peer):
            self.core.open_peer = 48
            return t.InputPeerUser(42, 55)
        for action in (self.core.api_poll_votes, self.core.api_unread_reactions):
            with self.subTest(action=action.__name__):
                self.prepare_chat()
                self.backend.client.get_input_entity.side_effect = switch
                with self.assertRaises(ValueError):
                    await action(42, 'all', account='account')
                self.backend.client.assert_not_awaited()

    async def test_background_stops_further_mark_all_batches(self):
        async def suspend(request):
            self.core.in_background = True
            return NS(offset=1 if self.backend.client.await_count == 1 else 0)
        for action in (self.core.api_poll_votes, self.core.api_unread_reactions):
            with self.subTest(action=action.__name__):
                self.prepare_chat()
                self.backend.client.side_effect = suspend
                with self.assertRaises(PermissionError):
                    await action(42, 'all', account='account')
                self.backend.client.assert_awaited_once()

    async def test_account_changed_before_upload_cannot_install_tone(self):
        async def upload(*args, **kwargs):
            self.core.accounts.current = 'other'
            return t.InputFile(5, 1, 'sample.ogg', '')
        self.backend.client = AsyncMock()
        self.backend.client.upload_file.side_effect = upload
        self.backend.invalidate_notification_policy = Mock()
        limits = dict(items=[], max_count=5, max_size=102400, max_duration=5)
        with patch('tg_ascii.account_tools.tone_library', AsyncMock(return_value=limits)):
            with self.assertRaises(ValueError):
                await self.core.api_tone_change('account', 'upload', filename='sample.ogg', data='YWJj')
        self.backend.client.assert_not_awaited()

    async def test_changed_account_during_reaction_read_stops_write(self):
        async def change(request):
            self.core.accounts.current = 'other'
            return NS()
        self.backend.client = AsyncMock(side_effect=change)
        with self.assertRaises(ValueError):
            await self.core.api_save_notify_reactions({'messages': 'off'}, 'account')
        self.backend.client.assert_awaited_once()

    async def test_reset_and_contacts_reject_false_and_refresh_cache_after_reset(self):
        self.backend.invalidate_notification_policy = Mock()
        self.backend.client = AsyncMock(return_value=False)
        for method, args in ((self.core.api_notify_reset, ('account',)),
                             (self.core.api_save_notify_contacts, (True, 'account'))):
            with self.subTest(method=method.__name__), self.assertRaises(ValueError):
                await method(*args)
        self.backend.invalidate_notification_policy.assert_not_called()
        self.backend.client.return_value = True
        self.assertTrue(await self.core.api_notify_reset('account'))
        self.backend.invalidate_notification_policy.assert_called_once()

    async def test_old_forum_page_cannot_revive_acknowledged_votes_or_reactions(self):
        self.prepare_chat()
        peer = -1000000000042
        core, backend = self.core, self.backend
        core.forum_peers = {('account', peer): True}
        core.open_discussion = ('account', peer, 7)
        core.discussion_messages = {}
        core.dialog_badges.return_value = {peer: (0, 3)}
        backend._topic_votes = {(peer, 7): 4}
        backend._topic_reactions = {(peer, 7): 3}
        backend.client.get_input_entity.return_value = t.InputPeerChannel(42, 55)

        async def late_page(*args, **kwargs):
            await core.api_poll_votes(peer, 'all', topic_id=7, account='account')
            await core.api_unread_reactions(peer, 'all', topic_id=7, account='account')
            return {'topics': [dict(id=i, unread_reactions=3, unread_poll_votes=4) for i in (7, 8)]}

        backend.forum_topics = late_page
        rows = (await core.api_forum_topics(peer, account='account'))['topics']
        self.assertEqual([(r['poll_votes'], r['reactions']) for r in rows], [(0, 0), (4, 3)])
        self.assertEqual((backend._topic_votes[peer, 7], backend._topic_reactions[peer, 7]), (0, 0))
        backend.forum_topics = AsyncMock(return_value={'topics': [dict(id=7, unread_reactions=1, unread_poll_votes=2)]})
        row = (await core.api_forum_topics(peer, account='account'))['topics'][0]
        self.assertEqual((row['poll_votes'], row['reactions']), (2, 1))

    async def test_closed_forum_read_has_no_pending_observer(self):
        self.backend.forum_topics = AsyncMock(side_effect=ConnectionError())
        with self.assertRaises(ConnectionError):
            await self.core.api_forum_topics(-1000000000042, account='account')
        self.assertFalse(getattr(self.backend, '_forum_reads', {}))
