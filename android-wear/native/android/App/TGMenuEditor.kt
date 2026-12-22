package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.gestures.scrollBy
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.zIndex
import kotlinx.coroutines.launch

/** Edits a local draft. The preview never runs an action or opens a real conversation. */
@Composable
internal fun TGMenuEditor(store: TGStore, kind: TGActionMenu, initial: String, modern: Boolean, gone: () -> Unit,
                          save: suspend (String) -> Boolean) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val originals = remember(kind, modern) { kind.catalog(modern) }
    val saved = remember(initial) { TGMenuOrder(initial) }
    var rows by remember(saved, originals) { mutableStateOf(saved.draft(originals)) }
    var reset by remember { mutableStateOf(false) }
    var preview by remember { mutableStateOf(false) }
    var applying by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    val close = { if (!applying) { if (preview) preview = false else gone() } }
    Dialog(onDismissRequest = close, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        TGModernMaterial {
            Surface(modifier = Modifier.padding(12.dp).widthIn(max = 520.dp).fillMaxWidth().wrapContentHeight(),
                shape = theme.modernSheetShape, color = theme.panel) {
                Column(Modifier.padding(horizontal = 12.dp, vertical = 6.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(store.t(kind.title), Modifier.weight(1f).semantics { heading() },
                            style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush))
                        TextButton({ preview = !preview }, enabled = !applying) {
                            Icon(if (preview) Icons.Filled.Edit else TGModernIcons.Eye, null, Modifier.size(20.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(store.t(if (preview) "Editar" else "Preview"))
                        }
                    }
                    HorizontalDivider(color = theme.line)
                    Box(Modifier.weight(1f, fill = false)) {
                        if (preview) {
                            val visible = rows.filterNot { it.hidden }
                            Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState())) {
                                visible.forEachIndexed { index, row ->
                                    if (index > 0) HorizontalDivider(color = theme.line)
                                    val color = if (row.danger) theme.danger else theme.text
                                    Text((if (modern) "" else "> ") + store.t(row.label).replace("{count}", "…"),
                                        Modifier.fillMaxWidth().padding(12.dp), style = theme.style(TGTextStyle.BODY, color = color))
                                }
                                if (visible.isEmpty()) Text(store.t("Cancelar"), Modifier.padding(12.dp), color = theme.muted)
                            }
                        } else TGMenuRows(store, rows, applying) { next ->
                            rows = next
                            reset = false
                            failed = false
                        }
                    }
                    HorizontalDivider(color = theme.line)
                    if (failed) Text(store.t("No disponible"), color = theme.danger)
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        TextButton({
                            rows = originals
                            reset = true
                            failed = false
                        }, modifier = Modifier.weight(1.3f), enabled = !applying) { Text(store.t("Restablecer")) }
                        TextButton({ gone() }, modifier = Modifier.weight(1f), enabled = !applying) { Text(store.t("Cancelar")) }
                        Button({
                            if (!applying) {
                                applying = true
                                val value = if (!reset && rows == saved.draft(originals)) initial else saved.save(rows, reset)
                                scope.launch {
                                    try {
                                        if (save(value)) gone() else failed = true
                                    } finally { applying = false }
                                }
                            }
                        }, modifier = Modifier.weight(1f), enabled = !applying,
                            contentPadding = PaddingValues(horizontal = 6.dp, vertical = 8.dp)) { Text(store.t("Apply")) }
                    }
                }
            }
        }
    }
}

/** Move by measured neighbours, not a fixed row height. Large text may wrap. The handle owns its drag,
 * and the body of the row is still a normal scroll target. */
@Composable
private fun TGMenuRows(store: TGStore, entries: List<TGMenuEntry>, busy: Boolean, edit: (List<TGMenuEntry>) -> Unit) {
    val theme = LocalTGTheme.current
    val scroll = rememberScrollState()
    val current by rememberUpdatedState(entries)
    val update by rememberUpdatedState(edit)
    val sizes = remember { mutableMapOf<String, Int>() }
    val edge = with(LocalDensity.current) { 48.dp.toPx() }
    var moving by remember { mutableStateOf<String?>(null) }
    var shift by remember { mutableFloatStateOf(0f) }
    var start by remember { mutableStateOf(entries) }
    var scrollSpeed by remember { mutableFloatStateOf(0f) }
    var hintHeight by remember { mutableIntStateOf(0) }
    // A drag can receive several pointer changes in a single frame, before the next recomposition.
    var draft by remember { mutableStateOf(entries) }
    fun move(id: String, delta: Float) {
        shift += delta
        val list = draft.toMutableList()
        var at = list.indexOfFirst { it.id == id }
        if (at < 0) return
        val begin = at
        val step = if (shift > 0) 1 else -1
        while (at + step in list.indices) {
            val adjacent = sizes[list[at + step].id] ?: break
            if (adjacent <= 0 || shift * step < adjacent * 0.5f) break
            list.add(at + step, list.removeAt(at))
            shift -= step * adjacent
            at += step
        }
        if (begin != at) {
            draft = list
            update(list)
        }
        if (at == 0) shift = shift.coerceAtLeast(0f)
        if (at == list.lastIndex) shift = shift.coerceAtMost(0f)
        val center = hintHeight + list.take(at).sumOf { sizes[it.id] ?: 0 } + (sizes[id] ?: 0) / 2f + shift - scroll.value
        scrollSpeed = when {
            center < edge -> ((center - edge) * 0.3f).coerceAtLeast(-edge / 3)
            center > scroll.viewportSize - edge -> ((center - scroll.viewportSize + edge) * 0.3f).coerceAtMost(edge / 3)
            else -> 0f
        }
    }
    fun finish(undo: Boolean) {
        if (undo && moving != null) update(start)
        moving = null
        shift = 0f
        scrollSpeed = 0f
    }
    LaunchedEffect(moving) {
        val id = moving ?: return@LaunchedEffect
        while (moving == id) {
            withFrameNanos { }
            if (scrollSpeed != 0f && moving == id) {
                val consumed = scroll.scrollBy(scrollSpeed)
                if (consumed != 0f && moving == id) move(id, consumed)
            }
        }
    }
    Column(Modifier.fillMaxWidth().verticalScroll(scroll, enabled = moving == null)) {
        Text(store.t("Tap to show or hide an action. Drag to reorder."),
            Modifier.onSizeChanged { hintHeight = it.height }.padding(horizontal = 6.dp, vertical = 10.dp),
            style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
        entries.forEachIndexed { index, entry -> key(entry.id) {
            val label = store.t(entry.label).replace("{count}", "…")
            val lifted = moving == entry.id
            val change = !busy && moving == null
            val handle = Modifier.size(48.dp).pointerInput(entry.id, busy) {
                if (!busy) detectVerticalDragGestures(
                    onDragStart = {
                        start = current
                        draft = current
                        moving = entry.id
                        shift = 0f
                    },
                    onVerticalDrag = { pointer, distance ->
                        pointer.consume()
                        if (moving == entry.id) move(entry.id, distance)
                    },
                    onDragEnd = { finish(false) },
                    onDragCancel = { finish(true) },
                )
            }
            Row(Modifier.fillMaxWidth().heightIn(min = 50.dp)
                .onSizeChanged { sizes[entry.id] = it.height }
                .zIndex(if (lifted) 1f else 0f)
                .graphicsLayer { translationY = if (lifted) shift else 0f }
                .background(if (lifted) theme.selected else theme.panel)
                .semantics(mergeDescendants = true) {
                    if (change) customActions = listOfNotNull(
                        if (index == 0) null else CustomAccessibilityAction(store.t("Move up")) {
                            edit(entries.toMutableList().apply { add(index - 1, removeAt(index)) }); true
                        },
                        if (index == entries.lastIndex) null else CustomAccessibilityAction(store.t("Move down")) {
                            edit(entries.toMutableList().apply { add(index + 1, removeAt(index)) }); true
                        },
                    )
                }, verticalAlignment = Alignment.CenterVertically) {
                Row(Modifier.weight(1f).heightIn(min = 48.dp)
                    .toggleable(!entry.hidden, enabled = change && !entry.required, role = Role.Checkbox) {
                        edit(entries.toMutableList().apply { set(index, entry.copy(hidden = !it)) })
                    }.padding(horizontal = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(!entry.hidden, onCheckedChange = null, enabled = !busy && !entry.required)
                    Spacer(Modifier.width(10.dp))
                    Text(label, style = theme.style(TGTextStyle.BODY, color = if (entry.hidden) theme.muted else theme.text))
                }
                Icon(Icons.Filled.Menu, null, handle.padding(12.dp), tint = theme.muted)
            }
        } }
    }
}
