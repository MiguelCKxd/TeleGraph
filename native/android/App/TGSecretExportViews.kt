// 4.0 phase 3k: the sheets of a secret chat's key («Clave de cifrado y autodestrucción», app.js
// secretChatSheet) and of exporting a chat (chat_export.js), in «Clásico» and «Moderno». TGSecretExport.kt
// does the work; TGHome and TGModernHome show them over any screen.
package org.tgas.nativeui

import android.icu.text.MeasureFormat
import android.icu.util.Measure
import android.icu.util.MeasureUnit
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch

/** The timer as the app's language says it: «Desactivado», «5 s», «1 h», «1 sem.» (app.js ttlLabel). */
internal fun tgTimerLabel(store: TGStore, seconds: Int): String {
    val (count, unit) = TGSecretInfo.unit(seconds) ?: return store.t("Desactivado")
    val measure = when (unit) {
        "week" -> MeasureUnit.WEEK
        "day" -> MeasureUnit.DAY
        "hour" -> MeasureUnit.HOUR
        "minute" -> MeasureUnit.MINUTE
        else -> MeasureUnit.SECOND
    }
    return runCatching {
        MeasureFormat.getInstance(tgLocale(store.state.value.language), MeasureFormat.FormatWidth.SHORT).format(Measure(count, measure))
    }.getOrElse { "$count $unit" }
}

/** What the store last said, taken from under a sheet to show inside it (the short notice would hide there). */
private fun TGStore.takeNotice(): String? = state.value.toast?.also { dismissToast(it) }

// ---- a secret chat's key

/** The sheet of the secret chat being looked at, and the question before closing it, over any screen. */
@Composable
internal fun TGSecretHost(store: TGStore, modern: Boolean) {
    val secrets by store.secrets.state.collectAsState()
    val scope = rememberCoroutineScope()
    var closing by remember { mutableStateOf<TGChat?>(null) }
    val chat = secrets.chat
    val info = secrets.info
    if (chat != null && info != null) key(chat.id) {
        TGSecretSheet(store, chat, info, secrets.busy, modern, onGone = { store.secrets.dismiss() }, onClose = { closing = chat })
    }
    closing?.let { asked ->
        TGEndingQuestion(store, TGEnding(asked, clear = false), modern, scope, onDismiss = { closing = null }) {
            store.secrets.ended(it.chat.id)
        }
    }
}

/** «🔒 Name»: a secret chat's name already starts with the lock. */
private fun TGChat.lockedName(): String = if (name.startsWith("🔒")) name else "🔒 $name"

/** «Clave de cifrado y autodestrucción»: what proves the key, the timer, a new key, the notice and closing it. */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun TGSecretSheet(store: TGStore, chat: TGChat, info: TGSecretInfo, busy: Boolean, modern: Boolean, onGone: () -> Unit,
                          onClose: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var problem by remember { mutableStateOf<String?>(null) }
    var timers by remember { mutableStateOf(false) }
    val then: (() -> Unit) -> Unit = { after -> scope.launch { sheet.hide() }.invokeOnCompletion { onGone(); after() } }
    /** An action that closes the sheet once it went through (its notice then shows), or says inside what failed. */
    val act: (suspend () -> Boolean) -> Unit = { work ->
        problem = null
        store.dismissToast()
        scope.launch { if (work()) then {} else problem = store.takeNotice() }
    }
    val setTimer: (Int) -> Unit = { seconds ->
        problem = null
        store.dismissToast()
        scope.launch { if (store.secrets.timer(seconds) == null) problem = store.takeNotice() }
    }
    val title = chat.lockedName()
    val details: @Composable ColumnScope.() -> Unit = {
        Text(store.t("Cifrado de extremo a extremo") + if (info.layer > 0) " · MTProto ${info.layer}" else "",
            style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted),
            textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
        Text(info.shownEmojis, style = theme.style(TGTextStyle.BODY).copy(fontSize = 30.sp, letterSpacing = 2.sp),
            textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp))
        if (info.grid.isNotEmpty()) TGSecretGrid(info.grid, 144.dp, Modifier.align(Alignment.CenterHorizontally))
        val hex = info.hex.ifEmpty { if (info.state == "active") store.t("Unavailable") else "" }
        if (hex.isNotEmpty()) {
            Text("HEX · $hex", style = if (modern) theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.8f, theme.muted),
                textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
        }
        if (info.grid.isNotEmpty()) {
            Text(store.t("Si estos 5 emojis y la cuadrícula coinciden con los del teléfono de {name}, el cifrado de extremo a extremo está garantizado.")
                .replace("{name}", info.userName.ifEmpty { store.t("tu contacto") }),
                style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted),
                modifier = Modifier.padding(top = 8.dp))
        }
        problem?.let { Text(it, style = theme.small(0.9f, theme.danger), modifier = Modifier.padding(top = 8.dp)) }
    }
    if (!modern) {
        TGSheet(onGone, sheet, title) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.75f).verticalScroll(rememberScrollState())
                .padding(horizontal = theme.emDp(0.4f))) {
                details()
                Text(store.t("Temporizador de autodestrucción (TTL)"), style = theme.small(0.9f, theme.muted),
                    modifier = Modifier.padding(top = theme.emDp(0.8f), bottom = theme.emDp(0.3f)))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f)),
                    verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                    info.timers.forEach { seconds ->
                        TGButton(tgTimerLabel(store, seconds), { if (seconds != info.ttl) setTimer(seconds) },
                            primary = seconds == info.ttl, enabled = !busy)
                    }
                }
                Spacer(Modifier.size(theme.emDp(0.6f)))
            }
            TGSheetItem(store.t("Rotar clave ahora (PFS)")) { if (!busy) act { store.secrets.rekey() } }
            TGSheetItem(store.t("Enviar aviso de captura de pantalla")) { if (!busy) act { store.secrets.screenshot() } }
            TGSheetItem(store.t("Cerrar chat secreto"), danger = true) { then(onClose) }
            TGSheetItem(store.t("Cancelar")) { then {} }
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cerrar"), { then {} }, onGone) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.8f).verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp).padding(bottom = 24.dp)) {
                details()
                Spacer(Modifier.size(12.dp))
                androidx.compose.foundation.layout.Box {
                    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(enabled = !busy, role = Role.Button) { timers = true },
                        verticalAlignment = Alignment.CenterVertically) {
                        Icon(TGModernIcons.Clock, null, tint = theme.muted, modifier = Modifier.padding(start = 8.dp).size(22.dp))
                        Spacer(Modifier.size(16.dp))
                        Text(store.t("Temporizador de autodestrucción (TTL)"), style = theme.style(TGTextStyle.BODY),
                            modifier = Modifier.weight(1f))
                        if (busy) CircularProgressIndicator(color = theme.strong, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                        else Text(tgTimerLabel(store, info.ttl), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                    }
                    TGModernMaterial {
                        DropdownMenu(timers, { timers = false }, containerColor = theme.fill(theme.panel)) {
                            info.timers.forEach { seconds ->
                                TGModernMenuItem(tgTimerLabel(store, seconds), null, checked = seconds == info.ttl, iconSlot = false) {
                                    timers = false
                                    if (seconds != info.ttl) setTimer(seconds)
                                }
                            }
                        }
                    }
                }
                TGModernSheetAction(store.t("Rotar clave ahora (PFS)"), Icons.Filled.Refresh) { if (!busy) act { store.secrets.rekey() } }
                TGModernSheetAction(store.t("Enviar aviso de captura de pantalla"), TGModernIcons.Camera) {
                    if (!busy) act { store.secrets.screenshot() }
                }
                TGModernSheetAction(store.t("Cerrar chat secreto"), Icons.Filled.Delete, danger = true) { then(onClose) }
            }
        }
    }
}

/** The key's picture (app.js secretKeyGrid): its cells in four shades, drawn square. Only to look at. */
@Composable
private fun TGSecretGrid(rows: List<String>, size: Dp, modifier: Modifier = Modifier) {
    val columns = rows.maxOf { it.length }.coerceAtLeast(1)
    Canvas(modifier.size(size).clearAndSetSemantics {}) {
        val cell = this.size.width / columns
        rows.forEachIndexed { y, row ->
            row.forEachIndexed { x, shade ->
                val rgb = TGSecretInfo.SHADES[shade] ?: return@forEachIndexed
                drawRect(Color(0xFF000000.toInt() or rgb), Offset(x * cell, y * cell), Size(cell + 0.5f, cell + 0.5f))
            }
        }
    }
}

// ---- exporting a chat

/** The sheet of the chat being exported, over any screen. */
@Composable
internal fun TGExportHost(store: TGStore, modern: Boolean) {
    val exports by store.exports.state.collectAsState()
    val peer = exports.peer ?: return
    key(peer) { TGExportSheet(store, exports, modern) { store.exports.close() } }
}

/**
 * «Exportar chat» (chat_export.js): first its options (format, media and their size), then how it goes,
 * with «Cancelar» while it works and «Compartir» («Guardar como…» too), «Descartar» and «Cerrar» after.
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun TGExportSheet(store: TGStore, exports: TGExportState, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: the options chosen survive turning the phone (the sheet comes back with the export).
    var format by rememberSaveable { mutableStateOf("html") }
    var media by rememberSaveable { mutableStateOf(false) }
    var size by rememberSaveable { mutableStateOf("20") }
    var problem by remember { mutableStateOf<String?>(null) }
    val job = exports.job
    val busy = exports.busy
    val limit = size.trim().toIntOrNull()
    val ready = !busy && (!media || (limit != null && limit in 1..4096))
    val close: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    val act: (suspend () -> Boolean) -> Unit = { work ->
        problem = null
        store.dismissToast()
        scope.launch { if (!work() || store.state.value.toast != null) problem = store.takeNotice() }
    }
    val start: () -> Unit = { if (ready) act { store.exports.start(format, media, limit) } }
    // «Descartar»: once the file has gone, the sheet goes too.
    val discard: () -> Unit = {
        problem = null
        store.dismissToast()
        scope.launch { if (store.exports.discard()) close() else problem = store.takeNotice() }
    }
    // The note a public chat's export brings once it has started is in its line; before, it goes on top.
    val status = job?.status(store::t)
    val title = store.t("Exportar chat")
    if (!modern) {
        TGSheet(close, sheet, title) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.75f).verticalScroll(rememberScrollState())
                .padding(horizontal = theme.emDp(0.4f)).padding(bottom = theme.emDp(0.4f)),
                verticalArrangement = Arrangement.spacedBy(theme.emDp(0.6f))) {
                Text(listOfNotNull(exports.source, exports.name).joinToString(" · "), style = theme.style(TGTextStyle.BODY, bold = true))
                if (job == null) {
                    Text(store.t("En los chats públicos solo se exportan tus mensajes."), style = theme.small(0.85f, theme.muted))
                    TGLabeledField(store.t("Formato"), null) {
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                            TG_EXPORT_FORMATS.forEach { (value, label) ->
                                TGButton(label, { format = value }, primary = format == value, enabled = !busy)
                            }
                        }
                    }
                    TGComposeToggle(store.t("Incluir archivos multimedia"), media, { media = it }, modern = false)
                    if (media) {
                        TGComposeField(store.t("Tamaño máximo por archivo (MiB)"), size, { size = it.filter(Char::isDigit).take(4) },
                            modern = false, keyboard = KeyboardType.Number, capitalize = false)
                    }
                } else {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
                        if (job.working) TGSpinner(theme.strong)
                        Text(status ?: "", style = theme.small(0.9f, if (job.state == "error") theme.danger else theme.text),
                            modifier = Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite })
                    }
                }
                problem?.let { Text(it, style = theme.small(0.9f, theme.danger)) }
            }
            FlowRow(Modifier.fillMaxWidth().padding(top = theme.emDp(0.4f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f), Alignment.CenterHorizontally),
                verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                when {
                    job == null -> {
                        if (busy) TGSpinner(theme.strong)
                        TGButton(title, start, primary = true, enabled = ready)
                        TGButton(store.t("Cancelar"), close, enabled = !busy)
                    }
                    job.working -> TGButton(store.t("Cancelar"), { act { store.exports.cancel() } }, enabled = !busy)
                    else -> {
                        if (job.ready) {
                            TGButton(store.t("Guardar como…"), { act { store.exports.share(choose = true) } }, enabled = !busy)
                            TGButton(store.t("Compartir"), { act { store.exports.share() } }, primary = true, enabled = !busy)
                        }
                        TGButton(store.t("Descartar"), discard, danger = true, enabled = !busy)
                    }
                }
                if (job != null) TGButton(store.t("Cerrar"), close)
            }
        }
    } else {
        val leading = if (job == null) store.t("Cancelar") else store.t("Cerrar")
        val trailing: (@Composable () -> Unit)? = if (job != null) null else {
            {
                if (busy) CircularProgressIndicator(color = theme.strong, strokeWidth = 2.dp, modifier = Modifier.padding(horizontal = 20.dp).size(20.dp))
                else TextButton(start, enabled = ready) {
                    Text(store.t("Exportar chat"), style = theme.style(TGTextStyle.BODY, bold = true,
                        color = if (ready) theme.controlStrong else theme.muted), maxLines = 1)
                }
            }
        }
        // Before it starts, the chat's name heads it (the button says «Exportar chat»); then, what it is doing.
        TGToolModernSheet(sheet, if (job == null) exports.name else title, leading, close, onGone, trailing = trailing) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.8f).verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp).padding(top = 6.dp, bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                if (job != null) Text(exports.name, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), modifier = Modifier.tgHeading())
                if (job == null) {
                    // The chat's name heads it; the companion that asked for it goes under (the web joins both).
                    exports.source?.let { Text(it, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = theme.strong)) }
                    Text(store.t("En los chats públicos solo se exportan tus mensajes."),
                        style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
                    Text(store.t("Formato"), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
                    TGModernMaterial {
                        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                            TG_EXPORT_FORMATS.forEachIndexed { index, (value, label) ->
                                SegmentedButton(format == value, { format = value }, SegmentedButtonDefaults.itemShape(index, TG_EXPORT_FORMATS.size),
                                    enabled = !busy, colors = SegmentedButtonDefaults.colors(activeContainerColor = theme.strong.copy(alpha = 0.18f),
                                        activeContentColor = theme.strong, inactiveContainerColor = Color.Transparent,
                                        inactiveContentColor = theme.text, activeBorderColor = theme.line, inactiveBorderColor = theme.line)) {
                                    Text(label, style = theme.style(TGTextStyle.SUBHEADLINE), maxLines = 1)
                                }
                            }
                        }
                    }
                    TGComposeToggle(store.t("Incluir archivos multimedia"), media, { media = it }, modern = true)
                    if (media) {
                        TGComposeField(store.t("Tamaño máximo por archivo (MiB)"), size, { size = it.filter(Char::isDigit).take(4) },
                            modern = true, prompt = "20", keyboard = KeyboardType.Number, capitalize = false)
                    }
                } else {
                    if (job.working) LinearProgressIndicator(Modifier.fillMaxWidth(), color = theme.strong, trackColor = theme.line)
                    Text(status ?: "", style = theme.style(TGTextStyle.BODY, color = if (job.state == "error") theme.danger else theme.text),
                        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                    Column {
                        if (job.working) {
                            TGModernSheetAction(store.t("Cancelar"), Icons.Filled.Delete, danger = true) {
                                if (!busy) act { store.exports.cancel() }
                            }
                        } else {
                            if (job.ready) {
                                TGModernSheetAction(store.t("Compartir"), Icons.Filled.Share) { if (!busy) act { store.exports.share() } }
                                TGModernSheetAction(store.t("Guardar como…"), TGModernIcons.Download) {
                                    if (!busy) act { store.exports.share(choose = true) }
                                }
                            }
                            TGModernSheetAction(store.t("Descartar"), Icons.Filled.Delete, danger = true) { if (!busy) discard() }
                        }
                    }
                }
                problem?.let { Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger)) }
            }
        }
    }
}
