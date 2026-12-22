"""3.5 (11): the desktop Stories tab groups accounts, offers only the actions Telegram allows on the
selected story, and ignores answers that arrive after the account changed."""
import asyncio
import time
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii import desktop_stories
from tg_ascii.desktop_stories import StoriesTab
from tg_ascii.i18n import get_language, set_language


def story(ident, **extra):
    row = {'id': ident, 'kind': 'photo', 'caption': '', 'date': time.time() - 120, 'expires': time.time() + 3600,
           'reaction': None, 'own': False, 'pinned': False, 'noforwards': False, 'public': True,
           'close_friends': False, 'edited': False, 'views': None, 'reactions_count': None, 'reactions': []}
    row.update(extra)
    return row


def groups():
    return [
        {'peer': 99, 'name': 'Yo', 'own': True, 'kind': 'user', 'username': '', 'unread': False, 'read_max': 0,
         'hidden': False, 'stories': [story(5, own=True, views=12, reactions=[{'emoji': '❤️', 'count': 2}])]},
        {'peer': 14, 'name': 'Ana', 'own': False, 'kind': 'user', 'username': '', 'unread': True, 'read_max': 1,
         'hidden': False, 'stories': [story(1), story(2, caption='Hola', reaction='🔥')]},
        {'peer': -1001, 'name': 'Canal', 'own': False, 'kind': 'channel', 'username': 'canal', 'unread': False,
         'read_max': 4, 'hidden': False, 'stories': [story(4, noforwards=True)]},
    ]


class DesktopStoriesTabTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(set_language, get_language())
        set_language('en')
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(self.root.destroy)
        page = ttk.Frame(self.root)
        page.pack()
        self.pending = []
        self.app = SimpleNamespace(ui_account='qa', service=SimpleNamespace(backend=SimpleNamespace(client=object())),
                                   new_story=Mock(), status=Mock(), show_error=Mock(), root=self.root,
                                   call=lambda coro, done, status=None: self.pending.append((coro, done)))
        self.tab = StoriesTab(self.app, page)
        self.addCleanup(lambda: [entry[0].close() for entry in self.pending])

    def deliver(self):
        coro, done = self.pending.pop(0)
        done(asyncio.run(coro))
        self.root.update()

    def load(self):
        with patch('tg_ascii.advanced_features.feature_enabled', return_value=True), \
                patch.object(desktop_stories.actions, 'list_stories', AsyncMock(return_value=groups())):
            self.tab.load()
            self.deliver()

    def select(self, iid):
        self.tab.tree.selection_set(iid)
        self.root.update()
        return self.tab.update_actions()

    def test_groups_new_marks_and_summary(self):
        self.load()
        self.assertEqual(self.tab.tree.get_children(), ('g99', 'g14', 'g-1001'))
        self.assertEqual(self.tab.tree.get_children('g14'), ('s14:1', 's14:2'))
        self.assertTrue(self.tab.tree.item('g14', 'text').startswith('● '))
        self.assertTrue(self.tab.tree.item('s14:2', 'text').startswith('● '))
        self.assertFalse(self.tab.tree.item('s14:1', 'text').startswith('● '))
        self.assertIn('🔥', self.tab.tree.item('s14:2', 'values')[1])
        self.assertIn('12', self.tab.tree.item('s99:5', 'values')[1])
        self.assertEqual(self.tab.summary.cget('text'), '1 new')

    def test_actions_follow_what_telegram_allows(self):
        self.load()
        own = self.select('s99:5')
        self.assertEqual({k for k, v in own.items() if v}, {'view', 'share', 'copy_link', 'viewers', 'toggle_pinned', 'delete'})
        self.assertTrue(self.tab.react_button.instate(['disabled']))
        person = self.select('s14:2')
        self.assertEqual({k for k, v in person.items() if v}, {'view', 'reply', 'share', 'open_chat', 'toggle_hidden', 'report'})
        self.assertTrue(self.tab.react_button.instate(['!disabled']))
        channel = self.select('s-1001:4')
        self.assertEqual({k for k, v in channel.items() if v}, {'view', 'copy_link', 'open_chat', 'toggle_hidden', 'report'})

    def test_reaction_updates_the_row(self):
        self.load()
        self.select('s14:1')
        with patch.object(desktop_stories.actions, 'react', AsyncMock(return_value={'reaction': '❤️'})) as react:
            self.tab.react('❤️')
            self.deliver()
        react.assert_awaited_once()
        self.assertEqual(react.await_args.args[1:], (14, 1, '❤️'))
        self.assertIn('❤️', self.tab.tree.item('s14:1', 'values')[1])
        self.assertEqual(self.tab.tree.selection(), ('s14:1',))

    def test_answers_for_another_account_are_ignored(self):
        with patch('tg_ascii.advanced_features.feature_enabled', return_value=True), \
                patch.object(desktop_stories.actions, 'list_stories', AsyncMock(return_value=groups())):
            self.tab.load()
            self.app.ui_account = 'other'
            self.deliver()
        self.assertFalse(self.tab.loaded)
        self.assertEqual(self.tab.tree.get_children(), ())

    def test_demo_or_disconnected_account_explains_itself(self):
        self.app.service.backend = SimpleNamespace(client=None)
        with patch('tg_ascii.advanced_features.feature_enabled', return_value=True):
            self.tab.load()
        self.assertFalse(self.pending)
        self.app.show_error.assert_called_once()


if __name__ == '__main__':
    unittest.main()
