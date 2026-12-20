"""Simulate delayed Telegram replies without a session or message sends."""
import asyncio
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon import functions
from tg_ascii.unread_reactions import action
from tg_ascii_mobile.core import Core


class Navigation(IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = AsyncMock()
        self.backend = NS(client=self.client)
        self.client.get_input_entity.return_value = object()

    async def test_oldest_first_realign_after_remote_read(self):
        self.client.side_effect = [NS(count=2, messages=[]), NS(count=2, messages=[NS(id=4)])]
        result = await action(self.backend, 9, topic_id=5, count=10)
        self.assertEqual(result, dict(id=4, count=2))
        reqs = [x.args[0] for x in self.client.await_args_list]
        self.assertEqual([x.add_offset for x in reqs], [9, 1])
        self.assertTrue(all(isinstance(x, functions.messages.GetUnreadReactionsRequest)
                            and x.limit == 1 and x.top_msg_id == 5 for x in reqs))

    async def test_all_finishes_each_page_in_that_topic_only(self):
        self.client.side_effect = [NS(offset=3), NS(offset=0)]
        result = await action(self.backend, -1000000000009, 'all', topic_id=7, count=60)
        self.assertEqual(result['count'], 0)
        self.assertEqual(self.client.await_count, 2)
        for call in self.client.await_args_list:
            self.assertIsInstance(call.args[0], functions.messages.ReadReactionsRequest)
            self.assertEqual(call.args[0].top_msg_id, 7)

    async def test_seen_groups_deduplicated_and_channel_specific(self):
        for peer, kind in [(25, functions.messages), (-1000000000012, functions.channels)]:
            result = await action(self.backend, peer, 'seen', [3, 5, 3], count=8)
            self.assertEqual(result['count'], 6)
            req = self.client.await_args.args[0]
            self.assertIsInstance(req, kind.ReadMessageContentsRequest)
            self.assertEqual(req.id, [3, 5])

    def make_core(self):
        c = object.__new__(Core)
        c.accounts = NS(current='a', services={'a': NS(backend=self.backend)})
        c.locked = c.preview = c.in_background = False
        c.window_peers = set()
        c.open_peer = 25
        c.chats = []
        c.histories = {25: [NS(id=6, unseen_reaction=True), NS(id=5, unseen_reaction=False)]}
        c.dialog_badges()[25] = (2, 4)
        c.emit = Mock()
        return c

    async def test_scope_and_id_validation(self):
        c = self.make_core()
        for args in [dict(account='b'), dict(topic_id=7), dict(window_peer=26)]:
            c.open_discussion = None
            c.discussion_messages = {}
            with self.assertRaises(ValueError):
                await c.api_unread_reactions(25, 'all', **args)
        c.preview = True
        with self.assertRaises(ValueError):
            await c.api_unread_reactions(25, 'all')
        c.preview, c.in_background = False, True
        with self.assertRaises(PermissionError):
            await c.api_unread_reactions(25, 'seen', [6])
        c.in_background = False
        await c.api_unread_reactions(25, 'seen', [5, 192])
        self.client.assert_not_awaited()
        await asyncio.gather(*(c.api_unread_reactions(25, 'seen', [6]) for _ in range(3)))
        self.assertEqual(c.dialog_badges()[25], (2, 3))
        self.client.assert_awaited_once()

    async def test_queued_acknowledgement_stops_on_background(self):
        c = self.make_core()
        self.backend._reaction_gate = asyncio.Lock()
        async with self.backend._reaction_gate:
            pending = asyncio.create_task(c.api_unread_reactions(25, 'seen', [6]))
            await asyncio.sleep(0)
            self.assertFalse(pending.done())
            c.in_background = True
        with self.assertRaises(PermissionError):
            await pending
        self.client.assert_not_awaited()
        self.assertTrue(c.histories[25][0].unseen_reaction)
        self.assertEqual(c.dialog_badges()[25], (2, 4))

    async def test_failed_or_obsolete_result_never_clears_the_counter(self):
        c = self.make_core()
        self.client.side_effect = ConnectionError()
        with self.assertRaises(ConnectionError):
            await c.api_unread_reactions(25, 'seen', [6])
        self.assertTrue(c.histories[25][0].unseen_reaction)
        async def change_account(_):
            c.accounts.current = 'b'
            return NS(offset=0)
        self.client.side_effect = change_account
        with self.assertRaises(ValueError):
            await c.api_unread_reactions(25, 'all')
        self.assertEqual(self.backend.dialog_badges[25], (2, 4))

    async def test_topic_keeps_other_topics_and_mentions(self):
        c = self.make_core()
        c.open_discussion = ('a', 25, 7)
        c.discussion_messages = {6: NS(id=6, unseen_reaction=True)}
        self.backend._topic_reactions = {(25, 7): 2}
        self.client.return_value = NS(offset=0)
        await c.api_unread_reactions(25, 'all', topic_id=7)
        self.assertEqual(c.dialog_badges()[25], (2, 2))
        self.assertFalse(c.discussion_messages[6].unseen_reaction)
