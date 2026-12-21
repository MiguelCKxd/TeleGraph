"""Swift 6 tests for the iOS 5.3.1 filters, draft routing and account tools. No server or real account."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native' / 'ios' / 'App'


class DiscoveryIOS(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6')
    def test_models(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        discovery = (APP / 'TGDiscovery.swift').read_text()
        account = (APP / 'TGAccountTools.swift').read_text()
        conversation = (APP / 'TGConversation.swift').read_text()
        share = (APP / 'TGShare.swift').read_text()
        forum = (APP / 'TGForum.swift').read_text()
        self.assertEqual(forum.count('if topic.hasDraft {'), 2)
        self.assertIn('topic.updateDraft(record)', forum)

        def pure_struct(name):
            start = discovery.index('struct ' + name + ':')
            return discovery[start:discovery.index('    @available(', start)] + '\n}\n'

        program = (
            client[:client.index('public enum TGClientError:')] +
            share[share.index('public struct TGForumTopic:'):share.index('@available(iOS 17.0, *)')] +
            pure_struct('TGGlobalFilter') + pure_struct('TGUpcomingBirthday') +
            account[account.index('struct TGBusinessInterval:'):account.index('private struct TGBusinessZone:')] +
            account[account.index('enum TGToneFile {'):].split('\n}', 1)[0] + '\n}\n' +
            'private typealias TGComposerWords = (text: String, reply: Int64?, emoji: [Int], formats: [Int])\n' +
            conversation[conversation.index('    private struct DraftEcho {'):conversation.index('    private var echoes:')] +
            r'''
@main struct Run {
    static func main() throws {
        var topic = TGForumTopic(["id": 7, "has_draft": true, "draft": ""])!
        precondition(topic.hasDraft && topic.draft.isEmpty)
        precondition(TGForumTopic(["id": 1, "draft": "legacy"])!.hasDraft)
        precondition(!TGForumTopic(["id": 1])!.hasDraft)
        for record: JSONValue in [["text": "", "files": [["key": "x"]]], ["text": "", "reply": 45],
                                  ["text": "", "unsupported": true], ["text": "", "has_draft": true]] {
            topic.updateDraft(record)
            precondition(topic.hasDraft && topic.draft.isEmpty)
            topic.updateDraft(["text": "", "files": [], "reply": .null])
            precondition(!topic.hasDraft)
        }
        topic.updateDraft(["text": "a\n b"])
        topic.updateDraft(["unsupported": true])
        precondition(topic.hasDraft && topic.draft == "a b")

        var query = TGGlobalFilter()
        precondition(!query.active && !query.accepts("") && !query.accepts(" x ") && query.accepts(" ab "))
        query.kind = "photos"
        precondition(query.active && query.accepts(" ") && !query.accepts(" a "))
        let reference = Date(timeIntervalSince1970: 1750000000)
        query.start = reference
        query.end = reference
        let day = Calendar.current.dateInterval(of: .day, for: reference)!
        precondition(query.minDate == Int64(day.start.timeIntervalSince1970))
        precondition(query.maxDate == Int64(day.end.timeIntervalSince1970) - 1)
        query.start = day.end
        precondition(!query.valid && !query.accepts("text"))
        query.start = nil
        precondition(query.valid)
        let hidden = TGUpcomingBirthday(["id": 20, "day": 29, "month": 2, "when": 0])
        precondition(hidden != nil && hidden?.year == nil)
        precondition(TGUpcomingBirthday(["id": 30, "day": 0, "month": 13, "when": 0]) == nil)
        precondition(TGUpcomingBirthday(["id": 30, "day": 17, "month": 2, "when": 2]) == nil)

        let slots = TGBusinessInterval.decode([[540, 1020], [1440, 2880], [10000, 10140], [12, 12], [-1, 0]])
        precondition(slots.count == 3 && slots.allSatisfy(\.valid))
        precondition(slots[0].day == 0 && slots[0].encoded == [540, 1020])
        precondition(slots[1].nextDay && slots[1].encoded == [1440, 2880])
        precondition(slots[2].day == 6 && slots[2].nextDay && slots[2].encoded == [10000, 10140])
        precondition(TGBusinessInterval.decode([[0, 10080]]).map(\.day) == Array(0...6))
        precondition(TGBusinessInterval.decode([[10080, 11520]])[0].encoded == [0, 1440])
        precondition(!TGBusinessInterval(day: 0, start: 1300, end: 100).valid)
        // The server counts Unicode code points, not Swift grapheme clusters or UTF-16 units.
        precondition(!TGBusinessAddress.tooLong(String(repeating: "🙂", count: 96)))
        precondition(TGBusinessAddress.tooLong(String(repeating: "e\u{301}", count: 49)))
        precondition(TGBusinessAddress.tooLong(String(repeating: "b", count: 97)))

        func echo(_ topic: Int64, _ style: [Int], files: [String] = [], quality: String = "sd") -> DraftEcho {
            DraftEcho(root: topic, words: ("same", nil, [], style), files: files, quality: quality)
        }
        let first = echo(3, [0])
        precondition(first.matches(echo(3, [0], quality: "hd")))
        precondition(!first.matches(echo(4, [0])))
        precondition(!first.matches(echo(3, [1])))
        precondition(!first.matches(echo(3, [0], files: ["photo"])))
        precondition(!echo(3, [0], files: ["a"]).matches(echo(3, [0], files: ["a"], quality: "hd")))

        let file = URL(fileURLWithPath: "sample")
        try Data([1, 2, 3]).write(to: file)
        let over = try TGToneFile.read(file, limit: 2)
        let exact = try TGToneFile.read(file, limit: 3)
        precondition(over == nil && exact == "AQID")
        try Data().write(to: file)
        let empty = try TGToneFile.read(file, limit: 3)
        precondition(empty == nil)
    }
}
''')
        with tempfile.TemporaryDirectory() as temporary:
            Path(temporary, 'check.swift').write_text(program)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', 'check.swift', '-o', 'check'],
                           cwd=temporary, check=True, timeout=120)
            subprocess.run(['./check'], cwd=temporary, check=True, timeout=20)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires AVFoundation')
    def test_notification_tone_bridge(self):
        import wave
        account = (APP / 'TGAccountTools.swift').read_text()
        bridge = account[account.index('@objc(TGNotificationTone)'):]
        program = 'import AVFoundation\nimport Foundation\n' + bridge + r'''
@main struct Run {
    static func main() throws {
        let path = URL(fileURLWithPath: "sounds", isDirectory: true)
        let short = try Data(contentsOf: URL(fileURLWithPath: "short.wav"))
        let long = try Data(contentsOf: URL(fileURLWithPath: "long.wav"))
        let key = String(repeating: "abc4", count: 16)
        let foreign = String(repeating: "cef3", count: 16)
        let escaped = try TGNotificationTone.convert(String(repeating: "../", count: 21) + "a", data: short, in: path)
        let refused = try TGNotificationTone.convert(key, data: long, in: path)
        let empty = try TGNotificationTone.convert(key, data: Data(), in: path)
        let oversized = try TGNotificationTone.convert(key, data: Data(count: 2_000_001), in: path)
        precondition(escaped == nil && refused == nil && empty == nil && oversized == nil)
        for id in [key, foreign, key] {
            let sound = try TGNotificationTone.convert(id, data: short, in: path)
            precondition(sound == "tg-\(id).caf")
            let saved = try AVAudioFile(forReading: path.appendingPathComponent(sound!))
            precondition(saved.length == 1600 && saved.fileFormat.sampleRate == 8000)
            precondition(saved.fileFormat.streamDescription.pointee.mFormatID == kAudioFormatLinearPCM)
            precondition(saved.fileFormat.streamDescription.pointee.mBitsPerChannel == 16)
        }
        let names = try FileManager.default.contentsOfDirectory(atPath: path.path)
        precondition(names.count == 2)
        for selector in ["install:data:", "filename:", "remove:"] {
            precondition(TGNotificationTone.responds(to: NSSelectorFromString(selector)))
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            for name, length in [('short', 1600), ('long', 30 * 8000)]:
                with wave.open(str(Path(temporary, name + '.wav')), 'wb') as sound:
                    sound.setparams((1, 1, 8000, 0, 'NONE', ''))
                    sound.writeframes(bytes([120, 139]) * (length // 2))
            Path(temporary, 'check.swift').write_text(program)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', 'check.swift', '-o', 'check'],
                           cwd=temporary, check=True, timeout=120)
            subprocess.run(['./check'], cwd=temporary, check=True, timeout=20)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6')
    def test_vote_navigation_and_birthday_cache(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        discovery = (APP / 'TGDiscovery.swift').read_text()
        contacts = (APP / 'TGContacts.swift').read_text()
        conversation = (APP / 'TGConversation.swift').read_text()
        start = discovery.index('struct TGUpcomingBirthday:')
        program = (
            client[:client.index('public enum TGClientError:')] +
            discovery[start:discovery.index('    @available(', start)] + '\n}\n' + r'''
struct TGMessage {
    var id: Int64 = 10
    var unseenMention = false
    var canSeeMention = false
    var unseenVotes = false
    var unseenReaction = true
}
struct Row {
    var pollVotes = 2, reactions = 5, mentions = 3
    let id: Int64 = 7
}
@MainActor final class Harness {
    var store: Harness { self }
    var api: Harness { self }
    var chats: Harness { self }
    var forums: Harness { self }
    var client: Harness { self }
    var account: String? = "A"
    var peer: Int64? = 40
    var discussion: Int?, toast: String?
    var revision = 0, composeSession = 0, place = 1, focusRevision = 0
    var locked = false, preview = false, topicGone = false, loading = false, finding = false
    var topic: Row? = Row()
    var topicValue: JSONValue? { topic.map { Self.number($0.id) } }
    var focus: Int64?
    var messages = [TGMessage()]
    var snapshotOnly = Set<Int64>()
    var actions: [String] = []
    var result: JSONValue = ["id": 10, "count": 2, "last": false]
    var beforeReply: (() -> Void)?
    var birthdayToken: UUID?, birthdayCheck: Date?
    var birthdays: [TGUpcomingBirthday] = []
    var birthdayLoads = 0
    func follow() {}
    func live(_ name: String, _ revision: Int) -> Bool { name == account && revision == self.revision }
    func bound(to owner: String) -> Harness { precondition(owner == account); return self }
    func birthdays(account: JSONValue) async throws -> JSONValue {
        birthdayLoads += 1
        beforeReply?()
        return [["id": 3, "day": 3, "month": 2, "when": -1], ["id": 5, "day": 5, "month": 2, "when": 1],
                ["id": 4, "day": 4, "month": 2, "when": 0], ["id": 4, "day": 4, "month": 2, "when": 0]]
    }
    static func number(_ id: Int64) -> JSONValue { .number(Double(id)) }
    func current(_ peer: Int64, _ owner: String, place: Int? = nil) -> Bool {
        peer == self.peer && owner == account && (place == nil || self.place == place)
    }
    func chat(_ peer: Int64) -> Row? { nil }
    func message(_ id: Int64) -> TGMessage? { messages.first { $0.id == id } }
    func replace(_ message: TGMessage) { messages[0] = message }
    func jump(_ id: Int64) async {
        if message(id) != nil { focusRevision += 1; focus = id }
    }
    func failureText(_ error: Error) -> String? { "failure" }
    func call(_ method: String, _ values: [String: JSONValue]) async throws -> JSONValue { fatalError() }
    func mentionCount(_ value: Int, for peer: Int64, topic: Int64? = nil) { precondition(peer == 40 && topic == 7) }
    func mentions(account: JSONValue, peer: JSONValue, action: JSONValue, ids: JSONValue?, topicId: JSONValue?) async throws -> JSONValue {
        precondition(peer == 40 && topicId == 7 && account == "A")
        if action == "seen" { precondition(ids == [10]) }
        else { precondition(ids == nil) }
        actions.append(action.string!)
        beforeReply?()
        return result
    }
    func pollVotes(peer: JSONValue, action: JSONValue, topicId: JSONValue?, account: JSONValue) async throws -> JSONValue {
        precondition(peer == 40 && topicId == 7 && account == "A")
        actions.append(action.string!)
        beforeReply?()
        return result
    }
    func reactionCount(_ count: Int, for peer: Int64, topic: Int64? = nil) { fatalError() }
    func pollVoteCount(_ count: Int, for peer: Int64, topic: Int64? = nil) { precondition(topic == 7) }
''' + contacts[contacts.index('    func loadBirthdays()'):contacts.index('    public func load() async {')] +
            conversation[conversation.index('    var unreadReactionCount:'):conversation.index('    /// Brings a message into view:')] +
            r'''
}
@main struct Run {
    @MainActor static func main() async {
        let c = Harness()
        await c.loadBirthdays()
        await c.loadBirthdays()
        precondition(c.birthdays.map(\.id) == [4, 5, 3] && c.birthdayLoads == 1)
        c.birthdayCheck = nil
        c.birthdays = []
        c.beforeReply = { c.revision += 1 }
        await c.loadBirthdays()
        precondition(c.birthdays.isEmpty && c.birthdayToken == nil)
        c.beforeReply = nil

        var offers = 0
        await c.readReactions(.seen, ids: [10], votes: true)
        precondition(c.actions.isEmpty)
        await c.readReactions(.next, votes: true) { offers += 1 }
        precondition(offers == 0 && c.focus == 10 && c.unreadPollCount == 2)
        c.result = ["id": 11, "count": 2, "last": true]
        await c.readReactions(.next, votes: true) { offers += 1 }
        precondition(offers == 0)
        c.result = ["id": 10, "count": 2, "last": true]
        await c.readReactions(.next, votes: true) { offers += 1 }
        precondition(offers == 1 && c.actions == ["next", "next", "next"] && c.messages[0].unseenVotes)
        c.beforeReply = { c.composeSession += 1 }
        c.result = ["count": 0]
        await c.readReactions(.all, votes: true)
        precondition(c.unreadPollCount == 2)
        c.beforeReply = nil
        await c.readReactions(.all, votes: true)
        precondition(c.unreadPollCount == 0 && c.unreadReactionCount == 5)
        precondition(!c.messages[0].unseenVotes && c.messages[0].unseenReaction)
        c.actions = []
        c.result = ["id": 10, "count": 3]
        await c.readReactions(.next, mentions: true)
        precondition(c.messages[0].unseenMention && c.unreadMentionCount == 3)
        await c.readReactions(.seen, ids: [10], mentions: true)
        precondition(c.actions == ["next"]) // An unplayed voice message.
        c.messages[0].canSeeMention = true
        c.snapshotOnly.insert(10)
        await c.readReactions(.seen, ids: [10], mentions: true)
        precondition(c.actions == ["next"])
        c.snapshotOnly.removeAll()
        c.result = ["count": 2]
        await c.readReactions(.seen, ids: [10, 90], mentions: true)
        precondition(c.actions == ["next", "seen"] && c.unreadMentionCount == 2 && !c.messages[0].unseenMention)
        c.result = ["count": 0]
        c.beforeReply = { c.place += 1 }
        await c.readReactions(.all, mentions: true)
        precondition(c.unreadMentionCount == 2)
        c.beforeReply = nil
        await c.readReactions(.all, mentions: true)
        precondition(c.unreadMentionCount == 0 && c.unreadReactionCount == 5)
    }
}
''')
        with tempfile.TemporaryDirectory() as temporary:
            Path(temporary, 'check.swift').write_text(program)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', 'check.swift', '-o', 'check'],
                           cwd=temporary, check=True, timeout=120)
            subprocess.run(['./check'], cwd=temporary, check=True, timeout=20)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6')
    def test_expired_cursor_and_replay_policy(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        chats = (APP / 'TGChats.swift').read_text()
        program = (
            client[:client.index('/// One event from GET /events.')] +
            '\nenum Client {\n' +
            client[client.index('    static func canReplay('):client.index('    /// POST /api/<method>.')] +
            '}\nenum Results {\n' +
            chats[chats.index('    @MainActor static func page('):chats.index('/// A list operation is bound')] +
            r'''
@main struct Run {
    @MainActor static func main() async {
        for bound in [true, false] {
            for action in ["mentions", "telegram_panel", "poll_votes", "tone_change", "mini_app_session", "news_action"] {
                precondition(!Client.canReplay(action, accountBound: bound))
            }
            precondition(Client.canReplay("tone_library", accountBound: bound))
            precondition(Client.canReplay("global_page", accountBound: bound))
        }
        precondition(!Client.canReplay("send", accountBound: true))
        var sent: [String] = []
        let refreshed = await Results.page("expired") { token in
            sent.append(token)
            if !token.isEmpty { throw TGClientError.core("Invalid search cursor.") }
            return ["messages": [], "next": "replacement"]
        }
        precondition(sent == ["expired", ""] && refreshed.replace && refreshed.response?["next"]?.string == "replacement")
        sent.removeAll()
        let offline = await Results.page("keep") { token in
            sent.append(token)
            throw URLError(.notConnectedToInternet)
        }
        precondition(sent == ["keep"] && !offline.replace && offline.response == nil)
        sent.removeAll()
        let first = await Results.page("") { token in
            sent.append(token)
            throw TGClientError.core("Invalid search cursor.")
        }
        precondition(sent == [""] && first.replace && first.response == nil)
        sent.removeAll()
        let normal = await Results.page("opaque") { token in
            sent.append(token)
            return ["next": "new"]
        }
        precondition(!normal.replace && sent == ["opaque"])
        sent.removeAll()
        let retry = await Results.page("old") { token in
            sent.append(token)
            throw TGClientError.core("Invalid search cursor.")
        }
        precondition(sent == ["old", ""] && retry.replace && retry.response == nil)
    }
}
''')
        with tempfile.TemporaryDirectory() as temporary:
            Path(temporary, 'check.swift').write_text(program)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', 'check.swift', '-o', 'check'],
                           cwd=temporary, check=True, timeout=120)
            subprocess.run(['./check'], cwd=temporary, check=True, timeout=20)
