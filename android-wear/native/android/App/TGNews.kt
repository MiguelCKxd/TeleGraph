// 4.0 phase 3r: «Noticias» (news.js): Telegram's two feeds, «Añadidos» (the posts of the channels this account
// follows, in pages from the newest) and «Para ti» (recommended ones), each with the sponsored posts Telegram
// places between them. A post opens in its channel at that message. A sponsored post counts as seen once it is
// wholly on the screen, and its link asks first. «Mostrar en Apple TV» is the iOS app's alone. No Compose here:
// the JVM test runs it; TGNewsViews.kt draws it in both designs. As native/ios/App/TGNews.swift.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import org.json.JSONArray
import org.json.JSONObject
import java.net.URI

/** One post of a feed (news_feed._posts). */
data class TGNewsPost(
    val peer: Long,
    val id: Long,
    val channel: String,
    val text: String,
    /** "photo", a MIME type, "attachment" or "" (nothing attached). */
    val media: String,
    /** Its picture may be shown (not a spoiler, not protected). */
    val previewSafe: Boolean,
    val date: Double,
    /** 4.1: the blurred preview Telegram sends with the post (a tiny JPEG, base64), shown until its picture loads. */
    val preview: String? = null,
    val duration: Int = 0,
    val views: Long = 0,
    val unread: Boolean = false,
    val original: String = "",
    val protected: Boolean = false,
    val link: TGLinkPreview? = null,
    val color: Int? = null,
    val peerStyle: TGPeerStyle = TGPeerStyle(),
) {
    val key: String get() = "$peer/$id"

    /** 4.0.2: the photo or video as the viewer takes it (it fetches /media by the channel and the post's id). */
    val viewable: TGMessage?
        get() = if (!previewSafe || !(photo || video)) null else TGMessage(id = id, sender = channel,
            kind = if (photo) "image" else "video", visual = true, caption = text,
            date = if (date > 0) date.toLong() else null, duration = duration.takeIf { it > 0 }, protected = protected)
    val photo: Boolean get() = media == "photo" || media.startsWith("image/")
    val video: Boolean get() = media.startsWith("video/")
    /** What is attached, in words: «Foto», «Vídeo», «Audio» or «Archivo». */
    val mediaLabel: String?
        get() = when {
            media.isEmpty() -> null
            photo -> "Foto"
            video -> "Vídeo"
            media.startsWith("audio/") -> "Audio"
            else -> "Archivo"
        }

    companion object {
        fun from(item: JSONObject?): TGNewsPost? {
            if (item == null || item.opt("peer") !is Number || item.opt("id") !is Number) return null
            val id = item.optLong("id")
            if (id <= 0) return null
            fun text(name: String) = if (item.isNull(name)) "" else item.optString(name)
            return TGNewsPost(
                peer = item.optLong("peer"),
                id = id,
                channel = text("channel"),
                color = item.optInt("color", -1).takeIf { it >= 0 },
                peerStyle = TGPeerStyle.from(item.optJSONObject("peer_style")),
                text = text("text"),
                media = text("media"),
                previewSafe = item.optBoolean("preview_safe"),
                date = item.optDouble("date", 0.0),
                preview = text("preview").ifEmpty { null },
                duration = item.optInt("duration"),
                views = item.optLong("views"),
                unread = item.optBoolean("unread"),
                original = text("original"),
                protected = item.optBoolean("protected"),
                link = TGTextLink.browserUrl(text("url"))?.let { url ->
                    TGLinkPreview(url, url.substringAfter("://").substringBefore('/'),
                        text("link_title"), text("link_description"), false)
                },
            )
        }
    }
}

/** A sponsored post (news_feed._sponsored). */
data class TGNewsAd(
    val id: String,
    val title: String,
    val text: String,
    /** Only an https link without a user or a password is offered. */
    val url: String?,
    val button: String,
    /** «Recomendado» instead of «Patrocinado». */
    val recommended: Boolean,
    /** «Información del patrocinador»: who pays for it and why it is shown. */
    val info: List<String>,
) {
    companion object {
        fun from(item: JSONObject?): TGNewsAd? {
            if (item == null) return null
            fun text(name: String) = if (item.isNull(name)) "" else item.optString(name)
            val id = text("id").ifEmpty { return null }
            return TGNewsAd(
                id = id,
                title = text("title"),
                text = text("text"),
                url = safeLink(text("url")),
                button = text("button"),
                recommended = item.optBoolean("recommended"),
                info = listOf(text("info"), text("additional_info")).filter { it.isNotEmpty() },
            )
        }

        /** The link, when it is https to a host, without a user or a password. */
        fun safeLink(link: String): String? {
            val uri = runCatching { URI(link) }.getOrNull() ?: return null
            return if (uri.scheme == "https" && !uri.host.isNullOrEmpty() && uri.rawUserInfo == null) link else null
        }
    }
}

sealed interface TGNewsItem {
    val key: String
    data class Post(val post: TGNewsPost) : TGNewsItem { override val key get() = post.key }
    data class Ad(val ad: TGNewsAd) : TGNewsItem { override val key get() = "ad" + ad.id }
}

/** One section's feed, as far as it was read. */
data class TGNewsPage(
    val items: List<TGNewsItem> = emptyList(),
    /** The posts already shown («peer/id»): a page that repeats one leaves it out. */
    val seen: Set<String> = emptySet(),
    /** The sponsored posts still to place, after [nextAd] posts and then every [adGap]. */
    val ads: List<TGNewsAd> = emptyList(),
    val nextAd: Int = 0,
    val adGap: Int = 1,
    /** The sponsored posts reported as seen. */
    val viewed: Set<String> = emptySet(),
    /** Where the next page starts («Añadidos»): [date, channel, id]. */
    val cursor: JSONArray? = null,
    val first: Boolean = true,
    val more: Boolean = true,
    val tried: Boolean = false,
    val loading: Boolean = false,
    /** 4.1: what is shown came from the device; Telegram's first page replaces it. */
    val kept: Boolean = false,
    /** The line under the feed («Cargando...», «No hay publicaciones.», why it failed) and the error's own words. */
    val status: String = "",
    val detail: String? = null,
    /** The button under it: «Cargar más» or «Reintentar». */
    val action: String? = null,
    /** Position in organic posts, independent of how many ads the server places before it. */
    val interestsAt: Int = -1,
    /** 5.0.1: when Telegram's first page came (ms), so a feed left open for long is brought up to date on return. */
    val loadedAt: Long = 0L,
) {
    /** 5.0.1: the first page failed (not a later one): opening the section or reconnecting asks again. */
    val failedFirst: Boolean get() = first && tried && !loading && action == "Reintentar"
    val stale: Boolean get() = !loading && loadedAt > 0 && System.currentTimeMillis() - loadedAt > FRESHNESS

    companion object {
        const val FRESHNESS = 10 * 60 * 1000L
    }

    /** Copy the previous page just once, including when a group spans several channels. */
    fun adding(posts: List<TGNewsPost>): TGNewsPage {
        val added = items.toMutableList()
        val known = seen.toMutableSet()
        var inserted = 0
        var next = nextAd
        fun placeAd() {
            if (inserted < ads.size && known.size >= next) {
                added.add(TGNewsItem.Ad(ads[inserted++]))
                next = known.size + adGap
            }
        }
        placeAd()
        for (post in posts) {
            if (!known.add(post.key)) continue
            added.add(TGNewsItem.Post(post))
            placeAd()
        }
        return copy(items = added, seen = known, ads = ads.drop(inserted), nextAd = next)
    }
}

data class TGNewsCategory(val id: Int, val title: String, val emoji: String, val document: String)

data class TGNewsSettings(
    val expanded: Boolean = true,
    val translateTo: String = "",
    val excludedLanguages: Set<String> = emptySet(),
    val includeArchived: Boolean = true,
    val folderIds: Set<Long> = emptySet(),
    val categories: List<TGNewsCategory> = emptyList(),
    val selected: Set<Int> = emptySet(),
    val folders: List<TGFolder> = emptyList(),
    val details: Boolean = false,
) {
    /** Events contain only the basic settings. Don't discard interests and folder choices already fetched. */
    fun updated(data: JSONObject): TGNewsSettings {
        // 5.1: a malformed entry is left out. The getters threw, and an update from another client (TGStore.receive)
        // ended the coroutine that applied it.
        fun <T : Any> list(key: String, previous: List<T>, parse: (JSONArray, Int) -> T?): List<T> =
            data.optJSONArray(key)?.let { rows -> (0 until rows.length()).mapNotNull { parse(rows, it) } } ?: previous
        return copy(
            expanded = data.optBoolean("expanded", expanded),
            translateTo = data.optString("translate_to", translateTo),
            excludedLanguages = list("skip_languages", excludedLanguages.toList()) { a, i -> a.optString(i).ifEmpty { null } }.toSet(),
            includeArchived = data.optBoolean("include_archived", includeArchived),
            folderIds = list("folder_ids", folderIds.toList()) { a, i -> a.optLong(i, Long.MIN_VALUE).takeIf { it != Long.MIN_VALUE } }.toSet(),
            selected = list("selected", selected.toList()) { a, i -> a.optInt(i, Int.MIN_VALUE).takeIf { it != Int.MIN_VALUE } }.toSet(),
            categories = list("categories", categories) { array, index ->
                val row = array.optJSONObject(index) ?: return@list null
                val id = row.optInt("id", Int.MIN_VALUE).takeIf { it != Int.MIN_VALUE } ?: return@list null
                TGNewsCategory(id, row.optString("title"), row.optString("emoji"), row.optString("emoji_id"))
            },
            folders = if (data.has("folders")) TGFolder.list(data.opt("folders")) else folders,
            details = details || data.has("categories"),
        )
    }
}

data class TGNewsHidden(val channels: List<TGChat>, val next: String)
class TGNewsRemoval(val section: String, val post: TGNewsPost)

/** Called by the tab menu after selecting News. It also works before the tab has composed. */
fun TGStore.openNewsSettings() = TGNews.feed(this).showSettings(true)

/** «Noticias»: the section shown and how far each feed was read. */
class TGNews(private val store: TGStore) {
    data class State(
        val section: String = "added",
        val pages: Map<String, TGNewsPage> = emptyMap(),
        val question: TGSettingsSheet.Confirm? = null,
        val settings: TGNewsSettings = TGNewsSettings(),
        val showSettings: Boolean = false,
        val settingsError: String? = null,
        val saving: Boolean = false,
        val query: String = "",
        val pending: TGNewsRemoval? = null,
        val excludedPosts: Set<String> = emptySet(),
        val excludedChannels: Set<Long> = emptySet(),
    ) {
        val page: TGNewsPage get() = pages[if (section == "for_you" && query.isNotBlank()) SEARCH else section] ?: TGNewsPage()

        /** Keep the order and original IDs during the undo interval. Search results never replace cached pages. */
        fun visible(t: (String) -> String): TGNewsPage {
            val current = page
            val needle = query.trim()
            val local = section == "added" && needle.isNotEmpty()
            if (!local && excludedPosts.isEmpty() && excludedChannels.isEmpty()) return current
            val items = current.items.filter { item ->
                when (item) {
                    is TGNewsItem.Ad -> !local
                    is TGNewsItem.Post -> item.post.let { post ->
                        post.peer !in excludedChannels && post.key !in excludedPosts &&
                            (!local || post.channel.contains(needle, true) || post.text.contains(needle, true) ||
                                post.original.contains(needle, true))
                    }
                }
            }
            return current.copy(items = items, status = if (current.status.isEmpty() && items.isEmpty() && current.tried)
                t(if (local) "Sin resultados." else "No hay publicaciones.") else current.status)
        }
    }

    companion object {
        /** The sections, as news.js names them. */
        val SECTIONS = listOf("for_you" to "Para ti", "added" to "Añadidos")
        private const val SEARCH = "search"
        /** What a feed Telegram does not give says (news.js messages). */
        val MESSAGES = mapOf(
            "premium_required" to "Noticias requiere Telegram Premium.",
            "unavailable" to "Noticias no está disponible en esta cuenta.",
            "unsupported" to "Esta versión no admite Noticias de Telegram.",
        )

        /** 4.1: one feed per account for the whole session, so «Noticias» shows at once what it already loaded when
         *  it is opened again instead of starting over. */
        fun feed(store: TGStore): TGNews = synchronized(store.newsByAccount) {
            store.newsByAccount.getOrPut(store.state.value.account ?: "") { TGNews(store) }
        }

        /** 5.0.1: after a reconnect, a section whose first page failed asks again by itself (before, «No se
         *  pudieron cargar las noticias» stayed until «Reintentar» was pressed). */
        fun resume(store: TGStore) {
            val shell = store.state.value
            if (shell.account == null || shell.locked) return
            val feed = synchronized(store.newsByAccount) { store.newsByAccount[shell.account] } ?: return
            store.launch { feed.ensurePage() }
        }

        /** 4.1: the feed starts loading as soon as the app is ready, before «Noticias» is opened. */
        suspend fun warm(store: TGStore) {
            val shell = store.state.value
            if (shell.account == null || shell.locked) return
            feed(store).appear()
        }
    }

    private val mutable = MutableStateFlow(State())
    val state: StateFlow<State> = mutable.asStateFlow()
    private val account = store.state.value.account
    private val client = account?.let { store.client.forAccount(it) } ?: store.client
    private val api = client.api
    private val settingsLock = Mutex()
    // App startup, the tab and a reconnect can all enter before the first local lookup returns.
    private val seedLocks = mapOf("added" to Mutex(), "for_you" to Mutex())
    private var settingsRead = 0L
    private var detailRead = 0L
    private val t: (String) -> String = store::t
    /** Each page asked for, by section: an answer for an older one (before «Actualizar») is dropped. */
    private var serial = 0
    private var selecting = 0
    /** 5.0.1: the first settings answer of this session arrived (see [adopt]). */
    private var settingsKnown = false
    private val asking = mutableMapOf<String, Int>()

    private fun current(): Boolean = store.state.value.let { it.account == account && !it.locked }

    private fun page(key: String): TGNewsPage = mutable.value.pages[key] ?: TGNewsPage()

    private fun put(key: String, page: TGNewsPage) = mutable.update { it.copy(pages = it.pages + (key to page)) }

    fun showSettings(open: Boolean) = mutable.update { it.copy(showSettings = open) }

    /** Settings writes and incoming updates share one queue. A lock or account change invalidates late replies. */
    suspend fun syncSettings(details: Boolean = false) {
        val revision = store.state.value.revision
        val observed = if (details) detailRead else settingsRead
        settingsLock.withLock {
            if (account == null || !current() || store.state.value.revision != revision) return
            // A successful detailed response also satisfies ordinary readers waiting on this lock.
            if (observed != (if (details) detailRead else settingsRead)) return@withLock
            try {
                val data = api.newsSettings(account, details) as JSONObject
                if (current() && store.state.value.revision == revision) {
                    adopt(data)
                    settingsRead++
                    if (details) detailRead++
                    // 5.1: only an answer with `categories` marked the settings as detailed, so one without them
                    // (no interests offered) left the News settings on «Cargando...» for ever.
                    if (details && !mutable.value.settings.details) mutable.update { it.copy(settings = it.settings.copy(details = true)) }
                }
            } catch (error: Exception) {
                if (error is CancellationException) throw error
                // A failed settings read must not stop cached posts or the normal first page.
                if (current() && details && store.state.value.revision == revision)
                    mutable.update { it.copy(settingsError = problem(error)) }
            }
        }
        // Opening Settings can also deliver an external change while the feed is underneath it.
        if (details) ensurePage()
    }

    /** A Telegram update from another client, scoped by TGStore.receive. Never send it back. */
    suspend fun synchronize(data: JSONObject) {
        settingsLock.withLock {
            if (!current()) return
            adopt(data)
        }
        ensurePage()
    }

    private fun problem(error: Exception): String = (error as? TGClientError.Core)?.message ?: t("No disponible")

    private fun adopt(data: JSONObject, selection: String? = null) {
        val old = mutable.value
        val before = old.settings
        val settings = before.updated(data)
        val section = selection ?: data.optString("section").takeIf { id ->
            selecting == 0 && SECTIONS.any { it.first == id }
        } ?: old.section
        val reset = mutableSetOf<String>()
        // 5.0.1: the first answer only tells this model what the core already used for the pages: it emptied the
        // feed being loaded and asked for it twice.
        val known = settingsKnown
        settingsKnown = true
        if (known && (settings.includeArchived != before.includeArchived || settings.folderIds != before.folderIds)) reset += "added"
        // An interest chip remains under the user's finger while choosing more than one topic.
        // Subsequent requests already use Telegram's new recommendations.
        if (known && (settings.translateTo != before.translateTo || settings.excludedLanguages != before.excludedLanguages)) reset += "for_you"
        if (section != old.section || "for_you" in reset) reset += SEARCH
        reset.forEach { asking.remove(it) }
        // 5.0.1: what is on screen stays (as kept posts) until the new first page comes, instead of a blank list.
        mutable.update { state ->
            val pages = state.pages.toMutableMap()
            for (key in reset) {
                val shown = pages[key] ?: continue
                if (shown.items.isEmpty() || key == SEARCH) pages.remove(key)
                else pages[key] = TGNewsPage(items = shown.items, seen = shown.seen, kept = true)
            }
            state.copy(section = section, settings = settings, settingsError = null, pages = pages,
                query = if (section != old.section) "" else state.query)
        }
    }

    /** Show the layout or chip immediately. If Telegram rejects the edit, put the previous choice back. */
    suspend fun change(name: String, value: Any): Boolean {
        val success = settingsLock.withLock {
            if (account == null || !current()) return false
            val revision = store.state.value.revision
            val changes = JSONObject().put(name, value)
            val before = mutable.value.settings
            val optimistic = if (name == "expanded" || name == "selected") before.updated(changes) else before
            mutable.update { it.copy(saving = true, settingsError = null, settings = optimistic) }
            var accepted = false
            try {
                val result = api.newsUpdate(account, changes) as JSONObject
                if (!current() || store.state.value.revision != revision) return false
                adopt(result)
                accepted = true
                true
            } catch (error: Exception) {
                if (error is CancellationException) throw error
                if (current() && store.state.value.revision == revision) {
                    val message = problem(error)
                    mutable.update { it.copy(settingsError = message) }
                    store.showToast(message)
                }
                false
            } finally {
                mutable.update { it.copy(saving = false, settings = if (accepted) it.settings else before) }
            }
        }
        if (success && name != "section") store.launch { ensurePage() }
        return success
    }

    fun set(name: String, value: Any) = store.launch { change(name, value) }

    fun expanded(value: Boolean) {
        if (mutable.value.settings.expanded != value) set("expanded", value)
    }

    /** Let the saved posts appear without waiting for the network settings request. */
    suspend fun appear() = coroutineScope {
        val initial = visibleKey()
        launch { ensurePage() }
        syncSettings()
        if (visibleKey() != initial || !page(initial).tried) ensurePage()
    }

    internal suspend fun ensurePage() {
        val key = visibleKey()
        if (!current()) return
        // 5.0.1: a failed first page is asked for again, and one older than ten minutes brought up to date.
        if (page(key).let { it.failedFirst || it.stale }) return refresh()
        if (page(key).tried) return
        val revision = store.state.value.revision
        val lock = seedLocks[key]
        if (lock == null) return load(key) // Search only. Its query has independent invalidation.
        // Another coroutine may resume synchronously as soon as the lock is released. Finish the
        // first request before releasing it, so even an empty cache cannot trigger another seed.
        lock.withLock {
            fun valid() = current() && store.state.value.revision == revision && key == visibleKey() && !page(key).tried
            if (!valid()) return
            seed(key)
            if (valid()) load(key)
        }
    }

    private fun visibleKey() = mutable.value.run { if (section == "for_you" && query.isNotBlank()) SEARCH else section }

    /** Keep search in a separate page. Added filters locally, For You is queried on the server. */
    fun search(query: String) {
        if (query == mutable.value.query || !current()) return
        asking.remove(SEARCH)
        // 5.1: the results went away at each keystroke and the list jumped to empty. They stay, as kept posts under
        // «Cargando...», until the new search's first answer replaces them.
        mutable.update { state ->
            val old = state.pages[SEARCH]
            val shown = old?.items.orEmpty()
            state.copy(query = query, pages = if (shown.isEmpty()) state.pages - SEARCH else
                state.pages + (SEARCH to TGNewsPage(items = shown, seen = old?.seen.orEmpty(), kept = true, status = t("Cargando..."))))
        }
        if (visibleKey() == SEARCH) {
            store.launch {
                delay(300)
                if (mutable.value.query == query && visibleKey() == SEARCH) ensurePage()
            }
        } else store.launch { ensurePage() }
    }

    suspend fun nextPage() = load(visibleKey())

    /** 4.1: the posts the core kept from this section's last first page go on screen at once; Telegram's first
     *  answer replaces them. */
    private suspend fun seed(key: String) {
        if (account == null || !current() || page(key).tried || page(key).items.isNotEmpty()) return
        val revision = store.state.value.revision
        val settings = mutable.value.settings
        val value = try {
            api.newsKept(account = account, section = key) as? JSONObject
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            null
        } ?: return
        val page = page(key)
        if (!current() || store.state.value.revision != revision || settings != mutable.value.settings ||
            page.tried || page.items.isNotEmpty() || !page.first) return
        val rows = value.optJSONArray("rows")
        val posts = (0 until (rows?.length() ?: 0)).mapNotNull { TGNewsPost.from(rows?.optJSONObject(it)) }
        if (posts.isEmpty()) return
        put(key, page.adding(posts).copy(kept = true))
    }

    suspend fun choose(key: String) {
        if (key == mutable.value.section || !current() || SECTIONS.none { it.first == key }) return
        // Move at the tap. A slow write or an older reply must not send us back to the previous tab.
        adopt(JSONObject(), selection = key)
        coroutineScope {
            launch { ensurePage() }
            selecting++
            try {
                change("section", key)
            } finally {
                selecting--
            }
        }
        // The reply may have changed filters and invalidated the page that loaded during the write.
        ensurePage()
    }

    /** «Actualizar»: the section again from its newest posts. */
    suspend fun refresh() {
        if (!current()) return
        val key = visibleKey()
        asking.remove(key)
        val visible = page(key)
        put(key, TGNewsPage(items = visible.items, seen = visible.seen, kept = visible.items.isNotEmpty()))
        load(key, refresh = true)
    }

    /** The section's next page (or its first). A failure is tried again once, quietly: it covers a reconnect
     *  right after the app comes back. */
    suspend fun load(key: String, again: Boolean = false, refresh: Boolean = false) {
        if (account == null || !current()) return
        val revision = store.state.value.revision
        val section = if (key == SEARCH) "for_you" else key
        val query = if (key == SEARCH) mutable.value.query.trim() else ""
        if (key == SEARCH && query.isEmpty()) return
        val before = page(key)
        if ((!again && before.loading) || !before.more) return
        val asked = ++serial
        asking[key] = asked
        put(key, before.copy(tried = true, loading = true, status = t("Cargando..."), detail = null, action = null))
        try {
            val value = api.newsPage(account = account, section = section, cursor = before.cursor ?: Unset, limit = 20,
                first = before.first, refresh = refresh, query = query) as? JSONObject ?: JSONObject()
            if (!current() || store.state.value.revision != revision || asking[key] != asked) return
            var page = page(key).copy(loading = false)
            val status = value.optString("status")
            if (status != "ok") {
                // 5.1: a search's kept results belong to the previous words; they do not stay under a failure.
                if (key == SEARCH && page.kept) page = page.copy(items = emptyList(), seen = emptySet(), kept = false)
                put(key, page.copy(more = false, status = t(MESSAGES[status] ?: MESSAGES.getValue("unavailable"))))
                return
            }
            if (page.first) {
                if (page.kept) page = page.copy(items = emptyList(), seen = emptySet(), kept = false)
                val ads = value.optJSONArray("sponsored")
                val policy = value.optJSONObject("ad_policy")
                page = page.copy(
                    // 5.1: one row per sponsored post; the same one twice made the feed's list crash on its key.
                    ads = (0 until (ads?.length() ?: 0)).mapNotNull { TGNewsAd.from(ads?.optJSONObject(it)) }.distinctBy { it.id },
                    nextAd = (policy?.optInt("first_after_posts") ?: 0).coerceAtLeast(0),
                    adGap = (policy?.optInt("posts_between") ?: 1).coerceAtLeast(1),
                )
            }
            val interest = value.optInt("interests_at", -1)
            if (interest >= 0 && key == "for_you" && page.interestsAt < 0) {
                page = page.copy(interestsAt = page.seen.size + interest)
                if (!mutable.value.settings.details) store.launch { syncSettings(details = true) }
            }
            val rows = value.optJSONArray("rows")
            page = page.adding((0 until (rows?.length() ?: 0)).mapNotNull { TGNewsPost.from(rows?.optJSONObject(it)) })
            if (value.optBoolean("cached")) {
                put(key, page.copy(kept = true, first = true, more = true,
                    status = t("Showing saved news"), action = "Reintentar"))
                return
            }
            val cursor = value.optJSONArray("cursor")
            // «Para ti» has no cursor; «Añadidos» stops if Telegram gives the same place again.
            val more = value.optBoolean("more") &&
                (section == "for_you" || (cursor != null && cursor.toString() != page.cursor?.toString()))
            put(key, page.copy(
                more = more,
                cursor = cursor,
                first = false,
                loadedAt = if (page.first) System.currentTimeMillis() else page.loadedAt,
                status = if (page.items.isEmpty() && page.interestsAt < 0) t(if (key == SEARCH) "Sin resultados." else "No hay publicaciones.") else "",
                action = if (more) "Cargar más" else null,
            ))
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (!current() || store.state.value.revision != revision || asking[key] != asked) return
            if (!again) {
                delay(1200)
                if (!current() || store.state.value.revision != revision || asking[key] != asked) return
                return load(key, again = true, refresh = refresh)
            }
            val failed = page(key).let { if (key == SEARCH && it.kept) it.copy(items = emptyList(), seen = emptySet(), kept = false) else it }
            put(key, failed.copy(loading = false, status = t("No se pudieron cargar las noticias."),
                detail = (error as? TGClientError.Core)?.message, action = "Reintentar"))
        } finally {
            if (asking[key] == asked && page(key).loading) {
                // A cancelled retry must not restore its predecessor's permanent loading flag.
                put(key, if (again) before.copy(loading = false, tried = false, status = "") else before)
            }
        }
    }

    // ---- a post

    /** The channel a post opens in. */
    fun chat(post: TGNewsPost): TGChat = store.chats.state.value.chat(post.peer)
        ?: TGChat(id = post.peer, name = post.channel.ifEmpty { t("Channel") }, kind = "channel",
            color = post.color, peerStyle = post.peerStyle)

    /** 4.0.2: the photos and videos of a post's channel in the feed, oldest first, for the viewer to swipe through. */
    fun channelMedia(post: TGNewsPost): List<TGMessage> =
        state.value.visible(t).items.mapNotNull { (it as? TGNewsItem.Post)?.post?.takeIf { other -> other.peer == post.peer }?.viewable }
            .sortedBy { it.id }

    /** Its picture, when there is one to show (news.js post). */
    fun thumbnail(post: TGNewsPost): String? {
        if (!current() || !post.previewSafe || !(post.photo || post.video) || !store.state.value.inlineMedia) return null
        return client.resource("/media", mapOf("peer" to post.peer.toString(), "id" to post.id.toString(), "thumb" to "1"))
    }

    /** The date and time it was posted, in the app's language. */
    fun date(post: TGNewsPost): String {
        if (post.date <= 0) return ""
        // 5.1: one formatter per language; every row of the feed built its own while composing.
        val language = store.state.value.language
        val format = synchronized(this) {
            dateFormat?.takeIf { it.first == language }?.second
                ?: java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT,
                    tgLocale(language)).also { dateFormat = language to it }
        }
        return synchronized(format) { format.format(java.util.Date((post.date * 1000).toLong())) }
    }
    private var dateFormat: Pair<String, java.text.DateFormat>? = null

    /** Report a deliberate open, share or recommendation only for the account showing the post. */
    private suspend fun act(section: String, action: String, peer: Long = 0, id: Long = 0, quiet: Boolean = false): Boolean {
        if (account == null || !current()) return false
        val revision = store.state.value.revision
        try {
            check(api.newsAction(account, section, action, peer, id) == true)
            return current() && revision == store.state.value.revision
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current() && !quiet && revision == store.state.value.revision) store.showToast(problem(error))
            return false
        }
    }

    fun report(post: TGNewsPost, action: String) {
        val section = mutable.value.section
        store.launch { act(section, action, post.peer, post.id, quiet = true) }
    }

    fun share(post: TGNewsPost) {
        if (!current() || post.protected) return
        store.sharing.show(TGShareRequest.Messages(post.peer, listOf(post.id)))
        report(post, "forward")
    }

    fun more(post: TGNewsPost) {
        if (!current()) return
        val section = mutable.value.section
        store.launch {
            if (act(section, "more", post.peer, post.id)) store.showToast("👍 " + t("More like this"))
        }
    }

    /** Replace a row in place until the user undoes, confirms, or elects to hide its channel.
     * The store owns the timer so dismissing the screen doesn't silently discard the choice. */
    fun less(post: TGNewsPost) {
        if (!current()) return
        mutable.value.pending?.let { commit(it) }
        val removal = TGNewsRemoval(mutable.value.section, post)
        mutable.update { it.copy(pending = removal) }
        store.launch {
            delay(5_000)
            if (current()) commit(removal) else undo(removal)
        }
    }

    fun undo(removal: TGNewsRemoval) {
        mutable.update { if (it.pending === removal) it.copy(pending = null) else it }
    }

    fun commit(removal: TGNewsRemoval, channel: Boolean = false) {
        if (!current() || mutable.value.pending !== removal) return
        val post = removal.post
        mutable.update { state ->
            if (channel) state.copy(pending = null, excludedChannels = state.excludedChannels + post.peer)
            else state.copy(pending = null, excludedPosts = state.excludedPosts + post.key)
        }
        store.launch {
            val ok = if (channel) act(removal.section, "hide_channel", post.peer)
                else act(removal.section, "less", post.peer, post.id)
            if (!ok) mutable.update {
                if (channel) it.copy(excludedChannels = it.excludedChannels - post.peer)
                else it.copy(excludedPosts = it.excludedPosts - post.key)
            }
        }
    }

    fun readAll() {
        val section = mutable.value.section
        store.launch {
            if (act(section, "read_all")) {
                mutable.update { state ->
                    state.copy(pages = state.pages.mapValues { (_, page) ->
                        page.copy(items = page.items.map { item ->
                            if (item is TGNewsItem.Post && item.post.unread) TGNewsItem.Post(item.post.copy(unread = false))
                            else item
                        })
                    })
                }
                store.showToast(t("Mark all as read") + " ✓")
            }
        }
    }

    suspend fun hidden(offset: String, query: String): TGNewsHidden? {
        if (account == null || !current()) return null
        val revision = store.state.value.revision
        return try {
            val data = api.newsHidden(account, offset, query) as JSONObject
            if (!current() || store.state.value.revision != revision) return null
            // 5.1: a malformed row is left out instead of failing the whole page.
            val rows = data.getJSONArray("channels")
            TGNewsHidden((0 until rows.length()).mapNotNull { index ->
                val row = rows.optJSONObject(index)?.takeIf { it.opt("peer") is Number } ?: return@mapNotNull null
                TGChat(id = row.optLong("peer"), name = row.optString("channel"), kind = "channel", photo = "")
            }, data.optString("next"))
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            null
        }
    }

    suspend fun restore(peer: Long): Boolean {
        if (!act(mutable.value.section, "show_channel", peer)) return false
        mutable.update { it.copy(excludedChannels = it.excludedChannels - peer) }
        return true
    }

    fun fallbackPreview(post: TGNewsPost): List<TGNewsPost> =
        (mutable.value.visible(t).items.mapNotNull { (it as? TGNewsItem.Post)?.post?.takeIf { p -> p.peer == post.peer } } +
            post).distinctBy { it.id }.sortedBy { it.id }.takeLast(6)

    suspend fun preview(post: TGNewsPost): List<TGNewsPost> {
        if (account == null || !current()) return emptyList()
        val revision = store.state.value.revision
        return try {
            val rows = (api.newsPreview(account, post.peer, post.id) as JSONObject).getJSONArray("rows")
            if (!current() || store.state.value.revision != revision) return emptyList()
            (0 until rows.length()).mapNotNull { TGNewsPost.from(rows.optJSONObject(it)) }.filter { it.peer == post.peer }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            emptyList()
        }
    }

    fun askLink(url: String, open: (String) -> Unit) {
        if (!current() || TGTextLink.browserUrl(url) != url) return
        mutable.update {
            it.copy(question = TGSettingsSheet.Confirm(t("Abrir enlace externo") + "\n" + url, false) {
                if (current()) open(url)
            })
        }
    }

    // ---- a sponsored post

    /** It is wholly on the screen: Telegram hears so once. */
    fun adShown(ad: TGNewsAd) {
        val key = visibleKey()
        val section = mutable.value.section
        val page = page(key)
        if (account == null || !current() || ad.id in page.viewed) return
        put(key, page.copy(viewed = page.viewed + ad.id))
        store.launch { runCatching { api.newsAdEvent(account = account, section = section, adId = ad.id, clicked = false) } }
    }

    /** Its button: the link, after asking; [open] gives it to the system. */
    fun openAd(ad: TGNewsAd, open: (String) -> Unit) {
        val url = ad.url ?: return
        if (!current()) return
        val key = mutable.value.section
        mutable.update {
            it.copy(question = TGSettingsSheet.Confirm(t("Abrir enlace externo") + "\n" + url, false) {
                if (account == null || !current()) return@Confirm
                store.launch { runCatching { api.newsAdEvent(account = account, section = key, adId = ad.id, clicked = true) } }
                open(url)
            })
        }
    }

    fun buttonTitle(ad: TGNewsAd): String = ad.button.ifEmpty { t("Open link") }

    fun answered() = mutable.update { it.copy(question = null) }
}
