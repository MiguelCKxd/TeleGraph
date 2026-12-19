"""5.0.1: the top of a chat says when older messages are loading and where the conversation begins, and
the sticker decoder on iOS stays alive (in the window, with a time limit) so animations keep playing."""
import pathlib
import unittest

from tg_ascii_mobile import strings

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANDROID = ROOT / 'native/android/App'
IOS = ROOT / 'native/ios/App'
KEYS = ('Loading earlier messages…', 'Beginning of the conversation')


def read(path):
    return path.read_text(encoding='utf-8')


class HistoryEdge(unittest.TestCase):
    def test_both_texts_are_translated(self):
        from tg_ascii_mobile import translations_mobile_501 as texts
        self.assertEqual(texts.KEYS, KEYS)
        for language, words in texts.LABELS.items():
            self.assertEqual(len(words), 2, language)
            self.assertTrue(all(word.strip() for word in words), language)
        strings.install()
        from tg_ascii.translations import CATALOGUES
        spanish = CATALOGUES['es']
        self.assertEqual(spanish['Loading earlier messages…'], 'Cargando mensajes anteriores…')
        self.assertEqual(spanish['Beginning of the conversation'], 'Inicio de la conversación')

    def test_native_clients_ask_for_the_texts(self):
        for path in (IOS / 'TGStore.swift', ANDROID / 'TGStore.kt'):
            text = read(path)
            for key in KEYS:
                self.assertIn(f'"{key}"', text, path.name)

    def test_ios_list_shows_loading_and_beginning(self):
        chat = read(IOS / 'TGChatView.swift')
        self.assertIn('struct TGHistoryEdge: View', chat)
        self.assertIn('TGHistoryEdge(text: conversation.store.t("Loading earlier messages…"), busy: true)', chat)
        # 5.0.1.1: the loading row heads the list while older messages remain, not only once they are asked for.
        self.assertIn('if !conversation.reachedStart {', chat)
        self.assertIn('} else if !conversation.detached {', chat)

    def test_android_lists_show_loading_and_beginning(self):
        chat = read(ANDROID / 'TGChatView.kt')
        self.assertIn('internal fun TGHistoryEdge(text: String, busy: Boolean, retry: (() -> Unit)? = null)', chat)
        # 5.1: the row spins only while the page is on its way; a failed page offers «Retry» instead of spinning for ever.
        self.assertIn('TGHistoryEdge(store.t("Loading earlier messages…"), busy = true)', chat)
        self.assertIn('TGHistoryEdge(store.t("Retry"), busy = false) { store.launch { store.conversation.older() } }', chat)
        self.assertIn('olderFailed = it.olderFailed + 1', read(ANDROID / 'TGConversation.kt'))
        for name in ('TGChatView.kt', 'TGModernChatView.kt'):
            text = read(ANDROID / name)
            self.assertIn('TGOlderEdge(store, conversation)', text, name)
            self.assertIn('if (conversation.messages.isNotEmpty() && !conversation.reachedStart) item(key = "older")', text, name)
            self.assertIn('TGHistoryEdge(store.t("Beginning of the conversation"), busy = false)', text, name)


class StickerDecoder(unittest.TestCase):
    def test_decoder_lives_in_the_window_and_gives_up_after_a_while(self):
        motion = read(IOS / 'TGStickerMotion.swift')
        self.assertIn('window.insertSubview(decoder, at: 0)', motion)
        self.assertIn('try? await Task.sleep(for: .seconds(12))', motion)
        self.assertIn('private final class TGOnce', motion)

    def test_frames_keep_playing_while_scrolling(self):
        motion = read(IOS / 'TGStickerMotion.swift')
        self.assertIn('TimelineView(.animation(minimumInterval:', motion)
        self.assertNotIn('TimelineView(.periodic(from: .now, by: max(0.032', motion)


if __name__ == '__main__':
    unittest.main()
