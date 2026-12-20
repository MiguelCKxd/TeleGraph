// Profile music and empty private conversations share the active account's authenticated client.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject

@Composable
internal fun BoxScope.TGEmptyConversation(store: TGStore, chat: TGChat, state: TGConversationState) {
    val theme = LocalTGTheme.current
    val owner = state.account
    if (owner == null || state.threadRoot != null || state.preview || state.peer != chat.id) {
        TGEmpty(store.t("No hay mensajes en este chat."))
        return
    }
    // A cold open returns cached content before the authoritative history event. Never show a
    // greeting for a cache miss. Recover once after a lost event, then offer a manual retry.
    if (!state.historyConfirmed) {
        TGChatLoading(store)
        LaunchedEffect(owner, chat.id) {
            delay(8_000)
            store.conversation.missingHistory(retry = true)
            delay(15_000)
            store.conversation.missingHistory(retry = false)
        }
        return
    }
    if (!state.composes || chat.kind != "user" || chat.isSelf) {
        TGEmpty(store.t("No hay mensajes en este chat."))
        return
    }
    val intro by produceState<JSONObject?>(null, owner, chat.id) {
        try {
            value = store.client.forAccount(owner).api.greeting(owner, chat.id) as? JSONObject
        } catch (error: Exception) {
            if (error is CancellationException) throw error
        }
    }
    val data = intro
    if (data == null) {
        TGEmpty(store.t("No hay mensajes en este chat."))
        return
    }
    val business = data.optBoolean("business")
    val title = data.optString("title").ifBlank { if (business) "" else store.t("No messages yet") }
    val description = data.optString("description").ifBlank { if (business) "" else store.t("Send a message or tap the sticker") }
    var sending by remember(owner, chat.id) { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    Column(Modifier.align(Alignment.Center).padding(20.dp).widthIn(max = 300.dp).clip(RoundedCornerShape(20.dp))
        .background(theme.panel.copy(alpha = .94f)).verticalScroll(rememberScrollState()).padding(18.dp),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (title.isNotBlank()) Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.text),
            textAlign = TextAlign.Center)
        if (description.isNotBlank()) Text(description, style = theme.style(TGTextStyle.BODY, color = theme.text),
            textAlign = TextAlign.Center)
        val sticker = TGStickerDoc.from(data.optJSONObject("sticker"))
        sticker?.docId?.let { id ->
            TGStickerImage(store, id, sticker.emoji, 148.dp, Modifier.clickable(enabled = !sending,
                role = Role.Button, onClickLabel = store.t("Enviar")) {
                if (!sending) {
                    sending = true
                    scope.launch {
                        val now = store.conversation.state.value
                        if (now.peer == chat.id && now.account == owner && now.messages.isEmpty() &&
                            now.pending.isEmpty() && now.composes && !store.state.value.locked) {
                            if (!store.conversation.sendSticker(id)) sending = false
                        } else sending = false
                    }
                }
            })
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGIntroEditor(model: TGProfileModel, profile: TGProfile, modern: Boolean, close: () -> Unit) {
    val store = model.store
    val scope = rememberCoroutineScope()
    val owner = model.account ?: return
    if (!profile.isSelf || !profile.premium || !model.current()) return
    var title by remember { mutableStateOf(profile.businessIntro?.optString("title").orEmpty()) }
    var description by remember { mutableStateOf(profile.businessIntro?.optString("description").orEmpty()) }
    var document by remember { mutableStateOf(profile.businessIntro?.opt("sticker") as? String) }
    var picking by remember { mutableStateOf(false) }
    TGComposeForm(store, store.t("Business introduction"), store.t("Save"), modern, ready = true,
        submit = {
            val answer = model.answer { model.client.api.businessIntro(owner, title.trim(), description.trim(), document) }
            val saved = answer?.getOrNull() == true
            if (saved) {
                val data = JSONObject().put("title", title.trim()).put("description", description.trim()).put("sticker", document)
                model.updateIntroduction(data.takeIf { title.isNotBlank() || description.isNotBlank() || document != null })
            }
            saved
        }, onGone = close) {
        TGComposeField(store.t("Title"), title, { if (it.codePointCount(0, it.length) <= 32) title = it }, modern)
        TGComposeField(store.t("Description"), description, { if (it.codePointCount(0, it.length) <= 70) description = it }, modern, lines = 4)
        document?.let { TGStickerImage(store, it, "👋", 104.dp, Modifier.align(Alignment.CenterHorizontally), client = model.client) }
        Row {
            ProfileButton(store, "Stickers", modern) { picking = true }
            if (document != null) ProfileButton(store, "Remove", modern) { document = null }
        }
        ProfileButton(store, "Reset", modern) { title = ""; description = ""; document = null }
    }
    if (picking) {
        val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
        TGStickerSheet(store, sheet, modern, TGMessageTool.Stickers(custom = false),
            then = { after -> scope.launch { sheet.hide(); picking = false; if (model.current()) after() } },
            run = { task -> store.launch(task) }, gone = { picking = false },
            pick = { document = it }, pickTitle = store.t("Stickers"))
    }
}

internal val TGMessage.profileSong: Boolean get() = kind == "audio" && !voice && !service && !protected

internal suspend fun TGStore.saveProfileSong(peer: Long, message: TGMessage) {
    val state = conversation.state.value
    val owner = state.account ?: return
    if (!message.profileSong || state.peer != peer || state.message(message.id)?.profileSong != true ||
        this.state.value.locked || this.state.value.account != owner) return
    try {
        val ok = client.forAccount(owner).api.profileMusicSave(owner, message.id.toString(), peer = peer)
        if (this.state.value.account == owner && !this.state.value.locked) showToast(t(if (ok == true) "Saved." else "Error"))
    } catch (error: Exception) {
        if (error is CancellationException) throw error
        if (this.state.value.account == owner && !this.state.value.locked)
            showToast((error as? TGClientError.Core)?.message ?: t("Error"))
    }
}

private fun JSONObject.songName(store: TGStore) = listOf(optString("performer"), optString("title"))
    .filter { it.isNotBlank() }.joinToString(" – ").ifEmpty { store.t("Audio") }

private fun clock(seconds: Int): String = "%d:%02d".format(seconds / 60, seconds % 60)

@Composable
internal fun TGTrackRow(store: TGStore, song: JSONObject, color: Color = LocalTGTheme.current.text, play: () -> Unit) {
    val theme = LocalTGTheme.current
    Row(Modifier.clip(theme.buttonShape).background(color.copy(alpha = .07f))
        .clickable(role = Role.Button, onClickLabel = store.t("Play"), onClick = play)
        .padding(horizontal = 10.dp, vertical = 9.dp), horizontalArrangement = Arrangement.spacedBy(6.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Icon(Icons.Filled.PlayArrow, null, tint = color, modifier = Modifier.size(20.dp))
        Text(song.songName(store), style = theme.small(0.94f, color), maxLines = 1, overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f, fill = false))
        val seconds = song.optInt("duration")
        if (seconds > 0) Text(clock(seconds), style = theme.small(0.8f, color.copy(alpha = .85f)))
    }
}

/** Music always comes from a permitted Telegram audio document, never a voice note or a local path. */
@Composable
internal fun TGAddProfileMusic(model: TGProfileModel, modern: Boolean) {
    val store = model.store
    val owner = model.account ?: return
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var open by remember(model) { mutableStateOf(false) }
    var saving by remember(model) { mutableStateOf(false) }
    val page = model.tabPages["profile_music"]
    ProfileButton(store, "Add music", modern, enabled = !saving && page?.busy != true) { open = true }
    if (!open) return
    val shell by store.state.collectAsState()
    if (shell.locked || shell.account != owner || !model.current()) {
        LaunchedEffect(Unit) { open = false }
        return
    }
    var query by remember { mutableStateOf("") }
    var request by remember { mutableStateOf(0) }
    var reading by remember { mutableStateOf(true) }
    var failed by remember { mutableStateOf(false) }
    var songs by remember { mutableStateOf(emptyList<JSONObject>()) }
    LaunchedEffect(request) {
        reading = true
        failed = false
        songs = emptyList()
        val rows = model.answer {
            model.client.call("profile_music_search", mapOf("account" to owner, "query" to query))
        }?.getOrNull() as? JSONArray
        if (rows == null) failed = true else songs = (0 until rows.length()).mapNotNull { rows.optJSONObject(it) }
        reading = false
    }
    fun add(row: JSONObject) {
        if (saving || !model.current() || reading) return
        saving = true
        scope.launch {
            try {
                val ok = model.answer {
                    model.client.call("profile_music_save", mapOf("account" to owner, "peer" to row.optLong("peer"),
                        "id" to row.optString("message"), "expected" to row.optString("id")))
                }?.getOrNull() == true
                if (!ok) { failed = true; return@launch }
                model.tabPages["profile_music"]?.apply {
                    items = emptyList()
                    next = 0
                    tried = false
                    error = null
                }
                model.updateMusic(row)
                open = false
                store.showToast(store.t("Saved."))
                model.load()
            } finally { saving = false }
        }
    }
    Dialog(onDismissRequest = { if (!saving) open = false }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxSize().background(theme.background).imePadding().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(store.t("Add music"), Modifier.weight(1f), style = theme.style(TGTextStyle.HEADLINE, color = theme.text))
                TextButton({ open = false }, enabled = !saving) { Text(store.t("Cerrar")) }
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(query, { query = it.take(160) }, Modifier.weight(1f), singleLine = true,
                    enabled = !saving, label = { Text(store.t("Search music in your chats")) })
                TextButton({ request++ }, enabled = !saving) { Text(store.t("Buscar")) }
            }
            if (reading || saving) TGSpinner(theme.controlStrong)
            if (failed) Text(store.t("Error"), style = theme.small(0.9f, theme.danger))
            else if (!reading && songs.isEmpty()) Text(store.t("No results."), style = theme.small(0.9f, theme.muted))
            LazyColumn(Modifier.fillMaxWidth().weight(1f)) {
                items(songs, key = { it.optString("id") }) { row ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(row.songName(store), Modifier.weight(1f), style = theme.style(TGTextStyle.BODY, color = theme.text),
                            maxLines = 2, overflow = TextOverflow.Ellipsis)
                        TextButton({ add(row) }, enabled = !saving, modifier = Modifier.widthIn(max = 144.dp)) {
                            Text(store.t("Add to profile"))
                        }
                    }
                }
            }
        }
    }
}

/** Reuse the chat player's MediaSession, audio focus, headphone removal and lock-screen support. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGProfilePlayer(model: TGProfileModel, first: JSONObject, modern: Boolean, close: () -> Unit) {
    val store = model.store
    val state by store.state.collectAsState()
    if (state.locked || state.account != model.account || !model.current()) {
        LaunchedEffect(Unit) { close() }
        return
    }
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val content: @Composable ColumnScope.() -> Unit = {
        TGChatAudioProvider(store) { Playlist(model, first, modern, close) }
    }
    if (modern) TGToolModernSheet(sheet, store.t("Música del perfil"), store.t("Cerrar"), close, close, content = content)
    else TGSheet(close, sheet, store.t("Música del perfil")) {
        content()
        TGSheetItem(store.t("Cerrar"), onClick = close)
    }
}

@Composable
private fun Playlist(model: TGProfileModel, first: JSONObject, modern: Boolean, close: () -> Unit) {
    val store = model.store
    val owner = model.account ?: return
    val audio = LocalTGChatAudio.current
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val page = remember(model) { model.tabPages.getOrPut("profile_music") { TGProfileTabPage() } }
    var song by remember { mutableStateOf(first) }
    var random by remember { mutableStateOf(false) }
    var repeat by remember { mutableStateOf(false) }
    var saving by remember { mutableStateOf(false) }
    var owned by remember { mutableStateOf<Set<String>?>(null) }
    var seeking by remember(song) { mutableStateOf<Float?>(null) }
    val id = song.optString("id")
    val mine = model.profile?.isSelf == true
    val tracks = page.items.ifEmpty { listOf(song) }
    val index = tracks.indexOfFirst { it.optString("id") == id }.coerceAtLeast(0)
    val included = mine || owned?.contains(id) == true
    suspend fun more() {
        val offset = page.next ?: return
        if (page.busy) return
        page.busy = true
        try {
            val answer = model.answer { model.client.api.profileTab(model.peer, "profile_music", offset) }?.getOrNull() as? JSONObject
            if (answer == null) { page.error = store.t("Error"); return }
            val rows = answer.optJSONArray("items") ?: JSONArray()
            page.items = (page.items + (0 until rows.length()).mapNotNull { rows.optJSONObject(it) })
                .filter { it.optString("id").toLongOrNull() != null }.distinctBy { it.optString("id") }
            page.next = answer.opt("next")?.takeUnless { it == JSONObject.NULL || it == offset }
            page.error = null
            page.tried = true
        } finally { page.busy = false }
    }
    LaunchedEffect(model) {
        if (!mine) launch {
            val ids = model.answer { model.client.api.profileMusicIds(owner) }?.getOrNull() as? JSONArray
            if (model.current()) owned = if (ids == null) emptySet() else (0 until ids.length()).map { ids.optString(it) }.toSet()
        }
        if (!page.tried) more()
    }
    var generation by remember { mutableStateOf(0) }
    fun select(next: JSONObject) { song = next; generation++ }
    val finished by rememberUpdatedState<() -> Unit> {
        if (model.current()) {
            when {
                repeat -> select(song)
                random && tracks.size > 1 -> select(tracks.filterNot { it.optString("id") == id }.random())
                index + 1 < tracks.size -> select(tracks[index + 1])
                page.next != null -> scope.launch {
                    more()
                    if (song.optString("id") == id) page.items.getOrNull(index + 1)?.let { select(it) }
                }
            }
        }
    }
    fun toggle() {
        val document = id.toLongOrNull() ?: return
        if (!model.current()) return
        val message = TGMessage(id = document, kind = "audio", performer = song.optString("performer"),
            title = song.optString("title"), duration = song.optInt("duration"))
        val url = model.client.resource("/profile-music", mapOf("id" to id, "account" to owner))
        audio.toggle(TGChatAudio.Track(model.peer, document), url, message) { finished() }
    }
    LaunchedEffect(generation) { audio.stop(); toggle() }
    fun change() {
        if (saving || !model.current()) return
        saving = true
        scope.launch {
            try {
                if (model.answer { model.client.api.profileMusicSave(owner, id, remove = included) }?.getOrNull() != true)
                    return@launch
                owned = if (included) owned.orEmpty() - id else owned.orEmpty() + id
                if (mine && included) {
                    page.items = page.items.filterNot { it.optString("id") == id }
                    if (page.next != null) page.next = page.items.size
                    if (page.items.isEmpty() && page.next != null) more()
                    model.updateMusic(page.items.firstOrNull())
                    if (page.items.isEmpty()) close() else select(page.items[minOf(index, page.items.lastIndex)])
                }
            } finally { saving = false }
        }
    }
    val duration = audio.duration.coerceAtLeast(1f)
    val elapsed = (seeking ?: audio.elapsed).coerceIn(0f, duration)
    Column(Modifier.fillMaxWidth().padding(16.dp), horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(song.songName(store), style = theme.style(TGTextStyle.HEADLINE, color = theme.text), maxLines = 2,
            textAlign = TextAlign.Center, overflow = TextOverflow.Ellipsis)
        if (audio.waiting) TGSpinner(theme.controlStrong)
        if (audio.failed) Text(store.t("Error"), style = theme.small(.9f, theme.danger))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(clock(elapsed.toInt()), style = theme.small(.8f, theme.muted))
            Slider(elapsed, { seeking = it }, Modifier.weight(1f), enabled = !audio.waiting && !audio.failed,
                valueRange = 0f..duration, onValueChangeFinished = { seeking?.let(audio::seek); seeking = null })
            Text(clock(audio.duration.toInt()), style = theme.small(.8f, theme.muted))
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.CenterVertically) {
            @Composable fun control(mark: String, key: String, active: Boolean, enabled: Boolean = true, use: () -> Unit) {
                val description = store.t(key)
                IconButton(use, enabled = enabled, modifier = Modifier.semantics { contentDescription = description }
                    .background(if (active) theme.strong.copy(alpha = .15f) else Color.Transparent, CircleShape)) {
                    Text(mark, style = theme.style(TGTextStyle.HEADLINE, color = if (enabled) theme.controlStrong else theme.muted))
                }
            }
            control("⇄", "Shuffle", random, tracks.size > 1) { random = !random }
            control("⏮", "Previous", false, tracks.size > 1) { select(tracks[(index - 1 + tracks.size) % tracks.size]) }
            control(if (audio.playing) "Ⅱ" else "▶", if (audio.playing) "Pause" else "Play", true) { toggle() }
            control("⏭", "Next", false, tracks.size > 1 || page.next != null) {
                if (index + 1 == tracks.size && page.next != null) scope.launch {
                    more()
                    page.items.getOrNull(index + 1)?.let { select(it) }
                } else select(if (random && tracks.size > 1) tracks.filterNot { it.optString("id") == id }.random() else tracks[(index + 1) % tracks.size])
            }
            control("↻", "Repeat", repeat) { repeat = !repeat }
        }
        ProfileButton(store, if (included) "Remove from profile" else "Add to profile", modern,
            enabled = !saving && !page.busy && (mine || owned != null), click = ::change)
        LazyColumn(Modifier.fillMaxWidth().heightIn(max = LocalConfiguration.current.screenHeightDp.dp * .31f),
            verticalArrangement = Arrangement.spacedBy(5.dp)) {
            items(tracks, key = { it.optString("id") }) { item ->
                TGTrackRow(store, item, if (item.optString("id") == id) theme.controlStrong else theme.text) { select(item) }
            }
            if (page.next != null) item { ProfileButton(store, if (page.error != null) "Reintentar" else "More",
                modern, !page.busy) { scope.launch { more() } } }
        }
    }
}
