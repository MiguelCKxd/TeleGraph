"""5.0.1.1: «Telegram AI» from the send button's menu opens the same writer as the «Ai» button, on iOS,
Android and Web; a message being edited keeps the short list (proofread, emojis, translation)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


class AISendMenu(unittest.TestCase):
    def test_ios_opens_the_writer_unless_editing(self):
        compose = read('native/ios/App/TGCompose.swift')
        self.assertIn('if conversation.editing == nil {\n                    TGAIWriterEntry(', compose)
        writer = read('native/ios/App/TGAIWriter.swift')
        self.assertIn('struct TGAIWriterEntry: View', writer)
        self.assertIn('TGAIWriter(store: store, conversation: conversation, input: input, modern: modern, finish: close)', writer)
        self.assertIn('store.toast = store.t("Escribe un mensaje")', writer)

    def test_android_starts_in_the_writer_unless_editing(self):
        views = read('native/android/App/TGComposeViews.kt')
        self.assertIn('mutableStateOf(if (input.editing == null) TGAIOptions() else null)', views)

    def test_web_opens_the_writer_unless_editing(self):
        app = read('src/tg_ascii_mobile/web/app.js')
        self.assertIn('if (!state.editing && window.tgAIWriter) return window.tgAIWriter.classic(field);', app)


if __name__ == '__main__':
    unittest.main()
