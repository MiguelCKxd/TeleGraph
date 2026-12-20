// 4.0 phase 3h: stickers and custom emoji over the native chat on Android, as app.js stickerPicker
// (the composer's picker: packs, recent, favourites and search; send a sticker, put a custom emoji in
// the text), packView («View pack», «Save pack») and the custom emoji reactions of reactionPicker.
// What they show and hold, without Compose (TGStickerViews.kt draws them); as native/ios/App/TGStickers.swift.
package org.tgas.nativeui

import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject

/** A document's id as the core writes it (a string, or a number in older answers); null when there is none. */
private fun documentId(value: Any?): String? = when (value) {
    null, JSONObject.NULL -> null
    is String -> value.takeIf { it.isNotEmpty() }
    is Number -> value.toLong().toString()
    else -> null
}

/** A sticker or custom emoji the core can send or show by its id (Core.remember_documents), or a standard
 *  emoji among the recently used ones ([standard]: no id, it goes in as text). */
data class TGStickerDoc(val docId: String?, val emoji: String, val standard: Boolean = false) {
    companion object {
        fun from(value: Any?): TGStickerDoc? {
            val item = value as? JSONObject ?: return null
            val emoji = if (item.isNull("emoji")) "" else item.optString("emoji")
            val standard = item.optBoolean("standard")
            val id = documentId(item.opt("id"))
            if (id == null && (!standard || emoji.isEmpty())) return null
            return TGStickerDoc(id, emoji, standard)
        }

        fun list(value: Any?): List<TGStickerDoc> {
            val rows = value as? JSONArray ?: return emptyList()
            return (0 until rows.length()).mapNotNull { from(rows.opt(it)) }
        }
    }
}

/** A pack of stickers or of custom emoji (Core.pack_json). */
data class TGStickerPack(val id: String, val title: String, val count: Int, val emoji: Boolean,
                         val cover: String? = null, val shortName: String = "") {
    val link: String? get() = shortName.takeIf { it.isNotBlank() && it.all { c ->
        c in 'A'..'Z' || c in 'a'..'z' || c in '0'..'9' || c == '_'
    } }?.let { "https://t.me/" + (if (emoji) "addemoji/" else "addstickers/") + it }

    companion object {
        fun from(value: Any?): TGStickerPack? {
            val item = value as? JSONObject ?: return null
            val id = documentId(item.opt("id")) ?: return null
            return TGStickerPack(id, if (item.isNull("title")) "" else item.optString("title"), item.optInt("count"),
                item.optBoolean("emoji"), (item.opt("cover") as? String)?.takeIf { it.isNotBlank() },
                item.opt("short_name") as? String ?: "")
        }

        fun list(value: Any?): List<TGStickerPack> {
            val rows = value as? JSONArray ?: return emptyList()
            return (0 until rows.length()).mapNotNull { from(rows.opt(it)) }
        }
    }
}

/** A pack as «View pack» shows it: whether it is saved and everything in it. */
data class TGPackInfo(val pack: TGStickerPack, val installed: Boolean, val documents: List<TGStickerDoc>)

/** A custom emoji reaction: its document's id, all digits (app.js reactionEmoji). */
fun tgCustomReaction(value: String): Boolean = value.isNotEmpty() && value.all { it in '0'..'9' }

/** A custom emoji in the composer (app.js state.customEmoji): its document, its emoji and where it starts
 *  in the text, in UTF-16 units (as Kotlin's strings and the text field count). */
data class TGDraftEmoji(val id: String, val alt: String, val at: Int) {
    companion object {
        /** Incoming document and fallback pairs are in reading order, unlike draft spans. */
        fun placed(pairs: JSONArray?, text: String): List<TGDraftEmoji> {
            if (pairs == null || pairs.length() == 0) return emptyList()
            var start = 0
            return (0 until pairs.length()).mapNotNull { index ->
                val pair = pairs.optJSONArray(index) ?: return@mapNotNull null
                val id = pair.optString(0).takeIf { it.toLongOrNull() != null } ?: return@mapNotNull null
                val alt = pair.opt(1) as? String ?: return@mapNotNull null
                if (alt.isEmpty()) return@mapNotNull null
                val at = text.indexOf(alt, start)
                if (at < 0) return@mapNotNull null
                start = at + alt.length
                TGDraftEmoji(id, alt, at)
            }
        }

        /** Where they are once [old] became [new] (app.js updateDraftEmoji): those before the change stay,
         *  those after it move with it, those it touched are gone. */
        fun follow(list: List<TGDraftEmoji>, old: String, new: String): List<TGDraftEmoji> {
            if (list.isEmpty() || old == new) return list
            var prefix = 0
            while (prefix < old.length && prefix < new.length && old[prefix] == new[prefix]) prefix++
            var oldEnd = old.length
            var newEnd = new.length
            while (oldEnd > prefix && newEnd > prefix && old[oldEnd - 1] == new[newEnd - 1]) {
                oldEnd--
                newEnd--
            }
            return list.mapNotNull { item ->
                when {
                    item.at + item.alt.length <= prefix -> item
                    item.at >= oldEnd -> item.copy(at = item.at + newEnd - oldEnd)
                    else -> null
                }
            }
        }

        /** Where they are once [alt] went in at [place]: those after it move, one it fell inside is gone. */
        fun inserted(list: List<TGDraftEmoji>, place: Int, alt: String): List<TGDraftEmoji> = list.mapNotNull { item ->
            when {
                item.at + item.alt.length <= place -> item
                item.at >= place -> item.copy(at = item.at + alt.length)
                else -> null
            }
        }

        /** Those [text] still holds, as the core takes them (app.js draftContents): [start, end, id, alt] in
         *  code points, in order. */
        fun spans(list: List<TGDraftEmoji>, text: String): JSONArray {
            val found = list.filter { item ->
                item.alt.isNotEmpty() && item.at >= 0 && item.at + item.alt.length <= text.length &&
                    text.regionMatches(item.at, item.alt, 0, item.alt.length)
            }.map { item ->
                val start = text.codePointCount(0, item.at)
                start to JSONArray().put(start).put(start + item.alt.codePointCount(0, item.alt.length)).put(item.id).put(item.alt)
            }
            return JSONArray(found.sortedBy { it.first }.map { it.second })
        }

        /** A draft's custom emoji as the core keeps them ([start, end, id, alt] in code points), placed in [text]. */
        fun list(value: Any?, text: String): List<TGDraftEmoji> {
            val rows = value as? JSONArray ?: return emptyList()
            val points = text.codePointCount(0, text.length)
            return (0 until rows.length()).mapNotNull { index ->
                val span = rows.optJSONArray(index) ?: return@mapNotNull null
                val start = span.optInt(0, -1)
                val id = documentId(span.opt(2)) ?: return@mapNotNull null
                val alt = if (span.isNull(3)) "" else span.optString(3)
                if (start < 0 || start > points || alt.isEmpty()) null
                else TGDraftEmoji(id, alt, text.offsetByCodePoints(0, start))
            }
        }
    }
}

/** What the picker's chooser offers (app.js stickerPicker options): the search's results, the recent
 *  stickers, the favourite ones, the recent emoji (standard and custom) and each pack. */
sealed class TGStickerChoice {
    data object Results : TGStickerChoice()
    data object Recent : TGStickerChoice()
    data object Gifs : TGStickerChoice()
    data object Favourites : TGStickerChoice()
    data object Reactions : TGStickerChoice()
    data object RecentEmoji : TGStickerChoice()
    data class Pack(val pack: TGStickerPack) : TGStickerChoice()

    /** What `sticker_documents` asks for (nothing: the recent stickers). */
    val request: Any
        get() = when (this) {
            Results, Reactions, Recent -> Unset
            Gifs -> "gifs"
            Favourites -> "favourites"
            RecentEmoji -> "recent_emoji"
            is Pack -> pack.id
        }

    fun label(store: TGStore): String = when (this) {
        Reactions -> store.t("Reactions")
        Results -> store.t("Search results")
        Recent, RecentEmoji -> store.t("Recent")
        Gifs -> "GIF"
        Favourites -> store.t("Favorites")
        is Pack -> pack.title
    }
}

data class TGStickerPickerState(
    /** «Custom emoji» (true) or «Stickers». */
    val custom: Boolean,
    val gifs: Boolean = false,
    val choices: List<TGStickerChoice> = emptyList(),
    val chosen: Int = 0,
    val documents: List<TGStickerDoc> = emptyList(),
    val status: String = "",
    /** «More»: the search has another page. */
    val more: Boolean = false,
    val query: String = "",
    /** 5.1: the last request failed: the sheet offers to try again. */
    val failed: Boolean = false,
) {
    val choice: TGStickerChoice? get() = choices.getOrNull(chosen)
}

/** The picker's state (app.js stickerPicker): the tab, the chooser, what shows and the search. [scope]
 *  waits for typing to pause; the sheet's own, so it ends with it. */
class TGStickerPicker(private val store: TGStore, custom: Boolean, private val scope: CoroutineScope,
                      private val reactions: List<TGStickerDoc>? = null) {
    private val mutable = MutableStateFlow(TGStickerPickerState(custom, status = store.t("Cargando...")))
    val state: StateFlow<TGStickerPickerState> = mutable.asStateFlow()
    private var packs: List<TGStickerPack> = emptyList()
    private var results: List<TGStickerDoc> = emptyList()
    private var next: Any? = null
    private var packsLoaded = false
    /** Each request's number: an answer that is not the latest one changes nothing. */
    private val version = AtomicInteger()
    private var timer: Job? = null

    private val owner = store.state.value.account
    private val revision = store.state.value.revision
    private val api = (owner?.let { store.client.forAccount(it) } ?: store.client).api
    internal var continuous = false
    internal fun current(): Boolean {
        val state = store.state.value
        return state.revision == revision && state.account == owner && !state.locked
    }

    /** The keyboard requests only sections in the viewport. The editor keeps its
     * existing single-pack chooser, including the automatic first nonempty page. */
    internal suspend fun page(choice: TGStickerChoice): List<TGStickerDoc> {
        check(current())
        if (choice == TGStickerChoice.Reactions) return reactions.orEmpty().distinct()
        val docs = TGStickerDoc.list(api.stickerDocuments(pack = choice.request)).distinct()
        check(current())
        return if (reactions == null) docs else docs.filter { !it.standard || it in reactions }
    }

    internal suspend fun clearRecent() {
        check(current() && owner != null)
        val result = api.stickerManage(action = "clear_recent", account = owner, custom = mutable.value.custom)
        check((result as? JSONObject)?.optBoolean("ok") == true)
    }

    internal suspend fun refresh() {
        timer?.cancel()
        results = emptyList()
        next = null
        mutable.update { TGStickerPickerState(it.custom, it.gifs, status = store.t("Cargando...")) }
        start()
    }

    /** The tab's packs, then the first choice (the recent ones). */
    suspend fun start() {
        val mine = version.incrementAndGet()
        val custom = mutable.value.custom
        if (mutable.value.gifs) {
            packsLoaded = true
            packs = emptyList()
            options(packs, searching = false)
            return change()
        }
        packsLoaded = false
        mutable.update { it.copy(status = store.t("Cargando..."), failed = false) }
        if (continuous || reactions != null) {
            options(emptyList(), searching = false)
            if (!continuous && reactions != null) display(reactions)
        }
        val list = runCatching { api.stickerPacks(custom = custom) }.getOrElse {
            if (it is kotlinx.coroutines.CancellationException) throw it
            if (mine == version.get()) mutable.update { s -> s.copy(status = store.t("Search failed."), failed = true) }
            return
        }
        if (mine != version.get()) return
        packsLoaded = true
        packs = TGStickerPack.list(list).distinctBy { it.id }
        options(packs, searching = false)
        if (continuous) mutable.update { it.copy(status = "") } else change()
    }

    /** «Custom emoji» or «Stickers»: the other tab, from its start. */
    suspend fun show(custom: Boolean, gifs: Boolean = false) {
        if (custom == mutable.value.custom && gifs == mutable.value.gifs) return
        timer?.cancel()
        results = emptyList()
        next = null
        mutable.update { TGStickerPickerState(custom, gifs = gifs, status = store.t("Cargando...")) }
        start()
    }

    private fun options(list: List<TGStickerPack>, searching: Boolean) {
        val custom = mutable.value.custom
        val first = when {
            searching -> listOf(TGStickerChoice.Results)
            mutable.value.gifs -> listOf(TGStickerChoice.Gifs)
            reactions != null -> listOf(TGStickerChoice.Reactions, TGStickerChoice.RecentEmoji)
            custom -> listOf(TGStickerChoice.RecentEmoji)
            else -> listOf(TGStickerChoice.Recent, TGStickerChoice.Favourites)
        }
        mutable.update { it.copy(choices = first + list.distinctBy { pack -> pack.id }.map { pack -> TGStickerChoice.Pack(pack) }, chosen = 0) }
    }

    private fun display(docs: List<TGStickerDoc>, more: Boolean = false) = mutable.update {
        val values = if (reactions == null) docs else docs.filter { !it.standard || it in reactions }
        val key = if (it.gifs) "GIF" else if (reactions != null) "Reactions" else if (it.custom) "Custom emoji" else "Stickers"
        it.copy(documents = values, more = more, status = values.size.toString() + " · " + store.t(key), failed = false)
    }

    /** 5.1: what failed, asked for again: the tab's packs, the search or what is chosen. */
    suspend fun retry() {
        val now = mutable.value
        when {
            continuous && now.query.isNotBlank() -> runSearch(page = false)
            continuous || !packsLoaded -> start()
            now.choice == TGStickerChoice.Results && now.query.isNotBlank() -> runSearch(page = false)
            else -> change()
        }
    }

    suspend fun choose(index: Int) {
        if (index !in mutable.value.choices.indices) return
        mutable.update { it.copy(chosen = index) }
        change()
    }

    private suspend fun change() {
        val now = mutable.value
        val choice = now.choice ?: return display(emptyList())
        if (choice == TGStickerChoice.Reactions) {
            version.incrementAndGet()
            return display(reactions.orEmpty())
        }
        if (choice == TGStickerChoice.Results && now.query.isNotBlank()) return display(results, more = next != null)
        val mine = version.incrementAndGet()
        mutable.update { it.copy(status = store.t("Cargando..."), more = false, failed = false) }
        val answer = runCatching { api.stickerDocuments(pack = choice.request) }.getOrElse {
            if (it is kotlinx.coroutines.CancellationException) throw it
            if (mine == version.get()) mutable.update { s -> s.copy(status = store.t("Search failed."), failed = true) }
            return
        }
        if (mine != version.get()) return
        val docs = TGStickerDoc.list(answer)
        // Nothing used yet: the first pack instead of an empty page.
        if (reactions == null && docs.isEmpty() && choice == TGStickerChoice.RecentEmoji && now.choices.size > 1) {
            mutable.update { it.copy(chosen = 1) }
            return change()
        }
        display(docs)
    }

    /** The search field changed: it searches once typing pauses (app.js: 350 ms). */
    fun search(text: String) {
        if (text == mutable.value.query) return
        version.incrementAndGet()
        mutable.update {
            if (continuous) it.copy(query = text, more = false, choices = emptyList(), documents = emptyList(),
                status = store.t("Cargando..."), failed = false)
            else it.copy(query = text, more = false)
        }
        timer?.cancel()
        timer = scope.launch {
            delay(350)
            runSearch(page = false)
        }
    }

    /** The search's first page, or ([page]) the next one after what shows. */
    suspend fun runSearch(page: Boolean) {
        val value = mutable.value.query.trim()
        if (value.isEmpty()) {
            results = emptyList()
            next = null
            if (continuous && !packsLoaded) return start()
            options(packs, searching = false)
            if (continuous && !mutable.value.gifs) return mutable.update { it.copy(status = "") }
            return change()
        }
        val mine = version.incrementAndGet()
        mutable.update { it.copy(status = store.t("Cargando..."), failed = false) }
        val found = runCatching {
            api.stickerSearch(query = value, custom = if (mutable.value.gifs) "gifs" else mutable.value.custom,
                offset = if (page) next ?: 0 else if (mutable.value.gifs) "" else 0) as? JSONObject
        }.getOrElse {
            if (it is kotlinx.coroutines.CancellationException) throw it
            null
        }
        if (mine != version.get()) return
        if (found == null) return mutable.update { it.copy(status = store.t("Search failed."), failed = true) }
        val docs = TGStickerDoc.list(found.opt("documents"))
        results = if (page) (results + docs).distinctBy { it.docId ?: it.emoji } else docs
        next = found.opt("next")?.takeIf { it is Number || it is String && it.isNotBlank() }
        if (!page) options(TGStickerPack.list(found.opt("packs")), searching = true)
        display(results, more = next != null)
    }

    /** The sheet is going: no answer on its way changes anything any more. */
    fun stop() {
        timer?.cancel()
        version.incrementAndGet()
    }
}
