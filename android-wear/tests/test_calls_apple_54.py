"""Swift native call history and link workflows, with a synthetic transport only."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


def part(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


class CallsApple(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Swift 6 with SwiftUI")
    def test_group_pages_details_selection_and_link_lifecycle(self):
        client = (APP.parent / "TGClient.swift").read_text()
        calls = (APP / "TGCalls.swift").read_text()
        chat_list = (APP / "TGChatListView.swift").read_text()
        program = (client[:client.index("public enum TGClientError:")] + "\nimport SwiftUI\n" +
                   part(chat_list, "enum TGChatTime {", "/// The same operations, in the same order") +
                   part(calls, 'struct TGCall:', 'struct TGCallPerson:') +
                   part(calls, 'struct TGCallRecord:', '/// A contact to invite') +
                   part(calls, 'func tgClockTime(', 'public final class TGCalls:').split('@available')[0] +
                   calls[calls.index('/// The history of calls (callsView)'):] + r'''
struct TGChat {
    let id: Int64
    var name: String
    var kind = ""
}
struct TGJoined {
    static func locale(_ lang: String) -> Locale { .current }
}
struct Chats {
    func chat(_ peer: Int64) -> TGChat? { nil }
}
@MainActor final class Calls {
    var featureOn = true, historyOn = true, groupAvailable = true
    var group: TGCall?
    var call: TGCall?
    var available = true
    var record = [String]()
    var store: TGStore!
    func current(_ account: String) -> Bool { account == store.account && !store.locked }
    func receiveGroup(_ value: JSONValue) { group = TGCall.from(value) }
    func start(_ peer: Int64, video: Bool) async { record.append("direct:\(peer):\(video)") }
    func groupAct(_ action: String, peer: Int64? = nil, video: Bool = false, user: Int64? = nil) async -> JSONValue? {
        record.append("\(action):\(peer ?? user ?? 0):\(video)")
        let state: JSONValue = ["token":"group","state":"active","conference":true]
        receiveGroup(state)
        return state
    }
''' + part(calls, '    func startSelected(', "    /// The call's buttons") + r'''
}
@MainActor final class Client {
    var deletes = [(peer:Int64?, size:Int, clear:Bool, everyone:Bool)]()
    var requests: [(String,String?)] = []
    var pageCount = 0
    var failAt: Int?
    var duringDelete: (() -> Void)?
    func calls(offset: JSONValue?, missed: JSONValue?, account: JSONValue?) async throws -> JSONValue {
        precondition(account == .string("A"))
        pageCount += 1
        if offset == nil {
            return ["items":[["id":6,"peer":51,"date":1000,"outgoing":true]],"more":true,"next":2]
        }
        return ["items":[["id":6,"peer":51,"date":1000,"outgoing":true],["id":5,"peer":51,"date":990]],"more":false]
    }
    func callHistoryDelete(account: JSONValue, peer: JSONValue? = nil, ids: JSONValue? = nil, clear: JSONValue? = nil,
                           everyone: JSONValue) async throws -> JSONValue {
        precondition(account == .string("A"))
        deletes.append((peer?.int, ids?.array?.count ?? 0, clear?.bool ?? false, everyone.bool!))
        if deletes.count == failAt { throw URLError(.timedOut) }
        duringDelete?()
        return .bool(true)
    }
    func callLink(account: JSONValue, action: JSONValue, token: JSONValue? = nil) async throws -> JSONValue {
        precondition(account == .string("A"))
        requests.append((action.string!,token?.string))
        if action.string == "create" { return ["link":"https://t.me/call/abc_X-2","token":"private"] }
        precondition(token?.string == "private")
        return action.string == "join" ? ["token":"join","state":"active"] : .bool(true)
    }
}
@MainActor final class TGStore {
    enum Stage { case ready }
    var stage = Stage.ready
    var locked = false, revision = 2
    var account: String? = "A"
    var toast: String?
    var language = "es"
    var settings: JSONValue = [:]
    let calls = Calls(), client = Client(), chats = Chats()
    func t(_ text: String) -> String { text }
    func failureText(_ err: Error) -> String? { "error" }
}
@main struct Check {
    @MainActor static func main() async {
        let s = TGStore()
        s.calls.store = s
        let history = TGCallHistory(store: s)
        let api = s.client
        await history.appear()
        await history.load(page: true)
        precondition(history.items.count == 2 && history.groups.count == 1)
        precondition(history.groups[0].directions == ["Outgoing","Incoming"])
        var failed = history.items[0], conference = history.items[0], old = history.items[0]
        var clock = history.items[0]
        clock.date = Calendar.current.date(bySettingHour: 11, minute: 26, second: 37, of: Date())!.timeIntervalSince1970
        clock.duration = 83
        let short = history.shortDate(clock), full = history.date(clock), detail = history.detail(clock)
        precondition(short == TGChatTime.short(clock.date) && detail.hasSuffix("1:23"))
        var yesterday = clock
        yesterday.date = Calendar.current.date(byAdding: .day, value: -1, to: Date())!.timeIntervalSince1970
        let day = history.shortDate(yesterday)
        s.settings = ["show_seconds":true]
        var next = clock
        next.date += 1
        precondition(history.shortDate(clock) != short && history.date(clock) != full)
        precondition(history.shortDate(next) != history.shortDate(clock) && history.date(next) != history.date(clock))
        precondition(history.shortDate(yesterday) == day && history.detail(clock) == detail)
        s.settings = ["show_seconds":false]
        precondition(history.shortDate(next) == short && history.date(next) == full && history.detail(next) == detail)
        failed.missed = true
        conference.conference = true
        old.date = 100000
        let grouped = TGRecentCalls.grouped([failed,failed,conference,conference,failed,history.items[1],old])
        precondition(grouped.count == 6 && grouped[0].directions == ["Missed"])
        precondition(grouped[1].directions == ["Conference call"])
        await history.remove(.entries([]), everyone: false)
        precondition(api.deletes.isEmpty)
        let long = (1...204).compactMap { i in TGCallRecord(["peer":32,"id":.number(Double(i))]) }
        await history.remove(.entries(history.items + long + [long[0]]), everyone: false)
        precondition(api.deletes.map(\.size) == [100,100,4,2] && api.deletes.map(\.peer) == [32,32,32,51])
        precondition(api.deletes.allSatisfy { !$0.clear && !$0.everyone } && history.items.isEmpty)
        await history.remove(.entireHistory, everyone: true)
        precondition(api.deletes.last?.clear == true && api.deletes.last?.peer == nil && api.deletes.last?.everyone == true)
        api.failAt = api.deletes.count + 2
        await history.remove(.entries(long), everyone: false)
        precondition(s.toast == "error" && api.pageCount == 3 && !history.deleting)
        for link in ["http://t.me/call/a", "https://t.me/call/a?token=Z", "https://example.com/call/aa", "https://t.me/call/a/b"] {
            precondition(TGCallLink(["link":.string(link),"token":"other"]) == nil)
        }
        await history.updateLink()
        guard let link = history.link else { preconditionFailure() }
        precondition(api.requests.count == 1 && api.requests[0].1 == nil)
        await history.updateLink()
        precondition(api.requests.count == 1)
        s.calls.groupAvailable = false
        await history.openLink(link)
        precondition(api.requests.count == 1 && !history.linkError.isEmpty)
        s.calls.groupAvailable = true
        await history.openLink(link)
        precondition(s.calls.group?.token == "join")
        await history.updateLink(revoke: link)
        precondition(api.requests.map { $0.0 } == ["create","join","revoke"] && history.link == nil)
        s.calls.group = nil
        await s.calls.startSelected([5,6,6,7], video: true, account: "A", revision: 2)
        precondition(s.calls.record == ["conference:5:true","invite:6:false","invite:7:false"])
        s.calls.group = nil
        await s.calls.startSelected([4], video: false, account: "A", revision: 2)
        precondition(s.calls.record.last == "direct:4:false")
        api.duringDelete = { s.revision += 1; s.account = "B" }
        let count = api.deletes.count
        await history.remove(.entries(long), everyone: false)
        await history.remove(.entireHistory, everyone: true)
        await history.updateLink()
        precondition(api.deletes.count == count + 1 && api.requests.count == 3)
    }
}
''')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Check.swift"
            exe = Path(temp) / "check"
            path.write_text(program)
            subprocess.run(["swiftc", "-swift-version", "6", "-parse-as-library", str(path), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=20)

    def test_controls_respect_custom_colors_and_local_sharing(self):
        views = (APP / "TGCallsViews.swift").read_text()
        self.assertIn('Text(history.shortDate(record))', views)
        self.assertIn('Text(history.date(call))', views)
        self.assertIn("record.missed ? theme.missedCallStyle : theme.titleStyle", views)
        self.assertIn('colour("missed_call_color", "Missed call color"', (APP / "TGSettings.swift").read_text())
        self.assertIn("TGCloudInviteCode(url: link.url)", views)
        self.assertIn("ShareLink(item: link.url)", views)
        self.assertNotIn("openURL(", views)
        self.assertIn("history.openLink(link)", views)
        self.assertIn("history.updateLink(revoke: link)", views)
        self.assertIn("history.selectorClosed", views)
        self.assertIn("TG.calls.edit", views)
        self.assertIn(".swipeActions(edge: .trailing, allowsFullSwipe: false)", views)

    def test_expanded_story_alignment_preserves_order_when_scrolling(self):
        stories = (APP / "TGListStories.swift").read_text()
        self.assertIn('storyAlignment = string("story_alignment", "center")', (APP / "TGTheme.swift").read_text())
        tray = part(stories, 'private struct TGExpandedStories:', 'private func item(')
        self.assertIn('case "left": direction == .rightToLeft ? .trailing : .leading', tray)
        self.assertIn('case "right": direction == .rightToLeft ? .leading : .trailing', tray)
        self.assertIn('.frame(minWidth: proxy.size.width, alignment: trayAlignment)', tray)
        self.assertIn("ForEach(deck.order,", tray)
        self.assertNotIn(".reversed()", tray)
