// 5.0.1: a group or channel opened without being in it shows «Join» where the composer goes, as in Telegram.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Lock
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
internal fun TGJoinBar(store: TGStore, conversation: TGConversationState, modern: Boolean) {
    val theme = LocalTGTheme.current
    val label = store.t("Unirse")
    val hint = store.t("Unirse al grupo o canal")
    val join = { store.conversation.join() }
    if (modern) {
        Box(Modifier.fillMaxWidth().tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 16.dp, vertical = 8.dp)) {
            TGModernMaterial {
                Button(join, Modifier.fillMaxWidth().heightIn(min = 48.dp)
                    .semantics { onClick(label = hint) { join(); true } },
                    enabled = !conversation.joining,
                    colors = ButtonDefaults.buttonColors(containerColor = theme.strong, contentColor = theme.background,
                        disabledContainerColor = theme.strong.copy(alpha = 0.6f), disabledContentColor = theme.background)) {
                    if (conversation.joining) CircularProgressIndicator(Modifier.size(20.dp), color = theme.background,
                        strokeWidth = 2.dp)
                    else Text(label, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.background))
                }
            }
        }
    } else {
        TGButton(label, join, Modifier.fillMaxWidth().tgPanel(theme).tgTopLine(theme.line)
            .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.6f)),
            primary = true, enabled = !conversation.joining, label = hint)
    }
}

/**
 * 5.1: in place of the composer where one cannot write (the core's `can_send`, iOS TGReadOnlyBar): a channel one only
 * reads offers «Silenciar» / «Activar sonido», as Telegram does; anywhere else it says why. A composer was there and
 * every message sent from it failed.
 */
@Composable
internal fun TGReadOnlyBar(store: TGStore, chat: TGChat, reason: String, modern: Boolean) {
    val theme = LocalTGTheme.current
    if (chat.kind == "channel") {
        val title = store.t(if (chat.muted) "Activar sonido" else "Silenciar")
        val toggle = { store.launch { store.chats.mute(chat, !chat.muted) }; Unit }
        if (modern) {
            Row(Modifier.fillMaxWidth().tgPanel(theme, theme.fill(theme.bar))
                .clickable(role = Role.Button, onClick = toggle).heightIn(min = 52.dp).padding(horizontal = 16.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                Icon(if (chat.muted) TGModernIcons.Sound else TGModernIcons.Muted, null, tint = theme.strong, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(8.dp))
                Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = tgReadableLines())
            }
        } else {
            TGButton(title, toggle, Modifier.fillMaxWidth().tgPanel(theme).tgTopLine(theme.line)
                .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.6f)))
        }
        return
    }
    val text = store.t(reason.ifEmpty { "You cannot send messages to this chat." })
    if (modern) {
        Row(Modifier.fillMaxWidth().tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 16.dp, vertical = 14.dp),
            horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Filled.Lock, null, tint = theme.secondary, modifier = Modifier.size(16.dp))
            Spacer(Modifier.width(8.dp))
            Text(text, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush), textAlign = TextAlign.Center)
        }
    } else {
        Text(text, style = theme.small(0.9f, theme.muted), textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().tgPanel(theme).tgTopLine(theme.line)
                .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.8f)))
    }
}
