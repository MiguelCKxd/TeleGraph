"""Measure the real message-menu geometry at phone, landscape and split-screen sizes."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native/ios/App'
MENU = (APP / 'TGMessageMenu.swift').read_text('utf-8')


class MessageMenuIOS(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swift'), 'Requires Swift')
    def test_bubble_stays_in_place_until_space_runs_out(self):
        geometry = MENU[MENU.index('struct TGMenuGeometry'):].split('@available', 1)[0]
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'menu.swift'
            runner.write_text('import Foundation\n#if canImport(CoreGraphics)\nimport CoreGraphics\n#endif\n' + geometry + """
let phone = CGRect(x: 6, y: 58, width: 390, height: 768)
let actions = CGSize(width: 268, height: 1200)
let body = CGRect(x: 210, y: 540, width: 180, height: 66)
let menu = TGMenuGeometry(source: body, bounds: phone, actions: actions, reactions: true, right: true)
precondition(menu.bubble == body && menu.menu.maxX == body.maxX)
precondition(menu.bar.maxY == body.minY - 8 && menu.menu.minY == body.maxY + 8)
precondition(menu.menu.maxY == phone.maxY)
let bottom = body.offsetBy(dx: 0, dy: 110)
let low = TGMenuGeometry(source: bottom, bounds: phone, actions: actions, reactions: true, right: true)
precondition(low.bubble.minY == phone.maxY - 126 - 8 - body.height)
let short = TGMenuGeometry(source: bottom, bounds: phone, actions: CGSize(width: 250, height: 55),
                           reactions: true, right: true)
precondition(short.bubble == bottom)
// 4.3: the system menu (whole) keeps its height: a high message stays, a low one rises only what the menu needs.
let screen = CGRect(x: 6, y: 70, width: 390, height: 762)
let system = CGSize(width: 250, height: 533)
let high = CGRect(x: 281, y: 130, width: 110, height: 64)
precondition(TGMenuGeometry(source: high, bounds: screen, actions: system, reactions: true, right: true, whole: true).bubble == high)
let lower = high.offsetBy(dx: 0, dy: 160)
let risen = TGMenuGeometry(source: lower, bounds: screen, actions: system, reactions: true, right: true, whole: true)
precondition(risen.bubble.minY == screen.maxY - 8 - system.height - lower.height)
precondition(risen.menu.height == system.height && risen.menu.maxY <= screen.maxY)
for size in [CGSize(width: 240, height: 220), CGSize(width: 800, height: 288),
             CGSize(width: 390, height: 768), CGSize(width: 690, height: 1140)] {
    let area = CGRect(origin: CGPoint(x: 200, y: 60), size: size)
    for right in [true, false] {
        for h in [48, 180, 400, 800, 5200] {
            for y in stride(from: -h, through: Int(size.height) + 60, by: 31) {
                let source = CGRect(x: right ? Int(area.maxX) - 190 : 205, y: y, width: 180, height: h)
                for react in [true, false] {
                    let p = TGMenuGeometry(source: source, bounds: area, actions: actions, reactions: react, right: right)
                    let limit = area.insetBy(dx: -0.001, dy: -0.001)
                    precondition(limit.contains(p.menu) && limit.contains(p.bubble))
                    precondition(!react || (limit.contains(p.bar) && p.bar.maxY < p.bubble.minY))
                    precondition(p.bubble.maxY < p.menu.minY && p.menu.height > 0)
                    precondition(p.scale == 1 && p.bubble.width == source.width)
                    precondition(p.bubble.height <= source.height)
                    if source.height > area.height { precondition(p.bubble.height < source.height) }
                    precondition(right ? p.bubble.maxX == source.maxX : p.bubble.minX == source.minX)
                }
            }
        }
    }
}
""", encoding='utf-8')
            subprocess.run(['swift', str(runner)], check=True)

    def test_both_designs_target_the_bubble_not_the_row(self):
        for name in ('TGChatView.swift', 'TGModernChatView.swift'):
            view = (APP / name).read_text('utf-8')
            self.assertIn('.tgMenuTarget()', view)
            self.assertIn('TGMenuLink(host: messageMenu', view)
            self.assertIn('messageMenu.dismiss()', view)
            self.assertNotIn('TGMessageSheet(', view)
        self.assertIn('conversation.knowsReadTime(', MENU)
        self.assertIn('conversation.readLine(', MENU)
        self.assertIn('anchor.convert(anchor.bounds, to: window)', MENU)
        # Moderno's menu is the system's own again (UIContextMenuInteraction), as in 4.2.
        self.assertIn('UIContextMenuInteraction(delegate: self)', MENU)
        self.assertNotIn('drawHierarchy', MENU)
