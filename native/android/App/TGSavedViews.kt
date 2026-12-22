// Browse the original Telegram dialogs behind Saved Messages. Ordinary chat history stays untouched.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import org.json.JSONArray

internal fun TGSavedOrigin.title(store: TGStore) = when {
    anonymous -> store.t("Hidden Author")
    notes -> store.t("My Notes")
    else -> name
}

@Composable
internal fun TGSavedBrowser(navigation: TGSavedNavigation, modern: Boolean, modifier: Modifier) {
    val session = navigation.session
    val store = session.store
    val source = navigation.source
    val theme = LocalTGTheme.current
    Column(modifier.background(theme.fill(theme.background))) {
        if (navigation.history) {
            TGSavedHistory(session, source?.id, modern) { me, id ->
                if (session.current() && store.conversation.state.value.peer == me) {
                    navigation.messages()
                    navigation.scope.launch { if (session.current()) store.conversation.jump(id) }
                }
            }
        } else {
            Row(Modifier.fillMaxWidth().clickable(role = Role.Button) { navigation.browse(null) }
                .padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Default.Search, null, tint = theme.secondary)
                Spacer(Modifier.width(10.dp))
                Text(store.t("Search Saved Messages"), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush),
                    maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
            }
            SavedOrigins(navigation, modern)
        }
    }
}

/** A stable key keeps the visible row in place as pages arrive or a pin moves. */
@Composable
private fun <T> SavedRows(
    feed: TGSavedFeed<T>, list: LazyListState, identify: (T) -> Long, row: @Composable (T, TGSavedPage<T>) -> Unit,
) {
    val store = feed.session.store
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val page = feed.page
    val error = feed.error
    val covered = LocalTGChatCovered.current
    LazyColumn(Modifier.fillMaxSize(), state = list, contentPadding = PaddingValues(bottom = 16.dp)) {
        if (page != null) items(page.items, key = identify) { item -> row(item, page) }
        if (error != null) item("error") {
            Column(Modifier.fillMaxWidth().padding(12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                Text(error, style = theme.small(0.9f, theme.muted))
                TGButton(store.t("Reintentar"), { scope.launch { feed.retry() } })
            }
        // Do not anchor the first visible item to the spinner when results arrive on a short screen.
        } else if (page == null || page.next.isNotBlank()) item("more/${page?.next}") {
            Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) { TGSpinner(theme.muted) }
            // A cancelled or covered row never keeps a stale cursor alive.
            if (page != null && !covered && !feed.busy) LaunchedEffect(feed, page.next) {
                scope.launch { feed.load(reset = false) }
            }
        } else if (page.items.isEmpty()) item("empty") {
            Box(Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
                Text(store.t("Sin resultados."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SavedOrigins(navigation: TGSavedNavigation, modern: Boolean) {
    val session = navigation.session
    val store = session.store
    val feed = navigation.dialogs
    feed.follow()
    val theme = LocalTGTheme.current
    var actions by remember { mutableStateOf<Long?>(null) }
    var changing by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    SavedRows(feed, navigation.list, TGSavedOrigin::id) { origin, _ ->
        val title = origin.title(store)
        val chat = remember(origin.id, title, origin.notes, origin.anonymous) {
            val known = if (!origin.notes && !origin.anonymous) store.chats.state.value.chat(origin.id) else null
            known ?: TGChat(origin.id, title, isSelf = origin.notes)
        }
        Row(Modifier.fillMaxWidth().background(if (origin.pinned) theme.controlStrong.copy(alpha = 0.07f)
                else androidx.compose.ui.graphics.Color.Transparent)
            .combinedClickable(role = Role.Button, onClick = { navigation.browse(origin) },
                onLongClick = { if (!changing) actions = origin.id }, onLongClickLabel = store.t("More options"))
            .padding(start = 14.dp, top = 7.dp, bottom = 7.dp), verticalAlignment = Alignment.CenterVertically) {
            if (modern) TGModernChatAvatar(store, chat, 48.dp) else TGChatAvatar(store, chat, theme.emDp(2.6f))
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(title, Modifier.weight(1f), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis,
                        style = theme.style(TGTextStyle.BODY, bold = true, color = theme.title, brush = theme.titleBrush))
                    origin.date?.let {
                        Text(TGChatTime.short(it), Modifier.padding(start = 8.dp), style = theme.small(0.76f, theme.muted))
                    }
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(origin.preview, Modifier.weight(1f), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis,
                        style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush))
                    if (origin.pinned) Icon(TGModernIcons.Pin, store.t("Pinned messages"), Modifier.size(16.dp), tint = theme.muted)
                }
            }
            IconButton({ actions = origin.id }, enabled = !changing) {
                Icon(Icons.Default.MoreVert, store.t("More options"), tint = theme.secondary)
            }
        }
    }
    val page = feed.page ?: return
    val item = page.items.firstOrNull { it.id == actions } ?: return
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val dismiss = { actions = null }
    fun perform(request: suspend () -> Boolean) {
        actions = null
        if (changing || !session.current()) return
        changing = true
        scope.launch {
            try { session.change(request) } finally { changing = false }
        }
    }
    val choices = buildList<Pair<String, () -> Unit>> {
        add(store.t(if (item.pinned) "Desfijar" else "Fijar") to {
            perform { session.api.savedPin(session.owner, item.id, !item.pinned) == true }
        })
        if (item.pinned) for (delta in listOf(-1, 1)) {
            val ids = tgSavedOrder(page.items, page.next.isNotEmpty(), item.id, delta) ?: continue
            add(store.t(if (delta < 0) "Move up" else "Move down") to {
                perform { session.api.savedOrder(session.owner, JSONArray(ids)) == true }
            })
        }
    }
    TGToolChoices(store, sheet, modern, item.title(store), choices, dismiss, dismiss)
}

/** The same filtered history is used in each profile. The target is always my Saved Messages peer. */
@Composable
internal fun TGSavedProfileHistory(store: TGStore, peer: Long, modern: Boolean) {
    val navigate = LocalTGGalleryNavigation.current ?: return
    val session = rememberSavedSession(store) ?: return
    Column(Modifier.fillMaxSize()) {
        TGSavedHistory(session, peer, modern) { me, id ->
            if (session.current()) {
                val chat = store.chats.state.value.chat(me) ?: TGChat(me, store.t("Saved Messages"), isSelf = true)
                val target = TGGalleryTarget(me, chat, id)
                navigate(target)
                store.launch { if (session.current()) target.reveal(store, session.revision) }
            }
        }
    }
}

@Composable
private fun TGSavedHistory(session: TGSavedSession, peer: Long?, modern: Boolean, jump: (Long, Long) -> Unit) {
    val store = session.store
    val theme = LocalTGTheme.current
    val focus = LocalFocusManager.current
    var query by remember(session, peer) { mutableStateOf("") }
    var filters by remember(session, peer) { mutableStateOf(emptyList<String>()) }
    var editing by remember(session, peer) { mutableStateOf<TGMessage?>(null) }
    val tags = rememberSavedTags(session, peer)
    val feed = remember(session, peer, query.trim(), filters) { session.history(peer, query.trim(), filters) }
    feed.follow(typing = query.isNotBlank())
    val list = key(feed) { rememberLazyListState() }
    val hint = store.t("Search Saved Messages")
    TGInput(query, { query = it }, Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
        .then(if (modern) Modifier.clip(RoundedCornerShape(18.dp)) else Modifier), hint,
        action = ImeAction.Search, onAction = { focus.clearFocus() },
        trailing = {
            if (query.isNotEmpty()) IconButton({ query = "" }, Modifier.size(32.dp)) {
                Icon(Icons.Default.Close, store.t("Cancelar"), tint = theme.secondary)
            }
        })
    val available = tags.data
    if (available?.premium == true || filters.isNotEmpty()) {
        TGSavedTagFilter(session, available, filters, modern) { filters = it }
    }
    if (tags.error != null) TGButton(store.t("Reintentar"), { tags.retry() })
    SavedRows(feed, list, TGMessage::id) { message, page ->
        val allowTags = page.premium && !message.service
        val read = { jump(page.me, message.id) }
        Row(Modifier.fillMaxWidth().tgSeparator(theme, "solid", color = theme.line)
            .combinedClickable(role = Role.Button, onClick = read, onClickLabel = store.t("Go to message"),
                onLongClickLabel = store.t("Saved Tags"), onLongClick = if (allowTags) ({ editing = message }) else null)
            .padding(start = 14.dp, top = 10.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            if (message.visual) {
                TGSharedCell(store, page.me, message, modern, Modifier.size(54.dp).clip(RoundedCornerShape(10.dp)))
                Spacer(Modifier.width(10.dp))
            }
            Column(Modifier.weight(1f)) {
                val date = message.date?.let { TGChatTime.short(it) }.orEmpty()
                Text(listOf(date, message.time).filter(String::isNotBlank).distinct().joinToString(" · "),
                    style = theme.small(0.8f, theme.muted), maxLines = 1, overflow = TextOverflow.Ellipsis)
                TGInlineLabel(store, message.body.ifBlank { message.filename ?: message.quote().ifBlank { "…" } },
                    message.emoji, style = theme.style(TGTextStyle.BODY), maxLines = 4, overflow = TextOverflow.Ellipsis)
                if (message.savedTags.isNotEmpty()) Row(Modifier.padding(top = 5.dp).horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                    message.savedTags.forEach { value ->
                        val label = available?.tags?.get(value)?.title.orEmpty()
                        Row(Modifier.clip(RoundedCornerShape(if (modern) 16.dp else 4.dp))
                            .background(theme.controlStrong.copy(alpha = 0.12f))
                            .padding(horizontal = 8.dp, vertical = 3.dp),
                            horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
                            TGReactionEmoji(store, value, theme.style(TGTextStyle.BODY), 20.dp, session.client)
                            if (label.isNotBlank()) Text(label, style = theme.small(0.86f, theme.controlStrong, brush = theme.controlStrongBrush), maxLines = 1)
                        }
                    }
                }
            }
            if (allowTags) IconButton({ editing = message }) {
                Icon(TGModernIcons.Bookmark, store.t("Saved Tags"), tint = theme.controlStrong)
            } else Spacer(Modifier.width(14.dp))
        }
    }
    editing?.let { message ->
        val page = feed.page ?: return@let
        TGSavedTagEditor(store, page.me, message, modern) { editing = null }
    }
}
