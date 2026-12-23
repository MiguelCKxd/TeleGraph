// 4.0 phase 2b: the open chat on Android. The pieces both designs share (opening and closing the
// conversation, earlier pages, swipe to reply, what a message allows) and «Clásico»'s screen, drawn
// as app.js's chatView: «< Name» bar, the web's messages (`.msg`: who and time, «» forwarded», the
// reply quote, the text, reactions, «edited ✓✓»), the message's sheet and the composer «+ … >».
// «Moderno» draws its own screen with the same pieces (TGModernChatView.kt).
package org.tgas.nativeui

import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.onClick
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.core.animate
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.absoluteOffset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.runtime.key
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.MutableState
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.DisposableEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.text
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.Job
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

// ---- shared by both designs

/** Whether this chat screen is the newest on the stack: only that one holds the conversation. */
internal val LocalTGChatActive = compositionLocalOf { true }

/** 5.1.1: whether another screen (a profile, the shared media) has opened over this one and covers it. */
internal val LocalTGChatCovered = compositionLocalOf { false }

/**
 * The conversation of [peer] while this screen shows it: opened here, closed when the screen goes
 * (its text stays as the draft). A chat opened over another one (from a profile, a group in common)
 * takes the conversation; the one under it keeps what it showed and opens again when that one has gone.
 * Null until the conversation is this chat's.
 */
@Composable
internal fun rememberConversation(store: TGStore, peer: Long, topic: TGForumTopic? = null,
                                  retainPreview: Boolean = false): TGConversationState? {
    val state by store.conversation.state.collectAsState()
    val active = LocalTGChatActive.current
    val thread = topic?.id
    // Only the active layer may record its mode. A nested chat uses the same store and
    // consumes previewNext, even though Back must restore this layer without reading.
    val previewOwner = remember(store, peer, thread) { mutableStateOf<String?>(null) }
    val mine = state.takeIf { it.peer == peer && it.topic?.id == thread && it.discussion == null }
    if (retainPreview && active && mine != null) SideEffect {
        previewOwner.value = mine.account.takeIf { mine.preview }
    }
    LaunchedEffect(peer, thread, state.peer, state.topic?.id, state.discussion != null, active) {
        // A group the core answered «forum» for: its screen shows its topics instead (phase 3e).
        if (topic == null && peer in store.forums.state.value.known) return@LaunchedEffect
        if (active && mine == null) {
            val shell = store.state.value
            if (retainPreview && thread == null && !shell.locked && shell.account != null && previewOwner.value == shell.account)
                store.conversation.previewNext = peer
            store.conversation.open(peer, topic)
        }
    }
    DisposableEffect(peer, thread) {
        onDispose {
            val now = store.conversation.state.value
            if (now.peer == peer && now.topic?.id == thread && now.discussion == null) store.conversation.close()
        }
    }
    val shown = remember(LocalTGAvatarOwner.current, peer, thread) { mutableStateOf<TGConversationState?>(null) }
    return tgResumed(mine, shown, active)
}

/** 5.1: what a chat screen shows. Opening the chat again (coming back to it from a chat opened over it) starts
 *  empty and loading, and the screen flashed «Cargando...» over its messages: until the conversation has some
 *  again, the screen keeps the ones it last showed (without the sheet, selection or article that were open). */
@Composable
private fun tgResumed(mine: TGConversationState?, shown: MutableState<TGConversationState?>, active: Boolean): TGConversationState? {
    // An empty cache response may precede the live page. Retain the prior
    // drawing only in this account and visit, never after a confirmed empty page.
    val owner = LocalTGAvatarOwner.current ?: return null
    if (mine != null && mine.account != owner) return null
    val kept = shown.value?.takeIf { it.account == owner }
    val awaiting = mine != null && !mine.historyConfirmed && !mine.openFailed &&
        mine.topic == null && mine.discussion == null && !mine.detached && mine.messages.isEmpty() && mine.pending.isEmpty()
    val blank = mine == null || (mine.loading && mine.messages.isEmpty()) ||
        (awaiting && kept != null && kept.messages.isNotEmpty())
    SideEffect { if (mine != null && !blank) shown.value = mine }
    if (!blank) return mine
    val resumed = remember(kept, mine) {
        // Keep fresh draft, pending writes, permissions and composer even during a cache miss.
        if (mine != null && kept != null && awaiting) mine.copy(messages = kept.messages,
            loading = false, reachedStart = kept.reachedStart, unreadPlaced = kept.unreadPlaced)
        else kept?.copy(tool = null, reading = null, selection = null)
    }
    return (if (active) resumed else kept) ?: mine
}

/** Phase 3j: the same for the comments of the channel [source]'s [post] (its discussion group's messages). */
@Composable
internal fun rememberComments(store: TGStore, source: Long, post: Long, channel: String): TGConversationState? {
    val state by store.conversation.state.collectAsState()
    val active = LocalTGChatActive.current
    fun TGConversationState.ours() = discussion?.source == source && discussion.post == post
    LaunchedEffect(source, post, state.discussion, active) {
        if (active && !state.ours()) store.conversation.openComments(source, post, channel)
    }
    DisposableEffect(source, post) {
        onDispose { if (store.conversation.state.value.ours()) store.conversation.close() }
    }
    val mine = state.takeIf { it.ours() }
    val shown = remember(LocalTGAvatarOwner.current, source, post) { mutableStateOf<TGConversationState?>(null) }
    return tgResumed(mine, shown, active)
}

/** One line of the conversation, newest first (the list is drawn upside down, from the composer up). */
internal sealed interface TGChatLine {
    data class Message(val message: TGMessage) : TGChatLine
    data class Pending(val pending: TGPending) : TGChatLine
}

/** A snapshot of the two immutable buffers. Compose can read keys without allocating rows for the
 * entire history on each redraw. Keep pending rows and messages in separate reuse pools. */
internal class TGChatLines(
    private val messages: List<TGMessage>, private val pending: List<TGPending>,
    /** 5.1: the album rows already made, by their first message, shared by the lines of one chat (see [get]). */
    private val albums: MutableMap<Long, TGMessage> = HashMap(),
) {
    /** 4.3: the messages that get a row, in order. An album is one row, its first message's, as Telegram draws it. */
    private val shown: IntArray = run {
        val rows = IntArray(messages.size)
        var count = 0
        for (index in messages.indices) {
            val album = messages[index].album
            if (index > 0 && album != null && messages[index - 1].album == album) continue
            rows[count++] = index
        }
        rows.copyOf(count)
    }
    val size = shown.size + pending.size
    fun isPending(index: Int) = index < pending.size
    private fun messageAt(index: Int) = shown[size - 1 - index]
    /** How many messages the album starting at [start] has (1 for an ordinary message). */
    private fun run(start: Int): Int {
        val album = messages[start].album ?: return 1
        var end = start + 1
        while (end < messages.size && messages[end].album == album) end++
        return end - start
    }
    /** 4.2: the kind of row (LazyColumn's contentType), so a text bubble is reused for a text bubble and a photo
     *  for a photo instead of rebuilding a row of another shape as it scrolls in. */
    fun type(index: Int): String = if (isPending(index)) "pending" else messageAt(index).let { at ->
        if (run(at) > 1) "album" else messages[at].let { if (it.service) "service" else it.kind ?: "text" }
    }
    fun key(index: Int) = if (isPending(index)) "p" + pending[pending.lastIndex - index].key
        else "m" + messages[messageAt(index)].id
    operator fun get(index: Int): TGChatLine {
        if (isPending(index)) return TGChatLine.Pending(pending[pending.lastIndex - index])
        val at = messageAt(index)
        val count = run(at)
        val message = messages[at]
        if (count == 1) return TGChatLine.Message(message)
        // 5.1: an album's row was a new copy on every call, so its bubble was composed again on any change of the
        // chat. The same photos (the very same objects) give back the same row.
        val made = albums[message.id]
        val same = made != null && made.albumItems.size == count && (0 until count).all { made.albumItems[it] === messages[at + it] }
        return TGChatLine.Message(if (same) made!! else message.copy(albumItems = messages.subList(at, at + count).toList())
            .also { albums[message.id] = it })
    }

    /** The row a message is drawn in: a photo of an album is in its album's row. */
    fun messageIndex(id: Long): Int {
        var index = messages.binarySearchBy(id) { it.id }
        if (index < 0) return -1
        while (index > 0 && messages[index].album != null && messages[index - 1].album == messages[index].album) index--
        val position = shown.binarySearch(index)
        return if (position >= 0) size - 1 - position else -1
    }

    /** The id of the row a message is drawn in (its album's first message), to light it after a jump. */
    fun rowMessage(id: Long): Long {
        var index = messages.binarySearchBy(id) { it.id }
        if (index < 0) return id
        while (index > 0 && messages[index].album != null && messages[index - 1].album == messages[index].album) index--
        return messages[index].id
    }
}

@Composable
internal fun rememberChatLines(conversation: TGConversationState?): TGChatLines {
    val albums = remember(conversation?.account, conversation?.peer, conversation?.threadRoot) {
        // Jumping between disjoint history pages must not retain every visited album.
        object : LinkedHashMap<Long, TGMessage>(32, 0.75f, true) {
            override fun removeEldestEntry(eldest: MutableMap.MutableEntry<Long, TGMessage>?) = size > 32
        }
    }
    return remember(conversation?.messages, conversation?.pending, albums) {
        TGChatLines(conversation?.messages.orEmpty(), conversation?.pending.orEmpty(), albums)
    }
}

/** 5.1: the chat a message's bubble is given: the row of the list without what changes with every new message
 *  (unread count, last message, draft, online). The whole row made every bubble on screen compose again. */
@Composable
internal fun rememberBubbleChat(chat: TGChat): TGChat {
    val trimmed = chat.copy(unread = 0, unreadMark = false, preview = "", previewEmoji = emptyList(), out = false, date = null,
        previewId = 0L, previewRevision = "", previewMedia = "", previewThumb = false, previewFormats = emptyList(),
        author = null, mentions = 0, reactions = 0, pollVotes = 0,
        status = "", draft = "", draftEmoji = emptyList(), pinned = false, pinFolder = null, online = false)
    return remember(trimmed) { trimmed }
}

/** 5.1: «Cargando...» only when opening takes a while; most chats open within a few frames, and the word flashed
 *  over the chat's background before the messages came. */
@Composable
internal fun androidx.compose.foundation.layout.BoxScope.TGChatLoading(store: TGStore) {
    var late by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        delay(350)
        late = true
    }
    if (late) TGEmpty(store.t("Cargando..."), busy = true)
}

/** 5.1: the top of the loaded messages: the page before on its way, or «Retry» when it failed. It spun for ever. */
@Composable
internal fun TGOlderEdge(store: TGStore, conversation: TGConversationState) {
    if (conversation.olderFailed > 0 && !conversation.loadingOlder) {
        TGHistoryEdge(store.t("Retry"), busy = false) { store.launch { store.conversation.older() } }
    } else TGHistoryEdge(store.t("Loading earlier messages…"), busy = true)
}

/** Ask once when crossing the threshold, and again if a new page still doesn't fill the screen.
 * An arriving message must not cancel an in-flight request and leave loadingOlder set. */
@Composable
internal fun TGLoadOlder(store: TGStore, list: LazyListState, count: Int) {
    val total by rememberUpdatedState(count)
    val active by rememberUpdatedState(LocalTGChatActive.current)
    LaunchedEffect(store, list) {
        snapshotFlow {
            val last = list.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: -1
            if (active && last >= 0 && last >= total - 6) total else 0
        }.collect { if (it > 0 && store.conversation.state.value.olderFailed == 0) store.conversation.older() }
    }
}

/** The reverse list reaches its newest loaded message at index zero. Wait
 * for jumps and flings to settle. Re-arm on the next page, a new jump or a
 * bounded retry, never on an unrelated message, edit, or composer change. */
@Composable
internal fun TGLoadNewer(store: TGStore, list: LazyListState, conversation: TGConversationState) {
    val after = conversation.newerAfter ?: return
    if (!conversation.detached || conversation.topic != null || conversation.discussion != null ||
        conversation.preview || conversation.loading || !LocalTGChatActive.current) return
    val failures = conversation.newerFailed
    val revision = conversation.focusRevision
    LaunchedEffect(store, list, conversation.account, conversation.peer, revision, after, failures) {
        fun near() = !list.isScrollInProgress && list.layoutInfo.visibleItemsInfo.isNotEmpty() &&
            list.firstVisibleItemIndex <= 1
        var left = false
        snapshotFlow { near() }.collect { atEdge ->
            if (!atEdge) left = true
            else if (failures < 3 || left) {
                left = false
                delay(when (failures) { 1 -> 1000L; 2 -> 2000L; else -> 180L })
                val latest = store.conversation.state.value
                if (near() && latest.newerAfter == after && latest.focusRevision == revision &&
                    latest.account == conversation.account && latest.peer == conversation.peer) {
                    store.conversation.newer()
                }
            }
        }
    }
}

/** Reverse layout already opens at zero. Don't start a second animation on delivery or interrupt
 * a finger, a fling or a jump. At the end, pin the next layout before it tracks the previous key. */
@Composable
internal fun TGFollowNewest(list: LazyListState, newest: String, revision: Int): Boolean {
    val previous = remember(list, revision) { arrayOf(newest) }
    val old = remember(list, revision, newest) { previous[0] }
    SideEffect { previous[0] = newest }
    val reduced = LocalTGTheme.current.reduceMotion
    LaunchedEffect(list, revision, newest) {
        // Row zero may be a very tall article. Only follow while actually at
        // the end, never interrupt someone reading it or the previous message.
        if (old != newest && !list.isScrollInProgress && list.firstVisibleItemIndex == 0 &&
            list.firstVisibleItemScrollOffset == 0) list.requestScrollToItem(0)
    }
    // A pending message is already visible. Crossed network events must not fade it in twice.
    return !reduced && old != newest && !old.startsWith("p")
}

/** A jump waits for a measured viewport instead of a fixed delay. A new request or a drag can
 * cancel it, including the highlight, without the previous jump taking over again. */
@Composable
internal fun rememberLitMessage(list: LazyListState, conversation: TGConversationState?, lines: TGChatLines): Long? {
    var lit by remember(list) { mutableStateOf<Long?>(null) }
    val rows by rememberUpdatedState(lines)
    val revision = conversation?.focusRevision ?: 0
    val reduced = LocalTGTheme.current.reduceMotion
    LaunchedEffect(list, conversation?.peer, revision) {
        lit = null
        if (revision == 0) return@LaunchedEffect
        val id = conversation?.focus
        if (id == null) {
            list.requestScrollToItem(0)
            return@LaunchedEffect
        }
        val height = snapshotFlow { list.layoutInfo.viewportSize.height }.first { it > 0 }
        val index = rows.messageIndex(id)
        if (index < 0) return@LaunchedEffect
        if (reduced) list.scrollToItem(index, -(height * 2 / 5))
        else list.animateScrollToItem(index, -(height * 2 / 5))
        lit = rows.rowMessage(id)
        delay(1500)
        lit = null
    }
    return lit
}

/** 5.1: when a row was written (a pending one's, when it was sent from here), in seconds since 1970. */
private fun TGChatLines.writtenAt(index: Int): Long? = when (val line = this[index]) {
    is TGChatLine.Message -> line.message.date
    is TGChatLine.Pending -> line.pending.created
}

/** 5.1: the day of a moment in the phone's time zone. */
internal fun tgLocalDay(seconds: Long): Long {
    val ms = seconds * 1000
    return (ms + java.util.TimeZone.getDefault().getOffset(ms)).floorDiv(86_400_000L)
}

/** 5.1: when a row is the first of its day, that moment: «Hoy», «Ayer» or the date goes above it (Telegram, the
 *  web and iOS). The oldest row loaded only once the chat's beginning is, so a page landing above it does not
 *  take its date away. */
internal fun TGChatLines.dayStart(index: Int, fromStart: Boolean): Long? {
    val at = writtenAt(index) ?: return null
    if (index >= size - 1) return at.takeIf { fromStart }
    val before = writtenAt(index + 1) ?: return null
    return if (tgLocalDay(before) == tgLocalDay(at)) null else at
}

/** 5.1: the day above its first message: «Hoy», «Ayer», «14 de marzo» this year, «14 de marzo de 2025» before
 *  (iOS TGClock.day). The formats are made once per language, not for each row. */
internal class TGDayLabels(private val store: TGStore, language: String) {
    private val locale = tgLocale(language)
    private val thisYear = java.text.SimpleDateFormat(android.text.format.DateFormat.getBestDateTimePattern(locale, "dMMMM"), locale)
    private val otherYear = java.text.SimpleDateFormat(android.text.format.DateFormat.getBestDateTimePattern(locale, "dMMMMy"), locale)

    fun label(seconds: Long): String {
        val now = java.util.Calendar.getInstance()
        val then = java.util.Calendar.getInstance().apply { timeInMillis = seconds * 1000 }
        val sameYear = now.get(java.util.Calendar.YEAR) == then.get(java.util.Calendar.YEAR)
        if (sameYear && now.get(java.util.Calendar.DAY_OF_YEAR) == then.get(java.util.Calendar.DAY_OF_YEAR)) return store.t("Hoy")
        val yesterday = (now.clone() as java.util.Calendar).apply { add(java.util.Calendar.DAY_OF_YEAR, -1) }
        if (yesterday.get(java.util.Calendar.YEAR) == then.get(java.util.Calendar.YEAR) &&
            yesterday.get(java.util.Calendar.DAY_OF_YEAR) == then.get(java.util.Calendar.DAY_OF_YEAR)) return store.t("Ayer")
        return (if (sameYear) thisYear else otherYear).format(then.time)
    }
}

@Composable
internal fun rememberDayLabels(store: TGStore, language: String): TGDayLabels = remember(store, language) { TGDayLabels(store, language) }

/** 5.1: a chat with unread messages opens at the first of them, under «Unread messages», as Telegram does (it opened
 *  at the newest, and the reader had to look for where they stopped). Once per opening; not over a jump asked for
 *  meanwhile, nor once the reader has moved the list: the line still shows where reading stopped. */
@Composable
internal fun TGPlaceUnread(store: TGStore, list: LazyListState, conversation: TGConversationState, lines: TGChatLines) {
    val target = conversation.firstUnread.takeIf { !conversation.unreadPlaced }
    val rows by rememberUpdatedState(lines)
    val found = target != null && lines.messageIndex(target) >= 0
    LaunchedEffect(list, conversation.peer, target, found) {
        if (target == null || !found) return@LaunchedEffect
        val viewport = snapshotFlow { list.layoutInfo.viewportSize.height }.first { it > 0 }
        val now = store.conversation.state.value
        if (now.unreadPlaced || now.firstUnread != target) return@LaunchedEffect
        store.conversation.placedUnread()
        if (now.focusRevision != 0 || list.isScrollInProgress || list.firstVisibleItemIndex != 0 ||
            list.firstVisibleItemScrollOffset != 0) return@LaunchedEffect
        val index = rows.messageIndex(target)
        if (index <= 0) return@LaunchedEffect
        list.scrollToItem(index)
        // Its top (and the line over it) at the top of the list: the messages after it fill the screen below.
        val info = list.layoutInfo
        val size = info.visibleItemsInfo.firstOrNull { it.index == index }?.size ?: return@LaunchedEffect
        val room = viewport - info.beforeContentPadding - info.afterContentPadding
        list.scrollToItem(index, size - room)
    }
}

/** 5.1: «Bajar» once the reader has left the newest messages (a few rows up), as Telegram's arrow, and after going to
 *  an old message. It was only there after going to one. */
@Composable
internal fun rememberShowsDown(list: LazyListState, detached: Boolean): Boolean {
    val away by remember(list) { derivedStateOf {
        list.firstVisibleItemIndex > 0 || list.firstVisibleItemScrollOffset > list.layoutInfo.viewportSize.height / 3
    } }
    return detached || away
}

/** 5.1: back to the newest messages: asked for again after going to an old one, else a short glide (a jump first from
 *  far up, so it does not scroll through the whole history). */
internal suspend fun tgGoDown(store: TGStore, list: LazyListState, reduced: Boolean) {
    if (store.conversation.state.value.detached) {
        store.conversation.latest()
        return
    }
    if (reduced) {
        list.scrollToItem(0)
        return
    }
    if (list.firstVisibleItemIndex > 12) list.scrollToItem(6)
    list.animateScrollToItem(0)
}

/** Opens a link of a message in what the system has for it; nothing when nothing can. */
@Composable
internal fun rememberLinkOpener(): (String) -> Unit {
    val handler = LocalUriHandler.current
    return { link -> runCatching { handler.openUri(link) } }
}

/** A message slides towards its start to be answered (as app.js: 60 dp, a tap when it is enough). */
@Composable
internal fun Modifier.tgSwipeToReply(enabled: Boolean, rtl: Boolean, onReply: () -> Unit): Modifier {
    if (!enabled) return this
    val currentReply by rememberUpdatedState(onReply)
    val haptic = LocalHapticFeedback.current
    val theme = LocalTGTheme.current
    val direction = if (rtl) 1f else -1f
    var shift by remember(rtl, theme.motion, theme.reduceMotion, theme.presentation.swipeScale) { mutableFloatStateOf(0f) }
    // Pointer deltas are physical pixels. Read them only during placement and start a
    // coroutine only on release. A new drag takes over where the return animation was.
    return absoluteOffset { IntOffset((shift * direction).roundToInt(), 0) }
        .pointerInput(rtl, theme.motion, theme.reduceMotion, theme.presentation.swipeScale) {
            val enough = 60.dp.toPx() * theme.presentation.swipeScale
            val limit = maxOf(90.dp.toPx(), enough * 1.15f)
            val flick = 600.dp.toPx()
            coroutineScope {
                var returning: Job? = null
                // 5.1: the finger's speed decides too (a quick flick of half the distance answers, as Telegram), and the
                // bubble goes back from the speed it was released at instead of starting from rest.
                val tracker = androidx.compose.ui.input.pointer.util.VelocityTracker()
                var travel = 0f
                fun release(speed: Float) {
                    if (shift == 0f || theme.reduceMotion) shift = 0f
                    else returning = launch {
                        animate(shift, 0f, initialVelocity = speed, animationSpec = theme.spring()) { value, _ -> shift = value }
                    }
                }
                detectHorizontalDragGestures(
                    onDragStart = {
                        returning?.cancel()
                        tracker.resetTracking()
                        travel = 0f
                    },
                    onDragEnd = {
                        val speed = tracker.calculateVelocity().x * direction
                        if (shift > enough || (shift > enough / 2 && speed > flick)) currentReply()
                        release(speed.coerceIn(-flick * 4, flick * 4))
                    },
                    onDragCancel = { release(0f) },
                ) { change, amount ->
                    travel += amount
                    tracker.addPosition(change.uptimeMillis, Offset(travel, 0f))
                    val next = (shift + amount * direction).coerceIn(0f, limit)
                    if (next > 0f || shift > 0f) change.consume()
                    if (next > enough && shift <= enough) haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                    shift = next
                }
            }
        }
}

/** Who wrote [this]: «Tú» for mine, the sender, or the chat's name in a private chat. */
internal fun TGMessage.who(store: TGStore, chat: TGChat): String =
    if (out) store.t("Tú") else sender.ifEmpty { chat.name }

private val quoteWhitespace = Regex("\\s+")

/** What a reply quote says about [message]: its text on one line, or its media. */
internal fun TGMessage.quote(): String =
    body.replace(quoteWhitespace, " ").ifEmpty { kind?.let { "[$it]" } ?: "" }

// ---- «Clásico»

/** The open chat as the web draws it. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun TGChatScreen(store: TGStore, chats: TGChatsState, seed: TGChat, open: (TGRoute) -> Unit, close: () -> Unit,
                          topic: TGForumTopic? = null, comments: Long? = null) {
    // Phase 3j: a post's «Comments» and a bot's profile answer open over this screen.
    val channel = chats.chat(seed.id) ?: seed
    val routes = remember(channel, open) {
        TGChatRoutes(comments = { open(TGRoute.Comments(channel, it.id)) }, profile = { open(TGRoute.Profile(it)) })
    }
    CompositionLocalProvider(LocalTGChatRoutes provides routes) {
        TGChatAudioProvider(store) {
            TGTranslationProvider(store) {
                val conversation = if (comments != null) rememberComments(store, channel.id, comments, channel.name)
                    else rememberConversation(store, channel.id, topic, retainPreview = true)
                TGProtectedWindow(channel.protected || conversation?.messages?.any { it.protected } == true)
                TGChatThemeProvider(store, conversation?.peer ?: channel.id) {
                    TGVideoLayer(store, conversation) {
                        TGSavedTagProvider(store, channel.isSelf, conversation) {
                            TGMessageMenuHost(store, conversation, modern = false) { menu ->
                                TGChatScreenBody(store, chats, channel, open, close, topic, comments, conversation, menu)
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGChatScreenBody(store: TGStore, chats: TGChatsState, channel: TGChat, open: (TGRoute) -> Unit, close: () -> Unit,
                             topic: TGForumTopic?, comments: Long?, conversation: TGConversationState?, menu: TGMessageMenuState) {
    val theme = LocalTGTheme.current
    val audio = LocalTGChatAudio.current
    val video = LocalTGVideo.current
    // In a post's comments the messages are its discussion group's (their pictures and polls are there).
    val group = conversation?.peer
    val chat = if (comments == null) channel
        else remember(group, channel.name) { TGChat(id = group ?: channel.id, name = channel.name, kind = "group") }
    // In a topic: its name (as the core last said it) over the group's.
    val shownTopic = conversation?.topic ?: topic
    val shell by store.state.collectAsState()
    val sender = rememberTGComposerSender(store, chat, shell, conversation)
    val typing = chats.typing(chat.id)
    var viewer by remember { mutableStateOf<TGViewerRequest?>(null) }
    // Phase 3c: the selection's «Actions», the pinned messages' list and the question before deleting several.
    var acting by remember { mutableStateOf(false) }
    var pinnedList by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf<Boolean?>(null) }
    var chatMenu by remember { mutableStateOf(false) }
    // Phase 3j: «Clear history», «Leave» or «Delete chat» asked for in the chat's menu.
    var ending by remember { mutableStateOf<TGEnding?>(null) }
    val list = key(channel.id, topic?.id, comments) { rememberLazyListState() }
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    val clipboard = LocalClipboardManager.current
    // 5.1.1: Telegram's search in the chat; back ends it first.
    val finder = store.conversation.finder
    val searching = rememberChatSearching(store, conversation)
    TGChatSearchBack(finder, searching)
    val saved = rememberSavedNavigation(store, chat.isSelf && comments == null && shownTopic == null,
        conversation?.focus, conversation?.focusRevision ?: 0)
    val goBack: () -> Unit = { if (saved?.history == true) saved.back() else close() }
    // Phase 3l: the chat's own background (or the interface's picture).
    Box(Modifier.fillMaxSize()) { TGChatBackdropView(store, chat.id) }
    Column(Modifier.fillMaxSize().imePadding()) content@{
        val lines = rememberChatLines(conversation)
        val lit = rememberLitMessage(list, conversation, lines)
        // 5.1.1: while searching, the field and «Cancelar» take the place of the chat's name and buttons.
        TGChatSearchSwap(searching, "header", search = { TGClassicChatSearchHeader(store, finder) }) {
            TGBar(chat = true) {
                TGSymbolButton("<", store.t("Volver"), goBack)
                if (comments != null) {
                    // A post's comments: «Comments» over the channel's name (app.js drawHeaderStatus).
                    TGBarTitle(store.t("Comments"), sub = channel.name,
                        conversation = true, modifier = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Profile")) { open(TGRoute.Profile(channel, fromChat = true)) },
                        leading = { TGChatAvatar(store, channel, theme.emDp(2.1f)) })
                } else if (shownTopic != null) {
                    TGBarTitle(shownTopic.title, sub = chat.name,
                        conversation = true, modifier = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Profile")) { open(TGRoute.Profile(chat, fromChat = true)) },
                        leading = { TGTopicIcon(store, shownTopic, theme.emDp(2.1f), square = true) })
                } else if (saved != null) {
                    Box(Modifier.size(44.dp).clickable(role = Role.Button, onClickLabel = store.t("Profile")) {
                        open(TGRoute.Profile(chat, fromChat = true))
                    }, contentAlignment = Alignment.Center) { TGChatAvatar(store, chat, theme.emDp(2.1f)) }
                    TGBarTitle(store.t("Saved Messages"), sub = saved.source?.title(store),
                        conversation = true, modifier = Modifier.heightIn(min = 44.dp)
                            .clickable(role = Role.Button, onClickLabel = store.t(saved.choice)) { saved.display(!saved.chats, persist = false) })
                } else TGBarTitle(if (chat.isSelf) store.t("Saved Messages") else chat.name, sub = when {
                    typing -> store.t("Typing…")
                    chat.activeUsers != null -> store.botAudience(chat.activeUsers)
                    !conversation?.status.isNullOrEmpty() -> conversation!!.status
                    chat.online -> store.t("Online")
                    // 5.1: the line is kept until the core's header says there is none (the bar grew when it came).
                    conversation?.headed != true && !chat.isSelf -> "\u00A0"
                    else -> null
                }, subColor = if (typing) theme.strong else null,
                    conversation = true, modifier = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Profile")) { open(TGRoute.Profile(chat, fromChat = true)) },
                    labelStore = store, chat = chat, titleColor = if (chat.isSelf) null else theme.peer(chat.peerStyle).nameColor(theme.dark),
                    leading = { TGChatAvatar(store, chat, theme.emDp(2.1f)) })
                if (comments == null && shownTopic == null) TGWindowHeaderButton(store, chat, modern = false)
                // Phase 3k: a secret chat's key and timer (app.js chatView's 🔒).
                if (chat.kind == "secret" && comments == null) {
                    TGSymbolButton("🔒", store.t("Clave de cifrado y autodestrucción"), { scope.launch { store.secrets.show(chat) } })
                }
                // Phase 3i: the chat's menu (app.js conversationMenu): «Buscar en el chat» and what this screen has.
                TGSymbolButton("⋯", store.t("More options"), { chatMenu = true })
            }
        }
        if (saved?.shown == true) {
            TGSavedBrowser(saved, false, Modifier.weight(1f).fillMaxWidth())
            return@content
        }
        // `.pinned`: «📌 Pinned messages (2): the latest one»; a tap goes to it, or lists them when there are several.
        TGVideoBar(store, chat)
        if (conversation?.preview == true) {
            TGPreviewStrip(store, Modifier.fillMaxWidth().tgPanel(theme).tgSeparator(theme, "solid", color = theme.line)
                .padding(horizontal = theme.emDp(0.7f), vertical = theme.emDp(0.45f)), theme.small(0.9f, theme.muted),
                theme.small(0.9f, theme.strong))
        }
        // 5.1: the pinned bar slides in and out instead of pushing the chat down in one frame.
        val pinnedNow = conversation?.pinned.orEmpty()
        val pinnedKept = remember(channel.id, topic?.id, comments) { arrayOf(pinnedNow) }
        if (pinnedNow.isNotEmpty()) pinnedKept[0] = pinnedNow
        AnimatedVisibility(pinnedNow.isNotEmpty(), enter = expandVertically(theme.spring()) + fadeIn(theme.spring()),
            exit = shrinkVertically(theme.spring()) + fadeOut(theme.spring())) {
            val pinnedShown = pinnedKept[0]
            val latest = pinnedShown.firstOrNull() ?: return@AnimatedVisibility
            val count = pinnedShown.size
            TGInlineLabel(store, buildAnnotatedString {
                withStyle(SpanStyle(color = theme.muted)) {
                    append("📌 " + store.t("Pinned messages") + (if (count > 1) " ($count)" else "") + ": ")
                }
                append(latest.quote().take(120))
            }, latest.emoji, style = theme.small(0.9f, theme.text, brush = theme.textBrush), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis,
                modifier = Modifier.fillMaxWidth().tgPanel(theme).tgSeparator(theme, "solid", color = theme.line)
                    .clickable(role = Role.Button, onClickLabel = store.t("Go to message")) {
                        if (count > 1) pinnedList = true else scope.launch { store.conversation.jump(latest.id) }
                    }
                    .padding(horizontal = theme.emDp(0.7f), vertical = theme.emDp(0.45f)))
        }
        // `.selection-bar`: how many, «Select all», «Actions» and «x».
        conversation?.selection?.let { chosen ->
            FlowRow(Modifier.fillMaxWidth().tgPanel(theme).tgSeparator(theme, "solid", color = theme.line)
                .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.4f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                Text(store.t("Selected") + ": " + chosen.size, style = theme.small(0.9f, theme.text, brush = theme.textBrush),
                    modifier = Modifier.align(Alignment.CenterVertically))
                if (!theme.presentation.menu(TGActionMenu.MessageSelection).hidden("select_all")) {
                    TGButton(store.t("Select all"), { store.conversation.selectAll() })
                }
                TGButton(store.t("Actions"), { acting = true }, primary = true)
                TGSymbolButton("x", store.t("Cancelar"), { store.conversation.clearSelection() })
            }
        }
        Box(Modifier.weight(1f).fillMaxWidth()) {
            val days = rememberDayLabels(store, shell.language)
            // 5.1: the rows' actions read the conversation when they run. Capturing it made new lambdas on every
            // change of the chat, and every bubble on screen was composed again; so did the chat row (see
            // rememberBubbleChat).
            val shownConversation by rememberUpdatedState(conversation)
            val bubbleChat = rememberBubbleChat(chat)
            when {
                conversation == null || (conversation.loading && conversation.messages.isEmpty()) -> TGChatLoading(store)
                // 5.1: opening failed with nothing to show: «Retry», not «No messages» for ever.
                conversation.openFailed && lines.size == 0 -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    TGHistoryEdge(store.t("Retry"), busy = false) { store.conversation.retryOpen() }
                }
                lines.size == 0 -> TGEmptyConversation(store, chat, conversation)
                else -> {
                    // The lifted bubble is still drawn by its original row. Do not move
                    // that row behind the menu or page a different chat under this one.
                    val follow = LocalTGChatActive.current && !LocalTGChatCovered.current && menu.lifted == null
                    val fadeNewest = if (follow) {
                        TGLoadOlder(store, list, lines.size)
                        TGLoadNewer(store, list, conversation)
                        TGPlaceUnread(store, list, conversation, lines)
                        !conversation.detached && TGFollowNewest(list, lines.key(0), conversation.focusRevision)
                    } else false
                    val unreadRow = conversation.firstUnread?.let { lines.rowMessage(it) }
                    // 5.1: no swipe to answer where there is no composer to answer in (not a member, a closed topic).
                    val answers = conversation.composes
                    LazyColumn(Modifier.fillMaxSize(), state = list, reverseLayout = true,
                        contentPadding = androidx.compose.foundation.layout.PaddingValues(theme.emDp(0.5f)),
                        verticalArrangement = Arrangement.spacedBy(theme.emDp(0.45f))) {
                        items(lines.size, key = lines::key, contentType = lines::type) { index ->
                            when (val line = lines[index]) {
                                is TGChatLine.Message -> {
                                    val message = line.message
                                    val group = if (theme.tails) lines.bubbleGroup(index, line, bubbleChat.isSelf, unreadRow, pendingBubbles = false)
                                        else TGBubbleGroup.Alone
                                    val chosen = conversation.selection
                                    // Only a new arrival fades in. History and an outbox replacement
                                    // keep their measured position, with no transparent layer on every row.
                                    val arrival = if (index == 0 && fadeNewest)
                                        Modifier.animateItem(fadeInSpec = theme.spring(), placementSpec = null, fadeOutSpec = null)
                                    else Modifier
                                    // 4.3: an album is chosen when all its photos are.
                                    val whole = chosen != null && message.albumIds.all { it in chosen }
                                    val row = if (lit == message.id || whole) Modifier.background(theme.selected) else Modifier
                                    // 5.1: the day over its first message and «Unread messages» over the first unread one,
                                    // in the row itself (the item's root, where its fade belongs).
                                    Column(arrival) {
                                        lines.dayStart(index, conversation.reachedStart)?.let { TGChatDivider(days.label(it)) }
                                        if (message.id == unreadRow) TGChatDivider(store.t("Unread messages"))
                                        if (chosen != null) {
                                            // While choosing: «☐ » / «☑ » before each message, and a tap chooses it. An album's
                                            // photos have a mark each: a tap on one chooses that photo alone.
                                            val picked = whole
                                            val toggle = {
                                                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                                store.conversation.toggleSelected(message.albumIds)
                                            }
                                            Box(if (message.visualAlbum) row.semantics { selected = picked }.clickable(role = Role.Checkbox, onClick = toggle) else row) {
                                                Row {
                                                    if (!message.service) {
                                                        Text(if (picked) "☑ " else "☐ ",
                                                            style = theme.small(1.1f, if (picked) theme.strong else theme.muted))
                                                    }
                                                    TGChatMessageView(store, bubbleChat, message, conversation.message(message.replyTo), shell.rtl,
                                                        menu = {}, reply = {}, quickReact = {}, react = {}, view = {}, swipe = false,
                                                        group = group, picked = chosen, pick = { id -> store.conversation.toggleSelected(listOf(id)) })
                                                }
                                                if (!message.visualAlbum) Box(Modifier.matchParentSize().semantics { selected = picked }
                                                    .clickable(role = Role.Checkbox, onClick = toggle))
                                            }
                                        } else {
                                            val anchor = remember(menu, message.id) { TGMessageAnchor(menu) }
                                            val reactor = message.albumReactor.id
                                            TGChatMessageView(store, bubbleChat, message, conversation.message(message.replyTo), shell.rtl,
                                                anchor = anchor, group = group, menu = { shownConversation?.let { anchor.show(bubbleChat, message, it) } },
                                                reply = { store.conversation.reply(message.id) }, swipe = answers,
                                                quickReact = { store.conversation.state.value.doubleTapReaction.let { value ->
                                                    scope.launch { store.conversation.react(reactor, value) } } },
                                                react = { value -> scope.launch { store.conversation.react(reactor, value) } },
                                                viewItem = { item ->
                                                    audio.stop()
                                                    video.stopPlayback()
                                                    viewer = tgChatViewer(store, bubbleChat, item)
                                                },
                                                holdItem = { item -> shownConversation?.let { anchor.show(bubbleChat, message, it, item.id) } },
                                                view = {
                                                    val pack = message.packTool()
                                                    if (pack != null) store.conversation.showTool(pack) else {
                                                        audio.stop()
                                                        video.stopPlayback()
                                                        viewer = tgChatViewer(store, bubbleChat, message)
                                                    }
                                                },
                                                jump = { message.replyTo?.let { id ->
                                                    val source = message.quotePeer?.takeUnless { it == chat.id }
                                                    if (source == null) scope.launch { store.conversation.jump(id) }
                                                    else store.launch {
                                                        val target = store.chats.state.value.chat(source)
                                                            ?: TGChat(source, message.replySender.orEmpty())
                                                        open(TGRoute.Chat(target))
                                                        store.conversation.jumpWhenOpen(source, id)
                                                    }
                                                } },
                                                forward = { store.conversation.openForwardOrigin(message.id) { open(TGRoute.Chat(it)) } },
                                                modifier = row)
                                        }
                                    }
                                }
                                is TGChatLine.Pending -> Column(if (theme.reduceMotion) Modifier
                                        else Modifier.animateItem(fadeInSpec = theme.spring(), placementSpec = null, fadeOutSpec = null)) {
                                    lines.dayStart(index, conversation.reachedStart)?.let { TGChatDivider(days.label(it)) }
                                    TGPendingView(store, line.pending, { work -> scope.launch { work() } })
                                }
                            }
                        }
                        // 5.0.1.1: the top of what is loaded says what lies above it, before the reader gets there:
                        // shown only once the request began, the row came a second before the page did.
                        if (conversation.messages.isNotEmpty() && !conversation.reachedStart) item(key = "older") {
                            TGOlderEdge(store, conversation)
                        } else if (conversation.reachedStart && !conversation.detached && conversation.messages.isNotEmpty()) {
                            item(key = "start") { TGHistoryEdge(store.t("Beginning of the conversation"), busy = false) }
                        }
                    }
                    // Back to the newest ones (`.down`): 5.1: also once the reader scrolled up, not only after going to an
                    // old message.
                    TGUnreadControls(Modifier.align(Alignment.BottomEnd).padding(theme.emDp(0.6f))) {
                        TGUnreadReactions(store, chats.chat(chat.id) ?: chat, conversation, lines, list, lit,
                            !searching && menu.lifted == null && viewer == null && !chatMenu && !pinnedList)
                        if (rememberShowsDown(list, conversation.detached)) {
                            Box(Modifier.tgPanel(theme)) {
                                TGButton("v", { scope.launch { tgGoDown(store, list, theme.reduceMotion) } }, label = store.t("Bajar"))
                            }
                        }
                    }
                }
            }
            // 5.1.1: the results as a list, over the messages.
            if (searching && finder.listing) TGChatSearchResults(store, finder, modern = false, Modifier.matchParentSize())
            TGFloatingVideo(store, Modifier.matchParentSize())
        }
        // 5.1.1: while searching, the bar of results takes the place of the composer (or «Join», or why one cannot write).
        if (conversation != null) TGChatSearchSwap(searching, "composer", search = { TGChatSearchBar(store, finder, modern = false) }) {
            val readOnly = conversation.readOnly
            if (conversation.awaitingThread) Unit
            else if (conversation.canJoin && conversation.topic == null) TGJoinBar(store, conversation, modern = false)
            // 5.1: a chat one cannot write in says why (a channel one reads offers to mute it) instead of a composer.
            else if (readOnly != null) TGReadOnlyBar(store, chat, readOnly, modern = false)
            else if (conversation.canWrite) TGChatComposer(store, chat, conversation, menu, sender)
            else Text(store.t(if (conversation.topicGone) "This topic is no longer available." else "No puedes enviar mensajes a este tema"),
                style = theme.small(0.9f, theme.muted),
                modifier = Modifier.fillMaxWidth().tgPanel(theme).tgTopLine(theme.line)
                    .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.8f)))
        }
    }
    viewer?.let { request ->
        TGViewer(store, request, modern = false, jumpInChat = { id ->
            val revision = shell.revision
            store.launch { jumpFromGallery(store, revision, request.peer, channel.id, topic?.id, comments, id) }
        }) { viewer = null }
    }
    // Phase 3f: an article read whole.
    conversation?.reading?.let { reading -> TGArticleSheet(store, chat.id, reading, modern = false) { store.conversation.read(null) } }
    // Phase 3g: what the message's menu or the outbox raised.
    TGMessageTools(store, conversation, modern = false) { work -> scope.launch { work() } }
    // «Selected: n»: the tools for the chosen messages (app.js selectionMenu).
    if (acting && conversation != null) {
        val chosen = conversation.selected
        TGChoices(store.t("Selected") + ": " + chosen.size, { acting = false }, theme.presentation.menu(TGActionMenu.MessageSelection).arrange(buildList {
            add("select_all" to TGChoice(store.t("Select all")) { store.conversation.selectAll() })
            if (!chat.protected && chosen.none { it.protected }) add("copy" to TGChoice(store.t("Copy text")) {
                clipboard.setText(AnnotatedString(store.conversation.transcript(chosen, chat)))
                store.showToast(store.t("Copiado."))
                store.conversation.clearSelection()
            })
            if (chat.forwards(chosen)) {
                add("forward" to TGChoice(store.t("Forward message")) {
                    store.sharing.show(TGShareRequest.Messages(chat.id, chosen.map { it.id }))
                    store.conversation.clearSelection()
                })
                add("save_messages" to TGChoice(store.t("Save to Saved Messages")) {
                    scope.launch { if (store.conversation.saveToSaved(chosen.map { it.id })) store.conversation.clearSelection() }
                })
            }
            if (chat.deletesForMe()) add("delete" to TGChoice(store.t("Delete for me"), danger = true) { deleting = false })
            if (chosen.all { chat.deletesForEveryone(it) }) add("delete_everyone" to TGChoice(store.t("Delete for everyone"), danger = true) { deleting = true })
        }) + TGChoice(store.t("Cancelar")) {})
    }
    if (chatMenu) {
        val title = if (comments != null) store.t("Comments") else shownTopic?.title ?: if (chat.isSelf) store.t("Saved Messages") else chat.name
        // The chat itself (not a topic nor a post's comments) can also be cleared, left or deleted.
        val whole = comments == null && shownTopic == null
        TGChoices(title, { chatMenu = false }, theme.presentation.menu(TGActionMenu.Conversation).arrange(listOfNotNull(
            saved?.let { "as_messages" to TGChoice(it.menuLabel(false)) { it.display(false) } },
            saved?.let { "as_chats" to TGChoice(it.menuLabel(true)) { it.display(true) } },
            saved?.let { "search_tags" to TGChoice(store.t("Search Saved Messages")) { it.browse(null) } },
            "search" to TGChoice(store.t("Buscar en el chat")) {
                saved?.messages()
                store.conversation.findInChat(classic = theme.presentation.classicChatSearch)
            },
            "profile" to TGChoice(store.t("Profile")) { open(TGRoute.Profile(channel, fromChat = true)) },
            ("pin" to TGChoice(store.t("Pinned messages")) { pinnedList = true }).takeIf { !conversation?.pinned.isNullOrEmpty() },
            // 4.3: «Scheduled messages» left «Enviar»'s choices for the chat's own menu.
            ("scheduled" to TGChoice(store.t(if (chat.isSelf) "Reminders" else "Scheduled messages")) { store.conversation.showTool(TGMessageTool.Scheduled) }).takeIf { chat.kind != "secret" },
            ("discussion" to TGChoice(store.t("Debate vinculado")) {
                scope.launch { store.chats.linkedDiscussion(chat)?.let { open(TGRoute.Chat(it)) } }
            }).takeIf { whole && chat.hasLink },
        ) + (if (comments == null) chat.panelItems().map { (page, label) ->
            page to TGChoice(store.t(label)) { store.openPanel(page, chat.id, shownTopic?.id) }
        } else emptyList())
            + (if (whole) store.chatTools(chat, inChat = true) { open(TGRoute.Chat(it)) }.map { tool -> tool.menuId(chat) to TGChoice(tool.title(modern = false)) { store.launch(tool.work) } }
            else emptyList())
            + (if (whole) store.endings(chat).map { (label, asked) -> (if (asked.clear) "clear" else "delete") to TGChoice(store.t(label), danger = true) { ending = asked } } else emptyList()))
            + TGChoice(store.t("Cancelar")) {})
    }
    ending?.let { asked ->
        TGEndingQuestion(store, asked, modern = false, scope = scope, onDismiss = { ending = null }) { if (!it.clear) close() }
    }
    if (pinnedList && conversation != null) {
        TGChoices(store.t("Pinned messages"), { pinnedList = false }, conversation.pinned.map { message ->
            TGChoice(message.quote().take(90).ifEmpty { "…" }) { scope.launch { store.conversation.jump(message.id) } }
        } + TGChoice(store.t("Cancelar")) {})
    }
    deleting?.let { everyone ->
        TGChoices(store.t(if (everyone) "Delete this message for everyone?" else "Delete this message for you?") +
            " (" + (conversation?.selection?.size ?: 0) + ")", { deleting = null }, listOf(
            TGChoice(store.t("Confirm"), danger = true) { scope.launch { store.conversation.deleteSelected(everyone) } },
            TGChoice(store.t("Cancelar")) {},
        ))
    }
}

/** The viewer over a chat: its pictures and videos from [message]; older pages load as it reaches them. */
internal fun tgChatViewer(store: TGStore, chat: TGChat, message: TGMessage): TGViewerRequest =
    TGViewerRequest(chat.id, if (chat.isSelf) store.t("Saved Messages") else chat.name, message,
        items = { store.conversation.state.value.messages },
        more = {
            store.conversation.older()
            !store.conversation.state.value.reachedStart
        },
        // 4.3: «Responder» answers the picture shown (one photo of an album alone, as Telegram).
        reply = if (store.conversation.state.value.composes) { picture -> store.conversation.reply(picture.id) } else null)

/** Phase 3h: a sticker opens its whole pack instead of the viewer (app.js mediaNode), and its menu offers «View pack». */
internal fun TGMessage.packTool(): TGMessageTool.Pack? =
    stickerId?.takeIf { kind == "sticker" }?.let { TGMessageTool.Pack(it, custom = false) }

/** A file, song or voice message under its bubble (the web's fileNode). */
internal val TGMessage.fileBox: Boolean get() = !visual && !service && (kind == "file" || kind == "audio")

/** «Voice message · 0:12», «Performer – Title» or «name · 48 KB». */
internal fun TGMessage.fileLabel(store: TGStore): String = when {
    voice -> store.t("Voice message") + (duration?.let { " · %d:%02d".format(it / 60, it % 60) } ?: "")
    kind == "audio" && (title != null || performer != null) -> listOfNotNull(performer, title).joinToString(" – ")
    else -> (filename ?: store.t("File")) + (size?.let { " · " + TGDownload.size(it) } ?: "")
}

/** `.file`: what it is and [Open] [Save] [Share]; the core fetches it once through the downloads. */
@OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
@Composable
private fun TGFileBox(store: TGStore, peer: Long, message: TGMessage, ink: androidx.compose.ui.graphics.Color?) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    Column(
        Modifier.fillMaxWidth().padding(vertical = theme.emDp(0.2f))
            .border(1.dp, theme.line, theme.buttonShape).padding(theme.emDp(0.35f)),
    ) {
        if (message.kind == "audio") TGChatAudioControls(store, peer, message, ink ?: theme.text, modern = false)
        Text(message.fileLabel(store), style = theme.small(0.9f, ink ?: theme.text), maxLines = 2,
            overflow = TextOverflow.Ellipsis)
        if (!message.protected && store.chats.state.value.chat(peer)?.protected != true)
            androidx.compose.foundation.layout.FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
            listOf("Open" to "file", "Save" to "save", "Share" to "share").forEach { (key, action) ->
                TGButton(store.t(key), { scope.launch { store.downloads.start(peer, message, action) } })
            }
        }
    }
}

/** A message (`.msg`), as app.js's messageNode draws it. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun TGChatMessageView(
    store: TGStore, chat: TGChat, message: TGMessage, replied: TGMessage?, rtl: Boolean,
    menu: () -> Unit, reply: () -> Unit, quickReact: () -> Unit, react: (String) -> Unit, view: () -> Unit,
    modifier: Modifier = Modifier,
    anchor: TGMessageAnchor? = null,
    group: TGBubbleGroup = TGBubbleGroup.Alone,
    /** Goes to the message this one answers. */
    jump: (() -> Unit)? = null,
    /** 5.1.1: opens the chat or channel it was forwarded from («Reenviado de X»). */
    forward: (() -> Unit)? = null,
    /** 4.3: opens one picture of an album in the viewer, and a picture's long press (the menu, knowing which). */
    viewItem: ((TGMessage) -> Unit)? = null,
    holdItem: ((TGMessage) -> Unit)? = null,
    /** 4.3: while choosing messages, the chosen ones; an album's pictures can then be chosen one by one. */
    picked: Set<Long>? = null,
    pick: ((Long) -> Unit)? = null,
    /** 5.1: whether a swipe answers it: not while choosing messages, nor where there is no composer. */
    swipe: Boolean = true,
) {
    val theme = LocalTGTheme.current
    val haptic = LocalHapticFeedback.current
    // 4.3: an album shows the text of its first photo that has one, and the reactions of the one that has them.
    val shown = message.albumCarrier
    if (message.service) {
        Column(modifier.fillMaxWidth().padding(vertical = theme.emDp(0.2f)), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(message.text, style = theme.small(0.85f, theme.muted), textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
            // Phase 3s: a conference invitation (a service message from Telegram) can be joined from here.
            if (message.kind == "conference") TGConferenceButton(store, chat.id, message.id, modern = false)
        }
        return
    }
    // The chosen bubble colour's ink for the text, who and time (app.js: --bubble-in-ink, --bubble-out-ink).
    val author = theme.peer(store.peerPalette.apply(message.authorStyle(chat)))
    val round = message.round || message.kind == "round"
    val photo = tgPhotoGeometry(store, message)
    val overlayTime = photo != null && theme.bubbles && shown.body.isEmpty() && message.keyboard.isEmpty()
    val emoji = remember(message.body, message.formats, message.kind, message.emoji) { message.largeEmoji() }.takeIf { theme.presentation.largeEmoji }
    val effect = rememberMessageEffect(store, chat.id, message, emoji)
    val bare = round || emoji != null || message.kind == "sticker" && message.body.isEmpty()
    val bubble = theme.chatShape(message.out, modern = false, group = group, bare = bare)
    val tailSpace = if (theme.tails && !bare) 6.dp else 0.dp
    val ink = theme.bubbleInk(message.out, theme.bubbles && !bare)
    val metadata = theme.metadataInk(message.out)
    val accent = if (message.out) theme.chatColors?.outbox else theme.chatColors?.accent
    Box(modifier.fillMaxWidth(), contentAlignment = if (theme.bubbles && message.out) Alignment.CenterEnd else Alignment.CenterStart) {
        Column(
            Modifier
                .then(when {
                    photo != null -> Modifier.width(photo.width.dp + 4.dp + tailSpace)
                    bare -> Modifier.widthIn(max = 330.dp)
                    theme.bubbles -> Modifier.fillMaxWidth(0.88f)
                    else -> Modifier.fillMaxWidth()
                })
                .tgSwipeToReply(swipe, rtl, reply)
                .tgMessageSource(anchor)
                .then(if (theme.bubbles && !bare) Modifier.clip(bubble)
                    .tgChatBubble(theme, message.out, (if (message.out) theme.bubbleOut else theme.bubbleIn)
                        ?: if (message.out) theme.selected else theme.panel)
                    .border(1.dp, theme.line, bubble).tgTailInset(bubble) else Modifier)
                .then(if (message.out && !theme.bubbles && !bare) Modifier.drawBehind {
                    drawLine(theme.line, Offset(1.dp.toPx(), 0f), Offset(1.dp.toPx(), size.height), strokeWidth = 2.dp.toPx())
                } else Modifier)
                .semantics(mergeDescendants = true) {
                    onClick(store.t("More options")) { menu(); true }
                    customActions = buildList {
                        if (swipe) add(CustomAccessibilityAction(store.t("Responder")) { reply(); true })
                        add(CustomAccessibilityAction(store.t("React")) { quickReact(); true })
                    }
                }
                .combinedClickable(
                    onClick = { effect?.restart() },
                    onDoubleClick = quickReact,
                    onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu() },
                    onLongClickLabel = store.t("More options"),
                )
                .then(if (photo != null) Modifier.padding(2.dp)
                    else Modifier.padding(horizontal = theme.emDp(0.45f), vertical = theme.emDp(0.35f))),
            verticalArrangement = Arrangement.spacedBy(theme.emDp(0.15f)),
        ) {
            Row(if (photo != null) Modifier.padding(horizontal = 8.dp, vertical = 4.dp) else Modifier,
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f))) {
                Text(if (message.attribution.isBlank()) message.who(store, chat) else message.who(store, chat) + " · " + message.attribution, style = theme.small(0.82f, author.nameColor(theme.dark) ?: accent ?: ink ?: theme.strong, bold = true),
                    maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false))
                // With «Burbujas» the time goes to the footer (app.css: .bubbles .header-clock).
                if (!theme.bubbles) Text(message.displayTime(), style = theme.small(0.82f, metadata ?: theme.muted, brush = theme.metadataBrush(message.out)))
            }
            // 5.1: who it came from, when Telegram says («» reenviado · Python News»).
            message.forwarded?.let {
                Text("» " + store.t("reenviado") + (message.forwardFrom?.let { from -> " · $from" } ?: ""),
                    style = theme.small(0.8f, metadata ?: ink ?: theme.muted, brush = theme.metadataBrush(message.out)), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.tgForwardHeader(store, forward, menu))
            }
            if (message.replyTo != null) {
                TGReplyPreview(store, chat, replied, message, modern = false, fallback = ink ?: theme.strong,
                    quiet = ink ?: theme.muted, jump = jump, menu = menu)
            }
            val aboveMedia = shown.captionAbove && shown.visual && shown.webpage == null && shown.poll == null && emoji == null
            if (aboveMedia && shown.body.isNotEmpty()) Box(
                Modifier.align(theme.presentation.messageAlign.horizontal)
                    .then(if (photo != null) Modifier.padding(horizontal = 8.dp, vertical = 3.dp) else Modifier)) {
                TGMessageBody(store, shown, theme.messageBody(ink ?: theme.text, message.out),
                    linkColor = accent ?: ink ?: theme.strong, quiet = metadata ?: ink?.copy(alpha = 0.75f) ?: theme.muted, quoteStyle = author)
            }
            if (shown.captionAbove) message.webpage?.let { page ->
                TGLinkPreviewCard(store, chat, message, page, author, modern = false, fallback = ink ?: theme.strong,
                    ink = ink ?: theme.text, menu = menu)
            }
            if (message.round || message.kind == "round") {
                Box(Modifier.align(if (message.out && theme.bubbles) Alignment.End else Alignment.Start)) {
                    TGVideoNote(store, chat, message, menu, quickReact)
                }
                if (message.transcriptOpen) TGTranscript(store, message, ink ?: theme.text)
            } else if (message.visualAlbum || message.visual) Box {
                if (message.visualAlbum) {
                    TGAlbumGrid(store, chat.id, message.albumItems, photo?.width?.dp ?: theme.emDp(22f), fill = theme.panel, ink = ink ?: theme.muted,
                        shape = RoundedCornerShape(if (theme.bubbles) maxOf(0, theme.bubbleRadius - 4).dp else 0.dp),
                        border = theme.line, open = { viewItem?.invoke(it) },
                        hold = holdItem ?: { _ -> menu() }, picked = picked, pick = pick)
                } else if (message.visual) {
                    TGMediaPreview(store, chat.id, message, photo?.width?.dp ?: theme.emDp(if (message.kind == "sticker") 9f else 22f),
                        photoHeight = photo?.height?.dp, fit = photo?.fit == true,
                        fill = theme.panel, ink = ink ?: theme.muted,
                        shape = RoundedCornerShape(if (theme.bubbles) maxOf(0, theme.bubbleRadius - 4).dp else 0.dp),
                        border = theme.line, modifier = Modifier
                            .then(if (message.viewable || message.packTool() != null) Modifier.combinedClickable(
                                onClick = if (effect == null) view else effect::restart,
                                onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu() },
                                onClickLabel = store.t(if (message.viewable) "Open" else "View pack"),
                            ) else Modifier))
                }
                if (overlayTime) TGPhotoClock(store, message)
            }
            if (message.albumItems.size > 1 && !message.visualAlbum) TGAlbumFiles(message.albumItems) {
                TGFileBox(store, chat.id, it, ink)
            } else if (message.fileBox) TGFileBox(store, chat.id, message, ink)
            // A poll is drawn instead of its text (app.js: !message.poll).
            val poll = message.poll
            if (poll != null) TGPollBox(store, chat.id, message, poll, modern = false, ink = ink, quiet = metadata ?: ink?.copy(alpha = 0.75f))
            else if (emoji != null) TGLargeEmoji(store, emoji, message)
            else if (!aboveMedia && shown.body.isNotEmpty()) Box(
                Modifier.align(theme.presentation.messageAlign.horizontal)
                    .then(if (photo != null) Modifier.padding(horizontal = 8.dp, vertical = 3.dp) else Modifier)) {
                TGMessageBody(store, shown, theme.messageBody(ink ?: theme.text, message.out),
                    linkColor = accent ?: ink ?: theme.strong, quiet = metadata ?: ink?.copy(alpha = 0.75f) ?: theme.muted, quoteStyle = author)
            }
            if (!shown.captionAbove) message.webpage?.let { page ->
                TGLinkPreviewCard(store, chat, message, page, author, modern = false, fallback = ink ?: theme.strong,
                    ink = ink ?: theme.text, menu = menu)
            }
            if (message.effectId.isNotBlank()) {
                Text(message.effectEmoji.ifBlank { "✦" }, style = theme.style(TGTextStyle.BODY),
                    modifier = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Message effects")) {
                        effect?.restart()
                    }.padding(horizontal = 8.dp, vertical = 4.dp))
            }
            if (message.keyboard.isNotEmpty()) TGBotKeyboard(store, message, modern = false, ink = ink)
            if (message.kind == "article") TGArticleButton(store, message, modern = false, ink = ink)
            if (message.kind == "conference") TGConferenceButton(store, chat.id, message.id, modern = false, ink = ink)
            TGCommentsButton(store, message, modern = false, ink = ink)
            val reactions = message.albumReactor.reactions
            if (reactions.isNotEmpty()) TGReactionsRow(store, reactions, react, ink, accent, message) { value ->
                if (chat.isSelf && message.albumReactor.savedTags.isNotEmpty())
                    store.conversation.showTool(TGMessageTool.SavedTags(chat.id, message.albumReactor))
                else store.conversation.showReactors(message.albumReactor, value)
            }
            val said = listOfNotNull(store.t("editado").takeIf { message.edited }, message.displayTime().takeIf { theme.bubbles })
            val footer = said + listOfNotNull((if (message.read) "✓✓" else "✓").takeIf { message.out })
            if (!overlayTime && footer.isNotEmpty()) {
                // Phase 4b: TalkBack does not read the ticks as marks (the menu has the read time).
                Text(footer.joinToString(" "), style = theme.small(0.78f, metadata ?: if (bare) Color.White else accent ?: ink ?: theme.muted, brush = theme.metadataBrush(message.out)),
                    modifier = Modifier.align(Alignment.End)
                        .then(if (photo != null) Modifier.padding(end = 6.dp, bottom = 3.dp) else Modifier)
                        .then(if (bare) Modifier.background(Color.Black.copy(alpha = 0.6f), RoundedCornerShape(12.dp))
                            .padding(horizontal = 7.dp, vertical = 2.dp) else Modifier)
                    .clearAndSetSemantics { if (said.isNotEmpty()) text = AnnotatedString(said.joinToString(" ")) })
            }
        }
        TGMessageEffect(store, message.out && theme.bubbles, effect)
    }
}

/** The reactions under a message: «👍 2», mine framed; a tap toggles it. Phase 3h: a custom emoji one shows its picture. */
@Composable
@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
internal fun TGReactionsRow(store: TGStore, reactions: List<TGReaction>, react: (String) -> Unit,
                            ink: androidx.compose.ui.graphics.Color?, accent: androidx.compose.ui.graphics.Color?,
                            message: TGMessage, hold: ((String) -> Unit)? = null) {
    val theme = LocalTGTheme.current
    val haptic = androidx.compose.ui.platform.LocalHapticFeedback.current
    Row(Modifier.tgReactionPulse(message).horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
        reactions.forEach { reaction ->
            val style = theme.small(0.85f, if (reaction.chosen) accent ?: ink ?: theme.strong else ink ?: theme.text)
            Row(Modifier
                    .clip(theme.buttonShape)
                    .border(1.dp, if (reaction.chosen) accent ?: ink ?: theme.strong else theme.line, theme.buttonShape)
                    // 4.3 (point 10): a long press lists who reacted.
                    .combinedClickable(role = Role.Button, onLongClickLabel = store.t("Reactions"),
                        onLongClick = hold?.let { { haptic.performHapticFeedback(androidx.compose.ui.hapticfeedback.HapticFeedbackType.LongPress); it(reaction.value) } }) {
                        react(reaction.value)
                    }
                    .padding(horizontal = theme.emDp(0.35f), vertical = theme.emDp(0.1f)),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
                TGReactionEmoji(store, reaction.value, style, theme.emDp(1.1f))
                TGReactionCaption(message, reaction, style)
            }
        }
    }
}

/** A message on its way: «◷ text», or «⚠ text» when it failed; when it was written and why it did not go,
 *  and once it is not going «Reintentar», «Editar» and «Eliminar» (app.js drawOutbox). */
@Composable
private fun TGPendingView(store: TGStore, pending: TGPending, run: (suspend () -> Unit) -> Unit, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    Column(modifier.fillMaxWidth().padding(horizontal = theme.emDp(0.45f)), horizontalAlignment = Alignment.End,
        verticalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
        val metadata = if (pending.failed) theme.danger else theme.metadataInk(true) ?: theme.muted
        Text(buildAnnotatedString {
            withStyle(SpanStyle(color = metadata)) {
                append(if (pending.failed) "⚠ " else "◷ ")
                if (pending.senderName.isNotEmpty()) append(pending.senderName + " · ")
                if (pending.files) append("📎 ")
            }
            append(pending.text)
        }, style = theme.messageBody(theme.messageInk(true) ?: if (pending.failed) theme.danger else theme.muted, true))
        Text(pending.note(store), style = theme.small(0.8f, metadata, brush = if (pending.failed) null else theme.metadataBrush(true)))
        if (pending.settled) {
            Row(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                if (pending.failed) TGButton(store.t("Reintentar"), { run { store.conversation.retryPending(pending.key) } })
                if (!pending.files) TGButton(store.t("Editar"), { store.conversation.showTool(TGMessageTool.EditPending(pending)) })
                TGButton(store.t("Eliminar"), { run { store.conversation.removePending(pending.key) } }, danger = true)
            }
        }
    }
}

/** Actions for the lifted message. Keep the pressed photo when an album owns the menu. */
@Composable
internal fun TGClassicMessageActions(
    store: TGStore, chat: TGChat, message: TGMessage, conversation: TGConversationState,
    picture: Long?, finish: (suspend () -> Unit) -> Unit,
) {
    val clipboard = LocalClipboardManager.current
    val openLink = rememberLinkOpener()
    val secret = chat.kind == "secret"
    val shown = message.albumCarrier
    val ids = message.albumIds
    val exportable = !chat.protected && !message.protected && !shown.protected && message.albumItems.none { it.protected }
    val album = ids.size > 1
    val order = LocalTGTheme.current.presentation.menu(TGActionMenu.Message)
    val packs = if (order.hidden("pack")) null else tgMessagePacks(store, message)
    TGClassicActions(order) {
        if (!secret && exportable && !message.service && message.kind == "audio") row("tone").item(store.t("Save for notifications")) {
            finish { store.notifications.saveSound(conversation.account, chat.id, message.id) }
        }
        if (chat.isSelf && !message.service) row("saved_tags").item(store.t("Edit tags")) {
            val target = picture?.takeIf { it in ids }?.let(conversation::message) ?: message.albumReactor
            finish { store.conversation.showTool(TGMessageTool.SavedTags(chat.id, target)) }
        }
        if (!secret && shown.editable) row("edit").item(store.t("Editar")) { finish { store.conversation.startEditing(shown.id) } }
        if (!message.service && conversation.composes) row("reply").item(store.t("Responder")) { finish { if (store.conversation.state.value.composes) store.conversation.reply(message.id) } }
        // Held on one photo of an album: answer that photo alone, as Telegram.
        if (!message.service && conversation.composes && album && picture != null && picture in ids) {
            row("reply_photo").item(store.t("Reply to photo")) { finish { if (store.conversation.state.value.composes) store.conversation.reply(picture) } }
        }
        if (!secret && exportable && message.gif) row("gif").item(store.t("Saved GIFs")) {
            finish { store.openPanel("gif", chat.id, conversation.topic?.id, org.json.JSONObject().put("message_id", message.id)) }
        }
        if (!secret && !message.service && chat.kind == "group" && (chat.canAdmin || message.out) &&
            message.senderId != null && message.senderId > 0) row("tags").item(store.t("Member tags")) {
            finish { store.openPanel("tags", chat.id, args = org.json.JSONObject().put("user_id", message.senderId)) }
        }
        if (exportable && shown.body.isNotEmpty()) {
            row("copy").item(store.t("Copy text")) {
                finish {
                    clipboard.setText(AnnotatedString(shown.body))
                    store.showToast(store.t("Copiado."))
                }
            }
            row("select_text").item(store.t("Select text")) { finish { store.conversation.showTool(TGMessageTool.SelectText(shown.body)) } }
            if (!secret && !shown.service && shown.poll == null && conversation.composes && conversation.discussion == null &&
                !conversation.preview && !conversation.draftUnsupported && conversation.editing == null && conversation.attachments.isEmpty()) {
                row("quote").item(store.t("Quote selection")) { finish { store.conversation.showTool(TGMessageTool.SelectText(shown.body, shown)) } }
            }
        }
        if (!secret && exportable && message.profileSong) row("profile_music").item(store.t("Add to profile")) {
            finish { store.saveProfileSong(chat.id, message) }
        }
        packs?.let { pack -> row("pack").item(pack.actionLabel(store)) { finish { store.conversation.showTool(pack) } } }
        if (!secret && exportable && !message.service && shown.body.isNotEmpty() && message.poll == null) {
            row("translate").item(store.t("Translation")) { finish { store.conversation.requestTranslation(shown, conversation) } }
            row("summarize").item(store.t("Summarize with Telegram AI")) { finish { store.conversation.summarize(shown) } }
        }
        if (!secret && (message.voice || message.round || message.kind == "round")) {
            row("transcribe").item(store.t("Transcribe audio")) { finish { store.conversation.transcribe(message) } }
        }
        chat.stickerSource(message, picture, conversation)?.let { tool ->
            row("sticker").item(store.t("Create sticker")) { finish { store.conversation.showTool(tool) } }
        }
        // An album's files are opened, saved and shared one by one, from the viewer.
        if (exportable && !album && message.kind != null && !message.service && message.poll == null) {
            listOf("Open" to "file", "Save" to "save", "Share" to "share").forEach { (label, action) ->
                row(if (action == "file") "open" else action).item(store.t(label)) { finish { store.downloads.start(chat.id, message, action) } }
            }
        }
        if (exportable) message.link?.let { link ->
            row("open_link").item(store.t("Open link")) { finish { openLink(link) } }
            row("copy_link").item(store.t("Copy link")) {
                finish {
                    clipboard.setText(AnnotatedString(link))
                    store.showToast(store.t("Copiado."))
                }
            }
        }
        if (!message.service) {
            if (chat.forwards(if (album) message.albumItems else listOf(message))) {
                row("forward").item(store.t("Reenviar")) { finish { store.sharing.show(TGShareRequest.Messages(chat.id, ids)) } }
                row("save_messages").item(store.t("Save to Saved Messages")) { finish { store.conversation.saveToSaved(ids) } }
            }
            if (!secret) {
                val pinned = conversation.isPinned(message.id)
                row("pin").item(store.t(if (pinned) "Desfijar" else "Fijar")) { finish { store.conversation.pin(message.id, unpin = pinned) } }
            }
            if (!secret && !message.out) row("report").item(store.t("Denunciar mensaje")) { finish { store.conversation.report(message.id) } }
            val selectedItem = picture?.takeIf { it in ids } ?: message.id
            row("select").item(store.t("Select")) { finish { store.conversation.toggleSelected(listOf(selectedItem)) } }
            if (album) row("select_album").item(store.t("Select {count} items").replace("{count}", ids.size.toString())) {
                finish { store.conversation.toggleSelected(ids) }
            }
            if (!secret) row("react").item(store.t("Reactions")) { finish { store.conversation.showReactions(message.albumReactor) } }
        }
        if (chat.deletesForMe()) row("delete").item(store.t("Eliminar"), danger = true) {
            finish { store.conversation.delete(ids, everyone = false) }
        }
        if (chat.deletesForEveryone(message)) row("delete_everyone").item(store.t("Eliminar para todos"), danger = true) {
            finish { store.conversation.delete(ids, everyone = true) }
        }
    }
    TGSheetItem(store.t("Cancelar")) { finish {} }
}

/** The composer (`.composer`): what it answers or edits, then the field and «>». */
@Composable
private fun TGChatComposer(store: TGStore, chat: TGChat, conversation: TGConversationState, menu: TGMessageMenuState,
                              sender: TGComposerSender?) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var field by remember(conversation.peer, conversation.composerRevision) { mutableStateOf(conversation.composerField()) }
    val writer = remember(conversation.account, conversation.peer) { TGAIWriterAccess() }
    val formatting = tgComposerFormatting(store, conversation, field) { field = it }
    val target = conversation.scheduledEditing ?: conversation.message(conversation.editing ?: conversation.replyTo)
    val focus = remember { FocusRequester() }
    // Answering or editing a message brings the keyboard, as the web's field takes the focus.
    TGComposerTargetFocus(conversation, focus)
    TGComposerFocus(conversation, focus)
    // Phase 3d: «Adjuntar»'s sheet and the voice message's; phase 3f: the sheets that make a poll, a card,
    // an article or a checklist, and holding «Enviar».
    var attaching by remember { mutableStateOf(false) }
    var recording by remember { mutableStateOf(false) }
    var composing by remember { mutableStateOf<TGAttachKind?>(null) }
    var sending by remember { mutableStateOf<TGSendSheet?>(null) }
    val haptic = LocalHapticFeedback.current
    val attach = rememberAttach(store, { recording = true }) { composing = it }
    Column(Modifier.fillMaxWidth().tgTopLine(theme.line).padding(theme.emDp(0.4f)),
        verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
        if (conversation.draftUnsupported && conversation.editing == null) TGUnsupportedDraftNotice(store)
        if (conversation.editing == null && !conversation.draftUnsupported) conversation.unsent.firstOrNull()?.let { draft ->
            TGButton(store.t("Resume draft"), { store.conversation.resumeUnsent(draft) },
                enabled = field.text.isEmpty() && conversation.uploading == 0 && conversation.attachments.isEmpty() && conversation.replyTo == null)
        }
        TGPanelComposer(store, chat, conversation, field.text, modern = false)
        if (chat.kind == "bot" && conversation.editing == null) TGMiniAppButton(store, chat, modern = false)
        if (conversation.composesAttachments) TGAttachmentsBar(store, conversation)
        AnimatedVisibility(target != null) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (target != null) TGReplyTarget(store, chat, target, conversation.editing != null,
                    modern = false, modifier = Modifier.weight(1f))
                TGSymbolButton("x", store.t("Cancelar"), {
                    if (conversation.editing != null) store.conversation.cancelEditing() else store.conversation.reply(null)
                })
            }
        }
        if (formatting.focused) TGStickerSuggestions(store, conversation, field)
        if (theme.presentation.formatPosition == "above") TGFormatBar(store, formatting, modern = false)
        Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
            if (!conversation.savingEdit) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    writer.Button(store, chat, field.text, modern = false)
                    if (conversation.composesAttachments) TGSymbolButton("+", store.t("Adjuntar"), { attaching = true }, enabled = conversation.attachmentRoom > 0)
                }
                // Phase 3h: stickers and custom emoji (app.js stickerPicker, custom emoji first), where the cursor is.
                if (chat.isSelf && !conversation.hasContent(field.text) && conversation.editing == null) {
                    TGSymbolButton("◷", store.t("Reminders"), { store.conversation.showTool(TGMessageTool.Scheduled) })
                }
                TGSymbolButton("☺", store.t("Custom emoji") + " / " + store.t("Stickers"), {
                    store.conversation.showTool(TGMessageTool.Stickers(custom = true, at = field.selection.min))
                })
            }
            TGComposerField(store, sender, field, {
                if (!conversation.savingEdit && menu.lifted == null) {
                    field = it
                    store.conversation.edited(it.text)
                }
            }, sender?.prompt(store, chat) ?: store.t("Escribe un mensaje"), Modifier.weight(1f),
                fieldModifier = Modifier.focusRequester(focus).then(formatting.modifier),
                art = writer.observe(tgComposerArt(store, conversation, field)))
            // Holding it: without sound, for later, the messages for later (app.js sendOptions).
            val hasContent = conversation.hasContent(field.text)
            val ready = conversation.composes && sender?.state?.busy != true && !conversation.savingEdit && conversation.uploading == 0 && hasContent
            if (!hasContent && conversation.editing == null) {
                TGVideoButton(store, conversation, modern = false, secret = chat.kind == "secret") { recording = true }
            } else TGButton(if (conversation.editing == null) ">" else "✓",
                { if (ready) scope.launch { store.conversation.submit() } }, Modifier.alpha(if (ready) 1f else 0.45f),
                primary = true, label = store.t(if (conversation.editing == null) "Enviar" else "Save"), longClickLabel = store.t("More options"),
                onLongClick = {
                    if (store.conversation.prepareSendOptions(chat) && conversation.sendChoices(chat).isNotEmpty()) {
                        haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                        sending = TGSendSheet.OPTIONS
                    }
                })
        }
        if (theme.presentation.formatPosition == "below") TGFormatBar(store, formatting, modern = false)
    }
    if (attaching) {
        TGChoices(store.t("Adjuntar"), { attaching = false },
            TGAttachKind.offered(store, chat).map { kind -> TGChoice(kind.label(store)) { attach(kind) } } + TGChoice(store.t("Cancelar")) {})
    }
    if (recording) TGVoiceSheet(store, conversation, modern = false) { recording = false }
    composing?.let { kind -> TGComposeSheet(store, kind, modern = false) { composing = null } }
    TGSendSheets(store, chat, conversation, modern = false, sending) { sending = it }
}

/** The composer's text as it is replaced: the cursor after an emoji that went in (phase 3h), else at the end. */
internal fun TGConversationState.composerField(): TextFieldValue {
    val at = composerCaret?.takeIf { it.first == composerRevision }?.second?.coerceIn(0, composerText.length) ?: composerText.length
    return TextFieldValue(composerText, TextRange(at))
}

/** 5.1: answering or editing a message brings the keyboard, but only when that is chosen here: a chat whose draft
 *  answers a message used to raise the keyboard as soon as it opened (or as soon as its draft came). The answer
 *  the saved draft already has, and what the screen showed first, do not. */
@Composable
internal fun TGComposerTargetFocus(conversation: TGConversationState, focus: FocusRequester) {
    val seen = remember(conversation.peer, conversation.threadRoot) { arrayOf<Any?>(conversation.editing, conversation.replyTo) }
    LaunchedEffect(conversation.editing, conversation.replyTo) {
        val editing = conversation.editing
        val reply = conversation.replyTo
        val editStarted = editing != null && editing != seen[0]
        val replyChosen = reply != null && reply != seen[1] && reply != conversation.draftReply
        seen[0] = editing
        seen[1] = reply
        if (editStarted || replyChosen) runCatching { focus.requestFocus() }
    }
}

/** Phase 3h: the composer takes the focus (and the keyboard) when an emoji went in; not when it only comes back. */
@Composable
internal fun TGComposerFocus(conversation: TGConversationState, focus: FocusRequester) {
    val seen = remember { intArrayOf(conversation.composerFocus) }
    LaunchedEffect(conversation.composerFocus) {
        if (conversation.composerFocus != seen[0]) {
            seen[0] = conversation.composerFocus
            runCatching { focus.requestFocus() }
        }
    }
}

/** The composer's field: several lines, the panel colour, the text colour's line while focused. */
@Composable
internal fun TGComposerField(store: TGStore, sender: TGComposerSender?, value: TextFieldValue,
                             onValueChange: (TextFieldValue) -> Unit, placeholder: String, modifier: Modifier,
                             fieldModifier: Modifier, art: TGComposerArt) {
    val theme = LocalTGTheme.current
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    Row(modifier.heightIn(min = theme.presentation.buttonHeight.dp)
        .clip(theme.buttonShape).background(theme.fill(theme.panel))
        .border(1.dp, if (focused) theme.text else theme.line, theme.buttonShape),
        verticalAlignment = Alignment.CenterVertically) {
        if (sender != null) TGSendAsButton(store, sender, modern = false)
        BasicTextField(
            value = value,
            onValueChange = onValueChange,
            textStyle = theme.style(TGTextStyle.BODY).copy(textAlign = theme.presentation.composerAlign.text),
            cursorBrush = SolidColor(theme.text),
            maxLines = art.lines,
            onTextLayout = art.layout,
            interactionSource = interaction,
            visualTransformation = art.transformation,
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
            modifier = Modifier.weight(1f).then(fieldModifier).semantics { contentDescription = placeholder },
            decorationBox = { inner ->
                Box(
                    Modifier.fillMaxWidth().heightIn(min = theme.presentation.buttonHeight.dp)
                        .padding(start = if (sender == null) theme.emDp(0.6f) else 2.dp, end = theme.emDp(0.6f),
                            top = theme.emDp(0.45f), bottom = theme.emDp(0.45f)),
                    contentAlignment = theme.presentation.composerAlign.center,
                ) {
                    if (value.text.isEmpty()) Text(placeholder, style = theme.style(TGTextStyle.BODY, color = theme.muted),
                        textAlign = theme.presentation.composerAlign.text, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    art.content(inner)
                }
            },
        )
    }
}

/**
 * 4.3: «👁 Vista previa: no se marca como leído» over a chat opened from the list's «Vista previa» (Web's
 * strip); «Marcar como leído» ends the preview. [modifier] carries each design's band or glass.
 */
@Composable
internal fun TGPreviewStrip(store: TGStore, modifier: Modifier, text: TextStyle, action: TextStyle) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Text("👁 " + store.t("Preview: not marked as read"), style = text, maxLines = 2, overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f))
        Text(store.t("Mark as read"), style = action, maxLines = 1,
            modifier = Modifier.clickable(role = Role.Button) { store.conversation.endPreview() }.padding(vertical = 4.dp))
    }
}

/** 5.1: a day or «Unread messages» over a message, drawn as [TGHistoryEdge]: a heading TalkBack can jump between. */
@Composable
internal fun TGChatDivider(text: String) {
    Box(Modifier.semantics(mergeDescendants = true) { heading() }) { TGHistoryEdge(text, busy = false) }
}

/** 5.0.1: the label at the top of a chat: older messages on their way, or the beginning of the conversation. */
@Composable
internal fun TGHistoryEdge(text: String, busy: Boolean, retry: (() -> Unit)? = null) {
    val theme = LocalTGTheme.current
    val shape = if (theme.modern) androidx.compose.foundation.shape.CircleShape else androidx.compose.ui.graphics.RectangleShape
    Box(Modifier.fillMaxWidth().padding(vertical = 8.dp), contentAlignment = Alignment.Center) {
        Row(Modifier.clip(shape).background(theme.bar.copy(alpha = 0.92f))
                .then(if (theme.modern) Modifier else Modifier.border(1.dp, theme.line))
                .then(if (retry == null) Modifier else Modifier.clickable(role = Role.Button, onClick = retry))
                .padding(horizontal = 12.dp, vertical = 6.dp)
                .semantics(mergeDescendants = true) {},
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (busy) TGSpinner(color = theme.muted)
            Text(text, style = theme.style(TGTextStyle.FOOTNOTE, color = if (retry != null) theme.strong else theme.muted),
                textAlign = TextAlign.Center, maxLines = 2)
        }
    }
}

// A cached row can predate the change of time format. Keep the live switch independent of chat wallpaper/theme.
internal val LocalTGSeconds = androidx.compose.runtime.compositionLocalOf { false }

@Composable
internal fun TGMessage.displayTime(): String {
    val seconds = LocalTGSeconds.current
    val stamp = date ?: return time
    if (time.count { it == ':' } == (if (seconds) 2 else 1)) return time
    return remember(stamp, seconds) {
        java.text.SimpleDateFormat(if (seconds) "HH:mm:ss" else "HH:mm", java.util.Locale.ROOT)
            .format(java.util.Date(stamp * 1_000))
    }
}
