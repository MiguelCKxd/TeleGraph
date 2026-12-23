"""Swift only, with synthetic fixtures. Timing output is diagnostic, not a threshold."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


def compile_swift(program):
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / 'main.swift'
        path.write_text(program)
        exe = Path(work) / 'check'
        subprocess.run(['swiftc', '-O', '-swift-version', '6', str(path), '-o', str(exe)], check=True, timeout=60)
        return subprocess.check_output([str(exe)], text=True, timeout=15).strip()


def list_model(text):
    def take(left, right):
        at = text.index(left)
        return text[at:text.index(right, at)].replace('private func computeRows', 'func computeRows')

    offsets = '    private enum RowPosition' if '    private enum RowPosition' in text else '    public func chat(_ peer'
    return """
import Foundation
public typealias TGDraftEmoji = String
public typealias TGFormat = String
public typealias TGEmojiStatus = String
""" + take('public struct TGPeerStyle:', 'extension TGPeerStyle') + take(
        'public struct TGChat:', '    /// The first letter') + """
}
struct Folder {
    let id: Int64
    let chats: Set<Int64>
    let pins: [Int64]
}
final class Model {
    var orderRevision = 0
    var archived: [TGChat]? = nil
    var query = "", unread = false, localPins = false
    var chats = (1...1500).map { TGChat(id: Int64($0), name: "Chat " + String($0), unread: $0 % 2, pinned: $0 < 5) }
    var folders = [Folder(id: 5, chats: Set(1...1500), pins: [1495, 15, 15, 22, 2001])]
    func filtersUnread(in: Int64?) -> Bool { unread }
""" + take('    private var heldNews:', '    /// 5.1: the unread chats') + take(
        '    func previewRows(', '    /// 4.0.1: the chats with something unread') + take(
        offsets, '    /// 5.1: the chats Telegram found') + """
    func release() {
        for row in chats.suffix(300) { hold(row, new: false) }
        hold(chats.last!, new: false)
        hold(TGChat(id: 1800, name: "New"), new: true)
        hold(chats[0], new: false)
        releaseHeldNews()
        orderRevision += 1
    }
}
"""


@unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift 6')
class AppleOptimization(unittest.TestCase):
    def test_chat_order_and_updated_lookup(self):
        src = (APP / 'TGChats.swift').read_text()
        result = compile_swift(list_model(src) + r"""
let model = Model()
model.archived = [TGChat(id: 1700, name: "Archive")]
model.orderRevision += 1
precondition(model.chat(1700)?.name == "Archive")
precondition(model.chat(1800) == nil)
precondition(model.chat(1500)?.name == "Chat 1500")
model.chats[1499].name = "Edited"
precondition(model.chat(1500)?.name == "Edited")
model.release()
precondition(model.chats.prefix(7).map(\.id) == [1,2,3,4,1800,1500,1499])
precondition(model.chat(1500)?.name == "Edited" && model.chat(1800)?.name == "New")
precondition(Set(model.chats.map(\.id)).count == 1501)
model.archived = nil
model.orderRevision += 1
precondition(model.chat(1700) == nil)
let all = model.computeRows(archive: false, search: nil, folder: 5)
precondition(all.count == 1500 && all.prefix(5).map(\.id) == [1495,15,22,1,2])
precondition(all.prefix(3).allSatisfy(\.pinned) && !all[3].pinned)
model.unread = true
let someRows = model.computeRows(archive: false, search: nil, folder: 5)
precondition(someRows.count == 750 && someRows.prefix(4).map(\.id) == [1495,15,1,3])
model.localPins = true
let local = model.computeRows(archive: false, search: nil, folder: 5)
precondition(local.prefix(3).map(\.id) == [1,3,1499])
let search = model.computeRows(archive: false, search: "Chat 1499", folder: 5)
precondition(search.map(\.id) == [1499])
print("OK")
""")
        self.assertEqual(result, "OK")

    def test_share_image_cancel_only_last_reader_and_retry(self):
        src = (APP / 'TGMedia.swift').read_text()
        start = src.index('@MainActor\nfinal class TGImageRequests')
        pool = src[start:src.index('/// The previews already read', start)]
        result = compile_swift('import Foundation\n' + pool + r"""
actor Backend {
    var count = 0, stopped = 0
    var ready = false
    func finish() { ready = true }
    func read() async -> Int? {
        count += 1
        while !ready {
            do { try await Task.sleep(for: .milliseconds(2)) } catch { stopped += 1; return nil }
        }
        return 42
    }
}
let pool = TGImageRequests<Int, Int>()
let server = Backend()
let tasks = (0..<20).map { _ in Task { await pool.value(for: 1) { await server.read() } } }
let alone = Task { await pool.value(for: 2) { await server.read() } }
for _ in 0..<500 where await server.count < 2 { try? await Task.sleep(for: .milliseconds(1)) }
for task in tasks.prefix(18) { task.cancel() }
alone.cancel()
for _ in 0..<500 where await server.stopped < 1 { try? await Task.sleep(for: .milliseconds(1)) }
let stopped = await server.stopped, count = await server.count
precondition(stopped == 1 && count == 2)
let retry = Task { await pool.value(for: 2) { await server.read() } }
await server.finish()
for (i, task) in tasks.enumerated() {
    let value = await task.value
    precondition(value == (i < 18 ? nil : 42))
}
let recovered = await retry.value, final = await server.count
precondition(recovered == 42 && final == 3)
print("OK")
""")
        self.assertEqual(result, "OK")

    def test_pinned_coverage_moves_removes_and_reappears(self):
        src = (APP / 'TGListSurface.swift').read_text()
        start = src.index('@MainActor\nfinal class TGPinCoverage')
        model = src[start:src.index('/// UIKit can keep', start)]
        model = model.replace(': ObservableObject', '').replace('@Published ', '')
        result = compile_swift(r"""
import Foundation
struct TGSearchPlacement {}
final class TGPinStart {
    var value: CGFloat = 0
    var writes = 0
    func cover(to end: CGFloat) { value = end; writes += 1 }
}
""" + model + r"""
let edge = TGPinCoverage()
let ids = (0..<30).map { _ in UUID() }
edge.header(120, offset: 0)
edge.row(ids.last!, bottom: 60)
for id in ids.dropLast() { edge.row(id, bottom: 20) }
precondition(edge.fraction == 0.5 && edge.start.writes == 1)
edge.row(ids.last!, bottom: nil)
precondition(edge.start.value == 20)
edge.header(120, offset: 40)
precondition(edge.fraction == 0.5)
var rows = Dictionary(uniqueKeysWithValues: ids.dropLast().map { ($0, CGFloat(20)) })
for round in 0..<90 {
    for (i, id) in ids.enumerated() {
        let n = CGFloat((i * 13 + round * 7) % 46)
        let bottom: CGFloat? = n > 40 ? nil : n - 20
        rows[id] = bottom
        edge.row(id, bottom: bottom)
        let end = rows.values.max()
        precondition(edge.start.value == (end ?? 0))
        precondition(edge.fraction == end.map { ($0 + 40) / 120 } ?? 0)
    }
}
for id in ids { edge.row(id, bottom: nil) }
precondition(edge.fraction == 0 && edge.start.value == 0)
edge.row(ids.first!, bottom: 400)
precondition(edge.fraction == 1)
print("OK")
""")
        self.assertEqual(result, "OK")

    def test_last_row_is_above_the_composer_without_interrupting_reading(self):
        src = (APP / 'TGChatView.swift').read_text()
        start = src.index('private enum TGHistoryEnd')
        helper = src[start:src.index('/// In a Mac window', start)]
        result = compile_swift('import Foundation\n' + helper + r"""
// Synthetic iPhone: lazy height estimated at 1175, then revised to 1237.
let first = TGHistoryEnd.offset(content: 1175, height: 874, inset: 96)
precondition(first == 397)
let revised = TGHistoryEnd.offset(content: 1237, height: 874, inset: 96)
precondition(revised == 459 && revised - 411.666 > 47)
precondition(TGHistoryEnd.offset(content: 1237, height: 874, inset: 0) == 363)
precondition(TGHistoryEnd.offset(content: 1237, height: 874, inset: 290) == 653)
precondition(TGHistoryEnd.offset(content: 270, height: 874, inset: 96) < 0)
// With the keyboard shown the UIKit viewport stays 874; the SwiftUI
// container shrinks to 330 because it already excludes 116 + 428.
let y = TGHistoryEnd.offset(content: 1198, height: 874, inset: 428)
precondition(y == 752)
precondition(TGHistoryEnd.offset(content: 1198, height: y + 874, inset: 428) == 0)
precondition(TGHistoryEnd.offset(content: 1198, height: 686 + 874, inset: 428) == 66)
print("OK")
""")
        self.assertEqual(result, "OK")
        guards = src.split('.task(id: !conversation.loading && !conversation.messages.isEmpty)', 1)[1]
        guards = guards.split('probe.finishOpening()', 1)[0]
        for condition in ['!interacted', '!moving', '!going', '!motion.tracking', '!motion.animating',
                          'conversation.focus == nil', '!conversation.detached', 'conversation.readingPoint?.id == nil',
                          'conversation.firstUnread == nil', '!conversation.unreadPlaced']:
            self.assertIn(condition, guards)
        self.assertIn('!scroll.isTracking, !moving', src)
        self.assertIn('height: geometry.visibleRect.maxY', src)
        self.assertIn('guard !conversation.rowsEmpty else { return }', src.split('moving: { active in', 1)[1])
