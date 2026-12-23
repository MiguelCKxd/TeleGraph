"""Swift window model, resize geometry and persistence with controlled completion order."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

IOS = Path(__file__).resolve().parents[1] / "native/ios"


def part(src, start, end):
    return src[src.index(start):src.index(end, src.index(start))]


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Swift 6 with SwiftUI")
class Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (IOS / 'App/TGWindows.swift').read_text()
        views = (IOS / 'App/TGWindowsViews.swift').read_text()
        chat = (IOS / 'App/TGConversation.swift').read_text()
        client = (IOS / 'TGClient.swift').read_text()
        program = 'import SwiftUI\n' + client[:client.index('public enum TGClientError')]
        program += part(source, 'struct TGWindowFrame:', "/// A composer's server") + """
struct TGChat {
    var id: Int64 = 7, name = "Test", forum = false
    init() {}
    init?(_ data: JSONValue) { return nil }
}
struct TGMessage {
    let id: Int64
    var topicID: Int64?, body: String, out: Bool, read: Bool
    init?(_ data: JSONValue?) {
        guard let id = data?["id"]?.int else { return nil }
        self.id = id
        body = data?["text"]?.string ?? "initial"
        out = data?["out"]?.bool ?? false
        read = false
    }
    static func list(_ data: JSONValue?) -> [TGMessage] { data?.array?.compactMap { TGMessage($0) } ?? [] }
}
enum TGConversation {
""" + chat[chat.index('    private static func ordered(_ page: [TGMessage]'):] + """
struct TGWindowDraft: Equatable {
    var reply: Int64?
    init(_ raw: JSONValue? = nil) {}
}
struct TGForumTopic { var id: Int64 }
struct TGEvent { let type: String; var account: String? = "A"; var data: JSONValue }
@MainActor class TGStore {
    enum Stage { case ready }
    var stage = Stage.ready, locked = false, client = TGClient()
    var account: String? = "A", toast: String?
    func t(_ k: String) -> String { k }
    func failureText(_ err: Error) -> String? { "error" }
}
@MainActor class TGClient {
    var windowAccount: String?
    var pending: CheckedContinuation<JSONValue, Never>?
    var barrier: CheckedContinuation<Void, Never>?
    var widths: [Int] = []
    func bound(to owner: String) -> TGClient { self }
    func appearance(values: [String:JSONValue], account: JSONValue) async throws -> JSONValue {
        let w = Int(values["side_width"]!.int!)
        if w == 300 { await withCheckedContinuation { barrier = $0 } }
        widths.append(w)
        return true
    }
    func open(peer: JSONValue, read: JSONValue, window: Bool, account: JSONValue) async throws -> JSONValue {
        await withCheckedContinuation { pending = $0 }
    }
    func windowOpen(peer: JSONValue, account: JSONValue, read: JSONValue) async throws -> JSONValue {
        try await open(peer:peer,read:read,window:false,account:account)
    }
}
""" + part(source, '@MainActor\nfinal class TGWindowChat:', '    var canWrite:') + """
    func choose(_ topic: TGForumTopic, refreshing: Bool) async {}
    func allTopics(refreshing: Bool = false) async {}
    func reply(to message: Int64?) {}
""" + part(source, '    private var peer: JSONValue', '    /// [refreshing]') + part(
            source, '    private func updateDraftProtection', '    func close(force:') + """
}
@MainActor final class WidthWriter {
    let store = TGStore()
    var sideWidth: Double = 0
""" + part(source, '    private var persistence:', '    private var retiring:') + part(
            source, '    func saveSide(width', '    func follow(_ appearance') + """
}
@MainActor struct Preview {
    var model: TGWindowChat
    var bounds: CGSize
    var move = CGSize.zero, resize: CGSize
    var result: TGWindowFrame { frame }
""" + part(views, '    private var frame: TGWindowFrame {', '    var body: some View') + """
}
@main struct Run {
    @MainActor static func main() async {
        let bounds = CGSize(width: 800, height: 640)
        var frame = TGWindowFrame(index: 0, size: bounds)
        frame.x = 300; frame.y = 120; frame.width = 400; frame.height = 300
        let delta = CGSize(width: 200, height: 300)
        let model = TGWindowChat(store: TGStore(), account:"A", chat:TGChat(),frame:frame)
        let f = Preview(model: model,bounds:bounds,resize:delta).result
        print("resize",Int(f.x),Int(f.y),Int(f.width),Int(f.height))
        for w in [1,100,230,320,375,559,760,834,1024,1366] {
            for h in [44,150,200,375,1024] {
                let b = CGSize(width:w,height:h)
                for d in [-2000,0,500,2000] {
                    let p = Preview(model:model,bounds:b,resize:CGSize(width:d,height:d)).result
                    precondition(p.x >= 0 && p.y >= 0 && p.x+p.width <= b.width && p.y+p.height <= b.height)
                }
            }
        }
        let writer = WidthWriter(), api = writer.store.client
        writer.saveSide(width:300)
        while api.barrier == nil { await Task.yield() }
        writer.saveSide(width:480)
        for _ in 0..<20 { await Task.yield() }
        api.barrier?.resume()
        while api.widths.count < 2 { await Task.yield() }
        print("widths",api.widths)
        for system in [false,true] {
            for scenario in ["delta","history","failure"] {
                let s = TGStore()
                let m = TGWindowChat(store:s, account:"A", chat:TGChat(),frame:frame, system:system)
                let load = Task { await m.open(read:false) }
                while s.client.pending == nil { await Task.yield() }
                m.receive(.init(type:"message",account:"B",data:["peer":7,"message":["id":99]]))
                m.receive(.init(type:"message",data:["peer":7,"message":["id":4]]))
                m.receive(.init(type:"edit",data:["peer":7,"message":["id":1,"text":"edited"]]))
                m.receive(.init(type:"delete",data:["peer":7,"ids":[2]]))
                m.receive(.init(type:"read",data:["peer":7,"max_id":3]))
                if scenario == "history" { m.receive(.init(type:"history",data:["peer":7,"messages":[["id":6]]])) }
                if scenario == "failure" { m.receive(.init(type:"history_error",data:["peer":7,"error":"retry"])) }
                s.client.pending?.resume(returning:["messages":[["id":1],["id":2],["id":3,"out":true]],"draft":["text":""]])
                await load.value
                print(scenario + String(system), m.messages.map{$0.id},m.messages.first?.body ?? "-",
                      m.messages.contains{$0.read},m.failure ?? "ok")
                if scenario == "failure" {
                    m.receive(.init(type:"history",data:["peer":7,"messages":[["id":6]]]))
                    print("recovered" + String(system), m.failure ?? "ok")
                }
            }
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as work:
            Path(work, 'Test.swift').write_text(program)
            subprocess.run(['swiftc','-swift-version','6','-parse-as-library','Test.swift','-o','test'],
                           cwd=work, check=True, timeout=60)
            result = subprocess.check_output(['./test'], cwd=work, text=True, timeout=10)
        cls.result = dict(line.partition(' ')[::2] for line in result.splitlines())

    def test_drag_does_not_move_origin(self):
        self.assertEqual(self.result['resize'], '300 120 500 520')

    def test_persistence_order(self):
        self.assertEqual(self.result['widths'], '[300, 480]')

    def test_delta_survives_without_dropping_cache(self):
        for kind in ('false', 'true'):
            with self.subTest(system=kind):
                self.assertEqual(self.result['delta'+kind], '[1, 3, 4] edited true ok')

    def test_history_wins(self):
        for kind in ('false', 'true'):
            self.assertEqual(self.result['history'+kind], '[6] initial false ok')

    def test_history_failure_keeps_retry(self):
        for kind in ('false', 'true'):
            self.assertTrue(self.result['failure'+kind].endswith(' retry'))
            self.assertEqual(self.result['recovered'+kind], 'ok')
