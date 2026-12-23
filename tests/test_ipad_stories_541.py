"""Actual story model and viewer decisions with synthetic, deliberately late completions."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

IOS = Path(__file__).resolve().parents[1] / "native/ios"


def block(source, left, right):
    start = source.index(left)
    return source[start:source.index(right, start)]


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Swift 6 with SwiftUI")
class StoryLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model = (IOS / "App/TGStories.swift").read_text()
        viewer = (IOS / "App/TGStoriesViews.swift").read_text()
        client = (IOS / "TGClient.swift").read_text()
        visibility = '    private var visible:' if '    private var visible:' in viewer else '    private var stopped:'
        program = "import SwiftUI\nimport Combine\n" + client[:client.index('public enum TGClientError')]
        program += block(model, "public struct TGStory:", "/// A sheet over the list")
        program += """
struct TGStorySheet {}
struct TGSettingQuestion {}
enum TGHaptics { static func error() {} }
@MainActor final class TGStore {
    let client = TGClient()
    var account: String? = "A", locked = false, toast: String?
    func t(_ k: String) -> String { k }
    func failureText(_ err: Error) -> String? { "offline" }
    var theme: TGStore { self }
    var spring: Animation? { nil }
}
@MainActor final class TGClient {
    var delay = false, fail = false, reads = 0
    var pending: CheckedContinuation<JSONValue, Never>?
    func stories(account: JSONValue, hidden: JSONValue) async throws -> JSONValue {
        if delay { return await withCheckedContinuation { pending = $0 } }
        return [["peer":7,"unread":true,"stories":[["id":3],["id":4]]]]
    }
    func storyRead(account: JSONValue, peer: JSONValue, id: JSONValue) async throws -> JSONValue {
        reads += 1
        if fail { throw URLError(.notConnectedToInternet) }
        return true
    }
}
""" + block(model, '@MainActor\nfinal class TGStories:', '    /// The groups by heading') + """
    var motion: Bool { false }
""" + block(model, '    var currentGroup:', '    /// An archived') + block(
            model, '    func open(_ index:', '    /// 5.1: the viewer closes') + block(
            model, '    func read(_ group:', '    private func locate') + """
}
@MainActor final class Viewer {
    let stories: TGStories
    init(_ stories: TGStories) { self.stories = stories }
    var store: TGStore { stories.store }
    var phase = ScenePhase.active, shown = true, leaving = false
    var paused = false, holding = false, typing = false, menu = false
    var reply = "", replying = false
    enum Axis { case none }
    var axis = Axis.none
    var isStopped: Bool { stopped }
    func submit() { send() }
""" + block(viewer, visibility, '    /// How far a drag down') + block(
            viewer, '    private func send() {\n        let text = reply', '    /// «[ Previous ]') + """
}
extension TGStories {
    func reply(_ text: String) async -> Bool { await Task.yield(); return true }
}
@main struct Run {
    @MainActor static func main() async {
        let store = TGStore(), api = store.client
        let stories = TGStories(store: store), ui = Viewer(stories)
        await stories.refresh()
        api.delay = true
        let pending = Task { await stories.refresh() }
        while api.pending == nil { await Task.yield() }
        stories.open(0)
        api.pending?.resume(returning: [["peer":99,"stories":[["id":5]]]])
        await pending.value
        print("peer",stories.currentGroup?.peer ?? -1)
        ui.phase = .background
        print("background", ui.isStopped)
        ui.phase = .inactive
        print("inactive", ui.isStopped)
        ui.phase = .active
        print("active", ui.isStopped)
        ui.reply = "old"
        ui.submit()
        ui.reply = "new"
        while ui.replying { await Task.yield() }
        print("reply", ui.reply)
        stories.close()
        api.delay = false
        await stories.refresh()
        let group = stories.groups![0], first = group.stories[0]
        stories.read(group, first)
        await Task.yield()
        print("closed", api.reads)
        stories.open(0)
        stories.read(group, group.stories[1])
        await Task.yield()
        print("adjacent", api.reads)
        let retry = TGStories(store: store)
        await retry.refresh()
        api.reads = 0
        api.fail = true
        retry.open(0)
        retry.read(group, first)
        while store.toast == nil { await Task.yield() }
        print("failure", retry.currentGroup?.readMax ?? -1)
        retry.close()
        retry.open(0)
        api.fail = false
        retry.read(group, first)
        retry.read(group, first)
        for _ in 0..<20 { await Task.yield() }
        print("retried", api.reads, retry.currentGroup?.readMax ?? -1)
        store.account = "B"
        retry.read(group, group.stories[1])
        await Task.yield()
        print("switched", api.reads)
    }
}
"""
        with tempfile.TemporaryDirectory() as work:
            Path(work, 'Test.swift').write_text(program)
            subprocess.run(["swiftc", "-swift-version", "6", "-parse-as-library", "Test.swift", "-o", "test"],
                           cwd=work, check=True, timeout=60)
            result = subprocess.check_output(["./test"], cwd=work, text=True, timeout=10)
        cls.result = dict(line.partition(" ")[::2] for line in result.splitlines())

    def test_tab_does_not_replace_viewer(self):
        self.assertEqual(self.result['peer'], '7')

    def test_background_stops_auto_advance(self):
        self.assertEqual([self.result[p] for p in ('background', 'inactive', 'active')], ['true','true','false'])

    def test_late_reply_preserves_new_text(self):
        self.assertEqual(self.result['reply'], 'new')

    def test_no_read_after_close_or_for_neighbour(self):
        self.assertEqual((self.result['closed'], self.result['adjacent']), ('0', '0'))

    def test_failed_mark_is_retryable_on_reopening(self):
        self.assertEqual((self.result['failure'], self.result['retried'], self.result['switched']), ('0', '2 3', '2'))
