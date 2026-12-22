// 4.0 phase 3j: a bot's buttons under its messages (app.js keyboardNode and pressButton), a channel post's
// «💬 Comments» (openComments) and the question before clearing, leaving or deleting a chat (leaveItems),
// in «Clásico» and «Moderno». TGConversation.kt and TGChats.kt do the work.
package org.tgas.nativeui

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

/** Where a post's «Comments» and a bot's profile answer lead: the screen showing the chat gives them. */
internal class TGChatRoutes(val comments: (TGMessage) -> Unit, val profile: (TGChat) -> Unit)

internal val LocalTGChatRoutes = staticCompositionLocalOf<TGChatRoutes?> { null }

// ---- a bot's buttons

/** `.keyboard`: a bot's buttons under its message, row by row; the ones this app cannot do stay greyed. */
@Composable
internal fun TGBotKeyboard(store: TGStore, message: TGMessage, modern: Boolean, ink: Color?) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val clipboard = LocalClipboardManager.current
    val openLink = rememberLinkOpener()
    val miniApps = LocalTGMiniApps.current
    val routes = LocalTGChatRoutes.current
    var busy by remember(message.id) { mutableStateOf(false) }
    val press: (TGBotKey) -> Unit = press@{ key ->
        if (busy || store.conversation.state.value.selection != null) return@press
        if (key.kind == "webview" || key.kind == "simplewebview") {
            val chat = store.conversation.state.value
            if (key.supported && miniApps != null && chat.account == miniApps.account && chat.peer != null) {
                miniApps.ask(TGMiniRequest(message.sender.ifBlank { key.text }, chat.peer, message = message.id, key = key))
            }
            return@press
        }
        busy = true
        scope.launch {
            val answer = try { store.conversation.pressButton(message, key) } finally { busy = false }
            answer ?: return@launch
            answer.notice?.let { notice ->
                if (answer.alert) store.conversation.showTool(TGMessageTool.Result(message.sender.ifEmpty { key.text }, store.t(notice)))
                else store.showToast(store.t(notice))
            }
            answer.copy?.let {
                clipboard.setText(AnnotatedString(it))
                store.showToast(store.t("Copiado."))
            }
            answer.url?.let(openLink)
            answer.profile?.let { routes?.profile?.invoke(TGChat(id = it, name = "")) }
        }
    }
    Column(Modifier.fillMaxWidth().padding(top = if (modern) 4.dp else theme.emDp(0.2f)),
        verticalArrangement = Arrangement.spacedBy(if (modern) 4.dp else theme.emDp(0.2f))) {
        message.keyboard.forEach { row ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(if (modern) 4.dp else theme.emDp(0.2f))) {
                row.forEach { key ->
                    val enabled = key.supported && !busy
                    if (modern) {
                        val tint = ink ?: theme.strong
                        Text(key.text, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = tint),
                            textAlign = TextAlign.Center, maxLines = 2, overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f).alpha(if (key.supported) 1f else 0.45f).clip(RoundedCornerShape(8.dp))
                                .background(tint.copy(alpha = 0.12f))
                                .clickable(enabled = enabled, role = Role.Button) { press(key) }
                                .heightIn(min = 36.dp).padding(horizontal = 8.dp, vertical = 8.dp))
                    } else {
                        TGButton(key.text, { press(key) }, Modifier.weight(1f), enabled = enabled)
                    }
                }
            }
        }
    }
}

// ---- a channel post's comments

/** «💬 3 Comments» or «💬 Leave a comment» under a channel post (app.js: the comments-button). */
@Composable
internal fun TGCommentsButton(store: TGStore, message: TGMessage, modern: Boolean, ink: Color? = null) {
    val theme = LocalTGTheme.current
    val routes = LocalTGChatRoutes.current ?: return
    val count = message.comments ?: return
    val label = if (count > 0) "$count " + store.t("Comments") else store.t("Leave a comment")
    val go = { if (store.conversation.state.value.selection == null) routes.comments(message) }
    if (modern) {
        Row(Modifier.clip(RoundedCornerShape(8.dp)).clickable(role = Role.Button, onClick = go).padding(vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Icon(TGModernIcons.Chat, null, tint = ink ?: theme.strong, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(6.dp))
            Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = ink ?: theme.strong))
        }
    } else {
        Text("💬 $label", style = theme.small(0.9f, ink ?: theme.control),
            modifier = Modifier.clickable(role = Role.Button, onClick = go).padding(vertical = theme.emDp(0.2f)))
    }
}

// ---- clear, leave or delete a chat

/** What a chat's menu asked for: «Clear history» ([clear]), or «Leave» / «Delete chat». */
internal data class TGEnding(val chat: TGChat, val clear: Boolean)

/** The menu's choices that end a chat (app.js leaveItems): «Clear history», then leaving, deleting or closing it. */
internal fun TGStore.endings(chat: TGChat): List<Pair<String, TGEnding>> =
    listOf("Clear history" to TGEnding(chat, true), chats.leaveLabel(chat) to TGEnding(chat, false))

/**
 * «Clear history?» or «Leave: name?» / «Delete chat: name?», then it happens in [scope] (the screen's: this
 * question goes first); [done] follows when it went through (the chat's screen closes after leaving).
 */
@Composable
internal fun TGEndingQuestion(store: TGStore, ending: TGEnding, modern: Boolean, scope: CoroutineScope, onDismiss: () -> Unit,
                              done: (TGEnding) -> Unit = {}) {
    val theme = LocalTGTheme.current
    val label = store.t(if (ending.clear) "Clear history" else store.chats.leaveLabel(ending.chat))
    val title = if (ending.clear) "$label?" else "$label: ${ending.chat.name}?"
    val act = {
        scope.launch {
            val ok = if (ending.clear) store.chats.clearHistory(ending.chat) else store.chats.leave(ending.chat)
            if (ok) {
                store.play(TGHaptic.SUCCESS)
                done(ending)
            }
        }
        Unit
    }
    if (!modern) {
        TGChoices(title, onDismiss, listOf(TGChoice(label, danger = true, action = act), TGChoice(store.t("Cancelar")) {}))
    } else TGModernMaterial {
        AlertDialog(onDismissRequest = onDismiss, containerColor = theme.fill(theme.panel),
            title = { Text(title, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.title, brush = theme.titleBrush)) },
            confirmButton = { TextButton({ onDismiss(); act() }) { Text(label, color = theme.danger) } },
            dismissButton = { TextButton(onDismiss) { Text(store.t("Cancelar"), color = theme.muted) } })
    }
}

// MARK: «Reenviado de X»

/**
 * 5.1.1: a forwarded message's header opens where it came from ([TGConversation.openForwardOrigin]), as in Telegram;
 * TalkBack says it opens the original message. A long press still opens the message's menu.
 */
@OptIn(ExperimentalFoundationApi::class)
internal fun Modifier.tgForwardHeader(store: TGStore, open: (() -> Unit)?, menu: (() -> Unit)?): Modifier =
    if (open == null) this else combinedClickable(role = Role.Button, onClickLabel = store.t("Open the original message"),
        onClick = open, onLongClick = menu)
