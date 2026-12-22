"""Appearance overrides do not change a Telegram theme or a different account."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, AsyncMock

from tg_ascii import i18n
from tg_ascii_mobile import strings
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.settings_reset import reset_settings
from tg_ascii_mobile.translations_incoming import KEYS


class IncomingSettings(IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core = Core(Path(temp.name), 'iOS')
        self.core.loop.close()
        self.core.accounts = SimpleNamespace(current='one', services={})
        self.core.emit = Mock()
        self.core.publish_wear_appearance = Mock()

    async def set(self, **values):
        return await self.core.api_appearance(values, self.core.account)

    async def test_toggle_override_restore_and_logout(self):
        core = self.core
        self.assertIs(core.appearance()['adaptive_incoming'], False)
        await self.set(adaptive_incoming=True)
        await self.set(adaptive_incoming_theme=dict(target='101:night', enabled=False))
        await self.set(adaptive_incoming_chat=dict(target='-12', enabled=True))
        self.assertTrue(core.appearance()['adaptive_incoming'])
        self.assertEqual(core.appearance()['adaptive_incoming_themes'], {'101:night': False})
        self.assertEqual(core.appearance()['adaptive_incoming_chats'], {'-12': True})
        self.assertNotIn('adaptive_incoming_chats', core.stored_appearance())
        self.assertNotIn('adaptive_incoming_themes', core.stored_appearance())
        core.accounts.current = 'two'
        self.assertTrue(core.appearance()['adaptive_incoming'])
        self.assertEqual(core.appearance()['adaptive_incoming_chats'], {})
        self.assertEqual(core.appearance()['adaptive_incoming_themes'], {})
        with self.assertRaises(ValueError):
            await core.api_appearance({'adaptive_incoming_chat':dict(target='-12', enabled=False)}, 'one')
        await self.set(adaptive_incoming_chat=dict(target='-12', enabled=False))
        core.accounts.current = 'one'
        self.assertEqual(core.appearance()['adaptive_incoming_chats'], {'-12': True})
        await self.set(adaptive_incoming_chat=dict(target='-12', enabled=None))
        self.assertEqual(core.appearance()['adaptive_incoming_chats'], {})
        self.assertEqual(core.appearance()['adaptive_incoming_themes'], {'101:night': False})
        self.assertFalse((core.wallpaper_dir('one')/'themes.json').exists())
        core.purge_chat_wallpapers('one')
        self.assertEqual(core.appearance()['adaptive_incoming_themes'], {})
        core.accounts.current = 'two'
        self.assertEqual(core.appearance()['adaptive_incoming_chats'], {'-12': False})

    async def test_invalid_operation_cannot_clear_a_preference(self):
        await self.set(adaptive_incoming_chat=dict(target='42', enabled=False))
        for value in (None, {}, dict(target='42'), dict(target='42', enabled=0), dict(target='all', enabled=True)):
            with self.assertRaises(ValueError):
                await self.set(adaptive_incoming_chat=value)
        with self.assertRaises(ValueError):
            await self.set(adaptive_incoming='false')
        with self.assertRaises(ValueError):
            await self.set(adaptive_incoming_chat=dict(target='42', enabled=True),
                           adaptive_incoming_theme=dict(target='__proto__', enabled=False))
        self.assertEqual(self.core.appearance()['adaptive_incoming_chats'], {'42': False})

    async def test_reset_and_manual_colors(self):
        core = self.core
        core.stage = 'ready'
        core.apply_settings_changes = AsyncMock()
        core.keep_connected = Mock()
        core.settings_snapshot = Mock()
        from tg_ascii.preferences import Preferences
        core.prefs = Preferences(core.root)
        core.prefs.save({'bubble_in_color':'#ff0033','bubble_in_end_color':'#002233'})
        await self.set(adaptive_incoming=True)
        await self.set(adaptive_incoming_chat=dict(target='42', enabled=False))
        await self.set(adaptive_incoming=False)
        self.assertEqual(core.prefs.values['bubble_in_color'], '#ff0033')
        self.assertEqual(core.prefs.values['bubble_in_end_color'], '#002233')
        await self.set(adaptive_incoming=True)
        await self.set(incoming_source='telegram', incoming_source_theme=dict(target='7', source='telegraph'))
        await reset_settings(core, 'appearance', 'one')
        self.assertEqual(core.appearance()['incoming_source'], 'auto')
        self.assertEqual(core.appearance()['incoming_source_themes'], {})
        self.assertFalse(core.appearance()['adaptive_incoming'])
        self.assertEqual(core.appearance()['adaptive_incoming_chats'], {})

    async def test_source_inherits_separately_and_preserves_choice_across_toggle(self):
        core = self.core
        self.assertEqual(core.appearance()['incoming_source'], 'auto')
        await self.set(incoming_source='telegraph', adaptive_incoming=True,
                       incoming_source_chat=dict(target='-12', source='telegram'),
                       incoming_source_theme=dict(target='101:tinted', source='auto'),
                       adaptive_incoming_theme=dict(target='101:tinted', enabled=True))
        await self.set(adaptive_incoming=False)
        core.accounts.current = 'two'
        self.assertEqual(core.appearance()['incoming_source'], 'telegraph')
        self.assertEqual(core.appearance()['incoming_source_chats'], {})
        self.assertEqual(core.appearance()['incoming_source_themes'], {})
        core.accounts.current = 'one'
        self.assertEqual(core.appearance()['incoming_source_chats'], {'-12':'telegram'})
        self.assertNotIn('incoming_source_chats', core.stored_appearance())
        await self.set(incoming_source_chat=dict(target='-12', source=None))
        self.assertEqual(core.appearance()['incoming_source_chats'], {})
        self.assertEqual(core.appearance()['incoming_source_themes'], {'101:tinted':'auto'})
        await self.set(incoming_source_theme=dict(target='101:tinted', source=None))
        self.assertEqual(core.appearance()['incoming_source_themes'], {})
        self.assertEqual(core.appearance()['adaptive_incoming_themes'], {'101:tinted':True})

    async def test_bad_source_cannot_partially_save_override(self):
        for value in (None, '', 'default', False, [], 'invalid'):
            with self.assertRaises(ValueError):
                await self.set(incoming_source=value)
        for override in (dict(target='42', source=1), dict(target='42', enabled=True),
                         dict(target='0', source='auto'), dict(target='42', source='')):
            with self.assertRaises(ValueError):
                await self.set(adaptive_incoming_chat=dict(target='42', enabled=True),
                               incoming_source_chat=override)
        self.assertEqual(self.core.appearance()['adaptive_incoming_chats'], {})
        with self.assertRaises(ValueError):
            await self.core.api_appearance({'incoming_source':'telegram'}, 'elsewhere')

    def test_telegram_color_and_old_palettes(self):
        from tg_ascii_mobile.incoming_settings import official_color, update_palettes
        for color, expected in (('#0088ff','#213040'), ('#ff3874','#402327'), ('#ac67ff','#362a40'),
                                ('#23d8a2','#1c3630'), ('#000000','#0b0b0b')):
            self.assertEqual(official_color(color, True), expected)
            self.assertEqual(official_color(color, False), '#1d1d1d')
        old = {'all': {'dark': {'incoming':'#25354A','accent':'#ff3874'}},
               '-12': {'dark': {'incoming':'#123456','incoming_colors':['#123456','#abcdef']}}}
        update_palettes(old)
        self.assertEqual(old['all']['dark']['incoming_telegram'], '#402327')
        self.assertFalse(old['all']['dark']['incoming_custom'])
        self.assertTrue(old['-12']['dark']['incoming_custom'])
        self.assertEqual(old['-12']['dark']['incoming_colors'], ['#123456','#abcdef'])

    def test_labels(self):
        self.addCleanup(i18n.set_language, i18n.get_language())
        strings.install()
        for key in (*KEYS,'Default','Always','Never'):
            self.assertIn(key, strings.web_keys())
        for lang in i18n.LANGUAGES:
            i18n.set_language(lang)
            for k in KEYS:
                self.assertTrue(i18n.tr(k).strip(), lang)
                if lang != 'en':
                    self.assertNotEqual(i18n.tr(k), k, lang)
