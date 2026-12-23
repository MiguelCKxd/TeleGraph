"""iPhone 5.4.1. Run actual Swift methods against delayed synthetic responses, without UIKit or a live server."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

IOS = Path(__file__).resolve().parents[1] / 'native/ios'


def source(name):
    return (IOS / 'App' / ('TG' + name + '.swift')).read_text()


def section(text, start, end):
    offset = text.index(start)
    return text[offset:text.index(end, offset)]


def method(text, name):
    return section(text, name, '\n    }') + '\n    }\n'


def program():
    chat, view = source('Conversation'), source('ChatView')
    stories, viewer = source('Stories'), source('StoriesViews')
    calls, store, profile = source('Calls'), source('Store'), source('Profile')
    pull = source('ListStories')
    client = (IOS / 'TGClient.swift').read_text()
    api = (IOS / 'Generated/TGAPI.swift').read_text()
    mocked = '\n'.join(method_head + ' return answer() }' for method_head in
                       re.findall(r'    func (?:edit|send|sendFiles|scheduledEdit|noteReminder)\(.*? async throws -> JSONValue \{', api))
    # Restrict reset to the state exercised by this fixture.
    reset = '\n'.join(line for line in method(chat, 'private func reset()').splitlines()
                      if line.strip().split(' ')[0] in ('composeSession', 'loadingNewer', 'readingHistory',
                                                       'justSent', 'messages', 'detached', 'newerFailures'))
    grid = profile.split('struct TGSharedCell:', 1)[1]
    url = section(grid, 'TGCachedImage(url: ', ',\n').split('url: ', 1)[1]
    return r'''
import Foundation
import CoreGraphics
public enum TGEventType: String { case fixture }
@MainActor func check(_ label: String, _ ok: Bool) { print((ok ? "PASS " : "FAIL ") + label) }
struct TGMessage: Equatable, Sendable {
    let id: Int64
    var editedAt: Double? = nil
    var words: String? = "prior", body = "prior", emoji: [String] = [], kind: String? = nil
    var editable = true, captionEditable = false, editText: String? = "prior"
    var editEmoji: [String]? = nil, draftFormats: [String] = []
}
enum TGChatRows {
''' + method(chat, 'static func lowerBound(') + r'''
}
@MainActor final class Pages {
    let peer: Int64? = 1, account: String? = "A", place: Int? = nil
    var threadRoot: Int64? = nil, topic: Int? = nil, discussion: Int? = nil
    var messages = [TGMessage(id: 10)], loadingNewer = false, detached = true, loading = false
    var newerAfter: Int64? = 10
    var receivedWhilePaging = false, justSent = true, readingHistory = true
    var composeSession = UUID(), focusRevision = 0, newerFailures = 0
    var api: Pages { self }
    var cursor: Int64 = 0, callback: (() -> Void)?
    var response: JSONValue = ["messages":[11,12], "more":false]
    static func number(_ id: Int64) -> JSONValue { .number(Double(id)) }
    func current(_ id: Int64,_ a: String?,place: Int?) -> Bool { peer == id && account == a }
    static func readPage(_ data: JSONValue?) async -> [TGMessage] {
        data?.array?.compactMap { $0.int.map { TGMessage(id: $0) } } ?? []
    }
    func translatePending() {}
    func adoptTranslation(_ value: JSONValue) {}
    func newer(peer: JSONValue, after: JSONValue, account: JSONValue?) async throws -> JSONValue {
        cursor = after.int!
        await Task.yield()
        callback?()
        return response
    }
    func resetChat() {
''' + reset + r'''
    }
    func live(_ id: Int64) { upsert(TGMessage(id: id)) }
''' + method(chat, 'public func newer()') + method(chat, 'private func upsert(') + method(chat, 'private static func ordered(') + method(chat, 'static func merge(_ first: [TGMessage]') + r'''
}
struct Attachment: Equatable { let key: String }
enum TGDraftEmoji { static func spans(_ e: [String], in text: String) -> JSONValue? { nil } }
typealias TGDraftFormat = TGDraftEmoji
enum TGHaptics { static func success() {}
    static func tap() {} }
@MainActor final class Composer {
    var api: Composer { self }
    var store: Composer { self }
    var account: String? = "A", peer: Int64? = 3, replyTo: Int64? = nil, editing: Int64? = nil
    var uploading = 0, composerText = "new", composerFormats: [String] = [], composerEmoji: [String] = []
    var scheduledEditing: TGMessage?, editingOriginal: TGMessage?, attachments: [Attachment] = []
    var beforeEdit: (String, Int64?, [String], [String])?, attachmentsBeforeEdit: [Attachment] = []
    var photoQuality = "hd", qualityBeforeEdit = "", offersCaptionPosition = true, captionAbove = false
    var photoCaptions: [String:String] = [:], justSent = false, draftTask: Task<Void,Never>?
    var draft = "", draftReply: Int64?, draftEmoji: [String] = [], draftFormats: [String] = [], draftFiles: [String] = []
    var composeSession = UUID(), editSession = UUID(), composerRevision = 0
    var awaitingThread = false
    var thread: JSONValue? = 4, topicValue: JSONValue? = 4, toast: String?
    enum Tool { case scheduled }
    var tool: Tool?, boundAccount: String?, callback: (() -> Void)?, success = false
    func bound(to owner: String) -> Composer { boundAccount = owner; return self }
    func answer() -> JSONValue { callback?(); return [:] }
    func supersedeDraft() {}
    func visibleEmoji(in text: String) -> [String] { [] }
    func t(_ text: String) -> String { text }
    static func number(_ id: Int64) -> JSONValue { .number(Double(id)) }
    static func keptTime(_ m: TGMessage) -> String { "online" }
    func current(_ p: Int64,_ a: String?) -> Bool { p == peer && account == a }
    func cancelEditing() { editing = nil; composerText = draft }
    func restoreDraft() { composerText = draft }
    func slowLeft() -> Int { 0 }
    func startSlowMode() {}
    func write(_ work: @escaping @MainActor () async -> Bool) async -> Bool { await Task.yield(); return await work() }
    func run(_ p: Int64,_ a: String?,_ work: @escaping () async throws -> JSONValue) async -> Bool {
        _ = try? await work()
        return success
    }
''' + mocked + '\n' + method(chat, 'public func submit(silent:') + method(chat,'private func submitScheduled(') + r'''
}
@MainActor final class TGStore {
    var settings: JSONValue = [:], account: String? = "A", locked = false
    let client = TGClient(port: 4000, token: "fixture")
''' + (method(store, 'var listPreviewOwner:') if 'var listPreviewOwner:' in store else 'var listPreviewOwner: String? { locked ? nil : account }\n') + r'''
}
enum TGMediaPreview {
''' + method(source('Media'), '@MainActor static func thumbnail(') + r'''
}
enum Cache {
''' + method(source('ChatListView'), 'static func key(_ url: URL, side:') + r'''
    @MainActor static func grid(_ store: TGStore, edited: Double) -> NSString {
        let peer: Int64 = 3, message = TGMessage(id: 2, editedAt: edited)
        return key(''' + url + r''', side: 160)
    }
}
''' + section(stories, 'public struct TGStory:', '/// A sheet over the list') + r'''
@MainActor final class Stories {
    var api: Stories { self }
    var store: Stories { self }
    var theme: Stories { self }
    var spring: Int? = nil, motion = false
    var feed = 0, hidden = false, viewing = false, leaving: TGStoryLeaving?, problem: String?
    var position = TGStoryPosition(group: 0, story: 0), groups: [TGStoryGroup]?, account: String? = "A"
    var failure = false, result: JSONValue = [], callback: (() -> Void)?, turns = 0
    func finish() { viewing = false }
    func current() -> Bool { true }
    func t(_ text: String) -> String { text }
    func failureText(_ error: Error) -> String? { nil }
    func withAnimation(_ a: Int?, _ update: () -> Void) { update() }
    func stories(account: JSONValue, hidden: JSONValue) async throws -> JSONValue {
        await Task.yield()
        callback?()
        if failure { throw URLError(.notConnectedToInternet) }
        return result
    }
''' + method(stories,'func refresh(hidden:') + method(stories,'func open(_ index:') + method(stories,'var currentGroup:') + method(stories,'func move(_ step:') + method(stories,'func moveGroup(') + method(stories,'private func go(') + r'''
}
@MainActor final class StoryReply {
    var stories: StoryReply { self }
    var visible: Bool { viewing && !leaving }
    var viewing = true, leaving = false, typing = true, replying = false, reply = "first", key = "1/2"
    func reply(_ text: String) async -> Bool { await Task.yield(); reply = "still typing"; return true }
    func tap() { send() }
''' + method(viewer, 'private func send()') + r'''
}
''' + section(calls,'struct TGCall:','struct TGCallPerson:') + r'''
@MainActor final class Calls {
    var api: Calls { self }
    var store: Calls { self }
    var account: String? = "A", owner: String? = "A", locked = false, revision = 1
    var onPrivate: (() -> Void)?, onGroup: (() -> Void)?
    func bound(to owner: String) -> Calls { self }
    func current(_ key: String?) -> Bool { key == account && !locked }
    func callState() async throws -> JSONValue { await Task.yield(); onPrivate?(); return ["available":true] }
    func groupCallState() async throws -> JSONValue { await Task.yield(); onGroup?(); return ["available":true] }
    func receiveCall(_ value: JSONValue?) { call = TGCall.from(value) }
    func receiveGroup(_ value: JSONValue?) { group = TGCall.from(value) }
''' + section(calls,'    @Published private(set) var available =','    @Published private(set) var details:').replace('@Published ', '') + method(calls,'func refresh() async') + method(calls, 'func receive(_ event: TGEvent)') + r'''
}
''' + section(view,'private enum TGHistoryEnd','/// In a Mac window') + r'''
@MainActor final class Pull {
    static let height: CGFloat = 96
    var armed = false, expanded = false, refreshing = false, progress: CGFloat = 0, refreshNonce = 0
    func settle(_ open: Bool) { armed = false; refreshing = false; expanded = open; progress = open ? 1 : 0 }
''' + method(pull, 'func change(distance:') + method(pull, 'func end(cancelled:') + r'''
}
@MainActor final class Touch {
    var holdTask: Task<Void, Never>? = Task {}
    enum Axis { case none, side }
    var axis = Axis.side, holding = true, leaving = false, swipe = 56, peek = 1
    var drag = CGSize(width:0, height:50)
    func interrupt() { cancelTouch() }
''' + (method(viewer, 'private func cancelTouch()') if 'private func cancelTouch()' in viewer else 'func cancelTouch() {}\n') + r'''
}
enum Corners {
    static func measure(_ adapted: CGRect, _ plain: CGRect, rtl: Bool) -> (CGFloat, CGFloat) {
        ''' + section(view,'let room = (max(0, adapted.minX','\n        guard room') + r'''
        let (left,right) = room
        return (''' + section(view,'.padding(.leading, rtl ?',')').split(', ',1)[1] + ', ' + section(view,'.padding(.trailing, rtl ?',')').split(', ',1)[1] + r''')
    }
}
enum TGMac { static let running = false }
@MainActor final class Opening {
    struct Point { var id: Int64 }
    var detached = false, pending = [Int](), downRevision = 0, placeholderDrag = false, finishWhenIdle = false
    var probe: Opening { self }
    func finishOpening() {}
    var moving = false, interacted = false, settled = false, going = false, rowsEmpty = true
    var unreadPlaced = false, firstUnread: Int64?, focus: Int64?, placed: Int64?
    var conversation: Opening { self }
    var motion: Opening { self }
    var rows: Opening { self }
    var readingSession = UUID(), session: UUID?, readingPoint: Point?
    enum Anchor { case top }
    func message(_ id: Int64) -> Int64? { rowsEmpty ? nil : id }
    func rowID(_ id: Int64) -> Int64 { id }
    func scrollTo(_ id: Int64, anchor: Anchor) { placed = id }
    func rememberPosition() {}
''' + method(view, 'private func placeUnread(').replace('ScrollViewProxy','Opening') + r'''
    func move(_ active: Bool) {
        let proxy = self
        _ = proxy
''' + section(view,'}, moving: { active in', '\n            }))').split('active in', 1)[1] + r'''
    }
}
// Accept the POST, then drop the first response. The URL never leaves the mock.
@MainActor final class Transport {
    var accepted = 0
    func data(for request: URLRequest) async throws -> (Data, URLResponse) {
        accepted += 1
        if accepted == 1 { throw URLError(.networkConnectionLost) }
        return (Data(#"{"ok":true,"result":true}"#.utf8),
                HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!)
    }
}
@MainActor final class Requests {
    let session = Transport(), conversationSession = Transport(), newsSession = Transport(), snapshotSession = Transport()
    let base = URL(string:"https://fixture.invalid/")!
    let windowAccount: String? = nil
    func request(_ url: URL, method: String) -> URLRequest { URLRequest(url:url) }
''' + method(client, 'static func canReplay(') + method(client, 'static func conversationTimeout(') + method(client, 'public func call(_ method:').replace('let transport: URLSession','let transport: Transport') + r'''
}
@main struct Probe {
    @MainActor static func main() async {
        let operations = ["send","send_files","story_reply","story_share","send_voice","call_action","group_call_action",
                          "sticker_create","delete_chat","folder_pin","move_pin","report_peer","download_open",
                          "download_history_locate","share_contacts","save_to_saved","scheduled_action","reply_to_notice",
                          "date_reminder","window_send","new_method"]
        for operation in operations {
            let post = Requests()
            _ = try? await post.call(operation, ["account":"A","text":"fixture"])
            check("singlePOST/\(operation)", post.session.accepted == 1)
        }
        let request = Requests()
        _ = try? await request.call("older", [:])
        check("retryRead", request.session.accepted == 2)
        for bound in [true,false] {
            check("replay-\(bound)", operations.allSatisfy { !TGClient.canReplay($0, accountBound: bound) })
        }
        let c = Pages()
        c.callback = { c.resetChat() }
        await c.newer()
        check("reset", !c.loadingNewer && !c.justSent && !c.readingHistory && c.messages.isEmpty)
        let h = Pages()
        h.live(90)
        h.callback = { h.live(91) }
        await h.newer()
        check("gap", h.cursor == 10 && h.messages.map(\.id) == [10,11,12] && h.detached)
        h.callback = nil
        h.response = ["messages":[13,14,90,91], "more":false]
        await h.newer()
        check("caughtUp", h.cursor == 12 && h.messages.map(\.id) == [10,11,12,13,14,90,91] && !h.detached)
        let rows = (1...25000).map { TGMessage(id: Int64($0)) }
        let start = ContinuousClock.now, cpu = clock()
        var valid = true
        for n in 1...40 {
            let tail = [TGMessage(id: 25001), TGMessage(id: 24999, editedAt: Double(n)), TGMessage(id: 24999)]
            let merged = Pages.merge(rows, tail)
            valid = valid && merged.count == 25001 && merged[24998].editedAt == nil && merged.last?.id == 25001
        }
        check("long", valid)
        print("40 x 25000", ContinuousClock.now - start, "CPU", Double(clock() - cpu) / Double(CLOCKS_PER_SEC))
        let chat = Composer()
        chat.callback = { chat.composeSession = UUID(); chat.thread = 7; chat.topicValue = 7 }
        _ = await chat.submit()
        check("topic", chat.composerText.isEmpty)
        let album = Composer()
        album.attachments = [Attachment(key:"one"), Attachment(key:"two")]
        album.photoCaptions = ["two":"keep"]
        _ = await album.submit()
        check("captions", album.photoCaptions == ["two":"keep"] && album.attachments.count == 2)
        let scheduled = Composer()
        scheduled.scheduledEditing = TGMessage(id: 1)
        scheduled.editing = 1
        scheduled.success = true
        scheduled.callback = { scheduled.composerText = "later" }
        _ = await scheduled.submit()
        check("edit", scheduled.editing == 1 && scheduled.composerText == "later" && scheduled.boundAccount == "A")
        let nextEdit = Composer()
        nextEdit.editing = 1
        nextEdit.scheduledEditing = TGMessage(id: 1)
        nextEdit.success = true
        nextEdit.callback = { nextEdit.editing = 2; nextEdit.editSession = UUID(); nextEdit.composerText = "next" }
        _ = await nextEdit.submit()
        check("switchedEdit", nextEdit.editing == 2 && nextEdit.composerText == "next")
        let s = TGStore()
        let k = Cache.grid(s, edited: 1)
        s.client.move(port: 4001, token: "other")
        let again = Cache.grid(s, edited: 1)
        let changed = Cache.grid(s, edited: 2)
        s.account = "B"
        check("restart", k == again)
        check("gridEdit", k != changed)
        check("gridOwner", k != Cache.grid(s, edited: 1))
        check("enabled", s.listPreviewOwner == "B")
        s.locked = true
        check("locked", s.listPreviewOwner == nil)
        s.locked = false
        s.settings = ["photo_previews":false]
        check("previews", s.listPreviewOwner == nil)
        for fail in [false,true] {
            let f = Stories()
            f.result = [["peer":1,"stories":[["id":1]]],["peer":2,"read_max":2,"stories":[["id":2],["id":4]]]]
            await f.refresh()
            f.failure = fail
            f.callback = { f.open(1) }
            f.result = [["peer":3,"stories":[["id":1]]],["peer":4,"stories":[["id":2],["id":4]]]]
            await f.refresh()
            check(fail ? "storyError" : "storyRefresh", f.currentGroup?.peer == 2 && f.position.story == 1)
            if !fail {
                f.moveGroup(-1)
                f.move(1)
                check("storyNav", f.currentGroup?.peer == 2 && f.position.story == 0)
            }
        }
        let reply = StoryReply()
        reply.tap()
        for _ in 0..<100 where reply.replying { await Task.yield() }
        check("storyReply", !reply.replying && reply.reply == "still typing")
        let calls = Calls()
        let incoming: JSONValue = ["token":"one","state":"incoming"]
        calls.onPrivate = { _ = calls.receive(TGEvent(type:"native_call", data:incoming, account:"A")) }
        calls.onGroup = { _ = calls.receive(TGEvent(type:"group_call", data:incoming, account:"A")) }
        await calls.refresh()
        check("calls", calls.call?.token == "one" && calls.group?.token == "one")
        calls.receiveCall(nil)
        _ = calls.receive(TGEvent(type:"native_call",data:incoming,account:"B"))
        check("foreign", calls.call == nil)
        let pull = Pull()
        for value: CGFloat in [0,64,65,63,61] { pull.change(distance:value) }
        pull.end(cancelled:false)
        check("hysteresis", pull.expanded && pull.refreshNonce == 1)
        pull.change(distance:-300)
        pull.end(cancelled:true)
        check("pullCancelled", pull.expanded && pull.progress == 1 && pull.refreshNonce == 1)
        let gesture = Touch()
        gesture.interrupt()
        check("holdCancelled", gesture.holdTask == nil && gesture.axis == .none && !gesture.holding &&
              gesture.swipe == 0 && gesture.peek == 0 && gesture.drag == .zero)
        let full = CGRect(x:44,y:0,width:724,height:44)
        let cut = CGRect(x:44,y:0,width:704,height:44)
        check("corners", Corners.measure(full, full, rtl:false) == (0,0) &&
              Corners.measure(cut, full, rtl:false) == (0,20) && Corners.measure(cut, full, rtl:true) == (20,0))
        let open = Opening()
        open.move(true)
        open.rowsEmpty = false
        open.firstUnread = 42
        open.move(false)
        check("drag", open.placed == 42 && !open.interacted)
        let read = Opening()
        read.rowsEmpty = false
        read.move(true)
        read.firstUnread = 42
        read.move(false)
        check("reading", read.interacted && read.placed == nil)
        var correct = true
        for height: CGFloat in [320,375,430,667,874,956] {
            for inset: CGFloat in [0,34,96,290,428] where inset < height {
                for gap: CGFloat in [-2,0,16,17,66] {
                    let y = 1198 + inset - height - gap
                    let below = TGHistoryEnd.offset(content: 1198, height: y + height, inset: inset)
                    correct = correct && below == gap
                }
            }
        }
        check("keyboard", correct)
        var usage = rusage()
        if getrusage(RUSAGE_SELF, &usage) == 0 { print("Peak RSS bytes", usage.ru_maxrss) }
    }
}
'''


@unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6')
class Lifecycle(unittest.TestCase):
    def test_interleavings(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'probe.swift'
            binary = Path(work) / 'probe'
            path.write_text(program())
            subprocess.run(['swiftc','-parse-as-library','-swift-version','6', IOS/'TGClient.swift', path,
                            '-o', binary], check=True, timeout=60)
            result = subprocess.check_output([binary], text=True, timeout=15)
            print(result)
            probes = [line for line in result.splitlines() if line.startswith(("PASS ", "FAIL "))]
            self.assertGreaterEqual(len(probes), 30)
            for line in probes:
                with self.subTest(case=line.split()[1]):
                    self.assertTrue(line.startswith("PASS "), line)

    def test_privacy_wiring(self):
        self.assertIn('.updating($touching)', source('StoriesViews'))
        self.assertIn('.onChange(of: touching)', source('StoriesViews'))
        self.assertIn('environment(\\.tgListPreviewOwner, store.listPreviewOwner)', source('RootView'))
        self.assertIn('let owner = previewOwner, owner == store.account', source('ChatPreview'))
        self.assertIn('!chat.protected, chat.kind != "secret"', source('ChatPreview'))
        self.assertIn('TGMediaPreview.thumbnail(store, peer: chat.id', source('RichText'))
        self.assertIn('entry.thumbnail = api.bound(to: account)', source('Settings'))


if __name__ == '__main__':
    unittest.main()
