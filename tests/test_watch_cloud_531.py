"""Both watchOS transports use the actual shared Telegram request types. No network."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions as f, types as t
from tg_ascii.telegram_drafts import TelegramDrafts
from tg_ascii_mobile import watch_cloud
from tg_ascii_mobile.core import Core

from tests.test_companion_forums import GROUP, NOW, PEER, WATCH, ForumTransport, row, topic


class Transport(ForumTransport):
    _self_id = 14

    def __init__(self):
        super().__init__()
        self.draft = t.DraftMessage('alpha', NOW, reply_to=t.InputReplyToMessage(7))
        self.polls = []
        self.after = lambda: None

    async def __call__(self, request):
        self.requests.append(request)
        self.after()
        if isinstance(request, f.messages.GetForumTopicsRequest):
            record = topic(7)
            record.draft = self.draft
            return NS(topics=[record], chats=[self.group], users=[], messages=[], count=1)
        if isinstance(request, f.messages.GetForumTopicsByIDRequest):
            record = topic(request.topics[0])
            record.draft = self.draft
            return NS(topics=[record], chats=[self.group])
        if isinstance(request, f.messages.SaveDraftRequest):
            self.draft = t.DraftMessage(request.message, NOW, reply_to=request.reply_to)
            return True
        if isinstance(request, f.messages.GetUnreadPollVotesRequest):
            return NS(messages=[m for m in self.polls if not request.offset_id or m.id < request.offset_id][:2],
                      chats=[self.group], count=len(self.polls))
        if isinstance(request, f.messages.ReadPollVotesRequest):
            return NS(offset=0)
        raise AssertionError(type(request).__name__)


def poll(ident, root=7):
    message = row(ident, root)
    value = t.Poll(9, t.TextWithEntities('¿Sí?', []),
                   [t.PollAnswer(t.TextWithEntities('Sí', []), b'1')], 0)
    message.media = t.MessageMediaPoll(value, t.PollResults(
        results=[t.PollAnswerVoters(b'1', voters=3)], total_voters=3))
    return message


class WatchCloudTests(IsolatedAsyncioTestCase):
    def setUp(self):
        with patch.object(sys, 'path', [str(WATCH), *sys.path]):
            import tgwatch
        self.client = Transport()
        self.enterContext(patch.dict(sys.modules, {'tgwatch.watch_cloud': watch_cloud}))
        self.enterContext(patch.object(tgwatch, '_client', self.client))
        self.enterContext(patch.object(tgwatch, '_ensure_client', AsyncMock(return_value=self.client)))
        self.standalone = tgwatch._handle
        self.phone = Core.__new__(Core)
        self.backend = TelegramDrafts()
        self.backend.client = self.client
        self.backend._forum_changed = Mock()
        self.backend._topic_votes = {(PEER, 7): 2}
        self.phone.accounts = NS(current='a', services={'a': NS(backend=self.backend)})
        self.phone.chats = [NS(id=PEER, unread_poll_votes=8, forum=True)]
        self.phone.stage = 'ready'
        self.phone.locked = False
        self.phone.open_peer = 123
        self.phone._thread_record = Mock(return_value={})
        self.phone.receive_draft = Mock()
        self.phone.emit = Mock()
        self.phone.chat_json = Mock(return_value={})
        self.base = dict(account='watch:14', op='topic_draft', topic_id=7, peer=PEER, action='get')

    async def call(self, standalone, **options):
        request = {**self.base, 'account': 'watch:14' if standalone else 'a', **options}
        result = await (self.standalone(request) if standalone else self.phone.watch_request(request))
        return json.loads(json.dumps(result))

    async def test_independent_watch_topic_pages_include_non_text_drafts_and_cached_updates(self):
        for rich in (dict(media=t.InputMediaEmpty()), dict(reply_to=t.InputReplyToMessage(9)), dict(effect=12)):
            self.client.draft = t.DraftMessage('', NOW, **rich)
            page = await self.standalone({'op': 'topics', 'peer': PEER})
            self.assertTrue(page['topics'][0]['has_draft'])
            self.assertNotIn('draft', page['topics'][0])
            forums = self.client._tgwatch_forums
            versions = dict(forums._draft_versions)
            await forums.updated(t.UpdateDraftMessage(GROUP, t.DraftMessageEmpty(), top_msg_id=7))
            stale = topic(7)
            stale.draft = self.client.draft
            forums.topic_drafts(PEER, [stale], versions)
            updated = await self.standalone({'op': 'topics', 'peer': PEER})
            self.assertFalse(updated['topics'][0]['has_draft'])
            await forums.updated(t.UpdateDraftMessage(GROUP, self.client.draft, top_msg_id=7))
            self.assertTrue((await self.standalone({'op': 'topics', 'peer': PEER}))['topics'][0]['has_draft'])
        self.assertEqual(len([r for r in self.client.requests if isinstance(r, f.messages.GetForumTopicsRequest)]), 1)
        self.client.draft = t.DraftMessage('alpha', NOW, reply_to=t.InputReplyToMessage(7))
        await self.call(True, action='set', expected='alpha', text='')
        self.assertFalse((await self.standalone({'op': 'topics', 'peer': PEER}))['topics'][0]['has_draft'])

    async def test_plain_write_and_clear_use_topic_anchor_even_in_general(self):
        for own in (False, True):
            for root in (1, 7):
                self.client.draft = t.DraftMessage('alpha', NOW, reply_to=t.InputReplyToMessage(root))
                for expected, value in (('alpha', 'b📱'), ('b📱', '')):
                    self.assertEqual(await self.call(own, topic_id=root), {'text': expected})
                    self.assertEqual(await self.call(own, topic_id=root, action='set', expected=expected, text=value),
                                     {'text': value})
                    call = self.client.requests[-1]
                    self.assertIsInstance(call, f.messages.SaveDraftRequest)
                    self.assertEqual(call.reply_to.reply_to_msg_id, root)
                    self.assertIsNone(call.reply_to.top_msg_id)
            self.assertEqual(self.phone.open_peer, 123)
        self.assertEqual(self.phone.receive_draft.call_count, 4)

    async def test_formatted_attachment_reply_effect_and_rich_drafts_never_leave_the_server(self):
        for own in (False, True):
            for rich in (dict(entities=[t.MessageEntityBold(0, 3)]), dict(media=t.InputMediaEmpty()),
                         dict(reply_to=t.InputReplyToMessage(8)), dict(effect=12), dict(no_webpage=True),
                         dict(reply_to=t.InputReplyToMessage(7, quote_text='x')), dict(rich_message=object())):
                self.client.draft = t.DraftMessage('alpha', NOW, **rich)
                self.assertEqual(await self.call(own), {'protected': True})
                self.assertEqual(await self.call(own, action='set', expected='alpha', text=''), {'protected': True})
        self.assertFalse(any(isinstance(r, f.messages.SaveDraftRequest) for r in self.client.requests))

    async def test_changed_text_pending_and_unresolved_phone_files_do_not_get_overwritten(self):
        for own in (True, False):
            self.assertEqual(await self.call(own, action='set', text='', expected='older'), {'conflict': True})
        for item in ({'files': ['expired']}, {'reply': 32}, {'formats': [[0, 2]]}, {'custom': [[3, 5]]}):
            self.phone._thread_record.return_value = item
            self.assertEqual(await self.call(False, action='set', text='', expected='alpha'), {'protected': True})
        self.phone._thread_record.return_value = {'text': 'alpha', 'pending': True}
        self.assertEqual(await self.call(False), {'conflict': True})
        self.phone.receive_draft.assert_not_called()

    async def test_scope_and_lock_rechecked_before_writes(self):
        for own in (True, False):
            for change in (dict(account='old'), dict(topic_id=True), dict(peer=-2_000_000_000_001),
                           dict(topic_id=None), dict(action='set', text='a' * 4097, expected='alpha')):
                with self.assertRaises((ValueError, PermissionError)):
                    await self.call(own, **change)
        self.client.after = lambda: setattr(self.phone, 'locked', True)
        with self.assertRaises((PermissionError, ValueError)):
            await self.call(False, action='set', text='', expected='alpha')
        self.assertFalse(any(isinstance(r, f.messages.SaveDraftRequest) for r in self.client.requests))
        self.assertIn('error', await self.call(False))

    async def test_both_modes_walk_older_polls_wrap_and_only_mark_explicitly(self):
        self.client.polls = [poll(800), poll(2)]
        for own in (True, False):
            self.client.requests.clear()
            for position in (800, 2, 800):
                page = await self.call(own, op='poll_votes', action='next', count=2)
                self.assertEqual(page['id'], position)
                self.assertEqual(page['last'], position == 2)
                self.assertEqual(page['poll']['question'], '¿Sí?')
                self.assertEqual(page['poll']['answers'][0], {'text': 'Sí', 'votes': 3})
            self.assertTrue(all(isinstance(r, f.messages.GetUnreadPollVotesRequest) for r in self.client.requests))
            self.assertEqual((await self.call(own, op='poll_votes', action='all'))['count'], 0)
            self.assertIsInstance(self.client.requests[-1], f.messages.ReadPollVotesRequest)
            self.assertEqual(self.client.requests[-1].top_msg_id, 7)
            self.assertEqual(self.phone.open_peer, 123)
        self.assertEqual(self.phone.chats[0].unread_poll_votes, 6)
        self.assertFalse(hasattr(self.backend, '_poll_offsets'))

    async def test_poll_marks_revalidate_owner_after_entity_resolution(self):
        async def change_owner(peer):
            self.phone.locked = True
            return t.InputPeerChannel(141, 1)
        self.client.get_input_entity = change_owner
        with self.assertRaises((ValueError, PermissionError)):
            await self.call(False, op='poll_votes', action='all')
        self.assertEqual(self.client.requests, [])

    async def test_mismatched_topic_and_empty_page_never_offer_marking(self):
        self.client.polls = [poll(82, 8)]
        with self.assertRaises(ValueError):
            await self.call(False, op='poll_votes', action='next')
        self.client.polls.clear()
        page = await self.call(False, op='poll_votes', action='next')
        self.assertIsNone(page['id'])
        self.assertNotIn('last', page)
        self.assertFalse(any(isinstance(r, f.messages.ReadPollVotesRequest) for r in self.client.requests))

    async def test_plain_chat_and_protected_messages(self):
        self.client.group.forum = False
        self.client.polls = [poll(7, 1)]
        for own in (True, False):
            async def get():
                return await self.call(own, op='poll_votes', topic_id=None, action='next')
            self.assertEqual((await get())['id'], 7)
            self.assertIsNone(self.client.requests[-1].top_msg_id)
            for item, name in ((self.client.group, 'noforwards'), (self.client.polls[0], 'noforwards'),
                               (self.client.polls[0], 'ttl_period')):
                setattr(item, name, 5)
                with self.assertRaises(PermissionError):
                    await get()
                setattr(item, name, None)
            with self.assertRaises(PermissionError):
                await self.call(own, op='poll_votes', action='all', topic_id=7)
        self.assertFalse(any(isinstance(r, f.messages.ReadPollVotesRequest) for r in self.client.requests))


class WatchCloudPackaging(TestCase):
    def test_watch_bundle_and_accessible_explicit_controls(self):
        root = Path(__file__).resolve().parents[1]
        script = (root / 'tools/add_watch_target.py').read_text()
        self.assertIn("'unread_poll_votes'", script)
        self.assertIn("'watch_cloud.py'", script)
        views = (root / 'watch/TGASCIIWatch/Views.swift').read_text()
        self.assertIn('if topic.has_draft == true', views)
        self.assertIn('draftChanged?(!remote.isEmpty)', views)
        self.assertIn('LongPressGesture()', views)
        self.assertIn('confirm = result.last == true', views)
        self.assertIn('if let topic { return topic.badges.pollVotes ?? 0 }', views)
        self.assertIn('["action": "set", "expected": original, "text": value]', views)
