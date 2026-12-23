"""The native chat API must remain usable while the event stream and slow calls are busy."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest


IOS = Path(__file__).resolve().parents[1] / 'native/ios'


@unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6 and Foundation')
class NativeTransport(unittest.TestCase):
    def test_saved_list_advances_if_ready_precedes_the_first_subscription(self):
        source = (IOS/'App/TGStore.swift').read_text()
        start = source.index('    private var loadingCheck:')
        code = source[start:source.index('    private func resync(', start)]
        self.assertIn('verifyLoadingStage()', source[source.index('    private func adopt('):source.index('    private func receive(')])
        self.assertIn('loadingCheck?.cancel()', source[source.index('    public func stop()'):source.index('    public func synchronize(')])
        probe = r'''
import Foundation
@MainActor final class Store {
    enum Stage: String { case loading, ready, error }
    final class Client {
        var asked = 0
        @MainActor func state() async throws -> JSONValue {
            asked += 1
            // The first snapshot still says loading. The only ready event
            // was lost before the SSE subscription accepted callbacks.
            if asked == 1 { return ["stage": "loading", "account": "qa", "cached_chats": true] }
            return ["stage": "ready", "account": "qa"]
        }
    }
    var events: Bool? = true
    var stage: Stage = .loading
    var locked = false, cachedStart = true
    var account: String? = "qa"
    var revision = 1, applied = 0
    let client = Client()
    func check() { verifyLoadingStage() }
    func receive(_ event: TGEvent) async {
        precondition(event.type == "stage" && event.account == account)
        stage = Stage(rawValue: event.data["stage"]!.string!)!
        applied += 1
        revision += 1
        verifyLoadingStage()
    }
''' + code + r'''
}
@main struct Probe {
    @MainActor static func main() async throws {
        let saved = Store(), locked = Store(), stopped = Store(), fast = Store()
        for item in [saved, locked, stopped, fast] {
            item.check()
            item.check()
        }
        locked.locked = true
        stopped.events = nil
        fast.stage = .ready
        for item in [locked, stopped, fast] { item.check() }
        for _ in 0..<120 where saved.stage == .loading {
            try await Task.sleep(nanoseconds: 50_000_000)
        }
        precondition(saved.stage == .ready && saved.applied == 1 && saved.client.asked == 2)
        for item in [locked, stopped, fast] { precondition(item.client.asked == 0) }
    }
}
'''
        with tempfile.TemporaryDirectory() as temp:
            program, binary = Path(temp, 'probe.swift'), Path(temp, 'probe')
            program.write_text(probe)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', IOS/'TGClient.swift',
                            IOS/'Generated/TGAPI.swift', program, '-o', binary], check=True)
            subprocess.run([binary], timeout=10, check=True)

    def test_history_separators_and_chat_calls_with_eight_busy_connections(self):
        slow = threading.Barrier(9, timeout=10)
        finish = threading.Event()
        observed = []
        text = 'Hola\u0085qué\u2028tal\u2029🥝'

        class Fixture(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path != '/events' or self.headers.get('X-TG-Token') != 'fixture':
                    return self.send_error(404)
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()
                slow.wait()
                record = {'type': 'history', 'account': 'qa',
                          'data': {'peer': 34, 'messages': [{'id': 1, 'text': text}, {'id': 2, 'text': 'fin'}]}}
                event = json.dumps(record, ensure_ascii=False).encode()
                self.wfile.write(b': ping\n\ndata: ' + event + b'\n\ndata: {"type":"end","data":null}\r\n\r\n')
                self.wfile.flush()
                finish.wait(10)

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if self.path == '/api/slow':
                    slow.wait()
                    finish.wait(10)
                else:
                    observed.append((self.path, request.get('peer'), self.headers.get('X-TG-Window-Account'),
                                     self.headers.get('X-TG-Token')))
                payload = json.dumps({'ok': True, 'result': not finish.is_set()}).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                if self.path == '/api/forum_open':
                    finish.set()

        class Server(ThreadingHTTPServer):
            request_queue_size = 16

        with tempfile.TemporaryDirectory() as temp:
            program = Path(temp, 'probe.swift')
            program.write_text(r'''
import Foundation
@main struct Probe {
    static func main() async throws {
        let client = TGClient(port: Int(CommandLine.arguments[1])!, token: "fixture")
        let window = client.bound(to: "qa")
        for bound in [true, false] {
            for operation in ["open", "close", "forum_open"] {
                precondition(!TGClient.canReplay(operation, accountBound: bound))
            }
        }
        precondition(TGClient.conversationTimeout("open", window: false) == 10)
        precondition(TGClient.conversationTimeout("close", window: false) == 10)
        precondition(TGClient.conversationTimeout("close", window: true) == 10)
        precondition(TGClient.conversationTimeout("open", window: true) == 35)
        precondition(TGClient.conversationTimeout("forum_open", window: false) == 35)
        let stream = client.events()
        let slow = (0..<8).map { _ in Task { try await client.call("slow", [:]) } }
        var iterator = stream.makeAsyncIterator()
        let history = await iterator.next()
        precondition(history?.type == "history" && history?.account == "qa")
        let page = history?.data["messages"]?.array
        precondition(page?.count == 2 && page?.first?["text"]?.string == "Hola\u{85}qué\u{2028}tal\u{2029}🥝")
        let end = await iterator.next()
        precondition(end?.type == "end")
        for method in ["state", "native_look", "strings", "chats", "archived_unread",
                       "news_kept", "news_settings", "news_page"] {
            let answer = try await client.call(method, [:])
            precondition(answer.bool == true)
        }
        let tabs = try await window.folders(refresh: false, account: "qa")
        let cached = try await window.historyCached(account: "qa", peer: 34)
        precondition(tabs.bool == true && cached.bool == true)
        let opened = try await client.open(peer: 34)
        let closed = try await client.close(peer: 34)
        let forum = try await window.forumOpen(peer: 44, topicId: 3)
        precondition(opened.bool == true && closed.bool == true && forum.bool == true)
        for task in slow { _ = try await task.value }
    }
}
''')
            binary = Path(temp, 'probe')
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', IOS/'TGClient.swift',
                            IOS/'Generated/TGAPI.swift', program, '-o', binary], check=True)
            with Server(('127.0.0.1', 0), Fixture) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    subprocess.run([binary, str(server.server_port)], timeout=20, check=True)
                finally:
                    finish.set()
                    server.shutdown()
                    thread.join()
        expected = [('/api/' + meth, None, None, 'fixture') for meth in (
            'state', 'native_look', 'strings', 'chats', 'archived_unread', 'news_kept', 'news_settings', 'news_page')]
        self.assertEqual(observed, expected + [
            ('/api/folders', None, 'qa', 'fixture'), ('/api/history_cached', 34, 'qa', 'fixture'),
            ('/api/open', 34, None, 'fixture'), ('/api/close', 34, None, 'fixture'),
            ('/api/forum_open', 44, 'qa', 'fixture')])
