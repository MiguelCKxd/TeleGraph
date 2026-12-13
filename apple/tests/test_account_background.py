"""4.1: an interface background belongs to the account that set it, synced with other devices or not."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from tg_ascii_mobile.core import Core
from tg_ascii_mobile.launch_appearance import launch_appearance

PRIMARY = 'account'
SECOND = 'account-2'
SHARED = 'a' * 32 + '.jpg'
OTHER = 'b' * 32 + '.jpg'
DEVICE = 'c' * 32 + '.jpg'


class AccountBackgroundTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        core = Core.__new__(Core)
        core.root, core.prefs, core.locked = Path(self.directory.name), None, False
        core.accounts = SimpleNamespace(current=PRIMARY)
        core.emit, core.publish_wear_appearance = Mock(), Mock()
        (core.root / 'mobile-backgrounds').mkdir()
        self.core = core

    def picture(self, name):
        """A chosen picture, copied just before it is saved (an unused one is pruned)."""
        (self.core.root / 'mobile-backgrounds' / name).touch()
        return name

    def use(self, account):
        self.core.accounts.current = account
        return self.core.appearance()

    def stored(self, values):
        path = self.core.appearance_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(values), 'utf-8')

    def test_a_synced_background_stays_with_its_account(self):
        look = self.use(PRIMARY)
        self.core.save_appearance({**look, 'background': self.picture(SHARED), 'background_sync': True})
        second = self.use(SECOND)
        self.assertEqual((second['background'], second['background_sync']), ('', False))
        self.core.save_appearance({**second, 'background': self.picture(OTHER)})
        self.assertEqual(self.use(PRIMARY)['background'], SHARED)
        self.assertTrue(self.use(PRIMARY)['background_sync'])
        self.assertEqual(self.use(SECOND)['background'], OTHER)
        # Both pictures are still on disk: neither account's save pruned the other's.
        self.assertTrue((self.core.root / 'mobile-backgrounds' / SHARED).is_file())
        self.assertTrue((self.core.root / 'mobile-backgrounds' / OTHER).is_file())

    def test_clearing_one_account_leaves_the_other(self):
        self.core.save_appearance({**self.use(PRIMARY), 'background': self.picture(SHARED), 'background_sync': True})
        self.core.save_appearance({**self.use(SECOND), 'background': self.picture(OTHER)})
        self.core.save_appearance({**self.use(SECOND), 'background': ''})
        self.assertEqual(self.use(SECOND)['background'], '')
        self.assertEqual(self.use(PRIMARY)['background'], SHARED)

    def test_an_older_synced_background_goes_to_the_primary_account(self):
        self.stored({'background': self.picture(SHARED), 'background_sync': True})
        self.assertEqual(self.use(SECOND)['background'], '')
        self.assertEqual(self.use(PRIMARY)['background'], SHARED)

    def test_an_older_device_background_still_shows_where_none_is_set(self):
        self.stored({'background': self.picture(DEVICE), 'background_sync': False})
        self.assertEqual(self.use(SECOND)['background'], DEVICE)
        self.core.save_appearance({**self.use(PRIMARY), 'background': self.picture(SHARED), 'background_sync': True})
        self.assertEqual(self.use(SECOND)['background'], DEVICE)

    def test_launch_shows_the_opening_accounts_background(self):
        self.core.save_appearance({**self.use(PRIMARY), 'background': self.picture(SHARED), 'background_sync': True})
        folder = self.core.root / 'mobile-backgrounds'
        self.core.accounts.current = SECOND
        self.assertIsNone(launch_appearance(self.core, system_dark=True)['wallpaper'])
        self.core.accounts.current = PRIMARY
        self.assertEqual(launch_appearance(self.core, system_dark=True)['wallpaper'], folder / SHARED)

    def test_a_removed_account_takes_its_background(self):
        self.core.save_appearance({**self.use(PRIMARY), 'background': self.picture(SHARED)})
        self.core.save_appearance({**self.use(SECOND), 'background': self.picture(OTHER), 'background_sync': True})
        self.core.forget_account_background(SECOND)
        self.assertFalse((self.core.root / 'mobile-backgrounds' / OTHER).exists())
        self.assertEqual(self.use(PRIMARY)['background'], SHARED)


if __name__ == '__main__':
    unittest.main()
