"""5.0.1.1: «Lista de chats compacta», a presentation option shared by Web, iOS and Android."""
import unittest
from pathlib import Path

from tg_ascii_mobile import strings, translations_mobile_5011 as texts
from tg_ascii_mobile.presentation import DEFAULTS, validated

ROOT = Path(__file__).resolve().parents[1]
KEY = 'Compact chat list'
OPTION = 'compact_list'


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


class CompactList(unittest.TestCase):
    def test_option_is_off_by_default_and_only_takes_booleans(self):
        self.assertIs(DEFAULTS[OPTION], False)
        self.assertIs(validated({OPTION: True})[OPTION], True)
        for wrong in ('true', 1, None, [True]):
            self.assertIs(validated({OPTION: wrong})[OPTION], False, wrong)

    def test_every_interface_offers_and_reads_it(self):
        self.assertIn("toggle('compact_list','Compact chat list')", read('src/tg_ascii_mobile/web/presentation.js'))
        self.assertIn("html.toggleAttribute('data-compact-list', p.compact_list === true);", read('src/tg_ascii_mobile/web/presentation.js'))
        self.assertIn('html[data-compact-list]', read('src/tg_ascii_mobile/web/presentation.css'))
        for path in ('native/ios/App/TGSettings.swift', 'native/android/App/TGSettings.kt'):
            self.assertIn('toggle("compact_list", "Compact chat list")', read(path), path)
        self.assertIn('compactList = value["compact_list"]?.bool ?? false', read('native/ios/App/TGTheme.swift'))
        self.assertIn('compactList = flag("compact_list", false)', read('native/android/App/TGTheme.kt'))
        for path in ('native/ios/App/TGChatListView.swift', 'native/ios/App/TGModern.swift',
                     'native/android/App/TGChatList.kt', 'native/android/App/TGModernChatList.kt'):
            self.assertIn('compactList', read(path), path)

    def test_text_is_translated_and_requested_by_every_interface(self):
        self.assertIn(KEY, strings.NATIVE_LIST_KEYS)
        self.assertIn(f'"{KEY}"', read('src/tg_ascii_mobile/web_keys.json'))
        self.assertIn(f'"{KEY}"', read('native/ios/App/TGStore.swift'))
        self.assertIn(f'"{KEY}"', read('native/android/App/TGStore.kt'))
        self.assertEqual(texts.KEYS, (KEY,))
        for language, words in texts.LABELS.items():
            self.assertEqual(len(words), 1, language)
            self.assertTrue(words[0].strip(), language)
        strings.install()
        from tg_ascii.translations import CATALOGUES
        self.assertEqual(CATALOGUES['es'][KEY], 'Lista de chats compacta')


if __name__ == '__main__':
    unittest.main()
