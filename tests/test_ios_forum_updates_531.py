"""Swift 6 regression for events delivered during delayed topic responses. No simulator or network."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native' / 'ios' / 'App'


@unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6')
class TopicUpdates(unittest.TestCase):
    def test_in_flight_topic_rows(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        share = (APP / 'TGShare.swift').read_text()
        forum = (APP / 'TGForum.swift').read_text()
        controller = forum[forum.index('@MainActor'):forum.index('    /// «Crear tema»:')]
        controller = controller.replace(': ObservableObject', '').replace('@Published ', '').replace('public ', '')
        program = (client[:client.index('public enum TGClientError:')] +
                   share[share.index('public struct TGForumTopic:'):share.index('@available(iOS 17.0, *)')] +
                   controller + '\n}\n' + r'''
struct TGEvent { let data: JSONValue; var account: String? = "A" }
struct TGChat { var forum: Bool; var id: Int64 }
@MainActor final class TGStore {
    enum Stage { case ready }
    var stage = Stage.ready, locked = false, client = TGClient()
    var account: String? = "A", toast: String?
    func failureText(_ error: Error) -> String? { nil }
}
@MainActor final class TGClient {
    var during: () -> Void = {}
    func forumTopics(peer: JSONValue, query: JSONValue?, cursor: JSONValue? = nil,
                     account: JSONValue?, openView: JSONValue? = nil) async throws -> JSONValue {
        let row: JSONValue = ["id": cursor == nil ? 1 : 7, "draft": "stale", "poll_votes": 9, "reactions": 8]
        during()
        return ["topics": [row], "next_cursor": "more"]
    }
    func forumTopicInfo(peer: JSONValue, topicId: JSONValue, account: JSONValue?) async throws -> JSONValue {
        during()
        return ["id": topicId, "draft": "stale", "poll_votes": 9, "reactions": 8]
    }
}
extension TGForums { func refreshOne() async { await recheck(42, 7) } }
@main struct Run {
    @MainActor static func main() async {
        let store = TGStore(), forums = TGForums(store: store)
        func event(_ topic: JSONValue, _ record: JSONValue, _ owner: String = "A") {
            forums.draftChanged(TGEvent(data: ["account": .string(owner), "peer": 42, "thread_root": topic, "record": record]))
        }
        store.client.during = {
            event(1, ["text": "", "files": [["key":"x"]]])
            event(1, ["unsupported": false])
            event(1, ["text": "wrong"], "B")
            forums.pollVoteCount(0, for: 42, topic: 1)
            forums.reactionCount(2, for: 42, topic: 1)
            forums.mentionCount(1, for: 42, topic: 1)
        }
        await forums.show(42)
        let first = forums.topics!.first!
        precondition(first.hasDraft && first.draft.isEmpty && first.pollVotes == 0 && first.reactions == 2 && first.mentions == 1)
        // The counters already have these values. They still supersede this request.
        await forums.refresh()
        precondition(forums.topics?.first == first)
        store.client.during = {
            event(7, ["text": "latest"])
            event(7, ["text": false])
            forums.reactionCount(0, for: 42, topic: 7)
        }
        await forums.loadMore()
        let second = forums.topics!.last!
        precondition(second.id == 7 && second.draft == "latest" && second.reactions == 0)
        store.client.during = {
            event(7, ["text": ""])
            forums.pollVoteCount(1, for: 42, topic: 7)
        }
        await forums.refreshOne()
        precondition(forums.topics?.last?.hasDraft == false && forums.topics?.last?.pollVotes == 1)
        store.client.during = {}
        await forums.refreshOne()
        precondition(forums.topics?.last?.draft == "stale" && forums.topics?.last?.pollVotes == 9)
        store.client.during = {}
    }
}
''')
        with tempfile.TemporaryDirectory() as work:
            Path(work, 'forum.swift').write_text(program)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', 'forum.swift', '-o', 'forum'],
                           cwd=work, check=True, timeout=90)
            subprocess.run(['./forum'], cwd=work, check=True, timeout=20)
