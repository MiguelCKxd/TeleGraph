"""Language choices shared by the native designs, Web and the watch."""
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from tg_ascii import i18n
from tg_ascii.preferences import Preferences
from tg_ascii.translations import CATALOGUES
from tg_ascii_mobile import languages, strings
from tg_ascii_mobile.core import Core


class MobileLanguages(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        strings.install()
        self.addCleanup(i18n.set_language, i18n.get_language())

    async def test_names_and_order_follow_the_active_language(self):
        orders = {}
        for active in i18n.LANGUAGES:
            i18n.set_language(active)
            rows = await Core.api_languages(None)
            self.assertCountEqual([row[0] for row in rows], i18n.LANGUAGES)
            self.assertNotIn('de', dict(rows))
            for code, label in rows:
                self.assertIn(i18n.LANGUAGES[code], label)
            orders[active] = dict(rows)
        self.assertEqual(orders['es']['sq'], 'Albanés · Shqip')
        self.assertEqual(orders['en']['sq'], 'Albanian · Shqip')
        self.assertEqual(orders['es']['et'], 'Estonio · Eesti')
        self.assertEqual(orders['es']['lv'], 'Letón · Latviešu')
        self.assertLess(list(orders['en']).index('en'), list(orders['en']).index('es'))
        self.assertLess(list(orders['es']).index('es'), list(orders['es']).index('en'))
        self.assertLess(list(orders['es']).index('ar'), list(orders['es']).index('bg'))
        self.assertNotEqual(list(orders['sv']), list(orders['en']))

    def test_bot_monthly_users_in_headers_and_profiles(self):
        from telethon.types import User
        from tg_ascii.telegram_actions import peer_activity
        bot = User(1, bot=True, bot_active_users=12345)
        for language in i18n.LANGUAGES:
            with self.subTest(language=language):
                i18n.set_language(language)
                status = peer_activity(bot)
                self.assertEqual(re.sub(r'\D', '', status), '12345')
                self.assertEqual('monthly users' in status, language == 'en')
                self.assertNotIn('{count}', status)
                if language == 'ja':
                    self.assertEqual(status, '月間ユーザー12,345人')
                if language == 'es':
                    self.assertEqual(status, '12.345 usuarios al mes')

    def test_device_locale_and_script(self):
        examples = {
            'zh_TW': 'zh-Hant', 'zh-HK': 'zh-Hant', 'zh-Hant-CN': 'zh-Hant', 'zh-Hans-HK': 'zh-Hans',
            'zh-CN': 'zh-Hans', 'ro_MD': 'ro-MD', 'ro-RO': 'ro', 'mo': 'ro-MD', 'fa_IR': 'fa',
            'pa-PK': 'pa-Arab', 'pa-Arab-PK': 'pa-Arab', 'pa-Guru-IN': 'pa', 'ur_PK': 'ur',
            'ps-AF': 'ps', 'sd-Arab-PK': 'sd', 'tl-PH': 'fil', 'cbk-PH': 'cbk', 'no_NO': 'nb',
            'nn-NO': 'nn', 'in_ID': 'id', 'tr-TR': 'tr', 'uk-UA': 'uk', 'es_ES': 'es',
            'es-MX': 'es-419', 'ca-ES-valencia': 'ca-valencia', 'de-DE': None, 'de': None,
            'de-CH': None, '': None, 'not-a-language': None,
        }
        for tag, expected in examples.items():
            self.assertEqual(Core.guess_language(SimpleNamespace(locale=tag), i18n.LANGUAGES), expected, tag)

    def test_selection_persists_and_direction_changes(self):
        with TemporaryDirectory() as root:
            prefs = Preferences(root)
            for code in ('ps', 'sd', 'pa-Arab', 'ur', 'fa', 'pa', 'ro-MD', 'cbk', 'lv', 'zh-Hant', 'tr'):
                prefs.save({'language': code})
                actual = Preferences(root).values['language']
                self.assertEqual(actual, code)
                i18n.set_language(actual)
                self.assertEqual(i18n.is_rtl(), code in ('ps', 'sd', 'pa-Arab', 'ur', 'fa'))
            self.assertNotEqual(Preferences.validated({'language': 'de'})['language'], 'de')
        self.assertIs(CATALOGUES['ro-MD'], CATALOGUES['ro'])
        self.assertNotEqual(CATALOGUES['zh-Hant']['Settings'], CATALOGUES['zh-Hans']['Settings'])

    def test_packs_keep_formatted_text_and_actions_distinct(self):
        reference = set(CATALOGUES['lv'])
        self.assertGreaterEqual(len(reference), 2062)
        for code in languages.PACKS:
            data = CATALOGUES[code]
            self.assertSetEqual(set(data), reference, code)
            for key, value in data.items():
                self.assertTrue(value.strip(), (code, key))
                self.assertEqual(sorted(re.findall(r'{[^{}]+}', value)), sorted(re.findall(r'{[^{}]+}', key)), (code, key))
                self.assertEqual(value.count('\n'), key.count('\n'), (code, key))
            weekdays = 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()
            self.assertEqual(len({data[day] for day in weekdays}), 7, code)
            for yes, no in (('Mute', 'Unmute'), ('Archive', 'Unarchive'), ('Save', 'Delete'),
                            ('Ban member', 'Unban member'), ('Block', 'Unblock'), ('Select all', 'Deselect all'),
                            ('Enable topics', 'Disable topics'), ('Link discussion group', 'Unlink discussion group'),
                            ('Delete', 'Cancel'), ('Pin', 'Unpin'), ('Sign in', 'Sign out'),
                            ('Mark as read', 'Mark as unread'), ('Read at', 'Edited at')):
                self.assertNotEqual(data[yes], data[no], (code, yes, no))
            for key in ('Read at', 'Read today at', 'Edited at', 'Edited today at'):
                self.assertNotRegex(data[key], r'\d', (code, key))

    def test_message_translation_menus_also_exclude_german(self):
        root = Path(__file__).resolve().parents[1]
        for path in ('native/ios/App/TGMessageTools.swift', 'native/android/App/TGConversation.kt',
                     'src/tg_ascii_mobile/web/app.js'):
            self.assertNotIn('Deutsch', (root / path).read_text('utf-8'))
