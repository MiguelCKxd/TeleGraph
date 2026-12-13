// 4.0 phase 3r: «Noticias» (news.js): Telegram's two feeds, «Añadidos» (the posts of the channels this account
// follows, in pages from the newest) and «Para ti» (recommended ones), each with the sponsored posts Telegram
// places between them. A post opens in its channel at that message. A sponsored post counts as seen once it is
// wholly on the screen, and its link asks first. «Mostrar en Apple TV» is the iOS app's alone. No Compose here:
// the JVM test runs it; TGNewsViews.kt draws it in both designs. As native/ios/App/TGNews.swift.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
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
) {
    val key: String get() = "$peer/$id"

    /** 4.0.2: the photo or video as the viewer takes it (it fetches /media by the channel and the post's id). */
    val viewable: TGMessage?
        get() = if (!previewSafe || !(photo || video)) null else TGMessage(id = id, sender = channel,
            kind = if (photo) "image" else "video", visual = true, caption = text,
            date = if (date > 0) date.toLong() else null)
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
                text = text("text"),
                media = text("media"),
                previewSafe = item.optBoolean("preview_safe"),
                date = item.optDouble("date", 0.0),
                preview = text("preview").ifEmpty { null },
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
) {
    /** The next sponsored post, once enough posts came before it (news.js addDueAd). */
    fun withDueAd(): TGNewsPage {
        if (ads.isEmpty() || seen.size < nextAd) return this
        return copy(items = items + TGNewsItem.Ad(ads.first()), ads = ads.drop(1), nextAd = seen.size + adGap)
    }

    /** A page of posts: the new ones, each followed by a sponsored post when one is due. */
    fun adding(posts: List<TGNewsPost>): TGNewsPage {
        var page = withDueAd()
        for (post in posts) {
            if (post.key in page.seen) continue
            page = page.copy(seen = page.seen + post.key, items = page.items + TGNewsItem.Post(post)).withDueAd()
        }
        return page
    }
}

/** «Noticias»: the section shown and how far each feed was read. */
class TGNews(private val store: TGStore) {
    data class State(
        val section: String = "added",
        val pages: Map<String, TGNewsPage> = emptyMap(),
        val question: TGSettingsSheet.Confirm? = null,
    ) {
        val page: TGNewsPage get() = pages[section] ?: TGNewsPage()
    }

    companion object {
        /** The sections, as news.js names them. */
        val SECTIONS = listOf("added" to "Añadidos", "for_you" to "Para ti")
        /** What a feed Telegram does not give says (news.js messages). */
        val MESSAGES = mapOf(
            "premium_required" to "Noticias requiere Telegram Premium.",
            "unavailable" to "Noticias no está disponible en esta cuenta.",
            "unsupported" to "Esta versión no admite Noticias de Telegram.",
        )

        /** 4.1: one feed per account for the whole session, so «Noticias» shows at once what it already loaded when
         *  it is opened again instead of starting over. */
        private val feeds = mutableMapOf<String, TGNews>()

        fun feed(store: TGStore): TGNews = synchronized(feeds) {
            feeds.getOrPut(store.state.value.account ?: "") { TGNews(store) }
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
    private val api get() = store.client.api
    private val account = store.state.value.account
    private val t: (String) -> String = store::t
    /** Each page asked for, by section: an answer for an older one (before «Actualizar») is dropped. */
    private var serial = 0
    private val asking = mutableMapOf<String, Int>()

    private fun current(): Boolean = store.state.value.let { it.account == account && !it.locked }

    private fun page(key: String): TGNewsPage = mutable.value.pages[key] ?: TGNewsPage()

    private fun put(key: String, page: TGNewsPage) = mutable.update { it.copy(pages = it.pages + (key to page)) }

    /** The section shown asks for its first page once. */
    suspend fun appear() {
        val key = mutable.value.section
        if (page(key).tried) return
        seed(key)
        load(key)
    }

    /** 4.1: the posts the core kept from this section's last first page go on screen at once; Telegram's first
     *  answer replaces them. */
    private suspend fun seed(key: String) {
        if (account == null || !current() || page(key).items.isNotEmpty()) return
        val value = try {
            api.newsKept(account = account, section = key) as? JSONObject
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            null
        } ?: return
        val page = page(key)
        if (!current() || page.items.isNotEmpty() || !page.first) return
        val rows = value.optJSONArray("rows")
        val posts = (0 until (rows?.length() ?: 0)).mapNotNull { TGNewsPost.from(rows?.optJSONObject(it)) }
        if (posts.isEmpty()) return
        var seeded = page
        for (post in posts) {
            if (post.key in seeded.seen) continue
            seeded = seeded.copy(seen = seeded.seen + post.key, items = seeded.items + TGNewsItem.Post(post))
        }
        put(key, seeded.copy(kept = true))
    }

    suspend fun choose(key: String) {
        if (key == mutable.value.section || !current()) return
        mutable.update { it.copy(section = key) }
        appear()
    }

    /** «Actualizar»: the section again from its newest posts. */
    suspend fun refresh() {
        if (!current()) return
        val key = mutable.value.section
        asking.remove(key)
        put(key, TGNewsPage())
        load(key)
    }

    /** The section's next page (or its first). A failure is tried again once, quietly: it covers a reconnect
     *  right after the app comes back. */
    suspend fun load(key: String, again: Boolean = false) {
        if (account == null || !current()) return
        val before = page(key)
        if ((!again && before.loading) || !before.more) return
        val asked = ++serial
        asking[key] = asked
        put(key, before.copy(tried = true, loading = true, status = t("Cargando..."), detail = null, action = null))
        try {
            val value = api.newsPage(account = account, section = key, cursor = before.cursor ?: Unset, limit = 20,
                first = before.first) as? JSONObject ?: JSONObject()
            if (!current() || asking[key] != asked) return
            var page = page(key).copy(loading = false)
            val status = value.optString("status")
            if (status != "ok") {
                put(key, page.copy(more = false, status = t(MESSAGES[status] ?: MESSAGES.getValue("unavailable"))))
                return
            }
            if (page.first) {
                if (page.kept) page = page.copy(items = emptyList(), seen = emptySet(), kept = false)
                val ads = value.optJSONArray("sponsored")
                val policy = value.optJSONObject("ad_policy")
                page = page.copy(
                    ads = (0 until (ads?.length() ?: 0)).mapNotNull { TGNewsAd.from(ads?.optJSONObject(it)) },
                    nextAd = (policy?.optInt("first_after_posts") ?: 0).coerceAtLeast(0),
                    adGap = (policy?.optInt("posts_between") ?: 1).coerceAtLeast(1),
                )
            }
            val rows = value.optJSONArray("rows")
            page = page.adding((0 until (rows?.length() ?: 0)).mapNotNull { TGNewsPost.from(rows?.optJSONObject(it)) })
            val cursor = value.optJSONArray("cursor")
            // «Para ti» has no cursor; «Añadidos» stops if Telegram gives the same place again.
            val more = value.optBoolean("more") &&
                (key == "for_you" || (cursor != null && cursor.toString() != page.cursor?.toString()))
            put(key, page.copy(
                more = more,
                cursor = cursor,
                first = false,
                status = if (page.items.isEmpty()) t("No hay publicaciones.") else "",
                action = if (more) "Cargar más" else null,
            ))
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (!current() || asking[key] != asked) return
            if (!again) {
                delay(1200)
                if (!current() || asking[key] != asked) return
                return load(key, again = true)
            }
            put(key, page(key).copy(loading = false, status = t("No se pudieron cargar las noticias."),
                detail = (error as? TGClientError.Core)?.message, action = "Reintentar"))
        }
    }

    // ---- a post

    /** The channel a post opens in. */
    fun chat(post: TGNewsPost): TGChat = store.chats.state.value.chat(post.peer)
        ?: TGChat(id = post.peer, name = post.channel.ifEmpty { t("Channel") }, kind = "channel")

    /** 4.0.2: the photos and videos of a post's channel in the feed, oldest first, for the viewer to swipe through. */
    fun channelMedia(post: TGNewsPost): List<TGMessage> =
        state.value.page.items.mapNotNull { (it as? TGNewsItem.Post)?.post?.takeIf { other -> other.peer == post.peer }?.viewable }
            .sortedBy { it.id }

    /** Its picture, when there is one to show (news.js post). */
    fun thumbnail(post: TGNewsPost): String? {
        if (!post.previewSafe || !(post.photo || post.video) || !store.state.value.inlineMedia) return null
        return store.client.resource("/media", mapOf("peer" to post.peer.toString(), "id" to post.id.toString(), "thumb" to "1"))
    }

    /** The date and time it was posted, in the app's language. */
    fun date(post: TGNewsPost): String {
        if (post.date <= 0) return ""
        val format = java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT,
            tgLocale(store.state.value.language))
        return format.format(java.util.Date((post.date * 1000).toLong()))
    }

    // ---- a sponsored post

    /** It is wholly on the screen: Telegram hears so once. */
    fun adShown(ad: TGNewsAd) {
        val key = mutable.value.section
        val page = page(key)
        if (account == null || !current() || ad.id in page.viewed) return
        put(key, page.copy(viewed = page.viewed + ad.id))
        store.launch { runCatching { api.newsAdEvent(account = account, section = key, adId = ad.id, clicked = false) } }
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
