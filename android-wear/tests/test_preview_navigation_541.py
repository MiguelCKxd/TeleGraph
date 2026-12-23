"""Swift visit ownership, the shared holder and the real offline read side effects."""
import ast
import asyncio
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/ios/App'


def part(text, start, end):
    first = text.index(start)
    return text[first:text.index(end, first)]


def swift_fixture():
    source = (APP / 'TGConversation.swift').read_text()
    ui = (APP / 'TGChatView.swift').read_text()
    launch = part(source, 'public func open(_ peer: Int64, topic: TGForumTopic? = nil) {',
                  '        if topic == nil, scheduledNext')
    read = part(source, 'answer = try? await api.open(peer: Self.number(peer), read: ',
                ', account: account.map').split('read: ')[-1]
    reset = part(source[source.index('private func reset() {'):], 'preview = false', 'botKeysShown = true')
    return '''
import Foundation
struct TGForumTopic { var id: Int64 }
enum JSONValue { case bool(Bool) }
struct Result { var bool: Bool?; var object: Int? }
@MainActor final class Store {
    var account: String? = "A", revision = 1, locked = false, toast: String?
    func failureText(_ error: Error) -> String? { nil }
}
''' + part(source, '@MainActor\nfinal class TGPreviewVisit {', '@available(iOS 17.0, *)') + '''
@MainActor final class Model {
    var peer: Int64?, topic: TGForumTopic?, discussion: Int?, account: String?
    var preview = false, composeSession = 0, success = false
    var events = [String]()
    let store = Store()
    var api: Model { self }
    func current(_ peer: Int64, _ owner: String) -> Bool { self.peer == peer && account == owner }
    func bound(to owner: String) -> Model { self }
    static func number(_ peer: Int64) -> Int64 { peer }
    func read(peer: Int64) async throws -> Result { Result(bool: success) }
    func close() {
        peer = nil
        topic = nil
        composeSession += 1
        ''' + reset + '''
    }
''' + part(source, '    private var nextPreview:', '    /// 4.3: the chat whose') + part(
        source, '    func openVisit(', '    /// Opens `peer`') + launch + '''
        let mode: JSONValue? = ''' + read + r'''
        if case .bool(false) = mode { events.append("\(peer)/false") }
        else { events.append("\(peer)/default") }
    }
''' + part(source, '    public func endPreview()', '    public func close()') + '''
}
@MainActor final class Holder {
    var previewVisit: TGPreviewVisit?
    func appear(_ conversation: Model, _ peer: Int64, topic: TGForumTopic? = nil) {
        let life = self
        ''' + part(ui, 'life.previewVisit = conversation.openVisit(', '\n') + '''
    }
}
@main struct Test {
    @MainActor static func main() async {
        let c = Model(), a = Holder(), b = Holder()
        c.previewNext = 1
        a.appear(c, 1)
        b.appear(c, 2)
        c.close()
        a.appear(c, 1)
        print(c.events.joined(separator: ","))
        precondition(c.preview && c.previewNext == nil)
        await c.endPreview()
        b.appear(c, 2)
        a.appear(c, 1)
        precondition(c.preview) // An unconfirmed read cannot consume the visit.
        let moved = Holder()
        moved.appear(c, 1)
        c.success = true
        await c.endPreview()
        b.appear(c, 2)
        a.appear(c, 1)
        precondition(!c.preview && c.events.last == "1/default")
        c.close()
        c.previewNext = 1
        a.appear(c, 1)
        c.close()
        Holder().appear(c, 1)
        precondition(!c.preview) // New ordinary visit, even to the same peer.
        c.close()
        c.store.account = "B"
        a.appear(c, 1)
        precondition(c.peer == nil)
        c.store.account = "A"
        c.store.revision += 1
        a.appear(c, 1)
        precondition(c.peer == nil)
        c.previewNext = 1
        c.store.account = "B"
        precondition(c.previewNext == nil)
        Holder().appear(c, 1, topic: TGForumTopic(id: 5))
        precondition(!c.preview)
    }
}
'''


async def apply_offline(calls):
    source = (ROOT / 'src/tg_ascii_mobile/core.py').read_text()
    node = next(n for n in ast.walk(ast.parse(source))
                if isinstance(n, ast.AsyncFunctionDef) and n.name == 'api_open')
    node.decorator_list = []
    symbols = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), 'offline-core', 'exec'), symbols)
    row = SimpleNamespace(id=1, unread=5, unread_mark=True)
    notices = []
    model = SimpleNamespace(
        check_active_account=Mock(), locked=False, in_background=False, open_revision=0, discussion_messages={},
        chats=[row], chat_json=lambda *a, **kw: {'forum': False}, clear_notifications=notices.append,
        trim_histories=Mock(), histories={}, open_unread=lambda *a: {}, emit=Mock(), backend=None,
        stage='offline', peer_styles=SimpleNamespace(rows=lambda *a: []), draft_record=Mock(), outbox_items=Mock(),
        account='A', translation_state=lambda *a: {}, open_send_rules=lambda *a: {})
    history = []
    for call in calls:
        peer, mode = call.split('/')
        await symbols['api_open'](model, int(peer), account='A', **({} if mode == 'default' else {'read': False}))
        history.append(row.unread)
    return history, notices


class PreviewNavigation(unittest.TestCase):
    def test_both_designs_keep_visit_when_returning_from_origin(self):
        for name in ('TGChatView', 'TGModernChatView'):
            source = (APP / (name + '.swift')).read_text()
            self.assertIn('conversation.openForwardOrigin(message.id, navigate: navigate)', source)
            self.assertIn('.tgConversation(conversation, peer: seed.id', source)
        wide = (APP / 'TGWide.swift').read_text()
        self.assertIn('open(life)', part(wide, 'struct TGConversationHold:', '.onDisappear'))
        self.assertIn('life.previewVisit = nil', part(wide, 'struct TGConversationHold:', '\n}\n'))

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift 6')
    def test_preview_return_preserves_read_count_and_notifications(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'Visit.swift'
            path.write_text(swift_fixture())
            exe = path.with_suffix('')
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', path, '-o', exe],
                           check=True, timeout=60)
            calls = subprocess.check_output([exe], text=True, timeout=20).strip().split(',')
        self.assertEqual(calls, ['1/false', '2/default', '1/false'])
        self.assertEqual(asyncio.run(apply_offline(calls)), ([5, 5, 5], [2]))
        self.assertEqual(asyncio.run(apply_offline(['1/false', '2/default', '1/default'])), ([5, 5, 0], [2, 1]))
