"""Wear OS 5.2 links, emoji clusters, greeting ownership and empty chat race."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from tg_ascii_watch.app import TgAsciiWatch, bot_link, chat_rows, watch_emoji_size


class Wear52Tests(TestCase):
    def test_only_a_public_main_app_link_is_offered(self):
        chat = dict(id=9, name='Demo', kind='bot', bot_has_main_app=True,
                    bot_username='test_bot', bot_active_users=121, verified=True)
        self.assertEqual(bot_link(chat), 'https://t.me/test_bot?startapp')
        self.assertIn('121', chat_rows([chat])[0][1])
        for bad in [dict(kind='user'), dict(bot_has_main_app=False), dict(bot_username='bot?start=xx'),
                    dict(bot_username='foo@example.com'), dict(bot_username=None)]:
            self.assertIsNone(bot_link(dict(chat, **bad)))

    def test_emoji_cluster_sizing(self):
        one = watch_emoji_size(dict(text='👍'))
        for cluster in ('👍🏾', '🧑‍🍳', '🇪🇸', '1️⃣', '❤️'):
            self.assertEqual(watch_emoji_size(dict(text=cluster)), one)
        self.assertGreater(one, watch_emoji_size(dict(text='😀😁😅')))
        self.assertEqual(watch_emoji_size(dict(text='9:30 🥰')), 0)
        self.assertEqual(watch_emoji_size(dict(text='🥰', formats=[[0, 2, 'bold']])), 0)

    def test_greeting_is_sent_at_most_once_to_the_open_chat(self):
        app = SimpleNamespace(navigation=45, active_account='mock', open_peer=5, screen='chat', messages=[],
                              outbox=[], chat_ready=True, _intro_busy=False, run=Mock())
        for owner, peer, navigation in [('other', 5, 45), ('mock', 8, 45), ('mock', 5, 44)]:
            TgAsciiWatch.send_greeting(app, owner, peer, navigation, '33')
        app.run.assert_not_called()
        for _ in range(2):
            TgAsciiWatch.send_greeting(app, 'mock', 5, 45, '33')
        app.run.assert_called_once()
        self.assertEqual(app.run.call_args.kwargs['peer'], 5)

    def test_open_response_does_not_replace_a_fresh_history(self):
        app = SimpleNamespace(navigation=0, active_account='mock', screen='chats', loop=Mock(),
                              core=SimpleNamespace(account='mock', locked=False), run=Mock(), show_chat=Mock())
        TgAsciiWatch.open_chat(app, {'id': 5, 'name': 'Alice', 'kind': 'user'})
        app.messages = [{'id': 123, 'text': 'New message'}]
        app.history_loaded = True
        app.run.call_args.kwargs['done']({'messages': []})
        self.assertEqual(app.messages[0]['id'], 123)
