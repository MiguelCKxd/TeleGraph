"""Apple gesture controls use the real Swift defaults and per-action thresholds."""
from pathlib import Path
import shutil
import runpy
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
                   section(settings, 'enum TGPeekFeedback {', '/// A row of Settings.') +
                   section(source("TGTheme"), 'enum TGGestureSetting:', '/// «Composición de la interfaz»') +
                   r"""
enum TGSettingRow {
    case toggle(key: String, label: String, on: Bool, note: String)
    case choice(key: String, label: String, value: String, options: [TGSettingOption], numeric: Bool = false)
    case number(key: String, label: String, value: Int, min: Int, max: Int, nonzeroMin: Int)
    case note(key: String, text: String)
    case button(key: String, label: String)
}
struct TGSettingSection { let title: String; let rows: [TGSettingRow] }
struct LocaleStub { var language = "es" }
struct Harness {
    let store = LocaleStub()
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
precondition(model.rows().count == 11)
guard case let .toggle(key, label, on, note) = model.rows()[8] else { preconditionFailure() }
precondition(key == "ios:press_feedback" && label == "Respuesta visual al mantener pulsado (beta)" && !on)
precondition(note.contains("TeleGraph"))
precondition(TGPeekFeedback.title("en") == "Visual feedback on long press (beta)")
precondition(TGPeekFeedback.title("es-419") == label)
precondition(TGPeekFeedback.title("es-x-chileno") == label)
precondition(TGPeekFeedback.title("zh-Hans") != TGPeekFeedback.title("zh-Hant"))
let suite = "qa.press." + UUID().uuidString
let defaults = UserDefaults(suiteName:suite)!
defer { defaults.removePersistentDomain(forName:suite) }
precondition(!TGPeekFeedback.enabled(in:defaults))
TGPeekFeedback.save(true, in:defaults)
precondition(TGPeekFeedback.enabled(in:defaults))
TGPeekFeedback.save(false, in:defaults)
precondition(!TGPeekFeedback.enabled(in:defaults) && defaults.object(forKey:TGPeekFeedback.preference) == nil)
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
precondition(Harness(look:["presentation":reset]).rows().count == 7)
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

    def test_beta_press_feedback_is_local_and_cancelled_with_the_original_gesture(self):
        settings = source("TGSettings")
        localized = section(settings, 'enum TGPeekFeedback {', '/// A row of Settings.')
        locales = runpy.run_path(str(APP.parents[2] / "src/tg_ascii_mobile/translations_menus.py"))['LABELS']
        for language in locales:
            self.assertTrue(any(f'"{key}": "' in localized for key in (language, language.split('-')[0])), language)
        self.assertIn('case "ios:press_feedback":', settings)
        self.assertIn('case "ios" where name == "press_feedback"', settings)
        self.assertIn('if scope == "all" { TGPeekFeedback.save(false) }', settings)
        modern = source("TGModern")
        self.assertIn('@AppStorage(TGPeekFeedback.preference) private var pressFeedback = false', modern)
        self.assertIn('pressFeedback && chatListMenu == .telegraph && !editingList', modern)
        preview = source("TGChatPreview")
        self.assertIn('feedback == nil ? UILongPressGestureRecognizer() : TGPeekTouch()', preview)
        self.assertIn('let still = theme.reduceMotion || reduceMotion', preview)
        self.assertIn('.scaleEffect(pressing && !still ? 0.98 : 1)', preview)
        self.assertIn('hypot(start.x - point.x, start.y - point.y) > allowableMovement', preview)
        self.assertIn('if hold.state == .began { perform() }', preview)
        for action in ('touchesCancelled', 'touchesEnded', 'reset'):
            self.assertIn('lift()', section(preview, f'override func {action}(', f'super.{action}('))

    def test_replies_scroll_and_menu_paths(self):
        settings = source('TGSettings')
        self.assertIn('logos, accessibility, advanced', settings)
        self.assertIn('case .accessibility: [gestureSettings()]', settings)
        self.assertIn('if await saveLook(TGGestureSetting.reset)', settings)
        self.assertIn('TGPeekFeedback.save(false)', section(settings, 'case "a:reset_gestures":', 'case "a:reset_presentation":'))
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
