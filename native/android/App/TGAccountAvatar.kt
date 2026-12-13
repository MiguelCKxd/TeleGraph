// Modern Settings tab. The account label is the profile name, even when the chooser has a local alias.
package org.tgas.nativeui

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.produceState
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.unit.Dp

@Composable
fun TGAccountAvatar(store: TGStore, size: Dp) {
    val state by store.state.collectAsState()
    val account = state.accounts.firstOrNull { it.key == state.account }
    // The tab itself announces Settings. The initials are purely decorative.
    Box(Modifier.size(size).clip(CircleShape).clearAndSetSemantics {}) {
        if (state.locked || account == null) return@Box
        val peer = account.userId
        val url = peer?.let { store.client.resource("/avatar", mapOf("peer" to it.toString(), "account_key" to account.key)) }
        // Replace the remembered bitmap immediately, even while the next account's image is loading.
        key(account.key, url) {
            val photo by produceState<ImageBitmap?>(null) {
                if (url != null) value = fetchImage(url)
            }
            val image = photo
            if (image != null) {
                Image(image, null, modifier = Modifier.size(size), contentScale = ContentScale.Crop)
            } else {
                val label = account.label.trim()
                val name = if (label.isEmpty() || label == peer?.toString() || label.startsWith("+") && label.none { it.isLetter() })
                    account.alias else label
                // Leave isSelf false so Modern draws the initials instead of the Saved Messages bookmark.
                TGModernChatAvatar(store, TGChat(id = peer ?: 0L, name = name), size)
            }
        }
    }
}
