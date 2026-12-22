"""Live stories are never fetched as files or joined by the feed."""
from pathlib import Path
import tempfile
import shutil
import subprocess
import unittest


APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


def section(file, start, end):
    text = (APP / (file + '.swift')).read_text(encoding='utf-8')
    return text[text.index(start):text.index(end, text.index(start))]


class StoryWatch(unittest.TestCase):
    def test_viewer_joins_only_from_the_live_button(self):
        view = (APP / 'TGStoriesViews.swift').read_text(encoding='utf-8')
        self.assertIn('if let story, !story.live { media(', view)
        self.assertIn('if let story, !story.live { footer(', view)
        self.assertIn('guard !next.video, !next.live else { return }', view)
        self.assertEqual(view.count('await stories.watch('), 1)
        self.assertIn('Button {\n                            Task { await stories.watch(', view)
        self.assertNotIn('.watch(', (APP / 'TGListStories.swift').read_text(encoding='utf-8'))
        join = section('TGStories', 'func watch(', '/// «just now»')
        for prompt in ('AVCaptureDevice', 'requestAccess', 'groupAct(', 'startCall'):
            self.assertNotIn(prompt, join)

    @unittest.skipUnless(shutil.which('swiftc'), 'Swift required')
    def test_response_must_be_receive_only_and_belong_to_current_account(self):
        program = 'import Foundation\n' + section('../TGClient', 'public enum JSONValue:', 'public enum TGClientError')
        program += section('TGStories', 'public struct TGStory:', '/// Someone who saw')
        program += section('TGCalls', 'struct TGCall:', '/// Someone in a group call')
        program += '''
@MainActor final class Calls {
    var call: TGCall?
    var group: TGCall?
    var minimised = true
    func receiveGroup(_ value: JSONValue) { group = TGCall.from(value) }
}
@MainActor final class TGClient {
    var requests = 0
    var callback: (() -> Void)?
    var answer: JSONValue = [:]
    func bound(to account: String) -> TGClient { precondition(account == "qa"); return self }
    func storyLive(account: JSONValue, action: JSONValue, options: JSONValue, token: JSONValue?) async throws -> JSONValue {
        precondition(account.string == "qa" && action.string == "watch" && token == nil)
        precondition(options["peer"]?.int == -1000000000123 && options["id"]?.int == 2)
        requests += 1
        await Task.yield()
        callback?()
        return ["group":answer]
    }
}
enum TGHaptics { static func error() {} }
@MainActor final class Model {
    var currentGroup: TGStoryGroup?
    var currentStory: TGStory?
    var account: String? = "qa"
    var store: Model { self }
    let calls = Calls()
    let client = TGClient()
    var toast: String?
    var locked = false, viewing = false, joiningLive = false
    func finish() { viewing = false }
    func failureText(_ error: Error) -> String? { nil }
    func t(_ text: String) -> String { text }
    private func current() -> Bool { !locked && account == "qa" }
    private var api: TGClient { client }
''' + section('TGStories', 'private func call(_ work:', '// MARK: the list') + section(
            'TGStories', 'func watch(', '/// «just now»') + '''
}
@main struct Tests {
    @MainActor static func main() async {
        let group = TGStoryGroup(["peer":-1000000000123, "stories":[["id":1,"kind":"photo"],["id":2,"kind":"live"]]])!
        let photo = group.stories[0], live = group.stories[1]
        precondition(group.live && !photo.live && live.live && !live.video)
        let model = Model()
        model.currentGroup = group
        model.currentStory = photo
        await model.watch(group, live)
        model.viewing = true
        await model.watch(group, photo)
        await model.watch(group, live)
        precondition(model.client.requests == 0)
        model.currentStory = live
        model.client.answer = ["token":"one","state":"active","video":true,"view_only":false]
        await model.watch(group, live)
        precondition(model.calls.group == nil && model.viewing)
        model.client.answer = ["token":"two","state":"active","view_only":true,"remote_video":true]
        model.client.callback = { model.account = "other" }
        await model.watch(group, live)
        precondition(model.calls.group == nil)
        model.account = "qa"
        model.client.callback = nil
        await model.watch(group, live)
        precondition(model.calls.group?.viewOnly == true && model.calls.group?.video == false)
        precondition(!model.viewing && !model.calls.minimised)
        model.viewing = true
        await model.watch(group, live)
        precondition(model.client.requests == 3)
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'Watch.swift'
            binary = Path(work) / 'watch'
            source.write_text(program, encoding='utf-8')
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', source, '-o', binary],
                           check=True, timeout=90)
            subprocess.run([binary], check=True, timeout=10)
