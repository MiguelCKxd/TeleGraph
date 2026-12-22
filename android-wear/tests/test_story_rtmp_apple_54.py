"""Recover a live external encoder without opening hardware or creating another story."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


def snippet(file, start, end):
    source = (APP / (file + '.swift')).read_text(encoding='utf-8')
    return source[source.index(start):source.index(end, source.index(start))]


class ExternalLiveStory(unittest.TestCase):
    def test_return_to_controls_is_independent_of_camera_and_publication(self):
        live = (APP / 'TGStoryLive.swift').read_text(encoding='utf-8')
        self.assertIn('.onChange(of: post.activeRTMP, initial: true) { resumeExternal() }', live)
        self.assertIn('if external && active == nil && post.activeRTMP == nil', live)
        self.assertIn('Button(store.t("Close")) { closePanel() }', live)
        resume = snippet('TGStoryLive', 'private func resumeExternal()', 'private func clearKey()')
        self.assertNotIn('send(', resume)
        self.assertNotIn('requestAccess', resume)
        camera = (APP / 'TGStoryCamera.swift').read_text(encoding='utf-8')
        self.assertIn('if leaveAfterLive { close() } else { configure() }', camera)
        self.assertIn('guard current, !live, !leaveAfterLive', camera)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Swift and Combine required')
    def test_optional_token_identity_switch_quota_and_stop(self):
        program = 'import Combine\nimport Foundation\n' + snippet(
            '../TGClient', 'public enum JSONValue:', 'public enum TGClientError') + '''
@MainActor final class TGClient {
    var reply: JSONValue = [:]
    var actions: [String] = []
    var pending: (() -> Void)?
    func bound(to owner: String) -> TGClient { precondition(owner == "qa"); return self }
    func storyOptions(account: JSONValue, peer: JSONValue) async throws -> JSONValue {
        precondition(account.string == "qa")
        await Task.yield()
        pending?()
        return reply
    }
    func storyLive(account: JSONValue, action: JSONValue, options: JSONValue, token: JSONValue?) async throws -> JSONValue {
        precondition(account.string == "qa" && token?.string == "test-token")
        precondition(action.string == "status" || action.string == "stop")
        actions.append(action.string!)
        return ["viewers":12, "stars":5, "messages_enabled":true]
    }
}
@MainActor final class TGStore {
    var account: String? = "qa"
    var revision = 1, locked = false
    let client = TGClient()
    func t(_ k: String) -> String { k }
    func failureText(_ err: Error, or: String = "") -> String? { "failure" }
}
''' + snippet('TGStoryCreator', '/// The privacy form', '@available(iOS 17.0, *)\nstruct TGStoryAudience') + '''
struct TGStoryComment { init?(_ raw: JSONValue) { return nil } }
@MainActor final class Panel {
    let store: TGStore
    let post: TGStoryPostOptions
    init(_ store: TGStore) {
        self.store = store
        post = TGStoryPostOptions(store: store, live: true)
    }
    var active: String?, groupToken: String?
    var calls: Panel { self }
    var group: (token: String, transmitting: Bool)? { nil }
    func receiveGroup(_ value: JSONValue?) { fatalError("must not touch unrelated call") }
    var key = "temporary", address = "temporary", copied = "temporary", error = "", price = ""
    var viewers: Int64 = 0
    var external = false, reveal = true, refreshing = false, pending = false, receivedStatus = false
    var editing = false, enabled = false, pollFailed = false, closed = false, leftCamera = false
    var comments: [TGStoryComment] = []
    func dismiss() { closed = true }
    func closeCamera() { leftCamera = true }
''' + snippet('TGStoryLive', 'private func resumeExternal()', 'private func fetchEndpoint(') + snippet(
            'TGStoryLive', 'private func stopStream()', 'private func save()') + '''
    func open() async {
        await post.load()
        resumeExternal()
    }
    func close() { closePanel() }
    func status() async { if let active { await refresh(token: active) } }
    func stop() async throws { try await stopStream() }
}
@main struct Tests {
    @MainActor static func main() async throws {
        let store = TGStore(), client = store.client
        client.reply = ["allowed":true, "live":true, "targets":[["peer":0]]]
        let previous = Panel(store)
        await previous.open()
        precondition(previous.active == nil && previous.post.ready)
        for token: JSONValue in [.null, false, 1, " ", ""] {
            client.reply = ["active_rtmp":token, "allowed":false,"remaining":0, "live":true, "targets":[["peer":0]]]
            let invalid = Panel(store)
            await invalid.open()
            precondition(invalid.active == nil && !invalid.post.ready)
        }
        client.reply = ["active_rtmp":"test-token", "active_rtmp_peer":-1001, "remaining":0, "allowed":false,
                        "live":false, "rtmp":true, "targets":[["peer":0],["peer":-1001,"name":"Channel"]]]
        let photo = TGStoryPostOptions(store: store)
        await photo.load()
        precondition(photo.activeRTMP == nil && !photo.ready)
        let first = Panel(store)
        await first.open()
        precondition(first.active == "test-token" && first.external && first.post.liveOwner == "Channel")
        precondition(!first.post.ready && first.post.error == nil && first.post.options["active_rtmp"] == nil)
        precondition(first.key.isEmpty && first.address.isEmpty && !first.reveal && client.actions.isEmpty)
        await first.status()
        precondition(first.receivedStatus && first.viewers == 12 && first.price == "5")
        first.close()
        precondition(first.leftCamera && first.closed && client.actions == ["status"])
        store.locked = true
        precondition(first.post.activeRTMP == nil)
        store.locked = false
        store.revision += 1
        precondition(first.post.activeRTMP == nil)
        let switched = Panel(store)
        client.pending = { store.account = "other" }
        await switched.open()
        precondition(switched.active == nil)
        store.account = "qa"
        client.pending = nil
        let restored = Panel(store)
        await restored.open()
        await restored.status()
        try await restored.stop()
        precondition(restored.closed && restored.leftCamera)
        precondition(client.actions == ["status", "status", "stop"])
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'RTMP.swift'
            binary = Path(work) / 'test'
            source.write_text(program, encoding='utf-8')
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', source, '-o', binary],
                           check=True, timeout=90)
            subprocess.run([binary], check=True, timeout=10)
