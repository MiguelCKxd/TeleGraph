"""Model tests extracted from the production Swift, no device/session needed."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native/ios/App'
CHAT = (APP / 'TGChatView.swift').read_text()
WIDE = (APP / 'TGWide.swift').read_text()


def block(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


@unittest.skipUnless(shutil.which('swift'), "Swift compiler unavailable")
class GestureContinuity(unittest.TestCase):
    def run_swift(self, body):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'main.swift'
            source.write_text('import Foundation\n' + body)
            subprocess.run(['swift', str(source)], check=True, timeout=90, cwd=work)

    def test_keyboard_covers_end_once_only_at_end(self):
        edges = block(CHAT, 'private struct TGScrollEdges:', '/// The visible rect')
        self.run_swift(edges + """
func test() {
    func measure(_ height: CGFloat, _ inset: CGFloat, _ delta: CGFloat) -> TGScrollEdges {
        TGScrollEdges(top: false, bottom: delta <= 16, usableEnd: height - inset)
    }
    let resting = measure(874, 96, 1)
    let reply = measure(836, 96, 39)
    let inset = measure(874, 134, 39)
    precondition(reply.coveredEnd(since: resting))
    precondition(!inset.coveredEnd(since: reply))
    precondition(measure(580,134,294).coveredEnd(since: measure(874,134,0)))
    precondition(!measure(580,134,294).coveredEnd(since: measure(874,134,100)))
    precondition(!measure(874,96,55).coveredEnd(since: resting))
    precondition(measure(834,96,376).coveredEnd(since: measure(1210,96,0)))
    precondition(!measure(834,96,476).coveredEnd(since: measure(1210,96,100)))
    precondition(!measure(0,0,45).coveredEnd(since: resting))
}
test()
""")
        self.assertIn('Color.clear.frame(height: 1 + padding.bottom).id("bottom")', CHAT)

    def test_resize_uses_swiftui_on_mac_without_the_ios_probe(self):
        correction = block(CHAT, '.modifier(TGScrollTracking(motion: motion, coveredEnd: {', '}, edges: { position in')
        scroll, settle = correction.split('proxy.scrollTo("bottom", anchor: .bottom)')
        self.assertIn('guard canFollowEnd, conversation.readingPoint?.id == nil', scroll)
        self.assertNotIn('TGMac.running', scroll)
        self.assertIn('if !TGMac.running { probe.finishOpening() }', settle)

    def test_delayed_correction_never_overrides_user(self):
        checks = block(CHAT, '    private var canFollowEnd:', '    private func restorePosition')
        self.run_swift("""
final class Chat {
    var session = UUID(), focus: Int?, firstUnread: Int?, id: Int?
    var readingSession: UUID { session }
    var motion: Chat { self }
    var conversation: Chat { self }
    var probe: Chat { self }
    var scroll: Chat? { self }
    var readingPoint: Chat? { self }
    var going=false, moving=false, gliding=false, scrolling=false, tracking=false, animating=false
    var fetchingLatest=false, isTracking=false, detached=false, interacted=false
    var rowsEmpty=false, pending=[Int](), unreadPlaced=false
""" + checks + """
    func permitted() -> Bool { canCorrectOpening }
}
let chat = Chat()
precondition(chat.permitted())
for key in [\\Chat.going, \\Chat.moving, \\Chat.gliding, \\Chat.scrolling, \\Chat.tracking, \\Chat.animating,
            \\Chat.fetchingLatest, \\Chat.isTracking, \\Chat.detached, \\Chat.interacted, \\Chat.rowsEmpty, \\Chat.unreadPlaced] {
    chat[keyPath:key] = true
    precondition(!chat.permitted())
    chat[keyPath:key] = false
}
for key in [\\Chat.focus, \\Chat.firstUnread, \\Chat.id] {
    chat[keyPath:key] = 4
    precondition(!chat.permitted())
    chat[keyPath:key] = nil
}
chat.pending = [1]
precondition(!chat.permitted())
""")

    def test_tab_cancellation_and_zero_width(self):
        control = block(WIDE,'    private var ordered: [TGTab]', '    /// As iOS 26')
        gestures = block(WIDE,'    private func cancelTabGesture', '    private var modernBar:')
        self.run_swift("""
typealias TGTab = Int
enum Direction { case rightToLeft, leftToRight }
enum Phase { case active, background }
enum TGHaptics { static func select() {} }
func withAnimation(_ duration: Int, _ run: () -> Void) { run() }
final class Bar {
    var direction = Direction.leftToRight, tabPhase = Phase.active
    var theme: Bar { self }
    var store: Bar { self }
    var presentation: Bar { self }
    var gestures: Bar { self }
    var tabHold: Bar { self }
    var menu = 0.5
    var spring = 0, chosen = 1, tabs = [1,2,3], changes = [Int]()
    var locked=false, sliding=true, holding=false, interrupted=false
    var finger: CGFloat?, over: TGTab?, pressed: (tab: TGTab?, at:Date)?
    func actions(_ tab:TGTab)->[Int] { [1] }
    func open(_ tab:TGTab) { changes.append(-tab) }
    func choose(_ tab:TGTab) { changes.append(tab) }
""" + control + gestures + """
    func test() {
        for width in [CGFloat.nan, .infinity, 0, -3, .leastNonzeroMagnitude] {
            follow(200,width)
            letGo()
        }
        follow(.infinity,300)
        letGo()
        follow(270,300)
        cancelTabGesture(true)
        follow(115,170)
        letGo()
        precondition(changes.isEmpty && over==nil && finger==nil && pressed==nil)
        cancelTabGesture(false)
        follow(270,300)
        letGo()
        letGo()
        precondition(changes == [3])
        direction = .rightToLeft
        follow(-7,300)
        precondition(over == 3)
        locked = true
        letGo()
        precondition(changes == [3] && over == nil)
        locked = false
        follow(125,300)
        pressed=(2,Date(timeIntervalSinceNow:-2))
        letGo()
        precondition(changes == [3,-2])
    }
}
Bar().test()
""")

    def test_interrupted_refinement_releases_highlight(self):
        jump = block(CHAT, '    private func jump(_ proxy:', '    var body: some View')
        self.run_swift("""
enum Animation { case easeOut(duration:Double), easeInOut(duration:Double) }
func withAnimation(_ a:Animation?, _ run:()->Void) { run() }
enum UnitPoint {case bottom, center}
@MainActor final class Harness {
    typealias ScrollViewProxy = Harness
    var conversation: Harness { self }
    var motion: Harness { self }
    var probe: Harness { self }
    var scroll: Harness? { self }
    var rows: Harness { self }
    var theme: Harness { self }
    var session = UUID(), focus: Int? = 12, lit: Int?
    var readingSession: UUID { session }
    var jumpRevision=0, focusRevision=1, downRevision=0
    var going=false, moving=false, tracking=false, gliding=false, isTracking=false
    var settled=true, reduceMotion=true
    var calls=0
    func message(_ id:Int)->Int? { id }
    func rowID(_ id:Int)->String { String(id) }
    func scrollTo(_ id:String, anchor: UnitPoint) {
        calls += 1
        // A gesture starts between the first and refinement passes.
        isTracking = true
    }
""" + jump + """
    func run() async {
        await jump(self)
        precondition(!going && lit == nil && calls == 1)
        await jump(self)
        precondition(!going && lit == nil && calls == 1)
    }
}
Task { @MainActor in
    await Harness().run()
    exit(0)
}
dispatchMain()
""")
