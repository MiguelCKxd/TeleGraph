"""5.2.1: live menu targets, one TextKit input and configurable formatting in both designs."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

IOS = Path(__file__).resolve().parents[1] / 'native' / 'ios'
APP = IOS / 'App'


def read(name):
    return (APP / (name + '.swift')).read_text(encoding='utf-8')


def section(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


class Composer(unittest.TestCase):
    def test_both_designs(self):
        for name in ('TGChatView', 'TGModernChatView'):
            chat = read(name)
            self.assertIn('TGMenuLink(host: messageMenu, message: message, modern:', chat)
            self.assertIn('theme.presentation.largeEmoji ? message.bigEmoji', chat)
            self.assertIn('focus: $focused, formatting: formatting, emoji:', chat)
            self.assertLess(chat.index('formatPosition == "above"'), chat.index('formatPosition == "below"'))
            self.assertIn('focused: focused, hasText: !text.isEmpty', chat)
        rich = read('TGRichText')
        self.assertIn('if theme.presentation.largeEmoji, !store.asciiText', rich)
        field = read('TGInlineEmoji')
        self.assertIn('triple.numberOfTapsRequired = 3', field)
        self.assertIn('triple.cancelsTouchesInView = false', field)
        self.assertIn('view.selectAll(nil)', field)
        self.assertIn('var actions = suggestedActions', field)
        self.assertIn('actions.insert(format, at:', field)
        self.assertIn('formatting.apply(item.style, to: selection)', field)
        self.assertIn('formatting.apply(item.style, to: choice)', rich)
        self.assertNotIn('formatting:', section(read('TGPhotoTools'), 'TGEmojiField(', '.tgEmojiImages('))

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swift'), 'Requires Swift')
    def test_ranges_preferences_and_edits(self):
        rich = read('TGRichText')
        menu = read('TGMessageMenu')
        client = (IOS / 'TGClient.swift').read_text(encoding='utf-8')
        program = '''
import Foundation
import struct SwiftUI.LongPressGesture
public struct Color: Sendable, Equatable { let hex: String }
''' + section(client, 'public enum JSONValue:', 'public enum TGClientError') + section(
            read('TGSettings'), 'public struct TGSettingOption:', '/// This choice belongs') + section(
            read('TGMessageTools'), 'struct TGTranslationTarget:', '/// A sheet raised') + section(
            read('TGTheme'), 'enum TGGestureSetting:', '@available(iOS') + section(
            rich, 'public struct TGFormat:', '// MARK: the views') + section(
            rich, 'extension TGPresentation {', '/// The system') + '''
struct TGMessage: Equatable {
    let id: Int64
    var editedAt: Double?
    var text = "first"
    var caption: String?
    var formats: [TGFormat] = []
    var emoji: [String] = []
    var protected = false
    var album: String?
    var albumItems: [TGMessage] = []
}
enum TGChatRows {
    static func lowerBound(_ messages: [TGMessage], _ id: Int64) -> Int {
        messages.firstIndex { $0.id >= id } ?? messages.endIndex
    }
}
@MainActor final class TGMessageMenuHost {}
struct TGMenuContent {
    let message: TGMessage
''' + section(menu, '    func matches(_ messages:', '@available(iOS') + section(
            menu, '@MainActor struct TGMenuLink:', '@available(iOS') + r'''
let baseline = TGPresentation()
precondition(baseline.largeEmoji && baseline.suggestAnimatedEmoji && baseline.stickerSuggestions == "all")
precondition(baseline.formatPosition == "below" && baseline.formatVisibility == "selection")
precondition(baseline.translation.mode == .ask && baseline.gestures.doubleTapMS == 0)
let configured = TGPresentation(["translation_mode": "fixed", "translation_language": "es", "double_tap_ms": 450])
precondition(configured.translation.resolve(appLanguage: "ca") == "es" && configured.gestures.doubleTapMS == 450)
precondition(configured.formatPosition == baseline.formatPosition && configured.formatVisibility == baseline.formatVisibility)
for place in ["above", "below", "menu"] {
    for mode in ["always", "keyboard", "typing", "selection"] {
        let options = TGPresentation(["format_position": .string(place), "format_visibility": .string(mode),
                                      "large_emoji": false, "suggest_animated_emoji": false, "sticker_suggestions": "none"])
        precondition(!options.largeEmoji && !options.suggestAnimatedEmoji && options.stickerSuggestions == "none")
        for flags in 0..<8 {
            let focus = flags & 1 != 0, text = flags & 2 != 0, selected = flags & 4 != 0
            let show = ["always": true, "keyboard": focus, "typing": text, "selection": focus && text && selected]
            precondition(options.showsFormatBar(focused: focus, hasText: text, selected: selected)
                         == (place != "menu" && show[mode] == true))
        }
    }
}
let text = "👩‍🎤 uno\ndos 😀"
let start = "👩‍🎤 ".utf16.count, end = start + "uno\ndos".utf16.count
let styles = TGDraftFormat.styles.map(\.style)
precondition(styles == ["quote","spoiler","bold","italic","code","link","date","strike","underline","pre","collapsed_quote","clear"])
for style in styles.dropLast() {
    let argument = ["link":"https://telegram.org", "date":"1797681600", "pre":"swift"][style] ?? ""
    let draft = TGDraftFormat.applied([], text: text, start: start, end: end, style: style, argument: argument)
    precondition(draft.first?.text == "uno\ndos")
    let spans = TGDraftFormat.spans(draft, in: text)
    precondition(TGDraftFormat.list(spans, text: text) == draft)
    let blocks = TGRichText.blocks(text, formats: draft.formats, links: true)
    if style == "date" { precondition(blocks[0].runs[1].date?.date.timeIntervalSince1970 == 1797681600) }
    if style == "pre" { precondition(blocks[1].code && blocks[1].language == "swift") }
    precondition(TGDraftFormat.cleared(draft, start: start, end: end).isEmpty)
}
let locale = Locale(identifier: "es")
precondition(TGFormattedDate("1797681600")?.display(locale) == nil)
precondition(TGFormattedDate("1797681600:50")?.display(locale)?.isEmpty == false)
precondition(TGFormattedDate("1797681600:1")?.display(locale)?.isEmpty == false)
for invalid in ["", "-1", "abc", "1:3", "1:6", "1:24", "1:64", "1:1:0", "9999999999"] {
    precondition(TGFormattedDate(invalid) == nil)
}
let a = TGMessage(id: 1, editedAt: 4)
var b = a
b.text = "same second"
let host = TGMessageMenuHost()
@MainActor func link(_ message: TGMessage) -> TGMenuLink {
    TGMenuLink(host: host, message: message, modern: true) { TGMenuContent(message: message) }
}
precondition(link(a) == link(a) && link(a) != link(b))
precondition(!link(a).content().matches([b]) && link(b).content().matches([b]))
b.editedAt = 5
let photo = TGMessage(id: 2)
var album = a
album.albumItems = [a, photo]
precondition(!link(album).content().matches([b, photo]))
album.albumItems = [b, photo]
precondition(link(album).content().matches([b, photo]))
precondition(!link(album).content().matches([b]))
b.protected = true
precondition(!link(album).content().matches([b, photo]))
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'main.swift'
            runner.write_text(program, encoding='utf-8')
            subprocess.run(['swift', '-swift-version', '6', str(runner)], check=True)
