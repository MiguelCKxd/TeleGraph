"""Apple gesture controls use the real Swift defaults and per-action thresholds."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


def source(name):
    return (APP / (name + ".swift")).read_text()


def section(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


class GestureSettingsApple(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Swift 6 / SwiftUI")
    def test_behaviour_settings_and_scope(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        settings = source("TGSettings")
        program = ('import SwiftUI\n' + client[:client.index("public enum TGClientError:")] +
                   section(settings, 'public struct TGSettingOption:', '/// This choice belongs') +
                   section(source("TGTheme"), 'enum TGGestureSetting:', '/// «Composición de la interfaz»') +
                   r"""
enum TGSettingRow {
    case choice(key: String, label: String, value: String, options: [TGSettingOption], numeric: Bool = false)
    case number(key: String, label: String, value: Int, min: Int, max: Int, nonzeroMin: Int)
    case note(key: String, text: String)
    case button(key: String, label: String)
}
struct TGSettingSection { let title: String; let rows: [TGSettingRow] }
struct Harness {
    var look: JSONValue = [:]
    func t(_ text: String) -> String { text }
""" + section(settings, '    private func gestureSettings()', '    private var translation:') +
                   r"""
    func rows() -> [TGSettingRow] { gestureSettings().rows }
}

let before = TGGesturePreferences()
for duration in [0.18, 0.25, 0.4, 0.41, 0.45, 0.5, 0.55] { precondition(before.hold(duration) == duration) }
for size in [1, 6, 8, 10, 12, 14, 60, 140] as [CGFloat] {
    precondition(before.drag(size) == size && before.swipe(size) == size)
}
precondition(before.tabHold == (0.25, 0.3) && before.doubleTapMS == 0)
let manual: JSONValue = ["double_tap_ms": 700, "long_press_ms": 1500, "drag_threshold": 48, "swipe_threshold": 180]
let after = TGGesturePreferences(manual)
precondition(after.doubleTapMS == 700 && after.hold(0.45) == 1.5)
precondition(after.drag(1) == 48 && after.swipe(60) == 108)
precondition(after.tabHold.lift + after.tabHold.menu == 1.5)
let model = Harness(look:["presentation":manual])
precondition(model.rows().count == 10)
for (index, setting) in TGGestureSetting.allCases.enumerated() {
    guard case let .choice(key, _, value, options, numeric) = model.rows()[index * 2],
          case let .number(row, _, number, low, high, _) = model.rows()[index * 2 + 1] else { preconditionFailure() }
    precondition(numeric && row == key && value == String(number))
    precondition((low...high) == setting.control.range)
    precondition(options.map { $0.value } == (setting == .longPress ? ["0", "-1", value] : ["0", value]))
}
let reset = TGGestureSetting.reset["presentation_changes"]!
precondition(reset.object?.count == 4 && reset["edge_width"] == nil)
precondition(TGGesturePreferences(reset) == before)
precondition(Harness(look:["presentation":reset]).rows().count == 6)
let system = TGGesturePreferences(["long_press_ms":-1, "double_tap_ms":-1, "drag_threshold":-1, "swipe_threshold":-1])
precondition(system.hold(0.41) == LongPressGesture().minimumDuration)
precondition(system.doubleTapMS == 0 && system.drag(14) == 14 && system.swipe(60) == 60)
let invalid = TGGesturePreferences(["long_press_ms":1999, "double_tap_ms":17, "drag_threshold":77, "swipe_threshold":1])
precondition(invalid.hold(0.41) == 1.5 && invalid.doubleTapMS == 150 && invalid.drag(0) == 48 && invalid.swipe(60) == 18)
var taps = TGDoubleTapPair()
let point = CGPoint(x: 44, y: 45)
precondition(!taps.receive(point, at:1, intervalMS:700))
precondition(taps.receive(point, at:1.55, intervalMS:700))
precondition(!taps.receive(point, at:1.63, intervalMS:700))
precondition(!taps.receive(point, at:2.4, intervalMS:700))
precondition(!taps.receive(.zero, at:2.5, intervalMS:700))
precondition(taps.receive(.zero, at:2.6, intervalMS:150))
""")
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'app.swift'
            path.write_text(program)
            executable = Path(work) / 'app'
            subprocess.run(['swiftc', '-swift-version', '6', str(path), '-o', str(executable)], check=True)
            subprocess.run([str(executable)], check=True)

    def test_replies_scroll_and_menu_paths(self):
        settings = source('TGSettings')
        self.assertIn('logos, accessibility, advanced', settings)
        self.assertIn('case .accessibility: [gestureSettings()]', settings)
        self.assertIn('case "a:reset_gestures": await saveLook(TGGestureSetting.reset)', settings)
        for screen in ['TGChatView', 'TGModernChatView']:
            self.assertIn('.tgDoubleTap(theme.presentation.gestures, perform: quickReact)', source(screen))
        self.assertIn('onTapGesture(count: 2, perform: perform)', source('TGTheme'))
        self.assertIn('.tgViewerTaps(theme.presentation.gestures, single: toggle)', source('TGViewer'))
        self.assertIn('duration: theme.presentation.gestures.hold(0.41)', source('TGChatPreview'))
        self.assertIn('event.buttonMask.contains(.secondary)', source('TGChatPreview'))
        chat = source('TGChatView')
        self.assertIn('max(70, threshold + 10)', chat)
        self.assertIn('guard shift > 0 || pulled >= theme.presentation.gestures.drag(0)', chat)
        self.assertIn('abs(speed.x) > abs(speed.y) * 1.2 && speed.x * direction > 0', chat)
        self.assertIn('enabled && shift > threshold', chat)
        self.assertNotIn('edge_width', source('TGTerminal'))


if __name__ == '__main__':
    unittest.main()
