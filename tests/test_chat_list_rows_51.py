"""5.1: chat list rows as Telegram's: «Ana: …» in groups, the @ and ♥ badges, verified/SCAM/FAKE marks, the archive
row with its news, and what VoiceOver says for secret chats and counters."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native/ios/App'
ANDROID = ROOT / 'native/android/App'


def read(name):
    return (IOS / name).read_text('utf-8')


class ChatListRows51(unittest.TestCase):
    def test_rows_read_the_new_fields(self):
        chats = read('TGChats.swift')
        for field in ('"author"', '"mentions"', '"reactions"', '"verified"', '"scam"', '"fake"'):
            self.assertIn(f'value[{field}]', chats)
        self.assertIn('public var previewAuthor: String? { !out && !preview.isEmpty ? author : nil }', chats)

    def test_archive_summary_follows_the_event_and_the_call(self):
        chats = read('TGChats.swift')
        self.assertIn('case "archived_unread":', chats)
        self.assertIn('TGArchiveSummary(try? await api.archivedUnread())', chats)
        self.assertIn('archiveSummary = TGArchiveSummary()', chats)

    def test_both_designs_show_badges_marks_and_the_archive_row(self):
        for name, modern in (('TGChatListView.swift', 'false'), ('TGModern.swift', 'true')):
            source = read(name)
            self.assertIn(f'TGNameMarks(store: store, chat: chat, modern: {modern})', source)
            self.assertIn(f'TGArchiveRow(store: store, summary: chats.archiveSummary, modern: {modern})', source)
            self.assertIn('store.t("Unread mentions")', source)
            self.assertIn('store.t("Unread reactions")', source)
            self.assertIn('store.t("Secret chat")', source)
            self.assertIn('.accessibilityLabel(tgUnreadLabel(chat, store.t))', source)
            self.assertIn('chat.previewAuthor', source)

    def test_missing_or_empty_values_show_nothing(self):
        chats = read('TGChats.swift')
        # An old core without the fields, or an empty author, gives no prefix and no badges.
        self.assertIn('author = value["author"]?.string.flatMap { $0.isEmpty ? nil : $0 }', chats)
        self.assertIn('mentions = Int(value["mentions"]?.int ?? 0)', chats)
        self.assertIn('reactions = Int(value["reactions"]?.int ?? 0)', chats)
        self.assertIn('verified = value["verified"]?.bool ?? false', chats)
        # An answer that is not an object (an old core) is not a summary: the row keeps what it had.
        self.assertIn('guard let value, value.object != nil else { return nil }', chats)
        # The archive row shows while the archive holds chats (`total`); an older core without it: while it has news.
        self.assertIn('public var shown: Bool { (total ?? chats) > 0 }', chats)
        self.assertIn('total = value["total"]?.int.map { Int($0) }', chats)
        for name in ('TGChatListView.swift', 'TGModern.swift'):
            source = read(name)
            # No archived chat with news: no row. Zero counters: no badge.
            self.assertIn('chats.archiveSummary.shown', source)
            self.assertIn('chat.mentions > 0', source)
            self.assertIn('chat.reactions > 0', source)
        list_view = read('TGChatListView.swift')
        # One unread (or only marked unread) is said in the singular; the counter caps at 999+.
        self.assertIn('chat.unread > 1 ? t("%d unread messages")', list_view)
        self.assertIn('summary.chats > 999 ? "999+" : String(summary.chats)', list_view)
        self.assertIn('summary.unmuted ? (modern ? theme.modernBadge : theme.badge) : theme.muted', list_view)

    def test_android_reads_the_fields_and_the_summary(self):
        chats = (ANDROID / 'TGChats.kt').read_text('utf-8')
        for line in ('author = text("author").ifEmpty { null }', 'mentions = item.optInt("mentions")',
                     'reactions = item.optInt("reactions")', 'verified = item.optBoolean("verified")',
                     'scam = item.optBoolean("scam")', 'fake = item.optBoolean("fake")'):
            self.assertIn(line, chats)
        self.assertIn('"archived_unread" -> {', chats)
        self.assertIn('TGArchiveSummary.from(runCatching { api.archivedUnread() }.getOrNull())', chats)
        # An answer that is not an object (an old core) is not a summary.
        self.assertIn('val item = value as? JSONObject ?: return null', chats)
        self.assertIn('val shown: Boolean get() = (total ?: chats) > 0', chats)
        self.assertIn('if (item.has("total") && !item.isNull("total")) item.optInt("total") else null', chats)
        self.assertIn('if (chat.unread > 1) t("%d unread messages")', chats)
        # Missing fields from an older core: no author, no badges, no marks.
        for default in ('val author: String? = null,', 'val mentions: Int = 0,', 'val reactions: Int = 0,',
                        'val verified: Boolean = false,', 'val archiveSummary: TGArchiveSummary = TGArchiveSummary(),'):
            self.assertIn(default, chats)
        # Only a group's received message gets a sender; an empty preview gets none.
        self.assertIn('if (!out && preview.isNotEmpty()) author else null', chats)
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            # Counters stop at 999+, the archive's too.
            self.assertIn('if (summary.chats > 999) "999+"', (ANDROID / name).read_text('utf-8'))

    def test_android_designs_show_badges_marks_and_the_archive_row(self):
        for name, marks, row in (('TGChatList.kt', 'TGClassicNameMarks(store, chat)', 'TGArchiveRow(store, chats.archiveSummary'),
                                 ('TGModernChatList.kt', 'TGModernNameMarks(store, chat)',
                                  'TGModernArchiveRow(store, chats.archiveSummary')):
            source = (ANDROID / name).read_text('utf-8')
            self.assertIn(marks, source)
            self.assertIn(row, source)
            # 5.1.1 (2): unless it was hidden from its own menu.
            self.assertIn('chats.archiveSummary.shown && theme.presentation.archiveRow && !searching &&\n', source)
            self.assertIn('look.listBadges && chat.mentions > 0', source)
            self.assertIn('look.listBadges && chat.reactions > 0', source)
            self.assertIn('store.t("Secret chat")', source)
            self.assertIn('contentDescription = tgUnreadLabel(chat, store::t)', source)
            self.assertIn('chat.previewAuthor?.let', source)

    def test_spoken_labels_are_translated(self):
        from tg_ascii_mobile import strings
        from tg_ascii_mobile.translations_mobile_51_list import KEYS, LABELS
        strings.install()
        from tg_ascii.translations import CATALOGUES
        self.assertTrue(set(KEYS) <= set(strings.NATIVE_LIST_KEYS))
        self.assertTrue(all(len(words) == len(KEYS) for words in LABELS.values()))
        self.assertTrue(all('%d' in words[2] for words in LABELS.values()))
        self.assertEqual(CATALOGUES['es']['%d unread messages'], '%d mensajes sin leer')
        self.assertEqual(CATALOGUES['de']['Verified'], 'Verifiziert')
        self.assertEqual(CATALOGUES['ru']['Secret chat'], 'Секретный чат')


if __name__ == '__main__':
    unittest.main()


class ListLook51(unittest.TestCase):
    def test_colours_come_from_the_theme(self):
        modern = read('TGModern.swift')
        self.assertNotIn('Color.green', modern)
        self.assertIn('theme.secretGreen', modern)
        self.assertIn('.background(theme.danger, in: Circle())', modern)
        android = (ANDROID / 'TGModernChatList.kt').read_text('utf-8')
        self.assertNotIn('ReactionRed', android)
        self.assertIn('tgReadable(SecretGreen, theme.background)', android)
        # Readable on light and dark backgrounds alike: nudged toward black or white until 4.5:1.
        self.assertIn('>= 4.5', read('TGChatListView.swift'))
        self.assertIn('>= 4.5f', (ANDROID / 'TGChats.kt').read_text('utf-8'))

    def test_classic_menu_is_a_popover_on_ipad_and_a_sheet_on_iphone(self):
        source = read('TGChatListView.swift')
        self.assertIn('.popover(item: popoverMenu(for: chat), arrowEdge: .trailing)', source)
        self.assertIn('.presentationCompactAdaptation(.sheet)', source)
        self.assertIn('.sheet(item: Binding(get: { popovers ? nil : menu }, set: { menu = $0 }), onDismiss: go)', source)
        self.assertIn('.onDisappear(perform: go)', source)
