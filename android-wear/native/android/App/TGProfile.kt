// 4.0: the profile (app.js's profileView) and the shared media (sharedView): their data, shared by
// both designs, and «Clásico»'s screens. TGModernProfile.kt draws «Moderno»'s.
package org.tgas.nativeui

import android.util.Patterns
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.itemsIndexed
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInParent
import androidx.compose.ui.platform.ClipboardManager
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import org.json.JSONObject

// ---- data

/** What Core.api_profile says about a chat: the fields the native profile shows. */
/** When someone joined Telegram (the core's account_age.joined): the month Telegram sent, or an estimate from the user ID. */
data class TGJoined(
    val year: Int,
    val month: Int,
    /** Estimated from the user ID (≈), or only known to be that month or later (≥). */
    val approx: Boolean = false,
    val after: Boolean = false,
) {
    /** «≈ marzo de 2015» in the app's language, as app.js's joinedText. */
    fun text(language: String): String {
        val utc = android.icu.util.TimeZone.getTimeZone("UTC")
        val locale = locale(language)
        val calendar = android.icu.util.GregorianCalendar(utc, locale).apply { clear(); set(year, month - 1, 15) }
        val format = android.icu.text.DateFormat.getInstanceForSkeleton("yMMMM", locale).apply {
            setCalendar(android.icu.util.GregorianCalendar(utc, locale))
            timeZone = utc
        }
        return (if (after) "≥ " else if (approx) "≈ " else "") + format.format(calendar.time)
    }

    companion object {
        fun from(value: Any?): TGJoined? {
            val item = value as? JSONObject ?: return null
            val month = item.optInt("month")
            if (!item.has("year") || month !in 1..12) return null
            return TGJoined(item.optInt("year"), month, item.optBoolean("approx"), item.optBoolean("after"))
        }

        /** The app's language as a locale the system has, else the device's. */
        fun locale(language: String): java.util.Locale = tgLocale(language)
    }
}

data class TGProfile(
    val id: Long,
    val name: String = "",
    val kind: String = "",
    val status: String = "",
    val about: String = "",
    val emojiStatus: TGEmojiStatus? = null,
    val nameEmoji: List<TGDraftEmoji> = emptyList(),
    val aboutEmoji: List<TGDraftEmoji> = emptyList(),
    val phone: String = "",
    val birthday: String = "",
    val note: String = "",
    val photoId: String? = null,
    val hasPhoto: Boolean? = null,
    val personalPhoto: Boolean = false,
    val personalChannel: Long? = null,
    val channelMessage: Long? = null,
    val card: JSONObject = JSONObject(),
    /** The person's first and last name, for the contact form. */
    val first: String = "",
    val last: String = "",
    val link: String = "",
    val shareLink: String = "",
    val usernames: List<String> = emptyList(),
    val members: Int? = null,
    val online: Int = 0,
    val admins: Int = 0,
    val common: Int = 0,
    val telegramId: Long? = null,
    /** When the person joined Telegram (4.0), if the core knows or estimates it. */
    val joined: TGJoined? = null,
    val savedContactAt: Long? = null,
    val firstMessageAt: Long? = null,
    val mutualContact: Boolean? = null,
    val isSelf: Boolean = false,
    val contact: Boolean = false,
    val blocked: Boolean = false,
    val member: Boolean = true,
    val canLeave: Boolean = false,
    val canJoin: Boolean = false,
    val bot: Boolean = false,
    val verificationIcon: String? = null,
    val activeUsers: Long? = null,
    val mainApp: Boolean = false,
    val premium: Boolean = false,
    val savedMusic: JSONObject? = null,
    val businessIntro: JSONObject? = null,
    val verified: Boolean = false,
    val scam: Boolean = false,
    val fake: Boolean = false,
    val deleted: Boolean = false,
    /** The header band's colours (Telegram's profile colour, #rrggbb); none without one. */
    val banner: List<String> = emptyList(),
    val bannerPattern: String? = null,
    val peerStyle: TGPeerStyle = TGPeerStyle(),
    /** Phase 3k: a secret chat's profile (the person's, with the chat's id). */
    val secret: Boolean = false,
    /** Phase 3m: a group's or channel's rights and settings (its members and «Ajustes»). */
    val manage: TGCommunityInfo? = null,
    /** Phase 3s: whether this person takes calls and video calls. */
    val phoneCalls: Boolean = false,
    val videoCalls: Boolean = false,
) {
    val mutualContactKey: String? get() = mutualContact?.let { if (it) "Te tiene en sus contactos" else "No te tiene en sus contactos" }

    /** Someone else (not a secret chat's profile, whose id is the chat's). */
    val person: Boolean get() = kind == "user" && !isSelf && !secret

    /** «Iniciar chat secreto» (app.js): with a person, not a bot. */
    val startsSecret: Boolean get() = person && !bot

    /** The secret chat this profile is of, for its key's sheet. */
    val secretChat: TGChat get() = TGChat(id = id, name = name, kind = "secret")
    val community: Boolean get() = kind == "group" || kind == "channel"

    /** app.js's badges: Premium, Verified, Bot, Scam, Fake and Block, those that apply. */
    val badges: List<String>
        get() = listOf(premium to "Premium", verified to "Verified", bot to "Bot", scam to "Scam", fake to "Fake", blocked to "Block")
            .filter { it.first }.map { it.second }

    /** Its t.me links: one per username, then the invite link. */
    val links: List<String>
        get() = (usernames.map { "https://t.me/$it" } + listOf(link).filter { it.isNotEmpty() }).distinct()

    /** What app.js's info section calls it: Contact, Bot, Group or Channel. */
    val kindLabel: String get() = if (bot) "Bot" else mapOf("group" to "Group", "channel" to "Channel")[kind] ?: "Contact"

    companion object {
        fun dateText(stamp: Long, language: String): String =
            java.text.DateFormat.getDateInstance(java.text.DateFormat.LONG, tgLocale(language))
                .format(java.util.Date(stamp * 1000))

        fun from(value: Any?): TGProfile? {
            val item = value as? JSONObject ?: return null
            if (!item.has("id")) return null
            fun text(key: String) = if (item.isNull(key)) "" else item.optString(key)
            fun number(key: String) = if (item.isNull(key) || !item.has(key)) null else item.optLong(key)
            val names = item.optJSONArray("usernames")
            val colors = item.optJSONObject("banner")?.optJSONArray("colors")
            return TGProfile(
                emojiStatus = TGEmojiStatus.from(item),
                nameEmoji = TGDraftEmoji.placed(item.optJSONArray("name_emojis"), text("name")),
                aboutEmoji = TGDraftEmoji.placed(item.optJSONArray("about_emojis"), text("about")),
                id = item.optLong("id"), name = text("name"), kind = text("kind"), status = text("status"),
                verificationIcon = text("bot_verification_icon").takeIf { it.toLongOrNull() != null && it != "0" },
                savedMusic = item.optJSONObject("saved_music"),
                businessIntro = item.optJSONObject("business_intro"),
                activeUsers = number("bot_active_users")?.takeIf { it > 0 },
                mainApp = item.optBoolean("bot_has_main_app"),
                about = text("about"), phone = text("phone"), birthday = text("birthday"), note = text("note"),
                first = text("first"), last = text("last"),
                photoId = text("photo_id").ifEmpty { null }, hasPhoto = item.opt("has_photo") as? Boolean,
                personalPhoto = item.optBoolean("personal_photo"), personalChannel = number("personal_channel"),
                channelMessage = number("personal_channel_message"), card = item.optJSONObject("card") ?: JSONObject(),
                link = text("link"), shareLink = text("share_link"),
                usernames = (0 until (names?.length() ?: 0)).map { names!!.optString(it) }.filter { it.isNotEmpty() },
                members = number("members")?.toInt(), online = item.optInt("online"), admins = item.optInt("admins"),
                common = item.optInt("common"), telegramId = number("telegram_id"), joined = TGJoined.from(item.opt("joined")),
                mutualContact = item.opt("mutual_contact") as? Boolean,
                isSelf = item.optBoolean("is_self"),
                contact = item.optBoolean("contact"), blocked = item.optBoolean("blocked"),
                member = item.optBoolean("member", true), canLeave = item.optBoolean("can_leave"),
                canJoin = item.optBoolean("can_join"), bot = item.optBoolean("bot"), premium = item.optBoolean("premium"),
                verified = item.optBoolean("verified"), scam = item.optBoolean("scam"), fake = item.optBoolean("fake"),
                deleted = item.optBoolean("deleted"),
                banner = (0 until (colors?.length() ?: 0)).map { colors!!.optString(it) }.filter { it.length == 7 },
                bannerPattern = item.optJSONObject("banner")?.opt("pattern") as? String,
                peerStyle = TGPeerStyle.from(item.optJSONObject("peer_style")),
                secret = item.optBoolean("is_secret"),
                manage = TGCommunityInfo.from(item),
                phoneCalls = item.optBoolean("phone_calls_available"), videoCalls = item.optBoolean("video_calls_available"),
            )
        }
    }
}

/** A profile on screen: asked of the core when it shows, and its actions (block, leave, join). */
@Stable
class TGProfileModel(internal val store: TGStore, val peer: Long) {
    internal val account = store.state.value.account
    internal val client = account?.let(store.client::forAccount) ?: store.client
    private val shellRevision = store.state.value.revision
    internal var playingMusic by mutableStateOf<JSONObject?>(null)
    internal fun updateIntroduction(data: JSONObject?) { profile = profile?.copy(businessIntro = data) }
    internal fun updateMusic(data: JSONObject?) { profile = profile?.copy(savedMusic = data) }
    internal fun applyCard(values: JSONObject) { profile = profile?.copy(card = values) }
    internal fun updateNote(value: String) { profile = profile?.copy(note = value) }
    var profile by mutableStateOf<TGProfile?>(null)
        private set
    var failed by mutableStateOf<String?>(null)
        private set
    /** 5.1: the pages of the profile's tabs (gifts, posts, similar channels, music), by kind. They lived in the
     *  list's row and were lost, and asked for again, each time the row scrolled out of view. */
    internal val tabPages = HashMap<String, TGProfileTabPage>()

    internal fun current() = account != null && client.windowAccount == account && store.state.value.revision == shellRevision && store.state.value.account == account && !store.state.value.locked

    private var revision = 0

    suspend fun load() {
        if (!current()) return
        val request = ++revision
        val card = try {
            TGProfile.from(client.api.profile(peer = peer))
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current() && request == revision) failed = (error as? TGClientError.Core)?.message ?: store.t("Error")
            return
        }
        if (!current() || request != revision) return
        profile = card
        failed = if (card == null) store.t("Error") else null
        if (account == null || card == null || (card.kind != "user" && !card.secret) || card.isSelf || card.bot || card.deleted) return
        val facts = try {
            client.api.contactFacts(account = account, peer = peer) as? JSONObject ?: return
        } catch (_: java.io.IOException) { return }
        if (current() && request == revision) profile = profile?.copy(
            mutualContact = if (facts.has("mutual_contact")) facts.opt("mutual_contact") as? Boolean else card.mutualContact,
            savedContactAt = (facts.opt("saved_contact_at") as? Number)?.toLong(),
            firstMessageAt = (facts.opt("first_message_at") as? Number)?.toLong(),
        )
    }

    suspend fun block(value: Boolean) {
        profile = profile?.copy(blocked = value)
        if (answer { client.api.block(peer = peer, blocked = value) } == null) profile = profile?.copy(blocked = !value)
    }

    suspend fun leave() {
        if (answer { client.api.leaveChat(peer = peer) } != null) profile = profile?.copy(member = false, canJoin = true)
    }

    suspend fun join() {
        val result = answer { client.api.join(peer = peer) } ?: return
        profile = profile?.copy(member = (result.value as? JSONObject)?.optBoolean("joined", true) != false, canJoin = false)
    }

    /** The groups this person shares with the account (common_chats); null once it has said what failed. */
    suspend fun commonChats(): List<TGChat>? = answer { client.api.commonChats(peer = peer) }?.let { TGChat.list(it.value) }

    /** The contact form for this person: «Edit contact» when saved, else «Add contact». */
    fun contactForm() {
        val profile = profile ?: return
        store.contacts.show(TGContactForm.Contact(profile.id, profile.first, profile.last, profile.phone, adding = !profile.contact))
    }

    /** One action's answer, or null once it has said what failed; a note when it waits for the connection. */
    internal suspend fun answer(work: suspend () -> Any?): Result<Any?>? {
        if (!current()) return null
        return try {
            val result = work()
            if (!current()) null else {
                if ((result as? JSONObject)?.optBoolean("queued") == true) {
                    store.showToast(store.t("Accion guardada; se enviara al volver la conexion."))
                }
                Result.success(result)
            }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current()) {
                store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                store.play(TGHaptic.ERROR)
            }
            null
        }
    }

    private val Result<Any?>.value: Any? get() = getOrNull()
}

/** A chat's shared media of one kind (app.js's openShared and loadSharedPage), 50 at a time. */
@Stable
class TGSharedModel(private val store: TGStore, val peer: Long, kind: String) {
    companion object {
        /** The tabs (SHARED_KINDS), and the filters of «Photos and videos». */
        val KINDS = listOf("photos" to "Photos and videos", "files" to "Files", "audio" to "Audio", "voice" to "Voice messages",
            "links" to "Links", "gifs" to "GIF", "saved" to "Saved", "polls" to "Encuestas")
        // Preserve the profile's enabled sections and order, including private Saved history.
        fun tabs(sections: List<Pair<String, String>>) = sections.mapNotNull { (key, _) ->
            KINDS.firstOrNull { it.first == key }
        }
        val FILTERS = listOf("photos" to "All", "photos_only" to "Photos", "videos" to "Videos")
    }

    private val account = store.state.value.account
    var kind by mutableStateOf(kind)
        private set
    var items by mutableStateOf<List<TGMessage>?>(null)
        private set
    var done by mutableStateOf(false)
        private set
    var loading by mutableStateOf(false)
        private set
    /** 5.1: the first page could not come; the screen offers «Reintentar» instead of «Sin resultados.». */
    var failed by mutableStateOf(false)
        private set
    private var generation = 0

    val visual: Boolean get() = kind in setOf("photos", "photos_only", "videos")
    /** Photos, videos and GIFs are a grid of thumbnails; the rest a list. */
    val grid: Boolean get() = visual || kind == "gifs"

    private fun current() = store.state.value.account == account && !store.state.value.locked

    suspend fun select(kind: String) {
        this.kind = kind
        items = null
        done = false
        loading = false
        failed = false
        val mine = ++generation
        // Saved messages are a private history of my own account, not the peer's shared media.
        if (kind == "saved") { items = emptyList(); done = true; return }
        val found = page(null)
        if (mine != generation) return
        failed = found == null
        items = found.orEmpty()
        done = (found?.size ?: 0) < 50
    }

    /** The page before the last one shown, when the end of the list comes into view. */
    suspend fun more() {
        val before = items?.lastOrNull()?.id ?: return
        if (loading || done) return
        loading = true
        val mine = generation
        // 5.1: a page whose request was called off (the viewer or the screen that asked went away) left
        // `loading` on, and the list's spinner turned for ever with no way to ask again.
        val found = try {
            page(before)
        } finally {
            if (mine == generation) loading = false
        }
        if (mine != generation) return
        failed = found == null
        if (found == null) return
        val older = found.filter { it.id < before }
        items = items.orEmpty() + older
        done = older.isEmpty() || found.size < 50
    }

    /** The viewer over this list, at [item]: the next pages load as it reaches the oldest. */
    fun viewer(item: TGMessage, title: String): TGViewerRequest =
        TGViewerRequest(peer, title, item, items = { items.orEmpty() }, more = {
            more()
            !done
        })

    /** A file, song or voice message of the list: the core fetches it once, then the system opens it. */
    suspend fun open(item: TGMessage) = store.downloads.start(peer, item)

    private suspend fun page(before: Long?): List<TGMessage>? = try {
        val answer = store.client.api.sharedMedia(peer = peer, kind = kind, offset = before ?: 0, account = account)
        if (current()) TGMessage.list(answer) else null
    } catch (error: Exception) {
        if (error is CancellationException) throw error
        if (current()) store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
        null
    }
}

private val SHARED_SPACES = Regex("\\s+")

/** What a shared file, song or link says on its row: its name, or its text on one line. */
internal val TGMessage.sharedTitle: String
    get() {
        if (voice && duration != null) return "%d:%02d".format(duration / 60, duration % 60)
        if (kind == "audio" && title != null) return performer?.let { "$it — $title" } ?: title
        val line = (filename ?: caption?.takeIf { it.isNotEmpty() } ?: text).split(SHARED_SPACES).filter { it.isNotEmpty() }.joinToString(" ")
        return line.ifEmpty { kind.orEmpty() }
    }

/** The first web address in its text, for the «Links» tab. */
internal val TGMessage.firstLink: String?
    get() {
        val found = Patterns.WEB_URL.matcher(text)
        if (!found.find()) return null
        val url = found.group()
        return if (url.startsWith("http://", true) || url.startsWith("https://", true)) url else "https://$url"
    }

/** Who sent it and, for a file, how big it is. */
@Composable
internal fun TGMessage.sharedDetail(): String {
    val context = LocalContext.current
    val bytes = size?.let { android.text.format.Formatter.formatShortFileSize(context, it) }
    return listOfNotNull(sender.takeIf { it.isNotEmpty() }, bytes).joinToString(" · ")
}

/** Copies [text] and says so, as app.js's copy(). */
internal fun tgCopy(store: TGStore, clipboard: ClipboardManager, text: String) {
    clipboard.setText(AnnotatedString(text))
    store.showToast(store.t("Copiado."))
}

/** A loaded profile wins, even when the owner has just removed the colour or the pattern. */
internal data class TGProfileBand(val colors: List<Color>, val icon: String?, val ink: Color?,
                                  val gradient: androidx.compose.ui.graphics.Brush? = null)

@Composable
internal fun profileBand(profile: TGProfile?, chat: TGChat, palette: TGPeerPalette, dark: Boolean): TGProfileBand {
    val theme = LocalTGTheme.current
    val style = theme.peer(palette.apply(profile?.peerStyle ?: chat.peerStyle))
    val legacy = if (theme.presentation.peerColors) profile?.banner.orEmpty().map(TGTheme::hex) else emptyList()
    fun custom(key: String) = profile?.card?.optString(key)?.takeIf { it.startsWith("#") }?.let(TGTheme::hex)
    val official = style.profileColors(dark, legacy)
    val gradient = remember(profile?.card, official, theme.gradientClock) {
        if (official.isEmpty()) profile?.card?.contactBrush("contact_background", theme) else null
    }
    val colors = official.ifEmpty {
        profile?.card?.contactColors("contact_background").orEmpty().map(TGTheme::hex)
    }
    val ink = custom("contact_text") ?: colors.takeIf { it.isNotEmpty() }?.let { TGPeerStyle.ink(it) }
    return TGProfileBand(if (colors.size == 1) colors + colors else colors, style.profileIcon ?: profile?.bannerPattern?.takeIf { theme.presentation.peerColors }, ink, gradient)
}

/** A square of the shared media grid (`.grid .cell`): the thumbnail filling it, a play mark on videos,
 *  or «Foto» and «Vídeo» with «Photo previews» off. */
@Composable
internal fun TGSharedCell(store: TGStore, peer: Long, message: TGMessage, modern: Boolean, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    val video = message.kind == "video" || message.kind == "round"
    // 5.1: each cell collected the whole shell state and was composed again at any change of it.
    val inline by remember(store) { store.state.map { it.inlineMedia }.distinctUntilChanged() }
        .collectAsState(store.state.value.inlineMedia)
    val label = store.t(if (video) "Vídeo" else "Foto")
    val url = store.client.resource("/media", mapOf("peer" to peer.toString(), "id" to message.id.toString(), "thumb" to "1"))
    val picture by produceState(mediaCache.get(url), url) {
        if (value == null && inline) value = fetchImage(url)?.also { mediaCache.put(url, it) }
    }
    Box(
        modifier.fillMaxWidth().aspectRatio(1f)
            .background(if (modern) theme.text.copy(alpha = 0.08f) else theme.panel)
            .semantics { contentDescription = label + " " + message.time },
        contentAlignment = Alignment.Center,
    ) {
        if (!inline) {
            Text(label, style = theme.small(0.85f, theme.muted))
        } else {
            picture?.let { Image(it, null, contentScale = ContentScale.Crop, modifier = Modifier.matchParentSize()) }
            if (video) {
                if (modern) {
                    Icon(Icons.Filled.PlayArrow, null, tint = Color.White,
                        modifier = Modifier.align(Alignment.BottomStart).padding(5.dp).size(24.dp)
                            .background(Color.Black.copy(alpha = 0.45f), CircleShape).padding(3.dp))
                } else {
                    Text("▶", color = Color.White, fontSize = theme.ems(1.4f))
                }
            }
        }
    }
}

// ---- Clásico

/** The profile (app.js's profileView): the header band with the photo, the name (tap to copy) and the
 *  status, the badges, the actions, the details (tap to copy), the shared media, then leave and block. */
@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
internal fun TGProfileScreen(store: TGStore, chats: TGChatsState, seed: TGChat, open: (TGRoute) -> Unit, close: () -> Unit,
                              fromChat: Boolean = false) {
    val theme = LocalTGTheme.current
    val chat = chats.chat(seed.id) ?: seed
    val shell by store.state.collectAsState()
    val model = remember(seed.id, shell.revision) { TGProfileModel(store, seed.id) }
    val tools = remember(model) { TGProfileTools(model) }
    var selected by remember(model) { mutableStateOf("info") }
    // Phase 3m: the group's or channel's «Ajustes»; the profile again after each change.
    // 5.1: the community outlives the model (a lock and unlock makes a new one): its callback reloads the current one.
    val currentModel by rememberUpdatedState(model)
    val community = remember(seed.id) { TGCommunity(store, seed.id) { currentModel.load() } }
    val scope = rememberCoroutineScope()
    val clipboard = LocalClipboardManager.current
    var muting by remember { mutableStateOf(false) }
    /** «leave», «block» or «delete» (the contact) while its confirmation is up. */
    var question by remember { mutableStateOf<String?>(null) }
    /** The groups in common, while their sheet is up. */
    var common by remember { mutableStateOf<List<TGChat>?>(null) }
    // Again when a contact is saved or deleted (here or in its form).
    val contactsRevision = store.contacts.state.collectAsState().value.revision
    LaunchedEffect(model, contactsRevision) { model.load() }
    val profile = model.profile
    val sections = profile?.sections(shell.featuresOff).orEmpty()
    val section = selected.takeIf { k -> sections.any { it.first == k } } ?: sections.firstOrNull { (key, _) -> TGSharedModel.KINDS.none { it.first == key } }?.first ?: "info"
    val width = (profile?.card?.optInt("contact_card_width", 620) ?: 620).coerceIn(320, 1200).dp
    val name = if (chat.isSelf) store.t("Saved Messages") else profile?.name ?: chat.name
    val copy: (String) -> Unit = { tgCopy(store, clipboard, it) }

    Column(Modifier.fillMaxSize()) {
        TGBar {
            TGSymbolButton("<", store.t("Volver"), close)
            TGBarTitle(store.t("Profile"))
        }
        LazyColumn(Modifier.align(Alignment.CenterHorizontally).widthIn(max = width).fillMaxSize()) {
            item("head") {
                TGCardHead(store, chat, profile, name, false, tools, copy, profileBand(profile, chat, shell.peerPalette, theme.dark))
            }
            if (profile != null) {
                item("actions") {
                    Column(Modifier.fillMaxWidth().tgSeparator(theme, "solid", color = theme.line)
                        .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.5f))) {
                        if (profile.badges.isNotEmpty()) {
                            FlowRow(Modifier.padding(horizontal = theme.emDp(0.3f), vertical = theme.emDp(0.2f)),
                                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                                profile.badges.forEach { label ->
                                    Text(store.t(label), style = theme.small(0.78f),
                                        modifier = Modifier.border(1.dp, theme.line).padding(horizontal = theme.emDp(0.35f)))
                                }
                            }
                        }
                        TGProfileActions(store, model, profile, tools, false, !fromChat && !chat.isSelf,
                            message = { open(TGRoute.Chat(chat)) }, settings = { open(TGRoute.Settings(it)) },
                            manage = { selected = "settings" }) {
                            if (chat.kind != "secret") ProfileButton(store, "Story albums", false) {
                                store.openPanel(if (chat.isSelf) "stories" else "albums", if (chat.isSelf) 0L else chat.id)
                            }
                            chat.managementItems().forEach { (page, label) ->
                                ProfileButton(store, label, false) { store.openManagement(chat, page) }
                            }
                            if (profile.manage?.canViewStats == true) ProfileButton(store, "Statistics", false) {
                                store.openPanel("stats", chat.id)
                            }
                            ProfileButton(store, if (chat.muted) "Activar sonido" else "Silenciar", false) {
                                if (chat.muted) scope.launch { store.chats.mute(chat, false) } else muting = true
                            }
                            // Phase 3k: a secret chat with this person, or this secret chat's key.
                            if (profile.startsSecret) TGButton("🔒 " + store.t("Iniciar chat secreto"), {
                                scope.launch { store.secrets.start(chat)?.let { open(TGRoute.Chat(it)) } }
                            })
                            if (profile.secret) TGButton("🔒 " + store.t("Clave de cifrado y autodestrucción"), {
                                scope.launch { store.secrets.show(profile.secretChat) }
                            })
                        }
                    }
                }
                item("sections") {
                    TGTabs(store, sections, { it == section }) { key ->
                        if (TGSharedModel.KINDS.any { it.first == key }) open(TGRoute.Shared(chat, key, TGSharedModel.tabs(sections))) else selected = key
                    }
                }
                if (section == "info") item("info") {
                    Column {
                        TGProfileInfo(store, profile, copy)
                        if (profile.person && profile.contact) TGProfileNote(store, profile, tools, false)
                        TGProfileChannel(store, model, profile, false) { open(TGRoute.Profile(it)) }
                    }
                }
                if (section !in setOf("info", "settings")) item("tab-$section") {
                    TGProfileTab(store, model, section, false) { open(TGRoute.Profile(it)) }
                }
                if (section == "info" || section == "settings")
                item("lasting") {
                    Column {
                        Spacer(Modifier.fillMaxWidth().height(theme.emDp(1.2f)).tgSeparator(theme, "solid", color = theme.line))
                        TGProfileMoreTools(store, profile, tools, false)
                        TGSheetItem(store.t(if (chat.muted) "Activar sonido" else "Silenciar")) {
                            if (chat.muted) scope.launch { store.chats.mute(chat, false) } else muting = true
                        }
                        if (section == "settings") TGSheetItem(store.t("Notifications")) { scope.launch { store.notifications.chat(chat.id, chat.name) } }
                        // Phase 3m: the members and «Ajustes» of a group or channel.
                        profile.manage?.let { manage ->
                            if (manage.viewMembers) TGSheetItem(store.t("Members")) { open(TGRoute.Members(chat, manage)) }
                            if (manage.manages) TGSheetItem(store.t("Ajustes")) { community.manage(manage) }
                        }
                        if (profile.person && profile.common > 0) {
                            TGSheetItem(store.t("Groups in common") + " (${profile.common})") {
                                scope.launch { model.commonChats()?.let { common = it } }
                            }
                        }
                        if (profile.person && profile.contact) {
                            TGSheetItem(store.t("Delete contact"), danger = true) { question = "delete" }
                        }
                        if (profile.community && profile.canLeave && profile.member) {
                            TGSheetItem(store.t("Leave"), danger = true) {
                                question = "leave"
                            }
                        }
                        if (profile.person) {
                            TGSheetItem(store.t(if (profile.blocked) "Unblock" else "Block"), danger = !profile.blocked) {
                                if (profile.blocked) scope.launch { model.block(false) }
                                else question = "block"
                            }
                        }
                        Spacer(Modifier.height(theme.emDp(2f)))
                    }
                }
            } else model.failed?.let { failed ->
                item("failed") { Box(Modifier.fillMaxWidth().height(theme.emDp(8f))) { TGEmpty(failed) } }
            }
        }
    }
    if (profile != null) TGProfileToolSheets(store, tools, profile, false)
    if (muting) TGChatMenu(store, TGMenuRequest(chat, muting = true), onDismiss = { muting = false }, open = {})
    TGCommunitySheets(store, community, modern = false) { place ->
        when (place) {
            is TGCommunityOpen.Chat -> open(TGRoute.Chat(chats.chat(place.chat.id) ?: place.chat))
            is TGCommunityOpen.Profile -> open(TGRoute.Profile(chats.chat(place.chat.id) ?: place.chat))
        }
    }
    question?.let { asked ->
        val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
        // 5.1: a second tap while the sheet slid away left or blocked twice.
        var answered by remember(asked) { mutableStateOf(false) }
        val finish: (Boolean) -> Unit = finish@{ confirmed ->
            if (answered) return@finish
            answered = true
            scope.launch { sheet.hide() }.invokeOnCompletion { question = null }
            if (confirmed) scope.launch {
                when (asked) {
                    "leave" -> model.leave()
                    "delete" -> store.contacts.delete(model.peer)
                    else -> model.block(true)
                }
            }
        }
        val verb = when (asked) {
            "leave" -> "Leave"
            "delete" -> "Delete contact"
            else -> "Block"
        }
        TGSheet({ question = null }, sheet, store.t(verb) + ": " + (profile?.name ?: name) + "?") {
            TGSheetItem(store.t("Confirm"), danger = true) { finish(true) }
            TGSheetItem(store.t("Cancelar")) { finish(false) }
        }
    }
    common?.let { list ->
        TGChoices(store.t("Groups in common"), { common = null },
            list.map { group -> TGChoice(group.name) { open(TGRoute.Chat(chats.chat(group.id) ?: group)) } } +
                TGChoice(store.t("Cancelar")) {},
            note = if (list.isEmpty()) store.t("Sin resultados.") else null)
    }
}

/** The details: name, usernames, ID, phone, birthday, members, bio and links, as app.js's info section. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGProfileInfo(store: TGStore, profile: TGProfile, copy: (String) -> Unit) {
    val theme = LocalTGTheme.current
    val hint = store.t("Copy")
    Column(Modifier.fillMaxWidth().padding(vertical = theme.emDp(0.3f))) {
        TGProfileField(store.t(profile.kindLabel), profile.name, hint, copy)
        profile.usernames.forEach { TGProfileField(store.t("Nombre de usuario"), "@$it", hint, copy) }
        TGProfileField("Telegram ID", profile.telegramId?.toString().orEmpty(), hint, copy)
        TGProfileField(store.t("Telefono internacional"), if (profile.phone.isEmpty()) "" else "+" + profile.phone.trimStart('+'), hint, copy)
        TGProfileField(store.t("Birthday"), profile.birthday, hint, copy)
        profile.savedContactAt?.let { TGProfileField(store.t("Saved in your contacts"), TGProfile.dateText(it, store.state.value.language)) }
        profile.firstMessageAt?.let { TGProfileField(store.t("First retained message"), TGProfile.dateText(it, store.state.value.language)) }
        profile.mutualContactKey?.let { TGProfileField(store.t("Contactos"), store.t(it)) }
        if (profile.person) profile.joined?.let { TGProfileField(store.t("Joined Telegram"), it.text(store.state.value.language), hint, copy) }
        if (profile.person) TGProfileField(store.t("Type"), store.t(if (profile.contact) "Contact" else "User"), hint, copy)
        profile.members?.takeIf { it > 0 }?.let { members ->
            TGProfileField(store.t("Members"), "%,d".format(members) + if (profile.online > 0) " · ${profile.online} " + store.t("Online") else "")
        }
        if (profile.admins > 0) TGProfileField(store.t("Administrators"), profile.admins.toString())
        if (profile.about.isNotEmpty()) {
            TGProfileField(store.t(if (profile.kind == "user") "Biografia" else "Description"), profile.about, store = store, emoji = profile.aboutEmoji)
        }
        if (profile.badges.isNotEmpty()) TGProfileField(store.t("Status"), profile.badges.joinToString(" · ") { store.t(it) })
        if (profile.shareLink.isNotEmpty() && profile.shareLink !in profile.links) {
            TGProfileField(store.t("Link"), profile.shareLink, hint, copy)
        }
        if (profile.links.isNotEmpty()) {
            FlowRow(Modifier.padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.4f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.35f))) {
                profile.links.forEach { url -> TGButton(url, { copy(url) }) }
            }
        }
    }
}

/** A detail (`.setting`, `.setting.copyable`): its name, quiet, over its value; with a hint, a tap copies it. */
@Composable
private fun TGProfileField(label: String, value: String, hint: String? = null, copy: ((String) -> Unit)? = null,
                           store: TGStore? = null, emoji: List<TGDraftEmoji> = emptyList()) {
    if (value.isEmpty()) return
    val theme = LocalTGTheme.current
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    Column(
        Modifier.fillMaxWidth()
            .background(if (pressed) theme.selected else Color.Transparent)
            .then(if (hint != null && copy != null) Modifier.clickable(interaction, indication = null, role = Role.Button,
                onClickLabel = hint) { copy(value) } else Modifier)
            .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.45f)),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(label, style = theme.small(0.85f, theme.muted), modifier = Modifier.weight(1f))
            if (hint != null) Text(hint, style = theme.small(0.8f, theme.muted))
        }
        TGInlineLabel(store, value, emoji, style = theme.style(TGTextStyle.BODY))
    }
}

/** Shared media (app.js's sharedView): the tabs, the filters of photos and videos, then a grid of
 *  thumbnails or a list of files, songs and links; the next page comes when the end shows. */
@Composable
internal fun TGSharedScreen(store: TGStore, chat: TGChat, kind: String, tabs: List<Pair<String, String>>, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val model = remember(chat.id) { TGSharedModel(store, chat.id, kind) }
    val scope = rememberCoroutineScope()
    var viewer by remember { mutableStateOf<TGViewerRequest?>(null) }
    val name = if (chat.isSelf) store.t("Saved Messages") else chat.name
    LaunchedEffect(model) { if (model.items == null) model.select(model.kind) }
    viewer?.let { request -> TGViewer(store, request, modern = false) { viewer = null } }
    Column(Modifier.fillMaxSize()) {
        TGBar {
            TGSymbolButton("<", store.t("Volver"), close)
            TGBarTitle(store.t("Shared media"), sub = if (chat.isSelf) store.t("Saved Messages") else chat.name)
            if (chat.kind != "secret") TGSymbolButton("▦", store.t("Media calendar"), { store.openPanel("calendar", chat.id) })
        }
        TGTabs(store, tabs, { it == model.kind || (it == "photos" && model.visual) }) {
            scope.launch { model.select(it) }
        }
        if (model.visual) TGTabs(store, TGSharedModel.FILTERS, { it == model.kind }) { scope.launch { model.select(it) } }
        Box(Modifier.weight(1f).fillMaxWidth()) {
            val items = model.items
            when {
                model.kind == "saved" -> TGSavedProfileHistory(store, chat.id, modern = false)
                items == null -> TGEmpty(store.t("Cargando..."), busy = true)
                items.isEmpty() && model.failed ->
                    TGButton(store.t("Reintentar"), { scope.launch { model.select(model.kind) } }, Modifier.align(Alignment.Center))
                items.isEmpty() -> TGEmpty(store.t("Sin resultados."))
                model.grid -> LazyVerticalGrid(GridCells.Adaptive(theme.emDp(6.5f)), Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(2.dp), horizontalArrangement = Arrangement.spacedBy(2.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    itemsIndexed(items, key = { _, item -> item.id }) { index, item ->
                        if (index == items.lastIndex) LaunchedEffect(item.id) { model.more() }
                        TGSharedCell(store, chat.id, item, modern = false,
                            Modifier.clickable(enabled = item.viewable, role = Role.Button) { viewer = model.viewer(item, name) })
                    }
                    if (model.loading) item(span = { GridItemSpan(maxLineSpan) }) { Box(Modifier.padding(theme.emDp(0.6f))) { TGSpinner(theme.muted) } }
                }
                else -> LazyColumn(Modifier.fillMaxSize()) {
                    itemsIndexed(items, key = { _, item -> item.id }) { index, item ->
                        if (index == items.lastIndex) LaunchedEffect(item.id) { model.more() }
                        TGSharedRow(model.kind, item, open = if (item.fileBox) { { scope.launch { model.open(item) } } } else null)
                    }
                    if (model.loading) item { Box(Modifier.fillMaxWidth().padding(theme.emDp(0.6f)), Alignment.Center) { TGSpinner(theme.muted) } }
                }
            }
        }
    }
}

/** `.tabs`: the chosen one framed in the text colour and bold, the rest quiet. */
@Composable
internal fun TGTabs(store: TGStore, choices: List<Pair<String, String>>, on: (String) -> Boolean, select: (String) -> Unit) {
    val theme = LocalTGTheme.current
    val scroll = rememberScrollState()
    val chosen = choices.firstOrNull { on(it.first) }?.first
    // Where each tab starts, so the row can bring the chosen one into view (opened straight at «Links»).
    val starts = remember { mutableStateMapOf<String, Int>() }
    val start = chosen?.let { starts[it] }
    LaunchedEffect(chosen, start) {
        if (start != null) scroll.animateScrollTo((start - scroll.viewportSize / 3).coerceAtLeast(0))
    }
    Row(
        Modifier.fillMaxWidth().tgSeparator(theme, "solid", color = theme.line).horizontalScroll(scroll)
            .padding(horizontal = theme.emDp(0.5f), vertical = theme.emDp(0.3f)),
        horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.2f)),
    ) {
        choices.forEach { (kind, label) ->
            val selected = on(kind)
            Box(
                Modifier.onGloballyPositioned { starts[kind] = it.positionInParent().x.toInt() }.heightIn(min = 44.dp)
                    .border(1.dp, if (selected) theme.text else Color.Transparent, theme.buttonShape)
                    .clickable(role = Role.Tab) { if (!selected || kind != "photos") select(kind) }
                    .padding(horizontal = theme.emDp(0.6f)),
                contentAlignment = Alignment.Center,
            ) {
                Text(store.t(label), style = theme.style(TGTextStyle.BODY, bold = selected, color = if (selected) theme.strong else theme.muted))
            }
        }
    }
}

/** A file, song, voice message or link (`.row`): what it is, when, who sent it; a link opens. */
@Composable
private fun TGSharedRow(kind: String, item: TGMessage, open: (() -> Unit)? = null) {
    val theme = LocalTGTheme.current
    val uri = LocalUriHandler.current
    val link = if (kind == "links") item.firstLink else null
    val detail = item.sharedDetail()
    Column(
        Modifier.fillMaxWidth().tgSeparator(theme, "dashed", color = theme.line)
            .then(when {
                link != null -> Modifier.clickable(role = Role.Button) { runCatching { uri.openUri(link) } }
                open != null -> Modifier.clickable(role = Role.Button, onClick = open)
                else -> Modifier
            })
            .padding(theme.emDp(0.7f)),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(item.sharedTitle, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.strong), maxLines = 1,
                overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
            Spacer(Modifier.size(theme.emDp(0.5f)))
            Text(TGChatTime.short(item.date), style = theme.small(0.8f, theme.muted))
        }
        if (detail.isNotEmpty()) Text(detail, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1,
            overflow = TextOverflow.Ellipsis)
    }
}
