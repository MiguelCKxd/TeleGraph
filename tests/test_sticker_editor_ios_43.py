"""4.3: exercise the photo editor's real Swift placement, alpha brushes and UTF-16 text edits."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


IOS = Path(__file__).resolve().parents[1] / 'native/ios/App'
STICKER = (IOS / 'TGStickerEditor.swift').read_text()
EDITOR = (IOS / 'TGPhotoEditor.swift').read_text()
TOOLS = (IOS / 'TGPhotoTools.swift').read_text()
RENDER = (IOS / 'TGPhotoRender.swift').read_text()


def swift(source):
    with tempfile.TemporaryDirectory() as folder:
        program = Path(folder) / 'sticker'
        subprocess.run(['swiftc', '-swift-version', '6', '-', '-o', program], input=source, text=True, check=True)
        subprocess.run([program], check=True)


class StickerEditor(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Core Graphics')
    def test_move_zoom_rotate_and_mask_round_trip(self):
        placement = STICKER[STICKER.index('struct TGStickerPlacement:'):STICKER.index('struct TGStickerMask:')]
        swift('import Foundation\nimport CoreGraphics\nimport AppKit\ntypealias UIColor = NSColor\n' + placement + r"""
let original = TGStickerPlacement()
for source in [CGSize(width: 1280, height: 720), CGSize(width: 900, height: 1200)] {
    let move = original.changed(by: CGSize(width: 40, height: -30), side: 200, zoom: 1.75, turn: .pi / 3)
    let preview = move.destination(source, side: 200)
    let output = move.destination(source, side: 512)
    let center = CGPoint(x: source.width / 2, y: source.height / 2).applying(preview)
    precondition(abs(center.x - 140) < 1e-8 && abs(center.y - 70) < 1e-8)
    let touch = CGPoint(x: 86, y: 92)
    let masked = touch.applying(preview.inverted())
    let pixel = masked.applying(output)
    precondition(abs(pixel.x / 512 - touch.x / 200) < 1e-8)
    precondition(abs(pixel.y / 512 - touch.y / 200) < 1e-8)
    precondition(abs(move.factor(source, side: 512) / move.factor(source, side: 200) - 2.56) < 1e-8)
}
let clamped = original.changed(by: CGSize(width: -900, height: 900), side: 100, zoom: 100, turn: 0)
precondition(clamped.scale == 6 && clamped.center == CGPoint(x: 0, y: 1))
let canvas = CGContext(data: nil, width: 100, height: 100, bitsPerComponent: 8, bytesPerRow: 400,
                       space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
canvas.setFillColor(NSColor.white.cgColor)
canvas.fill(CGRect(x: 0, y: 0, width: 100, height: 100))
let bytes = canvas.data!.assumingMemoryBound(to: UInt8.self)
let center = CGPoint(x: 50, y: 50)
let offset = 5050 * 4 + 3
precondition(bytes[offset] == 255)
TGStickerStroke(points: [CGPoint(x: 20, y: 50), CGPoint(x: 80, y: 50)], width: 10, erase: true).draw(canvas)
precondition(bytes[offset] == 0 && bytes[offset + 44] == 0 && bytes[2000] == 255)
TGStickerStroke(points: [center], width: 8, erase: false).draw(canvas)
precondition(bytes[offset] == 255 && bytes[offset + 44] == 0)
""")

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Core Image')
    def test_outline_is_white_and_only_expands_the_alpha(self):
        outline = STICKER[STICKER.index('        let border = ceil('):STICKER.index('        guard let result = context.createCGImage(input.composited')]
        swift(r"""
import Foundation
import CoreImage
let size = CGSize(width: 256, height: 256)
let context = CIContext(options: [.useSoftwareRenderer: true])
let subject = CIImage(color: .red).cropped(to: CGRect(x: 48, y: 48, width: 160, height: 160))
let input = subject.composited(over: CIImage(color: .clear).cropped(to: CGRect(origin: .zero, size: size)))
""" + outline + r"""
let rendered = input.composited(over: white).cropped(to: frame)
func sample(_ x: Int) -> [UInt8] {
    var values = [UInt8](repeating: 0, count: 4)
    values.withUnsafeMutableBytes { bytes in
        context.render(rendered, toBitmap: bytes.baseAddress!, rowBytes: 4,
                       bounds: CGRect(x: x, y: 128, width: 1, height: 1),
                       format: .RGBA8, colorSpace: CGColorSpaceCreateDeviceRGB())
    }
    return values
}
precondition(frame.width == 264 && frame.height == 264)
precondition(sample(40)[3] == 0)
precondition(sample(46) == [255, 255, 255, 255])
precondition(sample(52) == [255, 0, 0, 255])
""")

    @unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift')
    def test_custom_emoji_survive_edits_and_replacement_by_same_fallback(self):
        stickers = (IOS / 'TGStickers.swift').read_text()
        draft = stickers[stickers.index('public struct TGDraftEmoji:'):stickers.index('    /// Received messages carry')]
        draft += stickers[stickers.index('    static func follow('):stickers.index("    /// Those the text still holds")] + '}\n'
        text = RENDER[RENDER.index('struct TGPhotoText:'):RENDER.index('    /// Draw attachments')] + '}\n'
        emoji = STICKER[STICKER.index('enum TGStickerEmoji {'):STICKER.index('@available', STICKER.index('enum TGStickerEmoji {'))]
        swift('import Foundation\n' + draft + r"""
enum UIColor { static let white = 0 }
typealias UIImage = Int
struct TGComposerChoice { var start: Int; var end: Int }
struct TGStickerDoc { let docID: String?; let emoji: String; var standard = false }
""" + text + emoji + r"""
let left = "👩🏽‍🚀 "
let alt = "💫"
var caption = TGPhotoText(string: left + "test!")
let first = TGStickerDoc(docID: "123", emoji: alt)
let second = TGStickerDoc(docID: "456", emoji: alt)
let place = TGComposerChoice(start: left.utf16.count, end: left.utf16.count + 4)
let end = caption.insert(first, image: 10, selection: place)
precondition(caption.string == left + alt + "!" && end == left.utf16.count + alt.utf16.count)
let same = TGComposerChoice(start: left.utf16.count, end: end)
let next = caption.insert(second, image: 20, selection: same)
precondition(next == end && caption.emoji.count == 1 && caption.pictures == ["456": 20])
_ = caption.insert(first, image: 30, selection: TGComposerChoice(start: 0, end: 0))
precondition(caption.emoji.map(\.id) == ["123", "456"])
precondition(caption.emoji.last?.at == left.utf16.count + alt.utf16.count)
caption.change("¡" + caption.string)
precondition(caption.emoji.first?.at == 1)
caption.change("¡" + left + alt + "!")
precondition(caption.emoji.map(\.id) == ["456"] && caption.pictures == ["456": 20])
caption.change("")
precondition(caption.emoji.isEmpty && caption.pictures.isEmpty)
precondition(TGStickerEmoji.clean("x19 😂👩🏽‍🚀🇪🇸1️⃣❤️🙂") == "😂👩🏽‍🚀🇪🇸1️⃣❤️")
""")

    def test_photo_actions_are_account_bound_and_respect_protection(self):
        for name in ('TGChatView.swift', 'TGModernChatView.swift'):
            chat = (IOS / name).read_text()
            self.assertIn('TGMenuCommands(store: store, conversation: conversation, chat: chat)', chat)
            commands = (IOS / 'TGMessageMenu.swift').read_text()
            self.assertIn('TGStickerRequest(store: store, chat: chat, message: message)', commands)
            self.assertIn('TGPhotoEditor(store: store, sticker: request)', chat)
            self.assertIn('"Create sticker"', commands)
            if name == 'TGModernChatView.swift':
                self.assertIn('profile || profileIDs?.contains(seed.id) == true', chat)
                self.assertIn('covered: showingProfile || viewer != nil || stickerPhoto != nil', chat)
            else:
                self.assertIn('covered: profile || viewer != nil || stickerPhoto != nil', chat)
        self.assertIn('photo.kind == "image", chat.forwards([photo])', STICKER)
        self.assertIn('TGAlbumTile.pressed', STICKER)
        self.assertIn('store.client.bound(to: account).resource("/media"', STICKER)
        self.assertIn('guard request.current(store)', STICKER)
        self.assertIn('threadRoot: request.thread.map', STICKER)
        self.assertIn('topicId: request.topic.map', STICKER)
        self.assertIn('replyTo: reply.map', STICKER)
        self.assertIn('store.conversation.replyTo == reply', STICKER)
        for action in ('send', 'favorite', 'create', 'add'):
            self.assertIn('submit("' + action + '"', STICKER)

    def test_transparency_and_text_reopening(self):
        self.assertIn('VNGenerateForegroundInstanceMaskRequest()', STICKER)
        self.assertIn('stickerCutout(png:', STICKER)
        self.assertIn('blendMode: .destinationIn', STICKER)
        self.assertIn('CIMorphologyMaximum', STICKER)
        self.assertIn('CGSize(width: 512, height: 512)', STICKER)
        self.assertIn('document.marks.draw(on: square)', STICKER)
        self.assertIn('layer = last.layer', EDITOR)
        self.assertIn('.tgTapHold(0.4, tap: select, hold: decal.caption == nil ? nil : edit)', TOOLS)
        self.assertIn('editing = item; textSheet = true', EDITOR)
        self.assertIn('emojiOnly: true', TOOLS)
        self.assertIn('.tgEmojiImages(store, caption.emoji, $frames)', TOOLS)
        self.assertIn('TGStickerMotion.load(url, size: 128)?.images.first', TOOLS)
        self.assertIn('let attachment = NSTextAttachment()', RENDER)
        self.assertIn('caption.insert(doc, image: image, selection: choice)', TOOLS)
