package org.tgas.nativeui

import android.graphics.Bitmap
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import kotlinx.coroutines.*
import org.json.JSONObject

/** The destination is fixed when the editor opens. Saving a sticker never stages, replaces
 * or submits the photo or the user's pending text and attachments. */
internal class StickerStudio(
    private val store: TGStore, private val tool: TGMessageTool.CreateSticker
) {
    val client = store.client.forAccount(tool.account)
    private val origin = store.conversation.state.value
    private val revision = store.state.value.revision
    val source get() = tool.selectedImage ?: client.resource("/media", buildMap {
        val photo = requireNotNull(tool.photo)
        put("peer", tool.peer.toString())
        put("id", photo.id.toString())
        put("thumb", "0")
        photo.editedAt?.let { put("v", it.toString()) }
    })
    var cutout by mutableStateOf<Bitmap?>(null)
    var mode by mutableStateOf(StickerMode.MOVE)
    var brush by mutableFloatStateOf(.075f)
    var ready by mutableStateOf<Bitmap?>(null)
    val canSend get() = origin.canWrite

    fun current(): Boolean {
        val chat = store.conversation.state.value
        val shell = store.state.value
        return !shell.locked && shell.revision == revision && shell.account == tool.account &&
            chat.account == tool.account && chat.peer == tool.peer && chat.threadRoot == origin.threadRoot &&
            chat.topic?.id == origin.topic?.id && chat.tool == tool && !chat.awaitingThread
    }

    suspend fun cut(source: Bitmap, studio: PhotoStudio) {
        if (cutout == null) cutout = stickerCutout(client, source)
        ensureCurrent()
        val edits = studio.edits
        studio.change(edits.copy(mask = edits.mask.copy(cut = true, strokes = emptyList())))
        mode = StickerMode.MOVE
    }

    private fun ensureCurrent() {
        check(current())
    }

    suspend fun submit(image: Bitmap, emoji: String, action: String, pack: String?, title: String?) {
        val png = encodeSticker(image)
        ensureCurrent()
        val sending = action == "send"
        check(!sending || store.conversation.state.value.canWrite)
        val reply = origin.replyTo.takeIf { sending }
        val result = client.api.stickerCreate(peer = tool.peer, png = png, emoji = emoji, action = action,
            pack = pack ?: Unset, title = title ?: Unset, account = tool.account,
            threadRoot = origin.threadRoot ?: Unset, topicId = origin.topic?.id ?: Unset,
            replyTo = reply ?: Unset) as? JSONObject
        check(result?.optBoolean("ok") == true)
        if (!current()) return
        if (reply != null && store.conversation.state.value.replyTo == reply) store.conversation.reply(null)
        if (!sending) store.showToast(store.t("Saved."))
        store.play(TGHaptic.SUCCESS)
    }
}

@Composable
internal fun TGStickerEditor(store: TGStore, tool: TGMessageTool.CreateSticker, close: () -> Unit) {
    val sticker = remember(tool) { StickerStudio(store, tool) }
    if (!sticker.current()) {
        LaunchedEffect(tool) { if (store.conversation.state.value.tool == tool) close() }
        return
    }
    val source = remember(sticker, LocalTGResourceKey.current) { sticker.source }
    PhotoEditor(store, source, close, null, "original", 0, sticker = sticker)
}

@Composable
internal fun StickerControls(store: TGStore, sticker: StickerStudio, studio: PhotoStudio, cut: () -> Unit) {
    val edits = studio.edits
    fun toggle(mode: StickerMode) {
        sticker.mode = if (sticker.mode == mode) StickerMode.MOVE else mode
    }
    Row(Modifier.horizontalScroll(rememberScrollState()), verticalAlignment = Alignment.CenterVertically) {
        PhotoButton(store.t("Cut out object"), edits.mask.cut, action = cut)
        PhotoButton(store.t("Erase"), sticker.mode == StickerMode.ERASE) { toggle(StickerMode.ERASE) }
        PhotoButton(store.t("Restore"), sticker.mode == StickerMode.RESTORE) { toggle(StickerMode.RESTORE) }
        PhotoButton(store.t("Add outline"), edits.mask.outline) {
            studio.change(edits.copy(mask = edits.mask.copy(outline = !edits.mask.outline)))
        }
    }
    if (sticker.mode != StickerMode.MOVE) {
        val label = store.t("Thickness")
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(label, color = Color.White, maxLines = 1)
            Slider(sticker.brush, { sticker.brush = it }, valueRange = .012f.. .3f,
                modifier = Modifier.weight(1f).semantics { contentDescription = label })
            PhotoButton(store.t("Done")) { sticker.mode = StickerMode.MOVE }
        }
    }
    Row(Modifier.horizontalScroll(rememberScrollState()), verticalAlignment = Alignment.CenterVertically) {
        PhotoToolButton(store.t("Draw"), PhotoPanel.DRAW) { studio.open(PhotoPanel.DRAW) }
        PhotoButton(store.t("Text")) { studio.editText(-1) }
        PhotoButton(store.t("Stickers")) { studio.open(PhotoPanel.DRAW); studio.picking = true }
        PhotoToolButton(store.t("Adjust"), PhotoPanel.ADJUST) { studio.open(PhotoPanel.ADJUST) }
        PhotoButton(store.t("Reset")) { sticker.mode = StickerMode.MOVE; studio.change(PhotoEdits()) }
    }
}

private enum class StickerPage { ACTIONS, PACKS, NEW }

@Composable
internal fun StickerActions(store: TGStore, sticker: StickerStudio, image: Bitmap, close: () -> Unit) {
    val scope = rememberCoroutineScope()
    var page by remember { mutableStateOf(StickerPage.ACTIONS) }
    var emoji by remember { mutableStateOf("") }
    var name by remember { mutableStateOf("") }
    var packs by remember { mutableStateOf<List<TGStickerPack>?>(null) }
    var loading by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var failure by remember { mutableStateOf<String?>(null) }
    val valid = emoji.isNotBlank() && !busy
    fun execute(block: suspend () -> Unit) {
        if (busy) return
        busy = true
        failure = null
        scope.launch {
            try {
                block()
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                failure = (e as? TGClientError.Core)?.message ?: store.t("Error")
            } finally { busy = false }
        }
    }
    fun submit(action: String, pack: String? = null, title: String? = null) {
        if (!valid) return
        execute {
            sticker.submit(image, emoji.trim(), action, pack, title)
            if (sticker.current()) close()
        }
    }
    fun loadPacks() {
        page = StickerPage.PACKS
        if (packs != null || loading) return
        execute {
            loading = true
            try {
                packs = TGStickerPack.list(sticker.client.api.stickerOwned())
            } finally { loading = false }
        }
    }
    fun back() {
        if (busy) return
        failure = null
        when (page) {
            StickerPage.ACTIONS -> sticker.ready = null
            StickerPage.PACKS -> page = StickerPage.ACTIONS
            StickerPage.NEW -> page = StickerPage.PACKS
        }
    }

    Dialog(::back) {
        Surface(shape = RoundedCornerShape(22.dp), color = photoPanel) {
            Column(Modifier.fillMaxWidth().imePadding().verticalScroll(rememberScrollState()).padding(16.dp),
                horizontalAlignment = Alignment.CenterHorizontally) {
                Image(image.asImageBitmap(), null, Modifier.size(112.dp))
                Spacer(Modifier.height(8.dp))
                Text(store.t(when (page) {
                    StickerPage.ACTIONS -> "Choose emoji for your sticker"
                    StickerPage.PACKS -> "Add to pack"
                    StickerPage.NEW -> "New pack"
                }), style = MaterialTheme.typography.titleMedium, color = Color.White)
                failure?.let { Text(it, color = Color(0xffff746d)) }
                if (busy) LinearProgressIndicator(Modifier.fillMaxWidth().padding(vertical = 8.dp))
                when (page) {
                    StickerPage.ACTIONS -> {
                        OutlinedTextField(emoji, { emoji = stickerEmoji(it) },
                            Modifier.fillMaxWidth(), singleLine = true, enabled = !busy, placeholder = { Text(store.t("Emoji")) })
                        Row(Modifier.horizontalScroll(rememberScrollState())) {
                            for (symbol in listOf("🙂", "❤️", "😂", "😎", "😍", "👍", "🔥", "🥹", "🎉", "😅", "🤔", "😢")) {
                                Box(Modifier.size(44.dp)
                                    .background(if (symbol in emoji) photoBlue.copy(alpha = .2f) else Color.Transparent, RoundedCornerShape(14.dp))
                                    .clickable(!busy, role = Role.Button) {
                                        emoji = if (symbol in emoji) emoji.replace(symbol, "") else stickerEmoji(emoji + symbol)
                                    }.semantics { selected = symbol in emoji; contentDescription = symbol },
                                    contentAlignment = Alignment.Center) {
                                    TGReactionEmoji(store, symbol, MaterialTheme.typography.titleLarge, 24.dp)
                                }
                            }
                        }
                        if (sticker.canSend) Button({ submit("send") }, Modifier.fillMaxWidth(), enabled = valid) {
                            Text(store.t("Send sticker"))
                        }
                        TextButton({ submit("favorite") }, Modifier.fillMaxWidth(), enabled = valid) { Text(store.t("Add to Favorites")) }
                        TextButton(::loadPacks, Modifier.fillMaxWidth(), enabled = valid) { Text(store.t("Add to pack")) }
                    }
                    StickerPage.PACKS -> {
                        Button({ page = StickerPage.NEW; failure = null }, Modifier.fillMaxWidth(), enabled = !busy) {
                            Text(store.t("New pack"))
                        }
                        if (packs == null && !loading) TextButton(::loadPacks) { Text(store.t("Reintentar")) }
                        for (pack in packs.orEmpty()) key(pack.id) {
                            TextButton({ submit("add", pack.id) }, Modifier.fillMaxWidth(), enabled = !busy) { Text(pack.title) }
                        }
                    }
                    StickerPage.NEW -> {
                        OutlinedTextField(name, { if (it.codePointCount(0, it.length) <= 64) name = it }, Modifier.fillMaxWidth(),
                            singleLine = true, enabled = !busy, placeholder = { Text(store.t("Pack name")) })
                        Button({ submit("create", title = name.trim()) }, Modifier.fillMaxWidth(), enabled = name.isNotBlank() && !busy) {
                            Text(store.t("Add to pack"))
                        }
                    }
                }
                TextButton(::back, enabled = !busy) { Text(store.t("Volver")) }
            }
        }
    }
}
