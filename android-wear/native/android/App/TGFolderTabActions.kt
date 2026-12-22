// Shared folder actions for Modern and Classic. Only explicit confirmation changes Telegram.
package org.tgas.nativeui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.scrollBy
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.zIndex
import kotlin.math.roundToInt
import kotlinx.coroutines.isActive

internal data class TGFolderRequest(val action: String, val folder: TGFolder?)

internal class TGFolderTabActions(store: TGStore) {
    val manager = TGFolderManager(store)
    var menu by mutableStateOf<Long?>(null) // zero is All
    var request by mutableStateOf<TGFolderRequest?>(null)
    var order by mutableStateOf<List<Long?>?>(null)
    val editing get() = order != null
    val enabled get() = !editing && request == null && !manager.busy

    fun move(id: Long?, to: Int, premium: Boolean): Boolean {
        val draft = order ?: return false
        val from = draft.indexOf(id)
        if (from == to || from < 0 || to !in draft.indices || manager.busy) return false
        val next = draft.toMutableList().apply { add(to, removeAt(from)) }
        if (!premium && next.indexOf(null) != draft.indexOf(null)) return false
        order = next
        return true
    }
}

@Composable
internal fun BoxScope.TGFolderTabMenu(store: TGStore, chats: TGChatsState, tabs: TGFolderTabActions, folder: TGFolder?,
                             premium: Boolean) {
    if (tabs.menu != (folder?.id ?: 0L)) return
    val t = store::t
    val unread = folder?.unreadCount?.takeIf { it >= 0 }?.let { it > 0 } ?: chats.supportsUnread(folder?.id)
    TGPlainDropdown(true, { tabs.menu = null }) {
        fun request(action: String) { tabs.request = TGFolderRequest(action, folder) }
        if (folder == null) item(t("Edit folders"), Icons.Filled.Edit) { request("folders") }
        else {
            item(t("Edit folder"), Icons.Filled.Edit) { request("edit") }
            item(t("Add chats"), Icons.Filled.Add) { request("add") }
            if (unread) item(t("Read all"), Icons.Filled.Check) { request("read") }
            if (folder.canMuteAll) {
                if (folder.mutedAll) item(t("Unmute all"), Icons.Filled.Notifications) { request("unmute") }
                else item(t("Mute all"), Icons.Filled.Notifications) { request("mute") }
            }
            if (folder.canShare) item(t("Share folder"), Icons.Filled.Share) { request("share") }
        }
        if (!chats.unreadOnly && unread && folder?.excludeRead != true)
            item(t("Show unread"), Icons.Filled.Email) { store.chats.selectFolder(folder?.id, onlyUnread = true) }
        if (chats.folders.size > 1 || premium)
            item(t("Reorder tabs"), Icons.Filled.Menu) { tabs.order = chats.folderIds }
        if (folder != null) {
            divider()
            item(t(if (folder.shared) "Leave folder" else "Delete"), Icons.Filled.Delete, danger = true) { request("delete") }
        }
    }
}

@Composable
internal fun TGFolderStrip(store: TGStore, chats: TGChatsState, tabs: TGFolderTabActions, modern: Boolean,
                           premium: Boolean, selectable: Boolean, content: @Composable () -> Unit) {
    val manager = tabs.manager
    val scope = rememberCoroutineScope()
    val theme = LocalTGTheme.current
    val t = store::t
    LaunchedEffect(chats.folderIds, premium, selectable) {
        if (!selectable || tabs.menu?.takeIf { it != 0L }?.let { it !in chats.folderIds } == true)
            tabs.menu = null
        tabs.order?.let { draft ->
            // A confirmed removal can arrive while reordering. Keep the surviving draft, but do
            // not overwrite another device's changes if a new folder has appeared in the meantime.
            val remaining = draft.filter { it in chats.folderIds }
            tabs.order = remaining.takeIf { selectable && chats.orderForTelegram(it, premium) != null }
        }
        if (tabs.request?.folder?.id?.let { it !in chats.folderIds } == true) tabs.request = null
    }
    LaunchedEffect(chats.unreadOnly, chats.folder, chats.folders, chats.chats, chats.loaded) {
        if (chats.loaded && chats.unreadOnly && !chats.supportsUnread(chats.folder))
            store.chats.selectFolder(chats.folder, onlyUnread = false)
    }
    BackHandler(enabled = tabs.editing && !manager.busy) { tabs.order = null }
    if (tabs.editing) {
        TGFolderReorder(store, chats, tabs, premium) {
            val draft = tabs.order ?: return@TGFolderReorder
            manager.once(scope) { if (manager.saveTabs(draft)) tabs.order = null }
        }
    } else Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.weight(1f)) { content() }
        if (chats.unreadOnly) IconButton({ store.chats.selectFolder(chats.folder, onlyUnread = false) }) {
            Icon(Icons.Filled.Close, t("Show unread") + " · " + t("Cerrar"), tint = theme.controlStrong)
        }
    }
    val request = tabs.request ?: return
    val folder = request.folder
    val close = { tabs.request = null }
    if (folder == null) {
        TGFoldersScreen(store, modern, close)
        return
    }
    when (request.action) {
        "edit", "add", "share" -> TGFolderForm(store, manager, folder.id, modern,
            addChats = request.action == "add", share = request.action == "share", close = close)
        "delete" -> {
            var peers by remember(request) { mutableStateOf<List<TGFolderPeer>?>(if (folder.shared) null else emptyList()) }
            LaunchedEffect(request) { if (folder.shared) peers = manager.leaveSuggestions(folder) }
            val leaving = peers
            if (leaving == null) AlertDialog(close, title = { Text(folder.title) },
                text = { CircularProgressIndicator() }, confirmButton = { TextButton(close) { Text(t("Cancelar")) } })
            else TGDeleteFolder(store, manager, folder, leaving, scope, close)
        }
        else -> {
            val (question, label) = when (request.action) {
                "read" -> "Mark all chats in this folder as read?" to "Read all"
                "mute" -> "Mute all chats in this folder?" to "Mute all"
                "unmute" -> "Unmute all chats in this folder?" to "Unmute all"
                else -> return
            }
            AlertDialog(close, title = { Text(folder.title) }, text = { Text(t(question)) },
                confirmButton = {
                    TextButton({
                        close()
                        manager.once(scope) { manager.bulk(folder, request.action) }
                    }, enabled = !manager.busy) { Text(t(label)) }
                },
                dismissButton = { TextButton(close) { Text(t("Cancelar")) } })
        }
    }
}

/** Equal-width slots keep measured drag distance stable as short and long folder names cross.
 * Drag the handle, scroll from the label, or use TalkBack's previous/next actions. */
@Composable
private fun TGFolderReorder(store: TGStore, chats: TGChatsState, tabs: TGFolderTabActions, premium: Boolean,
                            done: () -> Unit) {
    val theme = LocalTGTheme.current
    val t = store::t
    val scroll = rememberScrollState()
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    val direction = if (rtl) -1 else 1
    val draft = tabs.order ?: return
    val slot = 154.dp
    val step = with(LocalDensity.current) { slot.toPx() }
    var held by remember { mutableStateOf<Long?>(null) }
    var shift by remember { mutableFloatStateOf(0f) }
    var before by remember { mutableStateOf<List<Long?>?>(null) }
    fun drag(dx: Float) {
        val key = held ?: return
        val id = key.takeIf { it != 0L }
        val order = tabs.order ?: return
        val at = order.indexOf(id)
        if (at < 0) return
        val delta = shift + dx
        val next = (at + (delta / step).roundToInt()).coerceIn(0, order.lastIndex)
        val moved = if (tabs.move(id, next, premium)) next - at else 0
        shift = (delta - step * moved).coerceIn(-step * (at + moved), step * (order.lastIndex - at - moved))
    }
    fun release(cancel: Boolean) {
        if (cancel && held != null) before?.let { tabs.order = it }
        held = null
        shift = 0f
        before = null
    }
    LaunchedEffect(held) {
        val key = held ?: return@LaunchedEffect
        while (isActive) {
            withFrameNanos { }
            val index = tabs.order?.indexOf(key.takeIf { it != 0L }) ?: break
            if (index < 0 || held != key) break
            val center = (index + 0.5f) * step + shift - scroll.value
            val edge = minOf(step * 0.56f, scroll.viewportSize * 0.4f)
            val speed = when {
                center < edge -> -step / 18f
                center > scroll.viewportSize - edge -> step / 18f
                else -> 0f
            }
            if (speed != 0f) drag(scroll.scrollBy(speed))
        }
    }
    Row(Modifier.fillMaxWidth().tgPanel(theme), verticalAlignment = Alignment.CenterVertically) {
        Row(Modifier.weight(1f).horizontalScroll(scroll).padding(horizontal = 16.dp)) {
            draft.forEachIndexed { index, id ->
                val folder = chats.folders.firstOrNull { it.id == id }
                val key = id ?: 0L
                val lifted = held == key
                val canMove = (premium || id != null) && !tabs.manager.busy
                key(key) {
                    Row(Modifier.width(slot).heightIn(min = 48.dp).zIndex(if (lifted) 1f else 0f)
                        .graphicsLayer { translationX = if (lifted) shift * direction else 0f }
                        .background(theme.panel).semantics(mergeDescendants = false) {
                            if (canMove) customActions = listOfNotNull(
                                if (index > 0 && (premium || draft[index - 1] != null))
                                    CustomAccessibilityAction(t("Move up")) { tabs.move(id, index - 1, premium) } else null,
                                if (index < draft.lastIndex && (premium || draft[index + 1] != null))
                                    CustomAccessibilityAction(t("Move down")) { tabs.move(id, index + 1, premium) } else null)
                        }, verticalAlignment = Alignment.CenterVertically) {
                        if (canMove) Icon(Icons.Filled.Menu, t("Reorder"), tint = theme.muted,
                            modifier = Modifier.size(40.dp).pointerInput(key, step, premium, rtl) {
                                detectDragGestures(
                                    onDragStart = { before = tabs.order; held = key; shift = 0f },
                                    onDragCancel = { release(true) }, onDragEnd = { release(false) }
                                ) { change, distance ->
                                    change.consume()
                                    drag(distance.x * direction)
                                }
                            }.padding(9.dp))
                        TGInlineLabel(store, folder?.title ?: t("Todos los chats"), folder?.emoji.orEmpty(),
                            style = theme.style(TGTextStyle.SUBHEADLINE, bold = id == chats.folder),
                            maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f).padding(start = 4.dp))
                        if (folder != null) IconButton({ tabs.request = TGFolderRequest("delete", folder) },
                            enabled = !tabs.manager.busy && held == null, modifier = Modifier.size(40.dp)) {
                            Icon(Icons.Filled.Close, t("Eliminar carpeta") + " · " + folder.title, tint = theme.danger)
                        }
                    }
                }
            }
        }
        TextButton(done, enabled = !tabs.manager.busy && held == null) {
            Text(t("Done"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
        }
    }
}
