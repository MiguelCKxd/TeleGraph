from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from tg_ascii_watch.app import TgAsciiWatch


class WearChatRowsTests(TestCase):
    def setUp(self):
        self.opened = []
        self.rows = []
        self.pages = 0
        self.keys = []

        def page(*children, key=None):
            self.rows = list(children[6:])  # logo, name, News, Stories, logos, accents
            self.pages += 1
            self.keys.append(key)
            self.view._page_reused = len(self.keys) > 1 and self.keys[-2] == key

        self.view = SimpleNamespace(core=SimpleNamespace(connection='online'), screen=None, active_account='a', stage='ready',
                                    display_name='TeleGraph', chats=[], open_news=None, open_stories=None, show_logos=None,
                                    show_accents=None, logo_row=lambda: 'logo', colour=lambda c: c,
                                    label=Mock(), button=lambda title, action, **style: (title, action, style),
                                    page=page, open_chat=self.opened.append)
        for method in ('show_chats', 'open_list_chat', 'update_chat_list', 'chat_list_context', 'saved_position'):
            setattr(self.view, method, getattr(TgAsciiWatch, method).__get__(self.view))
        self.chats = [{'id': i, 'name': f'Chat {i}'} for i in range(45)]
        self.view.chats = self.chats
        self.view.show_chats()

    def update(self, chats):
        TgAsciiWatch.on_event(self.view, {'type': 'chats', 'account': self.view.active_account, 'data': chats})

    def test_no_rebuild_for_hidden_changes_but_tap_resolves_latest_chat(self):
        callback = self.rows[0][1]
        replacement = dict(self.chats[0], kind='group', forum=True)
        self.update([replacement, *self.chats[1:40], dict(self.chats[40], unread=12), *self.chats[41:]])
        self.assertEqual(self.pages, 1)
        callback()
        self.assertIs(self.opened[-1], replacement)
        self.view.active_account = 'b'
        callback()
        self.assertEqual(len(self.opened), 1)

    def test_visible_counters_order_language_and_connection_invalidate(self):
        with patch('tg_ascii.i18n.get_language', return_value='es'):
            self.update([dict(self.chats[0], unread=4), *self.chats[1:]])
            self.assertEqual(self.rows[0][0], 'Chat 0  [4]')
            first, second, *rest = self.view.chats
            self.update([second, first, *rest])
            self.assertEqual(self.rows[0][0], 'Chat 1')
            self.assertEqual(self.pages, 3)
        with patch('tg_ascii.i18n.get_language', return_value='uk'):
            self.update(self.view.chats)
            self.view.core.connection = 'offline'
            self.update(self.view.chats)
        self.assertEqual(self.pages, 5)

    def test_single_zero_unread_update_and_archiving(self):
        updated = dict(self.chats[0], last_message='Hidden in list')
        TgAsciiWatch.on_event(self.view, {'type': 'chat', 'data': updated})
        self.assertEqual(self.pages, 1)
        self.rows[0][1]()
        self.assertIs(self.opened[-1], updated)
        TgAsciiWatch.on_event(self.view, {'type': 'chat', 'data': dict(updated, archived=True)})
        self.assertEqual(self.pages, 2)
        self.assertEqual(self.rows[0][0], 'Chat 1')

    def test_patched_row_keeps_its_place_and_its_scroll_view(self):
        # 5.1: the core patches a row in place (opened here, read on the phone): the counter goes,
        # the row does not move and the list is drawn again in the same scroll view.
        unread = [dict(self.chats[0]), dict(self.chats[1], unread=3), *self.chats[2:]]
        self.update(unread)
        self.assertEqual(self.rows[1][0], 'Chat 1  [3]')
        TgAsciiWatch.on_event(self.view, {'type': 'chat_patch', 'account': 'a', 'data': dict(self.chats[1], unread=0)})
        self.assertEqual([row[0] for row in self.rows[:3]], ['Chat 0', 'Chat 1', 'Chat 2'])
        self.assertEqual(self.keys[-1], ('chats', 'a'))
        self.assertTrue(self.view._page_reused)
        TgAsciiWatch.on_event(self.view, {'type': 'chat_patch', 'account': 'a', 'data': {'id': 999, 'name': 'Archived'}})
        self.assertNotIn(999, [chat['id'] for chat in self.view.chats])
