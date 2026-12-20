"""Exercise the Android forward-page reader with delayed and overlapping fake responses."""
from pathlib import Path
import importlib.util
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native' / 'android' / 'App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools' / 'native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class NewerAndroid(unittest.TestCase):
    def test_both_designs_use_the_same_anchor(self):
        for view in ('TGChatView', 'TGModernChatView'):
            source = (APP / (view + '.kt')).read_text()
            self.assertIn('TGLoadNewer(store, list, conversation)', source)
            self.assertIn('!conversation.detached && TGFollowNewest', source)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_newer_pages_survive_live_updates_and_ignore_stale_requests(self):
        source = (APP / 'TGConversation.kt').read_text()

        def extract(start, end):
            first = source.index(start)
            return source[first:source.index(end, first)]

        program = '''
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.*
import org.json.*

data class TGMessage(val id: Long, val text: String = "") {
    companion object {
        fun list(source: JSONArray) = (0 until source.length()).map { TGMessage(source.getLong(it)) }
    }
}
data class TGConversationState(
    val peer: Long? = 10L, val account: String? = "A", val newerAfter: Long? = 2L,
    val detached: Boolean = true, val loading: Boolean = false, val loadingNewer: Boolean = false,
    val newerFailed: Int = 0, val focusRevision: Int = 1, val topic: Long? = null,
    val discussion: Long? = null, val preview: Boolean = false,
    val messages: List<TGMessage> = listOf(TGMessage(1), TGMessage(2), TGMessage(6, "edited"))
)
class Fake {
    val state = MutableStateFlow(this)
    val mutable = MutableStateFlow(TGConversationState())
    var locked = false
    val store get() = this
    val api get() = this
    var wantsLatest = false
    var chatSession = 1L
    fun current(peer: Long, account: String, place: Long? = null) =
        mutable.value.peer == peer && mutable.value.account == account && place == mutable.value.topic
    var calls = 0
    var delayed = CompletableDeferred<JSONObject>()
    suspend fun newer(peer: Long, after: Long, account: String): JSONObject {
        check(after == mutable.value.newerAfter && account == "A" && peer == 10L)
        calls++
        return delayed.await()
    }
    fun adoptTranslation(input: TGConversationState, answer: JSONObject) = input
    fun translatePending() {}
''' + extract('private suspend fun JSONObject.chatPage()', '/** Opening may finish') + '''
''' + extract('suspend fun newer() {', '// ---- the composer') + '''
''' + extract('private fun ordered(', '\n    }\n}') + '''
}

fun main() = runBlocking {
    fun page(vararg ids: Long, more: Boolean = true) = JSONObject().put("messages", JSONArray(ids.toList())).put("more", more)
    val chat = Fake()
    chat.delayed.complete(page(4, 3, 4))
    chat.newer()
    check(chat.mutable.value.newerAfter == 4L && chat.mutable.value.detached)
    check(chat.mutable.value.messages.map { it.id } == listOf(1L, 2L, 3L, 4L, 6L))
    chat.delayed = CompletableDeferred()
    val waiting = launch(start = CoroutineStart.UNDISPATCHED) { chat.newer() }
    chat.newer()
    check(chat.calls == 2)
    chat.mutable.update { it.copy(focusRevision = 2, newerAfter = 8L) }
    chat.delayed.complete(page(5, 6, more = false))
    waiting.join()
    check(!chat.mutable.value.loadingNewer && chat.mutable.value.newerAfter == 8L)
    check(chat.mutable.value.messages.none { it.id == 5L })
    chat.mutable.update { it.copy(newerAfter = 4L) }
    chat.delayed = CompletableDeferred()
    val canceled = launch(start = CoroutineStart.UNDISPATCHED) { chat.newer() }
    canceled.cancelAndJoin()
    check(!chat.mutable.value.loadingNewer && chat.mutable.value.newerFailed == 0)
    chat.delayed.complete(page())
    chat.newer()
    check(chat.mutable.value.newerFailed == 1 && chat.mutable.value.detached)
    chat.delayed = CompletableDeferred()
    chat.delayed.complete(page(5, 6, 7, more = false))
    chat.newer()
    check(!chat.mutable.value.detached && chat.mutable.value.newerAfter == null)
    check(chat.mutable.value.messages.map { it.id } == (1L..7L).toList())
    check(chat.mutable.value.messages[5].text == "edited")
    chat.newer()
    chat.mutable.value = TGConversationState(topic = 80L)
    chat.newer()
    chat.mutable.value = TGConversationState(preview = true)
    chat.newer()
    chat.mutable.value = TGConversationState()
    chat.locked = true
    chat.newer()
    check(chat.calls == 5)
}
'''
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Pages.kt'
            runner.write_text(program)
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'PagesKt'], check=True, timeout=30)
