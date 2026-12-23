"""Swift 6 regression checks for interrupted transitions, without live user data."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native/ios/App'
MENU = (APP / 'TGMessageMenu.swift').read_text(encoding='utf8')
PAGER = (APP / 'TGFolderPaging.swift').read_text(encoding='utf8')
PEEK = (APP / 'TGChatPreview.swift').read_text(encoding='utf8')
MODERN = (APP / 'TGModern.swift').read_text(encoding='utf8')
WIDE = (APP / 'TGWide.swift').read_text(encoding='utf8')


def section(source, start, end):
    offset = source.index(start)
    return source[offset:source.index(end, offset)]


def run_swift(program):
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / 'main.swift'
        source.write_text('import Foundation\n#if canImport(CoreGraphics)\nimport CoreGraphics\n#endif\n' + program)
        subprocess.run(['swift', str(source)], check=True, timeout=60, cwd=work)


class TransitionTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swift'), 'Requires Swift')
    def test_expired_preview_drops_command_before_dismissal(self):
        # Keep the presentation's ownership and actions intact. Replace only the UI plumbing.
        owner = PEEK.split('final class TGPeekPresentation: ObservableObject {', 1)[1]
        request = section(owner, 'struct Request:', 'fileprivate let rows')
        show = section(owner, '@Published private(set) var closing', 'private func frame(for peer:')
        close = section(owner, 'func close(then action:', '\n}')
        current = section(PEEK, 'private var current: TGChat?', 'var body:')
        expired = section(PEEK, '.onChange(of: current == nil, initial: true)', '\n        }').split(' in\n', 1)[1]
        parent = section(MODERN, '.onChange(of: peekPhase)', '\n        }').split(' in\n', 1)[1]
        run_swift("""
struct TGChat { let id: Int64 = 12 }
final class TGStore { var locked = false, account: String? = "A", revision = 1 }
final class TGChatList {
    var present = true
    func chat(_ id: Int64) -> TGChat? { present ? TGChat() : nil }
}
enum TGHaptics { static func tap() {} }
enum UIAccessibility { static let isReduceMotionEnabled = false }
enum Phase { case active, background }
final class Preview {
    """ + request + show.replace('@Published ', '') + """
    func frame(for peer: Int64) -> CGRect? { CGRect() }
    func present(_ item: Request?) { request = item }
    """ + close + """
}
final class Overlay {
    let store = TGStore(), chats = TGChatList(), presentation = Preview()
    var phase = Phase.active
    let target: Preview.Request
    init() {
        presentation.show(TGChat(), in: store)
        target = presentation.request!
    }
    """ + current + """
    func update(_ expired: Bool) {
    """ + expired + """
    }
    func parentPhaseChanged(_ phase: Phase) {
        let peek = presentation
    """ + parent + """
    }
    func run(_ event: String) {
        var commands = 0
        if event == "cancel" { presentation.close() }
        else { presentation.close { commands += 1 } }
        precondition(presentation.closing && commands == 0)
        switch event {
        case "background": phase = .background
        case "locked": store.locked = true
        case "account": store.account = "B"
        case "revision": store.revision += 1
        case "removed": chats.present = false
        case "oldCallback": presentation.cancel(UUID())
        case "afterAnimation":
            presentation.finishClosing(target.id)
            precondition(presentation.request == nil && presentation.blocking)
            parentPhaseChanged(.background)
        default: break
        }
        update(current == nil)
        // The animation's completion can still arrive after the cancellation.
        presentation.finishClosing(target.id)
        precondition(presentation.request == nil && commands == 0)
        presentation.finished(store, chats: chats)
        presentation.finished(store, chats: chats)
        precondition(!presentation.blocking && !presentation.closing)
        precondition(commands == (["normal", "oldCallback"].contains(event) ? 1 : 0), event)
    }
}
for event in ["normal", "cancel", "locked", "account", "revision", "removed",
              "background", "oldCallback", "afterAnimation"] {
    Overlay().run(event)
}
""")

    @unittest.skipUnless(shutil.which('swift'), 'Requires Swift')
    def test_interrupted_tab_hold_waits_for_both_recognizers(self):
        tab = section(WIDE, 'private func tab(at x:', '\n    }') + '\n    }'
        actions = section(WIDE, 'private func cancelTabGesture(', 'private var modernBar:')
        lifted = section(WIDE, '.onChange(of: sliding || holding)', '\n        }').split(' in\n', 1)[1]
        run_swift("""
enum TGTab { case chats, news }
enum Phase { case active, inactive }
final class Store { var locked = false, account = "A" }
enum TGHaptics { static func select() {} }
struct Theme {
    let spring = 1, menu = 0.5
    var presentation: Theme { self }
    var gestures: Theme { self }
    var tabHold: Theme { self }
}
func withAnimation(_ spring: Int, _ body: () -> Void) { body() }
final class Tabs {
    let store = Store(), theme = Theme(), tabs: [TGTab] = [.chats, .news], chosen = TGTab.chats
    var ordered: [TGTab] { tabs }
    var tabPhase = Phase.active, interrupted = false, sliding = true, holding = true
    var over: TGTab?, finger: CGFloat?, pressed: (tab: TGTab?, at: Date)?
    var selections = [TGTab](), menus = [TGTab]()
    func actions(_ tab: TGTab) -> [Int] { [1] }
    func open(_ tab: TGTab) { menus.append(tab) }
    func choose(_ tab: TGTab) { selections.append(tab) }
    """ + tab + "\n" + actions + """
    func update(_ active: Bool) {
    """ + lifted + """
    }
    func run(_ event: String, releaseSlideFirst: Bool) {
        follow(90, 100)
        pressed = (.news, Date(timeIntervalSinceNow: -2))
        switch event {
        case "locked": store.locked = true
        case "account": store.account = "B"
        case "inactive": tabPhase = .inactive
        default: break
        }
        // Account, lock, scene and width changes all interrupt this gesture.
        if event != "normal" { cancelTabGesture(true) }
        sliding = !releaseSlideFirst
        holding = releaseSlideFirst
        letGo()
        store.locked = false
        tabPhase = .active
        if event != "normal" { follow(90, 100) }
        sliding = false
        holding = false
        letGo()
        update(sliding || holding)
        precondition(selections.isEmpty && menus == (event == "normal" ? [.news] : []), event)
        precondition(finger == nil && over == nil && pressed == nil && !interrupted)
        // A fresh slide after both recognizers have ended must still work.
        sliding = true
        follow(90, 100)
        sliding = false
        letGo()
        precondition(selections == [.news])
    }
}
for event in ["normal", "locked", "account", "inactive", "resize"] {
    for first in [true, false] { Tabs().run(event, releaseSlideFirst: first) }
}
""")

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
