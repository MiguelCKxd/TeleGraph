"""5.1.1: Telegram's search in the chat (iOS and Android, Clásico and Moderno) and «Búsqueda clásica en el chat»,
the presentation option that keeps the search sheet of 5.1."""
import re
import unittest
from pathlib import Path

from tg_ascii_mobile import strings, translations_mobile_511_search as texts
from tg_ascii_mobile.presentation import DEFAULTS, validated

ROOT = Path(__file__).resolve().parents[1]
OPTION = 'classic_chat_search'
LABEL = 'Classic in-chat search'
KEYS = ('Classic in-chat search', '{current} of {total}', 'No results', 'Previous result', 'Next result',
        'Show results as a list', 'Show results in the chat', 'Jump to date')
IOS = 'native/ios/App/'
ANDROID = 'native/android/App/'


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


class Option(unittest.TestCase):
    def test_off_by_default_and_only_takes_booleans(self):
        self.assertIs(DEFAULTS[OPTION], False)
        self.assertIs(validated({OPTION: True})[OPTION], True)
        for wrong in ('true', 1, None, [True]):
            self.assertIs(validated({OPTION: wrong})[OPTION], False, wrong)

    def test_every_interface_offers_and_reads_it(self):
        self.assertIn(f"toggle('{OPTION}','{LABEL}')", read('src/tg_ascii_mobile/web/presentation.js'))
        self.assertIn(f'toggle("{OPTION}", "{LABEL}")', read(IOS + 'TGSettings.swift'))
        self.assertIn(f'"{OPTION}": .bool(false)', read(IOS + 'TGSettings.swift'))
        self.assertIn(f'toggle("{OPTION}", "{LABEL}")', read(ANDROID + 'TGSettings.kt'))
        self.assertIn(f'"{OPTION}" to false', read(ANDROID + 'TGSettings.kt'))
        self.assertIn(f'classicChatSearch = value["{OPTION}"]?.bool ?? false', read(IOS + 'TGTheme.swift'))
        self.assertIn(f'classicChatSearch = flag("{OPTION}", false)', read(ANDROID + 'TGTheme.kt'))


class Texts(unittest.TestCase):
    def test_keys_are_requested_by_every_interface(self):
        self.assertEqual(texts.KEYS, KEYS)
        self.assertTrue(set(KEYS) <= set(strings.NATIVE_LIST_KEYS))
        for key in KEYS:
            self.assertIn(f'"{key}"', read('src/tg_ascii_mobile/web_keys.json'), key)
            self.assertIn(f'"{key}"', read(IOS + 'TGStore.swift'), key)
            self.assertIn(f'"{key}"', read(ANDROID + 'TGStore.kt'), key)

    def test_translated_in_every_language_with_the_counter_placeholders(self):
        for language, words in texts.LABELS.items():
            self.assertEqual(len(words), len(KEYS), language)
            self.assertTrue(all(word.strip() for word in words), language)
            self.assertIn('{current}', words[1], language)
            self.assertIn('{total}', words[1], language)
        strings.install()
        from tg_ascii.translations import CATALOGUES
        spanish = CATALOGUES['es']
        self.assertEqual(spanish[LABEL], 'Búsqueda clásica en el chat')
        self.assertEqual(spanish['{current} of {total}'], '{current} de {total}')
        self.assertEqual(spanish['No results'], 'No hay resultados')


class Entry(unittest.TestCase):
    """The chat's menu, Moderno's magnifying glass and a #hashtag open Telegram's search, or the old sheet."""

    def test_ios_entry_points_follow_the_option(self):
        for name in ('TGChatView.swift', 'TGModernChatView.swift', 'TGRichText.swift'):
            source = read(IOS + name)
            self.assertIn('findInChat(', source, name)
            self.assertIn('classicChatSearch', source, name)
            self.assertNotIn('tool = .search(', source, name)
        search = read(IOS + 'TGChatSearch.swift')
        self.assertRegex(search, r'if classic \{\s*tool = \.search\(query\)')

    def test_android_entry_points_follow_the_option(self):
        for name in ('TGChatView.kt', 'TGModernChatView.kt', 'TGRichTextViews.kt'):
            source = read(ANDROID + name)
            self.assertIn('findInChat(', source, name)
            self.assertIn('classicChatSearch', source, name)
            self.assertNotIn('showTool(TGMessageTool.Search(', source, name)
        self.assertRegex(read(ANDROID + 'TGConversation.kt'),
                         r'if \(classic\) \{\s*showTool\(TGMessageTool\.Search\(query\)\)')


class Behaviour(unittest.TestCase):
    def test_ios_searches_as_telegram(self):
        search = read(IOS + 'TGChatSearch.swift')
        self.assertIn('final class TGChatFinder: ObservableObject', search)
        # Searched a moment after the last key, the newest first; each result is gone to in the chat itself.
        self.assertIn('.milliseconds(350)', search)
        self.assertIn('found.sorted { $0.id > $1.id }', search)
        self.assertIn('await conversation.jump(id)', search)
        self.assertIn('conversation.search("", day: day)', search)
        for key in KEYS[1:]:
            self.assertIn(f'"{key}"', search, key)
        conversation = read(IOS + 'TGConversation.swift')
        self.assertIn('@Published public private(set) var finding = false', conversation)
        self.assertRegex(conversation, r'private func reset\(\) \{\s*cacheRecovery\?\.cancel\(\)\s*cacheRecovery = nil\s*composeSession = UUID\(\)\s*openingSession = nil\s*endFinding\(\)')
        for name in ('TGChatView.swift', 'TGModernChatView.swift'):
            source = read(IOS + name)
            for view in ('TGChatFinderField', 'TGChatFinderBar', 'TGChatFinderResults'):
                self.assertIn(view, source, (name, view))
        self.assertIn("'TGChatSearch.swift'", read('tools/configure_glass.py'))

    def test_android_searches_as_telegram(self):
        search = read(ANDROID + 'TGChatSearch.kt')
        self.assertIn('class TGChatFinder', search)
        self.assertIn('pause = 350L', search)
        self.assertIn('sortedByDescending { it.id }', search)
        self.assertIn('conversation.jump(id)', search)
        for key in KEYS[1:]:
            self.assertIn(f'"{key}"', search, key)
        conversation = read(ANDROID + 'TGConversation.kt')
        self.assertIn('val finder = TGChatFinder(', conversation)
        self.assertIn('fun close() = close(releaseSection = false)', conversation)
        self.assertIn('close(releaseSection = true)', conversation)
        close = conversation.split('private fun close(releaseSection: Boolean) {', 1)[1].split('val peer = old.peer ?: return', 1)[0]
        self.assertIn('discardStaleDrafts()', close)
        self.assertLess(close.index('finder.end()'), close.index('settle()'))
        for name in ('TGChatView.kt', 'TGModernChatView.kt'):
            source = read(ANDROID + name)
            for view in ('TGChatSearchBar', 'TGChatSearchResults', 'rememberChatSearching'):
                self.assertIn(view, source, (name, view))

    def test_the_message_menu_is_untouched(self):
        # The search changes the chat's header and composer only: the message menu still offers what it offered.
        for path in (IOS + 'TGMessageMenu.swift',):
            self.assertNotIn('finder', read(path), path)
        self.assertIsNone(re.search(r'TGChatFinder', read(IOS + 'TGMessageMenu.swift')))


if __name__ == '__main__':
    unittest.main()
