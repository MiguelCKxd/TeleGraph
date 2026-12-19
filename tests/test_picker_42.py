"""4.2 points 7–8: message times, emoji and sticker controls, and the 4.2 chat strings.

The JVM store fixture also exercises saving both switches through the local server.
"""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

from tg_ascii import i18n
from tg_ascii.translations import CATALOGUES
from tg_ascii_mobile import strings, translations_mobile_42b as labels

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native/ios/App'
ANDROID = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class Picker(unittest.TestCase):
    @unittest.skipUnless(native.swift_available(), 'Requires Swift')
    def test_swift_menu_follows_the_setting_and_keeps_the_day(self):
        swift = (IOS / 'TGConversation.swift').read_text()
        start = swift.index('private func menuDate(')
        end = swift.index('/// Whether Telegram can tell', start)
        program = '''
import Foundation
struct TGMessage { let editedAt: Double? }
struct Value { let bool: Bool }
struct TGJoined { static func locale(_ name: String) -> Locale { Locale(identifier: name) } }
struct Store {
    var settings = [String: Value]()
    var language = "es_ES"
    func t(_ key: String) -> String { key }
}
struct Conversation {
    var store = Store()
''' + swift[start:end] + '''
}
var chat = Conversation()
precondition(chat.editedLine(TGMessage(editedAt: nil)) == nil)
let now = floor(Date().timeIntervalSince1970 / 60) * 60
for language in ["es_ES", "en_US"] {
    chat.store.language = language
    for seconds in [nil, true, false] as [Bool?] {
        chat.store.settings["show_seconds"] = seconds.map { Value(bool: $0) }
        for minute in [now, now - 7 * 86400] {
            let atStart = chat.editedLine(TGMessage(editedAt: minute))!
            let later = chat.editedLine(TGMessage(editedAt: minute + 42))!
            precondition((atStart != later) == (seconds == true))
            // 5.0: in numbers like the read time: «dd/MM/yyyy HH:mm» before today, the time alone today.
            precondition((later.range(of: #"\d{2}/\d{2}/\d{4} \d{2}:\d{2}"#, options: .regularExpression) != nil)
                         == (minute != now))
            precondition(!later.contains(" · "))
            precondition(later.hasPrefix(minute == now ? "Edited today at " : "Edited at "))
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'menu'
            subprocess.run(['swiftc', '-swift-version', '6', '-', '-o', exe], input=program, text=True, check=True)
            subprocess.run([exe], check=True)

    def test_ios_chats_inverts_the_existing_preference(self):
        settings = (IOS / 'TGSettings.swift').read_text().split('private func chats()', 1)[1].split('private func notifications()', 1)[0]
        self.assertIn('key: "n:keep_picker"', settings)
        self.assertIn('look["native"]?["close_picker"]?.bool == false', settings)
        look = (IOS / 'TGSettingsLook.swift').read_text()
        self.assertIn('"close_picker": .bool(value.bool != true)', look)
        self.assertNotIn('("close_picker",', look)
        sheets = (IOS / 'TGStickers.swift').read_text()
        self.assertIn('let close = choosing || theme.closePicker', sheets)
        self.assertIn('let close = theme.closePicker', sheets)

    def test_ios_scroll_view_cancels_the_press_in_picker_and_pack(self):
        source = (IOS / 'TGStickers.swift').read_text()
        cell = source[source.index('private struct TGStickerPressStyle'):source.index('struct TGStickerSheet:')]
        self.assertIn('.onChange(of: configuration.isPressed)', cell)
        self.assertIn('waiting?.cancel()', cell)
        self.assertIn('if !held { use() }', cell)
        # 5.1: the hold may show a preview; VoiceOver keeps «View pack».
        self.assertIn('Button(store.t("View pack"), action: action)', cell)
        self.assertIn('packAction ?? hold', cell)
        self.assertNotIn('.tgTapHold(', cell)
        self.assertEqual(source.count('.presentationContentInteraction(.scrolls)'), 2)
        self.assertEqual(source.count('TGStickerCell(store:'), 2)

    def test_android_cell_observes_scroll_without_consuming_moves(self):
        source = (ANDROID / 'TGStickerViews.kt').read_text()
        cell = source[source.index('private suspend fun AwaitPointerEventScope.stickerReleased'):source.index('private fun TGStickerGrid')]
        self.assertIn('PointerEventPass.Final', cell)
        self.assertIn('viewConfiguration.touchSlop', cell)
        self.assertIn('change.isConsumed', cell)
        self.assertNotIn('.consume()', cell)
        self.assertIn('onLongClick(store.t("View pack"))', cell)
        self.assertIn('if (tap == true) currentUse()', cell)
        self.assertIn('if (tap == null) currentHold', cell)
        self.assertEqual(source.count('TGStickerGrid(store, '), 4)

    def test_translations_cover_every_mobile_language(self):
        strings.install()
        self.assertIs(CATALOGUES['ro-MD'], CATALOGUES['ro'])
        self.assertNotIn('de', labels.LABELS)
        self.assertTrue(set(labels.KEYS).issubset(strings.web_keys()))
        for code in i18n.LANGUAGES.keys() - {'en'}:
            catalogue = CATALOGUES[code]
            expected = labels.LABELS['ro' if code == 'ro-MD' else code]
            self.assertEqual(tuple(catalogue[key] for key in labels.KEYS), expected, code)
            self.assertTrue(all(word.strip() for word in expected), code)
        self.assertEqual(CATALOGUES['es']['Keep the emoji and sticker picker open'], 'Mantener abierto el selector de emoji y stickers')
