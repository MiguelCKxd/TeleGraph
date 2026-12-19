"""5.0.1.1's «Lista de chats compacta», now 85 % in 5.1.1's «Tamaño de los chats»."""
import unittest
from pathlib import Path

from tg_ascii_mobile import strings, translations_mobile_5011 as texts
from tg_ascii_mobile.presentation import DEFAULTS, validated

ROOT = Path(__file__).resolve().parents[1]
KEY = 'Compact chat list'


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


class CompactList(unittest.TestCase):
    def test_a_compact_list_kept_from_5011_becomes_85_percent(self):
        self.assertIs(DEFAULTS['compact_list'], False)
        self.assertEqual(validated({'compact_list': True})['list_size'], 85)
        self.assertIs(validated({'compact_list': True})['compact_list'], False)
        # A size chosen afterwards wins over the old switch.
        self.assertEqual(validated({'compact_list': True, 'list_size': 120})['list_size'], 120)
        for wrong in ('true', 1, None, [True]):
            self.assertEqual(validated({'compact_list': wrong})['list_size'], 100, wrong)

    def test_the_native_apps_still_read_the_old_switch(self):
        self.assertIn('(value["compact_list"]?.bool == true ? 85 : 100)', read('native/ios/App/TGTheme.swift'))
        self.assertIn('if (flag("compact_list", false)) 85f else 100f', read('native/android/App/TGTheme.kt'))
        self.assertIn("(p.compact_list === true ? 85 : 100)", read('src/tg_ascii_mobile/web/presentation.js'))

    def test_old_text_stays_translated(self):
        self.assertIn(KEY, strings.NATIVE_LIST_KEYS)
        self.assertEqual(texts.KEYS, (KEY,))
        strings.install()
        from tg_ascii.translations import CATALOGUES
        self.assertEqual(CATALOGUES['es'][KEY], 'Lista de chats compacta')


if __name__ == '__main__':
    unittest.main()
