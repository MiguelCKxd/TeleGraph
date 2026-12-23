"""Run watchOS methods on macOS against deterministic late responses and synthetic caches."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

SOURCE = Path(__file__).resolve().parents[1] / 'watch/TGASCIIWatch'


def section(src, start, end):
    return src[src.index(start):src.index(end, src.index(start))]


@skipUnless(shutil.which('swiftc'), 'Swift required')
class WatchSwift(TestCase):
    def test_order_and_limits(self):
        self.maxDiff = None
        phone = (SOURCE / 'Phone.swift').read_text()
        engine = (SOURCE / 'Engine.swift').read_text()
        views = (SOURCE / 'Views.swift').read_text()
        stories = (SOURCE / 'WatchStoriesView.swift').read_text()
        portrait = section(
            views[views.index('    private func senderAvatar('):], '        .task(id:', '\n        }\n    }')
        portrait = portrait.split('\n', 1)[1]
        code = r'''
import Foundation
enum WatchLanguage { static let current = "en" }
func L(_ es: String, _ en: String) -> String { en }
final class Defaults {
    var values: [String:Bool] = [:]
    func bool(forKey key: String) -> Bool { values[key] ?? false }
    func set(_ value: Bool, forKey key: String) { values[key] = value }
}
let defaults = Defaults()
''' + section(phone, 'struct WatchBadges', '/// Requests to the iPhone app:').replace(
            'FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]',
            'URL(fileURLWithPath: FileManager.default.currentDirectoryPath)') + r'''
@MainActor final class Phone {
    static let shared = Phone()
    static let available = true
    var deferred: CheckedContinuation<String, Never>?
    func request<T: Decodable>(_ body: [String:Any], as type: T.Type) async throws -> T {
        if body["op"] as? String == "lock" { throw PhoneError.locked("locked") }
        if body["op"] as? String == "status" { throw CancellationError() }
        let answer = await withCheckedContinuation { deferred = $0 }
        return try JSONDecoder().decode(type, from: Data(answer.utf8))
    }
    func ready() async { while deferred == nil { await Task.yield() } }
    func complete(_ text: String) { deferred?.resume(returning: text); deferred = nil }
}
typealias Local = Phone
''' + engine[engine.index('struct LocalStatus:'):].replace('@Published ', '').replace(
            ': ObservableObject', '').replace('UserDefaults.standard', 'defaults') + r'''
func rows(_ low: Int, _ high: Int) -> [MessageItem] {
    (low...high).map { MessageItem(id: Int64($0), sender: "test", text: String(repeating: "a", count: 4096),
                                   time: "", out: false, translatable: true, sender_id: Int64($0)) }
}
''' + (section(views, 'private enum WatchHistory', 'private struct PortraitRequest')
       if 'private enum WatchHistory' in views else '') + section(views, 'private extension MessageItem',
       'private struct TranslationScope') + r'''
enum Phase { case active }
typealias UIImage = Int
extension Int { init?(data: Data) { self = data.count } }
func watchThumbnail(_ data: Data, pixels: Int) -> Int? { data.count }
@MainActor final class Room {
    let chat = ChatItem(id: 8, name: "test", unread: 0, preview: "", kind: "group", account: "a")
    var topic: WatchTopic?
    var pending = [MessageItem]()
    var messages = [MessageItem]()
    var loadingOlder = false, noOlder = false, returning = false, loaded = false, readingEarlier = false
    var isSecret = false, atBottom = true, own = false
    var recent = [MessageItem]()
    var portraits: [Int64:Int] = [:]
    var selectedMessage: MessageItem?
    var problem: String?
    var translations: [String:String] = [:]
    var generation = 0
    var engine: Room { self }
    let scenePhase = Phase.active
    var phone: Room { self }
    var reachable = true
    var requestedPortraits = Set<Int64>()
    var attempts = 0

    func request(_ body: [String:Any], as type: SenderPortrait.Type) async throws -> SenderPortrait {
        attempts += 1
        if attempts == 1 { throw CancellationError() }
        return SenderPortrait(image: Data([1]))
    }
    func avatar(_ uid: Int64) async {
''' + portrait + r'''
    }
    var cursor: Int64?
    var suspended = false
    var waiting: CheckedContinuation<Void, Never>?
    func request(_ body: [String:Any], as type: [MessageItem].Type) async throws -> [MessageItem] {
        cursor = body["before"] as? Int64
        let result = pending
        if suspended { await withCheckedContinuation { waiting = $0 } }
        return result
    }
''' + section(views, '    private func replaceRows(' if 'private func replaceRows(' in views else
              '    func load(quiet:', '    private func requestTranslation(') + r'''
}
''' + section(stories, 'struct StoryEntry:', 'private struct StoryList:') + section(
            stories, 'private struct StoryReaction:', 'struct WatchStoriesView:') + r'''
@MainActor private final class Viewer {
    let engine = Phone.shared
    var account: String? = "a"
    var visit = UUID(), replying = false, reacting = false
    var notice: String?
    var reply = "same"
    var groups = [StoryGroup(peer: 88, name: "test", own: false, kind: "user", unread: true, read_max: 0,
        stories: [1,2].map { StoryEntry(id: $0, kind: "photo", caption: "", date: nil, reaction: nil, views: 0) })]
    var groupIndex = 0, storyIndex = 0
''' + section(stories, '    private var current:', '    var body: some View') + stories[
            stories.index('    private func react('):].rstrip()[:-1] + r'''
    func exercise() async -> Bool {
        let task = Task { await sendReply() }
        await engine.ready()
        visit = UUID(); storyIndex = 1; reply = "same"; notice = nil
        engine.complete(#"{"ok":true}"#)
        await task.value
        while replying { await Task.yield() }
        return reply == "same" && notice == nil
    }
}
@main struct Main {
    @MainActor static func main() async throws {
        let session = Phone.shared
        let engine = Engine.shared
        let slow = Task { try? await engine.request(["op":"late"], as: [Int].self) }
        await session.ready()
        _ = try? await engine.request(["op":"lock"], as: [Int].self)
        session.complete("[1]")
        let late = await slow.value
        print("lock", late == nil, engine.accountChanges)
        let switched = Task { try? await engine.request(["op":"late"], as: [Int].self) }
        await session.ready()
        engine.setOwnConnection(true)
        engine.setOwnConnection(false)
        session.complete("[1]")
        let stale = await switched.value
        print("switch", stale == nil)
        let chat = Room()
        chat.messages = rows(1001,1025)
        for i in 1...40 {
            chat.pending = rows(1001-25*i, 1025-25*i)
            await chat.loadOlder()
        }
        print("older", chat.messages.count, chat.messages.first!.id, chat.messages.last!.id)
        chat.pending = rows(1001,1025)
        await chat.load(quiet:true)
        print("anchor", chat.messages.first!.id, chat.messages.last!.id)
        let latePage = Room()
        latePage.messages = rows(101,125)
        latePage.pending = rows(76,100)
        latePage.suspended = true
        let page = Task { await latePage.loadOlder() }
        while latePage.waiting == nil { await Task.yield() }
        latePage.suspended = false
        latePage.pending = []
        await latePage.load()
        latePage.waiting?.resume()
        await page.value
        print("cleared", latePage.messages.count)
        let repeated = Room()
        repeated.messages = rows(10,12)
        repeated.pending = rows(7,9) + rows(9,10) + rows(14,14)
        await repeated.loadOlder()
        print("overlap", repeated.messages.map { String($0.id) }.joined(separator:","))
        let live = Room()
        for i in 1...200 {
            live.pending = rows(i, i+24)
            await live.load(quiet:true)
        }
        print("live", live.messages.count, live.messages.last!.id)
        print("cache", WatchCache.messages(live.chat, own:false)?.count ?? 0)
        let ro = Room()
        ro.topic = WatchTopic(id: 7,title:"t", unread_count:0, closed:true,can_send:false)
        ro.messages = rows(30,40); ro.pending = rows(5,29)
        await ro.loadOlder()
        print("topic", ro.messages.first!.id)
        let disconnected = Room()
        disconnected.messages = rows(1,25)
        disconnected.atBottom = false
        disconnected.pending = rows(200,224)
        await disconnected.load(quiet:true)
        print("reconnected", disconnected.messages.first!.id, disconnected.readingEarlier)
        let avatar = Room()
        avatar.messages = rows(1,1)
        await avatar.avatar(1)
        await avatar.avatar(1)
        await avatar.avatar(1)
        print("portrait", avatar.attempts, avatar.portraits.count)
        print("story", await Viewer().exercise())
    }
}
'''
        if 'private func sendReply() async' not in stories:
            code = code.replace('Task { await sendReply() }', 'Task { sendReply() }')
        with TemporaryDirectory() as work:
            source, executable = Path(work) / 'order.swift', Path(work) / 'order'
            source.write_text(code)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '5', source, '-o', executable],
                           check=True, timeout=90)
            report = subprocess.check_output([executable], cwd=work, text=True, timeout=30)
        self.assertEqual(report.splitlines(), [
            'lock true 1', 'switch true', 'older 150 1 150', 'anchor 1 150', 'cleared 0',
            'overlap 7,8,9,10,11,12', 'live 150 224', 'cache 25', 'topic 5', 'reconnected 1 true', 'portrait 2 1', 'story true'])
