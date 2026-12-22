"""Swift 6 synthetic transport for the shared native account panels. No live sessions."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/ios/App'


@unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6')
class Panels(unittest.TestCase):
    def execute(self, source):
        with tempfile.TemporaryDirectory() as work:
            Path(work, 'test.swift').write_text(source)
            subprocess.run(['swiftc', '-swift-version', '6', '-parse-as-library', 'test.swift', '-o', 'check'],
                           cwd=work, timeout=90, check=True)
            subprocess.run(['./check'], cwd=work, timeout=15, check=True)

    def test_inline_bot_and_utf16_quote_boundaries(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        extras = (APP / 'TGCloudExtras.swift').read_text()
        helpers = extras[extras.index('enum TGCloudInput {'):].split('    @available', 1)[0] + '}'
        self.execute(client[:client.index('public enum TGClientError:')] + helpers + r'''
@main struct Run {
    static func main() {
        precondition(TGCloudInput.inline("@example_bot query"))
        precondition(!TGCloudInput.inline("name@example_bot query"))
        precondition(!TGCloudInput.inline("@odd!name query"))
        precondition(!TGCloudInput.inline("@example_bot"))
        let message = "🦊 Azul y verde"
        precondition(TGCloudInput.quote(message, selection:NSRange(location:3, length:4)) == ["quote":"Azul", "quote_offset":3])
        precondition(TGCloudInput.quote(message, selection:NSRange(location:1, length:2)) == nil)
        precondition(TGCloudInput.quote(message, selection:NSRange(location:2, length:1)) == nil)
        precondition(TGCloudInput.quote(message, selection:NSRange(location:3, length:Int.max)) == nil)
    }
}
''')

    def test_identity_read_is_shared_but_invalidated_before_switch(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        chat = (APP / 'TGConversation.swift').read_text()
        start = chat.index('    private var authorRead:')
        methods = chat[start:chat.index('    @Published public private(set) var newerFailures', start)]
        self.execute(client[:client.index('public enum TGClientError:')] + r'''
@MainActor final class Chat {
    var peer: Int64? = 27, account: String? = "A"
    var canReply = true, preview = false, locked = false, revision = 0, requests = 0
    var discussion: Int?, editing: Int?
    struct Topic { let id: Int64 }
    var topic: Topic?
    var store: Chat { self }
    var api: Chat { self }
    func current(_ id: Int64, _ owner: String) -> Bool { owner == account && id == peer }
    func bound(to owner: String) -> Chat { precondition(owner == account); return self }
    func telegramPanel(account: JSONValue, page: JSONValue, peer: JSONValue,
                       topicId: JSONValue?, args: JSONValue) async throws -> JSONValue {
        precondition(page == "identity" && args == ["picker":true])
        requests += 1
        try await Task.sleep(for: .milliseconds(5))
        return ["choices":2]
    }
''' + methods + r'''
}
@main struct Run {
    @MainActor static func main() async throws {
        let c = Chat()
        async let first = c.availableAuthors()
        async let second = c.availableAuthors()
        let (one, two) = try await (first, second)
        precondition(one == two && c.requests == 1)
        _ = try await c.availableAuthors()
        precondition(c.requests == 1)
        c.invalidateAuthors()
        _ = try await c.availableAuthors()
        c.topic = Chat.Topic(id: 7)
        _ = try await c.availableAuthors()
        c.revision += 1
        _ = try await c.availableAuthors()
        precondition(c.requests == 4)
        c.preview = true
        do { _ = try await c.availableAuthors(); preconditionFailure() }
        catch is CancellationError {}
        precondition(c.requests == 4)
    }
}
''')

    def test_calendar_confirmation_form_scope_and_account_changes(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        panel = (APP / 'TGCloudPanel.swift').read_text()
        panel = panel[panel.index('enum TGCloudEntry:'):panel.index('private struct TGCloudThumb: View')]
        panel = panel[:panel.rindex('@available')].replace(': ObservableObject', '').replace('@Published ', '')
        self.execute(client[:client.index('public enum TGClientError:')] + panel + r'''
struct TGChat {
    var id: Int64 = 20, isSelf = false, canAdmin = true, canViewStats = false, canSendAs = false, kind = "user"
}
@MainActor struct Binding<T> {
    let get: () -> T
    let set: (T) -> Void
}
@MainActor final class TGStore {
    var revision = 2, locked = false, account: String? = "A", toast: String?
    var client: TGStore { self }
    var chats: TGStore { self }
    var answers: [JSONValue] = []
    var sent: [(String, JSONValue)] = []
    var hook: () -> Void = {}
    func bound(to owner: String) -> TGStore { precondition(owner == account); return self }
    func t(_ key: String) -> String { key }
    func failureText(_ err: Error) -> String? { "failure" }
    func sender(_ id: Int64?, name: String, for peer: Int64) {}
    func telegramPanel(account: JSONValue, page: JSONValue, peer: JSONValue, topicId: JSONValue?,
                       args: JSONValue) async throws -> JSONValue {
        precondition(account == "A" && peer == 20 && topicId == 7)
        sent.append((page.string!,args))
        hook()
        return answers.removeFirst()
    }
}
@main struct Run {
    @MainActor static func main() async {
        precondition(TGCloudDate.read("2026-02-29") == nil)
        precondition(TGCloudDate.write(TGCloudDate.read("2024-02-29")!) == "2024-02-29")
        let away = TGCloudAction(["title":"Away","page":"away"])!
        let frame = TGCloudFrame(request:away, response:["fields":[["key":"start","value":""],["key":"end"]]])
        let start = TGCloudDate.clock().date(from:frame.values["start"]!.string!)!
        let end = TGCloudDate.clock().date(from:frame.values["end"]!.string!)!
        precondition(end > start)
        let s = TGStore(), c = TGCloudSession(store:s, entry:.calendar, peer:20, topic:7, args:[:])
        precondition(TGCloudAction(["page":"post_paid","title":"Pay"]) == nil)
        let first: JSONValue = ["title":"month", "month":"2026-05", "rows":[["day":1, "detail":"5"]],
            "fields":[["key":"date","kind":"date","value":"2026-05-01"]],
            "submit":["title":"open","page":"day","args":["token":"tok"]],
            "more":["title":"more","page":"calendar","args":["offset":20]]]
        let month = TGCloudAction(.calendar, args:["saved_peer":-53,"offset":12])
        var testMonth = first.object!
        testMonth["fields"] = [["label":"Select date","key":"date"]]
        let jump = TGCloudFrame(request:month,response:.object(testMonth)).calendar(at:TGCloudDate.read("2024-02-29")!)!
        precondition(jump.replace && jump.page == "calendar" && jump.args == ["month":"2024-02","saved_peer":-53])
        s.answers = [first, ["rows":[["day":1,"detail":"2"],["day":3]]],
            ["title":"day","rows":[["title":"example"]]], ["done":true], first]
        func run(_ action: TGCloudAction, confirmed: Bool = false) async {
            c.perform(action,confirmed:confirmed)
            while c.busy { await Task.yield() }
        }
        c.perform(c.initial)
        c.perform(c.initial)
        while c.busy { await Task.yield() }
        precondition(s.sent.count == 1)
        let edited = c.value("date")
        edited.set("2026-05-05")
        c.current?.values["token"] = "not valid"
        await run(c.current!.more!)
        precondition(c.current?.rows.count == 2 && c.current?.rows[0]["detail"] == "7")
        precondition(s.sent.last?.1 == ["offset":20] && c.current?.more == nil)
        await run(c.current!.submit!)
        precondition(s.sent.last?.1 == ["token":"tok", "date":"2026-05-05"] && c.history.count == 1)
        edited.set("stale")
        precondition(c.current?.values.isEmpty == true)
        let op = TGCloudAction(["page":"resolve_join","title":"review","confirm":"confirm?"])!
        await run(op)
        precondition(c.dialog?.id == op.id && s.sent.count == 3)
        await run(op,confirmed:true)
        precondition(s.sent.map(\.0) == ["calendar","calendar","day","resolve_join","calendar"] && c.history.isEmpty)
        s.answers = [["open":["peer":20,"id":6]]]
        s.hook = { s.revision += 1; s.account = "B" }
        await run(c.initial)
        precondition(c.destination == nil && c.current?.response == first)
        await run(op, confirmed:true)
        precondition(s.sent.count == 6)
        let forum = TGCloudAction(.forum_view, args:[:])
        let topics: [JSONValue] = [["topic_id":7], ["topic_id":8]]
        let pins = TGCloudFrame(request:forum, response:["rows": .array(topics), "reorder_token": "permitted"])
        precondition(pins.reorder(topics) == nil)
        precondition(pins.reorder([topics[0], topics[0]]) == nil)
        precondition(pins.reorder([topics[1], topics[0], [:]]) == nil)
        precondition(pins.reorder([topics[1], ["topic_id":6]]) == nil)
        precondition(pins.reorder([topics[1], topics[0]])?.args == ["token":"permitted", "order":[8,7]])
        let readOnly = TGCloudFrame(request:forum, response:["rows": .array(topics)])
        precondition(readOnly.reorder([topics[1], topics[0]]) == nil)
        let app = TGStore(), compose = TGCloudSession(store:app, entry:.compose, peer:20, topic:7, args:[:])
        app.answers = [["title":"Compose"], ["title":"Preview"], ["done":true, "sent":true,"peer":20]]
        for action in [compose.initial, TGCloudAction(.compose, args:["mode":"preview"]),
                       TGCloudAction(.compose, args:["mode":"preview", "confirmed":true])] {
            compose.perform(action)
            while compose.busy { await Task.yield() }
        }
        precondition(compose.finish && compose.completed?["peer"] == 20 && app.sent.count == 3)

        // The entire eligible list arrives in one request. Preserve decimal identifiers,
        // refuse partial lists and never flatten contacts into page arguments.
        var rows: [JSONValue] = []
        for i in 1...140 {
            let uid = String(9_007_199_254_740_992 + i)
            let row: JSONValue = ["key": .string(uid), "label": .string("Ágata " + String(i)),
                                  "kind": "toggle", "value": .bool(i == 140)]
            rows.append(row)
        }
        let picker: JSONValue = ["fields": .array(rows), "submit": ["page":"friends_set", "title":"Save",
                               "args":["token":"restricted","extra":"ignored"]]]
        let data = TGCloseFriends(picker)!
        precondition(data.contacts.count == 140 && data.selected == ["9007199254741132"])
        precondition(data.saving([])?.args == ["token":"restricted","selected":[]])
        precondition(data.saving(["forged"]) == nil)
        precondition(TGCloseFriends(["fields":[],"submit":nil])?.canSave == false)
        precondition(TGCloseFriends(["fields":[rows[0],rows[0]],"submit":picker["submit"]!]) == nil)
        precondition(TGCloseFriends(["fields":[rows[0]],"buttons":[["page":"friends"]]]) == nil)
        precondition(TGCloseFriends(["fields":[rows[0]],"submit":["page":"friends_set","title":"Save"]]) == nil)
        let model = TGStore()
        let edit = TGCloudSession(store:model, entry:.story_editor, peer:20, topic:7, args:[:])
        model.answers = [["fields":[["key":"caption","value":"before"],["key":"audience","value":"everyone"]]],
                         picker, picker, ["done":true]]
        edit.perform(edit.initial)
        while edit.busy { await Task.yield() }
        edit.value("caption").set("draft")
        edit.value("audience").set("close")
        let saved = edit.current!.id
        for cancel in [true,false] {
            edit.perform(TGCloudAction(.friends,args:[:]))
            while edit.busy { await Task.yield() }
            precondition(edit.current?.submit == nil && edit.current?.values.isEmpty == true)
            if cancel {
                edit.back()
            } else {
                let action = edit.current!.friends!.saving(["9007199254740993"])!
                edit.perform(action)
                edit.perform(action)
                while edit.busy { await Task.yield() }
            }
            precondition(edit.current?.id == saved && edit.current?.values == ["caption":"draft","audience":"close"])
            precondition(edit.completed == nil && !edit.finish && edit.history.isEmpty)
        }
        precondition(model.sent.map { $0.0 } == ["story_editor","friends","friends","friends_set"])
        precondition(model.sent.last?.1 == ["selected":["9007199254740993"],"token":"restricted"])
        let direct = TGCloudSession(store:model,entry:.friends,peer:20,topic:7,args:[:])
        model.answers = [picker,["done":true]]
        direct.perform(direct.initial)
        while direct.busy { await Task.yield() }
        direct.perform(direct.current!.friends!.saving([])!)
        while direct.busy { await Task.yield() }
        precondition(direct.finish && model.sent.last?.1 == ["token":"restricted","selected":[]])
        var admin = TGChat()
        admin.kind = "group"
        precondition(TGCloudEntry.tools(for:admin).contains(.admin))
        precondition(!TGCloudEntry.tools(for:admin).contains(.stats))
        admin.canViewStats = true
        precondition(TGCloudEntry.tools(for:admin).contains(.stats))
        var secret = TGChat()
        secret.kind = "secret"
        precondition(TGCloudEntry.tools(for:secret).isEmpty)
    }
}
''')

    def test_calendar_keeps_topic_through_profile_dismissal(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        views = (APP / 'TGSavedDialogs.swift').read_text()
        route = views[views.index('@MainActor\nprivate struct TGSavedSession'):
                      views.index('@available(iOS 17.0, *)\nstruct TGSavedSource:')]
        self.execute(client[:client.index('public enum TGClientError:')] + route + r'''
struct TGChat { let id: Int64 }
struct TGForumTopic {
    let id: Int64
    init?(_ data: JSONValue) { guard let topic = data["id"]?.int else { return nil }; id = topic }
}
typealias TGClient = TGStore
typealias DismissAction = () -> Void
enum TGRoute { case chat(TGChat), topic(TGChat, TGForumTopic) }
@MainActor final class TGStore {
    var revision = 2, locked = false, account: String? = "A", toast: String?
    var client: TGStore { self }
    var conversation: TGStore { self }
    var peer: Int64? = 80, topic = TGForumTopic(["id": 5])
    var reply: JSONValue = ["id": 9]
    var lookedUp = 0, jumps = 0
    var stale = false
    func bound(to owner: String) -> TGStore { precondition(owner == account); return self }
    func t(_ key: String) -> String { key }
    func failureText(_ err: Error) -> String? { "failure" }
    func forumTopicInfo(peer: JSONValue, topicId: JSONValue, account: JSONValue) async throws -> JSONValue {
        precondition(peer == 80 && topicId == 9 && account == "A")
        lookedUp += 1
        if stale { revision += 1 }
        return reply
    }
    func jumpWhenOpen(_ peer: Int64, _ message: Int64, topicID: Int64?) async {
        precondition(peer == 80 && message == 99 && topicID == 9)
        jumps += 1
    }
}
@main struct Run {
    @MainActor static func main() async throws {
        let s = TGStore(), route = TGProfileMessageJump(chat: TGChat(id:80), message:99, topic:9, revision:2)
        var navigated = 0, dismissed = 0
        func open(_ from: Int64?) {
            route.open(store:s, fromChat:from, dismiss:{ dismissed += 1 }) { target in
                guard case let .topic(chat,topic) = target, chat.id == 80, topic.id == 9 else { fatalError() }
                navigated += 1
                s.topic = topic
            }
        }
        open(80)
        for _ in 0..<120 where s.jumps == 0 { try await Task.sleep(for:.milliseconds(10)) }
        precondition(s.lookedUp == 1 && navigated == 1 && s.jumps == 1 && dismissed == 1)
        open(80)
        for _ in 0..<100 where s.jumps == 1 { await Task.yield() }
        precondition(s.lookedUp == 1 && navigated == 1 && s.jumps == 2 && dismissed == 2)
        s.reply = ["id":5]
        open(nil)
        for _ in 0..<100 where s.lookedUp == 1 { await Task.yield() }
        precondition(s.lookedUp == 2 && navigated == 1 && s.jumps == 2)
        s.reply = ["id":9]
        s.stale = true
        open(nil)
        for _ in 0..<100 where s.lookedUp == 2 { await Task.yield() }
        precondition(s.lookedUp == 3 && navigated == 1 && s.jumps == 2)
    }
}
''')

    def test_watch_action_scope_and_paid_search_rejection(self):
        phone = (ROOT / 'watch/TGASCIIWatch/Phone.swift').read_text()
        self.execute('import Foundation\n' + phone[phone.index('struct WatchMentionPage:'):] + r'''
@main struct Run {
    static func main() throws {
        func action(_ text: String) throws -> WatchTelegramAction {
            try JSONDecoder().decode(WatchTelegramAction.self, from: Data(text.utf8))
        }
        let paid = try action(#"{"page":"post_paid","title":"Paid","confirm":"2 stars"}"#)
        let send = try action(#"{"page":"quick_send","title":"Send","args":{"token":"opaque"}}"#)
        let safe = try action(#"{"page":"quick_send","title":"Send","confirm":"Review?","args":{"token":"opaque"}}"#)
        let invalid = try action(#"{"page":"identity","title":"Send","args":{"choose":true}}"#)
        precondition(!paid.allowed(in:"shortcuts") && !send.allowed(in:"shortcuts"))
        precondition(safe.allowed(in:"shortcuts") && !safe.allowed(in:"calendar"))
        precondition(!invalid.allowed(in:"identity"))
        let watch = #"{"open":{"peer":23,"id":5,"message":{"text":"photo","date":231}}}"#
        let result = try JSONDecoder().decode(WatchTelegramPage.self, from: Data(watch.utf8))
        precondition(result.open?.message?.text == "photo" && result.open?.id == 5)
    }
}
''')
