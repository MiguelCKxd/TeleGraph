// 4.0 phase 3a: the downloads panel and its indicator (downloads.js), drawn from TGDownloads in both
// designs (native/ios/App/TGDownloads.swift on iOS). The home screens host them over every screen.
package org.tgas.nativeui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.core.animateOffsetAsState
import androidx.compose.animation.core.snap
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.absoluteOffset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/** One action of a download: its catalogue key, whether it destroys something, what it does. */
internal data class TGDownloadAction(val key: String, val danger: Boolean, val run: () -> Unit)

/**
 * The actions a download's state allows (downloads.js draw()): pause, resume, cancel, retry, open, save,
 * share, remove from the list, delete the file. `save` (a photo or a video) and `delete` ask first.
 */
internal fun tgDownloadActions(item: TGDownload, downloads: TGDownloads, scope: CoroutineScope,
                               save: (TGDownload) -> Unit, delete: (TGDownload) -> Unit): List<TGDownloadAction> {
    val state = item.state
    fun control(action: String): () -> Unit = { scope.launch { downloads.control(item, action) } }
    fun open(action: String): () -> Unit = { scope.launch { downloads.open(item, action) } }
    return buildList {
        if (state in setOf("queued", "downloading")) add(TGDownloadAction("Pausar", false, control("pause")))
        if (state == "paused") add(TGDownloadAction("Reanudar", false, control("resume")))
        if (state in setOf("queued", "downloading", "paused")) add(TGDownloadAction("Cancelar", false, control("cancel")))
        if (state in setOf("failed", "cancelled")) add(TGDownloadAction("Reintentar desde el principio", false, control("retry")))
        if (state == "ready") {
            add(TGDownloadAction("Open", false, open("file")))
            add(TGDownloadAction("Save", false) { if (item.galleryMedia) save(item) else open("save")() })
            add(TGDownloadAction("Share", false, open("share")))
        }
        if (state !in setOf("queued", "downloading", "cancelling", "pausing", "opening")) {
            add(TGDownloadAction("Quitar", false, control("dismiss")))
        }
        if (state == "ready") add(TGDownloadAction("Eliminar archivo", true) { delete(item) })
        else if (state == "paused") add(TGDownloadAction("Eliminar archivo", true, control("delete")))  // only a partial file
    }
}

/** The panel and the indicator over the home screen and the screens layered on it. */
@Composable
internal fun BoxScope.TGDownloadsHost(store: TGStore, modern: Boolean) {
    val theme = LocalTGTheme.current
    val state by store.downloads.state.collectAsState()
    TGDownloadIndicator(store, state.latest, modern, Modifier.fillMaxSize()
        // Clear of the header above and of the composer, the floating button or the tab bar below.
        .windowInsetsPadding(WindowInsets.safeDrawing)
        .padding(top = if (modern) 60.dp else theme.emDp(3.2f), bottom = if (modern) 72.dp else theme.emDp(3.4f)))
    if (state.showing) {
        if (modern) TGModernDownloadsSheet(store, state) else TGDownloadsSheet(store, state)
    }
}

/** The active download's progress, with its own remembered corner. */
@Composable
private fun TGDownloadIndicator(store: TGStore, item: TGDownload?, modern: Boolean, modifier: Modifier) {
    val theme = LocalTGTheme.current
    val haptic = LocalHapticFeedback.current
    val context = LocalContext.current
    val prefs = remember(context) { context.getSharedPreferences("tg_native", android.content.Context.MODE_PRIVATE) }
    var corner by remember(prefs) { mutableIntStateOf(prefs.getInt("download_corner", 1)) }
    AnimatedVisibility(item != null, modifier, enter = fadeIn(), exit = fadeOut()) {
        val shown = item ?: return@AnimatedVisibility
        BoxWithConstraints(Modifier.fillMaxSize()) {
            val width = constraints.maxWidth
            val height = constraints.maxHeight
            val margin = with(LocalDensity.current) { 12.dp.toPx() }
            var buttonSize by remember { mutableStateOf(IntSize.Zero) }
            val maxX = (width - buttonSize.width).coerceAtLeast(0).toFloat()
            val maxY = (height - buttonSize.height).coerceAtLeast(0).toFloat()
            val bounds by rememberUpdatedState(Offset(maxX, maxY))
            val insetX = minOf(margin, maxX / 2)
            val insetY = minOf(margin, maxY / 2)
            val anchor = Offset(
                if (corner % 2 == 0) insetX else maxX - insetX,
                if (corner < 2) insetY else maxY - insetY,
            )
            var drag by remember { mutableStateOf<Offset?>(null) }
            val position by animateOffsetAsState(drag ?: anchor, if (drag == null) theme.spring() else snap(), label = "download corner")
            val name = shown.name.ifEmpty { store.t("File") }
            val progress = shown.percent?.let { "$it%" } ?: shown.amount
            val shape = if (modern) CircleShape else theme.buttonShape
            Row(
                Modifier.absoluteOffset {
                    val point = drag ?: position
                    IntOffset(point.x.coerceIn(0f, maxX).roundToInt(), point.y.coerceIn(0f, maxY).roundToInt())
                }
                    .widthIn(max = minOf(320.dp, maxWidth * 0.75f))
                    .heightIn(min = 44.dp)
                    .onSizeChanged { buttonSize = it }
                    .clip(shape)
                    .background(if (modern) theme.panel.copy(alpha = 0.94f) else theme.fill(theme.panel))
                    .then(if (modern) Modifier else Modifier.border(1.dp, theme.line, shape))
                    .clickable(role = Role.Button) { store.downloads.show() }
                    .pointerInput(width, height) {
                        detectDragGestures(
                            onDragStart = { drag = position },
                            onDragCancel = { drag = null },
                            onDragEnd = {
                                val end = drag ?: position
                                corner = (if (end.x < bounds.x / 2) 0 else 1) + (if (end.y < bounds.y / 2) 0 else 2)
                                prefs.edit().putInt("download_corner", corner).apply()
                                drag = null
                                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                            },
                        ) { change, amount ->
                            change.consume()
                            val current = (drag ?: position) + amount
                            drag = Offset(current.x.coerceIn(0f, bounds.x), current.y.coerceIn(0f, bounds.y))
                        }
                    }
                    .semantics { contentDescription = listOf(store.t("Descargas"), name, progress).joinToString(" · ") }
                    .padding(horizontal = 12.dp, vertical = 7.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                if (modern) {
                    val fraction = shown.percent?.let { it / 100f }
                    if (fraction != null) CircularProgressIndicator({ fraction }, Modifier.size(16.dp), color = theme.strong, strokeWidth = 2.dp)
                    else CircularProgressIndicator(Modifier.size(16.dp), color = theme.strong, strokeWidth = 2.dp)
                } else {
                    Text("↓", style = theme.small(1f, theme.strong, bold = true))
                }
                Text(name, style = theme.small(if (modern) 0.9f else 0.85f), maxLines = 1, overflow = TextOverflow.MiddleEllipsis,
                    modifier = Modifier.weight(1f, fill = false))
                Text(progress, style = theme.small(if (modern) 0.9f else 0.85f, theme.muted))
            }
        }
    }
}

/** «Guardar en archivos» or «Guardar en galería» for a photo or a video, and the delete confirmation. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGDownloadQuestions(store: TGStore, choosing: TGDownload?, deleting: TGDownload?, modern: Boolean,
                                 done: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    if (!modern) {
        // Clásico asks with its own sheets, as the profile's «Leave» and «Block».
        choosing?.let { item ->
            val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
            TGSheet(done, sheet, store.t("Save") + ": " + item.name) {
                listOf("Guardar en archivos" to "save", "Guardar en galería" to "save_gallery").forEach { (key, action) ->
                    TGSheetItem(store.t(key)) { done(); scope.launch { store.downloads.open(item, action) } }
                }
                TGSheetItem(store.t("Cancelar"), onClick = done)
            }
        }
        deleting?.let { item ->
            val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
            TGSheet(done, sheet, item.name) {
                Text(store.t("¿Eliminar el archivo descargado? No se puede deshacer."), style = theme.small(1f, theme.text),
                    modifier = Modifier.padding(start = theme.emDp(0.4f), end = theme.emDp(0.4f), bottom = theme.emDp(0.5f)))
                TGSheetItem(store.t("Eliminar archivo"), danger = true) {
                    done(); scope.launch { store.downloads.control(item, "delete") }
                }
                TGSheetItem(store.t("Cancelar"), onClick = done)
            }
        }
        return
    }
    val wrap: @Composable (@Composable () -> Unit) -> Unit = { content -> TGModernMaterial(content) }
    choosing?.let { item ->
        val choices = listOf("Guardar en archivos" to "save", "Guardar en galería" to "save_gallery")
        if (theme.systemMenus) TGSystemActions(store.t("Save"), done, choices.map { (key, action) ->
            TGSystemItem(store.t(key)) { scope.launch { store.downloads.open(item, action) } }
        }, store.t("Cancelar"), item.name)
        else wrap {
            AlertDialog(onDismissRequest = done, containerColor = theme.fill(theme.panel),
                title = { Text(store.t("Save"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.strong)) },
                text = {
                    Column {
                        choices.forEach { (key, action) ->
                            Text(store.t(key), style = theme.style(TGTextStyle.BODY, color = theme.control),
                                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.Button) {
                                    done()
                                    scope.launch { store.downloads.open(item, action) }
                                }.padding(vertical = 12.dp))
                        }
                    }
                },
                confirmButton = {},
                dismissButton = { TextButton(done) { Text(store.t("Cancelar"), color = theme.muted) } })
        }
    }
    deleting?.let { item ->
        if (theme.systemMenus) TGSystemActions(item.name, done, listOf(
            TGSystemItem(store.t("Eliminar archivo"), danger = true) { scope.launch { store.downloads.control(item, "delete") } }
        ), store.t("Cancelar"), store.t("¿Eliminar el archivo descargado? No se puede deshacer."))
        else wrap {
            AlertDialog(onDismissRequest = done, containerColor = theme.fill(theme.panel),
                text = { Text(store.t("¿Eliminar el archivo descargado? No se puede deshacer."), style = theme.style(TGTextStyle.BODY)) },
                confirmButton = {
                    TextButton({ done(); scope.launch { store.downloads.control(item, "delete") } }) {
                        Text(store.t("Eliminar archivo"), color = theme.danger)
                    }
                },
                dismissButton = { TextButton(done) { Text(store.t("Cancelar"), color = theme.muted) } })
        }
    }
}

// ---- Clásico

/** The panel (`.downloads-sheet`): «+-- Descargas --+», a block per download with its state, its bar, what
 *  has arrived and the actions of its state, then «[Actualizar] [Close]». */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun TGDownloadsSheet(store: TGStore, state: TGDownloadsState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var choosing by remember { mutableStateOf<TGDownload?>(null) }
    var deleting by remember { mutableStateOf<TGDownload?>(null) }
    val heading = state.notice ?: if (state.items.isEmpty()) store.t("No hay descargas.") else null
    TGSheet({ store.downloads.hide() }, sheet, store.t("Descargas")) {
        heading?.let {
            Text(it, style = theme.small(0.85f, theme.muted), modifier = Modifier.padding(horizontal = theme.emDp(0.4f)).padding(bottom = theme.emDp(0.4f)))
        }
        if (state.items.isNotEmpty()) {
            Column(Modifier.heightIn(max = 460.dp).verticalScroll(rememberScrollState())) {
                state.items.forEach { item ->
                    Column(
                        Modifier.fillMaxWidth().tgSeparator(theme, "dashed", color = theme.line).padding(theme.emDp(0.5f)),
                        verticalArrangement = Arrangement.spacedBy(theme.emDp(0.25f)),
                    ) {
                        Text(item.name.ifEmpty { store.t("File") }, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.strong),
                            maxLines = 2, overflow = TextOverflow.Ellipsis)
                        Text(store.t(item.stateKey), style = theme.small(0.85f, theme.muted))
                        if (item.showsProgress) TGProgressLine(item.percent?.let { minOf(99, it) / 100f })
                        Text(item.amount, style = theme.small(0.85f),
                            modifier = Modifier.semantics { contentDescription = store.t("Progreso de descarga") + " " + item.amount })
                        item.errorKey?.let { Text(store.t(it), style = theme.small(0.85f, theme.danger)) }
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                            tgDownloadActions(item, store.downloads, scope, { choosing = it }, { deleting = it }).forEach { action ->
                                TGButton(store.t(action.key), action.run, danger = action.danger)
                            }
                        }
                    }
                }
            }
        }
        Text(store.t("Puedes cerrar este panel. Las descargas continuarán mientras la app esté activa."),
            style = theme.small(0.85f, theme.muted), modifier = Modifier.padding(theme.emDp(0.4f)))
        Row(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
            TGButton(store.t("Actualizar"), { scope.launch { store.downloads.refresh() } })
            TGButton(store.t("Close"), { scope.launch { sheet.hide() }.invokeOnCompletion { store.downloads.hide() } }, primary = true)
        }
    }
    TGDownloadQuestions(store, choosing, deleting, modern = false) { choosing = null; deleting = null }
}

/** A progress bar in the text colour over a quiet track (`progress`); moving when the size is unknown. */
@Composable
internal fun TGProgressLine(fraction: Float?) {
    val theme = LocalTGTheme.current
    if (fraction != null) {
        LinearProgressIndicator({ fraction }, Modifier.fillMaxWidth().padding(vertical = 2.dp), color = theme.text,
            trackColor = theme.line.copy(alpha = 0.6f), gapSize = 0.dp, drawStopIndicator = {})
    } else {
        LinearProgressIndicator(Modifier.fillMaxWidth().padding(vertical = 2.dp), color = theme.text,
            trackColor = theme.line.copy(alpha = 0.6f), gapSize = 0.dp)
    }
}

// ---- Moderno

/** The panel with Material's pieces: a sheet, a card per download with a bar, its first actions as
 *  buttons and the rest in a menu. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGModernDownloadsSheet(store: TGStore, state: TGDownloadsState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState()
    var choosing by remember { mutableStateOf<TGDownload?>(null) }
    var deleting by remember { mutableStateOf<TGDownload?>(null) }
    val heading = state.notice ?: if (state.items.isEmpty()) store.t("No hay descargas.") else null
    TGModernMaterial {
        ModalBottomSheet(onDismissRequest = { store.downloads.hide() }, sheetState = sheet, containerColor = theme.fill(theme.panel),
            shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
            Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(store.t("Descargas"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.strong),
                        modifier = Modifier.tgHeading().weight(1f))
                    TextButton({ scope.launch { store.downloads.refresh() } }) { Text(store.t("Actualizar"), color = theme.strong) }
                }
                heading?.let { Text(it, style = theme.small(0.9f, theme.muted)) }
                Column(Modifier.heightIn(max = 520.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    state.items.forEach { item -> TGModernDownloadCard(store, item, scope, { choosing = it }, { deleting = it }) }
                }
                Text(store.t("Puedes cerrar este panel. Las descargas continuarán mientras la app esté activa."),
                    style = theme.small(0.85f, theme.muted))
            }
        }
    }
    TGDownloadQuestions(store, choosing, deleting, modern = true) { choosing = null; deleting = null }
}

@Composable
private fun TGModernDownloadCard(store: TGStore, item: TGDownload, scope: CoroutineScope, save: (TGDownload) -> Unit,
                                 delete: (TGDownload) -> Unit) {
    val theme = LocalTGTheme.current
    val actions = tgDownloadActions(item, store.downloads, scope, save, delete)
    var more by remember { mutableStateOf(false) }
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(theme.text.copy(alpha = 0.06f)).padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(when (item.state) {
                "ready" -> Icons.Filled.CheckCircle
                "failed" -> Icons.Filled.Warning
                else -> TGModernIcons.Download
            }, null, tint = if (item.state == "failed") theme.danger else theme.strong, modifier = Modifier.size(20.dp))
            Spacer(Modifier.size(10.dp))
            Text(item.name.ifEmpty { store.t("File") }, style = theme.style(TGTextStyle.BODY, bold = true), maxLines = 2,
                overflow = TextOverflow.Ellipsis)
        }
        if (item.showsProgress) {
            val fraction = item.percent?.let { minOf(99, it) / 100f }
            if (fraction != null) LinearProgressIndicator({ fraction }, Modifier.fillMaxWidth(), color = theme.strong,
                trackColor = theme.muted.copy(alpha = 0.25f))
            else LinearProgressIndicator(Modifier.fillMaxWidth(), color = theme.strong, trackColor = theme.muted.copy(alpha = 0.25f))
        }
        Row {
            Text(store.t(item.stateKey), style = theme.small(0.85f, theme.muted), modifier = Modifier.weight(1f))
            Text(item.amount, style = theme.small(0.85f, theme.muted),
                modifier = Modifier.semantics { contentDescription = store.t("Progreso de descarga") + " " + item.amount })
        }
        item.errorKey?.let { Text(store.t(it), style = theme.small(0.85f, theme.danger)) }
        if (actions.isNotEmpty()) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                actions.take(3).forEach { action ->
                    FilledTonalButton(action.run, contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 12.dp),
                        colors = ButtonDefaults.filledTonalButtonColors(containerColor = theme.strong.copy(alpha = 0.16f),
                            contentColor = theme.strong)) {
                        Text(store.t(action.key), style = theme.small(0.85f, if (action.danger) theme.danger else theme.strong), maxLines = 1)
                    }
                }
                if (actions.size > 3) {
                    Box {
                        IconButton({ more = true }, Modifier.semantics { contentDescription = store.t("Más") }) {
                            Icon(Icons.Filled.MoreVert, null, tint = theme.muted)
                        }
                        if (theme.systemMenus) TGSystemPopup(more, { more = false }, actions.drop(3).map { action ->
                            TGSystemItem(store.t(action.key), danger = action.danger) { action.run() }
                        }, Modifier.matchParentSize())
                        else DropdownMenu(more, { more = false }, containerColor = theme.fill(theme.panel)) {
                            actions.drop(3).forEach { action ->
                                DropdownMenuItem({ Text(store.t(action.key), color = if (action.danger) theme.danger else theme.text) },
                                    { more = false; action.run() })
                            }
                        }
                    }
                }
            }
        }
    }
}

/** A text over the viewer or the screens in white on a dark pill (the viewer's status line). */
@Composable
internal fun TGDarkPill(text: String, modern: Boolean) {
    val theme = LocalTGTheme.current
    Text(text, style = theme.small(if (modern) 0.9f else 0.85f, Color.White),
        modifier = Modifier.clip(CircleShape).background(Color.Black.copy(alpha = 0.55f)).padding(horizontal = 12.dp, vertical = 6.dp))
}
