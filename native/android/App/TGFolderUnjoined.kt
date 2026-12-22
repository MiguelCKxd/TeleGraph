// 4.3 (punto 18): a shared folder (a chat folder link) also lists, at its foot, the groups and channels of the
// folder you are not in, with «Join», as Telegram does. Core.api_folder_unjoined answers them.
package org.tgas.nativeui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException

/** The chats of the open shared folder that you have not joined; loaded when the folder tab changes. */
internal class TGFolderUnjoinedModel {
    var peers by mutableStateOf(emptyList<TGFolderPeer>())
        private set
    var joining by mutableStateOf(emptySet<Long>())
        private set
    private var folder: Long? = null

    suspend fun load(store: TGStore, chats: TGChatsState) {
        val shared = chats.folders.firstOrNull { it.id == chats.folder && it.shared }
        folder = shared?.id
        val account = store.state.value.account
        if (shared == null || account == null) { peers = emptyList(); return }
        val value = try {
            store.client.api.folderUnjoined(folder = shared.id, account = account)
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            null
        }
        // The tab or the account changed while Telegram answered.
        if (folder != shared.id || store.state.value.account != account) return
        // 5.1: the rows are keyed by chat id; a chat listed twice closed the app.
        peers = TGFolderPeer.list(value).distinctBy { it.id }
    }

    suspend fun join(peer: TGFolderPeer, store: TGStore) {
        // 5.1: two quick taps on «Join» (before the spinner replaced it) asked Telegram twice.
        if (peer.id in joining) return
        joining = joining + peer.id
        try {
            store.client.api.join(peer = peer.id)
            peers = peers.filter { it.id != peer.id }
            store.chats.refresh()
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
        } finally {
            joining = joining - peer.id
        }
    }
}

/** Loads the model whenever the folder tab (or the account) changes. */
@Composable
internal fun rememberFolderUnjoined(store: TGStore, chats: TGChatsState, archive: Boolean): TGFolderUnjoinedModel {
    val account = store.state.collectAsState().value.account
    // A neighbouring shared folder may still be loading. Never offer to join a peer
    // from the previous page or let an old request update the next account.
    val model = remember(account, chats.folder) { TGFolderUnjoinedModel() }
    val shared = chats.folders.firstOrNull { it.id == chats.folder }?.shared == true
    LaunchedEffect(archive, chats.folder, shared, account, chats.unreadOnly) {
        if (!archive && !chats.unreadOnly) model.load(store, chats)
    }
    return model
}

/** The section under the folder's own chats; nothing when the folder is not shared or you are in all its chats. */
internal fun LazyListScope.tgFolderUnjoined(
    store: TGStore,
    chats: TGChatsState,
    model: TGFolderUnjoinedModel,
    modern: Boolean,
    join: (TGFolderPeer) -> Unit,
    open: (TGFolderPeer) -> Unit,
) {
    if (model.peers.isEmpty() || chats.folders.none { it.id == chats.folder && it.shared }) return
    item("unjoined-title", contentType = "unjoined-title") {
        val theme = LocalTGTheme.current
        Text(store.t("Chats you haven't joined"),
            style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = theme.muted),
            modifier = Modifier.fillMaxWidth().padding(start = if (modern) 16.dp else 10.dp, top = 14.dp, bottom = 6.dp))
    }
    items(model.peers, key = { "unjoined-${it.id}" }, contentType = { "unjoined" }) { peer ->
        val theme = LocalTGTheme.current
        Row(
            Modifier.fillMaxWidth().clickable(role = Role.Button) { open(peer) }
                .padding(horizontal = if (modern) 16.dp else 10.dp, vertical = if (modern) 8.dp else 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (modern) TGModernChatAvatar(store, peer.chat, 46.dp) else TGChatAvatar(store, peer.chat, 38.dp)
            Column(Modifier.weight(1f)) {
                Text(peer.name, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.text, brush = theme.textBrush),
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(store.t(if (peer.kind == "channel") "Channel" else "Group"),
                    style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted), maxLines = 1)
            }
            if (peer.id in model.joining) {
                CircularProgressIndicator(Modifier.size(22.dp), color = theme.strong, strokeWidth = 2.dp)
            } else {
                val label = store.t("Unirse")
                // Moderno's pill; Clásico keeps its square terminal frame, like the folder tabs.
                val shape = RoundedCornerShape(if (modern) 50 else 0)
                Text(label,
                    style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = if (modern) theme.background else theme.strong),
                    modifier = Modifier
                        .semantics { contentDescription = "$label ${peer.name}" }
                        .then(if (modern) Modifier.background(theme.strong, shape) else Modifier.border(BorderStroke(1.dp, theme.strong), shape))
                        .clickable(role = Role.Button) { join(peer) }
                        .padding(horizontal = 14.dp, vertical = 6.dp))
            }
        }
    }
}
