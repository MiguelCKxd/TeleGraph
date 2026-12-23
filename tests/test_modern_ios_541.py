"""Swift 6, synthetic feed, no app, device, sessions or networking.

Run this file alongside the mobile tests, or set TG_REVIEW_ROOT to a source copy.
The harness reads the methods from the selected tree, including before patching.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(os.environ.get("TG_REVIEW_ROOT", Path(__file__).resolve().parents[1])) / "native/ios/App"
client = (APP.parent / "TGClient.swift").read_text().split("public enum TGClientError:", 1)[0]
chat = (APP / "TGConversation.swift").read_text()
view = (APP / "TGChatView.swift").read_text()
modern = (APP / "TGModernChatView.swift").read_text()


def section(source, start, end):
    i = source.index(start)
    return source[i:source.index(end, i)]


def method(source, name):
    return section(source, name, "\n    }") + "\n    }\n"


def run_swift(program):
    with tempfile.TemporaryDirectory() as work:
        Path(work, 'Test.swift').write_text(client + program)
        cmd = ['swiftc', '-parse-as-library', '-swift-version', '6', 'Test.swift', '-o', 'check']
        subprocess.run(cmd, check=True, timeout=70, cwd=work)
        result = subprocess.run(['./check'], cwd=work, text=True, capture_output=True, timeout=15, check=True)
    print(result.stdout.strip(), flush=True)
    return [line for line in result.stdout.splitlines() if line.startswith("FAIL ")]


@unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6 with Combine and CoreGraphics')
class ModernIOS541(unittest.TestCase):
    def test_navigation(self):
        # Only the reset statements for the fields under test, in source order.
        reset = method(chat, "private func reset()")
        fields = {'composeSession', 'loadingOlder', 'loadingNewer', 'justSent', 'readingHistory',
                  'receivedWhilePaging', 'navigationRequest', 'detached', 'newerFailures', 'wantsLatest', 'messages', 'focus'}
        reset = '\n'.join(line for line in reset.splitlines() if line.strip().split()[0] in fields)
        retry = "c.retryOpening()" if "func retryOpening()" in chat else "c.retryFirstPage()"
        self.assertEqual(run_swift(r"""
enum TGHaptics { static func error() {} }
struct TGMessage: Equatable, Sendable {
    let id: Int64
    init?(_ value: JSONValue?) { guard let number = value?.int else { return nil }; id = number }
    static func list(_ v: JSONValue?) -> [TGMessage] { v?.array?.compactMap { TGMessage($0) } ?? [] }
}
struct TGForumTopic { var id: Int64 }
struct PendingClose { var task: Task<Void, Never> }
@MainActor final class Server {
    var wait: CheckedContinuation<JSONValue, Never>?
    var requested: [Int64] = []
    var commentsCalls = 0
    var fail = false
    func page() async -> JSONValue { await withCheckedContinuation { wait = $0 } }
    func ready() async { while wait == nil { await Task.yield() } }
    func respond(_ v: JSONValue) { let handler = wait; wait = nil; handler!.resume(returning: v) }
    func newer(peer: JSONValue, after: JSONValue, account: JSONValue?) async throws -> JSONValue {
        requested.append(after.int!)
        if fail { throw URLError(.notConnectedToInternet) }
        return await page()
    }
    func context(peer: JSONValue, id: JSONValue, account: JSONValue?, topicId: JSONValue? = nil,
                 threadRoot: JSONValue? = nil) async throws -> JSONValue { await page() }
    func comments(peer: JSONValue, id: JSONValue) async throws -> JSONValue {
        commentsCalls += 1
        if fail { throw URLError(.notConnectedToInternet) }
        return await page()
    }
    func forumOpen(peer: JSONValue, topicId: JSONValue, account: JSONValue?) async throws -> JSONValue { await page() }
    func open(peer: JSONValue, read: JSONValue?, account: JSONValue?) async throws -> JSONValue { await page() }
    func unread(peer: JSONValue, account: JSONValue?) async throws -> JSONValue { await page() }
}
@MainActor final class Store {
    enum Stage { case ready }
    var stage = Stage.ready, locked = false, account: String? = "A", toast: String?
    func failureText(_ error: Error) -> String? { "failure" }
    func t(_ text: String) -> String { text }
}
""" + section(chat, 'public struct TGDiscussion:', '/// A message on its way') + r"""
@MainActor final class Chat {
    var receivedWhilePaging = false
    var peer: Int64? = 27, account: String? = "A", discussion: TGDiscussion?, topic: TGForumTopic?
    var composeSession = UUID(), openingSession: UUID?, openingRevision = 0, composerRevision = 0
    var closing = [Int64: PendingClose]()
    var preview = false, reachedStart = false, loadingOlder = false, loadingNewer = false, loading = false
    var newerFailures = 0, olderFailures = 0, readingHistory = false, justSent = false
    var unreadAsked = false, unreadPlaced = false, firstUnread: Int64?, firstPageFailed = false
    var lastRead: Int64?
    var wantsLatest = false, cursor: JSONValue?
    var snapshotOnly = Set<Int64>(), snapshotShown = Set<Int64>()
    var latestTimer: Task<Void,Never>?, loadTask: Task<Void,Never>?
    var messages = TGMessage.list([10,11,12])
    enum First { case ready, retry }
    var firstPage = First.ready
    var uploading = 0, composerText = "text", composesAttachments = true, attachments: [String] = []
    struct Edit { let captionEditable: Bool }
    var editingOriginal: Edit?
    let api = Server(), store = Store()
    static func number(_ number: Int64) -> JSONValue { .number(Double(number)) }
    func message(_ id: Int64?) -> TGMessage? { messages.first { $0.id == id } }
    func adoptTranslation(_ value: JSONValue, fresh: Bool = false) {}
    func translatePending() {}
    func close() { reset() }
    func failedLoading() { firstPageFailed = true; firstPage = .retry; loading = false }
    func retryFirstPage() {}
    func adoptOpening(_ value: JSONValue, thread: Int64?, revision: Int) { lastRead = thread }
    func loadPinned() async {}
    func reset() {
""" + reset + "\n    }\n" + section(chat, '    @Published public private(set) var focus: Int64?', '    /// The files that go with').replace('@Published ', '').replace('private(set) ', '') +
            section(chat, '    private func current(_ peer:', '    /// Whether this is what a screen') +
            method(chat, 'public var canSubmit: Bool') + method(chat, 'private func answer(_ peer:') +
            method(chat, 'private nonisolated static func readPage') + method(chat, 'public func newer()') +
            method(chat, 'private func openAtUnread()') + '    func unread() { openAtUnread() }\n' +
            section(chat, '    public func jump(_ id:', '    /// The forum said something') +
            section(chat, '    public func openComments(', '    /// Phase 3j: one of a bot') +
            section(chat, '    private static func ordered(', '\n}') + r"""
}
@main struct Run {
    @MainActor static func main() async {
        func test(_ ok: Bool, _ name: String) { print(ok ? "OK " + name : "FAIL " + name) }
        do {
            let c = Chat()
            c.detached = true
            c.justSent = true
            c.readingHistory = true
            let old = Task { await c.newer() }
            await c.api.ready()
            c.reset()
            c.peer = 99
            c.messages = TGMessage.list([21,22])
            c.detached = true
            c.api.respond(["messages":[13], "more":false])
            await old.value
            test(!c.loadingNewer && c.messages.map(\.id) == [21,22], "newer reset")
            test(!c.justSent && !c.readingHistory, "new visit flags")
            c.api.fail = true
            await c.newer()
            test(c.newerFailures == 1 && c.api.requested == [12,22], "retry after changing chat")
        }
        do {
            let c = Chat()
            c.detached = true
            c.messages.append(TGMessage(900)!)
            let first = Task { await c.newer() }
            await c.api.ready()
            c.api.respond(["messages":[14,13,14], "more":true])
            await first.value
            let second = Task { await c.newer() }
            await c.api.ready()
            c.api.respond(["messages":[900,15], "more":false])
            await second.value
            print("after", c.api.requested)
            test(c.api.requested == [12,14], "continuous cursor with live arrival")
            test(c.messages.map(\.id) == [10,11,12,13,14,15,900] && !c.detached, "overlap and end")
        }
        do {
            let c = Chat()
            let old = Task { await c.jump(3) }
            await c.api.ready()
            await c.jump(11)
            c.api.respond([2,3])
            await old.value
            test(c.focus == 11 && !c.detached, "last jump wins")
        }
        do {
            let c = Chat()
            let late = Task { await c.jump(3) }
            await c.api.ready()
            c.reset()
            c.messages = TGMessage.list([71])
            c.api.respond([3])
            await late.value
            test(c.messages.first?.id == 71 && c.focus == nil, "reopen same peer")
            let cancelled = Task { await c.jump(4) }
            await c.api.ready()
            cancelled.cancel()
            c.api.respond([4])
            await cancelled.value
            test(c.focus == nil, "cancelled context")
        }
        do {
            let c = Chat()
            c.detached = true
            let late = Task { await c.latest() }
            await c.api.ready()
            await c.jump(10)
            c.api.respond(["peer":27])
            await late.value
            test(c.focus == 10 && c.detached && !c.wantsLatest, "late down after jump")
        }
        do {
            let c = Chat()
            c.unread()
            await c.api.ready()
            c.reset()
            c.messages = TGMessage.list([81])
            c.api.respond(["first_unread":20,"messages":[20,21],"more":true])
            try? await Task.sleep(for:.milliseconds(20))
            test(c.messages.first?.id == 81 && c.firstUnread == nil, "unread from previous visit")
        }
        do {
            let c = Chat()
            c.api.fail = true
            c.openComments(100, post: 22, channel: "Test")
            test(!c.canSubmit && c.peer == 100 && c.threadRoot == nil, "cannot submit to source")
            await c.loadTask?.value
            test(c.firstPage == .retry && !c.loading && !c.canSubmit, "comments offline")
            c.api.fail = false
            """ + retry + """
            if c.loading {
                await c.api.ready()
                c.api.respond(["peer":200,"root_id":8,"root":8,"messages":[9]])
                await c.loadTask?.value
            }
            test(c.peer == 200 && c.threadRoot == 8 && c.canSubmit && c.api.commentsCalls == 2, "comments retry resolves group")
        }
    }
}
"""), [])

    def test_geometry_and_gestures(self):
        edges = section(view, "geometry in\n                    // SwiftUI reports", "                } action:").split('\n', 1)[1]
        gesture = section(view, 'moving: { active in', '            }))').split('\n', 1)[1]
        delay = section(view, 'do { try await Task.sleep(for: .milliseconds(350)) } catch { return }\n                ', '                if !visible.ids.isEmpty {').split('\n',1)[1]
        down = method(view, 'private func down(_ proxy:')
        # Exercise the actual second pass. Keep the primary scroll and the
        # controlled drive on one actor, substituting only the UI proxy.
        down = down[:down.index('        // 5.1: back first')] + down[down.index('            going = false'):]
        down = down.rsplit('\n        }', 1)[0] + '\n    }\n'
        declarations = section(view, "private struct TGScrollEdges:", "/// In a Mac window")
        motion = section(view, "@MainActor private final class TGHistoryMotion", "    func beforeInsert()")
        self.assertEqual(run_swift("import CoreGraphics\n" + declarations + motion.replace("private final class", "final class") + r"""
}
struct UnitPoint { static let bottom = UnitPoint() }
enum TGMac { static let running = false }
enum Animation { case easeInOut(duration:Double) }
func withAnimation(_ a:Animation?, _ run:()->Void) { run() }
struct Geometry {
    var contentSize, containerSize: CGSize
    var visibleRect: CGRect
    var contentInsets: Insets
    struct Insets { let bottom: CGFloat }
}
@MainActor final class Harness {
    var motion = TGHistoryMotion()
    var rebuilt = false
    func firstCorrection() {
""" + delay + """
        finishOpening()
    }
    var readingSession = UUID(), focusRevision = 0, focus: Int?, firstUnread: Int?
    var readingPoint: Point?
    struct Point { var id: Int? }
    var rowsEmpty = true, unreadPlaced = false, detached = false, pending = [Int]()
    var atBottom = false, going = false, gliding = false, moving = false, settled = true
    var isTracking = false, interacted = false, reduceMotion = false, calls = 0, finishes = 0
    var scroll: Harness? { self }
    var probe: Harness { self }
    var theme: Harness { self }
    var conversation: Harness { self }
    func rememberPosition() { if !rowsEmpty { readingPoint = .init(id: 5) } }
    func finishOpening() { finishes += 1 }
    func placeUnread(_ proxy: ScrollViewProxy) { if firstUnread != nil && !moving { unreadPlaced = true } }
    typealias ScrollViewProxy = Harness
    func scrollTo(_ id: String, anchor: UnitPoint) { calls += 1 }
    func tap() { down(self) }
    init() { motion.session = readingSession }
""" + down + """
    func phase(_ active: Bool) {
        let proxy = self
        _ = proxy
""" + gesture + """
    }
}
private func measure(_ geometry: Geometry) -> TGScrollEdges {
""" + edges + """
}
""" + method(modern, 'enum TGComposerRest {').rstrip() + r"""
}
@main struct Run {
    @MainActor static func main() async {
        func test(_ ok: Bool, _ name: String) { print(ok ? "OK " + name : "FAIL " + name) }
        for (height,top,bottom) in [(874,116,428),(402,44,274),(1194,102,422),(834,88,405),(874,116,96)] {
            let usable = CGFloat(height-top-bottom), full = CGFloat(height), inset = CGFloat(bottom)
            let end = TGHistoryEnd.offset(content:1198, height:full, inset:inset)
            func state(_ distance: CGFloat) -> TGScrollEdges {
                measure(Geometry(contentSize: CGSize(width:320,height:1198),
                    containerSize:CGSize(width:320,height:usable),
                    visibleRect:CGRect(x:0,y:end-distance,width:320,height:full),
                    contentInsets:.init(bottom:inset)))
            }
            let split = max(160, usable / 2)
            print("height", height, "usable", usable, "end", end, "far", split)
            test(state(0).bottom && !state(0).far && state(16).bottom && !state(17).bottom, "bottom")
            test(!state(split).far && state(split+1).far, "far")
        }
        test(TGComposerRest.adjustment(safeBottom:34, resting:true) == 14 &&
             TGComposerRest.adjustment(safeBottom:34, resting:false) == 0 &&
             TGComposerRest.adjustment(safeBottom:0, resting:true) == 0, "bar")
        let empty = Harness()
        empty.phase(true)
        empty.phase(false)
        test(!empty.interacted && !empty.moving, "empty drag ends before response")
        let first = Harness()
        first.phase(true)
        first.rowsEmpty = false
        first.firstUnread = 7
        first.phase(false)
        test(first.unreadPlaced && !first.interacted && first.readingPoint == nil, "unread during empty drag")
        let held = Harness()
        held.phase(true)
        held.rowsEmpty = false
        held.firstCorrection()
        held.phase(false)
        test(held.finishes == 1 && held.readingPoint == nil, "350 ms during empty drag")
        let normal = Harness(), drag = Harness(), next = Harness(), other = Harness()
        for h in [normal,drag,next,other] { h.rowsEmpty = false; h.tap() }
        drag.phase(true)
        drag.phase(false)
        next.focusRevision += 1
        other.readingSession = UUID()
        try? await Task.sleep(for:.milliseconds(500))
        print("scroll calls",normal.calls,drag.calls,next.calls,other.calls)
        test(normal.calls == 2, "second pass for estimates")
        test(drag.calls == 1 && drag.interacted && drag.readingPoint != nil, "drag wins")
        test(next.calls == 1 && other.calls == 1, "jump and reopen win")
    }
}
"""), [])

    def test_landscape_composer_insets(self):
        # Exercise the actual layout predicate without a keyboard or a simulator.
        condition = method(modern, 'private var compactKeyboard: Bool')
        inset = section(modern, 'let inset: CGFloat = compactKeyboard', '\n')
        self.assertIn('.padding(.vertical, inset)', modern)
        self.assertIn('modern: true, inlineInset: inset)', modern)
        self.assertIn('.padding(.bottom, inline ? inlineInset : 0)', (APP / 'TGAlbum.swift').read_text())
        self.assertEqual(run_swift(r"""
enum Idiom { case phone, pad }
enum Size { case compact, regular }
@MainActor struct UIDevice {
    static var current = UIDevice()
    var userInterfaceIdiom = Idiom.phone
}
@MainActor enum TGMac { static var running = false }
@MainActor struct Composer {
    var stickerVertical: Size = .compact
    var keyboardLift = 220
    var focused = true
    var hold = 0
    var stickerHeight: Int?
""" + condition + """
    var padding: CGFloat {
        """ + inset + """
        return inset
    }
}
@main struct Check {
    @MainActor static func main() {
        func expect(_ composer: Composer, _ expected: CGFloat, _ name: String) {
            if composer.padding != expected { print("FAIL " + name) }
        }
        expect(Composer(), 0, "docked phone")
        expect(Composer(stickerVertical: .regular), 6, "portrait")
        expect(Composer(keyboardLift: 0), 6, "hardware keyboard")
        expect(Composer(focused: false), 6, "no focus")
        expect(Composer(hold: 220), 6, "keyboard transition")
        expect(Composer(stickerHeight: 220), 6, "sticker panel")
        UIDevice.current.userInterfaceIdiom = .pad
        expect(Composer(), 6, "iPad")
        UIDevice.current.userInterfaceIdiom = .phone
        TGMac.running = true
        expect(Composer(), 6, "Mac")
    }
}
"""), [])

    def test_row_equality(self):
        # Equality is the gate in front of accessibilityActions.
        equality = method(section(modern, 'private struct TGModernRowActions:', '    var body:'), 'nonisolated static func ==')
        self.assertEqual(run_swift("""
struct Chat {
    var id = 5, kind = "group", deleteLocal = true, deleteReceived = true
    var protected = false, isSelf = false
}
struct Row: Equatable {
    var message = 7, choices = ["+"], pinned = false, language = "es", menuOrder = ""
    var chat = Chat(), canReply = false, canQuote = false
""" + equality + r"""
}
@main struct Run {
    static func main() {
        let normal = Row()
        for key in [\Row.chat.protected, \Row.chat.isSelf, \Row.canReply, \Row.canQuote] {
            var changed = normal
            changed[keyPath:key] = true
            print(normal == changed ? "FAIL stale action" : "OK changed action")
        }
        precondition(normal == Row())
    }
}
"""), [])
        self.assertIn('if !mine || conversation.awaitingThread', modern)
        self.assertIn('guard !awaitingThread, let peer', method(chat, 'public func submit(silent:'))
        self.assertIn('!self.awaitingThread', method(chat, 'private func saveDraft('))
        self.assertIn('let unsaved = !awaitingThread', method(chat, 'public func close()'))
        self.assertIn('conversation.retryOpening()', view)
        self.assertIn('loading: conversation.loadingNewer', view)
        self.assertIn('probe.report = nil', view)

    def test_folder_late_results(self):
        src = (APP / 'TGFolderUnjoined.swift').read_text()
        model = section(src, '@MainActor\nfinal class TGFolderUnjoinedModel', '\n@available').replace('@Published ', '')
        self.assertEqual(run_swift(r"""
protocol ObservableObject {}
struct TGFolderPeer: Equatable {
    let id: Int64
    static func list(_ v: JSONValue?) -> [TGFolderPeer] {
        v?.array?.map { TGFolderPeer(id: $0.int ?? 0) } ?? []
    }
}
@MainActor final class TGStore {
    var account: String? = "A", locked = false, revision = 1, toast: String?
    var client: TGStore { self }
    var requested = 0, joining = 0
    var deferred: CheckedContinuation<JSONValue, Never>?
    var immediate: JSONValue? = [8]
    func folderUnjoined(folder:JSONValue, account: JSONValue) async throws -> JSONValue {
        requested += 1
        if let immediate { return immediate }
        if deferred != nil { throw URLError(.notConnectedToInternet) }
        return await withCheckedContinuation { deferred = $0 }
    }
    func ready() async { while deferred == nil { await Task.yield() } }
    func resolve(_ data: JSONValue) { let handler = deferred; deferred = nil; handler!.resume(returning:data) }
    func bound(to owner: String) -> TGStore { precondition(owner == account); return self }
    func join(peer: JSONValue) async throws -> JSONValue {
        joining += 1
        if joining > 1 { return [:] }
        return await withCheckedContinuation { deferred = $0 }
    }
    func failureText(_ error: Error) -> String? { "failure" }
}
@MainActor final class TGChatList {
    struct Folder { let id: Int64; var shared = true }
    let folders = [Folder(id:1), Folder(id:2)]
    var folder:Int64? = 1, refreshed = 0
    func refresh() async { refreshed += 1 }
}
""" + model + r"""
@main struct Run {
    @MainActor static func main() async {
        func test(_ ok: Bool, _ name: String) { print(ok ? "OK " + name : "FAIL " + name) }
        let m = TGFolderUnjoinedModel(), s = TGStore(), c = TGChatList()
        await m.load(s,chats:c)
        s.immediate = nil
        let old = Task { await m.load(s,chats:c) }
        await s.ready()
        await m.load(s,chats:c)
        test(m.peers.map(\.id) == [8], "offline retains successful answer")
        s.immediate = [9]
        c.folder = 2
        await m.load(s,chats:c)
        c.folder = 1
        s.immediate = [10,10,0]
        await m.load(s,chats:c)
        test(m.peers.map(\.id) == [10], "only valid unique peers")
        s.resolve([12])
        await old.value
        test(m.peers.map(\.id) == [10], "folder A B A discards late A")
        s.immediate = [77]
        await m.load(s,chats:c)
        let join = Task { await m.join(TGFolderPeer(id:77),store:s,chats:c) }
        await s.ready()
        await m.join(TGFolderPeer(id:77),store:s,chats:c)
        test(s.joining == 1, "double activation")
        s.account = "B"
        s.revision += 1
        await m.load(s,chats:c)
        let refreshes = c.refreshed
        s.resolve([:])
        await join.value
        test(m.peers.map(\.id) == [77] && c.refreshed == refreshes, "late join leaves other account alone")
        s.immediate = nil
        let cancelled = Task { await m.load(s,chats:c) }
        await s.ready()
        cancelled.cancel()
        s.resolve([19])
        await cancelled.value
        test(m.peers.map(\.id) == [77], "cancelled answer")
        s.immediate = []
        await m.load(s,chats:c)
        test(m.peers.isEmpty, "successful empty response")
    }
}
"""), [])

    def test_story_cold_retry(self):
        src = (APP / "TGListStories.swift").read_text()
        deck = section(src, "@MainActor\nfinal class TGListStoryDeck", "\n@available")
        deck = section(deck, "@MainActor", "    func open(").replace("@Published ", "") + "}\n"
        self.assertEqual(run_swift("""
protocol ObservableObject {}
struct Namespace { typealias ID = Int }
struct TGStoryGroup: Equatable {
    var peer: Int64, unread = false, hidden = false, own = false
    var stories = [1]
}
class TGStoryPull { func reset() {} }
@MainActor final class TGStories {
    var account = "A", locked = false, viewing = false, uploading = false
    var store: TGStories { self }
    var groups: [TGStoryGroup]?
    var calls = 0
    func close() {}
    func refresh(passive: Bool) async {
        precondition(passive)
        calls += 1
        if calls > 1 { groups = [] }
    }
}
""" + deck + """
@main struct Run {
    @MainActor static func main() async {
        let d = TGListStoryDeck(), o = TGStories()
        d.bind(o)
        await d.refresh()
        await d.refresh(force: true)
        await d.refresh()
        print("requests",o.calls)
        print(o.calls == 2 && o.groups == [] ? "OK retry only until success" : "FAIL cold retry")
    }
}
"""), [])



    def test_chat_watch(self):
        src = (APP / 'TGChats.swift').read_text()
        watch = src[src.index('@MainActor\nfinal class TGChatWatch:'):]
        self.assertEqual(run_swift("""
import Combine
struct TGChat: Equatable { let peer: Int64; let version: Int }
@MainActor final class TGChatList: ObservableObject {
    @Published var version = 0
    var reads = 0
    func chat(_ peer: Int64) -> TGChat {
        reads += 1
        return TGChat(peer: peer, version: version)
    }
    func isTyping(_ peer: Int64) -> Bool { version % 2 == 0 }
}
""" + watch + """
@main struct Run {
    @MainActor static func main() async {
        let c = TGChatList()
        var watch: TGChatWatch? = TGChatWatch(c,peer:1)
        weak var held = watch
        let first = c.reads
        for i in 1...1500 { c.version = i }
        await withCheckedContinuation { done in DispatchQueue.main.async { done.resume() } }
        print("reads",c.reads-first)
        print(c.reads-first == 1 ? "OK one refresh" : "FAIL redundant refreshes")
        precondition(watch?.chat?.version == 1500 && watch?.typing == true)
        c.version = 1501
        watch?.follow(2)
        c.version = 1503
        await withCheckedContinuation { done in DispatchQueue.main.async { done.resume() } }
        precondition(watch?.chat == TGChat(peer:2,version:1503) && watch?.typing == false)
        c.version = 1504
        watch = nil
        precondition(held == nil)
        for i in 0..<500 { let row = TGChatWatch(c, peer:Int64(i)); held = row }
        precondition(held == nil)
        print("OK follow and release")
    }
}
"""), [])

    def test_profile_media(self):
        code = (APP / 'TGProfile.swift').read_text()
        model = section(code, '@MainActor\nfinal class TGSharedModel:', '    /// The viewer from a picture')
        model += section(code, '    /// The page before the last one shown', '/// What a shared file')
        self.assertEqual(run_swift(r"""
protocol ObservableObject {}
struct TGMessage {
    let id: Int64
    init?(_ raw: JSONValue?) { guard let number = raw?.int else { return nil }; id = number }
}
@MainActor final class TGStore {
    var account:String? = "A", locked = false, revision = 1, toast: String?
    var client: TGStore { self }
    var deferred: CheckedContinuation<JSONValue, Error>?
    var answer: JSONValue? = []
    var offsets: [Int64] = []
    var fail = false
    func sharedMedia(peer:JSONValue,kind:JSONValue,offset:JSONValue?,account:JSONValue?) async throws -> JSONValue {
        offsets.append(offset?.int ?? 0)
        if fail { throw URLError(.notConnectedToInternet) }
        if let answer { return answer }
        return try await withCheckedThrowingContinuation { deferred = $0 }
    }
    func ready() async { while deferred == nil { await Task.yield() } }
    func failureText(_ error: Error) -> String? { "failure" }
}
""" + model.replace('@Published ', '') + r"""
@main struct Run {
    @MainActor static func main() async {
        func test(_ ok: Bool, _ name: String) { print(ok ? "OK " + name : "FAIL " + name) }
        let store = TGStore(), m = TGSharedModel(store:store,peer:27,kind:"photos",sections:["photos","files"])
        store.answer = .array((52...100).reversed().map { JSONValue.number(Double($0)) } + [52])
        await m.select("photos")
        test(m.items?.count == 49 && !m.done, "unique full page")
        store.fail = true
        await m.more()
        test(!m.loading && m.failed && !m.done && m.items?.last?.id == 52, "pagination retry")
        store.fail = false
        store.answer = [52,51,50,51]
        await m.more()
        let rows = m.items?.map(\.id) ?? []
        test(store.offsets == [0,52,52] && Set(rows).count == 51 && rows.count == 51 &&
             m.done && !m.failed, "retry offset and overlap")
        store.toast = nil
        store.answer = nil
        let previous = Task { await m.select("photos") }
        await store.ready()
        store.answer = [7]
        await m.select("files")
        store.deferred?.resume(throwing: URLError(.timedOut))
        await previous.value
        test(m.items?.first?.id == 7 && store.toast == nil && !m.failed, "stale error")
        store.deferred = nil
        store.answer = nil
        let late = Task { await m.select("photos") }
        await store.ready()
        store.revision += 1
        store.deferred?.resume(returning:[3])
        await late.value
        test(m.items == nil, "previous session media")
    }
}
"""), [])
        self.assertEqual((APP / 'TGModernProfile.swift').read_text().count('else if model.failed { retryPage'), 2)


if __name__ == "__main__":
    unittest.main()
