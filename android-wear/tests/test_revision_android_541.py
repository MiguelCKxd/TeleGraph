"""Kotlin real, servidor en bucle local, sin Android, red exterior ni datos de usuario."""
import asyncio
from pathlib import Path
import tempfile
import unittest
from tests import test_native_store_40 as suite

PROGRAM = r'''
import org.tgas.nativeui.*
import org.json.*
import kotlin.math.pow
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.util.concurrent.*
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.*

class Gate(val result: String?, val fail: Boolean = false) {
    val hit = CompletableDeferred<Unit>()
    val release = CountDownLatch(1)
    fun resume() = release.countDown()
}
class Backend {
    val workers = Executors.newFixedThreadPool(3)
    val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
    val client = TGClient(server.address.port, "synthetic")
    val bodies = ConcurrentHashMap<String, String>()
    val counts = ConcurrentHashMap<String, AtomicInteger>()
    val byDestination = ConcurrentHashMap<Pair<String, Long>, AtomicInteger>()
    fun count(method: String, peer: Long) = byDestination[method to peer]?.get() ?: 0
    val pauses = ConcurrentHashMap<String, Gate>()
    val bindings = ConcurrentHashMap<String, String>()
    fun count(method: String) = counts[method]?.get() ?: 0
    fun pause(method: String, result: String?, fail: Boolean = false) =
        Gate(result, fail).also { pauses[method] = it }
    init {
        server.executor = workers
        server.createContext("/api/") { e ->
            e.use {
                val method = e.requestURI.path.substringAfterLast("/")
                val body = String(e.requestBody.readBytes())
                bodies[method] = body
                if (method == "draft" || method == "send") {
                    val peer = JSONObject(body).optLong("peer")
                    byDestination.computeIfAbsent(method to peer) { AtomicInteger() }.incrementAndGet()
                }
                bindings[method] = e.requestHeaders.getFirst("X-TG-Window-Account") ?: "-"
                counts.computeIfAbsent(method) { AtomicInteger() }.incrementAndGet()
                val block = pauses.remove(method)
                if (block != null) {
                    block.hit.complete(Unit)
                    check(block.release.await(8, TimeUnit.SECONDS))
                    if (block.result == null) return@use // POST read. No response bytes.
                }
                val data = block?.result ?: when(method) {
                    "chats" -> """[{"id":7,"name":"base"}]"""
                    "folders" -> """[{"id":9,"title":"base","chats":[7]}]"""
                    "archived" -> "[]"
                    else -> "{}"
                }
                val raw = (if (block?.fail == true) """{"ok":false,"error":"mock"}"""
                    else """{"ok":true,"result":$data}""").toByteArray()
                e.sendResponseHeaders(200, raw.size.toLong())
                e.responseBody.write(raw)
            }
        }
        server.start()
    }
    fun close() { server.stop(0); workers.shutdownNow() }
}

// Drive only the shell snapshot. All async operations below use the production models and HTTP client.
fun owner(s: TGStore, name: String) {
    val adopt = s.javaClass.getDeclaredMethod("adopt", JSONObject::class.java)
    adopt.isAccessible = true
    adopt.invoke(s, JSONObject().put("stage","ready").put("account",name).put("locked",false))
    s.chats.follow()
    s.conversation.follow()
    s.downloads.follow()
}

fun main() = runBlocking {
    val backend = Backend()
    val scope = CoroutineScope(coroutineContext + SupervisorJob())
    val s = TGStore(backend.client, scope)
    val list = s.chats
    val c = s.conversation
    var failures = 0
    fun test(name: String, ok: Boolean, info: Any? = "") {
        if (!ok) failures++
        println((if (ok) "OK " else "FAIL ") + name + " " + info)
    }
    try {
        withTimeout(30000) {
            val oneShot = listOf("send", "send_files", "story_reply", "forward_many", "folder_pin",
                "move_pin", "download_open", "send_video_note", "note_reminder", "window_send")
            (oneShot + "download_status").map { method ->
                async {
                    backend.pause(method, null).resume()
                    val err = runCatching { backend.client.call(method, emptyMap()) }.exceptionOrNull()
                    val read = method == "download_status"
                    test("post-$method", backend.count(method) == (if (read) 2 else 1) &&
                        (if (read) err == null else err is TGClientError.Reconnecting), backend.count(method))
                }
            }.awaitAll()
            fun luminance(value: Int): Double {
                fun channel(shift: Int): Double {
                    val v = ((value ushr shift) and 255) / 255.0
                    return if (v <= .04045) v / 12.92 else ((v + .055) / 1.055).pow(2.4)
                }
                return .2126 * channel(16) + .7152 * channel(8) + .0722 * channel(0)
            }
            var weak = 0
            var lowest = 21.0
            for (shade in 0..255) {
                val bg = (0xff000000L + shade * 0x010101).toInt()
                val a = luminance(bg) + .05
                val b = luminance(tgReadableArgb(0xff34a853.toInt(), bg)) + .05
                val contrast = maxOf(a,b) / minOf(a,b)
                lowest = minOf(lowest, contrast)
                if (contrast < 4.5) weak++
            }
            test("contrast-256", weak == 0, "below=$weak min=$lowest")
            val initial = backend.pause("chats", "null", true)
            val folders = backend.pause("folders", """[{"id":8,"title":"old"}]""")
            owner(s, "A")
            initial.hit.await()
            initial.resume()
            folders.hit.await()
            list.receive(TGEvent("folders", JSONArray("""[{"id":9,"title":"fresh","chats":[7]}]"""), "A"))
            list.selectFolder(9)
            delay(1250)
            folders.resume()
            delay(150)
            test("folders-event", list.state.value.folder == 9L, list.state.value.folder)
            val retried = withTimeoutOrNull(2100) { list.state.first { it.loaded } } != null
            test("cold-retry", retried, backend.count("chats"))
            if (!retried) list.refresh()
            list.state.first { it.loaded && it.folders.isNotEmpty() }

            val delayed = backend.pause("chats", """[{"id":7,"name":"old"}]""")
            val pull = async { list.refresh() }
            delayed.hit.await()
            list.receive(TGEvent("chat", JSONObject("""{"id":7,"name":"fresh"}"""), "A"))
            delayed.resume()
            pull.await()
            test("event-before-http", list.state.value.chat(7)?.name == "fresh", list.state.value.chat(7)?.name)
            val lateArchive = backend.pause("archived", """[{"id":11,"name":"gone"}]""")
            val opening = async { list.loadArchived() }
            lateArchive.hit.await()
            list.closeArchive()
            lateArchive.resume()
            opening.await()
            test("archive-disposed", list.state.value.archived == null)

            val row = TGChat(7, "fake", pinFolder = 9)
            val pin = backend.pause("folder_pin", """[{"id":22,"title":"owner-A"}]""")
            val pending = async { list.pin(row, true) }
            pin.hit.await()
            owner(s, "B")
            list.state.first { it.account == "B" && it.loaded && it.folders.isNotEmpty() }
            pin.resume()
            pending.await()
            test("folder-account", list.state.value.folders.single().id == 9L, list.state.value.folders.single().id)
            test("list-bound", backend.bindings["chats"] == "B" && backend.bindings["folder_pin"] == "A")

            val earlier = backend.count("download_open")
            s.downloads.open(TGDownload("old", "A", state="ready"), "save_gallery")
            test("download-account", backend.count("download_open") == earlier)
            fun job(id: Int, attempt: Int, revision: Int, state: String) = JSONObject().put("id","j$id")
                .put("peer",7).put("message_id",id).put("account","B").put("state",state)
                .put("revision",revision).put("attempt",attempt)
            fun push(item: JSONObject) = s.downloads.update(JSONObject().put("account","B")
                .put("revision",item.getInt("revision")).put("items",JSONArray().put(item)))
            val baseline = backend.count("download_open")
            val slow = backend.pause("download_start", job(1,1,1,"queued").toString())
            val saving = async { s.downloads.start(7, TGMessage(1), "save_gallery", false) }
            slow.hit.await()
            push(job(1,2,5,"ready"))
            slow.resume()
            saving.await()
            delay(150)
            test("late-start-after-retry", backend.count("download_open") == baseline)
            val then = backend.count("download_open")
            backend.pause("download_start", job(2,1,6,"queued").toString()).resume()
            s.downloads.start(7, TGMessage(2), "save", false)
            push(job(2,1,7,"ready"))
            push(job(2,1,7,"ready"))
            delay(150)
            test("one-open-same-attempt", backend.count("download_open") == then + 1)
            test("open-attempt", JSONObject(backend.bodies.getValue("download_open")).optInt("attempt") == 1)
            val first = TGForumTopic(1, "one")
            val second = TGForumTopic(2, "two")
            c.open(7, first)
            c.state.first { !it.loading }
            c.edited("first")
            val sending = backend.pause("send", "null", true)
            val send1 = async { c.submit() }
            sending.hit.await()
            c.open(7, second)
            c.state.first { !it.loading }
            c.edited("other-topic")
            sending.resume()
            send1.await()
            test("draft-topic", c.state.value.composerText == "other-topic", c.state.value.composerText)
            c.edited("old")
            val sending2 = backend.pause("send", "null", true)
            val send2 = async { c.submit() }
            sending2.hit.await()
            c.edited("n")
            c.edited("new")
            sending2.resume()
            send2.await()
            test("draft-edited", c.state.value.composerText == "new", c.state.value.composerText)
            // The restored candidate exposes a separate recovery button. Use reflection so
            // this same test also executes to completion against the original revision.
            val queue = c.state.value.javaClass.methods.find { it.name == "getUnsent" }
            val previous = (queue?.invoke(c.state.value) as? List<*>)?.singleOrNull()
            val resume = c.javaClass.methods.find { it.name == "resumeUnsent" }
            if (previous != null) resume?.invoke(c, previous)
            test("resume-occupied", previous != null && c.state.value.composerText == "new")
            c.edited("")
            if (previous != null) resume?.invoke(c, previous)
            test("resume-empty", previous != null && c.state.value.composerText == "old" &&
                (queue?.invoke(c.state.value) as? List<*>)?.isEmpty() == true)
            c.edited("retry me")
            backend.pause("send", "null", true).resume()
            test("draft-untouched", !c.submit() && c.state.value.composerText == "retry me")
            // The previous topic saves its final draft asynchronously. Hold that save while
            // opening comments on a different channel and count only writes to the channel.
            c.edited("closing topic")
            val closingDraft = backend.pause("draft", "{}")
            c.close()
            val delayedDiscussion = backend.pause("comments", """{"peer":200}""")
            c.openComments(100L, 22L, "channel")
            delayedDiscussion.hit.await()
            closingDraft.hit.await()
            val previousDraft = JSONObject(backend.bodies.getValue("draft"))
            test("closing-draft-target", previousDraft.optLong("peer") == 7L && previousDraft.optLong("thread_root") == 2L)
            closingDraft.resume()
            c.edited("do not send to channel")
            c.reply(22L)
            test("unresolved-thread", !c.state.value.composes && c.state.value.replyTo == null &&
                !c.state.value.composesAttachments && c.state.value.composerText.isEmpty() && !c.submit())
            delayedDiscussion.resume()
            c.state.first { !it.loading }
            test("invalid-thread", c.state.value.openFailed && !c.state.value.composes &&
                 !c.submit() && backend.count("send", 100L) == 0 && backend.count("draft", 100L) == 0)
            backend.pause("comments", """{"peer":200,"root_id":8,"messages":[]}""").resume()
            c.retryOpen()
            c.state.first { !it.loading }
            test("resolved-thread", c.state.value.composes && c.state.value.peer == 200L && c.state.value.threadRoot == 8L)
            c.close()
            backend.pause("open", """{"messages":[{"id":4}],"can_send":false}""").resume()
            c.open(7)
            c.state.first { !it.loading }
            c.reply(4L)
            test("read-only-reply", !c.state.value.composes && c.state.value.replyTo == null)
            val middle = backend.pause("context", """[{"id":10}]""")
            val oldJump = async { c.jump(10L) }
            middle.hit.await()
            c.jump(4L)
            middle.resume()
            oldJump.await()
            test("newest-jump", c.state.value.focus == 4L && c.state.value.message(10L) == null)
            val again = backend.pause("context", """[{"id":20}]""")
            val oldSession = async { c.jump(20L) }
            again.hit.await()
            c.close()
            backend.pause("open", """{"messages":[{"id":5}]}""").resume()
            c.open(7)
            c.state.first { !it.loading }
            again.resume()
            oldSession.await()
            test("reopened-jump", c.state.value.focus != 20L && c.state.value.message(20L) == null)
            c.close()
            val windows = s.windows
            windows.follow()
            val openingWindow = backend.pause("window_open", """{"can_send":true,"messages":[{"id":1},{"id":2},{"id":3}]}""")
            val loadingWindow = async { windows.open(row) }
            openingWindow.hit.await()
            fun event(kind: String, data: String) = windows.receive(TGEvent(kind, JSONObject(data).put("peer",7), "B"))
            event("message", """{"message":{"id":4}}""")
            event("edit", """{"message":{"id":2,"text":"edited","protected":true}}""")
            event("delete", """{"ids":[3]}""")
            event("header", """{"can_send":false}""")
            openingWindow.resume()
            loadingWindow.await()
            val held = windows.state.value.items.single()
            test("window-merge", held.messages.map { it.id } == listOf(1L,2L,4L) &&
                 held.messages[1].protected && held.messages[1].body == "edited", held.messages.map { it.id })
            windows.edit(7L, "read-only")
            test("window-read-only", !held.composes && windows.state.value.items.single().draft.text.isEmpty())
            event("header", """{"can_send":true}""")
            test("window-permission", windows.liveWindow(held)?.composes == true)
            event("delete", """{"ids":[2]}""")
            test("window-deleted", windows.liveWindow(held)?.messages?.none { it.id == 2L } == true)
            windows.close(7L)
            test("window-disposed", windows.liveWindow(held) == null)
            val incoming = JSONObject("""{"token":"test","state":"incoming","peer":1}""")
            val calls = s.calls
            val callState = backend.pause("call_state", "{}")
            calls.follow()
            callState.hit.await()
            calls.receive(TGEvent("native_call", incoming, "B"))
            callState.resume()
            withTimeout(2000) { while (backend.count("group_call_state") == 0) delay(10) }
            test("incoming-before-refresh", calls.state.value.call != null)
            delay(100)
            val groupState = backend.pause("group_call_state", "{}")
            val refreshing = async { calls.refresh() }
            groupState.hit.await()
            calls.receive(TGEvent("group_call", incoming, "B"))
            groupState.resume()
            refreshing.await()
            test("group-before-refresh", calls.state.value.group != null)
            val beforeGroups = backend.count("group_call_state")
            backend.pause("call_state", "null", true).resume()
            calls.refresh()
            test("group-after-private-failure", backend.count("group_call_state") > beforeGroups)
            // The chat's bar must not wait for account-wide reactions. An older pinned
            // lookup must never displace a bar already refreshed by a newer action.
            val startChoices = backend.count("default_reaction_choices")
            val heldChoices = backend.pause("default_reaction_choices", """{"quick":["🔥","❤"],"current":"🔥"}""")
            backend.pause("open", """{"messages":[{"id":11}]}""").resume()
            backend.pause("pinned", """[{"id":11}]""").resume()
            c.open(901L)
            heldChoices.hit.await()
            val bar = withTimeoutOrNull(1700) { c.state.first { it.pinned.firstOrNull()?.id == 11L } }
            heldChoices.resume()
            test("pinned-before-reactions", bar != null)
            c.state.first { it.doubleTapReaction == "🔥" }
            val latePin = backend.pause("pinned", """[{"id":12}]""")
            val previousPin = async { c.loadPinned() }
            latePin.hit.await()
            backend.pause("pinned", """[{"id":13}]""").resume()
            c.loadPinned()
            latePin.resume()
            previousPin.await()
            test("pin-no-rebound", c.state.value.pinned.single().id == 13L && backend.bindings["pinned"] == "B")
            for (id in 902L..906L) {
                backend.pause("pinned", """[{"id":$id}]""").resume()
                c.open(id)
                c.state.first { it.pinned.firstOrNull()?.id == id }
                check(c.state.value.doubleTapReaction == "🔥")
            }
            test("reused-defaults", backend.count("default_reaction_choices") - startChoices == 1)
            c.close()
            val split = TGSplitMemory()
            split.park(TGSplitTarget(row, topic=second), list.state.value, s)
            test("split-same", split.take(list.state.value, s)?.topic?.id == 2L)
            split.park(TGSplitTarget(row), list.state.value, s)
            owner(s, "C")
            backend.pause("default_reaction_choices", """{"quick":["❤"],"current":"❤"}""").resume()
            c.open(901L)
            test("defaults-account", c.state.value.doubleTapReaction != "🔥")
            c.state.first { it.doubleTapReaction == "❤" }
            c.close()
            test("split-switch", split.take(list.state.value, s) == null)
            for (ms in listOf(1L, 59999L, 60000L, 60001L, 61000L, 120001L, 2147483647L)) {
                val parts = tgStoryParts(ms)
                check(parts.first().first == 0L && parts.last().last == ms - 1 &&
                    parts.all { it.last - it.first in 0..59999L } && parts.zipWithNext().all { it.first.last + 1 == it.second.first })
            }
            test("story-parts-7", true)
            list.state.first { it.account == "C" && it.loaded }
            val cold = backend.pause("chats", """[{"id":7,"name":"old"}]""")
            owner(s, "D")
            cold.hit.await()
            list.receive(TGEvent("chat", JSONObject("""{"id":7,"name":"fresh"}"""), "D"))
            val fresh = backend.pause("chats", """[{"id":7,"name":"fresh"},{"id":8,"name":"other"}]""")
            fresh.resume()
            cold.resume()
            val done = withTimeoutOrNull(2600) { list.state.first { it.loaded } }
            test("cold-event", done?.chat(7)?.name == "fresh" && done.chat(8) != null, done?.chat(7)?.name)
        }
    } finally { scope.cancel(); backend.close() }
    check(failures == 0) { "$failures regression(s)" }
}
'''

class AndroidRevision(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(suite.native.kotlin_toolchain(), 'Kotlin compiler not in Gradle cache')
    async def test_real_models(self):
        with tempfile.TemporaryDirectory() as work:
            cp = await suite.AndroidStore().compile_store(work, PROGRAM)
            proc = await asyncio.create_subprocess_exec(suite.native.kotlin_toolchain()[0], '-cp', cp, 'MainKt')
            self.assertEqual(await asyncio.wait_for(proc.wait(), 45), 0)
