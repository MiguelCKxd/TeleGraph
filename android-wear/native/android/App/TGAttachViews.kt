// 4.0 phase 3d: «Adjuntar» in the native chat on Android, as native/ios/App/TGAttach.swift's views:
// its menu, the attachments over the composer (`#attachments`: a chip for each file, «Enviando...»,
// «Photo quality») and the voice message's sheet. The core raises the pickers (`pick_files`).
package org.tgas.nativeui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch

internal val TGAttachKind.icon: ImageVector
    get() = when (this) {
        TGAttachKind.GALLERY -> TGModernIcons.Photos
        TGAttachKind.CAMERA -> TGModernIcons.Camera
        TGAttachKind.VOICE -> TGModernIcons.Mic
        TGAttachKind.AUDIO -> TGModernIcons.Music
        TGAttachKind.ANY -> TGModernIcons.File
        TGAttachKind.POLL -> TGModernIcons.Poll
        TGAttachKind.CONTACT -> TGModernIcons.Person
        TGAttachKind.ARTICLE -> TGModernIcons.Article
        TGAttachKind.CHECKLIST -> TGModernIcons.Checklist
    }

/**
 * What a choice of «Adjuntar» does: the voice message's sheet, the sheet that makes a poll, a card, an
 * article or a checklist ([compose]), or the core's picker for the rest.
 */
@Composable
internal fun rememberAttach(store: TGStore, voice: () -> Unit, compose: (TGAttachKind) -> Unit): (TGAttachKind) -> Unit {
    val scope = rememberCoroutineScope()
    var editor by remember { mutableStateOf<TGAttachment?>(null) }
    editor?.let { photo -> TGPhotoEditor(store, photo) { editor = null } }
    // 5.1: one picker at a time: a quick second tap raised a second one over the first.
    var picking by remember { mutableStateOf(false) }
    return { kind ->
        when {
            kind == TGAttachKind.VOICE -> voice()
            kind.composes -> compose(kind)
            picking -> {}
            else -> {
                picking = true
                scope.launch {
                    try {
                        val chat = store.conversation
                        val wasEmpty = chat.state.value.attachments.isEmpty()
                        if (chat.pick(kind.wire) && wasEmpty && (kind == TGAttachKind.GALLERY || kind == TGAttachKind.CAMERA)) {
                            // Albums keep their composer and the edit button on each thumbnail.
                            editor = chat.state.value.attachments.singleOrNull()?.takeIf { it.isPhoto }
                        }
                    } finally { picking = false }
                }
            }
        }
    }
}

/** A staged picture, small (the core serves what waits to be sent at /staged). */
@Composable
private fun TGAttachmentThumbnail(store: TGStore, attachment: TGAttachment, side: Dp, shape: Shape) {
    val theme = LocalTGTheme.current
    val url = store.client.resource("/staged", mapOf("key" to attachment.key))
    // 5.1: the thumbnail used to decode the staged camera photo at 2048 px (~48 MB, more than the whole
    // shared media cache), evicting every picture of the chat. Decode it at twice the shown size, under
    // its own cache key so a full-size decode of the same address never gets this small copy.
    val maxSide = with(LocalDensity.current) { (side.toPx() * 2).toInt().coerceIn(64, 512) }
    val memory = "thumb$maxSide|$url"
    val picture by produceState(mediaCache.get(memory), memory) {
        if (value == null) value = fetchImage(url, maxSide)?.also { mediaCache.put(memory, it) }
    }
    var editing by remember(attachment.key) { mutableStateOf(false) }
    IconButton({ editing = true }) {
        Box(Modifier.size(side).clip(shape).background(theme.line)) {
            picture?.let { Image(it, null, contentScale = ContentScale.Crop, modifier = Modifier.matchParentSize()) }
            Icon(Icons.Filled.Edit, store.t("Preview and edit") + ": " + attachment.name, tint = theme.background,
                modifier = Modifier.align(Alignment.BottomEnd).size(17.dp).background(theme.strong, RoundedCornerShape(8.dp)).padding(2.dp))
        }
    }
    if (editing) TGPhotoEditor(store, attachment) { editing = false }
}

/** `#attachments` in «Clásico»: «name · size [x]» for each file, «Enviando...» while one is on its way,
 *  and «Photo quality» when a photo is among them. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun TGAttachmentsBar(store: TGStore, conversation: TGConversationState) {
    if (conversation.attachments.isEmpty() && conversation.uploading == 0) return
    val theme = LocalTGTheme.current
    var qualities by remember { mutableStateOf(false) }
    FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f)),
        verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
        conversation.attachments.forEach { file ->
            Row(Modifier.border(1.dp, theme.line).padding(start = theme.emDp(0.4f)), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                if (file.isPhoto) TGAttachmentThumbnail(store, file, theme.emDp(1.8f), RoundedCornerShape(0.dp))
                Text(file.name + " · " + TGDownload.size(file.size), style = theme.small(0.85f, theme.text, brush = theme.textBrush), maxLines = 1,
                    overflow = TextOverflow.MiddleEllipsis, modifier = Modifier.widthIn(max = 220.dp))
                TGSymbolButton("x", store.t("Quitar") + ": " + file.name, { store.conversation.removeAttachment(file.key) })
            }
        }
        if (conversation.uploading > 0) {
            Row(Modifier.heightIn(min = theme.emDp(2.2f)), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                TGSpinner(theme.strong)
                Text(store.t("Enviando..."), style = theme.small(0.85f, theme.muted))
            }
        }
        if (conversation.attachments.any { it.isPhoto }) {
            val current = TGAttachment.QUALITIES.firstOrNull { it.first == conversation.photoQuality }?.second.orEmpty()
            Text(store.t("Photo quality") + ": " + store.t(current), style = theme.small(0.85f, theme.control, brush = theme.controlBrush),
                modifier = Modifier.align(Alignment.CenterVertically).clickable(role = Role.Button) { qualities = true }
                    .padding(vertical = theme.emDp(0.5f)))
        }
    }
    if (qualities) {
        TGChoices(store.t("Photo quality"), { qualities = false }, TGAttachment.QUALITIES.map { (value, name) ->
            TGChoice((if (value == conversation.photoQuality) "● " else "") + store.t(name)) { store.conversation.setPhotoQuality(value) }
        } + TGChoice(store.t("Cancelar")) {})
    }
}

/** The same in «Moderno»: rounded chips with the picture, in a row that scrolls. */
@Composable
internal fun TGModernAttachmentsBar(store: TGStore, conversation: TGConversationState) {
    if (conversation.attachments.isEmpty() && conversation.uploading == 0) return
    val theme = LocalTGTheme.current
    var qualities by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxWidth().padding(bottom = 6.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(conversation.attachments, key = { it.key }) { file ->
                Row(Modifier.animateItem().clip(RoundedCornerShape(12.dp)).background(theme.fill(theme.panel)).padding(6.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    if (file.isPhoto) TGAttachmentThumbnail(store, file, 36.dp, RoundedCornerShape(8.dp))
                    else Icon(TGModernIcons.File, null, tint = theme.strong,
                        modifier = Modifier.size(36.dp).clip(RoundedCornerShape(8.dp)).background(theme.strong.copy(alpha = 0.12f)).padding(8.dp))
                    Spacer(Modifier.width(8.dp))
                    Column(Modifier.widthIn(max = 150.dp)) {
                        Text(file.name, style = theme.style(TGTextStyle.FOOTNOTE, bold = true), maxLines = 1, overflow = TextOverflow.MiddleEllipsis)
                        Text(TGDownload.size(file.size), style = theme.style(TGTextStyle.CAPTION2, color = theme.secondary, brush = theme.secondaryBrush), maxLines = 1)
                    }
                    IconButton({ store.conversation.removeAttachment(file.key) }, Modifier.size(36.dp)) {
                        Icon(Icons.Filled.Close, store.t("Quitar") + ": " + file.name, tint = theme.secondary, modifier = Modifier.size(18.dp))
                    }
                }
            }
            if (conversation.uploading > 0) item("uploading") {
                Row(Modifier.height(48.dp).clip(RoundedCornerShape(12.dp)).background(theme.fill(theme.panel)).padding(horizontal = 12.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(store.t("Enviando..."), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
                }
            }
        }
        if (conversation.attachments.any { it.isPhoto }) {
            Box {
                val current = TGAttachment.QUALITIES.firstOrNull { it.first == conversation.photoQuality }?.second.orEmpty()
                TextButton({ qualities = true }) {
                    Text(store.t("Photo quality") + ": " + store.t(current), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.controlStrong, brush = theme.controlStrongBrush))
                }
                TGModernMaterial {
                    DropdownMenu(qualities, { qualities = false }, containerColor = theme.fill(theme.panel)) {
                        TGAttachment.QUALITIES.forEach { (value, name) ->
                            DropdownMenuItem({
                                Text(store.t(name), style = theme.style(TGTextStyle.BODY))
                            }, {
                                qualities = false
                                store.conversation.setPhotoQuality(value)
                            }, trailingIcon = if (value == conversation.photoQuality) ({ Icon(Icons.Filled.Check, null, tint = theme.strong) }) else null)
                        }
                    }
                }
            }
        }
    }
}

/**
 * The voice message's sheet: «Preparing the microphone…», then the clock and the level with «Enviar»,
 * «Stop» and «Cancelar»; once stopped, «Enviar», «Record again» and «Delete». It cannot be swiped away
 * while it records. [onGone] runs once it has gone.
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
internal fun TGVoiceSheet(store: TGStore, conversation: TGConversationState, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val recorder = remember {
        TGVoiceRecorder(store, scope, conversation.peer ?: 0L, conversation.account, conversation.replyTo, conversation.topic?.id)
    }
    val voice by recorder.state.collectAsState()
    var player by remember { mutableStateOf<android.media.MediaPlayer?>(null) }
    fun silence() {
        val previous = player
        player = null
        previous?.release()
    }
    fun listen() {
        if (player != null) { silence(); return }
        val key = voice.preview ?: return
        try {
            val audio = android.media.MediaPlayer()
            player = audio
            audio.setOnPreparedListener { if (player === it) it.start() }
            audio.setOnCompletionListener { if (player === it) silence() }
            audio.setOnErrorListener { failed, _, _ ->
                if (player === failed) { silence(); store.showToast(store.t("Error")) }
                true
            }
            audio.setDataSource(store.client.resource("/staged", mapOf("key" to key)))
            audio.prepareAsync()
        } catch (_: Exception) {
            silence()
            store.showToast(store.t("Error"))
        }
    }
    val resume: () -> Unit = { silence(); scope.launch { recorder.resume() } }
    val again: () -> Unit = { silence(); scope.launch { recorder.again() } }
    val playback = store.t(if (player == null) "Play" else "Stop")
    val working = voice.phase == TGVoicePhase.RECORDING || voice.phase == TGVoicePhase.SAVING || voice.phase == TGVoicePhase.SENDING
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true, confirmValueChange = { !working })
    LaunchedEffect(Unit) { recorder.start() }
    DisposableEffect(Unit) { onDispose { silence(); recorder.cancel() } }
    val leave: () -> Unit = {
        recorder.cancel()
        scope.launch { sheet.hide() }.invokeOnCompletion { onGone() }
    }
    val sendNow: () -> Unit = {
        silence()
        scope.launch {
            val went = if (voice.phase == TGVoicePhase.RECORDING) recorder.stop(send = true) else recorder.send()
            if (went) {
                sheet.hide()
                onGone()
            }
        }
    }
    val status = voice.problem ?: store.t(when (voice.phase) {
        TGVoicePhase.PREPARING -> "Preparing the microphone…"
        TGVoicePhase.RECORDING -> "Recording…"
        TGVoicePhase.SAVING -> "Saving…"
        TGVoicePhase.RECORDED -> "Voice message"
        TGVoicePhase.SENDING -> "Enviando..."
    })
    val level by animateFloatAsState(if (voice.phase == TGVoicePhase.RECORDING) voice.level.toFloat() else 0f, label = "level")
    if (!modern) {
        TGSheet({ leave() }, sheet, store.t("Voice message")) {
            Column(Modifier.padding(horizontal = theme.emDp(0.6f)).padding(bottom = theme.emDp(0.4f)),
                verticalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
                Text(status, style = theme.small(0.9f, if (voice.problem == null) theme.muted else theme.danger))
                Text((if (voice.phase == TGVoicePhase.RECORDING) "● " else "") + voice.clock,
                    style = theme.small(1.6f, theme.strong, bold = true))
                // The web's meter: twenty cells, as many full as the level says.
                val bars = Math.round(level * 20).coerceIn(0, 20)
                Text("█".repeat(bars) + "░".repeat(20 - bars), style = theme.small(0.9f, theme.text, brush = theme.textBrush), maxLines = 1,
                    modifier = Modifier.clearAndSetSemantics {})
                FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.35f))) {
                    when (voice.phase) {
                        TGVoicePhase.RECORDING -> {
                            TGButton(store.t("Enviar"), sendNow, primary = true)
                            TGButton(store.t("Stop"), { scope.launch { recorder.stop(send = false) } })
                            TGButton(store.t("Cancelar"), leave)
                        }
                        TGVoicePhase.RECORDED -> {
                            TGButton(store.t("Enviar"), sendNow, primary = true)
                            TGButton(playback, ::listen)
                            TGButton(store.t("Continue recording"), resume)
                            TGButton(store.t("Record again"), again)
                            TGButton(store.t("Delete"), leave)
                        }
                        TGVoicePhase.SAVING, TGVoicePhase.SENDING -> TGSpinner(theme.strong)
                        TGVoicePhase.PREPARING -> TGButton(store.t("Cancelar"), leave)
                    }
                }
            }
        }
    } else {
        TGModernMaterial {
            ModalBottomSheet(onDismissRequest = { recorder.cancel(); onGone() }, sheetState = sheet, containerColor = theme.fill(theme.panel),
                shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
                Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp).padding(bottom = 24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(14.dp)) {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Text(store.t("Voice message"), style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.title, brush = theme.titleBrush),
                            modifier = Modifier.tgHeading().weight(1f))
                        TextButton(leave, enabled = voice.phase != TGVoicePhase.SAVING && voice.phase != TGVoicePhase.SENDING) {
                            Text(store.t(if (voice.phase == TGVoicePhase.RECORDED) "Delete" else "Cancelar"), style = theme.style(TGTextStyle.BODY,
                                color = if (voice.phase == TGVoicePhase.RECORDED) theme.danger else theme.controlStrong))
                        }
                    }
                    Text(status, style = theme.style(TGTextStyle.SUBHEADLINE, color = if (voice.problem == null) theme.secondary else theme.danger),
                        textAlign = TextAlign.Center)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (voice.phase == TGVoicePhase.RECORDING) {
                            Box(Modifier.size(10.dp).clip(CircleShape).background(theme.danger))
                            Spacer(Modifier.width(10.dp))
                        }
                        Text(voice.clock, style = theme.style(TGTextStyle.TITLE3, bold = true).copy(fontSize = 40.sp, fontFamily = FontFamily.Default))
                    }
                    // The level as a bar that follows the voice.
                    Box(Modifier.fillMaxWidth().height(6.dp).clip(CircleShape).background(theme.line).clearAndSetSemantics {}) {
                        Box(Modifier.fillMaxWidth(level.coerceIn(0.02f, 1f)).height(6.dp).clip(CircleShape).background(theme.strong))
                    }
                    if (voice.phase == TGVoicePhase.RECORDED) {
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            TextButton(::listen) { Text(playback, style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                            TextButton(resume) { Text(store.t("Continue recording"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                        }
                    }
                    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterHorizontally)) {
                        when (voice.phase) {
                            TGVoicePhase.RECORDING -> {
                                TextButton({ scope.launch { recorder.stop(send = false) } }) {
                                    Text(store.t("Stop"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                                }
                                TGModernPrimaryButton(sendNow, Modifier.weight(1f)) {
                                    Text(store.t("Enviar"), style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
                                }
                            }
                            TGVoicePhase.RECORDED -> {
                                TextButton(again) {
                                    Text(store.t("Record again"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                                }
                                TGModernPrimaryButton(sendNow, Modifier.weight(1f)) {
                                    Text(store.t("Enviar"), style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
                                }
                            }
                            TGVoicePhase.SAVING, TGVoicePhase.SENDING ->
                                CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(22.dp))
                            TGVoicePhase.PREPARING -> {}
                        }
                    }
                }
            }
        }
    }
}
