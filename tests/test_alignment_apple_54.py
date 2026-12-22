"""5.4. Physical alignment, first-frame status colours, account isolation."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


def read(name):
    return (APP / (name + ".swift")).read_text(encoding="utf-8")


def part(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


class AlignmentApple(unittest.TestCase):
    def test_native_entry_points_and_preserved_editor(self):
        for file in ("TGChatListView", "TGModern"):
            self.assertIn(".tgTextAlignment(theme, .name)", read(file))
            self.assertIn(".tgTextAlignment(theme, .preview)", read(file))
        for file in ("TGChatPreview", "TGMessageMenu", "TGTerminal"):
            self.assertIn(".tgTextAlignment(theme, .menu)", read(file))
        self.assertIn(".tgTextAlignment(theme, .sheet)", read("TGTerminal"))
        self.assertIn(".tgTextAlignment(theme, .header)", read("TGModernChatView"))
        self.assertIn("conversation: true", read("TGChatView"))
        self.assertIn(".tgTextAlignment(theme, .message, width: nil)", read("TGWallpaperViews"))
        self.assertIn("theme.presentation.placement(.message)", read("TGRichText"))
        self.assertIn(".tgTextAlignment(theme, .composer)", read("TGRichText"))
        field = read("TGInlineEmoji")
        self.assertIn("guard view.markedTextRange == nil", field)
        self.assertIn("formatting != nil ? theme.presentation.placement(.composer).paragraph : .natural", field)
        self.assertIn("view.textAlignment != alignment", field)
        self.assertIn("paragraph.alignment = view.decoratedAlignment", field)
        self.assertIn("if let tint, let image = frame ?? fallback", field)
        self.assertIn("theme.accentFill(theme.strong)).mask(artwork)", field)

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Swift 6 with SwiftUI")
    def test_defaults_rtl_refresh_and_first_frame_cache(self):
        client = (APP.parent / "TGClient.swift").read_text()
        theme = read("TGTheme")
        program = '''
import Foundation
import struct SwiftUI.LongPressGesture
import enum SwiftUI.TextAlignment
import struct SwiftUI.Alignment
import struct SwiftUI.HorizontalAlignment
import enum SwiftUI.LayoutDirection
import AppKit
public struct Color: Sendable, Equatable { let hex: String }
''' + part(client, 'public enum JSONValue:', 'public enum TGClientError') + part(
            read("TGSettings"), 'public struct TGSettingOption:', '/// This choice belongs') + part(
            read("TGMessageTools"), 'struct TGTranslationTarget:', '/// A sheet raised') + part(
            theme, 'enum TGGestureSetting:', '@available(iOS') + part(
            theme, 'enum TGAlignedElement:', '@available(iOS') + part(
            read("TGInlineEmoji"), '@MainActor enum TGStatusTint {', '/// 5.0.1: an emoji status') + '''
@MainActor class TGClient {
    var count = 0
    var fail = false
    func telegramPanel(account: JSONValue, page: JSONValue, peer: JSONValue, args: JSONValue) async throws -> JSONValue {
        precondition(page.string == "status_style" && args["document_id"]?.string == "123" && peer.int == 0)
        count += 1
        await Task.yield()
        if fail { throw URLError(.notConnectedToInternet) }
        return ["tint": .bool(account.string == "A")]
    }
}
struct Tray {
    let presentation: TGPresentation
}
struct StoryLayout {
    let direction: LayoutDirection
    let theme: Tray
''' + part(read('TGListStories'), '    private var trayAlignment:', '    var body:') + '''
    var alignment: Alignment { trayAlignment }
}
@main struct Check {
    @MainActor static func main() async {
        let baseline = TGPresentation()
        precondition(TGAlignedElement.allCases.count == 8)
        for key in TGAlignedElement.allCases {
            precondition(baseline.placement(key) == .auto)
            let set = TGPresentation(.object([key.rawValue: "right"]))
            precondition(set.placement(key) == .right)
            precondition(TGAlignedElement.allCases.filter { set.placement($0) == .auto }.count == 7)
            let invalid = TGPresentation(.object([key.rawValue: "unexpected"]))
            precondition(invalid.placement(key) == .auto)
        }
        precondition(TGPlacement.left.anchor(rtl: false) == .leading)
        precondition(TGPlacement.left.anchor(rtl: true) == .trailing)
        precondition(TGPlacement.right.anchor(rtl: false) == .trailing)
        precondition(TGPlacement.right.anchor(rtl: true) == .leading)
        precondition(TGPlacement.center.anchor(rtl: true) == .center)
        precondition(TGPlacement.auto.paragraph == .natural && TGPlacement.right.paragraph == .right)
        for rtl in [true, false] {
            for mode in ["left","center","right","unrecognized"] {
                let set = TGPresentation(["story_alignment": .string(mode)])
                let layout = StoryLayout(direction: rtl ? .rightToLeft : .leftToRight, theme: Tray(presentation:set))
                let expected: Alignment = mode == "left" ? (rtl ? .trailing : .leading) :
                    mode == "right" ? (rtl ? .leading : .trailing) : .center
                precondition(layout.alignment == expected)
            }
        }
        let client = TGClient()
        precondition(TGStatusTint.cached(owner:"A",id:"123") == nil)
        async let first = TGStatusTint.usesAccent(client,owner:"A",id:"123")
        async let second = TGStatusTint.usesAccent(client,owner:"A",id:"123")
        let result = await (first,second)
        precondition(result.0 && result.1 && client.count == 1)
        precondition(TGStatusTint.cached(owner:"A",id:"123") == true)
        precondition(TGStatusTint.cached(owner:"B",id:"123") == nil)
        let regular = await TGStatusTint.usesAccent(client,owner:"B",id:"123")
        precondition(!regular && client.count == 2 && TGStatusTint.cached(owner:"B",id:"123") == false)
        client.fail = true
        _ = await TGStatusTint.usesAccent(client,owner:"C",id:"123")
        precondition(TGStatusTint.cached(owner:"C",id:"123") == nil)
        client.fail = false
        _ = await TGStatusTint.usesAccent(client,owner:"C",id:"123")
        precondition(client.count == 4 && TGStatusTint.requests.isEmpty)
    }
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'Check.swift'
            binary = Path(tmp) / 'check'
            src.write_text(program)
            subprocess.run(['swiftc','-swift-version','6','-parse-as-library',str(src),'-o',str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
