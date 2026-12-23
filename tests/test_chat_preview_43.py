"""4.3: «Vista previa» of a chat from the list (opened without marking it as read, as in Web) and
Moderno's «Menú del chat» swipe opening the same scrollable menu as holding the row."""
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
        self.assertIn('api.open(peer: Self.number(peer), read: previewing ? .bool(false) : nil, account: account.map(JSONValue.string))', conversation)
        self.assertIn('api.bound(to: account).read(peer: Self.number(peer))', conversation)
        self.assertIn('result.bool == true || result.object != nil', conversation)
        self.assertIn('api.open(peer: Self.number(peer), read: preview ? .bool(false) : nil, account: account.map(JSONValue.string))', conversation)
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
        self.assertIn('api.open(peer = peer, read = if (previewing) false else Unset, account = account)', conversation)
        self.assertIn('forAccount(owner).callOnce("read", params("peer" to peer))', conversation)
        self.assertIn('open(peer = peer, read = !mutable.value.preview, account = owner)', conversation)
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
        self.assertIn('guard preview, let peer, let account, current(peer, account), !store.locked else { return }', conversation)

    def test_modern_swipe_menu_is_the_long_press_menu(self):
        modern = read(IOS / 'TGModern.swift')
        self.assertIn('Button { peek.show(chat, in: store) }', modern)
        self.assertIn('TGPeekGesture(feedback: showPressFeedback, glass: glassFolders)', modern)
        self.assertIn('if !editingList { peek.show(chat, in: store) }', modern)
        self.assertIn('pressFeedback && chatListMenu == .telegraph && !editingList', modern)
        self.assertIn('TGChatPeekOverlay(store: store', modern)
        self.assertIn('menu(chat, nested: true)', modern)
        # A mute-only swipe still opens its native submenu or the fallback dialog.
        self.assertIn('control.performPrimaryAction()', modern)
        self.assertIn('TGMenuOpener(token: muteMenu.token) { muting = chat }', modern)

    def test_scrolling_peek_and_explicit_preview_are_separate(self):
        peek = read(IOS / 'TGChatPreview.swift')
        modern = read(IOS / 'TGModern.swift')
        self.assertIn('guard !peek.blocking else { return }', modern)
        self.assertIn('onDismiss: { peek.finished(store, chats: chats) }', modern)
        self.assertIn('store.conversation.previewNext = chat.id; path.append(.chat(chat))', modern)
        self.assertIn('TGPeekTranscript', peek)
        self.assertIn('TGPeekActions', peek)
        self.assertIn('.tgGlass(store.theme', peek)
        self.assertIn('args: ["before": .number(Double(before))]', peek)
        self.assertIn('cursor < before', peek)
        self.assertIn('store.account == target.account', peek)
        self.assertIn('store.revision == target.revision', peek)
        self.assertIn('requestedBefore == before', peek)
        self.assertIn('!Task.isCancelled', peek)
        self.assertNotIn('store.conversation.', peek)
        self.assertNotIn('markRead(', peek)

    def test_telegraph_returns_only_the_lifted_row(self):
        peek = read(IOS / 'TGChatPreview.swift')
        modern = read(IOS / 'TGModern.swift')
        self.assertIn('peek.lifted == chat.id && peek.request != nil ? 0 : 1', modern)
        self.assertIn('target.source != nil, current != nil', peek)
        self.assertIn('presentation.lifted = target.chat.id', peek)
        self.assertIn('lifted = nil', peek)
        self.assertIn('returning ? presentation.destination : target.source', peek)
        self.assertIn('!store.theme.reduceMotion && !reduceMotion', peek)
        self.assertIn('content.opacity(compact ? 1 : 0)', peek)
        self.assertIn('content.opacity(compact ? 0 : 1)', peek)

    def test_preview_injects_playback_context_for_lazy_voice_and_music_rows(self):
        peek = read(IOS / 'TGChatPreview.swift').split('struct TGReadOnlyChatPeek:', 1)[1].split('final class TGPeekPresentation:', 1)[0]
        self.assertIn('@State private var previewAudio = TGChatAudio()', peek)
        self.assertIn('transcript.environment(previewAudio).allowsHitTesting(false)', peek)
        self.assertNotIn('previewAudio.toggle(', peek)
        self.assertIn('LazyVStack', peek)

    def test_menu_order_and_dismissal(self):
        modern = read(IOS / 'TGModern.swift')
        menu = modern.split('private func menu(_ chat: TGChat', 1)[1].split('private func muteOrUnmute', 1)[0]
        actions = ('"Select"', 'TGModernChatActions(', '"Abrir chat"', '"Preview"', '"Scheduled messages"',
                   'chats.markRead', 'chats.pin', 'muteDurations(chat)', 'chats.archive', 'chats.movePin',
                   'store.chatTools', 'store.endings')
        indices = [menu.index(action) for action in actions]
        self.assertEqual(indices, sorted(indices))
        peek = read(IOS / 'TGChatPreview.swift')
        self.assertIn('.onTapGesture { presentation.close() }', peek)
        self.assertIn('.accessibilityAction(.escape)', peek)
        self.assertIn('presentation.close(then: action)', peek)
        self.assertIn('pending = nil', peek)
        self.assertNotIn('UIContextMenuInteraction', peek)


if __name__ == '__main__':
    unittest.main()
