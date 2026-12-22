package org.tgas.nativeui

import androidx.compose.animation.*
import androidx.compose.animation.core.tween
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.filled.Add
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.background
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshState
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

/** A list sees only the current account's visible stories. Never reuse the tab's hidden-story session. */
private class TGListFeed(store: TGStore) {
    val stories = TGStories(store)
    private var refreshedAt: Long? = null
    private var loading = false

    suspend fun refresh(explicit: Boolean = false) {
        val now = android.os.SystemClock.elapsedRealtime()
        val cooldown = if (explicit || stories.state.value.groups == null) 10_000L else 60_000L
        if (loading || stories.state.value.viewing || refreshedAt?.let { now - it < cooldown } == true) return
        loading = true
        try {
            stories.refresh()
            refreshedAt = now
        } finally {
            loading = false
        }
    }
}

internal class TGListStories(
    val stories: TGStories, val groups: Map<Long, TGStoryGroup>, val list: LazyListState, val modern: Boolean,
    val header: Boolean, val menu: (TGChat) -> Unit, val refresh: () -> Unit,
) {
    var expanded by mutableStateOf(false)
}

internal val LocalTGListStories = compositionLocalOf<TGListStories?> { null }

@Composable
internal fun rememberTGListStories(store: TGStore, chats: TGChatsState, list: LazyListState,
                                   allowed: Boolean, modern: Boolean, open: (TGChat, Boolean) -> Unit,
                                   menu: (TGChat) -> Unit): TGListStories? {
    val account = chats.account ?: return null
    if (!allowed || !chats.loaded || store.state.value.let { it.locked || it.account != account }) return null
    val feed = remember(store, account) { store.tabModel("list_stories") { TGListFeed(store) } }
    val stories = feed.stories
    val scope = rememberCoroutineScope()
    val onMenu by rememberUpdatedState(menu)
    val groups by remember(stories) {
        stories.state.map { it.groups }.distinctUntilChanged()
    }.collectAsState(stories.state.value.groups)
    val byPeer = remember(groups) { groups.orEmpty().filter { !it.hidden && it.stories.isNotEmpty() }.associateBy { it.peer } }
    val header = LocalTGTheme.current.presentation.headerStories
    val result = remember(feed, byPeer, list, header) {
        TGListStories(stories, byPeer, list, modern, header, { onMenu(it) }, { scope.launch { feed.refresh(true) } })
    }
    LaunchedEffect(feed) { feed.refresh() }
    DisposableEffect(stories) {
        onDispose { stories.dismissed(); stories.show(null); stories.answered() }
    }
    TGListStoryOverlays(store, stories, modern, open)
    return result
}

@Composable
private fun TGListStoryOverlays(store: TGStore, stories: TGStories, modern: Boolean, open: (TGChat, Boolean) -> Unit) {
    val state by stories.state.collectAsState()
    if (state.viewing) TGStoryViewer(store, stories, state, modern, open)
    TGStorySheets(store, stories, state, modern) { open(it, false) }
}

/** The existing pull-to-refresh gesture remains responsible for refreshing the chat list. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGListStoryPull(list: LazyListState, pull: PullToRefreshState) {
    val feed = LocalTGListStories.current ?: return
    if (feed.list !== list || !feed.header) return
    val limit = with(LocalDensity.current) { 24.dp.roundToPx() }
    LaunchedEffect(feed, pull, limit) {
        snapshotFlow {
            when {
                list.firstVisibleItemIndex > 0 || list.firstVisibleItemScrollOffset > limit -> false
                pull.distanceFraction >= 0.6f -> true
                else -> null
            }
        }.collect { if (it != null) feed.expanded = it }
    }
}

@Composable
private fun TGStoryBadge(feed: TGListStories, store: TGStore, group: TGStoryGroup, side: Int) {
    Box {
        TGStoryRing(group.unread, feed.modern) {
            val chat = feed.stories.avatar(group)
            if (feed.modern) TGModernChatAvatar(store, chat, side.dp) else TGChatAvatar(store, chat, side.dp)
        }
        if (group.live) TGStoryLiveLabel(store, Modifier.align(if (side < 36) Alignment.TopEnd else Alignment.BottomCenter)
            .widthIn(max = side.dp), compact = side < 36)
    }
}

@Composable
internal fun TGCompactStoryFaces(store: TGStore) {
    val feed = LocalTGListStories.current ?: return
    if (!feed.header || feed.expanded || feed.groups.isEmpty()) return
    val count = if (LocalConfiguration.current.screenWidthDp < 360 || LocalDensity.current.fontScale > 1.3f) 1 else 2
    val first = remember(feed, count) { feed.groups.values.take(count) }
    Row(Modifier.clickable(role = Role.Button, onClickLabel = store.t("Stories")) { feed.expanded = true }
        .padding(end = 6.dp, top = 3.dp, bottom = 3.dp), horizontalArrangement = Arrangement.spacedBy((-9).dp)) {
        for (group in first.asReversed()) TGStoryBadge(feed, store, group, 23)
    }
}

@Composable
internal fun TGExpandedStoryFaces(store: TGStore) {
    val feed = LocalTGListStories.current ?: return
    if (!feed.header) return
    val theme = LocalTGTheme.current
    val duration = if (theme.reduceMotion) 0 else 210
    val visible = remember(feed) { feed.groups.values.filterNot { it.own } }
    val own = remember(feed) { feed.groups.values.firstOrNull { it.own } }
    val short = LocalConfiguration.current.screenHeightDp < 420
    AnimatedVisibility(feed.expanded, enter = expandVertically(tween(duration), Alignment.Top) + fadeIn(tween(duration)),
        exit = shrinkVertically(tween(duration), Alignment.Top) + fadeOut(tween(duration))) {
        LazyRow(Modifier.fillMaxWidth().then(if (feed.modern) Modifier else Modifier.tgPanel(theme)),
            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp, theme.presentation.storyAlignment.horizontal)) {
            item("create") {
                val label = store.t("My story")
                val side = if (short) 36 else 52
                val me = store.state.value.account
                Column(Modifier.width(if (short) 56.dp else 76.dp).clickable(role = Role.Button,
                    onClickLabel = store.t(if (own == null) "Publish story" else "Show stories")) {
                    feed.expanded = false
                    if (own == null) feed.stories.create() else feed.stories.open(own.peer)
                },
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    Box(Modifier.size((side + 6).dp), contentAlignment = Alignment.Center) {
                        if (own != null) TGStoryBadge(feed, store, own, side)
                        else if (me != null) TGAccountPortrait(store, me, 0, side)
                        Box(Modifier.align(Alignment.BottomEnd).size(27.dp).clickable(role = Role.Button,
                            onClickLabel = store.t("Publish story")) { feed.expanded = false; feed.stories.create() }) {
                            androidx.compose.material3.Icon(androidx.compose.material.icons.Icons.Filled.Add,
                                store.t("Publish story"), tint = theme.background,
                                modifier = Modifier.align(Alignment.BottomEnd).size(20.dp)
                                    .background(theme.controlStrong, androidx.compose.foundation.shape.CircleShape))
                        }
                    }
                    if (!short) Text(label, maxLines = 1, overflow = TextOverflow.Ellipsis, style = theme.style(TGTextStyle.CAPTION))
                }
            }
            items(visible, key = { it.peer }) { group ->
                Column(Modifier.width(if (short) 56.dp else 76.dp).clickable(role = Role.Button) { feed.expanded = false; feed.stories.open(group.peer) },
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    TGStoryBadge(feed, store, group, if (short) 36 else 52)
                    if (!short) Text(feed.stories.name(group), maxLines = 1, overflow = TextOverflow.Ellipsis,
                        style = theme.style(TGTextStyle.CAPTION, color = if (group.unread) theme.strong else theme.secondary))
                }
            }
        }
    }
}

/** Draw outside the normal avatar bounds, preserving its size, the online dot and the row's hit area. */
@Composable
internal fun TGListStoryAvatar(store: TGStore, chat: TGChat, content: @Composable () -> Unit) {
    val feed = LocalTGListStories.current
    val group = feed?.groups?.get(chat.id)
    if (group == null) {
        content()
        return
    }
    val theme = LocalTGTheme.current
    val color = if (group.unread) theme.controlStrong else theme.muted.copy(alpha = 0.6f)
    Box(Modifier.drawBehind {
        val width = if (group.unread) 2.dp.toPx() else 1.dp.toPx()
        drawCircle(color, size.minDimension / 2f + 2.dp.toPx(), style = Stroke(width))
    }.combinedClickable(role = Role.Button, onClickLabel = store.t("Stories"),
        onLongClickLabel = store.t("More options"), onLongClick = { feed.menu(chat) }, onClick = { feed.stories.open(chat.id) })) {
        content()
        if (group.live) TGStoryLiveLabel(store, Modifier.align(Alignment.TopEnd), compact = true)
    }
}
