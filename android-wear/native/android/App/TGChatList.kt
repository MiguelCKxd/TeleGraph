// 4.0 phase 2a: the chat list on Android, with TeleGraph's look: the web interface's bar «Title
// ● En linea [≡]», its search field and framed folder tab, rows over dashed lines with «*» pinned,
// «~» muted, text ticks and square counters, sheets «+-- Title --+» with «> items», all following
// Personalization (TGTheme, TGTerminal.kt). What makes it an app: screens are layers (the list stays
// composed underneath) that follow the system's predictive back gesture, folders are pages to swipe
// between, the two swipe actions chosen in Personalization act on a row, a long press opens the chat's
// sheet or, on a pinned chat, carries it to a new place, and the floating button can be carried to any
// corner. The open chat is in TGChatView.kt (phase 2b).
@file:OptIn(ExperimentalMaterial3Api::class)

package org.tgas.nativeui

import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import android.content.Context
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.VectorConverter
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.ui.semantics.role
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.Icons
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.drag
import androidx.compose.foundation.gestures.waitForUpOrCancellation
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.PagerState
import androidx.compose.foundation.pager.PagerDefaults
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.pulltorefresh.PullToRefreshDefaults
import androidx.compose.material3.pulltorefresh.rememberPullToRefreshState
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.movableContentOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.layout
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInParent
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.onLongClick
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.text
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale
import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.roundToInt
import kotlinx.coroutines.flow.drop

/** Where the stack can go from the list. */
sealed interface TGRoute {
    /** A chat; a group with topics shows its topics (phase 3e). */
    data class Chat(val chat: TGChat) : TGRoute
    /** A topic of the forum [chat], as a chat screen. */
    data class Topic(val chat: TGChat, val topic: TGForumTopic) : TGRoute
    /** Phase 3j: the comments of the channel [chat]'s [post], as a chat screen. */
    data class Comments(val chat: TGChat, val post: Long) : TGRoute
    data object Archive : TGRoute
    /** A profile; [fromChat] when that chat's own screen opened it (no «Abrir chat» then). */
    data class Profile(val chat: TGChat, val fromChat: Boolean = false) : TGRoute
    data class Shared(val chat: TGChat, val kind: String, val tabs: List<Pair<String, String>>) : TGRoute
    /** Phase 3m: the members of a group or channel, with what the account may do there. */
    data class Members(val chat: TGChat, val info: TGCommunityInfo) : TGRoute
    data object Contacts : TGRoute
    /** Phase 3n: «Ajustes», maybe at one of its sections. */
    data class Settings(val tab: TGSettingsTab? = null) : TGRoute
    /** Phase 3o: «Dispositivos» of «Ajustes › Cuenta». */
    data object Devices : TGRoute
    /** Phase 3q: «Historias». */
    data object Stories : TGRoute
    /** Phase 3r: «Noticias». */
    data object News : TGRoute
    /** Phase 3s: «Calls», the history of calls. */
    data object Calls : TGRoute
}

/** The chat a screen is about (phase 3k: a secret chat closed from its sheet takes its screens). */
private val TGRoute.peer: Long?
    get() = when (this) {
        is TGRoute.Chat -> chat.id
        is TGRoute.Topic -> chat.id
        is TGRoute.Comments -> chat.id
        is TGRoute.Profile -> chat.id
        is TGRoute.Shared -> chat.id
        is TGRoute.Members -> chat.id
        else -> null
    }

/** One screen over the list: it slides in, and out again when it is closed or swiped back. */
@Stable
private class TGLayer(val id: Int, val route: TGRoute) : TGLayerMotion()

/** What a long press or a swipe opens: the chat's sheet, maybe straight at the mute durations. */
internal data class TGMenuRequest(val chat: TGChat, val muting: Boolean = false)

/** The web's ticks (TICKS in app.js). */
private val TICKS = mapOf("pending" to "◷", "failed" to "⚠", "sent" to "✓", "read" to "✓✓")

/** The signed-in app: the list, the screens layered over it and the floating button. */
@Composable
fun TGHome(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val chats by store.chats.state.collectAsState()
    val contacts by store.contacts.state.collectAsState()
    val forums by store.forums.state.collectAsState()
    val focus = LocalFocusManager.current
    val layers = remember { mutableStateListOf<TGLayer>() }
    var next by remember { mutableIntStateOf(0) }
    var searching by remember { mutableStateOf(false) }
    var composing by remember { mutableStateOf(false) }
    // Phase 4a: the list and the conversation side by side (TGWide.kt), as the workspace measured it.
    var wide by remember { mutableStateOf(false) }
    val sections = remember(theme.presentation.splitSections) { TGSplitSections(theme.presentation.splitSections) }
    val suspended = remember(state.account, state.revision, chats.account) { TGSplitMemory() }
    // 4.0.1: the bottom tab chosen (TGTabs.kt); the tabs on offer follow the option and the settings.
    // 5.1: after an account switch made inside the app, the new account opens on the tab that was on screen.
    var tab by remember { mutableStateOf(store.keptTab(state.account)?.let { name -> TGTab.entries.firstOrNull { it.name == name } } ?: TGTab.Chats) }
    val tabStates = rememberSaveableStateHolder()
    var requestSearch by remember(state.account) { mutableStateOf(false) }
    val movableLayers = remember { HashMap<Int, @Composable (TGLayer, (TGRoute) -> Unit, () -> Unit, Boolean) -> Unit>() }
    val tabs = TGTab.shown(store, theme)
    val shownTab = if (tab in tabs) tab else TGTab.Chats
    SideEffect { store.homeTab = shownTab.name }
    val keyboard = tgKeyboardUp()
    val unread = chats.chats.count { it.hasUnread && !it.muted }
    // A screen from the list's side; [fromMain] from the conversation's side, where a chat goes over the
    // chat instead of in its place.
    fun push(route: TGRoute, fromMain: Boolean) {
        focus.clearFocus()
        // 5.0.1: a quick double tap stacked the same screen twice, both bound to one conversation.
        val top = layers.lastOrNull { !it.closing }?.route
        if (top == route || (top is TGRoute.Chat && route is TGRoute.Chat && top.chat.id == route.chat.id)) return
        if (route is TGRoute.Chat || route is TGRoute.Topic || route is TGRoute.Comments) suspended.discard()
        if (wide && route.beside && !fromMain) layers.removeAll { it.route.beside }
        layers.add(TGLayer(next++, route))
    }
    val open: (TGRoute) -> Unit = { push(it, fromMain = false) }
    val openMain: (TGRoute) -> Unit = { push(it, fromMain = true) }
    // 5.1: a new screen starts off-screen and slides in, so the list stayed tappable beside it and a second quick tap
    // stacked another chat. The list (or a tab's base) opens nothing while a screen of its side is over it; on two
    // sides a chat still replaces the one beside.
    val openBase: (TGRoute) -> Unit = { route ->
        val covered = layers.any { !it.closing && !(wide && it.route.beside) }
        if (!covered || (wide && route.beside)) open(route)
    }
    val close: () -> Unit = { layers.lastOrNull { !it.closing }?.closing = true }
    // On two sides, a screen's «<» closes the top screen of its own side.
    val closeSide: () -> Unit = { layers.lastOrNull { !it.closing && !(wide && it.route.beside) }?.closing = true }
    val closeMain: () -> Unit = { layers.lastOrNull { !it.closing && (!wide || it.route.beside) }?.closing = true }

    LaunchedEffect(chats.account) {
        layers.clear()
        // Phase 3p: «Diseños» of Settings leads back to Settings in the new design.
        store.reopened("classic")?.let { open(TGRoute.Settings(it)) }
        // 5.1: «Usar» in a Settings screen over the list: the new account's Settings, on the same section.
            ?: (if (chats.account == state.account) store.keptSettingsTab(state.account, pushed = true) else null)
                ?.let { open(TGRoute.Settings(it)) }
    }
    LaunchedEffect(state.startupPeer, chats.loaded, chats.account) {
        store.takeStartupChat()?.let { open(TGRoute.Chat(it)) }
    }
    // Phase 3w: a tapped notice (or notification) opens its chat in place of what was on screen (app.js
    // openChat), once the list is the notice's account.
    val notices by store.notices.state.collectAsState()
    LaunchedEffect(notices.opening, chats.account) {
        val opening = notices.opening ?: return@LaunchedEffect
        if (opening.account != chats.account) return@LaunchedEffect
        store.notices.opened()
        if (!wide) layers.clear()
        tab = TGTab.Chats
        open(TGRoute.Chat(opening.chat))
    }
    // 4.0.1: back on another tab's base goes to the chats, as Telegram.
    BackHandler(enabled = layers.isEmpty() && !searching && shownTab != TGTab.Chats) { tab = TGTab.Chats }
    BackHandler(enabled = searching && layers.isEmpty()) {
        store.chats.clearSearch()
        focus.clearFocus()
    }
    // The system's back gesture drags the top screen with the finger (Android 14+ shows it live).
    TGBackGesture(layers)

    TGWindowWorkspace(store, modern = false, openMain = { open(TGRoute.Chat(it)) }) {
        val windows by store.windows.state.collectAsState()
        val viewport = LocalTGWindowWidth.current
        val hasDetail = layers.any { it.route.beside }
        val room = LocalTGWindowWide.current &&
            !(tgListCoversAll(windows.sideWidth, viewport, tgTextScale()) && hasDetail)
        val section = layers.asReversed().firstNotNullOfOrNull { it.route.section } ?: shownTab
        val allowed = sections.allows(section.name.lowercase())
        // Keep both panes mounted for the commit in which close captures the last keystrokes.
        // On the next frame the single section has no hidden conversation or stale layers.
        val parking = wide && hasDetail && (!allowed || (windows.layout == "single" && section != TGTab.Chats))
        val nowWide = room && allowed
        SideEffect {
            suspended.validate(chats, state)
            wide = nowWide
            if (parking) {
                val target = layers.asReversed().firstNotNullOfOrNull { if (it.closing) null else it.route.splitTarget }
                suspended.park(target, chats, store)
                layers.removeAll { it.route.beside }
            } else if (nowWide && !hasDetail) {
                suspended.take(chats, store)?.let { target ->
                    open(when {
                        target.topic != null -> TGRoute.Topic(target.chat, target.topic)
                        target.post != null -> TGRoute.Comments(target.chat, target.post)
                        else -> TGRoute.Chat(target.chat)
                    })
                }
            }
        }
        // The newest chat screen holds the conversation; one under it waits until it has gone.
        val talking = layers.lastOrNull { it.route is TGRoute.Chat || it.route is TGRoute.Topic || it.route is TGRoute.Comments }?.id
        val screen: @Composable (TGRoute, (TGRoute) -> Unit, () -> Unit) -> Unit = { route, open, close ->
            when (route) {
                is TGRoute.Chat -> if (forums.isForum(chats.chat(route.chat.id) ?: route.chat)) {
                    TGForumScreen(store, chats, route.chat, open, close)
                } else TGTextLinksProvider(store, { open(TGRoute.Chat(it)) }) { TGChatScreen(store, chats, route.chat, open, close) }
                is TGRoute.Topic -> TGTextLinksProvider(store, { open(TGRoute.Chat(it)) }) {
                    TGChatScreen(store, chats, route.chat, open, close, route.topic)
                }
                is TGRoute.Comments -> TGTextLinksProvider(store, { open(TGRoute.Chat(it)) }) {
                    TGChatScreen(store, chats, route.chat, open, close, comments = route.post)
                }
                is TGRoute.Profile -> TGProfileScreen(store, chats, route.chat, open, close, route.fromChat)
                is TGRoute.Shared -> CompositionLocalProvider(
                    LocalTGGalleryNavigation provides { target -> open(target.classicRoute) },
                ) { TGSharedScreen(store, route.chat, route.kind, route.tabs, close) }
                is TGRoute.Members -> TGMembersScreen(store, chats, route.chat, route.info, open, close)
                TGRoute.Archive -> TGChatListScreen(store, state, chats, archive = true, open = open, close = close,
                    compose = { composing = true }, onSearching = {})
                TGRoute.Contacts -> TGContactsScreen(store, chats, open, close)
                is TGRoute.Settings -> TGSettingsScreen(store, route.tab, { chat, message ->
                    open(TGRoute.Chat(chat))
                    store.launch { store.conversation.jumpWhenOpen(chat.id, message) }
                }, { open(TGRoute.Devices) }, close)
                TGRoute.Devices -> TGDevicesScreen(store, modern = false, close)
                TGRoute.Stories -> TGStoriesScreen(store, modern = false, { chat, profile ->
                    open(if (profile) TGRoute.Profile(chat) else TGRoute.Chat(chat))
                }, close)
                TGRoute.News -> TGNewsScreen(store, modern = false, { chat, message ->
                    open(TGRoute.Chat(chat))
                    store.launch { store.conversation.jumpWhenOpen(chat.id, message) }
                }, close)
                TGRoute.Calls -> TGCallsScreen(store, modern = false, { open(TGRoute.Chat(it)) }, close,
                    openProfile = { open(TGRoute.Profile(it)) })
            }
        }
        // 5.1: turning, folding or dragging the list over the window switched between one and two sides and
        // composed every screen again in its new place (scroll, fields and loaded messages lost). Each screen
        // and the tab's base are movable content now: they move to the other layout with their state.
        val latestScreen by rememberUpdatedState(screen)
        val latestTalking by rememberUpdatedState(talking)
        fun layerContent(id: Int) = movableLayers.getOrPut(id) {
            movableContentOf { layer: TGLayer, go: (TGRoute) -> Unit, shut: () -> Unit, covered: Boolean ->
                TGLayerView(layer, onGone = { layers.remove(layer) }, covered = covered) {
                    // 5.1.1: also whether another screen covers it (back is then that screen's, not the chat's search).
                    CompositionLocalProvider(LocalTGChatActive provides (layer.id == latestTalking), LocalTGChatCovered provides covered) {
                        latestScreen(layer.route, go, shut)
                    }
                }
            }
        }
        SideEffect { movableLayers.keys.retainAll(layers.mapTo(HashSet()) { it.id }) }
        // The screens of one side over [base] (the list, or the empty side): it slides away under the top one.
        val stack: @Composable (List<TGLayer>, (TGRoute) -> Unit, () -> Unit, @Composable () -> Unit) -> Unit =
            { pane, go, shut, base ->
                val paneTop = pane.lastOrNull()
                TGPaneBase(paneTop, 0.22f, base)
                pane.forEach { layer ->
                    key(layer.id) {
                        val covered = paneTop?.covered == true && layer !== paneTop
                        layerContent(layer.id)(layer, go, shut, covered)
                    }
                }
                TGPaneTransitionShield(paneTop)
            }
        val list: @Composable () -> Unit = {
            TGChatListScreen(store, state, chats, archive = false, open = openBase, close = null,
                compose = { composing = true }, onSearching = { searching = it }, requestSearch = requestSearch,
                searched = { requestSearch = false })
        }
        // 4.0.1: the bottom tabs: over the base of a tab, without a search or the keyboard up.
        val atRoot = if (nowWide) layers.none { !it.route.beside } else layers.isEmpty()
        val showsBar = tabs.isNotEmpty() && atRoot && !searching && !keyboard
        val sectionSwipe = rememberTGSectionSwipe(store, state, tabs, shownTab,
            showsBar && layers.isEmpty() && !composing && windows.items.isEmpty() && !windows.listing) {
            if (layers.isEmpty() && !composing && (tab.takeIf { it in tabs } ?: TGTab.Chats) == shownTab) tab = it
        }
        var measuredBar by remember { mutableStateOf(0.dp) }
        // 5.1: the room left for the bar snapped between none and its height, so the list's end and the floating
        // button jumped while the bar slid; it follows the bar with the theme's spring (none with animations off).
        val barSpace by animateDpAsState(if (showsBar) tgTabBarSpace(modern = false, measuredBar) else 0.dp, theme.spring(), label = "bar")
        // The tab's base: the list, or the screen the tab names, without its «<».
        val root: @Composable () -> Unit = {
            val route = when (shownTab) {
                TGTab.Chats -> null
                TGTab.Contacts -> TGRoute.Contacts
                TGTab.Calls -> TGRoute.Calls
                TGTab.Stories -> TGRoute.Stories
                TGTab.News -> TGRoute.News
                TGTab.Settings -> TGRoute.Settings()
            }
            Box(Modifier.fillMaxSize().padding(bottom = barSpace)
                .tgSectionSwipe(sectionSwipe.takeIf { route != null })) {
                if (route == null) CompositionLocalProvider(LocalTGSectionSwipe provides sectionSwipe) { list() }
                // 5.1: each tab keeps its scroll and fields (key(shownTab) threw them away); the models stay in the store.
                else CompositionLocalProvider(LocalTGTabRoot provides true) { tabStates.SaveableStateProvider(shownTab) { screen(route, openBase) {} } }
            }
        }
        val latestRoot by rememberUpdatedState(root)
        val movableRoot = remember { movableContentOf { latestRoot() } }
        val bar: @Composable () -> Unit = {
            TGTabBarHost(store, showsBar, tabs, shownTab, unread, modern = false, onHeight = { measuredBar = it },
                search = { tab = TGTab.Chats; requestSearch = true }) { tab = it }
        }
        val fab = shownTab == TGTab.Chats && !searching
        if (nowWide || parking) {
            TGWideSplit(store, modern = false, side = {
                val sideLayers = layers.filterNot { it.route.beside }
                stack(sideLayers, open, closeSide, movableRoot)
                if (LocalTGTheme.current.floatingButton) {
                    Box(Modifier.fillMaxSize().padding(bottom = barSpace)) {
                        TGFloatingButton(store.t("Nuevo chat"), store.t("Move to next corner"), visible = sideLayers.isEmpty() && fab) { composing = true }
                    }
                }
                bar()
            }, main = {
                stack(layers.filter { it.route.beside }, openMain, closeMain) { TGWidePlaceholder(store, modern = false) }
            })
        } else {
            stack(layers, open, close, movableRoot)
            if (LocalTGTheme.current.floatingButton) {
                Box(Modifier.fillMaxSize().padding(bottom = barSpace)) {
                    TGFloatingButton(store.t("Nuevo chat"), store.t("Move to next corner"), visible = layers.isEmpty() && fab) { composing = true }
                }
            }
            bar()
        }
        TGDownloadsHost(store, modern = false)
        // Phase 3s: the call on now, over every screen.
        TGCallLayer(store, modern = false)
    }
    if (composing) {
        TGNewChatSheet(store, onDismiss = { composing = false }) { chat ->
            composing = false
            open(TGRoute.Chat(chat))
        }
    }
    // The forms of the contacts (phase 3b); once one has gone, the chat or the profile it leads to.
    contacts.form?.let { form ->
        key(form) {
            TGContactFormSheet(store, form, modern = false) {
                store.contacts.show(null)
                store.contacts.takeOpening()?.let { open(if (it.profile) TGRoute.Profile(it.chat) else TGRoute.Chat(it.chat)) }
            }
        }
    }
    // The chat that receives forwarded messages or contact cards (phase 3c).
    val sharing by store.sharing.state.collectAsState()
    sharing.request?.let { request ->
        key(request) { TGShareSheet(store, chats, request, modern = false) { store.sharing.cancel() } }
    }
    // Phase 3k: a secret chat's key and a chat's export, over any screen. A secret chat closed from its sheet
    // takes its screens with it.
    TGSecretHost(store, modern = false)
    TGExportHost(store, modern = false)
    TGWallpaperHost(store, modern = false)
    TGNotificationsHost(store, modern = false)
    TGTelegramPanelHost(store, modern = false) { chat, topic, profile ->
        open(when { profile -> TGRoute.Profile(chat); topic != null -> TGRoute.Topic(chat, topic); else -> TGRoute.Chat(chat) })
    }
    TGCallSheets(store, modern = false) { open(TGRoute.Profile(it)) }
    val secrets by store.secrets.state.collectAsState()
    LaunchedEffect(secrets.endings) {
        val ended = secrets.ended ?: return@LaunchedEffect
        suspended.discard(ended)
        layers.forEach { if (it.route.peer == ended) it.closing = true }
    }
}

@Composable
private fun TGLayerView(layer: TGLayer, onGone: () -> Unit, covered: Boolean = false,
                        content: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    layer.Animate(onGone)
    // 5.1: mirrored in RTL: the screen comes in from, and is swiped back to, the left.
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    Box(
        Modifier
            .fillMaxSize()
            .graphicsLayer {
                layer.width = size.width
                translationX = tgLayerShift(size.width, layer.gone, rtl)
                shadowElevation = 18.dp.toPx()
            }
            .tgBackground(theme)
            // Touches stop at this layer: the list underneath is not tapped through it.
            .pointerInput(Unit) { awaitPointerEventScope { while (true) awaitPointerEvent() } }
            .tgCovered(covered)
    ) {
        content()
        TGLeavingShield(layer)
    }
}

/** Phase 4b: a screen under another that covers it whole: TalkBack does not reach it (it read the list's rows
 *  under the open chat); while the one over it slides, it is there again. */
internal fun Modifier.tgCovered(covered: Boolean): Modifier = if (covered) clearAndSetSemantics {} else this

/** The background picture chosen in Personalization (or phase 3l: [name], one of its pictures a chat kept),
 *  veiled by the palette (the web's backdrop()). */
@Composable
internal fun TGBackdrop(store: TGStore, name: String? = null) {
    val theme = LocalTGTheme.current
    val picture = name ?: theme.picture
    if (picture.isEmpty()) return
    val image = key(store.client, picture) {
        rememberTGImage(pictureCache) { store.client.resource("/background", mapOf("name" to picture)) }
    }
    image?.let {
        Image(it, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        Box(Modifier.fillMaxSize().background(theme.background.copy(alpha = theme.dim / 100f)))
    }
}

// ---- the list

@Composable
private fun TGChatListScreen(
    store: TGStore,
    state: TGState,
    chats: TGChatsState,
    archive: Boolean,
    open: (TGRoute) -> Unit,
    close: (() -> Unit)?,
    compose: () -> Unit,
    onSearching: (Boolean) -> Unit,
    requestSearch: Boolean = false,
    searched: () -> Unit = {},
) {
    val scope = rememberCoroutineScope()
    // 5.1: a chat's sheet or question left open across an account switch acted on the other account's chat.
    var menu by remember(chats.account) { mutableStateOf<TGMenuRequest?>(null) }
    var listMenu by remember { mutableStateOf(false) }
    var focused by remember { mutableStateOf(false) }
    val selection = remember(chats.account, archive) { TGListSelection() }
    // Adjacent pages are warm. Only the open folder may ask Telegram for non-members.
    val unjoined = rememberFolderUnjoined(store, chats, archive)
    val tabs = remember(chats.account, state.revision, archive) { TGFolderTabActions(store) }
    val premium = state.accounts.firstOrNull { it.key == chats.account }?.premium == true
    val section = if (archive) "archived" else "chats"
    val query = if (archive) chats.archiveQuery else chats.query
    val changeQuery: (String) -> Unit = if (archive) store.chats::searchArchive else store.chats::search
    val searchFocus = androidx.compose.ui.platform.LocalFocusManager.current
    val keyboard = androidx.compose.ui.platform.LocalSoftwareKeyboardController.current
    fun openResult(route: TGRoute) {
        if (route is TGRoute.Chat) {
            store.chats.rememberSearch(query, section)
            // Measure a result in the chat's own viewport, without the search keyboard covering the message.
            if (focused) {
                searchFocus.clearFocus()
                keyboard?.hide()
            }
        }
        open(route)
    }
    // Phase 3j: «Clear history», «Leave» or «Delete chat» asked for in a chat's sheet.
    var ending by remember(chats.account) { mutableStateOf<TGEnding?>(null) }
    if (archive) {
        // 5.1: an archive that could not be loaded (offline) stayed on «Cargando...» for good; it asks again, each
        // time a little later, while it is open.
        LaunchedEffect(Unit) {
            var wait = 2_000L
            while (true) {
                store.chats.loadArchived()
                if (store.chats.state.value.archived != null) break
                delay(wait)
                wait = (wait * 2).coerceAtMost(30_000L)
            }
        }
        DisposableEffect(Unit) { onDispose { store.chats.closeArchive() } }
    }
    val searching = !archive && (focused || chats.query.isNotBlank() || chats.filters.active)
    LaunchedEffect(searching) { onSearching(searching) }
    // 5.1: one scroll position per folder (and one for the search), kept here: cancelling a search rebuilt the
    // folder's rows from the top.
    val positions = remember(chats.account, archive) { HashMap<Any, LazyListState>() }
    fun position(id: Any?): LazyListState = positions.getOrPut(id ?: "all") { LazyListState() }
    val theme = LocalTGTheme.current
    val searchField = remember { FocusRequester() }
    val controls = if (!archive && (theme.presentation.headerLeft.isNotBlank() || theme.presentation.headerRight.isNotBlank())) {
        tgHeaderControls(store, selection, { searchField.requestFocus() }, compose, { open(TGRoute.Chat(it)) }) { action ->
            when (action) {
                TGHeaderAction.Contacts -> open(TGRoute.Contacts)
                TGHeaderAction.Calls -> open(TGRoute.Calls)
                TGHeaderAction.Stories -> open(TGRoute.Stories)
                TGHeaderAction.News -> open(TGRoute.News)
                TGHeaderAction.Archive -> open(TGRoute.Archive)
                TGHeaderAction.Settings -> open(TGRoute.Settings())
                else -> Unit
            }
        }
    } else null
    val storyFeed = rememberTGListStories(store, chats, position(chats.folder),
        !archive && !searching && !selection.active && !selection.editing, modern = false,
        open = { chat, profile -> open(if (profile) TGRoute.Profile(chat) else TGRoute.Chat(chat)) }, menu = { menu = TGMenuRequest(it) })
    val pinnedHeader = tgPinnedHeader(theme, chats, position(chats.folder),
        !archive && !searching && theme.presentation.pinnedBackground, !selection.active)

    CompositionLocalProvider(LocalTGListStories provides storyFeed) {
        Box(Modifier.fillMaxSize()) {
            TGBackdrop(store)
            Column(Modifier.fillMaxSize()) {
                val barTheme = if (pinnedHeader) theme.copy(presentation = theme.presentation.copy(panelColor = theme.pinnedColor)) else theme
                CompositionLocalProvider(LocalTGTheme.chat(barTheme)) {
                    TGBar {
                        if (close != null) TGSymbolButton("<", store.t("Volver"), close)
                        if (controls != null && !selection.active) TGHeaderButtons(store, controls, leading = true)
                        TGBarTitle(if (archive) store.t("Archivados") else state.listHeading(store, theme),
                            labelStore = store, status = if (archive) null else state.listHeadingStatus(theme), listHeader = true)
                        if (!archive) {
                            val compactStatus = LocalTGWindowWidth.current in 1..359 && LocalDensity.current.fontScale >= 1.5f
                            TGConnectionStatus(store, state.connection, compact = compactStatus) { scope.launch { store.chats.reconnect() } }
                            if (controls != null && !selection.active) TGHeaderButtons(store, controls, leading = false)
                            if (selection.editing) {
                                TGSymbolButton("✓", store.t("Listo"), { selection.editing = false })
                            } else if (theme.presentation.primaryAction == "compose" && controls?.contains(TGHeaderAction.Compose) != true) {
                                TGSymbolButton("✎", store.t("Nuevo chat"), compose)
                                TGSymbolButton("⋯", store.t("More options"), { listMenu = true })
                            } else TGSymbolButton("≡", store.t("More options"), { listMenu = true })
                        }
                    }
                    TGExpandedStoryFaces(store)
                    LaunchedEffect(requestSearch) {
                        if (requestSearch) {
                            searchField.requestFocus()
                            searched()
                        }
                    }
                    TGSearchBox(store, query, changeQuery, { store.chats.rememberSearch(query, section) }, searchField) { active ->
                        if (focused && !active) store.chats.rememberSearch(query, section)
                        focused = active
                    }
                }
                chats.account?.let { account ->
                    TGSelectionBar(store, selection, { chats.rows(archive) }, account, modern = false)
                    if (searching && !archive) TGGlobalFilterBar(store, chats, modern = false)
                    if (focused && query.isEmpty() && (archive || !chats.filters.active)) TGRecentChatSearch(store, account, section, modern = false, search = changeQuery) { openResult(TGRoute.Chat(it)) }
                }
                val ids = chats.folderIds
                // Folders can arrive after the initial list. Keep the same «All» page and its rows.
                if (!archive && chats.query.isBlank() && !chats.filters.active) {
                    val pager = rememberPagerState(initialPage = ids.indexOf(chats.folder).coerceAtLeast(0)) { ids.size }
                    if (chats.folders.isNotEmpty()) {
                        TGSyncFolderPager(store, chats.folder, ids, pager)
                        CompositionLocalProvider(LocalTGTheme.chat(barTheme)) {
                            TGFolderStrip(store, chats, tabs, modern = false, premium, !selection.active && !searching) {
                                TGFolderTabs(store, chats, pager, tabs, premium, !selection.active && !searching) {
                                    scope.launch { pager.tgSelectFolder(it, theme) }
                                }
                            }
                        }
                    }
                    TGFolderPages(pager, ids, selection.active, searching, tabs.editing,
                        blocked = !tabs.enabled || tabs.menu != null || ending != null || selection.foldersFor != null || menu != null || listMenu) { page ->
                        val id = ids.getOrNull(page)
                        val pageChats = chats.forPage(id)
                        TGChatRows(store, state, pageChats, pageChats.pageRows(id), archive, ::openResult, selection,
                            position(id), unjoined.takeIf { chats.folder == id }, hidePinned = searching) { menu = it }
                    }
                } else {
                    TGChatRows(store, state, chats, chats.rows(archive = archive), archive, ::openResult, selection,
                        position(if (archive) null else "search"), null, hidePinned = true) { menu = it }
                }
            }
        }
    }
    menu?.let { request -> TGChatMenu(store, request, onDismiss = { menu = null }, open = open, select = { selection.toggle(request.chat.id) },
        folders = { selection.foldersFor = listOf(request.chat.id) }, ask = { ending = it }) }
    ending?.let { asked -> TGEndingQuestion(store, asked, modern = false, scope = scope, onDismiss = { ending = null }) }
    if (listMenu) TGListMenu(store, open, compose, onDismiss = { listMenu = false })
}

/** The search field under the bar (`.search`), always there as on the web. */
@Composable
private fun TGSearchBox(store: TGStore, query: String, changeQuery: (String) -> Unit, submit: () -> Unit, focus: FocusRequester, onFocus: (Boolean) -> Unit) {
    val theme = LocalTGTheme.current
    Box(
        Modifier
            .fillMaxWidth()
            .tgPanel(theme)
            .tgSeparator(theme, "solid", color = theme.line)
            .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.5f)),
    ) {
        TGInput(query, changeQuery, Modifier.focusRequester(focus).onFocusChanged { onFocus(it.isFocused) },
            placeholder = store.t("Buscar"), action = ImeAction.Search, onAction = submit,
            trailing = if (query.isEmpty()) null else {
                {
                    Text("×", style = theme.small(1.2f, theme.muted), modifier = Modifier
                        .clickable(role = Role.Button, onClickLabel = store.t("Cerrar")) { changeQuery("") }
                        .padding(horizontal = 6.dp))
                }
            })
    }
}

/** An activity notification or a change of selection does not change folder membership
 * or pin order. Keep the filtered rows for the lifetime of this pager page. */
@Composable
internal fun TGChatsState.pageRows(id: Long?): List<TGChat> =
    remember(chats, folders, id, query, localPins, unreadOnly) { rows(folderId = id) }

/** The archive row, unread filter and tags must describe the page already following the
 * finger. Waiting for the committed folder makes the incoming list jump on release. */
@Composable
internal fun TGChatsState.forPage(id: Long?): TGChatsState =
    remember(this, id) { if (id == folder) this else selecting(id) }

internal suspend fun PagerState.tgSelectFolder(index: Int, theme: TGTheme) {
    if (index !in 0 until pageCount) return
    if (theme.reduceMotion) scrollToPage(index) else animateScrollToPage(index, animationSpec = theme.spring())
}

/** The first draw only needs the selected folder. Warm the neighbours independently,
 * without rebuilding the pager or delaying a swipe already in progress. */
@Composable
internal fun TGFolderPages(pager: PagerState, ids: List<Long?>, selecting: Boolean, searching: Boolean,
                           reordering: Boolean, blocked: Boolean, rows: @Composable (Int) -> Unit) {
    val multiple = ids.size > 1
    val theme = LocalTGTheme.current
    val sections = LocalTGSectionSwipe.current.takeUnless { blocked || selecting || searching || reordering }
    val mode = tgFolderSwipeMode(theme.presentation.chatSwipeMode, multiple || sections != null, searching)
    val scroll = multiple && !blocked && !reordering && (mode == "actions" || (!selecting && !searching))
    var preload by remember(pager, multiple) { mutableStateOf(!multiple) }
    if (multiple) LaunchedEffect(pager) {
        withFrameNanos { }
        preload = true
    }
    HorizontalPager(pager, Modifier.fillMaxSize(), key = { ids.getOrNull(it) ?: -1L },
        userScrollEnabled = scroll, beyondViewportPageCount = 1,
        flingBehavior = PagerDefaults.flingBehavior(pager, snapAnimationSpec = theme.spring())) { page ->
        if (preload || page == pager.currentPage || pager.isScrollInProgress || pager.currentPageOffsetFraction != 0f) {
            // The archive and search results use the normal row actions outside this pager.
            CompositionLocalProvider(LocalTGFolderSwipe provides if (reordering) "folders" else mode) {
                Box(Modifier.fillMaxSize().tgSectionSwipe(sections, pager, ids, page)) { rows(page) }
            }
        }
    }
}

/** A folder can also be chosen with a long press on «Chats», without leaving this page. Publish
 * only settled pages so an intervening page on the way there cannot undo that choice. */
@Composable
internal fun TGSyncFolderPager(store: TGStore, folder: Long?, ids: List<Long?>, pager: PagerState) {
    val theme = LocalTGTheme.current
    // Keep observing gestures even when a finger interrupts the animation from the menu.
    // The restored page is not a gesture. The selected folder below takes precedence.
    LaunchedEffect(pager, ids) {
        snapshotFlow { pager.settledPage to pager.isScrollInProgress }.drop(1).collect { (page, scrolling) ->
            if (!scrolling && page in ids.indices) store.chats.selectFolder(ids[page])
        }
    }
    LaunchedEffect(pager, ids, folder) {
        val target = ids.indexOf(folder).coerceAtLeast(0)
        if (target != pager.currentPage) {
            pager.tgSelectFolder(target, theme)
        }
    }
}

@Composable
internal fun TGFolderCount(badge: TGFolderBadge, modern: Boolean) {
    val unread = badge.count
    if (unread <= 0) return
    val theme = LocalTGTheme.current
    val color = if (!badge.active) theme.muted else theme.modernBadge
    if (modern) {
        Box(Modifier.clip(CircleShape).tgBadge(theme, color, badge.active).sizeIn(minWidth = 18.dp, minHeight = 18.dp)
            .padding(horizontal = 5.dp), contentAlignment = Alignment.Center) {
            Text(unread.toString(), style = theme.style(TGTextStyle.CAPTION, bold = true, color = theme.background), maxLines = 1)
        }
    } else Text(unread.toString(), style = theme.small(0.75f, theme.background, bold = true), maxLines = 1,
        modifier = Modifier.tgBadge(theme, color, badge.active).padding(horizontal = 4.dp))
}

/** The folders (`.tabs`): the chosen one is framed in the text colour, and the frame follows the
 *  finger while the pages are swiped. */
@Composable
private fun TGFolderTabs(store: TGStore, chats: TGChatsState, pager: PagerState, tabs: TGFolderTabActions,
                         premium: Boolean, selectable: Boolean, select: (Int) -> Unit) {
    val theme = LocalTGTheme.current
    val badges = remember(chats.folders, chats.chats, chats.archived) { tgFolderBadges(chats) }
    val folders = remember(chats.folders) { chats.folderIds.map { id -> chats.folders.firstOrNull { it.id == id } } }
    val scroll = rememberScrollState()
    val bounds = remember(chats.folderIds) { mutableStateMapOf<Int, Triple<Int, Int, Int>>() }  // x, width, height in px
    val density = LocalDensity.current
    // 5.1: in right-to-left layouts the frame was drawn mirrored, over another folder, and the strip scrolled the
    // wrong way; tabs are measured from the strip itself, the frame placed where they are and the scroll mirrored.
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    var stripWidth by remember { mutableIntStateOf(0) }
    // Position callbacks run after composition. Make the measured offset an effect key
    // so the selected tab also scrolls into view on first display and after a reorder.
    val page = pager.currentPage
    val target = bounds[page]?.let { (x, width, _) ->
        val margin = with(density) { 24.dp.roundToPx() }
        (if (rtl) stripWidth - x - width - margin else x - margin).coerceAtLeast(0)
    }
    LaunchedEffect(page, target, theme.reduceMotion) {
        if (target != null) {
            if (theme.reduceMotion) scroll.scrollTo(target) else scroll.animateScrollTo(target)
        }
    }
    Box(
        Modifier
            .fillMaxWidth()
            .tgPanel(theme)
            .tgSeparator(theme, "solid", color = theme.line)
            .horizontalScroll(scroll)
            .padding(horizontal = theme.emDp(0.5f), vertical = theme.emDp(0.3f)),
    ) {
        // Position and resize the frame during layout. Only a change of selected
        // page affects the labels and counts, not every fraction of the swipe.
        Box(Modifier.matchParentSize().layout { measurable, limits ->
            val position = (pager.currentPage + pager.currentPageOffsetFraction).coerceIn(0f, folders.lastIndex.toFloat())
            val from = floor(position).toInt()
            val fraction = position - from
            val a = bounds[from]
            if (a == null) layout(limits.maxWidth, limits.maxHeight) {}
            else {
                val b = bounds[from + 1] ?: a
                val x = a.first + (b.first - a.first) * fraction
                val width = a.second + (b.second - a.second) * fraction
                val frame = measurable.measure(Constraints.fixed(width.roundToInt(), a.third))
                layout(limits.maxWidth, limits.maxHeight) { frame.place(x.roundToInt(), 0) }
            }
        }.border(1.dp, theme.text, theme.buttonShape))
        Row(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
            folders.forEachIndexed { index, folder ->
                val on = pager.currentPage == index
                Box(
                    Modifier
                        .onGloballyPositioned { tab ->
                            val box = tab.parentLayoutCoordinates?.parentLayoutCoordinates
                            if (box != null) stripWidth = box.size.width
                            val x = box?.localPositionOf(tab, Offset.Zero)?.x ?: tab.positionInParent().x
                            bounds[index] = Triple(x.roundToInt(), tab.size.width, tab.size.height)
                        }
                        .heightIn(min = max(theme.presentation.buttonHeight.toFloat(), theme.em * 2.25f).dp)
                        .clip(theme.buttonShape)
                        // 5.1: TalkBack said which folder is open.
                        .semantics { selected = on }
                        .combinedClickable(role = Role.Tab, onClick = { select(index) },
                            onLongClickLabel = store.t("More options"),
                            onLongClick = if (selectable && tabs.enabled) ({ tabs.menu = folder?.id ?: 0L }) else null)
                        .padding(horizontal = theme.emDp(0.6f)),
                    contentAlignment = Alignment.Center,
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                        TGInlineLabel(store, folder?.title ?: store.t("Todos los chats"), folder?.emoji.orEmpty(),
                            style = theme.style(TGTextStyle.BODY, bold = on, color = if (on) theme.title else theme.muted, brush = if (on) theme.titleBrush else null), maxLines = 1)
                        folder?.let { badges[it.id] }?.let { TGFolderCount(it, modern = false) }
                    }
                    TGFolderTabMenu(store, chats, tabs, folder, premium)
                }
            }
        }
    }
}

/**
 * The list's menu (≡): the archive, Saved Messages, reconnecting and «Diseños», which turns the sheet
 * into the designs to choose («[x]» marks the one in use).
 */
@Composable
private fun TGListMenu(store: TGStore, open: (TGRoute) -> Unit, compose: () -> Unit, onDismiss: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: the work ran in the sheet's own scope and was cancelled with it once the sheet had gone (a design, a
    // reconnection or Saved Messages could stop halfway); it runs in the store's, as chatTools already does.
    val finish: (suspend () -> Unit) -> Unit = { work ->
        scope.launch { sheet.hide() }.invokeOnCompletion { onDismiss() }
        store.launch(work)
    }
    var choosingDesign by remember { mutableStateOf(false) }
    TGSheet(onDismiss, sheet, store.state.value.listHeading(store, theme)) {
        if (choosingDesign) {
            TGDesign.BUILTIN.forEach { design ->
                TGSheetItem((if (design.id == theme.design) "[x] " else "[ ] ") + store.t(design.name)) {
                    finish { if (design.id != theme.design) store.setDesign(design.id) }
                }
            }
        } else {
            TGClassicActions(theme.presentation.menu(TGActionMenu.Chats)) {
                // Without the floating button («Botón flotante» off) and without «✎», a new chat starts here.
                if (!theme.floatingButton && theme.presentation.primaryAction != "compose") {
                    row("new_chat").item(store.t("Nuevo chat")) { finish { compose() } }
                }
                // 4.0.1: what the bottom tabs already open leaves the menu.
                val tabs = TGTab.shown(store, theme)
                if (TGTab.Contacts !in tabs) row("contacts").item(store.t("Contactos")) { finish { open(TGRoute.Contacts) } }
                // Once this sheet has gone: two sheets cannot rise at once.
                row("new_group").item(store.t("Nuevo grupo")) { finish { delay(250); store.contacts.show(TGContactForm.Community(channel = false)) } }
                row("new_channel").item(store.t("New channel")) { finish { delay(250); store.contacts.show(TGContactForm.Community(channel = true)) } }
                row("archive").item(store.t("Archivados")) { finish { open(TGRoute.Archive) } }
                // 5.1.1 (2): the archive's row, hidden from its own menu, comes back from here (as in Telegram).
                if (!theme.presentation.archiveRow) row("show_archive").item(store.t("Show archived chats")) { finish { store.showArchiveRow(true) } }
                // 4.2: with every tab hidden the bar is gone, so they come back from here (only when one is hidden).
                if (theme.tabBar && TGHiddenTabs.names.isNotEmpty()) row("show_tabs").item(store.t("Show hidden tabs")) { finish { TGHiddenTabs.set(emptySet()) } }
                row("windows").item(store.t("Windows")) { finish { store.windows.listing(true) } }
                if (TGTab.News !in tabs) row("news").item(store.t("Noticias")) { finish { open(TGRoute.News) } }
                if (store.calls.historyOn && TGTab.Calls !in tabs) row("calls").item(store.t("Calls")) { finish { open(TGRoute.Calls) } }
                if ("stories" !in store.state.value.featuresOff && TGTab.Stories !in tabs) row("stories").item(store.t("Stories")) { finish { open(TGRoute.Stories) } }
                row("downloads").item(store.t("Descargas")) { finish { delay(250); store.downloads.show() } }
                row("saved").item(store.t("Saved Messages")) { finish { store.chats.savedMessages()?.let { open(TGRoute.Chat(it)) } } }
                row("reconnect").item(store.t("Reconnect")) { finish { store.chats.reconnect() } }
                if (TGTab.Settings !in tabs) row("settings").item(store.t("Ajustes")) { finish { open(TGRoute.Settings()) } }
                row("designs").item(store.t("Diseños")) { choosingDesign = true }
            }
        }
        TGSheetItem(store.t("Cancelar")) { finish {} }
    }
}

@Composable
private fun TGChatRows(
    store: TGStore,
    state: TGState,
    chats: TGChatsState,
    rows: List<TGChat>,
    archive: Boolean,
    open: (TGRoute) -> Unit,
    selection: TGListSelection,
    list: LazyListState,
    unjoined: TGFolderUnjoinedModel?,
    hidePinned: Boolean = false,
    menu: (TGMenuRequest) -> Unit,
) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    // 5.1: a row's gesture is set up once per chat id; it read the rows, pins, actions and chat of that moment and
    // carried a pin with stale positions or opened a menu with old data. It reads the latest ones.
    val latestRows by rememberUpdatedState(rows)
    val latestOpen by rememberUpdatedState(open)
    val latestMenu by rememberUpdatedState(menu)
    var refreshing by remember { mutableStateOf(false) }
    var dragging by remember { mutableStateOf<Long?>(null) }
    var pressed by remember { mutableStateOf<Long?>(null) }
    var offset by remember { mutableFloatStateOf(0f) }
    var rowPx by remember { mutableFloatStateOf(1f) }
    val searching = chats.query.isNotBlank() || chats.filters.active
    val pinned = rows.indexOfFirst { !it.pinned }.let { if (it < 0) rows.size else it }
    val from = dragging?.let { peer -> rows.indexOfFirst { it.id == peer } } ?: -1
    // Position changes every frame. Rebuild the list only when crossing a row boundary.
    val steps by remember(from, rowPx, pinned) {
        derivedStateOf { if (from < 0) 0 else (offset / rowPx).roundToInt().coerceIn(-from, max(0, pinned - 1 - from)) }
    }
    val shown = remember(rows, dragging, steps) {
        val peer = dragging
        if (peer != null && steps != 0) TGChats.reordered(rows, peer, steps) else rows
    }
    val latestPinned by rememberUpdatedState(pinned)
    // The list keeps its place by key: when the first rows change order (a pin carried down, a new
    // message on top) it would follow the old first row down. At the top, the top stays in view.
    val atTop by remember(list) { derivedStateOf { list.firstVisibleItemIndex == 0 && list.firstVisibleItemScrollOffset == 0 } }
    // 5.1.1 (2): the archive row counts as the first row, so showing it again from the menu at the top brings it
    // into view instead of opening above the first chat.
    val archiveItem = !archive && !chats.unreadOnly && chats.folder == null && chats.archiveSummary.shown && theme.presentation.archiveRow && !searching &&
        !selection.active
    val first = remember(list) { TGFirstRow() }
    // The archive summary may arrive a frame after the chats. Place rows at their new
    // positions together instead of springing through the newly inserted archive row.
    val insertingArchive = archiveItem && first.id != Long.MIN_VALUE
    val firstId = if (archiveItem) Long.MIN_VALUE else shown.firstOrNull()?.id
    if (firstId != first.id) {
        if (atTop && first.id != null) list.requestScrollToItem(0)
        first.id = firstId
    }
    val pull = rememberPullToRefreshState()
    val feed = LocalTGListStories.current
    TGListStoryPull(list, pull)

    PullToRefreshBox(
        isRefreshing = refreshing,
        // 5.1: a failed or cancelled refresh left the pull spinner turning for good; it always stops now.
        // 5.1: in the archive the pull reloaded the main list and left the archive as it was.
        onRefresh = { feed?.refresh?.invoke(); scope.launch { refreshing = true; try { if (archive) store.chats.loadArchived() else store.chats.refresh() } finally { refreshing = false } } },
        modifier = Modifier.fillMaxSize(),
        state = pull,
        indicator = {
            PullToRefreshDefaults.Indicator(pull, refreshing, Modifier.align(Alignment.TopCenter),
                containerColor = theme.panel, color = theme.strong)
        },
    ) {
        LazyColumn(Modifier.fillMaxSize().tgPinnedGroup(theme, list,
                if (hidePinned || searching || archive) 0 else pinned + if (archiveItem) 1 else 0), state = list) {
            // 5.1: a search with no chat of the list said «No hay chats.» over Telegram's own results; it says nothing
            // when those follow, and «Sin resultados.» for a single letter.
            val query = if (archive) chats.archiveQuery else chats.query
            if (rows.isEmpty() && (archive || !chats.filters.accepts(query))) item("empty") {
                val loading = if (archive) chats.archived == null else !chats.loaded && state.connection != "offline"
                Box(Modifier.fillMaxWidth().height(120.dp)) {
                    TGEmpty(store.t(if (loading) "Cargando..." else if (!archive && chats.filters.active)
                        "Enter two characters or select a media type." else if (query.isNotBlank()) "Sin resultados." else "No hay chats."), busy = loading)
                }
            }
            // 5.1: the archive with news, as a row over «Todos los chats» (as in Telegram), while nothing is searched
            // or chosen.
            // 5.1.1 (2): unless it was hidden: held, the row offers to hide it, and the list's menu shows it again, as
            // Telegram does.
            if (archiveItem) {
                item("archive", contentType = "archive") {
                    var archiveMenu by remember { mutableStateOf(false) }
                    Box(Modifier.animateItem(fadeInSpec = null, fadeOutSpec = null)) {
                        TGArchiveRow(store, chats.archiveSummary, Modifier.combinedClickable(
                            onClickLabel = store.t("Archivados"), onLongClickLabel = store.t("Hide archived chats"),
                            onLongClick = { archiveMenu = true },
                            onClick = { open(TGRoute.Archive) }))
                        TGPlainDropdown(archiveMenu, { archiveMenu = false }) {
                            item(store.t("Hide archived chats")) { store.showArchiveRow(false) }
                        }
                    }
                }
            }
            items(shown, key = { it.id }, contentType = { "chat" }) { chat ->
                val carried = chat.id == dragging
                val selecting = selection.active
                val canDrag = chat.pinned && !searching && !selecting
                val latestChat by rememberUpdatedState(chat)
                Box(
                    (if (carried) Modifier.zIndex(1f) else Modifier.animateItem(fadeInSpec = null, fadeOutSpec = null,
                        placementSpec = if (insertingArchive) null else theme.spring()))
                ) {
                    TGSwipeRow(store, chat, enabled = dragging == null && !selection.active, menu = menu, folders = { selection.foldersFor = listOf(it.id) }, profile = { open(TGRoute.Profile(it)) }) { perform ->
                        TGChatRowView(
                            store, chat, typing = chats.typing(chat.id), doing = chats.activity(chat.id, store::t),
                            tags = if (theme.folderTags) chats.tags(chat.id) else emptyList(),
                            showMainApp = !selecting && chat.mainApp,
                            lifted = carried, pressed = pressed == chat.id || chat.id in selection.ids,
                            modifier = Modifier
                                .graphicsLayer { if (carried) translationY = offset - steps * rowPx }
                                .semantics(mergeDescendants = true) {
                                    if (!selecting) customActions = buildList {
                                        fun action(label: String, run: () -> Unit) {
                                            add(CustomAccessibilityAction(store.t(label)) { run(); true })
                                        }
                                        action(if (chat.hasUnread) "Marcar como leido" else "Marcar como no leido") { perform("read") }
                                        action(if (chat.archived) "Desarchivar" else "Archivar") { perform("archive") }
                                        action(if (chat.pinned) "Desfijar" else "Fijar") { perform("pin") }
                                        action(if (chat.muted) "Activar sonido" else "Silenciar") { perform("mute") }
                                        if (canDrag && rows.firstOrNull()?.id != chat.id) {
                                            action("Move pin up") { scope.launch { store.chats.movePin(chat, -1) } }
                                        }
                                        if (canDrag && rows.getOrNull(pinned - 1)?.id != chat.id) {
                                            action("Move pin down") { scope.launch { store.chats.movePin(chat, 1) } }
                                        }
                                    }
                                    if (selecting) selected = chat.id in selection.ids
                                    onClick(store.t(if (selecting) "Select" else "Abrir chat")) {
                                        if (selecting) selection.toggle(chat.id) else open(TGRoute.Chat(chat))
                                        true
                                    }
                                    onLongClick(store.t("More options")) { menu(TGMenuRequest(chat)); true }
                                }
                                .pointerInput(chat.id, canDrag, selecting) {
                                    // 5.1: a row that left mid-gesture (the chat unpinned or archived meanwhile, a search begun) kept the carried
                                    // pin hanging and its highlight on; both are let go with it.
                                    try {
                                        awaitEachGesture {
                                            val down = awaitFirstDown()
                                            var cancelled = false
                                            // The selection colour shows once the finger rests (not while flinging past).
                                            var up = withTimeoutOrNull(90) {
                                                waitForUpOrCancellation().also { if (it == null) cancelled = true }
                                            }
                                            if (!cancelled && up == null) {
                                                pressed = chat.id
                                                up = withTimeoutOrNull(viewConfiguration.longPressTimeoutMillis - 90) {
                                                    waitForUpOrCancellation().also { if (it == null) cancelled = true }
                                                }
                                            }
                                            if (cancelled) {
                                                pressed = null
                                                return@awaitEachGesture
                                            }
                                            if (up != null) {
                                                up.consume()
                                                pressed = null
                                                if (selecting) selection.toggle(chat.id) else latestOpen(TGRoute.Chat(latestChat))
                                                return@awaitEachGesture
                                            }
                                            pressed = null
                                            haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                                            if (selecting) { selection.toggle(chat.id); return@awaitEachGesture }
                                            if (!canDrag) {
                                                latestMenu(TGMenuRequest(latestChat))
                                                return@awaitEachGesture
                                            }
                                            rowPx = list.layoutInfo.visibleItemsInfo.firstOrNull { it.key == chat.id }?.size?.toFloat()
                                                ?.takeIf { it > 0f } ?: size.height.toFloat().coerceAtLeast(1f)
                                            val step = rowPx
                                            dragging = chat.id
                                            offset = 0f
                                            var moved = 0f
                                            var single = true
                                            val released = drag(down.id) { change ->
                                                single = single && change.id == down.id && currentEvent.changes.size == 1
                                                val delta = change.positionChange().y
                                                offset += delta
                                                moved = max(moved, abs(offset))
                                                change.consume()
                                            }
                                            if (!released || !single) {
                                                dragging = null
                                                offset = 0f
                                                return@awaitEachGesture
                                            }
                                            val index = latestRows.indexOfFirst { it.id == chat.id }
                                            val count = if (index < 0) 0 else (offset / step).roundToInt()
                                                .coerceIn(-index, max(0, latestPinned - 1 - index))
                                            if (count != 0) scope.launch { store.chats.movePin(latestChat, count) }
                                            dragging = null
                                            offset = 0f
                                            if (count == 0 && moved < 12.dp.toPx()) latestMenu(TGMenuRequest(latestChat))
                                        }
                                    } finally {
                                        if (dragging == chat.id) { dragging = null; offset = 0f }
                                        if (pressed == chat.id) pressed = null
                                    }
                                },
                        )
                    }
                }
            }
            // 4.3 (punto 18): the open shared folder's chats you are not in, with «Join».
            if (unjoined != null && !archive && !searching && !chats.unreadOnly) tgFolderUnjoined(store, chats, unjoined, modern = false,
                join = { peer -> scope.launch { unjoined.join(peer, store) } },
                open = { peer -> open(TGRoute.Chat(peer.chat)) })
            if (!archive && chats.filters.accepts(chats.query)) {
                item("global-title") { TGSectionTitle(store.t("Search in Telegram")) }
                val found = chats.global
                when {
                    chats.searchError != null && found == null -> item("global-failed") { TGGlobalNext(store, chats, modern = false) }
                    found == null -> item("global-wait") {
                        Box(Modifier.fillMaxWidth().height(64.dp)) { TGEmpty("", busy = true) }
                    }
                    found.chats.isEmpty() && found.messages.isEmpty() -> item("global-none") {
                        Box(Modifier.fillMaxWidth().height(64.dp)) { TGEmpty(store.t("Sin resultados.")) }
                    }
                    else -> {
                        items(found.chats, key = { "g-${it.id}" }, contentType = { "chat" }) { chat ->
                            TGChatRowView(store, chat, typing = false, compact = true,
                                modifier = Modifier.clickable { if (selection.active) selection.toggle(chat.id) else open(TGRoute.Chat(chat)) })
                        }
                        items(found.messages, key = { "m-${it.peer}-${it.id}" }, contentType = { "found" }) { item ->
                            val chat = TGChat(id = item.peer, name = item.name, preview = item.text, date = item.date, previewEmoji = item.emoji)
                            TGChatRowView(store, chat, typing = false, modifier = Modifier.clickable {
                                if (selection.active) selection.toggle(chat.id)
                                else tgOpenGlobalMessage(store, chats, item) { open(it.classicRoute) }
                            })
                        }
                    }
                }
                if (found != null && (found.next.isNotBlank() || chats.searchError != null))
                    item("global-cursor/${found.next}") { TGGlobalNext(store, chats, modern = false) }
            }
            item("room") { Spacer(Modifier.height(96.dp)) }  // the floating button never hides the last row
        }
    }
}

/** The first row's id the list was last composed with (not state: it changes nothing on screen). */
private class TGFirstRow { var id: Long? = null }

/** The two swipe actions of Personalization («Al deslizar un chat hacia la derecha / izquierda»):
 *  the row follows the finger over the action's name and springs back once it is done. */
@Composable
private fun TGSwipeRow(store: TGStore, chat: TGChat, enabled: Boolean, menu: (TGMenuRequest) -> Unit,
                       folders: (TGChat) -> Unit, profile: (TGChat) -> Unit, content: @Composable ((String) -> Unit) -> Unit) {
    val current by rememberUpdatedState(chat)
    val perform: (String) -> Unit = { action ->
        val row = current
        // 5.1: the work ran in the row's own scope; archiving takes the row out of the list at once, which cancelled
        // the call to Telegram halfway and the chat came back. It runs in the store's, as the chat's sheet does.
        when (action) {
            "read" -> store.launch { if (row.hasUnread) store.chats.markRead(row) else store.chats.markUnread(row) }
            "archive" -> store.launch { store.chats.archive(row, !row.archived) }
            "pin" -> store.launch { store.chats.pin(row, !row.pinned) }
            "mute" -> if (row.muted) store.launch { store.chats.mute(row, false) } else menu(TGMenuRequest(row, muting = true))
            "folders" -> folders(row)
            "profile" -> profile(row)
            "none" -> Unit
            else -> menu(TGMenuRequest(row))
        }
    }
    TGChatSwipe(store, chat, enabled, perform) { content(perform) }
}

/** One chat (`.row`): photo, name, typing or online, ticks and time over the last message (or the
 *  draft in red), «*» pinned, «~» muted and the counter. */
@Composable
fun TGChatRowView(store: TGStore, chat: TGChat, typing: Boolean, modifier: Modifier = Modifier, compact: Boolean = false,
                  lifted: Boolean = false, pressed: Boolean = false,
                  /** 4.0.1: what someone is doing there («escribiendo…»), said instead of the last message. */
                  doing: String? = null,
                  /** 4.0.1: «Etiquetas de carpetas»: the folders the chat is in. */
                  tags: List<TGFolder> = emptyList(), showMainApp: Boolean = false) {
    // 5.1.1: the text fits the size and the lines chosen (the picker's compact rows keep the list's text).
    val base = LocalTGTheme.current
    val avatarSize = if (compact) base.classicListAvatar else base.modernListAvatar
    val theme = if (compact) base else base.listRowTheme
    val look = theme.presentation
    val largeText = LocalDensity.current.fontScale >= 1.3f
    val lift by animateFloatAsState(if (lifted) 1f else 0f, theme.spring(), label = "lift")
    // 5.1.1: the marks, ticks and tags inside the row read the row's scaled text too.
    CompositionLocalProvider(LocalTGTheme.chat(theme)) {
    Row(
        modifier
            .fillMaxWidth()
            .heightIn(min = if (compact) look.rowHeight.dp else theme.modernRowHeight)
            .graphicsLayer {
                scaleX = 1f + 0.02f * lift
                scaleY = 1f + 0.02f * lift
                shadowElevation = 10.dp.toPx() * lift
            }
            .background(if (lifted || pressed) theme.selected else Color.Transparent)
            .tgChatSeparator(theme, if (look.separatorInset > 0) look.separatorInset.dp
                else if (look.listAvatars) avatarSize + theme.emDp(1.3f) else theme.emDp(0.7f))
            .padding(horizontal = theme.emDp(0.7f), vertical = 2.dp * look.listScale),
        horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f)),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (look.listAvatars) TGListStoryAvatar(store, chat) {
            TGChatAvatar(store, chat, avatarSize, online = theme.listActivity && chat.online)
        }
        Column(Modifier.weight(1f)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = look.listNameAlign.arrangement) {
                    // 5.1: a secret chat is told from the normal one with the same person, as in Telegram.
                    if (chat.kind == "secret") {
                        Icon(Icons.Filled.Lock, store.t("Secret chat"), tint = theme.strong,
                            modifier = Modifier.padding(end = theme.emDp(0.3f)).size(theme.emDp(0.8f)))
                    }
                    TGVerificationIcon(store, chat.verificationIcon)
                    val peerTitle = when {
                        chat.isSelf -> null
                        chat.kind == "secret" -> theme.strong
                        else -> theme.peer(store.peerPalette.apply(chat.peerStyle)).nameColor(theme.dark)
                    }
                    TGInlineLabel(store, if (chat.isSelf) store.t("Saved Messages") else chat.name, chat.nameEmoji, chat.emojiStatus,
                        style = theme.style(TGTextStyle.BODY, color = peerTitle ?: theme.title,
                            brush = if (peerTitle == null) theme.titleBrush else null).copy(fontWeight = theme.titleWeight,
                        fontSize = theme.sized(look.nameFontSize, theme.ems(1f)), textAlign = look.listNameAlign.text),
                        maxLines = if (largeText) Int.MAX_VALUE else 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false))
                    TGClassicNameMarks(store, chat)
                }
                // 4.0.1: the action goes in place of the last message and online is a dot on the photo; «●» stays
                // after the name when the list has no photos.
                val activity = when {
                    !theme.listActivity -> null
                    typing && doing == null -> "···"
                    chat.online && !look.listAvatars -> "●"
                    else -> null
                }
                if (activity != null) {
                    Text(activity, style = theme.small(0.85f, theme.strong), modifier = Modifier.padding(start = theme.emDp(0.5f))
                        .semantics { contentDescription = store.t(if (typing) "Typing…" else "Online") })
                }
                TICKS[chat.status]?.let { tick ->
                    Text(tick, style = theme.small(0.8f, when (chat.status) {
                        "read" -> theme.strong
                        "failed" -> theme.danger
                        else -> theme.muted
                    }).copy(letterSpacing = if (chat.status == "failed") 0.sp else (-0.15f * theme.em * 0.8f).sp),
                        // Phase 4b: TalkBack hears what went wrong, not marks; sent and read go unsaid, as in the chat.
                        modifier = Modifier.padding(start = theme.emDp(0.3f)).clearAndSetSemantics {
                            if (chat.status == "pending" || chat.status == "failed") {
                                text = AnnotatedString(store.t(if (chat.status == "failed") "No enviado" else "Pendiente de envio"))
                            }
                        })
                }
                if (look.listTimes) {
                    Text(TGChatTime.short(chat.date), style = theme.small(0.8f, theme.secondary, brush = theme.secondaryBrush)
                        .copy(fontSize = theme.sized(look.metadataFontSize, theme.ems(0.8f))),
                        modifier = Modifier.padding(start = theme.emDp(0.5f)))
                }
            }
            if (!compact) Row(Modifier.fillMaxWidth().padding(top = theme.emDp(0.15f)), verticalAlignment = Alignment.CenterVertically) {
                val excerpt = remember(chat.preview, chat.previewEmoji, chat.previewFormats) { chat.excerpt() }
                Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = look.listPreviewAlign.arrangement) {
                    if ((!theme.listActivity || doing == null) && chat.draft.isEmpty()) TGListThumbnail(store, chat, 18.dp * look.listScale)
                    TGInlineLabel(store,
                        when {
                            theme.listActivity && doing != null -> buildAnnotatedString {
                                withStyle(SpanStyle(color = theme.strong)) { append(doing) }
                            }
                            chat.draft.isNotEmpty() -> buildAnnotatedString {
                                withStyle(SpanStyle(color = theme.danger)) { append(store.t("Draft") + ": " + chat.draft) }
                            }
                            else -> buildAnnotatedString {
                                if (chat.out && chat.preview.isNotEmpty()) append(store.t("Tu") + ": ")
                                // 5.1: «Ana: …» in groups, as in Telegram.
                                else chat.previewAuthor?.let { author -> withStyle(SpanStyle(color = theme.text)) { append("$author: ") } }
                                append(excerpt.styled(theme.secondary, theme.controlStrong))
                            }
                        },
                        emoji = if ((theme.listActivity && doing != null)) emptyList() else if (chat.draft.isNotEmpty()) chat.draftEmoji else excerpt.emoji,
                        style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush)
                            .copy(fontSize = theme.sized(look.previewFontSize, theme.ems(1f)), textAlign = look.listPreviewAlign.text),
                        // 5.1.1 (2): with the chat's folder tags, they take the last of the lines, as in Telegram.
                        maxLines = if (largeText) Int.MAX_VALUE else look.listPreviewLines(tags.isNotEmpty()), overflow = TextOverflow.Ellipsis,
                                minLines = if (largeText) 1 else look.listPreviewLines(tags.isNotEmpty()), modifier = Modifier.weight(1f, fill = look.listPreviewAlign == TGContentAlign.Auto),
                    )
                }
                val flags = (if (chat.pinned) "*" else "") + (if (chat.muted) "~" else "")
                if (flags.isNotEmpty()) {
                    // Phase 4b: TalkBack said «Fijar» and «Silenciar», what to do and not what is; the row's actions say it.
                    Text(flags, style = theme.style(TGTextStyle.BODY, color = theme.muted), modifier = Modifier.padding(start = theme.emDp(0.5f))
                        .clearAndSetSemantics {})
                }
                if (showMainApp) TGMainAppShortcut(store, chat, modern = false)
                // 5.1: unread reactions and @-mentions before the counter, as in Telegram.
                if (look.listBadges && chat.pollVotes > 0) {
                    Text("✓" + chat.pollVotes.coerceAtMost(999), style = theme.small(0.85f, theme.background, bold = true),
                        modifier = Modifier.padding(start = theme.emDp(0.4f)).tgBadge(theme, theme.badge)
                            .padding(horizontal = theme.emDp(0.3f)).clearAndSetSemantics {
                                contentDescription = store.t("Unread poll votes") + " · " + chat.pollVotes
                            })
                }
                if (look.listBadges && chat.reactions > 0) {
                    Text("♥", style = theme.small(0.85f, theme.background, bold = true), modifier = Modifier
                        .padding(start = theme.emDp(0.5f))
                        .background(theme.danger)
                        .padding(horizontal = theme.emDp(0.4f))
                        .clearAndSetSemantics { contentDescription = store.t("Unread reactions") })
                }
                if (look.listBadges && chat.mentions > 0) {
                    Text("@", style = theme.small(0.85f, theme.background, bold = true), modifier = Modifier
                        .padding(start = theme.emDp(0.5f))
                        .tgBadge(theme, theme.badge)
                        .padding(horizontal = theme.emDp(0.4f))
                        .clearAndSetSemantics { contentDescription = store.t("Unread mentions") })
                }
                val count = if (chat.unread > 0) (if (chat.unread > 999) "999+" else chat.unread.toString()) else if (chat.unreadMark) "•" else ""
                if (look.listBadges && count.isNotEmpty()) {
                    Text(count, style = theme.small(0.85f, theme.background, bold = true), modifier = Modifier
                        .padding(start = theme.emDp(0.5f))
                        .tgBadge(theme, if (chat.muted) theme.muted else theme.badge, !chat.muted)
                        .padding(horizontal = theme.emDp(0.4f))
                        .clearAndSetSemantics { contentDescription = tgUnreadLabel(chat, store::t) })
                }
            }
            if (tags.isNotEmpty()) store.TGFolderTags(tags, modern = false)
        }
    }
    }
}

/** 5.1: Telegram's marks after a name, in Clásico's terms: «✓» for verified, and SCAM or FAKE framed in red. */
@Composable
private fun TGClassicNameMarks(store: TGStore, chat: TGChat) {
    val theme = LocalTGTheme.current
    if (chat.verified) {
        Text("✓", style = theme.small(0.85f, theme.strong, bold = true), modifier = Modifier
            .padding(start = theme.emDp(0.3f))
            .clearAndSetSemantics { contentDescription = store.t("Verified") })
    }
    if (chat.scam || chat.fake) {
        val word = store.t(if (chat.scam) "Scam" else "Fake")
        Text(word.uppercase(), style = theme.small(0.65f, theme.danger, bold = true), maxLines = 1, modifier = Modifier
            .padding(start = theme.emDp(0.3f))
            .border(1.dp, theme.danger)
            .padding(horizontal = 3.dp)
            .clearAndSetSemantics { contentDescription = word })
    }
}

/** 5.1: the archive's row at the top of the list: its box, «Archivados» and how many archived chats have news (grey
 *  when they are all muted). */
@Composable
private fun TGArchiveRow(store: TGStore, summary: TGArchiveSummary, modifier: Modifier = Modifier) {
    val base = LocalTGTheme.current
    // 5.1.1: the same text as the chats' rows; the photo and the room around it follow only the size.
    val avatarSize = base.modernListAvatar
    val theme = base.listRowTheme
    val look = theme.presentation
    val count = if (summary.chats > 999) "999+" else summary.chats.toString()
    val spoken = if (summary.chats == 1) store.t("1 chat") else store.t("%d chats").replace("%d", summary.chats.toString())
    Row(
        modifier
            .fillMaxWidth()
            .heightIn(min = theme.modernRowHeight)
            .tgChatSeparator(theme, if (look.separatorInset > 0) look.separatorInset.dp
                else if (look.listAvatars) avatarSize + theme.emDp(1.3f) else theme.emDp(0.7f))
            .padding(horizontal = theme.emDp(0.7f), vertical = 2.dp * look.listScale)
            .semantics(mergeDescendants = true) { role = Role.Button },
        horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f)),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (look.listAvatars) {
            val side = avatarSize
            Box(Modifier.size(side).clip(CircleShape).background(theme.muted), contentAlignment = Alignment.Center) {
                Icon(TGModernIcons.Archive, null, tint = theme.background, modifier = Modifier.size(side * 0.45f))
            }
        }
        Text(store.t("Archivados"), style = theme.style(TGTextStyle.BODY, color = theme.title, brush = theme.titleBrush).copy(fontWeight = theme.titleWeight),
            maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
        if (summary.chats > 0) {
            Text(count, style = theme.small(0.85f, theme.background, bold = true), modifier = Modifier
                .tgBadge(theme, if (summary.unmuted) theme.badge else theme.muted, summary.unmuted)
                .padding(horizontal = theme.emDp(0.4f))
                .clearAndSetSemantics { contentDescription = spoken })
        }
    }
}

/** Compact contact pickers keep Clásico's em-based size. The main list and the archive
 *  use the same Telegram dimensions in both designs, independent of the selected typeface. */
internal val TGTheme.classicListAvatar: Dp
    get() = if (presentation.avatarSize > 0 && presentation.avatarScale == 1f) presentation.avatarSize.dp
            else emDp(2.3f * presentation.listScale * presentation.avatarScale)

/** 4.0.1: «en línea» on a chat's photo: a green dot ringed with the list's background, as Telegram draws it. */
@Composable
internal fun TGOnlineDot(size: Dp, ring: Color, label: String, modifier: Modifier = Modifier) {
    val side = maxOf(13.dp, size * 0.32f)
    Box(modifier.size(side).semantics { contentDescription = label }
        .clip(CircleShape).background(ring).padding(maxOf(2.dp, side * 0.14f))
        .clip(CircleShape).background(Color(0xFF33C759)))
}

/** 4.0.1: «Etiquetas de carpetas»: the folders a chat is in, each in its colour (none: the muted one), under the row.
 *  Classic writes them as terminal tags («[Trabajo]»); Modern as Telegram's small rounded labels. */
@Composable
internal fun TGStore.TGFolderTags(tags: List<TGFolder>, modern: Boolean) {
    val theme = LocalTGTheme.current
    val k = theme.listText
    Row(Modifier.fillMaxWidth().padding(top = 2.dp * k).semantics(mergeDescendants = true) {},
        horizontalArrangement = Arrangement.spacedBy(if (modern) 4.dp * k else theme.emDp(0.35f))) {
        tags.forEach { folder ->
            val color = folder.color?.let { Color(TGFolder.tagColors[it]) } ?: theme.muted
            if (modern) {
                // 5.1.1 (2): the labels follow the row's text, so they fit any «Tamaño de los chats».
                TGInlineLabel(this@TGFolderTags, folder.tag, folder.emoji, style = theme.style(TGTextStyle.CAPTION, bold = true, color = color).copy(fontSize = (11 * k).sp),
                    maxLines = 1, matchEmojiSize = true, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false).clip(RoundedCornerShape(4.dp * k)).background(color.copy(alpha = 0.14f))
                        .padding(horizontal = 5.dp * k, vertical = 1.dp * k))
            } else {
                TGInlineLabel(this@TGFolderTags, "[" + folder.tag + "]", folder.emoji.map { it.copy(at = it.at + 1) },
                    style = theme.small(0.75f, color), maxLines = 1, matchEmojiSize = true, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false))
            }
        }
    }
}

/** The chat's photo (/avatar, with «Button corners») over its initials in a circle on Telegram's
 *  gradient while it loads or when there is none, as the web's avatar(). */
@Composable
fun TGChatAvatar(store: TGStore, chat: TGChat, size: Dp, online: Boolean = false) {
    val theme = LocalTGTheme.current
    val (top, bottom) = if (chat.isSelf) "#72d5fd" to "#2a9ef1"
        else TGChat.PALETTE[chat.palette(LocalTGTheme.current.presentation.peerColors)]
    val image = if (chat.isSelf) null else rememberTGAvatar(store, chat)
    Box(Modifier.size(size)) {
        Box(
            Modifier.size(size).clip(if (image != null) theme.buttonShape else CircleShape)
                .then(if (image == null) Modifier.background(Brush.verticalGradient(listOf(TGTheme.hex(top), TGTheme.hex(bottom)))) else Modifier),
            contentAlignment = Alignment.Center,
        ) {
            if (chat.isSelf) Icon(TGModernIcons.Bookmark, null, tint = Color.White, modifier = Modifier.size(size * 0.45f))
            else if (image != null) Image(image, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
            else Text(remember(chat.name) { chat.initials }, style = theme.style(TGTextStyle.BODY, color = Color.White)
                // A share of the circle, not of the text size: large text does not spill out of it.
                .copy(fontWeight = FontWeight.SemiBold, fontSize = with(LocalDensity.current) { (size * 0.36f).toSp() }), maxLines = 1)
        }
        if (online && !chat.isSelf) TGOnlineDot(size, theme.background, store.t("Online"), Modifier.align(Alignment.BottomEnd))
    }
}

// ---- the chat's sheet

/** A long press: «+-- Chat --+», its last message, then «> actions» (mute leads to its durations). */
@Composable
internal fun TGChatMenu(store: TGStore, request: TGMenuRequest, onDismiss: () -> Unit, open: (TGRoute) -> Unit,
                        select: () -> Unit = {}, folders: () -> Unit = {}, ask: (TGEnding) -> Unit = {}) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val chat = request.chat
    var muting by remember { mutableStateOf(request.muting) }
    // A cancelled hide (including disposal on account switch) must never launch a call or export.
    val owner = remember(store, chat.id) { store.chats.state.value.account }
    val visit = remember(store, chat.id) { store.state.value.revision }
    var dismissing by remember(store, chat.id) { mutableStateOf(false) }
    fun current() = store.state.value.let {
        owner != null && it.account == owner && it.revision == visit && !it.locked && !it.verifying && it.stage == TGStage.READY
    }
    fun afterDismiss(action: () -> Unit) {
        if (dismissing || !current()) return
        dismissing = true
        scope.launch {
            try {
                sheet.hide()
                onDismiss()
                if (current()) action()
            } finally { dismissing = false }
        }
    }
    // Immediate operations must survive removal of their own row.
    val finish: (suspend () -> Unit) -> Unit = { work ->
        if (!dismissing && current()) {
            dismissing = true
            scope.launch {
                try { sheet.hide(); onDismiss() } finally { dismissing = false }
            }
            store.launch { if (current()) work() }
        }
    }
    @Composable fun menu() {
        TGListMenuPreview(store, chat, modern = false) {
            if (chat.preview.isNotEmpty()) {
                TGMessage(chat, store, Modifier.fillMaxWidth().clickable(role = Role.Button, onClickLabel = store.t("Abrir chat")) {
                    finish { open(TGRoute.Chat(chat)) }
                }.padding(horizontal = theme.emDp(0.4f), vertical = theme.emDp(0.3f)))
            }
        }
        AnimatedContent(muting, transitionSpec = { fadeIn(theme.spring()) togetherWith fadeOut(theme.spring()) },
            label = "menu") { durations ->
            Column(if (request.muting) Modifier.verticalScroll(rememberScrollState()) else Modifier) {
                if (durations) {
                    listOf("For 1 hour" to 3600L, "For 8 hours" to 8 * 3600L, "For 1 day" to 86400L,
                        "For 7 days" to 7 * 86400L, "Forever" to null).forEach { (label, seconds) ->
                        TGSheetItem(store.t(label)) { finish { store.chats.mute(chat, true, seconds) } }
                    }
                    TGSheetItem(store.t("Cancelar")) { if (request.muting) finish {} else muting = false }
                } else {
                    TGClassicActions(theme.presentation.menu(TGActionMenu.Chat)) {
                        row("select").item(store.t("Select")) { onDismiss(); select() }
                        // 4.3: Web's «Vista previa»: the chat opens without marking it as read.
                        row("preview").item(store.t("Preview")) {
                            afterDismiss { store.conversation.previewNext = chat.id; open(TGRoute.Chat(chat)) }
                        }
                        // 4.3: the chat's messages for later, over the chat once it is open.
                        if (chat.kind != "secret") row("scheduled").item(store.t("Scheduled messages")) {
                            afterDismiss { store.conversation.scheduledNext = chat.id; open(TGRoute.Chat(chat)) }
                        }
                        row("folder").item(store.t("Add to folder")) { onDismiss(); folders() }
                        row("read").item(store.t(if (chat.hasUnread) "Marcar como leido" else "Marcar como no leido")) {
                            finish { if (chat.hasUnread) store.chats.markRead(chat) else store.chats.markUnread(chat) }
                        }
                        row("pin").item(store.t(if (chat.pinned) "Desfijar" else "Fijar")) { finish { store.chats.pin(chat, !chat.pinned) } }
                        row("mute").item(store.t(if (chat.muted) "Activar sonido" else "Silenciar")) {
                            if (chat.muted) finish { store.chats.mute(chat, false) } else muting = true
                        }
                        row("archive").item(store.t(if (chat.archived) "Desarchivar" else "Archivar")) {
                            finish { store.chats.archive(chat, !chat.archived) }
                        }
                        if (chat.pinned) {
                            row("move_up").item(store.t("Move pin up")) { finish { store.chats.movePin(chat, -1) } }
                            row("move_down").item(store.t("Move pin down")) { finish { store.chats.movePin(chat, 1) } }
                        }
                        // Phase 3k: a secret chat with this person, a secret chat's key, or exporting the chat; each
                        // once this sheet has gone.
                        store.chatTools(chat) { open(TGRoute.Chat(it)) }.forEach { tool ->
                            row(tool.menuId(chat)).item(tool.title(modern = false)) {
                                afterDismiss { store.launch { if (current()) tool.work() } }
                            }
                        }
                        // Phase 3j: «Clear history», «Leave» or «Delete chat»: the question rises once this sheet has gone.
                        store.endings(chat).forEach { (label, ending) ->
                            row(if (ending.clear) "clear" else "delete").item(store.t(label), danger = true) {
                                afterDismiss { ask(ending) }
                            }
                        }
                    }
                    TGSheetItem(store.t("Cancelar")) { finish {} }
                }
            }
        }
    }
    if (request.muting) {
        TGSheet(onDismiss, sheet, chat.name) { menu() }
    } else {
        // Let long titles and previews scroll with the actions, even in landscape.
        TGSheet(onDismiss, sheet, null) {
            BoxWithConstraints {
                val outside = (LocalConfiguration.current.screenHeightDp * 0.5f).dp
                val limit = (maxHeight - outside).coerceAtLeast(48.dp)
                Column(Modifier.heightIn(max = limit).verticalScroll(rememberScrollState())) {
                    TGSheetTitle(chat.name)
                    menu()
                }
            }
        }
    }
}

/** A message as the web draws it without bubbles (`.msg`): sender and time over the text, own
 *  messages marked with a line at their start (phase 2b brings the conversation itself). */
@Composable
private fun TGMessage(chat: TGChat, store: TGStore, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    // «Burbujas»: the message in its bubble with «Bubble corners»; off, the web's plain line.
    val bubble = theme.chatShape(chat.out, modern = false)
    Column(
        modifier
            .fillMaxWidth()
            .then(if (theme.bubbles) Modifier.clip(bubble).tgChatBubble(theme, chat.out, if (chat.out) theme.bubbleOut ?: theme.selected else theme.bubbleIn ?: theme.panel).tgTailInset(bubble) else Modifier)
            .drawBehind {
                if (chat.out && !theme.bubbles) drawLine(theme.line, Offset(1.dp.toPx(), 0f), Offset(1.dp.toPx(), size.height), strokeWidth = 2.dp.toPx())
            }
            .padding(horizontal = theme.emDp(0.45f), vertical = theme.emDp(0.35f)),
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f))) {
            Text(if (chat.out) store.t("Tú") else chat.name, style = theme.small(0.82f,
                if (chat.out) theme.title else theme.peer(chat.peerStyle).nameColor(theme.dark) ?: theme.title, bold = true,
                brush = if (chat.out || theme.peer(chat.peerStyle).nameColor(theme.dark) == null) theme.titleBrush else null),
                maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false))
            Text(TGChatTime.clock(chat.date), style = theme.small(0.82f, theme.metadataInk(chat.out) ?: theme.muted, brush = theme.metadataBrush(chat.out)))
        }
        TGInlineLabel(store, chat.preview, chat.previewEmoji, style = theme.messageBody(theme.bubbleInk(chat.out) ?: theme.text, chat.out))
    }
}

// ---- new chat and the floating button

/** «Nuevo chat»: an @username or an international phone, then the chat opens over the list. */
@Composable
private fun TGNewChatSheet(store: TGStore, onDismiss: () -> Unit, open: (TGChat) -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var value by remember { mutableStateOf(TextFieldValue("@", TextRange(1))) }  // typing goes after the @
    var busy by remember { mutableStateOf(false) }
    val focus = remember { FocusRequester() }
    val ready = value.text.trim().length >= 2 && !busy
    val go: () -> Unit = {
        if (ready) {
            busy = true
            scope.launch {
                val chat = store.chats.resolve(value.text)
                busy = false
                if (chat != null) {
                    sheet.hide()
                    open(chat)
                }
            }
        }
    }
    TGSheet(onDismiss, sheet, store.t("Nuevo chat")) {
        LaunchedEffect(Unit) { delay(250); runCatching { focus.requestFocus() } }
        Column(Modifier.padding(horizontal = theme.emDp(0.4f)).imePadding(), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.5f)),
            horizontalAlignment = Alignment.CenterHorizontally) {
            TGInput(value, { value = it }, Modifier.focusRequester(focus), label = store.t("Nuevo chat"),
                keyboard = KeyboardType.Uri, action = ImeAction.Go, onAction = go, readOnly = busy)
            Text(store.t("Introduce un @usuario o telefono internacional."), style = theme.small(0.82f, theme.muted),
                modifier = Modifier.fillMaxWidth())
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (busy) TGSpinner(theme.strong)
                TGButton(store.t("Continuar"), go, primary = true, enabled = ready)
            }
        }
    }
}

/** A square button over the list (the person's «Button corners»), framed in the text colour, that the
 *  finger can carry to any corner; it stays where it was left. */
@Composable
private fun TGFloatingButton(label: String, moveLabel: String, visible: Boolean, action: () -> Unit) {
    val theme = LocalTGTheme.current
    TGMovableComposeButton(label, moveLabel, visible, action, 56.dp, theme.emDp(9f) + 24.dp,
        theme.buttonShape, Modifier.background(theme.panel).border(1.dp, theme.text, theme.buttonShape)) {
        val icon = TGIcons.of("✎")
        if (theme.presentation.controls == "icons" && icon != null) Icon(icon, null, tint = theme.strong, modifier = Modifier.size(24.dp))
        else Text("✎", style = theme.small(1.5f, theme.strong))
    }
}

internal fun tgClampedAxis(position: Float, limit: Float) = position.coerceIn(0f, limit.coerceAtLeast(0f))

/** Track the finger in start-relative pane pixels. Only a completed release chooses a new corner. */
@Composable
internal fun TGMovableComposeButton(label: String, moveLabel: String, visible: Boolean, action: () -> Unit,
                                    size: Dp, top: Dp, shape: androidx.compose.ui.graphics.Shape,
                                    fill: Modifier, content: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    val context = LocalContext.current
    val haptic = LocalHapticFeedback.current
    val scope = rememberCoroutineScope()
    val prefs = remember { context.getSharedPreferences("tg_native", Context.MODE_PRIVATE) }
    var corner by remember { mutableIntStateOf(prefs.getInt("floating_corner", 3).coerceIn(0, 3)) }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val density = LocalDensity.current
        val right = with(density) { (maxWidth - size).toPx() }
        val bottom = with(density) { (maxHeight - size).toPx() }
        val margin = with(density) { 18.dp.toPx() }
        val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
        fun clamp(point: Offset) = Offset(tgClampedAxis(point.x, right), tgClampedAxis(point.y, bottom))
        fun place(which: Int) = clamp(Offset(
            if (which % 2 == 0) margin else right - margin,
            if (which < 2) with(density) { top.toPx() } else bottom - margin,
        ))
        val latestPlace by rememberUpdatedState<(Int) -> Offset>(::place)
        val latestClamp by rememberUpdatedState<(Offset) -> Offset>(::clamp)
        // No per-event jobs, no assumed 60 Hz. Resize and bar animations preserve the
        // live offset, while offsets of the settled button follow their corner.
        val position = remember { Animatable(place(corner), Offset.VectorConverter) }
        var dragged by remember { mutableStateOf<Offset?>(null) }
        val lifted by remember { derivedStateOf { dragged != null } }
        var settling by remember { mutableStateOf<kotlinx.coroutines.Job?>(null) }
        LaunchedEffect(right, bottom, density, top, visible, rtl) {
            settling?.cancel()
            if (!visible) dragged = null
            dragged = dragged?.let { clamp(it) }
            position.snapTo(place(corner))
        }
        fun settle(target: Int) {
            settling?.cancel()
            val from = dragged
            if (target != corner) {
                corner = target
                prefs.edit().putInt("floating_corner", target).apply()
            }
            settling = scope.launch {
                if (from != null) position.snapTo(latestClamp(from))
                dragged = null
                position.animateTo(latestPlace(target), theme.spring())
            }
        }
        val grow by animateFloatAsState(if (lifted) 1.12f else 1f, theme.spring(), label = "lift")
        val shown by animateFloatAsState(if (visible) 1f else 0f, theme.spring(), label = "shown")
        if (shown == 0f && !visible) return@BoxWithConstraints
        Box(
            Modifier
                .offset {
                    val point = clamp(dragged ?: position.value)
                    IntOffset(point.x.roundToInt(), point.y.roundToInt())
                }
                .size(size)
                .graphicsLayer {
                    val scale = grow * (0.5f + 0.5f * shown.coerceIn(0f, 1f))
                    scaleX = scale
                    scaleY = scale
                    alpha = shown.coerceIn(0f, 1f)
                }
                .shadow(if (lifted) 16.dp else 8.dp, shape)
                .tgButtonEffects(theme, shape)
                .clip(shape)
                .then(fill)
                .clickable(enabled = visible, role = Role.Button, onClickLabel = label) { action() }
                .pointerInput(rtl, visible) {
                    if (!visible) return@pointerInput
                    try {
                        detectDragGestures(
                            onDragStart = {
                                settling?.cancel()
                                dragged = latestClamp(dragged ?: position.value)
                                haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                            },
                            onDragEnd = {
                                val end = latestClamp(dragged ?: position.value)
                                settle((0..3).minBy { (latestPlace(it) - end).getDistanceSquared() })
                                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                            },
                            onDragCancel = { settle(corner) },
                        ) { change, delta ->
                            change.consume()
                            val amount = if (rtl) Offset(-delta.x, delta.y) else delta
                            dragged = latestClamp((dragged ?: position.value) + amount)
                        }
                    } finally {
                        dragged = null
                    }
                }
                .semantics {
                    contentDescription = label
                    customActions = if (!visible) emptyList() else listOf(CustomAccessibilityAction(moveLabel) {
                        settle((corner + 1) % 4)
                        true
                    })
                },
            contentAlignment = Alignment.Center,
        ) { content() }
    }
}

/** The list's times: the hour today, the weekday this week, the date before (app.js's shortTime). */
object TGChatTime {
    // 5.0.1: every row built a SimpleDateFormat and two Calendars on each draw (iOS shares its formatters
    // since 5.0). Formatters are kept per thread (SimpleDateFormat is not thread-safe) and per locale.
    private val formatters = object : ThreadLocal<HashMap<String, SimpleDateFormat>>() {
        override fun initialValue() = HashMap<String, SimpleDateFormat>()
    }
    private fun format(pattern: String, locale: Locale): SimpleDateFormat =
        formatters.get()!!.getOrPut("$pattern|${locale.toLanguageTag()}") { SimpleDateFormat(pattern, locale) }
    /** Start of today, refreshed once the day has passed. */
    @Volatile private var today = 0L
    @Volatile private var tomorrow = 0L

    private fun startOfToday(now: Long): Long {
        if (now !in today until tomorrow) {
            val day = Calendar.getInstance().apply {
                timeInMillis = now
                set(Calendar.HOUR_OF_DAY, 0); set(Calendar.MINUTE, 0); set(Calendar.SECOND, 0); set(Calendar.MILLISECOND, 0)
            }
            today = day.timeInMillis
            day.add(Calendar.DAY_OF_YEAR, 1)
            tomorrow = day.timeInMillis
        }
        return today
    }

    fun short(seconds: Long?, showSeconds: Boolean = false): String {
        if (seconds == null || seconds <= 0) return ""
        val millis = seconds * 1000
        val now = System.currentTimeMillis()
        if (millis >= startOfToday(now) && millis < tomorrow) {
            return if (showSeconds) format("HH:mm:ss", Locale.getDefault()).format(Date(millis)) else clock(seconds)
        }
        val date = Date(millis)
        if (now - millis < 7 * 86_400_000L) return format("EEE", tgDateLocale).format(date)
        return format("dd/MM/yy", Locale.getDefault()).format(date)
    }

    fun clock(seconds: Long?): String =
        if (seconds == null || seconds <= 0) "" else format("HH:mm", Locale.getDefault()).format(Date(seconds * 1000))
}

/** Fill from the top of the scroll surface through the trailing edge of the last pin, including the space
 * behind a floating bar. Read the current offsets only while drawing, never by rebuilding all visible rows. */
internal fun Modifier.tgPinnedGroup(theme: TGTheme, list: LazyListState, count: Int): Modifier {
    if (!theme.presentation.topGradient && (!theme.presentation.pinnedBackground || count == 0)) return this
    val gray = theme.pinnedColor
    return drawBehind {
        val info = list.layoutInfo
        val last = info.visibleItemsInfo.lastOrNull { it.index < count }
        val end = if (last == null || !theme.presentation.pinnedBackground) 0f
            else (last.offset + last.size - info.viewportStartOffset).toFloat().coerceIn(0f, size.height)
        if (end > 0f) drawRect(gray, size = androidx.compose.ui.geometry.Size(size.width, end))
        if (theme.presentation.topGradient && end == 0f) {
            val top = theme.background
            drawRect(Brush.verticalGradient(listOf(theme.strong.copy(alpha = 0.14f), top.copy(alpha = 0f)),
                endY = 160.dp.toPx()))
        }
    }
}


internal val TGTheme.pinnedColor: Color get() = if (dark) Color(0xFF1C1C1D) else Color(0xFFF7F7F7)

/** Only the transition across the last pin changes the header. Scrolling inside
 * either region remains a draw-only operation, even with animated folder tags. */
@Composable
internal fun tgPinnedHeader(theme: TGTheme, chats: TGChatsState, list: LazyListState,
                            enabled: Boolean, allowArchive: Boolean): Boolean {
    if (!enabled) return false
    val rows = chats.pageRows(chats.folder)
    val pins = remember(rows) { rows.indexOfFirst { !it.pinned }.let { if (it < 0) rows.size else it } }
    val archive = allowArchive && chats.folder == null && chats.archiveSummary.shown && theme.presentation.archiveRow
    val count = pins + if (archive) 1 else 0
    if (theme.transparent || theme.presentation.telegramBlur) {
        // A floating header covers the top content padding. Pins behind it remain visible through the blur.
        return remember(list, count) { derivedStateOf {
            val first = list.layoutInfo.visibleItemsInfo.firstOrNull()
            (first?.index ?: list.firstVisibleItemIndex) < count
        } }.value
    }
    return remember(list, count) { derivedStateOf { list.firstVisibleItemIndex < count } }.value
}
