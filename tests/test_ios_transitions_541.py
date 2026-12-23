"""Swift 6 regression checks for interrupted transitions, without live user data."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native/ios/App'
MENU = (APP / 'TGMessageMenu.swift').read_text(encoding='utf8')
PAGER = (APP / 'TGFolderPaging.swift').read_text(encoding='utf8')


def run_swift(program):
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / 'main.swift'
        source.write_text('import Foundation\n#if canImport(CoreGraphics)\nimport CoreGraphics\n#endif\n' + program)
        subprocess.run(['swift', str(source)], check=True, timeout=60, cwd=work)


class TransitionTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swift'), 'Requires Swift')
    def test_return_crops_to_current_message_area(self):
        declaration = MENU[MENU.index('struct TGMenuGeometry'):].split('@available', 1)[0]
        run_swift(declaration + """
let viewport = CGRect(x: 246, y: 120, width: 360, height: 272)
let drawing = CGSize(width: 290, height: 2300)
for y in stride(from: -4600, through: 520, by: 11) {
    for h in [60, 110, 1500, 2300, 4600] {
        for x in [188, 262, 480, 640] {
            let frame = CGRect(x: x, y: y, width: 240, height: h)
            let result = TGMenuGeometry.landing(drawing: drawing, frame: frame, viewport: viewport)
            let visible = frame.intersection(viewport)
            if let result {
                let crop = result.crop, scale = result.scale
                precondition(!visible.isEmpty)
                precondition(CGRect(origin: .zero, size: drawing).insetBy(dx: -0.01, dy: -0.01).contains(crop))
                precondition(abs(crop.minY * scale.height + frame.minY - visible.minY) < 0.001)
                precondition(abs(crop.minX * scale.width + frame.minX - visible.minX) < 0.001)
                precondition(abs(crop.maxY * scale.height + frame.minY - visible.maxY) < 0.001)
                precondition(abs(crop.maxX * scale.width + frame.minX - visible.maxX) < 0.001)
            } else { precondition(visible.isEmpty) }
        }
    }
}
for empty: CGRect in [.null, .zero] {
    precondition(TGMenuGeometry.landing(drawing: drawing, frame: empty, viewport: viewport) == nil)
    precondition(TGMenuGeometry.landing(drawing: drawing, frame: viewport, viewport: empty) == nil)
}
precondition(TGMenuGeometry.landing(drawing: .zero, frame: viewport, viewport: viewport) == nil)
""")

    @unittest.skipUnless(shutil.which('swift'), 'Requires Swift')
    def test_native_swipe_consumes_only_its_destination(self):
        consume = PAGER.split('final class TGFolderLens: ObservableObject {', 1)[1].split('fileprivate var followPage:', 1)[0]
        run_swift('final class Lens {' + consume + """
    func simulate(_ id: Int64) { centred = id }
}
let lens = Lens()
precondition(!lens.consumeCentre(8))
lens.simulate(8)
precondition(lens.consumeCentre(8))
precondition(!lens.consumeCentre(8))
lens.simulate(8)
precondition(!lens.consumeCentre(9))
precondition(!lens.consumeCentre(8))
lens.simulate(0)
precondition(lens.consumeCentre(0))
""")

    def test_both_menu_styles_use_the_same_visible_origin(self):
        self.assertEqual(MENU.count('let home = Self.position(bubble'), 2)
        self.assertEqual(MENU.count('bubble.mask = mask'), 2)
        actions = MENU.split('private func actions(for menu:', 1)[1].split('private func refresh', 1)[0]
        self.assertIn('menu.pending == nil', actions)
        self.assertNotIn('work()', actions)
        finish = MENU.split('private func finishNative(', 1)[1].split('private func choose(', 1)[0]
        self.assertLess(finish.index('closeNative(menu)'), finish.index('if let work, menu.valid()'))

    def test_transient_spinner_and_preview_rows(self):
        peek = (APP / 'TGChatPreview.swift').read_text()
        chat = (APP / 'TGChatView.swift').read_text()
        self.assertIn('TGDelayedLoading {', peek)
        self.assertEqual(chat.count('TGDelayedLoading {'), 2)
        transcript = peek.split('private var transcript: some View', 1)[1].split('private func adoptPin', 1)[0]
        self.assertNotIn('TGChatRows(messages:', transcript)
        self.assertIn('let rows = self.rows', transcript)
        self.assertIn('TGChatRows.lowerBound(rows.messages, id)', transcript)
