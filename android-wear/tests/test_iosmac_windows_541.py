"""Swift 6 on macOS, with generated method signatures, no UIKit or transport."""
import ast
import asyncio
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

IOS = Path(__file__).resolve().parents[1] / "native/ios"


def block(s, left, right):
    start = s.index(left)
    return s[start:s.index(right, start)]


def program():
    windows = (IOS / 'App/TGWindows.swift').read_text()
    views = (IOS / 'App/TGWindowsViews.swift').read_text()
    conversation = (IOS / 'App/TGConversation.swift').read_text()
    client = (IOS / 'TGClient.swift').read_text()
    methods = (IOS / 'Generated/TGAPI.swift').read_text().replace('`open`', 'open').splitlines()
    signatures = {
        'draft': 'writes.append(text.string!); onDraft?(); return true',
        'windowSend': 'return try await sending()',
        'windowOpen': 'return try await opening()',
        'open': 'return try await opening()',
        'close': 'closed = account?.string; return true', 'windowClose': 'return true',
        'forumOpen': 'return try await opening()', 'forumTopics': 'return [:]',
        'send': 'fatalError()', 'sendFiles': 'fatalError()', 'mentions': 'fatalError()',
    }
    api = '\n'.join(next(line for line in methods if line.startswith('    func ' + name + '(')) + body + '}'
                    for name, body in signatures.items())
    # Exercise the live drag and the release using the same translation.
    drag = block(views, '    private var frame: TGWindowFrame', '    var body:')
    release = block(views, '    private var grip:', '/// Only the visible').split('.onEnded { value in')[1].split('}')[0]
    copy = block(views, '        .contextMenu {\n            if !msg.service', '    private var composer:')
    menu = block(copy, '            if !msg.service', '\n        }')
    thumb = block(views, 'TGCachedPicture(url: ', ') { image in').split('url: ', 1)[1]
    return (block(client, 'import Foundation', 'public enum TGClientError:') + '''
import Combine
import CoreGraphics
struct TGEvent { let type: String; let data: JSONValue; let account: String? }
struct TGChat {
    var id: Int64 = 7, name = "Test", mentions = 0, forum = false, protected = false
    init() {}
    init?(_ raw: JSONValue) { protected = raw["protected"]?.bool == true }
}
struct TGMessage {
    let id: Int64
    var read = false, out = true, protected = false, body = "sample"
    var editedAt: Double?, topicID: Int64?
    init?(_ raw: JSONValue?) {
        guard let id = raw?["id"]?.int else { return nil }
        self.id = id
        body = raw?["body"]?.string ?? "sample"
        protected = raw?["protected"]?.bool ?? false
        editedAt = raw?["edited"]?.double
        topicID = raw?["topic"]?.int
    }
    var service = false
    static func list(_ v: JSONValue?) -> [Self] { v?.array?.compactMap { Self($0) } ?? [] }
}
struct TGForumTopic {
    var mentions = 0, canSend = true
    var id: Int64 = 9
    init?(_ raw: JSONValue?) {}
    static func list(_ v: JSONValue?) -> [Self] { [] }
}
struct TGAttachment: Equatable {
    let key: String, captionMedia: Bool
    static func list(_ v: JSONValue?) -> [Self] { [] }
}
struct TGDraftFormat: Equatable {
    static func list(_ v: JSONValue?, text: String) -> [Self] { [] }
    static func spans(_ x: [Self], in text: String) -> JSONValue { [] }
    static func follow(_ x: [Self], text: String) -> [Self] { x }
    static func follow(_ x: [Self], from: String, to: String) -> [Self] { x }
}
typealias TGDraftEmoji = TGDraftFormat
@MainActor final class TGClient {
    var writes: [String] = []
    var closed: String?
    var opening: () async throws -> JSONValue = { ["draft":["text":""]] }
    var onDraft: (() -> Void)?
    var sending: () async throws -> JSONValue = { [:] }
    func bound(to owner: String) -> TGClient { self }
    let base = URL(string: "https://example.invalid")!
    let token = "fixture"
    let windowAccount: String? = "A"
''' + block(client, '    public func resource(', '    /// POST /upload') + api + '''
}
@MainActor final class TGStore {
    enum Stage { case ready }
    var account: String? = "A", locked = false, stage = Stage.ready
    let client = TGClient()
    func t(_ s: String) -> String { s }
    func failureText(_ err: Error) -> String? { "failure" }
}
@MainActor enum TGConversation {
''' + block(conversation, '    private static func ordered(_ page:', '\n}\n') + '''
}
''' + block(windows, 'struct TGWindowFrame:', 'final class TGWindows:').rsplit('@available', 1)[0] + '''
@MainActor final class Panel {
    let model: TGWindowChat
    init(_ model: TGWindowChat) { self.model = model }
    var store: TGStore { model.store }
    var bounds = CGSize(width: 800, height: 600)
    var move = CGSize.zero, resize = CGSize.zero
    var windows: Panel { self }
    var preview: TGWindowFrame { frame }
    var translation: CGSize { resize }
    func change(_ item: TGWindowChat, _ next: TGWindowFrame) { item.frame = next }
    func release() {
        let value = self
''' + release + '''
    }
''' + drag + '''
    var buttons: [String: () -> Void] = [:]
    var copied: String?
    func Button(_ key: String, action: @escaping () -> Void) { buttons[key] = action }
    func tgCopy(_ store: TGStore, _ text: String) { copied = text }
    func menu(_ msg: TGMessage, outsidePage: Bool = false) {
        let model = self.model, store = self.store, tgCopy = self.tgCopy
        buttons = [:]
''' + menu + '''
    }
    func thumbnail(_ msg: TGMessage) -> URL { ''' + thumb + ''' }
}
''' + r"""
@main struct Run {
    @MainActor static func main() async {
        func row(_ n: Int64) -> JSONValue { ["id": .number(Double(n))] }
        let page: JSONValue = ["messages":[row(1),row(2),row(3)],"draft":["text":""]]
        for system in [false, true] {
            let store = TGStore(), api = store.client
            let model = TGWindowChat(store: store, account: "A", chat: TGChat(),
                frame: TGWindowFrame(index: 0, size: CGSize(width: 800, height: 600)), system: system)
            func event(_ type: String, _ details: JSONValue, _ owner: String = "A") {
                var data = details.object!
                data["peer"] = 7
                model.receive(TGEvent(type: type, data: .object(data), account: owner))
            }
            api.opening = { ["draft":["text":""],"can_send":false,"send_restriction":"readonly"] }
            await model.open(read: false)
            model.edit("denied")
            precondition(!model.canWrite && !model.canSend && model.text.isEmpty && model.sendBlocked == "readonly")
            event("header", ["can_send":true], "B")
            precondition(!model.canWrite)
            event("header", ["can_send":true])
            precondition(model.canWrite)
            api.opening = {
                event("header", ["can_send":false])
                return ["draft":["text":""],"can_send":true]
            }
            await model.open(read: false)
            precondition(!model.canWrite)
            event("header", ["can_send":true])
            var sent = 0
            api.sending = { sent += 1; return true }
            model.edit("kept")
            api.onDraft = { event("header", ["can_send":false]) }
            await model.send()
            precondition(sent == 0 && !model.canWrite && model.text == "kept")
            precondition(api.writes == ["kept"])
            api.onDraft = nil
            _ = await model.close(force: true)
        }
        for system in [false, true] {
            let store = TGStore(), api = store.client
            let model = TGWindowChat(store: store, account: "A", chat: TGChat(),
                frame: TGWindowFrame(index: 0, size: CGSize(width: 800, height: 600)), system: system)
            func event(_ type: String, _ details: JSONValue, _ owner: String = "A") {
                var data = details.object!
                data["peer"] = 7
                model.receive(TGEvent(type: type, data: .object(data), account: owner))
            }
            api.opening = {
                event("message", ["message":row(4)])
                event("edit", ["message":["id":1, "body":"latest"]])
                event("delete", ["ids":[2]])
                event("read", ["max_id":3])
                event("message", ["message":row(5)], "B")
                return page
            }
            await model.open(read: false)
            print("history", model.messages.map { String($0.id) }.joined(separator: ","),
                  model.messages.first?.body ?? "-", model.messages.first?.read == true)
            api.opening = {
                event("history", ["messages":[row(42)]])
                event("message", ["message":row(43)])
                return page
            }
            await model.open(read: false)
            print("full", model.messages.map(\.id))
            api.opening = { page }
            await model.open(read: false)
            let panel = Panel(model)
            let msg = TGMessage(row(1))!
            panel.menu(msg)
            panel.buttons["Copiar"]?()
            let normal = panel.copied == "sample"
            panel.copied = nil
            panel.menu(TGMessage(row(2))!)
            event("delete", ["ids":[2]])
            panel.buttons["Copiar"]?()
            let deleted = panel.copied != nil
            panel.menu(TGMessage(row(17))!, outsidePage: true)
            print("presence", deleted, panel.buttons["Copiar"] != nil)
            panel.copied = nil
            panel.menu(msg)
            event("edit", ["message":["id":1, "protected":true]])
            panel.buttons["Copiar"]?()
            let stale = panel.copied != nil
            panel.menu(model.messages.first!)
            let restricted = panel.buttons["Copiar"] != nil
            model.patch(["protected":true])
            panel.menu(TGMessage(row(3))!)
            print("copy", normal, stale, restricted, panel.buttons["Copiar"] != nil)
            api.opening = {
                model.patch(["id":7, "protected":true])
                return ["chat":["id":7, "protected":false], "messages":[row(1)], "draft":["text":""]]
            }
            await model.open(read: false)
            panel.menu(msg)
            print("protection", model.chat.protected, panel.buttons["Copiar"] != nil)
            let edited = TGMessage(["id":1, "edited":331])!
            print("media", panel.thumbnail(msg) != panel.thumbnail(edited),
                  panel.thumbnail(edited).absoluteString.contains("window_account=A"))
            var jumps = 0
            for width in [180, 230, 300, 540, 800, 1700] {
                for height in [140, 200, 300, 600, 900] {
                    panel.bounds = CGSize(width: width, height: height)
                    for dx in [-2000, -50, 0, 100, 2000] {
                        for dy in [-2000, -50, 0, 100, 2000] {
                            model.frame = TGWindowFrame(index: 0, size: panel.bounds,
                                record: ["x":220,"y":110,"w":300,"h":300])
                            panel.resize = CGSize(width: dx, height: dy)
                            let preview = panel.preview
                            panel.release()
                            if preview != model.frame { jumps += 1 }
                        }
                    }
                }
            }
            print("resize", jumps)
            model.edit("first")
            api.sending = {
                // api_send emits the empty record before the transport completes.
                event("draft", ["record":["text":""]])
                _ = await model.flush()
                return ["key":"ok"]
            }
            await model.send()
            print("writes", api.writes, model.text.isEmpty)
            model.edit("second")
            api.sending = { throw URLError(.notConnectedToInternet) }
            await model.send()
            print("failure", model.text == "second", !model.sending, model.failure != nil)
            api.sending = {
                event("draft", ["record":["text":""]])
                model.detach()
                return ["key":"ok"]
            }
            await model.send()
            await model.cleanup?.value
            print("close", api.writes)
            if system { print("owner", api.closed ?? "missing") }
        }
    }
}
""")


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires macOS Swift 6")
class MacWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'run.swift'
            runner.write_text(program())
            exe = runner.with_suffix('')
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', runner, '-o', exe],
                           check=True, timeout=60)
            cls.lines = subprocess.check_output([exe], text=True, timeout=10).splitlines()

    def test_close_rechecks_account_in_core(self):
        # The device can change accounts while a native window is retiring.
        # Run only the two real core methods with inert stores and no session.
        code = (IOS.parents[1] / "src/tg_ascii_mobile/core.py").read_text()
        core = next(node for node in ast.parse(code).body
                    if isinstance(node, ast.ClassDef) and node.name == 'Core')
        core.bases = []
        core.body = [node for node in core.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                     and node.name in ('api_close', 'check_active_account')]
        namespace = {}
        exec(compile(ast.Module(body=[core], type_ignores=[]), '<fixture>', 'exec'), namespace)
        state = namespace['Core']()
        state.account = 'B'
        state.window_peers = {7}
        state.window_revisions = {7: 55}
        state._pane_reads = {('window', 7): 55}
        state.window_discussions = {}
        state.trim_histories = lambda: None
        owner, = [line.split()[1] for line in self.lines if line.startswith("owner ")]
        with self.assertRaises(ValueError):
            asyncio.run(state.api_close(peer=7, window=True, account=None if owner == "missing" else owner))
        self.assertEqual(state.window_peers, {7})
        self.assertEqual(state.window_revisions, {7: 55})
        state.account = 'A'
        asyncio.run(state.api_close(peer=7, window=True, account=owner))
        self.assertFalse(state.window_peers)

    def test_windows(self):
        for expected in ['history 1,3,4 latest true', 'full [42, 43]', 'copy true false false false',
                         'presence false true', 'protection true false', 'media true true', 'resize 0', 'writes ["first"] true', 'failure true true true',
                         'close ["first", "second"]']:
            with self.subTest(expected):
                self.assertEqual(self.lines.count(expected), 2, self.lines)


if __name__ == '__main__':
    unittest.main()
