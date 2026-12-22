"""One vector outline for each iOS bubble, its preview and its header blur."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


def source(name):
    return (APP / (name + ".swift")).read_text()


class AppleBubbleTails(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires SwiftUI")
    def test_contour_geometry_and_reflection(self):
        swift = source("TGChatThemeViews").split("@available(iOS 17.0, *)\nextension EnvironmentValues")[0] + r"""
let box = CGRect(x: 4, y: 12, width: 166, height: 50)
let y = box.maxY
for radius: CGFloat in [0, 3, 12, 13.9, 14, 16, 18, 30] {
    let original = RoundedRectangle(cornerRadius: radius, style: .continuous)
    for out in [false, true] {
        for rtl in [false, true] {
            let plain = TGChatBubbleOutline(base: original, out: out, rtl: rtl, tail: false, radius: radius)
            precondition(plain.extra == 0 && plain.path(in: box) == original.path(in: box))
            let curved = TGChatBubbleOutline(base: original, out: out, rtl: rtl, tail: true, radius: radius)
            precondition(curved.extra == 6)
            let path = curved.path(in: box)
            let right = out != rtl
            let end = right ? box.maxX - 6 : box.minX + 6
            let x = end + (right ? 2 : -2)
            precondition(path.contains(CGPoint(x: x, y: y - 0.6)))
            precondition(!path.contains(CGPoint(x: x, y: y - 8)))
            precondition(path.contains(CGPoint(x: box.midX, y: box.midY)))
            precondition(box.insetBy(dx: -0.01, dy: -0.01).contains(path.boundingRect))
            let tiny = curved.path(in: CGRect(x: 0, y: 0, width: 27, height: 15))
            precondition(CGRect(x: -0.1, y: -0.1, width: 27.2, height: 15.2).contains(tiny.boundingRect))
            precondition(curved.path(in: .zero).boundingRect.width == 0)
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "Tails.swift"
            path.write_text(swift)
            exe = path.with_suffix("")
            subprocess.run(["swiftc", "-swift-version", "6", str(path), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, cwd=temporary)

    def test_previews_and_chat_use_the_same_geometry(self):
        self.assertIn("var bubbleTails = false", source("TGTheme"))
        self.assertIn('bubbleTails = value["bubble_tails"]?.bool == true', source("TGTheme"))
        self.assertIn('"bubble_tails": .bool(false)', source("TGSettings"))
        self.assertIn('key: "p:bubble_tails"', source("TGSettings"))
        for name in ("TGChatView", "TGModernChatView"):
            view = source(name)
            self.assertIn("TGChatBubbleOutline(", view)
            self.assertIn("message.keyboard.isEmpty", view)
            self.assertIn('message.kind != "sticker"', view)
            self.assertIn(".padding(shape.edge, shape.extra)", view)
            self.assertIn(".padding(shape.edge, -shape.extra)", view)
        self.assertEqual(source("TGModernChatView").count(".tgProtectBubble(shape, enabled:"), 2)
        self.assertIn("bubble.shape.path(in:", source("TGListSurface"))
        self.assertIn("tails: theme.bubbles && theme.presentation.bubbleTails", source("TGChatPreview"))
        self.assertIn("TGModernMessageView(store:", source("TGChatPreview"))
        self.assertIn("TGChatBubbleOutline(", source("TGWallpaperViews"))
        self.assertIn(".clipShape(received)", source("TGChatThemeViews"))
        self.assertIn(".clipShape(sent)", source("TGChatThemeViews"))
