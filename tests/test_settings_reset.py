"""Reset the actual settings stores, never a login/session/message store."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.i18n import set_language
from tg_ascii.preferences import DEFAULTS, Preferences, write_json
from tg_ascii_mobile.core import Core


class ResetSettingsTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        env = patch.dict('os.environ')
        env.start()
        self.addCleanup(env.stop)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(set_language, 'en')
        self.core = c = Core(Path(temp.name), 'iOS')
        c.loop.close()
        c.loop = asyncio.get_running_loop()
        c.prefs = Preferences(c.root)
        c.accounts = SimpleNamespace(current='one', services={}, entries={'one': {}, 'two': {}})
        c.stage = 'ready'
        c.locked = False
        c.keep_connected = Mock()
        c.publish_wear_appearance = Mock()
        c.sync_push_registration = AsyncMock()
        c.native_notify_permission = Mock()
        c.native_display_name = Mock()
        c.native_home_name = Mock()
        c.prefs.save({'theme': 'light', 'language': 'es', 'font_size': 19, 'button_radius': 23,
                      'reduce_animations': True, 'notifications': False, 'app_display_name': 'Fixture',
                      'mobile_features': {'native_liquid_glass': True, 'media_originals': True},
                      'contact_round_avatar': False})
        c.save_appearance({**deepcopy(c.APPEARANCE), 'font': 'sf', 'layout': 'double',
                           'effects': {'bold': True}, 'swipe_right': 'archive',
                           'presentation': {'controls': 'icons'}})
        for account in c.accounts.entries:
            write_json(c.wallpaper_dir(account) / 'settings.json', {'_follow': True, 'all': {'file': 'test.jpg'}})
        self.kept = {}
        for name in ('accounts.json', 'one.session', 'two.session', 'messages.db', 'outbox.json', 'app-lock.json'):
            data = ('Synthetic protected record: ' + name).encode()
            path = c.root / name
            path.write_bytes(data)
            self.kept[path] = data

    def assert_accounts_preserved(self):
        self.assertEqual(self.core.accounts.current, 'one')
        self.assertEqual(set(self.core.accounts.entries), {'one', 'two'})
        for path, data in self.kept.items():
            self.assertEqual(path.read_bytes(), data, path.name)

    async def test_menu_order_is_independent_of_bubble_settings(self):
        prefs = dict(menu_chat='profile,-mute', menu_top_message='copy,reply', bubble_tails=True)
        await self.core.api_appearance({'presentation_changes': prefs}, account='one')
        self.assertTrue(self.core.appearance()['presentation']['bubble_tails'])
        await self.core.api_appearance({'presentation': {}}, account='one')
        self.assertEqual(self.core.appearance()['presentation']['menu_chat'], 'profile,-mute')
        result = await self.core.api_reset_settings('appearance', 'one')
        self.assertEqual(result['appearance']['presentation']['menu_top_message'], 'copy,reply')
        self.assertFalse(result['appearance']['presentation']['bubble_tails'])
        result = await self.core.api_reset_settings('customization', 'one')
        self.assertEqual(result['appearance']['presentation']['menu_top_message'], '')

    async def test_gestures_and_translation_survive_resetting_colors_only(self):
        choices = dict(translation_mode='fixed', translation_language='fr', long_press_ms=300,
                       double_tap_ms=-1, drag_threshold=16, swipe_threshold=90, edge_width=64)
        await self.core.api_appearance({'presentation_changes': choices}, account='one')
        result = await self.core.api_reset_settings('appearance', 'one')
        for k, v in choices.items():
            self.assertEqual(result['appearance']['presentation'][k], v)
        result = await self.core.api_reset_settings('all', 'one')
        self.assertEqual(result['appearance']['presentation']['translation_mode'], 'ask')
        self.assertEqual(result['appearance']['presentation']['long_press_ms'], 0)

    async def test_appearance_resets_only_its_own_controls(self):
        result = await self.core.api_reset_settings('appearance', 'one')
        self.assertEqual(result['settings']['theme'], DEFAULTS['theme'])
        self.assertEqual(result['settings']['font_size'], DEFAULTS['font_size'])
        self.assertEqual(result['appearance']['font'], '')
        self.assertEqual(result['appearance']['presentation']['controls'], 'brackets')
        self.assertEqual(result['settings']['button_radius'], 23)
        self.assertTrue(result['settings']['reduce_animations'])
        self.assertEqual(result['appearance']['swipe_right'], 'archive')
        self.assertTrue(self.core.chat_wallpapers('two')['_follow'])
        self.core.native_display_name.assert_called_with('')
        self.assert_accounts_preserved()

    async def test_customization_resets_backgrounds_effects_and_corners_only(self):
        await self.core.api_appearance({'native_dialogs': True}, account='one')
        await self.core.api_appearance({'native': {'material': 'translucent', 'motion': 'fast', 'haptics': False,
                                                   'floating_button': False, 'close_picker': False}}, account='one')
        self.assertFalse(self.core.appearance()['native']['close_picker'])
        result = await self.core.api_reset_settings('customization', 'one')
        self.assertFalse(result['appearance']['native_dialogs'])
        # The native designs' own options are part of Personalization too (phase 5a)
        self.assertEqual(result['appearance']['native'],
                         {'material': 'solid', 'haptics': True, 'motion': 'normal', 'floating_button': True, 'close_picker': True, 'folder_tags': False, 'transparent': False})
        self.assertEqual(result['settings']['button_radius'], 0)
        self.assertFalse(result['settings']['reduce_animations'])
        self.assertFalse(any(result['appearance']['effects'].values()))
        self.assertEqual(result['settings']['theme'], 'light')
        self.assertEqual(result['appearance']['font'], 'sf')
        self.assertEqual(result['appearance']['presentation']['controls'], 'icons')
        for account in ('one', 'two'):
            self.assertEqual(self.core.chat_wallpapers(account), {})
        self.assert_accounts_preserved()

    async def test_all_resets_preferences_features_and_siri_without_logout_or_new_permission(self):
        self.core.siri_vocabulary.accounts = {'one': [123], 'two': [456]}
        result = await self.core.api_reset_settings('all', 'one')
        self.assertEqual(Preferences(self.core.root).values, Preferences.validated(DEFAULTS))
        self.assertFalse(result['settings']['advanced_features']['native_liquid_glass'])
        self.assertFalse(result['settings']['advanced_features']['media_originals'])
        self.assertTrue(self.core.prefs.values['contact_round_avatar'])
        self.assertEqual(result['appearance']['swipe_right'], 'read')
        self.assertEqual(self.core.siri_vocabulary.accounts, {})
        self.core.native_notify_permission.assert_not_called()
        self.core.sync_push_registration.assert_awaited_once()
        self.assert_accounts_preserved()

    async def test_invalid_scope_wrong_account_and_lock_make_no_changes(self):
        before = self.core.prefs.path.read_bytes()
        for scope, account in (('sessions', 'one'), ('all', 'two')):
            with self.assertRaises(ValueError):
                await self.core.api_reset_settings(scope, account)
        self.core.locked = True
        with self.assertRaises(PermissionError):
            await self.core.api_reset_settings('all', 'one')
        self.assertEqual(self.core.prefs.path.read_bytes(), before)
        self.assert_accounts_preserved()

    async def test_native_icon_failure_keeps_other_preferences(self):
        icon = next(key for key in self.core.ICONS if key != 'default')
        await self.core.api_appearance({'icon': icon}, account='one')
        self.core.native_icon = lambda value, callback: callback(False)
        before = self.core.prefs.path.read_bytes()
        with self.assertRaises(RuntimeError):
            await self.core.api_reset_settings('all', 'one')
        self.assertEqual(self.core.prefs.path.read_bytes(), before)
        self.assertEqual(self.core.appearance()['icon'], icon)
        self.assert_accounts_preserved()


class NavigationSettingTests(IsolatedAsyncioTestCase):
    """4.1: Appearance's «Navegación» is the only switch between the list's menu and the bottom tabs."""

    MENU, TABS = 'menu', 'tabs'

    async def asyncSetUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core = c = Core(Path(temp.name), 'iOS')
        c.loop.close()
        c.loop = asyncio.get_running_loop()
        c.prefs = Preferences(c.root)
        c.accounts = SimpleNamespace(current='one', services={}, entries={'one': {}})
        c.publish_wear_appearance = Mock()

    def store(self, values):
        path = self.core.appearance_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, values)

    def navigation(self):
        return self.core.appearance()['presentation']['navigation']

    async def test_a_file_of_4_0_1_keeps_what_it_showed_until_appearance_changes_it(self):
        self.store({'native': {'tab_bar': False}, 'presentation': {'navigation': self.TABS}})
        self.assertEqual(self.navigation(), self.MENU)
        self.store({'native': {'tab_bar': True}, 'presentation': {'navigation': self.MENU}})
        self.assertEqual(self.navigation(), self.TABS)
        presentation = dict(self.core.appearance()['presentation'], navigation=self.MENU)
        result = await self.core.api_appearance({'presentation': presentation}, account='one')
        self.assertEqual(result['presentation']['navigation'], self.MENU)
        self.assertEqual(self.navigation(), self.MENU)
        self.assertNotIn('tab_bar', self.core.stored_appearance()['native'])

    async def test_a_new_install_starts_with_the_tabs_and_the_native_look_follows_the_setting(self):
        from tg_ascii_mobile.native_ui import interface_look
        self.assertEqual(self.navigation(), self.TABS)
        for navigation in (self.MENU, self.TABS):
            presentation = dict(self.core.appearance()['presentation'], navigation=navigation)
            await self.core.api_appearance({'presentation': presentation}, account='one')
            look = interface_look(self.core.prefs.values, self.core.appearance(), 'dark')
            self.assertEqual(look['native']['tab_bar'], navigation == self.TABS)
