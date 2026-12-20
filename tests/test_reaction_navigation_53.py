"""Desktop receipts on synthetic messages. No Telegram sessions or live network."""
import asyncio
import sys
import tkinter as tk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.reaction_navigation import ReactionNavigator, center_reaction, update_count, visible_pending


class NavigationTests(TestCase):
    def setUp(self):
        self.chat = NS(id=51, unread_reactions=6)
        self.rows = [NS(id=i, unseen_reaction=(i % 2 == 0)) for i in range(1, 21)]
        self.view = NS(ui_account='qa', active=51, messages=self.rows, demo=False, chats=[self.chat],
                       service=NS(backend=object()), preferences=NS(values={'bubbles': True}))

    def test_scoped_updates_and_visible_reactions_only(self):
        self.view.topic = dict(unread_reactions=3)
        visible = visible_pending(self.view, [4, 5, 6])
        self.assertEqual(visible, (4, 6))
        update_count(self.view, self.chat, 3, 1, 'seen', visible)
        self.assertEqual(self.view.topic['unread_reactions'], 1)
        self.assertEqual(self.chat.unread_reactions, 4)
        self.assertEqual(visible_pending(self.view, [2, 4, 6, 8]), (2, 8))
        update_count(self.view, self.chat, 1, 0, 'all', ())
        self.assertEqual(self.chat.unread_reactions, 3)
        self.assertEqual(visible_pending(self.view, range(1, 21)), ())

    def test_tall_message_reaction_must_actually_appear(self):
        canvas = self.view.bubble_view = Mock()
        self.view._canvas_chat_view = True
        canvas.bbox.return_value = (10, 990, 50, 1010)
        canvas.canvasy.side_effect = lambda value: value
        canvas.winfo_height.return_value = 400
        canvas.cget.return_value = '0 0 400 1600'
        self.assertEqual(visible_pending(self.view, [2]), ())
        self.assertTrue(center_reaction(self.view, 2))
        canvas.yview_moveto.assert_called_once_with(.5)
        canvas.canvasy.side_effect = lambda value: value + 800
        self.assertEqual(visible_pending(self.view, [2]), (2,))

    def test_jump_excludes_intermediate_messages_and_stale_account(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.view.root = root
        self.view.chat_visible = lambda: False
        nav = ReactionNavigator(self.view, root)
        nav.sync()
        self.assertEqual(nav.count, 6)
        self.assertFalse(nav.focused())
        nav.focused = lambda: True
        requests = []
        def submit(coro, success, failure):
            requests.append((asyncio.run(coro), success))
        self.view.worker = NS(submit=submit)
        self.view.chat_visible = lambda: False
        action = AsyncMock(side_effect=[dict(count=6, id=12), dict(count=5, id=None), dict(count=0, id=None)])
        with patch.dict(sys.modules, {'tg_ascii.unread_reactions': NS(action=action)}), \
             patch('tg_ascii.reaction_navigation.center_reaction', return_value=True), \
             patch('tg_ascii.reaction_navigation.visible_message_ids', side_effect=[[2, 4], [10, 12, 14]]):
            nav.request('next')
            result, callback = requests.pop()
            callback(result)
            nav.check()
            self.assertEqual(action.await_count, 1)
            nav.check()
            self.assertEqual(action.await_args.kwargs['ids'], (12,))
            result, callback = requests.pop()
            callback(result)
            self.assertEqual(self.chat.unread_reactions, 5)
            self.assertFalse(self.rows[11].unseen_reaction)
            self.assertTrue(self.rows[9].unseen_reaction)
            self.assertTrue(self.rows[13].unseen_reaction)
            nav.request('all')
            result, callback = requests.pop()
            self.view.ui_account = 'other'
            callback(result)
            self.assertEqual(self.chat.unread_reactions, 5)
            self.assertTrue(self.rows[9].unseen_reaction)
