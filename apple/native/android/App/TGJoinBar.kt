// 5.0.1: a group or channel opened without being in it shows «Join» where the composer goes, as in Telegram.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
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
        Box(Modifier.fillMaxWidth().background(theme.fill(theme.bar)).padding(horizontal = 16.dp, vertical = 8.dp)) {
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
        TGButton(label, join, Modifier.fillMaxWidth().background(theme.bar).tgTopLine(theme.line)
            .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.6f)),
            primary = true, enabled = !conversation.joining, label = hint)
    }
}
