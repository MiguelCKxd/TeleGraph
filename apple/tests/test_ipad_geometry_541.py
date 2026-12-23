"""Small Swift tests of the real geometry and focus decisions, without a simulator."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


def part(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


def check(program):
    with tempfile.TemporaryDirectory() as work:
        result = subprocess.run(["swift", "-swift-version", "6", "-"], input="import CoreGraphics\n" + program, cwd=work, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise AssertionError(result.stderr[:1600])
        return result.stdout.strip()


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "Requires Swift")
class WindowGeometry(unittest.TestCase):
    def test_slide_over_keyboard(self):
        boundary = (APP / "TGKeyboardBoundary.swift").read_text()
        if 'enum TGKeyboardFootprint' in boundary:
            logic = part(boundary, "enum TGKeyboardFootprint", "/// A weak link") + """
func height(_ frame: CGRect, _ bounds: CGRect) -> CGFloat {
    TGKeyboardFootprint.lift(frame, in: bounds, safeBottom: 20)
}
"""
        else:
            hold = (APP / "TGChatView.swift").read_text()
            logic = """
func height(_ frame: CGRect, _ bounds: CGRect) -> CGFloat {
    let window = (bounds: bounds, safeAreaInsets: (bottom: CGFloat(20), top: CGFloat(0)))
    var lift: CGFloat = 0
""" + part(hold, '                let docked = frame.maxY', '\n            }') + """
    return lift
}
"""
        result = check("import Foundation\n" + logic + """
let w = CGRect(x: 0, y: 0, width: 320, height: 800)
for (x, y, width, h) in [(400,500,330,300),(-400,500,400,300),(200,500,330,300),
                         (0,410,320,280),(0,800,1024,280),(-404,500,1180,300),
                         (0,746,320,54),(0,510,319,289),(0,0,320,800)] {
    let rect = CGRect(x: x, y: y, width: width, height: h)
    print(Int(height(rect,w)), terminator: " ")
}
""")
        self.assertEqual(result, "0 0 0 0 0 280 34 270 0")

    def test_adjustment_from_hidden_and_extremes(self):
        wide = (APP / "TGWide.swift").read_text()
        if "struct TGDividerDrag" in wide:
            logic = part(wide, "struct TGDividerDrag", "/// The list's side, the divider") + """
func adjust(_ width: CGFloat, _ total: CGFloat, _ grip: CGFloat, _ increment: Bool) -> Double {
    TGDividerDrag.adjusted(width, increment: increment, total: total, grip: grip)
}
"""
        else:
            logic = """
enum Step { case increment, decrement }
func adjust(_ width: CGFloat, _ total: CGFloat, _ grip: CGFloat, _ increment: Bool) -> Double {
    let step = increment ? Step.increment : Step.decrement
""" + part(wide, "            let change: CGFloat = step", "\n        }").replace(
                "windows.saveSide(width: ", "return (") + "\n}\n"
        result = check("import Foundation\n" + logic + """
for grip: CGFloat in [7,14] {
    var width: CGFloat = 0
    for _ in 1...3 {
        let saved = adjust(width, 834, grip, true)
        width = saved == 1 ? 0 : CGFloat(saved)
        print(Int(width), terminator: " ")
    }
    print(Int(adjust(80, 834, grip, false)), Int(adjust(830,834,grip,true)), Int(adjust(0,40,grip,true)))
}
""")
        self.assertEqual(result.splitlines(), ["80 140 200 1 827 1", "80 140 200 1 820 1"])

    def test_rotation_and_fractional_width(self):
        wide = (APP / "TGWide.swift").read_text()
        program = """
import Foundation
final class Probe {
    var widthRevision = 0
    var measured: Probe { self }
    var windows: Probe { self }
    var store: Probe { self }
    var client: Probe { self }
    var windowAccount: String?
    var width: CGFloat = 0
    var viewport = CGSize(width: 1024, height: 850)
    var layout = "auto", textScale: CGFloat = 1, sideWidth: Double = 0
""" + part(wide, '    private var ownWidth:', '    var body: some View') + """
    func measure(_ width: CGFloat) {
""" + part(wide, '.onGeometryChange(for: CGFloat.self) { $0.size.width } action: { width in',
           '        .onChange(of: theme.presentation.splitSections').split("width in", 1)[1] + """
    var split: Bool { canBeWide && !coversAll }
}
let p = Probe()
p.measure(759.75)
p.measure(760)
print(p.split)
p.measure(0)
print(p.width)
for scale: CGFloat in [1,1.25,2] {
    for mode in ["auto","double","single"] {
        p.textScale = scale
        p.layout = mode
        for w: CGFloat in [320,375,559,560,759,760,834,1024,1194,1366,2048] {
            p.measure(w)
            p.sideWidth = 0
            let expected = mode != "single" && w >= scale * (mode == "double" ? 560 : 760)
            precondition(p.split == expected)
            p.sideWidth = w - 160 * scale
            if p.sideWidth >= 2 { precondition(!p.split) }
            p.windowAccount = "secondary"
            p.sideWidth = 0
            precondition(!p.split)
            p.windowAccount = nil
        }
    }
}
let q = Probe()
for n in 0...20000 { q.measure(320 + CGFloat(n)/20) }
print(q.widthRevision)
"""
        self.assertEqual(check(program).splitlines(), ["true", "760.0", "2"])

    def test_repeated_layout_handoff(self):
        keyboard = (APP / "TGKeyboardBoundary.swift").read_text()
        program = "import Foundation\n" + part(keyboard, '@MainActor final class TGComposerFocus', '/// A split navigation') + """
let focus = TGComposerFocus()
focus.editing = (UUID(), 3, 10)
focus.transfer()
focus.transfer()
print(focus.consume(3,10),focus.consume(3,10))
focus.editing = (UUID(), 3, 10)
focus.transfer()
print(focus.consume(3,11),focus.consume(3,10))
focus.editing = (UUID(), 3, 10)
focus.transfer()
print(focus.consume(4,10),focus.consume(3,10))
focus.editing = (UUID(), 3, 10)
focus.transfer()
focus.abandon()
print(focus.consume(3,10))
"""
        self.assertEqual(check(program).splitlines(), ["true false", "false true", "false false", "false"])
