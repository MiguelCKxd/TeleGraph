"""Exercise the production TL serializer and backend without an authenticated session."""
import asyncio
import unittest
from datetime import datetime, timezone

from telethon import TelegramClient, types as t, functions as f
from tg_ascii import saved_dialogs as saved
from tg_ascii.backend import TelegramBackend

rpc = f.messages
ME, SOURCE = 101, 109


def message(mid, text='Notes', peer=ME):
    return t.Message(mid, t.PeerUser(peer), datetime.now(timezone.utc), message=text)


class Client(TelegramClient):
    def __init__(self):
        super().__init__(None, 1, 'offline')
        self._mb_entity_cache.set_self_user(ME, False, 10)
        self.requests = []
        self.rows = {i: message(i) for i in range(1, 7)}

    async def get_input_entity(self, peer):
        if type(peer) is int:
            return t.InputPeerUser(peer, 123)
        return peer

    async def get_messages(self, peer, ids=None):
        return self.rows[ids]

    async def __call__(self, request, *args, **kwargs):
        await request.resolve(self, __import__('telethon').utils)
        bytes(request)
        self.requests.append(request)
        if isinstance(request, rpc.GetPinnedSavedDialogsRequest):
            return t.messages.SavedDialogs([t.SavedDialog(t.PeerUser(SOURCE), 6, True)],
                                           [self.rows[6]], [], [t.User(SOURCE, first_name='Elena')])
        if isinstance(request, rpc.GetSavedDialogsRequest):
            entries = [t.SavedDialog(t.PeerUser(ME), 5), t.SavedDialog(t.PeerUser(saved.HIDDEN), 4)]
            return t.messages.SavedDialogsSlice(5, entries, [self.rows[5], self.rows[4]], [],
                                                [t.User(saved.HIDDEN, first_name='Must not appear')])
        if isinstance(request, (rpc.GetHistoryRequest, rpc.GetSavedHistoryRequest, rpc.SearchRequest)):
            return t.messages.MessagesSlice(count=7, messages=[self.rows[5], self.rows[3], message(2, peer=555),
                                                               t.MessageEmpty(1,t.PeerUser(ME))], topics=[], chats=[], users=[])
        if isinstance(request, rpc.GetSavedReactionTagsRequest):
            return t.messages.SavedReactionTags([t.SavedReactionTag(t.ReactionEmoji('📚'), 1, 'Study')], 1)
        if isinstance(request, rpc.GetDefaultTagReactionsRequest):
            return t.messages.Reactions(2, [t.ReactionEmoji('🌱'), t.ReactionCustomEmoji(99999999999999999)])
        if isinstance(request, rpc.SendReactionRequest):
            await asyncio.sleep(.002)
            counts = [t.ReactionCount(item, 1, chosen_order=i) for i, item in enumerate(request.reaction)]
            self.rows[request.msg_id].reactions = t.MessageReactions(counts, reactions_as_tags=True)
            return t.Updates([], [], [], datetime.now(timezone.utc), 1)
        return True


class SavedDialogs(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = Client()
        self.backend = TelegramBackend(self.client)
        self.backend.account_profile.remember(t.User(ME, is_self=True, premium=True))
        self.events = []
        self.backend.on_change = lambda kind, payload: self.events.append(kind)

    async def test_origins_cursor_and_privacy(self):
        data = await saved.saved_dialogs(self.backend)
        self.assertEqual([row['id'] for row in data['dialogs']], [SOURCE, ME, saved.HIDDEN])
        self.assertTrue(data['dialogs'][0]['pinned'])
        self.assertTrue(data['dialogs'][1]['self'])
        self.assertTrue(data['dialogs'][2]['anonymous'])
        self.assertNotIn('Must not appear', str(data))
        self.assertEqual(len(self.client.requests), 2)
        again = await saved.saved_dialogs(self.backend, data['next'])
        self.assertFalse(again['next'])
        self.assertTrue(self.client.requests[-1].exclude_pinned)
        self.assertEqual(self.client.requests[-1].offset_id, 4)
        self.assertEqual(len(self.client.requests), 3)

    async def test_history_in_self_only(self):
        for peer, kind in [(None, rpc.GetHistoryRequest), (SOURCE, rpc.GetSavedHistoryRequest)]:
            data = await saved.saved_history(self.backend, peer)
            self.assertIsInstance(self.client.requests[-1], kind)
            self.assertEqual([x['message'].id for x in data['messages']], [5, 3])
            self.assertEqual(data['me'], ME)
            self.assertEqual(data['next'], 0)  # MessageEmpty(1) already reached the end
        data = await saved.saved_history(self.backend, SOURCE, offset=4, query='Notes', tags=['📚','99999999999999999'])
        request = self.client.requests[-1]
        self.assertIsInstance(request, rpc.SearchRequest)
        self.assertIsInstance(request.peer, t.InputPeerSelf)
        self.assertEqual(request.saved_peer_id.user_id, SOURCE)
        self.assertEqual(request.saved_reaction[1].document_id, 99999999999999999)
        self.assertEqual([x['message'].id for x in data['messages']], [3])

    async def test_private_pin_order_never_forces_deletion(self):
        await saved.saved_pin(self.backend, SOURCE, True)
        await saved.saved_order(self.backend, [ME, SOURCE])
        self.assertIsInstance(self.client.requests[0], rpc.ToggleSavedDialogPinRequest)
        self.assertIsInstance(self.client.requests[-1], rpc.ReorderPinnedSavedDialogsRequest)
        self.assertFalse(self.client.requests[-1].force)
        self.assertEqual(self.events, ['saved_changed']*2)
        with self.assertRaises(ValueError):
            await saved.saved_order(self.backend, [SOURCE, SOURCE])

    async def test_concurrent_tags_and_normal_reaction_preserve_the_others(self):
        values = ['📚','99999999999999999']
        await asyncio.gather(*(saved.saved_tag(self.backend, 3, v, True) for v in values))
        result = await saved.saved_message_tags(self.backend, 3)
        self.assertEqual(result['saved_tags'], values)
        self.assertEqual(self.events.count('edit'), 2)
        before = len(self.client.requests)
        await saved.saved_tag(self.backend, 3, '📚', True)
        self.assertEqual(len(self.client.requests), before)
        row = await self.backend.react(ME, 3, '📚')
        self.assertEqual(row.saved_tags, (values[1],))
        self.assertFalse(row.legacy_reactions)
        self.assertEqual((await saved.saved_tag(self.backend, 3, values[1], False))['saved_tags'], [])

    async def test_unrelated_chats_and_old_reactions_are_not_converted(self):
        self.client.rows[3].reactions = t.MessageReactions([t.ReactionCount(t.ReactionEmoji('👍'),1,chosen_order=0)])
        self.assertTrue(self.backend.message(self.client.rows[3]).legacy_reactions)
        for enabled in (True, False):
            with self.assertRaises(ValueError):
                await saved.saved_tag(self.backend, 3, '🌱', enabled)
        self.client.rows[3].peer_id = t.PeerUser(SOURCE)
        with self.assertRaises(ValueError):
            await saved.saved_tag(self.backend, 3, '🌱', True)
        self.assertFalse(self.client.requests)

    async def test_non_premium_reads_and_no_mutation(self):
        self.backend.account_profile.remember(t.User(ME, is_self=True, premium=False))
        self.assertFalse((await saved.saved_tags(self.backend))['premium'])
        self.client.rows[1].reactions = t.MessageReactions([t.ReactionCount(t.ReactionEmoji('👍'),1,chosen_order=0)], reactions_as_tags=True)
        with self.assertRaises(ValueError):
            await self.backend.react(ME, 1, '👍')
        for action in (saved.saved_tag(self.backend, 1, '🌱', True),
                       saved.saved_tag_title(self.backend, '🌱','A'),
                       saved.saved_history(self.backend, tags=['🌱'])):
            with self.assertRaises(ValueError):
                await action
        self.assertFalse(self.client.requests)
        self.assertTrue((await saved.saved_history(self.backend, SOURCE))['messages'])

    async def test_catalogue_is_account_bound_and_invalidates_on_updates(self):
        data = await saved.saved_tags(self.backend)
        self.assertEqual(data['defaults'][-1], '99999999999999999')
        self.assertEqual(data['tags'][0]['title'], 'Study')
        await saved.saved_tags(self.backend)
        self.assertEqual(len(self.client.requests), 2)
        await self.backend.account_event(t.UpdateSavedReactionTags())
        await saved.saved_tags(self.backend)
        self.assertEqual(len(self.client.requests), 3)
        await saved.saved_tag_title(self.backend, '📚', 'New')
        await saved.saved_tag_title(self.backend, '📚', '')
        self.assertIsNone(self.client.requests[-1].title)
        with self.assertRaises(ValueError):
            await saved.saved_tag_title(self.backend,'📚','a'*13)
        await self.backend.account_event(t.UpdatePinnedSavedDialogs())
        self.assertEqual(self.events, ['saved_changed'] * 4)

    async def test_separate_clients_refresh_saved_state_from_updates(self):
        # Two separate account caches consuming raw updates from a synthetic shared server.
        class Server:
            tags = [t.SavedReactionTag(t.ReactionEmoji('📚'), 1, 'Study'),
                    t.SavedReactionTag(t.ReactionEmoji('🌱'), 8, 'Plants')]

        class Session(Client):
            async def __call__(self, request, *args, **kwargs):
                response = await super().__call__(request, *args, **kwargs)
                if isinstance(request, rpc.UpdateSavedReactionTagRequest):
                    Server.tags = [t.SavedReactionTag(row.reaction, row.count, request.title)
                                   if row.reaction == request.reaction else row for row in Server.tags]
                if isinstance(request, rpc.GetSavedReactionTagsRequest):
                    return t.messages.SavedReactionTags(Server.tags[:], 1)
                return response

        first, second = [TelegramBackend(Session()) for _ in range(2)]
        for backend in [first, second]:
            backend.account_profile.remember(t.User(ME, is_self=True, premium=True))
            data = await saved.saved_tags(backend)
            self.assertEqual([x['title'] for x in data['tags']], ['Plants','Study'])
            self.assertNotIn('🌱', data['defaults'])
        for writer, reader, title in [(first, second, 'Garden'), (second, first, '')]:
            await saved.saved_tag_title(writer, '🌱', title)
            self.assertNotEqual((await saved.saved_tags(reader))['tags'][0]['title'], title)
            await reader.account_event(t.UpdateSavedReactionTags())
            self.assertEqual((await saved.saved_tags(reader))['tags'][0]['title'], title)
            self.assertEqual((await saved.saved_tags(writer))['tags'][0]['title'], title)

    async def test_short_update_only_for_own_dialog(self):
        for peer in (SOURCE, ME):
            await self.backend.account_event(t.UpdateShortMessage(1, peer, 'note', 1, 1, datetime.now(timezone.utc), out=True))
        self.assertEqual(self.events, ['saved_changed'])
        self.assertFalse(self.client.requests)

    async def test_final_partial_slice_no_extra_fetch(self):
        class LastPage(Client):
            async def __call__(self, request, *args, **kwargs):
                if isinstance(request, rpc.GetSavedDialogsRequest):
                    return t.messages.SavedDialogsSlice(41, [t.SavedDialog(t.PeerUser(ME),1)], [self.rows[1]], [], [])
                return t.messages.MessagesSlice(count=41, offset_id_offset=40, messages=[self.rows[3]],
                                                topics=[], chats=[], users=[])
        backend = TelegramBackend(LastPage())
        backend.account_profile.remember(t.User(ME, is_self=True, premium=True))
        self.assertFalse((await saved.saved_dialogs(backend,'10:2:101'))['next'])
        self.assertFalse((await saved.saved_history(backend, offset=4))['next'])

    async def test_no_network_for_bad_input_or_background_events(self):
        for action in (saved.saved_dialogs(self.backend, 'bad'),
                       saved.saved_pin(self.backend, 0, True), saved.saved_history(self.backend, offset=-1),
                       saved.saved_tag(self.backend, 1, '0', True)):
            with self.assertRaises(ValueError):
                await action
        saved.update(self.backend, t.UpdateNewMessage(message(55,peer=555),1,1))
        self.assertFalse(self.events)
        saved.update(self.backend, t.UpdateNewMessage(message(55),1,1))
        self.assertEqual(self.events, ['saved_changed'])
        self.assertFalse(self.client.requests)
