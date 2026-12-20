package org.tgas.nativeui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.FavoriteBorder
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject

/** Reverse-layout offsets start at the composer's edge. Ignore thin slivers and the part behind the header. */
internal fun tgReactionVisible(start: Int, end: Int, offset: Int, size: Int, minimum: Int): Boolean =
    size > 0 && offset >= start && minOf(end, offset + size) - offset >= minOf(minimum, size)

private fun visiblePending(list: LazyListState, rows: TGChatLines, minimum: Int, covered: Int,
                           target: Long? = null): List<Long> {
    if (list.isScrollInProgress) return emptyList()
    val info = list.layoutInfo
    val ids = mutableListOf<Long>()
    for (item in info.visibleItemsInfo) {
        if (item.index !in 0 until rows.size || rows.key(item.index) != item.key ||
            !tgReactionVisible(info.viewportStartOffset, info.viewportEndOffset - covered, item.offset, item.size, minimum)) continue
        val row = (rows[item.index] as? TGChatLine.Message)?.message ?: continue
        if (target != null) {
            if (target == row.id || row.albumItems.any { it.id == target }) return listOf(target)
        } else if (row.albumItems.isEmpty()) {
            if (row.unseenReaction) ids.add(row.id)
        } else row.albumItems.filter { it.unseenReaction }.forEach { ids.add(it.id) }
    }
    return ids.distinct().take(50)
}

/** The button and automatic receipts share one operation. Suspend receipts during a jump, including context loading. */
@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
@Composable
internal fun TGUnreadReactions(store: TGStore, chat: TGChat, conversation: TGConversationState, lines: TGChatLines,
                               list: LazyListState, lit: Long?, unobstructed: Boolean, header: Dp = 0.dp) {
    val peer = conversation.peer ?: return
    val account = conversation.account ?: return
    val topic = conversation.topic?.id
    val count = conversation.topic?.reactions ?: chat.reactions
    // The core can emit a zero-count chat patch before the write response arrives. Keep its scope alive
    // until the chat leaves composition, so the matching message flags are cleared as well.
    val scope = rememberCoroutineScope()
    if (count <= 0 || conversation.preview || conversation.discussion != null || chat.kind == "secret" ||
        peer != chat.id || topic == null && chat.forum) return
    val theme = LocalTGTheme.current
    val density = LocalDensity.current
    val minimum = with(density) { 56.dp.roundToPx() }
    val covered = with(density) { header.roundToPx() }
    var busy by remember(list, account) { mutableStateOf(false) }
    var jumping by remember(list, account) { mutableStateOf(false) }
    var menu by remember(list, account) { mutableStateOf(false) }
    val rows by rememberUpdatedState(lines)
    val highlighted by rememberUpdatedState(lit)
    val pending by rememberUpdatedState(count)
    val active by rememberUpdatedState(LocalTGChatActive.current && !LocalTGChatCovered.current &&
        LocalWindowInfo.current.isWindowFocused && unobstructed && !menu && conversation.selection == null &&
        conversation.tool == null && !conversation.loading)
    fun current(): Boolean {
        val state = store.conversation.state.value
        val shell = store.state.value
        return !shell.locked && shell.account == account && state.account == account && state.peer == peer &&
            state.topic?.id == topic && state.discussion == null && !state.preview
    }
    suspend fun request(action: String, ids: List<Long> = emptyList()): Long? {
        if (!current() || pending <= 0 || action == "seen" && ids.isEmpty()) return null
        val params = mutableMapOf<String, Any>("account" to account, "peer" to peer, "action" to action)
        if (topic != null) params["topic_id"] = topic
        if (action == "seen") params["ids"] = ids
        val answer = store.client.forAccount(account).call("unread_reactions", params) as? JSONObject ?: return null
        if (!current()) return null
        val remaining = answer.optInt("count", -1)
        if (remaining < 0) return null
        store.conversation.applyReactionRead(peer, account, topic, remaining, action == "all", ids)
        return answer.optLong("id").takeIf { it > 0 && remaining > 0 }
    }
    fun perform(action: String, ids: List<Long> = emptyList()) {
        if (busy || !current() || pending <= 0 || (action == "seen" && !active)) return
        busy = true
        jumping = action == "next"
        scope.launch {
            try {
                val id = request(action, ids)
                if (action == "next" && id != null && current() && active) {
                    store.conversation.jump(id)
                    if (!current() || store.conversation.state.value.focus != id) return@launch
                    val reached = withTimeoutOrNull(4500) {
                        snapshotFlow {
                            active && highlighted == rows.rowMessage(id) &&
                                visiblePending(list, rows, minimum, covered, id).isNotEmpty()
                        }.first { it }
                    }
                    if (reached == true && current() && active) request("seen", listOf(id))
                }
            } catch (error: Exception) {
                if (error is CancellationException) throw error
                if (current() && action != "seen") store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
            } finally { jumping = false; busy = false }
        }
    }
    LaunchedEffect(list, account, topic, minimum, covered) {
        snapshotFlow {
            if (active && !jumping) visiblePending(list, rows, minimum, covered) else emptyList()
        }.collectLatest { ids ->
            if (ids.isNotEmpty()) {
                delay(275)
                if (active && !jumping && current() && !list.isScrollInProgress) perform("seen", ids)
            }
        }
    }
    if (!unobstructed || conversation.selection != null || conversation.tool != null) return
    val next = store.t("Next reaction")
    val all = store.t("Mark all reactions as read")
    val description = store.t("Unread reactions") + " · " + count
    Box(Modifier.padding(top = 8.dp, bottom = 5.dp), contentAlignment = Alignment.TopCenter) {
        Box(Modifier.size(44.dp).clip(CircleShape).background(theme.fill(theme.panel))
            .semantics { contentDescription = description }
            .combinedClickable(enabled = !busy, role = Role.Button, onClickLabel = next,
                onLongClickLabel = all, onLongClick = { menu = true }, onClick = { perform("next") }),
            contentAlignment = Alignment.Center) {
            Icon(Icons.Filled.FavoriteBorder, null, tint = theme.controlStrong)
        }
        Box(Modifier.offset(y = (-8).dp).background(Color(0xFF288AFA), CircleShape)
            .defaultMinSize(minWidth = 19.dp, minHeight = 19.dp).padding(horizontal = 4.dp), contentAlignment = Alignment.Center) {
            Text(if (count > 999) "999+" else count.toString(), color = Color.White, fontSize = 11.sp, maxLines = 1)
        }
        DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
            DropdownMenuItem(text = { Text(all) }, onClick = { menu = false; perform("all") })
        }
    }
}

/** Pulse the actual reaction strip once when the row becomes read, without changing its layout. */
@Composable
internal fun Modifier.tgReactionPulse(message: TGMessage): Modifier {
    if (LocalTGTheme.current.reduceMotion) return this
    val pending = message.unseenReaction || message.albumItems.any { it.unseenReaction }
    var armed by remember(message.id) { mutableStateOf(pending) }
    if (!pending && !armed) return this
    val scale = remember(message.id) { Animatable(1f) }
    LaunchedEffect(pending) {
        if (pending) armed = true
        else if (armed) {
            scale.animateTo(1.13f, tween(125))
            scale.animateTo(1f, tween(200))
            armed = false
        }
    }
    return graphicsLayer {
        transformOrigin = TransformOrigin(0f, .5f)
        scaleX = scale.value
        scaleY = scale.value
    }
}
