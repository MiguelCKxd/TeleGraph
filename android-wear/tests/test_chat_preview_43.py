"""4.3: «Vista previa» of a chat from the list (opened without marking it as read, as in Web) and
Moderno's «Menú del chat» swipe opening the same system menu as holding the row."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native/ios/App'
ANDROID = ROOT / 'native/android/App'
PREVIEW_KEYS = ('Preview: not marked as read', 'Mark as read')


def read(path):
    return path.read_text(encoding='utf-8')


class ChatPreview(unittest.TestCase):
    def test_ios_opens_without_reading_and_ends_with_read(self):
        conversation = read(IOS / 'TGConversation.swift')
        self.assertIn('let previewing = topic == nil && previewNext == peer', conversation)
        self.assertIn('api.open(peer: Self.number(peer), read: previewing ? .bool(false) : nil)', conversation)
        self.assertIn('_ = try await api.read(peer: Self.number(peer))', conversation)
        # A chat opened normally after a preview is a normal opening again.
        self.assertIn('previewNext = nil', conversation)
        self.assertIn('preview = false', conversation.split('private func reset()', 1)[1].split('}', 1)[0])

    def test_ios_lists_offer_it_and_chats_show_the_strip(self):
        for name in ('TGChatListView.swift', 'TGModern.swift'):
            source = read(IOS / name)
            self.assertIn('store.conversation.previewNext = chat.id', source)
            self.assertIn('store.t("Preview")', source)
        for name, modern in (('TGChatView.swift', 'false'), ('TGModernChatView.swift', 'true')):
            self.assertIn(f'TGPreviewStrip(store: store, conversation: conversation, modern: {modern})', read(IOS / name))

    def test_android_opens_without_reading_and_ends_with_read(self):
        conversation = read(ANDROID / 'TGConversation.kt')
        self.assertIn('val previewing = topic == null && previewNext == peer', conversation)
        self.assertIn('api.open(peer = peer, read = if (previewing) false else Unset)', conversation)
        self.assertIn('api.read(peer = peer)', conversation)
        self.assertIn('if (!now.preview) return', conversation)
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            source = read(ANDROID / name)
            self.assertIn('store.conversation.previewNext = chat.id', source)
            self.assertIn('store.t("Preview")', source)
        for name in ('TGChatView.kt', 'TGModernChatView.kt'):
            self.assertIn('if (conversation?.preview == true)', read(ANDROID / name))

    def test_strip_words_are_native_keys(self):
        strings = read(ROOT / 'src/tg_ascii_mobile/strings.py')
        for path in (IOS / 'TGStore.swift', ANDROID / 'TGStore.kt'):
            source = read(path)
            for key in PREVIEW_KEYS:
                self.assertIn(f'"{key}"', source)
        for key in PREVIEW_KEYS:
            self.assertIn(f"'{key}'", strings)

    def test_empty_or_missing_peer_is_not_a_preview(self):
        conversation = read(IOS / 'TGConversation.swift')
        # Only the chat the list asked for: a topic or another chat opens normally.
        self.assertNotIn('previewing = previewNext != nil', conversation)
        self.assertIn('guard preview, let peer else { return }', conversation)

    def test_modern_swipe_menu_is_the_long_press_menu(self):
        modern = read(IOS / 'TGModern.swift')
        self.assertIn('menuFor = (chat.id, UUID(), false)', modern)
        self.assertIn('if menuFor.mute { muteDurations(chat) } else { menu(chat, nested: true) }', modern)
        self.assertIn('control.performPrimaryAction()', modern)
        # Systems without performPrimaryAction keep the old dialog.
        self.assertIn('TGMenuOpener(token: menuFor.token) { if menuFor.mute { muting = chat } else { peeking = chat } }', modern)


if __name__ == '__main__':
    unittest.main()
