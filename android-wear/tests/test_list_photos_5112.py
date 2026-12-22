"""5.1.1 (2): «Tamaño de las fotos» beside «Tamaño de los chats» and the lines, Telegram's row at 100 %, and the
«Archivados» row over the chat list that can be hidden and shown again, in iOS, Android and the Web."""
import asyncio
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest

from tg_ascii.preferences import Preferences
from tg_ascii_mobile import strings, translations_mobile_511, translations_mobile_5112 as texts
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.presentation import DEFAULTS, validated

ROOT = Path(__file__).resolve().parents[1]
IOS, ANDROID, WEB = ROOT / 'native' / 'ios' / 'App', ROOT / 'native' / 'android' / 'App', ROOT / 'src' / 'tg_ascii_mobile' / 'web'


def read(path):
    return Path(path).read_text(encoding='utf-8')


class PhotoSize(unittest.TestCase):
    def test_photo_size_is_a_percentage_beside_chat_size_and_lines_everywhere(self):
        self.assertEqual(DEFAULTS['list_avatar_size'], 100)
        for percent in (70, 100, 150):
            self.assertEqual(validated({'list_avatar_size': percent})['list_avatar_size'], percent)
        for wrong in (10, 999, '120', None, 112.5):
            self.assertEqual(validated({'list_avatar_size': wrong})['list_avatar_size'], 100, wrong)
        trio = ('number("list_size", "Chat size (%)", 70, 150, 70),\n'
                '                number("list_avatar_size", "Photo size (%)", 70, 150, 70),\n'
                '                number("preview_lines", "Líneas de previsualización", 1, 4, 1),')
        self.assertIn(trio, read(IOS / 'TGSettings.swift'))
        self.assertIn(trio, read(ANDROID / 'TGSettings.kt'))
        web = read(WEB / 'presentation.js')
        self.assertIn("number('list_size','Chat size (%)',100,70,150), number('list_avatar_size','Photo size (%)',100,70,150),\n"
                      "        number('preview_lines','Líneas de previsualización',2,1,4),", web)
        # The old size in px is no longer offered (it still counts while the new one is at 100 %).
        self.assertNotIn("number('avatar_size'", web)
        self.assertIn("if (p[key] && !(key === 'avatar_size' && photo !== 1))", web)
        self.assertIn('--list-avatar', web)
        self.assertIn('Math.round((android ? 54 : 49) * scale * photo)', web)

    def test_android_photo_follows_both_sizes_and_the_row_grows_with_it(self):
        theme = read(ANDROID / 'TGTheme.kt')
        self.assertIn('avatarScale = ((lookup(source, "list_avatar_size") as? Number)?.toFloat() ?: 100f)', theme)
        modern = read(ANDROID / 'TGModernChatList.kt')
        self.assertIn('if (presentation.avatarSize > 0 && presentation.avatarScale == 1f) presentation.avatarSize.dp', modern)
        self.assertIn('if (presentation.listAvatars) modernListAvatar + 8.dp else 0.dp', modern)
        classic = read(ANDROID / 'TGChatList.kt')
        self.assertIn('else emDp(2.3f * presentation.listScale * presentation.avatarScale)', classic)
        # 5.2.1: only compact pickers use em. Chats and the archive use Telegram's
        # row and avatar dimensions in both designs, even with folder tags.
        self.assertIn('if (compact) base.classicListAvatar else base.modernListAvatar', classic)
        self.assertEqual(classic.count('base.modernListAvatar'), 2)
        self.assertEqual(classic.count('theme.modernRowHeight'), 2)
        self.assertEqual(classic.count('matchEmojiSize = true'), 2)
        self.assertIn('style.fontSize.toDp()', read(ANDROID / 'TGInlineEmoji.kt'))
        # The folder labels grow and shrink with the row's text, as on iOS.
        self.assertIn('copy(fontSize = (11 * k).sp)', classic)
        self.assertIn('.padding(horizontal = 5.dp * k, vertical = 1.dp * k)', classic)

    def test_iphone_row_at_100_percent_is_telegrams(self):
        source = read(IOS / 'TGTheme.swift')
        row, avatar, gap = map(float, re.search(
            r'telegramRow: CGFloat = (\d+), telegramAvatar: CGFloat = (\d+), telegramAvatarGap: CGFloat = (\d+)', source).groups())
        self.assertIn('let row = (Self.telegramRow * presentation.listScale).rounded()', source)
        self.assertIn('return presentation.listAvatars ? max(row, listAvatar(modern: modern) + 4) : row', source)

        def sizes(chats, photos):
            side = round(avatar * chats * photos)
            return max(round(row * chats), side + 4), side

        # Miguel's iPhone 17 Pro: 56 pt between separators with a 49 pt photo, 16 pt from the edge, text 11 pt after.
        self.assertEqual(sizes(1, 1), (56, 49))
        self.assertEqual(gap, 11)
        self.assertIn('EdgeInsets(top: room, leading: 16, bottom: room, trailing: 14)', read(IOS / 'TGModern.swift'))
        # A bigger photo makes the row taller instead of overflowing it.
        self.assertEqual(sizes(1, 1.5), (78, 74))
        self.assertEqual(sizes(0.7, 0.7), (39, 24))


class ArchiveRow(unittest.TestCase):
    def test_the_preference_is_kept_with_the_list(self):
        self.assertIs(DEFAULTS['archive_row'], True)
        self.assertIs(validated({'archive_row': False})['archive_row'], False)
        self.assertIs(validated({'archive_row': 'no'})['archive_row'], True)
        for path in (IOS / 'TGSettings.swift', ANDROID / 'TGSettings.kt'):
            self.assertIn('toggle("archive_row", "Archived chats in the chat list")', read(path), path)
        self.assertIn("toggle('archive_row','Archived chats in the chat list')", read(WEB / 'presentation.js'))

    def test_every_design_hides_it_from_its_row_and_shows_it_from_the_list_menu(self):
        for path in (IOS / 'TGChatListView.swift', IOS / 'TGModern.swift'):
            source = read(path)
            self.assertIn('chats.archiveSummary.shown && theme.presentation.archiveRow', source, path)
            for trigger in ('.swipeActions(edge: .trailing, allowsFullSwipe: true)', '.contextMenu'):
                condition = ' if folderMode != .folders && !chats.reorderingFolders {' if trigger.startswith('.swipe') else ''
                self.assertIn(trigger + ' {' + condition + ' Button { store.showArchiveRow(false) }', ' '.join(source.split()), path)
            self.assertIn('if !theme.presentation.archiveRow {', source, path)
            self.assertIn('store.showArchiveRow(true)', source, path)
        self.assertIn('archiveRow = flag("archive_row")', read(IOS / 'TGTheme.swift'))
        self.assertIn('saveListFlag("archive_row", shown)', read(IOS / 'TGStore.swift'))
        self.assertIn('"presentation_changes": .object([key: .bool(shown)])', read(IOS / 'TGStore.swift'))
        for path in (ANDROID / 'TGChatList.kt', ANDROID / 'TGModernChatList.kt'):
            source = read(path)
            self.assertIn('chats.archiveSummary.shown && theme.presentation.archiveRow', source, path)
            self.assertIn('onLongClick = { archiveMenu = true }', source, path)
            self.assertIn('store.showArchiveRow(false)', source, path)
            self.assertIn('store.showArchiveRow(true)', source, path)
        self.assertIn('archiveRow = flag("archive_row", true)', read(ANDROID / 'TGTheme.kt'))
        self.assertIn('JSONObject().put("presentation_changes", JSONObject().put("archive_row", shown))',
                      read(ANDROID / 'TGStore.kt'))
        app = read(WEB / 'app.js')
        self.assertIn("archived_unread(summary) { state.archiveSummary = summary; queueChatList(); }", app)
        self.assertIn("state.appearance?.presentation?.archive_row === false) return null;", app)
        self.assertIn("[t('Hide archived chats'), () => showArchiveRow(false)]", app)
        self.assertIn("[['show_archive', t('Show archived chats'), () => showArchiveRow(true)]]", app)
        self.assertIn("return saveLook({presentation_changes: {archive_row: shown}});", app)
        self.assertIn('reconcile(list, [...(archive ? [archive] : []), ...rows, ...(global ? [global] : [])]);', app)


class ArchiveRowCore(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.core = Core(Path(self.directory.name), 'iOS')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.core.prefs = Preferences(self.core.root)
        self.core.accounts = SimpleNamespace(current='fixture', services={})
        self.core.locked = False

    async def test_a_change_from_the_list_keeps_the_rest_of_the_presentation(self):
        await self.core.api_appearance({'presentation': {'list_size': 130, 'list_avatar_size': 80, 'preview_lines': 3}})
        saved = await self.core.api_appearance({'presentation_changes': {'archive_row': False}})
        presentation = saved['presentation']
        self.assertEqual((presentation['list_size'], presentation['list_avatar_size'], presentation['preview_lines']),
                         (130, 80, 3))
        self.assertIs(presentation['archive_row'], False)
        self.assertIs(self.core.appearance()['presentation']['archive_row'], False)
        shown = await self.core.api_appearance({'presentation_changes': {'archive_row': True, 'list_size': 'huge'}})
        self.assertIs(shown['presentation']['archive_row'], True)
        self.assertEqual(shown['presentation']['list_size'], 100)


class Texts(unittest.TestCase):
    def test_texts_are_translated_in_every_language_and_requested(self):
        self.assertEqual(set(texts.LABELS), set(translations_mobile_511.LABELS))
        for language, words in texts.LABELS.items():
            self.assertEqual(len(words), len(texts.KEYS), language)
            self.assertTrue(all(word.strip() for word in words), language)
            self.assertTrue(all(word not in texts.KEYS for word in words), language)
            self.assertTrue(words[0].endswith('(%)'), language)
        for key in texts.KEYS:
            self.assertIn(key, strings.NATIVE_LIST_KEYS)
            self.assertIn(f'"{key}"', read(ROOT / 'src' / 'tg_ascii_mobile' / 'web_keys.json'))
            self.assertIn(f'"{key}"', read(IOS / 'TGStore.swift'))
            self.assertIn(f'"{key}"', read(ANDROID / 'TGStore.kt'))
        strings.install()
        from tg_ascii.translations import CATALOGUES
        self.assertEqual(CATALOGUES['es']['Photo size (%)'], 'Tamaño de las fotos (%)')
        self.assertEqual(CATALOGUES['es']['Hide archived chats'], 'Ocultar archivados')
        self.assertEqual(CATALOGUES['de']['Show archived chats'], 'Archivierte Chats einblenden')
        self.assertEqual(CATALOGUES['ro-MD']['Photo size (%)'], CATALOGUES['ro']['Photo size (%)'])


if __name__ == '__main__':
    unittest.main()
