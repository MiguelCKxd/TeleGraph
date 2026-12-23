"""News in Android 4.3. Run the feed model with a deterministic account and no Android device."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class AndroidNews(unittest.TestCase):
    def test_one_format_clock_for_both_designs_and_all_visible_rows(self):
        source = (APP / 'TGNewsViews.kt').read_text(encoding='utf-8')
        self.assertIn('rememberNewsFormat(list, state.settings.expanded)', source)
        self.assertIn('format.pinchY = event.calculateCentroid().y', source)
        self.assertIn('list.requestScrollToItem(anchor.index, -top)', source)
        self.assertIn('if (theme.reduceMotion) {\n            format.progress.snapTo(target)', source)
        self.assertIn('format.progress.animateTo(target', source)
        self.assertIn('layout(width, lerp(shortHeight, longHeight, t))', source)
        self.assertIn('lerp(square, expandedWidth, t)', source)
        self.assertIn('lerp(square, photoHeight, t)', source)
        self.assertNotIn('Crossfade(', source)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_format_anchors_the_readable_or_pinched_post(self):
        # Exercise the actual selection logic with measured list entries, no Android runtime.
        source = (APP / 'TGNewsViews.kt').read_text(encoding='utf-8')
        helper = source[source.index('private fun List<LazyListItemInfo>.newsAnchor'):source.index('private class TGNewsFormat')]
        program = '''
data class LazyListItemInfo(val offset: Int, val size: Int, val contentType: String? = "newsPost")
''' + helper + '''
fun main() {
    val search = LazyListItemInfo(0, 52, null)
    val first = LazyListItemInfo(52, 126)
    val interests = LazyListItemInfo(178, 80, null)
    val next = LazyListItemInfo(258, 240)
    val rows = listOf(search, first, interests, next)
    check(rows.newsAnchor(null, 500, 44) == first)
    check(rows.newsAnchor(355f, 500, 44) == next)
    check(rows.newsAnchor(248f, 500, 44) == next)
    check(rows.newsAnchor(188f, 500, 44) == first)
    check(listOf(search).newsAnchor(null, 500, 44) == null)
    val tall = LazyListItemInfo(-690, 810)
    val below = LazyListItemInfo(120, 110)
    check(listOf(tall, below).newsAnchor(null, 500, 44) == tall)
    val sliver = LazyListItemInfo(-90, 110)
    check(listOf(sliver, first).newsAnchor(null, 500, 44) == first)
    check(listOf(sliver, first).newsAnchor(8f, 500, 44) == sliver)
    check(listOf(tall, below).newsAnchor(121f, 120, 44) == tall)
}
'''
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'NewsFormat.kt'
            runner.write_text(program, encoding='utf-8')
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'NewsFormatKt'], check=True)

    def test_both_layouts_have_a_shared_route_to_the_account_settings(self):
        source = (APP / 'TGNewsViews.kt').read_text(encoding='utf-8')
        self.assertIn('if (!presentation.newsPeerColors)', source)
        self.assertEqual(source.count('theme.newsChannelStyle(store, chat, post, modern'), 2)
        self.assertIn('if (state.showSettings) TGNewsSettingsScreen(store, modern)', source)
        self.assertIn('TGSettingsSheet.News -> key(sheet) { TGNewsSettingsScreen(store, modern, gone)', (
            APP / 'TGSettingsViews.kt').read_text(encoding='utf-8'))
        for key in ('selected', 'translate_to', 'skip_languages', 'folder_ids', 'include_archived'):
            self.assertIn(f'("{key}", ', source)
        self.assertIn('zoom *= event.calculateZoom()', source)
        self.assertIn('if (shift >= threshold) news.more(post)', source)
        self.assertIn('if (shift <= -threshold) news.less(post)', source)
        self.assertIn('if (row.protected) message() else SelectionContainer', source)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires the Kotlin compiler and org.json')
    def test_feed_state_and_outgoing_actions(self):
        # Keep the actual model intact. Only the surrounding shell, peer records and network are fakes.
        chats = (APP / 'TGChats.kt').read_text(encoding='utf-8')
        style = chats[chats.index('data class TGPeerStyle('):chats.index('/** Update already visible rows')]
        program = '''
@file:Suppress("UNUSED_PARAMETER")
package org.tgas.nativeui
import org.json.JSONArray
import org.json.JSONObject
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow

object Unset
''' + style + '''
data class TGChat(val id: Long, val name: String, val kind: String, val photo: String? = null,
                  val color: Int? = null, val peerStyle: TGPeerStyle = TGPeerStyle())
class TGFolder { companion object { fun list(value: Any?) = emptyList<TGFolder>() } }
class TGLinkPreview(url: String, site: String, title: String, summary: String, photo: Boolean)
object TGTextLink { fun browserUrl(value: String) = value.takeIf { it.startsWith("https://") } }
class TGMessage(val id: Long, sender: String, kind: String, visual: Boolean, caption: String,
                date: Long?, val duration: Int?, protected: Boolean)
object TGSettingsSheet { class Confirm(text: String, danger: Boolean, action: () -> Unit) }
object TGClientError { class Core: Exception() }
object TGShareRequest { class Messages(peer: Long, ids: List<Long>) }
fun tgLocale(language: String) = java.util.Locale.ROOT
data class Shell(val account: String? = "A", val revision: Int = 0, val locked: Boolean = false,
                 val language: String = "en", val inlineMedia: Boolean = true)
class Peers { fun chat(id: Long): TGChat? = null }
class Chats { val state = MutableStateFlow(Peers()) }
class TGStore(val scope: CoroutineScope) {
    val state = MutableStateFlow(Shell())
    val newsByAccount = mutableMapOf<String, TGNews>()
    val chats = Chats()
    val client = this
    val api = this
    val sharing = this
    val actions = mutableListOf<String>()
    val reads = mutableListOf<String>()
    var blockPage: CompletableDeferred<Unit>? = null
    var blockSelection: CompletableDeferred<Unit>? = null
    var reject = false
    var shared = false
    fun t(key: String) = key
    fun show(request: TGShareRequest.Messages) { shared = true }
    fun showToast(text: String) {}
    fun forAccount(name: String) = this
    fun launch(work: suspend () -> Unit) { scope.launch(start = CoroutineStart.UNDISPATCHED) { work() } }
    fun resource(path: String, params: Map<String, String>) = path
    fun newsAdEvent(account: String?, section: String, adId: String, clicked: Boolean) {}
    fun newsAction(account: String, section: String, action: String, peer: Long, id: Long): Boolean {
        actions.add("$account/$section/$action/$peer/$id")
        return !reject
    }
    var blockCache: CompletableDeferred<Unit>? = null
    var blockSettings: CompletableDeferred<Unit>? = null
    var cacheReads = 0
    val settingsReads = mutableListOf<Boolean>()
    suspend fun newsKept(account: String, section: String): Any {
        cacheReads++
        blockCache?.await()
        return JSONObject()
    }
    suspend fun newsSettings(account: String, details: Boolean): Any {
        settingsReads.add(details)
        blockSettings?.await()
        return JSONObject()
    }
    suspend fun newsUpdate(account: String, changes: JSONObject): Any {
        if (changes.has("section")) blockSelection?.await()
        check(!reject)
        if (changes.optString("section") == "for_you") changes.put("translate_to", "es")
        return changes
    }
    fun newsHidden(account: String, offset: String, query: String): Any = JSONObject()
    fun row(peer: Long, id: Long, text: String) = JSONObject().put("peer", peer).put("id", id)
        .put("text", text).put("media", "video/mp4").put("duration", 32).put("preview_safe", true)
    fun newsPreview(account: String, peer: Long, id: Long): Any = JSONObject().put("rows",
        JSONArray().put(row(peer, id, "Test")).put(row(peer - 1, id + 1, "Other")))
    suspend fun newsPage(account: String, section: String, cursor: Any, limit: Int, first: Boolean,
                 refresh: Boolean, query: String): Any {
        reads.add("$section/$refresh/$query")
        blockPage?.await()
        return JSONObject().put("status", "ok").put("rows", JSONArray()
            .put(row(-1, 1, "Alpha")).put(row(-1, 2, "Beta")).put(row(-2, 1, "Gamma")))
    }
}

fun main() = runBlocking {
    val tasks = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined)
    try {
        // Warm-up, reconnect, opening News and opening detailed settings simultaneously.
        val busy = TGStore(tasks)
        val feed = TGNews.feed(busy)
        val cache = CompletableDeferred<Unit>().also { busy.blockCache = it }
        val preferences = CompletableDeferred<Unit>().also { busy.blockSettings = it }
        val warm = launch { TGNews.warm(busy) }
        withTimeout(2000) { while (busy.cacheReads == 0 || busy.settingsReads.isEmpty()) yield() }
        val visits = List(8) { launch { feed.appear() } }
        repeat(8) { TGNews.resume(busy) }
        val details = List(3) { launch { feed.syncSettings(details = true) } }
        repeat(3) { yield() }
        check(busy.cacheReads == 1 && busy.settingsReads == listOf(false))
        preferences.complete(Unit)
        cache.complete(Unit)
        (visits + details + warm).joinAll()
        check(busy.settingsReads == listOf(false,true) && busy.cacheReads == 1)
        check(busy.reads.size == 1 && feed.state.value.page.items.size == 3)
        check(feed.state.value.settings.details && !feed.state.value.page.loading)
        // No time-based cache. A later visit still asks for current settings.
        feed.appear()
        check(busy.settingsReads.size == 3 && busy.reads.size == 1)
        val store = TGStore(tasks)
        val news = TGNews.feed(store)
        store.openNewsSettings()
        check(news.state.value.showSettings)
        news.appear()
        news.synchronize(JSONObject().put("selected", JSONArray().put(7)).put("categories",
            JSONArray().put(JSONObject().put("id", 7).put("title", "Test").put("emoji_id", "995662"))))
        news.synchronize(JSONObject().put("expanded", false))
        val options = news.state.value.settings
        check(!options.expanded && options.selected == setOf(7) && options.categories.single().document == "995662")
        check(news.change("skip_languages", JSONArray().put("en")))
        check(news.state.value.settings.excludedLanguages == setOf("en"))
        store.reject = true
        check(!news.change("expanded", true) && !news.state.value.settings.expanded && !news.state.value.saving)
        store.reject = false
        fun visible() = news.state.value.visible(store::t).items.map { (it as TGNewsItem.Post).post }
        val raw = store.row(-101, 42, "Coloured").put("color", 2)
            .put("peer_style", JSONObject().put("color", 9).put("dark", JSONArray().put("#cee4ff")))
        val channel = news.chat(TGNewsPost.from(raw)!!)
        check(channel.color == 2 && channel.peerStyle.color == 9 && channel.peerStyle.dark == listOf("#cee4ff"))
        val post = visible().first()
        check(post.viewable?.duration == 32 && post.copy(previewSafe = false).viewable == null)
        check(news.preview(post).single().peer == post.peer && store.actions.isEmpty())
        news.share(post.copy(protected = true))
        check(!store.shared)
        news.search("bEtA")
        check(visible().single().id == 2L)
        news.search("")
        check(store.reads == listOf("added/false/") && visible().size == 3)
        news.less(post)
        val cancelled = news.state.value.pending!!
        news.undo(cancelled)
        news.commit(cancelled)
        check(store.actions.isEmpty() && visible().size == 3)
        news.less(post)
        val hide = news.state.value.pending!!
        news.commit(hide, true)
        news.commit(hide)
        check(visible().single().peer == -2L && store.actions.single() == "A/added/hide_channel/-1/0")
        check(news.restore(post.peer) && visible().size == 3)
        store.reject = true
        news.less(post)
        news.commit(news.state.value.pending!!)
        check(visible().size == 3)
        store.reject = false
        news.less(post)
        news.commit(news.state.value.pending!!)
        check(visible().map { it.key } == listOf("-1/2", "-2/1"))
        store.blockSelection = CompletableDeferred()
        val choose = launch { news.choose("for_you") }
        withTimeout(2000) { while (store.reads.last() != "for_you/false/") yield() }
        check(!choose.isCompleted && news.state.value.section == "for_you" && visible().size == 2)
        store.blockSelection!!.complete(Unit)
        choose.join()
        check(visible().size == 2 && store.reads.count { it == "for_you/false/" } == 2)
        store.blockPage = CompletableDeferred()
        val reload = launch(start = CoroutineStart.UNDISPATCHED) { news.refresh() }
        check(news.state.value.page.loading && visible().size == 2)
        store.blockPage!!.complete(Unit)
        reload.join()
        check(!news.state.value.page.loading && visible().size == 2)
        check(store.reads.takeLast(2) == listOf("for_you/false/", "for_you/true/"))
        news.search("alpha")
        // A request is recorded before its response is applied. Wait for the
        // search page itself to finish before checking the filtered posts.
        withTimeout(2000) { while (news.state.value.page.first || news.state.value.page.loading) delay(10) }
        check(store.reads.last() == "for_you/false/alpha")
        // The rejected post stays out of recommendations and server search too. Hide its
        // channel from this search, then verify both cached sections without any reload.
        check(visible().map { it.key } == listOf("-1/2", "-2/1"))
        news.less(visible().first())
        news.commit(news.state.value.pending!!, channel = true)
        check(visible().single().peer == -2L)
        news.search("")
        check(news.state.value.page.items.size == 3 && store.reads.size == 5)
        check(visible().single().peer == -2L)
        news.choose("added")
        check(visible().single().peer == -2L && store.reads.size == 5)
        news.search("beta")
        check(visible().isEmpty())
        check(news.restore(post.peer))
        check(visible().single().key == "-1/2")
        news.search("")
        check(visible().map { it.key } == listOf("-1/2", "-2/1"))
        store.state.value = Shell(account = "B")
        val count = store.actions.size
        news.more(post)
        news.share(post)
        check(!store.shared && !news.change("expanded", true) && store.actions.size == count)
        check(!TGNews.feed(store).state.value.showSettings && TGNews.feed(store).state.value.page.items.isEmpty())
    } finally { tasks.cancel() }
}
'''
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'NewsChecks.kt'
            runner.write_text(program, encoding='utf-8')
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, runner, APP / 'TGNews.kt'],
                           check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.NewsChecksKt'], check=True)
