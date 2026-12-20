from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest

from tg_ascii.desktop_list_heading import heading_info, status_changed
from tg_ascii.preferences import Preferences


class DesktopHeading(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = folder.name
        self.preferences = Preferences(self.path)
        self.user = NS(id=11, emoji_status=NS(document_id=101, until=None))
        backend = NS(account_profile=NS(user=self.user))
        service = NS(labels={'a':'Name'}, entries={'a': {'user_id': 11}}, backend=backend)
        self.app = NS(service=service, preferences=self.preferences, stage='ready', ui_account='a')

    def test_saved_design_carries_heading_preferences_without_identity(self):
        from tg_ascii.interface_store import appearance, validate_layout
        values = {'list_title_mode': 'custom', 'list_title': 'Chats', 'list_status': False,
                  'chat_top_gradient': True, 'separator_intensity': 88}
        exported = appearance({**values, 'emoji_status': 42, 'account_aliases': {'a': 'Name'}})
        self.assertEqual(exported, values)
        self.assertEqual(validate_layout({'appearance': exported})['appearance'], values)

    def test_title_modes_are_reversible(self):
        prefs = self.preferences
        self.assertFalse(prefs.values['chat_top_gradient'])
        prefs.save({'list_title_mode':'custom', 'list_title':'   My\nTitle  ', 'chat_top_gradient':True})
        self.assertEqual(heading_info(self.app)[:2], ('My Title', 101))
        prefs.save({'list_title_mode':'account', 'account_aliases':{'a':'Alias'}})
        self.assertEqual(heading_info(self.app)[:2], ('Alias', 101))
        stored = Preferences(self.path).values
        self.assertEqual(stored['list_title'], 'My Title')
        self.assertTrue(stored['chat_top_gradient'])
        prefs.save({'list_title_mode':'app', 'app_display_name':'Brand', 'list_status':False})
        self.assertEqual(heading_info(self.app)[:2], ('Brand', None))

    def test_mismatched_updates_removed_badges_and_expiry(self):
        status_changed(self.app, 'b', 11, None)
        status_changed(self.app, 'a', 13, None)
        self.assertEqual(heading_info(self.app)[1], 101)
        self.user.emoji_status.until = datetime.now(timezone.utc) - timedelta(seconds=2)
        self.assertIsNone(heading_info(self.app)[1])
        status_changed(self.app, 'a', 11, NS(document_id=502, until=None))
        self.assertEqual(heading_info(self.app)[1], 502)
        self.app._app_locked = True
        self.assertIsNone(heading_info(self.app)[1])
        self.app._app_locked = False
        status_changed(self.app, 'a', 11, None)
        self.assertIsNone(heading_info(self.app)[1])
