"""4.3 point 23: each account's own notification settings under the app-wide ones, in the core, the push
registration and both apps' settings."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tg_ascii_mobile.account_notifications import NAMES, AccountNotifications

ROOT = Path(__file__).resolve().parents[1]
WORK, HOME = 'account', 'account2'


class AccountNotificationStore(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = AccountNotifications(self.root)

    def test_an_account_can_be_silent_while_another_notifies(self):
        self.store.set(WORK, 'notifications', False)
        app = {'notifications': True}
        self.assertFalse(self.store.effective('notifications', app, WORK))
        self.assertTrue(self.store.effective('notifications', app, HOME))
        # The app-wide switch stays the master one.
        self.assertFalse(self.store.effective('notifications', {'notifications': False}, HOME))

    def test_preview_sound_and_open_chat_per_account(self):
        self.store.set(HOME, 'notify_preview', False)
        self.store.set(HOME, 'notify_sound', False)
        self.store.set(WORK, 'notify_active', True)
        self.assertFalse(self.store.effective('notify_preview', {}, HOME))
        self.assertTrue(self.store.effective('notify_preview', {}, WORK))
        self.assertFalse(self.store.effective('notify_sound', {}, HOME))
        # «Notify for the open chat» follows the app-wide choice until the account makes its own.
        self.assertTrue(self.store.effective('notify_active', {'notify_active': False}, WORK))
        self.assertTrue(self.store.effective('notify_active', {'notify_active': True}, HOME))
        self.assertFalse(self.store.effective('notify_active', {}, HOME))

    def test_kept_between_launches_and_forgotten_with_the_account(self):
        self.store.set(WORK, 'notifications', False)
        again = AccountNotifications(self.root)
        self.assertEqual(again.own(WORK), {**NAMES, 'notifications': False})
        again.forget(WORK)
        self.assertEqual(AccountNotifications(self.root).own(WORK), NAMES)
        again.set(HOME, 'notify_sound', False)
        again.clear()
        self.assertEqual(AccountNotifications(self.root).values, {})

    def test_wrong_values_are_refused(self):
        with self.assertRaises(ValueError):
            self.store.set(WORK, 'language', True)
        with self.assertRaises(ValueError):
            self.store.set(WORK, 'notifications', 'no')
        bad = self.root / 'mobile' / 'account-notifications.json'
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_text('{"account": {"notifications": "no", "x": true}, "1": 3}', 'utf-8')
        self.assertEqual(AccountNotifications(self.root).values, {'account': {}})


class AccountNotificationWiring(TestCase):
    def read(self, name):
        return (ROOT / name).read_text(encoding='utf-8')

    def test_the_core_follows_each_account(self):
        core = self.read('src/tg_ascii_mobile/core.py')
        for check in ("if not self.notify_pref('notifications', key) or reading_here():",
                      "audible = policy['sound'] and self.notify_pref('notify_sound', key)",
                      "if audible and tone_file:",
                      "private = protected or not self.notify_pref('notify_preview', key)",
                      "if self.prefs and not self.notify_pref('notifications', key):",
                      "self.account_notify.forget(key)"):
            self.assertIn(check, core)
        self.assertIn("account_allows(core, 'notifications', key) and account_allows(core, 'notify_preview', key)",
                      self.read('src/tg_ascii_mobile/ios_notice_cache.py'))
        self.assertIn('core.account_notify.clear()', self.read('src/tg_ascii_mobile/settings_reset.py'))

    def test_both_apps_show_each_account(self):
        ios = self.read('native/ios/App/TGSettings.swift')
        self.assertIn('.toggle(key: "an:\\(key)|\\(name)"', ios)
        self.assertIn('case "an": return await accountNotify(name, value.bool ?? false)', ios)
        self.assertIn('guard accountNotify.count > 1 else { return [] }', ios)
        self.assertIn('try await api.accountNotifications()', self.read('native/ios/App/TGSettingsAccount.swift'))
        android = self.read('native/android/App/TGSettings.kt')
        self.assertIn('TGSettingRow.Toggle("an:$key|$name"', android)
        self.assertIn('"an" -> accountNotify(name, value == true)', android)
        self.assertIn('if (list.size < 2) return emptyList()', android)
        self.assertIn('api.accountNotifications()', self.read('native/android/App/TGSettingsAccount.kt'))
