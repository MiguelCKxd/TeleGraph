"""5.1.1: «Tamaño de los chats» (a percentage, Telegram's row at 100) and the optional «Bandas de margen»."""
import unittest
from pathlib import Path

from tg_ascii_mobile import strings, translations_mobile_511 as texts
from tg_ascii_mobile.presentation import CHOICES, DEFAULTS, LIST_SIZE_RANGE, validated

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


class ListSize(unittest.TestCase):
    def test_the_size_is_a_percentage_with_telegram_size_and_no_bands_by_default(self):
        self.assertEqual(LIST_SIZE_RANGE, (70, 150))
        self.assertEqual(DEFAULTS['list_size'], 100)
        self.assertNotIn('list_size', CHOICES)
        for percent in (70, 85, 100, 137, 150):
            self.assertEqual(validated({'list_size': percent})['list_size'], percent)
        # Out of range is brought to the nearest end; anything unreadable is Telegram's size.
        self.assertEqual(validated({'list_size': 10})['list_size'], 70)
        self.assertEqual(validated({'list_size': 999})['list_size'], 150)
        self.assertEqual(validated({'list_size': 112.6})['list_size'], 113)
        for wrong in ('huge', None, True, [100], float('nan')):
            self.assertEqual(validated({'list_size': wrong})['list_size'], 100, wrong)
        # The five sizes of the first 5.1.1 builds become their percentage.
        for name, percent in (('smallest', 70), ('smaller', 85), ('default', 100), ('larger', 120), ('largest', 140)):
            self.assertEqual(validated({'list_size': name})['list_size'], percent)
        self.assertEqual(CHOICES['margin_bands'], ('none', 'top', 'bottom', 'both'))
        self.assertEqual(DEFAULTS['margin_bands'], 'none')
        self.assertEqual(validated({'margin_bands': 'both'})['margin_bands'], 'both')
        self.assertEqual(validated({'margin_bands': True})['margin_bands'], 'none')

    def test_every_interface_offers_a_slider(self):
        self.assertIn("number('list_size','Chat size (%)',100,70,150)", read('src/tg_ascii_mobile/web/presentation.js'))
        self.assertIn('number("list_size", "Chat size (%)", 70, 150, 70)', read('native/ios/App/TGSettings.swift'))
        self.assertIn('number("list_size", "Chat size (%)", 70, 150, 70)', read('native/android/App/TGSettings.kt'))
        for path in ('native/ios/App/TGSettings.swift', 'native/android/App/TGSettings.kt'):
            self.assertNotIn('toggle("compact_list"', read(path), path)

    def test_lines_are_chosen_apart_and_the_text_fits_them(self):
        ios = read('native/ios/App/TGTheme.swift')
        android = read('native/android/App/TGTheme.kt')
        web = read('src/tg_ascii_mobile/web/presentation.js')
        # Telegram's own row at 100 %: a 54-point photo beside the name and two lines of the last message.
        self.assertIn('if modern { return (54 * scale).rounded() }', ios)
        self.assertIn('54.dp * presentation.listScale', read('native/android/App/TGModernChatList.kt'))
        self.assertIn('private val RowHeight = 76.dp', read('native/android/App/TGModernChatList.kt'))
        self.assertEqual(DEFAULTS['preview_lines'], 2)
        # The lines are «Líneas de previsualización» at every size; the text scales between 0.6 and 1.6 to fit them.
        self.assertIn('public var listPreviewLines: Int { previewLines }', ios)
        self.assertIn('val listPreviewLines: Int get() = previewLines', android)
        self.assertIn('1.15 + CGFloat(look.listPreviewLines) + (folderTags ? 0.9 : 0)', ios)
        self.assertIn('min(max(look.listScale * 3.15 / needed, 0.6), 1.6)', ios)
        self.assertIn('(presentation.listScale * 3.15f / needed).coerceIn(0.6f, 1.6f)', android)
        self.assertIn('Math.min(Math.max(scale * 3.15 / (1.15 + lines), 0.6), 1.6)', web)
        # Folder tags follow their own setting whatever the size; no size hides anything any more.
        for path in ('native/ios/App/TGChatListView.swift', 'native/ios/App/TGModern.swift',
                     'native/android/App/TGChatList.kt', 'native/android/App/TGModernChatList.kt'):
            self.assertNotIn('compactList', read(path), path)
        # Every row reserves its lines, so all rows of a list are equally tall.
        self.assertIn('lineLimit(lines, reservesSpace: true)', read('native/ios/App/TGChatListView.swift'))
        for path in ('native/android/App/TGChatList.kt', 'native/android/App/TGModernChatList.kt'):
            self.assertIn('minLines = if (largeText) 1 else look.listPreviewLines', read(path), path)

    def test_older_settings_get_two_lines_unless_the_list_was_compact(self):
        self.assertEqual(validated({'preview_lines': 1})['preview_lines'], 2)
        self.assertEqual(validated({'preview_lines': 3})['preview_lines'], 3)
        self.assertEqual(validated({'preview_lines': 1, 'compact_list': True})['preview_lines'], 1)
        # Once «Tamaño de los chats» exists, a single line is a choice and is kept.
        self.assertEqual(validated({'preview_lines': 1, 'list_size': 100})['preview_lines'], 1)

    def test_bands_cut_the_panes_only_when_chosen(self):
        wide = read('native/ios/App/TGWide.swift')
        self.assertEqual(wide.count('TGSidesClip(top: theme.presentation.bandTop, bottom: theme.presentation.bandBottom)'), 2)
        self.assertNotRegex(wide, r'(?m)^\s*\.clipped\(\)')
        self.assertIn('choose("margin_bands", "Margin bands"', read('native/ios/App/TGSettings.swift'))

    def test_texts_are_translated_and_requested(self):
        for key in texts.KEYS:
            self.assertIn(key, strings.NATIVE_LIST_KEYS)
            self.assertIn(f'"{key}"', read('src/tg_ascii_mobile/web_keys.json'))
            self.assertIn(f'"{key}"', read('native/ios/App/TGStore.swift'))
            self.assertIn(f'"{key}"', read('native/android/App/TGStore.kt'))
        for language, words in texts.LABELS.items():
            self.assertEqual(len(words), len(texts.KEYS), language)
            self.assertTrue(all(word.strip() for word in words), language)
        strings.install()
        from tg_ascii.translations import CATALOGUES
        self.assertEqual(CATALOGUES['es']['Chat size (%)'], 'Tamaño de los chats (%)')


if __name__ == '__main__':
    unittest.main()
