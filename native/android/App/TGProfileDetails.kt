// The remaining profile tools use the same account-bound model in both Android designs.
package org.tgas.nativeui

import android.app.DatePickerDialog
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.InlineTextContent
import androidx.compose.foundation.text.appendInlineContent
import androidx.compose.ui.text.Placeholder
import androidx.compose.ui.text.PlaceholderVerticalAlign
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.unit.em
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.util.Calendar

/** Ids and offsets belong to a profile photo history, independent of chat message ids. */
class TGProfileGallery(private val model: TGProfileModel, private val profile: TGProfile) {
    private val store = model.store
    private data class Photo(val id: Long, val offset: Int, val kind: String, val current: Boolean = false)
    private val photos = linkedMapOf<Long, Photo>()
    private var cursor: Int? = 0

    private suspend fun page() {
        val offset = cursor ?: return
        val result = model.answer { model.client.api.profilePhotos(model.peer, model.account, offset) }?.getOrNull() as? JSONObject ?: return
        val rows = result.optJSONArray("items")
        for (index in 0 until (rows?.length() ?: 0)) {
            val row = rows!!.optJSONObject(index) ?: continue
            val id = row.optString("id").toLongOrNull() ?: continue
            photos.putIfAbsent(id, Photo(id, row.optInt("offset"), row.optString("kind", "image")))
        }
        cursor = result.optInt("next").takeIf { it > offset }
    }

    suspend fun open(): TGViewerRequest? {
        if (store.state.value.connection != "offline") page() else cursor = null
        if (!model.current()) return null
        val first = profile.photoId?.toLongOrNull()
        if ((first != null && first !in photos) || (photos.isEmpty() && profile.hasPhoto != false)) {
            val entry = Photo(first ?: 0, 0, "image", true)
            val history = photos.values.toList()
            photos.clear()
            photos[entry.id] = entry
            history.forEach { photos[it.id] = it }
        }
        fun entries() = photos.values.map { TGMessage(id = it.id, kind = it.kind, visual = true) }
        val selected = entries().firstOrNull()
        if (selected == null) { store.showToast(store.t("No photo.")); return null }
        return TGViewerRequest(model.peer, store.t("Profile photo") + " · " + profile.name, selected, ::entries,
            more = if (cursor == null) null else suspend { page(); cursor != null }, profilePhotos = this)
    }

    fun url(id: Long, thumb: Boolean): String {
        val query = mutableMapOf("peer" to model.peer.toString())
        // 5.1: getValue threw (and closed the app) for an id the history no longer had; the current photo instead.
        val row = photos[id] ?: Photo(id, 0, "image", current = true)
        if (row.current) {
            query["big"] = if (thumb) "0" else "1"
            query["v"] = profile.photoId ?: "current"
            return model.client.resource("/avatar", query)
        }
        query.putAll(mapOf("account" to model.account.orEmpty(), "photo" to id.toString(),
            "offset" to row.offset.toString(), "thumb" to if (thumb) "1" else "0"))
        return model.client.resource("/profile-photo", query)
    }

    suspend fun export(id: Long, action: String) {
        val row = photos[id] ?: return
        if (!model.current()) return
        val status = store.t("Downloading…")
        store.showToast(status)
        val result = model.answer { model.client.api.openProfilePhoto(model.peer, model.account, action,
            photo = if (row.current) null else id.toString(), offset = row.offset) }?.getOrNull() as? JSONObject ?: return
        when {
            !result.optBoolean("opened") -> store.showToast(store.t("Could not open the file."))
            action == "save" -> store.showToast(store.t("Saved to Downloads/TG-ASCII."))
            else -> store.dismissToast(status)
        }
    }
}

private fun JSONArray?.objects(): List<JSONObject> = (0 until (this?.length() ?: 0)).mapNotNull { this?.optJSONObject(it) }

private data class ContactPhoto(val key: String, val suggest: Boolean)

internal class TGProfileTools(val model: TGProfileModel) {
    var sheet by mutableStateOf<String?>(null)
    var gallery by mutableStateOf<TGViewerRequest?>(null)
    var busy by mutableStateOf(false)
    private var staged by mutableStateOf<ContactPhoto?>(null)
    val suggesting get() = staged?.suggest == true
    private val store = model.store
    private val api get() = model.client.api

    suspend fun photos(profile: TGProfile) {
        if (busy) return
        busy = true
        try { gallery = TGProfileGallery(model, profile).open() } finally { busy = false }
    }

    suspend fun pick(suggest: Boolean) {
        if (busy || !model.current()) return
        busy = true
        val keys = mutableListOf<String>()
        try {
            model.answer {
                // A stale picker result still owns the returned staged files.
                val chosen = withContext(NonCancellable) {
                    TGAttachment.list(api.pickFiles(kind = "gallery")).map { it.key }.also { keys.addAll(it) }
                }
                chosen
            } ?: return
            if (keys.isNotEmpty() && model.current()) {
                staged = ContactPhoto(keys.removeAt(0), suggest)
                sheet = "photo"
            }
        } finally {
            busy = false
            discard(keys)
        }
    }

    private fun discard(keys: List<String>) {
        // Staging is shared by the process. Release exactly the keys this picker created, even after an account switch.
        if (keys.isNotEmpty()) store.launch { runCatching { store.client.api.discardFiles(JSONArray(keys)) } }
    }

    fun dismiss() {
        val old = staged
        staged = null
        sheet = null
        if (old != null) discard(listOf(old.key))
    }

    suspend fun savePhoto(): Boolean {
        val photo = staged ?: return false
        staged = null
        val ok = model.answer { api.contactPhoto(model.peer, photo.key, photo.suggest) } != null
        if (!ok) discard(listOf(photo.key))
        if (ok) {
            store.showToast(store.t(if (photo.suggest) "Photo suggested." else "Photo saved."))
            if (!photo.suggest) model.load()
        }
        // The core consumes the staged file on both success and failure.
        return true
    }
}

@Composable
internal fun ProfileButton(store: TGStore, key: String, modern: Boolean, enabled: Boolean = true, click: () -> Unit) {
    if (modern) TextButton(click, enabled = enabled) { Text(store.t(key)) }
    else TGButton(store.t(key), click, enabled = enabled)
}

@Composable
internal fun TGProfileToolSheets(store: TGStore, tools: TGProfileTools, profile: TGProfile, modern: Boolean) {
    val model = tools.model
    val api = model.client.api
    val close = tools::dismiss
    DisposableEffect(tools) { onDispose { tools.dismiss() } }
    tools.gallery?.let { TGViewer(store, it, modern) { tools.gallery = null } }
    model.playingMusic?.let { song -> TGProfilePlayer(model, song, modern) { model.playingMusic = null } }
    when (tools.sheet) {
        "intro" -> TGIntroEditor(model, profile, modern, close)
        "hours", "location" -> TGBusinessEditor(model, tools.sheet == "hours", modern, close)
        "note" -> {
            var note by remember { mutableStateOf(profile.note) }
            TGComposeForm(store, store.t("Note (only you can see it)"), store.t("Save"), modern, note.length <= 4096,
                submit = {
                    val ok = model.answer { api.contactNote(profile.id, note) } != null
                    if (ok) model.updateNote(note)
                    ok
                }, onGone = close) {
                // 5.1: a paste past the limit was dropped whole; it is cut at the limit instead.
                TGComposeField(store.t("Note (only you can see it)"), note, { note = it.take(4096) }, modern, lines = 4)
            }
        }
        "birthday" -> {
            val context = LocalContext.current
            var date by remember { mutableStateOf<Calendar?>(null) }
            var picker by remember { mutableStateOf<DatePickerDialog?>(null) }
            DisposableEffect(Unit) { onDispose { picker?.dismiss() } }
            TGComposeForm(store, store.t("Suggest a birthday"), store.t("Suggest"), modern, date != null,
                submit = {
                    val whenBorn = date!!
                    val ok = model.answer { api.suggestBirthday(profile.id, whenBorn.get(Calendar.DAY_OF_MONTH),
                        whenBorn.get(Calendar.MONTH) + 1, whenBorn.get(Calendar.YEAR)) } != null
                    if (ok) store.showToast(store.t("Birthday suggested."))
                    ok
                }, onGone = close) {
                val label = date?.let { TGProfile.dateText(it.timeInMillis / 1000, store.state.value.language) }
                val choose = {
                    val cal = date ?: Calendar.getInstance()
                    picker = DatePickerDialog(context, { _, year, month, day ->
                        date = Calendar.getInstance().apply { set(year, month, day) }
                    }, cal.get(Calendar.YEAR), cal.get(Calendar.MONTH), cal.get(Calendar.DAY_OF_MONTH)).also {
                        // 5.1: a birthday cannot be in the future.
                        it.datePicker.maxDate = System.currentTimeMillis()
                        it.show()
                    }
                    Unit
                }
                if (modern) TextButton(choose) { Text(label ?: store.t("Birthday")) }
                else TGButton(label ?: store.t("Birthday"), choose)
            }
        }
        "photo" -> {
            val question = if (tools.suggesting) "Suggest this photo to {name}? They decide whether to use it."
                else "Set this photo for {name}? Only you will see it."
            TGComposeForm(store, store.t(if (tools.suggesting) "Suggest a photo" else "Set a photo for this contact"),
                store.t(if (tools.suggesting) "Suggest" else "Save"), modern, true, tools::savePhoto, close) {
                    Text(store.t(question).replace("{name}", profile.name), style = LocalTGTheme.current.style(TGTextStyle.BODY))
            }
        }
        "remove" -> TGSettingQuestion(store, modern, store.t("Remove the photo you set") + "?", true, action = {
            if (model.answer { api.contactPhoto(profile.id) } != null) {
                store.showToast(store.t("Photo removed.")); model.load()
            }
        }, onGone = close)
        "appearance" -> TGProfileAppearance(model, modern, close)
    }
}

@Composable
internal fun TGProfileMoreTools(store: TGStore, profile: TGProfile, tools: TGProfileTools, modern: Boolean) {
    if (!profile.person) return
    val scope = rememberCoroutineScope()
    Column {
        if (profile.contact && profile.birthday.isEmpty())
            ProfileButton(store, "Suggest a birthday", modern) { tools.sheet = "birthday" }
        if (profile.hasPhoto != true)
            ProfileButton(store, "Suggest a photo", modern, !tools.busy) { scope.launch { tools.pick(true) } }
        ProfileButton(store, "Set a photo for this contact", modern, !tools.busy) { scope.launch { tools.pick(false) } }
        if (profile.personalPhoto) ProfileButton(store, "Remove the photo you set", modern) { tools.sheet = "remove" }
    }
}

internal val profileActions = linkedMapOf("message" to "Abrir chat", "call" to "Call", "video_call" to "Video call",
    "notifications" to "Notifications", "edit_contact" to "Edit contact", "share" to "Share contact", "qr_code" to "QR code",
    "add_username" to "Add by username", "membership" to "Unirse / salir", "edit_self" to "Editar mi perfil",
    "profile_design" to "Diseño del perfil", "refresh" to "Actualizar", "manage" to "Ajustes")
internal val profileSections = linkedMapOf("info" to "Informacion", "photos" to "Photos", "files" to "Files",
    "audio" to "Audio", "voice" to "Voice messages", "links" to "Links", "gifs" to "GIF", "saved" to "Saved", "polls" to "Encuestas",
    "posts" to "Publicaciones", "gifts" to "Regalos", "profile_music" to "Música del perfil",
    "similar" to "Canales similares", "settings" to "Ajustes")
internal fun JSONObject.strings(key: String) = optJSONArray(key).let { values ->
    (0 until (values?.length() ?: 0)).map { values!!.getString(it) }
}

internal fun JSONObject.ordered(group: String, possible: Set<String>): List<String> {
    val order = strings("contact_${group}_order")
    val hidden = strings("contact_hidden_${group}s")
    return (order + possible).distinct().filter { it in possible && it !in hidden }
}

internal fun TGProfile.sections(off: Set<String>): List<Pair<String, String>> {
    val required = mapOf("posts" to "stories", "polls" to "polls", "gifts" to "stars_gifts", "links" to "links")
    return card.ordered("section", profileSections.keys).filter {
        required[it] !in off && (it != "saved" || !secret) && (it != "similar" || kind == "channel") && (it != "profile_music" || kind == "user")
    }.map { it to profileSections.getValue(it) }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun TGProfileActions(store: TGStore, model: TGProfileModel, profile: TGProfile, tools: TGProfileTools,
                              modern: Boolean, showMessage: Boolean, message: () -> Unit, settings: (TGSettingsTab) -> Unit,
                              manage: () -> Unit, other: @Composable () -> Unit) {
    val scope = rememberCoroutineScope()
    val keyLabels = profileActions.toMutableMap()
    val clicks = linkedMapOf<String, () -> Unit>()
    if (showMessage) clicks["message"] = message
    // Phase 3s: «Call» and «Video call», when calls work here and the person takes them.
    if (store.calls.dials(profile) && profile.phoneCalls) clicks["call"] = { store.launch { store.calls.start(profile.id, video = false) } }
    if (store.calls.dials(profile) && profile.videoCalls) clicks["video_call"] = { store.launch { store.calls.start(profile.id, video = true) } }
    clicks["notifications"] = { scope.launch { store.notifications.chat(profile.id, profile.name) } }
    if (profile.person) {
        keyLabels["edit_contact"] = if (profile.contact) "Edit contact" else "Add contact"
        clicks["edit_contact"] = model::contactForm
        clicks["share"] = { store.sharing.show(TGShareRequest.Contacts(listOf(profile.id))) }
        // 4.2: the person's QR code (yours from your own profile).
        clicks["qr_code"] = { store.qrCode.value = TGQRRequest(if (profile.isSelf) null else profile.id) }
    }
    clicks["add_username"] = { store.contacts.show(TGContactForm.Username) }
    if (profile.community && (profile.canJoin || !profile.member)) {
        keyLabels["membership"] = "Unirse"
        clicks["membership"] = { scope.launch { model.join() } }
    }
    if (profile.isSelf) {
        clicks["edit_self"] = { settings(TGSettingsTab.ACCOUNT) }
        clicks["profile_design"] = { settings(TGSettingsTab.PREMIUM) }
    }
    clicks["refresh"] = { scope.launch { model.load() } }
    clicks["manage"] = manage
    FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        profile.card.ordered("action", clicks.keys).forEach { id ->
            ProfileButton(store, keyLabels.getValue(id), modern, click = clicks.getValue(id))
        }
        other()
        if (profile.isSelf && profile.premium) {
            ProfileButton(store, "Business introduction", modern) { tools.sheet = "intro" }
            ProfileButton(store, "Business hours", modern) { tools.sheet = "hours" }
            ProfileButton(store, "Business location", modern) { tools.sheet = "location" }
        }
        ProfileButton(store, "Apariencia", modern) { tools.sheet = "appearance" }
    }
}

/** One tab's rows of a profile, kept by [TGProfileModel] while the profile is open. */
internal class TGProfileTabPage {
    var items by mutableStateOf(emptyList<JSONObject>())
    var next by mutableStateOf<Any?>(0)
    var busy by mutableStateOf(false)
    var error by mutableStateOf<String?>(null)
    /** Its first page came (or failed): until then it says «Cargando...», not «No results.». */
    var tried by mutableStateOf(false)
}

@Composable
internal fun TGProfileTab(store: TGStore, model: TGProfileModel, kind: String, modern: Boolean, open: (TGChat) -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val page = remember(model, kind) { model.tabPages.getOrPut(kind) { TGProfileTabPage() } }
    val items = page.items
    val next = page.next
    val busy = page.busy
    val error = page.error
    suspend fun load() {
        val offset = page.next ?: return
        if (page.busy) return
        page.busy = true
        try {
            val result = model.answer { model.client.api.profileTab(model.peer, kind, offset) }?.getOrNull() as? JSONObject
            if (result == null) { page.error = store.state.value.toast ?: store.t("Error"); page.tried = true; return }
            page.error = null
            page.items = page.items + result.optJSONArray("items").objects()
            // Gift cursors are opaque strings. The other cursors are integers.
            page.next = result.opt("next")?.takeUnless { it == JSONObject.NULL || it == offset }
            page.tried = true
        } finally { page.busy = false }
    }
    // 5.1: only when the page has nothing yet (it comes back from the model when the row scrolls into view again).
    LaunchedEffect(model, kind, page.tried) { if (!page.tried) load() }
    Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items.forEach { row ->
            fun text(key: String) = if (row.isNull(key)) "" else row.optString(key)
            val date = row.optLong("date").takeIf { it > 0 }?.let { TGProfile.dateText(it, store.state.value.language) }
            when (kind) {
                "similar" -> {
                    val peer = row.optLong("id")
                    val chat = store.chats.state.value.chat(peer) ?: TGChat(peer, text("name"), kind = "channel", photo = "current")
                    Row(Modifier.fillMaxWidth().clickable(role = Role.Button) { open(chat) }.padding(6.dp),
                        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        if (modern) TGModernChatAvatar(store, chat, 42.dp) else TGChatAvatar(store, chat, 40.dp)
                        Column {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(chat.name, style = theme.style(TGTextStyle.BODY))
                                text("emoji_status").takeIf { it.isNotBlank() }?.let {
                                    TGStickerImage(store, it, "★", 18.dp, client = model.client)
                                }
                            }
                            Text(store.t(if (row.optBoolean("member")) "Joined" else "Channel"), style = theme.small(0.84f, theme.muted))
                        }
                    }
                }
                "gifts" -> Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    text("sticker").takeIf { it.isNotBlank() }?.let { TGStickerImage(store, it, "★", 40.dp, client = model.client) }
                    Column {
                        Text(listOf(text("title").ifEmpty { store.t("Gift") }, text("from"),
                            row.optInt("stars").takeIf { it > 0 }?.let { "★ $it" }.orEmpty()).filter { it.isNotBlank() }.joinToString(" · "),
                            style = theme.style(TGTextStyle.BODY))
                        date?.let { Text(it, style = theme.small(0.84f, theme.muted)) }
                    }
                }
                "profile_music" -> {
                    TGTrackRow(store, row) { model.playingMusic = row }
                }
                else -> {
                    Text((if (text("kind") == "video") "▶ " else "▣ ") + text("caption").ifEmpty { store.t("Story") }, style = theme.style(TGTextStyle.BODY))
                    date?.let { Text(it, style = theme.small(0.84f, theme.muted)) }
                }
            }
        }
        when {
            busy || !page.tried -> Text(store.t("Cargando..."), style = theme.small(0.9f, theme.muted))
            error != null -> {
                Text(error, style = theme.small(0.9f, theme.danger))
                ProfileButton(store, "Reintentar", modern) { scope.launch { load() } }
            }
            items.isEmpty() -> Text(store.t("No results."), style = theme.small(0.9f, theme.muted))
        }
        if (next != null && !busy && error == null && page.tried) ProfileButton(store, "More", modern) { scope.launch { load() } }
    }
}

@Composable
internal fun TGProfileChannel(store: TGStore, model: TGProfileModel, profile: TGProfile, modern: Boolean, open: (TGChat) -> Unit) {
    val peer = profile.personalChannel ?: return
    val channel = store.chats.state.value.chat(peer) ?: TGChat(peer, store.t("Personal channel"), kind = "channel")
    val message = profile.channelMessage
    val navigate = LocalTGGalleryNavigation.current
    var preview by remember(model, peer, message) { mutableStateOf<JSONObject?>(null) }
    LaunchedEffect(model, peer, message) {
        if (message != null && message > 0) {
            preview = model.answer { model.client.api.personalChannelPreview(peer, message) }?.getOrNull() as? JSONObject
        }
    }
    Column(Modifier.fillMaxWidth().padding(horizontal = 10.dp)) {
        ProfileButton(store, "Personal channel", modern) { open(channel) }
        preview?.let { data ->
            val summary = data.optString("text").ifEmpty { store.t("Go to message") }
            Row(Modifier.fillMaxWidth().clickable(role = Role.Button, enabled = message != null && navigate != null) {
                val revision = store.state.value.revision
                val target = TGGalleryTarget(peer, channel, message!!)
                navigate?.invoke(target)
                store.launch { target.reveal(store, revision) }
            }.padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
                TGProfilePreviewText(model, summary, data.optJSONArray("emojis"))
            }
        }
    }
}

@Composable
private fun TGProfilePreviewText(model: TGProfileModel, summary: String, emojis: JSONArray?) {
    val store = model.store
    val theme = LocalTGTheme.current
    if (emojis == null || emojis.length() == 0 || store.state.value.asciiText) {
        Text(summary, style = theme.style(TGTextStyle.BODY))
        return
    }
    val pictures = mutableMapOf<String, InlineTextContent>()
    val text = buildAnnotatedString {
        var offset = 0
        for (index in 0 until emojis.length()) {
            val item = emojis.optJSONArray(index) ?: continue
            val id = item.optString(0)
            val alt = item.optString(1)
            if (id.isEmpty() || alt.isEmpty()) continue
            val at = summary.indexOf(alt, offset)
            if (at < 0) continue
            append(summary.substring(offset, at))
            val key = "emoji-$index"
            appendInlineContent(key, alt)
            pictures[key] = InlineTextContent(Placeholder(1.em, 1.em, PlaceholderVerticalAlign.TextCenter)) {
                TGStickerImage(store, id, alt, 18.dp, client = model.client)
            }
            offset = at + alt.length
        }
        append(summary.substring(offset))
    }
    Text(text, inlineContent = pictures, style = theme.style(TGTextStyle.BODY))
}

@Composable
internal fun TGCardHead(store: TGStore, chat: TGChat, profile: TGProfile?, name: String, modern: Boolean,
                        tools: TGProfileTools, copy: (String) -> Unit, band: TGProfileBand) {
    val theme = LocalTGTheme.current
    val card = profile?.card ?: JSONObject()
    val scope = rememberCoroutineScope()
    val padding = when (card.optString("contact_density")) { "compact" -> 8; "spacious" -> 24; else -> 16 }.dp
    val ink = band.ink ?: theme.strong
    val nameBrush = remember(card, theme.gradientClock) { card.contactBrush("contact_text", theme) }
    val centered = card.optString("contact_alignment", if (modern) "center" else "left") == "center"
    val border = card.optInt("contact_border_width")
    var header = Modifier.fillMaxWidth()
    if (!modern) header = header.clipToBounds()
    if (!modern && band.colors.isNotEmpty()) header = header.tgBrush(band.gradient ?: Brush.linearGradient(band.colors))
    if (border > 0) {
        val brush = card.contactBrush("contact_border_color", theme)
        header = if (brush != null) header.tgBorder(border.dp, brush, RectangleShape)
            else header.border(border.dp, card.optString("contact_border_color").takeIf(TG_COLOR::matches)?.let(TGTheme::hex) ?: theme.line)
    }
    val size = card.optInt("contact_avatar_size", if (modern) 96 else 60).coerceIn(48, 192).dp
    val face: @Composable () -> Unit = {
        val shape = if (card.optBoolean("contact_round_avatar", true)) CircleShape else RectangleShape
        val accent = card.optString("contact_accent").takeIf { it.startsWith("#") }?.let(TGTheme::hex)
        val photoId = if (!tools.model.current() || profile?.hasPhoto == false) null else profile?.photoId ?: chat.photo
        val url = photoId?.let { tools.model.client.resource("/avatar", mapOf("peer" to chat.id.toString(), "v" to it)) }
        // 5.1: with no cache, the header flashed the initials every time the profile opened, and on a new photo or a
        // failed load. It starts from the shared cache and keeps the picture it has until another one is ready.
        val picture by key(chat.id) {
            produceState(url?.let { mediaCache.get(it) }, url) {
                value = if (url == null) null else mediaCache.get(url) ?: fetchImage(url)?.also { mediaCache.put(url, it) } ?: value
            }
        }
        Box(Modifier.size(size)) {
            // Centre on the avatar in either alignment. Only the header clips the pattern.
            if (band.icon != null) {
                TGPeerPattern(store, band.icon, ink, Modifier.matchParentSize()
                    .wrapContentSize(Alignment.Center, unbounded = true).size(size * 4f, size * 2.4f), profile = true)
            }
            Box(Modifier.matchParentSize().clip(shape).tgFill(accent ?: TGTheme.hex(TGChat.PALETTE[chat.palette(theme.presentation.peerColors)].first),
                card.contactBrush("contact_accent", theme))
                .clickable(enabled = profile != null && !tools.busy, role = Role.Button, onClickLabel = store.t("Profile photo")) {
                    if (profile != null) scope.launch { tools.photos(profile) }
                }, contentAlignment = Alignment.Center) {
                picture?.let { Image(it, store.t("Profile photo"), Modifier.fillMaxSize(), contentScale = ContentScale.Crop) }
                    ?: Text(chat.initials, color = Color.White, fontSize = with(LocalDensity.current) { (size * 0.35f).toSp() })
                if (tools.busy) TGSpinner(theme.controlStrong)
            }
        }
    }
    val labels: @Composable () -> Unit = {
        Column(horizontalAlignment = if (centered) Alignment.CenterHorizontally else Alignment.Start) {
            // 4.3 (point 17): the emoji status apart from the name; a tap on it opens the pack it comes from.
            val badge = profile?.emojiStatus ?: chat.emojiStatus
            val live = badge?.active()?.takeIf { !store.state.value.asciiText }
            var pack by remember { mutableStateOf<String?>(null) }
            val nameStyle = theme.style(if (modern) TGTextStyle.TITLE2 else TGTextStyle.HEADLINE, bold = true, color = band.ink ?: theme.title,
                brush = if (band.ink == null) theme.titleBrush else nameBrush)
            Row(verticalAlignment = Alignment.CenterVertically) {
                TGVerificationIcon(store, profile?.verificationIcon ?: chat.verificationIcon)
                TGInlineLabel(store, name, profile?.nameEmoji ?: chat.nameEmoji, if (live == null) badge else null, style = nameStyle,
                    modifier = Modifier.weight(1f, fill = false).clickable(role = Role.Button, onClickLabel = store.t("Copy")) { copy(name) })
                if (live != null) {
                    Spacer(Modifier.width(6.dp))
                    Box(Modifier.clickable(role = Role.Button, onClickLabel = store.t("View pack")) { pack = live.id }) {
                        TGReactionEmoji(store, live.id, nameStyle, if (modern) 26.dp else 22.dp)
                    }
                }
            }
            pack?.let { id -> TGPackSheetHost(store, id, modern) { pack = null } }
            val status = when {
                profile?.deleted == true -> store.t("Deleted account")
                profile?.activeUsers != null -> store.botAudience(profile.activeUsers)
                chat.activeUsers != null -> store.botAudience(chat.activeUsers)
                profile == null -> store.t("Cargando...")
                else -> profile.status
            }
            if (status.isNotBlank()) Text(status, style = theme.small(0.9f, ink.copy(alpha = 0.8f), brush = nameBrush))
            profile?.savedMusic?.let { song -> TGTrackRow(store, song, color = ink) { tools.model.playingMusic = song } }
            if (profile?.isSelf == true) TGAddProfileMusic(tools.model, modern)
            if (profile?.mainApp == true || chat.mainApp) TGMainAppShortcut(store, chat, modern)
            if (modern && !profile?.badges.isNullOrEmpty()) Text(profile!!.badges.joinToString(" · ") { store.t(it) }, style = theme.small(0.85f, ink, brush = nameBrush))
        }
    }
    if (centered) Column(header.padding(padding), horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(padding / 2)) { face(); labels() }
    else Row(header.padding(padding), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(padding / 2)) { face(); labels() }
}

@Composable
internal fun TGProfileNote(store: TGStore, profile: TGProfile, tools: TGProfileTools, modern: Boolean) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().background(if (modern) theme.panel else Color.Transparent)
        .clickable(role = Role.Button) { tools.sheet = "note" }.padding(12.dp)) {
        Text(store.t("Note (only you can see it)"), style = theme.small(0.85f, theme.muted))
        Text(profile.note.ifEmpty { "+" }, style = theme.style(TGTextStyle.BODY))
    }
}
