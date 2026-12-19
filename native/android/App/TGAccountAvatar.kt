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
    // 5.1: only this account (null while locked): the whole state redrew the tab bar's photo on every toast or busy change.
    val shown by store.rememberShell { now -> if (now.locked) null else now.accounts.firstOrNull { it.key == now.account } }
    // The tab itself announces Settings. The initials are purely decorative.
    Box(Modifier.size(size).clip(CircleShape).clearAndSetSemantics {}) {
        val account = shown ?: return@Box
        val peer = account.userId
        val url = peer?.let { store.client.resource("/avatar", mapOf("peer" to it.toString(), "account_key" to account.key)) }
        // Replace the remembered bitmap immediately, even while the next account's image is loading.
        key(account.key, url) {
            // 5.1: the tab bar leaves with every screen pushed and comes back with it, so the photo was fetched again
            // each time and showed the initials meanwhile. The last one is shown at once, then refreshed (a new photo).
            val photo by produceState<ImageBitmap?>(url?.let { mediaCache.get(it) }) {
                if (url != null) fetchImage(url)?.let { fresh -> mediaCache.keep(url, fresh); value = fresh }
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
