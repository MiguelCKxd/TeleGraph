import unittest
from telethon import types
from tg_ascii.i18n import set_language, get_language
from tg_ascii.telegram_actions import peer_activity


class BotUsers(unittest.TestCase):
    def test_only_bots_with_a_count(self):
        self.addCleanup(set_language, get_language())
        set_language('es')
        user = types.User(id=1, bot=True, bot_active_users=7711215)
        self.assertEqual(peer_activity(user), '7.711.215 usuarios al mes')
        set_language('en')
        self.assertEqual(peer_activity(user), '7,711,215 monthly users')
        user.bot_active_users = None
        self.assertEqual(peer_activity(user), 'Bot')
        user.bot = False
        user.bot_active_users = 2
        self.assertNotIn('monthly', peer_activity(user))
