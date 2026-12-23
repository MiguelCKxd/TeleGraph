"""4.2 point 9. Run the chat's actual row projection, history merge and reply lookup on small
synthetic messages. This exercises the two native implementations without a device or an account."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native/ios/App'
ANDROID = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


def section(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]


class ChatFlow(unittest.TestCase):
    @unittest.skipUnless(native.swift_available(), 'Requires Swift')
    def test_swift_rows_and_history(self):
        source = (IOS / 'TGConversation.swift').read_text()
        rich = (IOS / 'TGRichText.swift').read_text()
        # The copied `rows` keeps its rows until either list changes: the real lists must drop them.
        self.assertIn('var messages: [TGMessage] = [] { didSet { cachedRows = nil } }', source)
        self.assertIn('var pending: [TGPending] = [] { didSet { cachedRows = nil } }', source)
        program = '''
import Foundation
''' + section(rich, 'public struct TGTextLink:', '/// A stretch') + '''
public struct TGMessage: Hashable, Sendable {
    let id: Int64
    var text = ""
    var album: String?
    var albumItems: [TGMessage] = []
    var senderID: Int64?
    var date: Double?
    var out = false
    var service = false
    var sender = ""
    var postAuthor: String?
    var forwardFrom: String?
    var forwarded: String?
    var round = false
    var keyboard: [[String]] = []
    var kind: String?
}
public struct TGPendingMedia: Hashable, Sendable { let kind: String }
public struct TGPending: Hashable, Sendable {
    let key: String
    var created: Double?
    var media: [TGPendingMedia] = []
    var senderID: Int64?
}
''' + section(source, 'public enum TGChatLine', 'extension TGChat {') + '''
// 5.1: a row's id is a TGChatRows.Key, no longer the line's «m4»/«p5» string; it must still name the same line.
extension TGChatRows.Key {
    var text: String {
        switch self {
        case .message(let id): "m\\(id)"
        case .pending(let key): "p\\(key)"
        }
    }
}
final class Conversation {
    var detached = false, loadingNewer = false, receivedWhilePaging = false
    var threadRoot: Int64?
    // 5.1: the rows are built once per change of either list, as the real conversation does.
    var messages: [TGMessage] { didSet { cachedRows = nil } }
    var pending: [TGPending] { didSet { cachedRows = nil } }
    // 4.3 (point 32): the message for later being edited stands for its own number.
    var editing: Int64?
    var scheduledEditing: TGMessage?
    init(messages: [TGMessage], pending: [TGPending]) { self.messages = messages; self.pending = pending }
    func add(_ message: TGMessage) { upsert(message) }
    func edit(_ message: TGMessage) { replace(message) }
''' + section(source, 'private func replace(_ message:', '    // Refresh only the style fields') + '''
''' + section(source, 'public func message(_ id:', '/// Follows the store') + section(
            source, 'private static func ordered(', '\n}') + '''
}
let a = [TGMessage(id: 5), TGMessage(id: 8), TGMessage(id: 5, text: "new")]
let b = [TGMessage(id: 4), TGMessage(id: 8, text: "edited")]
var chat = Conversation(messages: Conversation.merge(a, b), pending: [TGPending(key: "5"), TGPending(key: "6")])
let albumChat = Conversation(messages: [TGMessage(id: 1, album: "a"), TGMessage(id: 2, album: "a")], pending: [])
precondition(albumChat.rows.map { $0.id } == [.message(1)])
// Bubble tails opt in to Telegram's ten-minute window. Inline keyboards,
// round video and service rows interrupt it. Stickers stay in their author's run.
let noon = Calendar.current.date(bySettingHour: 12, minute: 0, second: 0, of: Date())!.timeIntervalSince1970
let late = Calendar.current.startOfDay(for: Date()).timeIntervalSince1970
let first = TGMessage(id: 1, senderID: 7, date: noon)
let next = TGMessage(id: 2, senderID: 7, date: noon + 599)
precondition(!TGChatRows.joined(first, next))
precondition(TGChatRows.joined(first, next, tails: true))
var different = next
different.date = noon + 600
precondition(!TGChatRows.joined(first, different, tails: true))
different = next; different.senderID = 8
precondition(!TGChatRows.joined(first, different, tails: true))
different = next; different.out = true
precondition(!TGChatRows.joined(first, different, tails: true))
different = next; different.round = true
precondition(!TGChatRows.joined(first, different, tails: true))
different = next; different.service = true
precondition(!TGChatRows.joined(first, different, tails: true))
different = next; different.postAuthor = "Admin"
precondition(!TGChatRows.joined(first, different, tails: true))
different = next; different.forwardFrom = "peer"
precondition(TGChatRows.joined(first, different, tails: true))
precondition(!TGChatRows.joined(first, different, tails: true, saved: true))
different = next; different.kind = "expired"
precondition(!TGChatRows.joined(first, different, tails: true))
different = next; different.kind = "sticker"
precondition(TGChatRows.joined(first, different, tails: true))
different = first; different.keyboard = [["OK"]]
precondition(!TGChatRows.joined(different, next, tails: true))
precondition(!TGChatRows.joined(TGMessage(id: 1, date: late-1), TGMessage(id: 2, date: late), tails: true))
let run = TGChatRows(messages: [first, next], pending: [])
precondition(run.run(1, tails: true) == (true, false) && run.run(2, tails: true) == (false, true))
let together = TGChatRows(messages: [first, TGMessage(id: 2, album: "A", senderID: 7, date: noon+1),
                                    TGMessage(id: 3, album: "A", senderID: 7, date: noon+2)], pending: [])
precondition(together.run(1, tails: true) == (true, false))
precondition(together.run(1, tails: true, unread: 3).bottom && together.run(2, tails: true, unread: 3).top)
precondition(together.run(2, tails: true) == (false, true) && together.run(3, tails: true) == (false, true))
let staged = [TGPending(key: "p", created: noon+15), TGPending(key: "q", created: noon+16)]
let outbox = TGChatRows(messages: [TGMessage(id: 8, date: noon, out: true)], pending: staged)
precondition(!outbox.run(8, tails: true).bottom && outbox.pendingRun(staged[0]) == (false, false))
precondition(outbox.pendingRun(staged[1]) == (false, true))
let sent = TGChatRows(messages: [TGMessage(id: 8, date: noon-3600, out: true)], pending: staged)
precondition(sent.run(8, tails: true).bottom && sent.pendingRun(staged[0]).top)
let old = chat.rows
precondition(old.map { old.line($0).id } == ["m4", "m5", "m8", "p5", "p6"])
precondition(old.map { $0.id.text } == old.map { old.line($0).id })
precondition(chat.message(4)?.id == 4 && chat.message(5)?.text == "new" && chat.message(8)?.text == "edited")
precondition(chat.message(nil) == nil && chat.message(3) == nil && chat.message(6) == nil && chat.message(9) == nil)
// 4.3 (point 32): only while it is the one being edited does a scheduled message answer for its number.
let SCHEDULED_ID: Int64 = 70
chat.scheduledEditing = TGMessage(id: SCHEDULED_ID, text: "later")
precondition(chat.message(SCHEDULED_ID) == nil)
chat.editing = SCHEDULED_ID
precondition(chat.message(SCHEDULED_ID)?.text == "later" && chat.message(4)?.id == 4)
chat.editing = nil; chat.scheduledEditing = nil
precondition(chat.message(SCHEDULED_ID) == nil)
chat.pending.removeFirst()
chat.messages = Conversation.merge(chat.messages, [TGMessage(id: 9)])
chat.messages = Conversation.merge([TGMessage(id: 1)], chat.messages)
precondition(chat.rows.map { $0.id } == [.message(1), .message(4), .message(5), .message(8), .message(9), .pending("6")])
precondition(old.last?.id == .pending("6") && old.count == 5 && old.first?.id == .message(4))
precondition(Conversation.merge([], a) == Conversation.merge(a, []))
precondition(Conversation(messages: [], pending: []).rows.isEmpty)
let history = (1...5000).map { TGMessage(id: Int64($0)) }
let longChat = Conversation(messages: history, pending: [TGPending(key: "1")])
longChat.add(TGMessage(id: 5002))
longChat.add(TGMessage(id: 5001))
longChat.add(TGMessage(id: 2500, text: "new"))
longChat.add(TGMessage(id: 0))
longChat.edit(TGMessage(id: 5003))
longChat.edit(TGMessage(id: 1, text: "edit"))
precondition(longChat.messages.map { $0.id } == Array(0...Int64(5002)))
precondition(longChat.message(1)?.text == "edit" && longChat.message(2500)?.text == "new")
precondition(longChat.rows.last?.id == .pending("1"))
precondition(!TGTextLink.mayContainLink("Hola, mañana a las 10."))
for sample in ["https://telegram.org", "HTTP://intranet", "T.Me/chat", "WWW.telegram.org",
               "ana@example.org", "@noticias", "#Mañana"] {
    precondition(TGTextLink.mayContainLink(sample) && !TGTextLink.find(sample).isEmpty)
}
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'chat'
            subprocess.run(['swiftc', '-swift-version', '6', '-', '-o', exe], input=program, text=True, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_kotlin_rows_and_history(self):
        source = (ANDROID / 'TGConversation.kt').read_text()
        screen = (ANDROID / 'TGChatView.kt').read_text()
        rich = (ANDROID / 'TGRichText.kt').read_text()
        program = '''
data class TGMessage(val id: Long, val text: String = "", val service: Boolean = false, val kind: String? = null,
                     val album: String? = null, val albumItems: List<TGMessage> = emptyList())
data class TGPending(val key: String)
''' + section(rich, 'data class TGTextLink(', '/** A stretch') + section(
            screen, 'internal sealed interface TGChatLine', '@Composable') + '''
class Conversation(val messages: List<TGMessage>) {
''' + section(source, 'fun message(id: Long?):', '\n') + '''
    companion object {
''' + section(source, 'private fun ordered(', '\n    }\n}') + '''
    }
}
fun main() {
    check(!TGTextLink.mayContainLink("Hola, mañana a las 10"))
    for (sample in listOf("https://telegram.org", "HTTP://intranet", "T.Me/chat", "www.telegram.org",
                          "ana@example.org", "@noticias", "#Mañana")) {
        check(TGTextLink.find(sample).isNotEmpty() && TGTextLink.mayContainLink(sample)) { sample }
    }
    val a = listOf(TGMessage(5), TGMessage(8), TGMessage(5, "new"))
    val b = listOf(TGMessage(4), TGMessage(8, "edited"))
    val chat = Conversation(Conversation.merge(a, b))
    val album = TGChatLines(listOf(TGMessage(1, album = "a"), TGMessage(2, album = "a")), emptyList())
    check(album.size == 1 && album.messageIndex(2) == 0 && album.key(0) == "m1" && album.type(0) == "album")
    val rows = TGChatLines(chat.messages, listOf(TGPending("5"), TGPending("6")))
    check((0 until rows.size).map(rows::key) == listOf("p6", "p5", "m8", "m5", "m4"))
    check((0 until rows.size).map(rows::type) == listOf("pending", "pending", "text", "text", "text"))
    val mixed = TGChatLines(listOf(TGMessage(1, service = true, kind = "conference"), TGMessage(2, kind = "photo")), emptyList())
    check(mixed.type(0) == "photo" && mixed.type(1) == "service")
    check((rows[0] as TGChatLine.Pending).pending.key == "6")
    check((rows[2] as TGChatLine.Message).message.text == "edited")
    check(rows.messageIndex(5) == 3 && rows.messageIndex(4) == 4 && rows.messageIndex(6) == -1)
    check(chat.message(4)?.id == 4L && chat.message(5)?.text == "new" && chat.message(8)?.text == "edited")
    check(listOf(null, 3L, 6L, 9L).all { chat.message(it) == null })
    val sent = Conversation.merge(chat.messages, listOf(TGMessage(9)))
    val older = Conversation.merge(listOf(TGMessage(1)), sent)
    val next = TGChatLines(older, listOf(TGPending("6")))
    check((0 until next.size).map(next::key) == listOf("p6", "m9", "m8", "m5", "m4", "m1"))
    check(Conversation.merge(emptyList(), a) == Conversation.merge(a, emptyList()))
    val history = (1L..5000L).map { TGMessage(it) }
    check(Conversation.merge(history, listOf(TGMessage(5001))).last().id == 5001L)
    val combined = Conversation.merge(listOf(TGMessage(-1), TGMessage(1, "old")), history)
    check(combined.size == 5001 && combined[0].id == -1L && combined[1].text.isEmpty())
    check(TGChatLines(emptyList(), emptyList()).size == 0)
}
'''
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            file = Path(work) / 'Chat.kt'
            file.write_text(program)
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, file], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'ChatKt'], check=True)

    def test_both_designs_keep_the_same_scroll_policy(self):
        for view in ('TGChatView', 'TGModernChatView'):
            ios = (IOS / (view + '.swift')).read_text()
            android = (ANDROID / (view + '.kt')).read_text()
            self.assertIn('TGConversationList(conversation:', ios)
            self.assertIn('conversation.rowsEmpty', ios)
            self.assertIn('TGFollowNewest(list, lines.key(0), conversation.focusRevision)', android)
            self.assertIn('TGLoadOlder(store, list, lines.size)', android)
            self.assertIn('key = lines::key, contentType = lines::type', android)
            self.assertNotIn('.animateItem()', android)
            self.assertIn('if (index == 0 && fadeNewest)', android)
            # When the user types then deletes before the draft is saved, the text
            # can once again equal the published state but differ from the pending draft.
            self.assertNotIn('if (it.text != conversation.composerText)', android)
            self.assertIn('store.conversation.edited(it.text)', android)
        ios = (IOS / 'TGChatView.swift').read_text()
        self.assertIn('.task(id: conversation.focusRevision)', ios)
        self.assertIn('guard settled, topInView, !going, !probe.moving', ios)
        self.assertNotIn('Array(conversation.lines.reversed())', ios)
        android = (ANDROID / 'TGChatView.kt').read_text()
        follow = android.split('internal fun TGFollowNewest(', 1)[1].split('\n}', 1)[0]
        self.assertIn('old != newest && !list.isScrollInProgress && list.firstVisibleItemIndex == 0', follow)
        self.assertIn('list.firstVisibleItemScrollOffset == 0) list.requestScrollToItem(0)', follow)
