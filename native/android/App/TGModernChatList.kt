// 4.0 «Diseños», design «Moderno» (the «4 beta» line): the chat list with the
// system's controls and movements. Shares the store and TGTheme with «Clásico»; TGRoot picks the design.
@file:OptIn(ExperimentalMaterial3Api::class)

package org.tgas.nativeui

import androidx.compose.animation.core.animateDpAsState
import androidx.compose.runtime.saveable.rememberSaveableStateHolder

import androidx.compose.material3.HorizontalDivider
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.MenuDefaults
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState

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
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.drag
import androidx.compose.foundation.gestures.waitForUpOrCancellation
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.layout.SubcomposeLayout
import androidx.compose.material.icons.filled.Settings
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.ui.semantics.role
import androidx.compose.foundation.border
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.automirrored.filled.ExitToApp
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Create
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.PrimaryScrollableTabRow
import androidx.compose.material3.TabRowDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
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
import androidx.compose.runtime.movableContentOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.foundation.shape.GenericShape
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.onLongClick
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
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
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.roundToInt

/** Where the stack can go from the list. */
sealed interface TGModernRoute {
    /** A chat; a group with topics shows its topics (phase 3e). */
    data class Chat(val chat: TGChat) : TGModernRoute
    /** A topic of the forum [chat], as a chat screen. */
    data class Topic(val chat: TGChat, val topic: TGForumTopic) : TGModernRoute
    /** Phase 3j: the comments of the channel [chat]'s [post], as a chat screen. */
    data class Comments(val chat: TGChat, val post: Long) : TGModernRoute
    data object Archive : TGModernRoute
    /** A profile; [fromChat] when that chat's own screen opened it (no «Abrir chat» then). */
    data class Profile(val chat: TGChat, val fromChat: Boolean = false) : TGModernRoute
    data class Shared(val chat: TGChat, val kind: String, val tabs: List<Pair<String, String>>) : TGModernRoute
    /** Phase 3m: the members of a group or channel, with what the account may do there. */
    data class Members(val chat: TGChat, val info: TGCommunityInfo) : TGModernRoute
    data object Contacts : TGModernRoute
    /** Phase 3n: «Ajustes», maybe at one of its sections. */
    data class Settings(val tab: TGSettingsTab? = null) : TGModernRoute
    /** Phase 3o: «Dispositivos» of «Ajustes › Cuenta». */
    data object Devices : TGModernRoute
    /** Phase 3q: «Historias». */
    data object Stories : TGModernRoute
    /** Phase 3r: «Noticias». */
    data object News : TGModernRoute
    /** Phase 3s: «Calls», the history of calls. */
    data object Calls : TGModernRoute
}

/** The chat a screen is about (phase 3k: a secret chat closed from its sheet takes its screens). */
private val TGModernRoute.peer: Long?
    get() = when (this) {
        is TGModernRoute.Chat -> chat.id
        is TGModernRoute.Topic -> chat.id
        is TGModernRoute.Comments -> chat.id
        is TGModernRoute.Profile -> chat.id
        is TGModernRoute.Shared -> chat.id
        is TGModernRoute.Members -> chat.id
        else -> null
    }

/** One screen over the list: it slides in, and out again when it is closed or swiped back. */
@Stable
private class TGModernLayer(val id: Int, val route: TGModernRoute, val from: Rect? = null) : TGLayerMotion()

/** 5.1.1: Telegram's own row (72 dp, with a 56 dp photo) is the normal «Tamaño de los chats». */
private val RowHeight = 76.dp

// Moderno with the person's Personalization: their corners when set, its own round ones otherwise.
private val TGTheme.modernButtonShape get() = RoundedCornerShape(if (buttonRadius > 0) buttonRadius.dp else 14.dp)
internal val TGTheme.modernFieldShape get() = RoundedCornerShape(if (menuRadius > 0) menuRadius.dp else 12.dp)
internal val TGTheme.modernSheetShape: Shape @Composable
    get() = if (menuRadius > 0) RoundedCornerShape(topStart = menuRadius.dp, topEnd = menuRadius.dp) else BottomSheetDefaults.ExpandedShape
internal val TGTheme.modernBubbleShape get() = RoundedCornerShape(if (bubbleRadius > 0) bubbleRadius.dp else 18.dp)
/** The list title: «List title» or the app's name. */
/** Badges: «Badge colour», or the accent. */
internal val TGTheme.modernBadge get() = presentation.badgeColor ?: strong
/** A row's height: «Row height» when taller, and room for «Preview lines». 5.0.1.1: «Lista de chats compacta»
 *  has the height of the picker's compact rows and a single line of preview. */
internal val TGTheme.modernRowHeight: Dp
    get() = maxOf(presentation.rowHeight.dp, RowHeight * presentation.listScale,
        // 5.1.1 (2): a photo bigger than the row makes the row taller instead of spilling out of it.
        if (presentation.listAvatars) modernListAvatar + 8.dp else 0.dp)

/** 5.1.1 (2): Telegram's photo in the chat list on Android at 100 % (54 dp). */
private val TelegramAvatar = 54.dp

/** 5.1.1 (2): a chat's photo in Moderno's list: at 100 % of «Tamaño de los chats» and «Tamaño de las fotos»
 *  Telegram's; it grows and shrinks with both percentages. A size in px from before 5.1.1 (2) only counts while the
 *  new one is unset. */
internal val TGTheme.modernListAvatar: Dp
    get() = if (presentation.avatarSize > 0 && presentation.avatarScale == 1f) presentation.avatarSize.dp
            else TelegramAvatar * presentation.listScale * presentation.avatarScale

private val CompactRowHeight = 60.dp

/** The signed-in app: the list, the screens layered over it and the floating button. */
@Composable
fun TGModernHome(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val chats by store.chats.state.collectAsState()
    val contacts by store.contacts.state.collectAsState()
    val forums by store.forums.state.collectAsState()
    val layers = remember { mutableStateListOf<TGModernLayer>() }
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
    val movableLayers = remember { HashMap<Int, @Composable (TGModernLayer, (TGModernRoute) -> Unit, () -> Unit, Boolean) -> Unit>() }
    val tabs = TGTab.shown(store, theme)
    val shownTab = if (tab in tabs) tab else TGTab.Chats
    SideEffect { store.homeTab = shownTab.name }
    val keyboard = tgKeyboardUp()
    val unread = chats.chats.count { it.hasUnread && !it.muted }
    val heroes = remember { TGHero() }
    val hero = heroes.takeIf { !wide && !theme.reduceMotion }
    // A screen from the list's side; [fromMain] from the conversation's side, where a chat goes over the
    // chat instead of in its place.
    fun push(route: TGModernRoute, fromMain: Boolean) {
        // 5.0.1: a quick double tap stacked the same screen twice, both bound to one conversation.
        val top = layers.lastOrNull { !it.closing }?.route
        if (top == route || (top is TGModernRoute.Chat && route is TGModernRoute.Chat && top.chat.id == route.chat.id)) return
        if (route is TGModernRoute.Chat || route is TGModernRoute.Topic || route is TGModernRoute.Comments) suspended.discard()
        if (wide && route.beside && !fromMain) layers.removeAll { it.route.beside }
        // 4.0.1: a contact card opened from a row grows out of it.
        // 4.3 (point 16): from a chat, out of the header's photo.
        val from = (route as? TGModernRoute.Profile)?.let { hero?.take(it.chat.id) }
        layers.add(TGModernLayer(next++, route, from))
    }
    val open: (TGModernRoute) -> Unit = { push(it, fromMain = false) }
    val openMain: (TGModernRoute) -> Unit = { push(it, fromMain = true) }
    // 5.1: a new screen starts off-screen and slides in, so the list stayed tappable beside it and a second quick tap
    // stacked another chat. The list (or a tab's base) opens nothing while a screen of its side is over it; on two
    // sides a chat still replaces the one beside.
    val openBase: (TGModernRoute) -> Unit = { route ->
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
        store.reopened("modern")?.let { open(TGModernRoute.Settings(it)) }
        // 5.1: «Usar» in a Settings screen over the list: the new account's Settings, on the same section.
            ?: (if (chats.account == state.account) store.keptSettingsTab(state.account, pushed = true) else null)
                ?.let { open(TGModernRoute.Settings(it)) }
    }
    LaunchedEffect(state.startupPeer, chats.loaded, chats.account) {
        store.takeStartupChat()?.let { open(TGModernRoute.Chat(it)) }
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
        open(TGModernRoute.Chat(opening.chat))
    }
    BackHandler(enabled = searching && layers.isEmpty()) {
        store.chats.clearSearch()
        searching = false
    }
    // The system's back gesture drags the top screen with the finger (Android 14+ shows it live).
    // 4.0.1: back on another tab's base goes to the chats, as Telegram.
    BackHandler(enabled = layers.isEmpty() && !searching && shownTab != TGTab.Chats) { tab = TGTab.Chats }
    TGBackGesture(layers)

    TGWindowWorkspace(store, modern = true, openMain = { open(TGModernRoute.Chat(it)) }) {
      CompositionLocalProvider(LocalTGHero provides hero) {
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
                        target.topic != null -> TGModernRoute.Topic(target.chat, target.topic)
                        target.post != null -> TGModernRoute.Comments(target.chat, target.post)
                        else -> TGModernRoute.Chat(target.chat)
                    })
                }
            }
        }
        // The newest chat screen holds the conversation; one under it waits until it has gone.
        val talking = layers.lastOrNull {
            it.route is TGModernRoute.Chat || it.route is TGModernRoute.Topic || it.route is TGModernRoute.Comments
        }?.id
        val screen: @Composable (TGModernRoute, (TGModernRoute) -> Unit, () -> Unit) -> Unit = { route, open, close ->
            when (route) {
                is TGModernRoute.Chat -> if (forums.isForum(chats.chat(route.chat.id) ?: route.chat)) {
                    TGModernForumScreen(store, chats, route.chat, open, close)
                } else TGTextLinksProvider(store, { open(TGModernRoute.Chat(it)) }) {
                    TGModernChatScreen(store, chats, route.chat, open, close)
                }
                is TGModernRoute.Topic -> TGTextLinksProvider(store, { open(TGModernRoute.Chat(it)) }) {
                    TGModernChatScreen(store, chats, route.chat, open, close, route.topic)
                }
                is TGModernRoute.Comments -> TGTextLinksProvider(store, { open(TGModernRoute.Chat(it)) }) {
                    TGModernChatScreen(store, chats, route.chat, open, close, comments = route.post)
                }
                is TGModernRoute.Profile -> TGModernProfileScreen(store, chats, route.chat, open, close, route.fromChat)
                is TGModernRoute.Shared -> CompositionLocalProvider(
                    LocalTGGalleryNavigation provides { target -> open(target.modernRoute) },
                ) { TGModernSharedScreen(store, route.chat, route.kind, route.tabs, close) }
                is TGModernRoute.Members -> TGModernMembersScreen(store, chats, route.chat, route.info, open, close)
                TGModernRoute.Archive -> {
                    var archiveSearch by remember { mutableStateOf(false) }
                    TGModernChatListScreen(store, state, chats, archive = true, open = open, close = close,
                        searching = archiveSearch, onSearching = { archiveSearch = it }, compose = { composing = true })
                }
                TGModernRoute.Contacts -> TGModernContactsScreen(store, chats, open, close)
                is TGModernRoute.Settings -> TGModernSettingsScreen(store, route.tab, { chat, message ->
                    open(TGModernRoute.Chat(chat))
                    store.launch { store.conversation.jumpWhenOpen(chat.id, message) }
                }, { open(TGModernRoute.Devices) }, close)
                TGModernRoute.Devices -> TGDevicesScreen(store, modern = true, close)
                TGModernRoute.Stories -> TGStoriesScreen(store, modern = true, { chat, profile ->
                    open(if (profile) TGModernRoute.Profile(chat) else TGModernRoute.Chat(chat))
                }, close)
                TGModernRoute.News -> TGNewsScreen(store, modern = true, { chat, message ->
                    open(TGModernRoute.Chat(chat))
                    store.launch { store.conversation.jumpWhenOpen(chat.id, message) }
                }, close)
                TGModernRoute.Calls -> TGCallsScreen(store, modern = true, { open(TGModernRoute.Chat(it)) }, close,
                    openProfile = { open(TGModernRoute.Profile(it)) })
            }
        }
        // 5.1: turning, folding or dragging the list over the window switched between one and two sides and
        // composed every screen again in its new place (scroll, fields and loaded messages lost). Each screen
        // and the tab's base are movable content now: they move to the other layout with their state.
        val latestScreen by rememberUpdatedState(screen)
        val latestTalking by rememberUpdatedState(talking)
        fun layerContent(id: Int) = movableLayers.getOrPut(id) {
            movableContentOf { layer: TGModernLayer, go: (TGModernRoute) -> Unit, shut: () -> Unit, covered: Boolean ->
                TGModernLayerView(layer, onGone = { layers.remove(layer) }, covered = covered) {
                    // 5.1.1: also whether another screen covers it (back is then that screen's, not the chat's search).
                    CompositionLocalProvider(LocalTGChatActive provides (layer.id == latestTalking), LocalTGChatCovered provides covered) {
                        latestScreen(layer.route, go, shut)
                    }
                }
            }
        }
        SideEffect { movableLayers.keys.retainAll(layers.mapTo(HashSet()) { it.id }) }
        // The screens of one side over [base] (the list, or the empty side): it slides away under the top one.
        val stack: @Composable (List<TGModernLayer>, (TGModernRoute) -> Unit, () -> Unit, @Composable () -> Unit) -> Unit =
            { pane, go, shut, base ->
                val paneTop = pane.lastOrNull()
                // A contact card grows from its row without shifting the list.
                TGPaneBase(paneTop, if (paneTop?.from == null) 0.22f else 0f, base)
                pane.forEach { layer ->
                    key(layer.id) {
                        val covered = paneTop?.covered == true && layer !== paneTop
                        layerContent(layer.id)(layer, go, shut, covered)
                    }
                }
            }
        val list: @Composable () -> Unit = {
            TGModernChatListScreen(store, state, chats, archive = false, open = openBase, close = null,
                searching = searching, onSearching = { searching = it }, compose = { composing = true })
        }
        // 4.0.1: the bottom tabs: over the base of a tab, without a search or the keyboard up.
        val atRoot = if (nowWide) layers.none { !it.route.beside } else layers.isEmpty()
        val showsBar = tabs.isNotEmpty() && atRoot && !searching && !keyboard
        val sectionSwipe = rememberTGSectionSwipe(store, state, tabs, shownTab,
            showsBar && layers.isEmpty() && !composing && windows.items.isEmpty() && !windows.listing) {
            if (layers.isEmpty() && !composing && (tab.takeIf { it in tabs } ?: TGTab.Chats) == shownTab) tab = it
        }
        var measuredBar by remember { mutableStateOf(0.dp) }
        val barHeight = tgTabBarSpace(modern = true, measuredBar)
        // With the transparent mode the chats scroll under the floating bar (their last padding keeps the last row
        // clear of it); the other bases end above it.
        val under = (theme.transparent || theme.presentation.tabStyle == "telegram") && shownTab == TGTab.Chats
        val glassBackdrop = rememberTGGlassBackdrop()
        // 5.1: the room left for the bar snapped between none and its height, so the list's end and the floating
        // button jumped while the bar slid; it follows the bar with the theme's spring (none with animations off).
        val barSpace by animateDpAsState(if (showsBar) barHeight else 0.dp, theme.spring(), label = "bar")
        val root: @Composable () -> Unit = {
            val route = when (shownTab) {
                TGTab.Chats -> null
                TGTab.Contacts -> TGModernRoute.Contacts
                TGTab.Calls -> TGModernRoute.Calls
                TGTab.Stories -> TGModernRoute.Stories
                TGTab.News -> TGModernRoute.News
                TGTab.Settings -> TGModernRoute.Settings()
            }
            Box(Modifier.fillMaxSize().padding(bottom = if (under) 0.dp else barSpace).tgGlassSource(if (under) glassBackdrop else null)
                .tgSectionSwipe(sectionSwipe.takeIf { route != null })) {
                if (route == null) CompositionLocalProvider(LocalTGTabInset provides (if (under) barSpace else 0.dp),
                    LocalTGSectionSwipe provides sectionSwipe) { list() }
                // 5.1: each tab keeps its scroll and fields (key(shownTab) threw them away); the models stay in the store.
                else CompositionLocalProvider(LocalTGTabRoot provides true) { tabStates.SaveableStateProvider(shownTab) { screen(route, openBase) {} } }
            }
        }
        val latestRoot by rememberUpdatedState(root)
        val movableRoot = remember { movableContentOf { latestRoot() } }
        val bar: @Composable () -> Unit = {
            CompositionLocalProvider(LocalTGGlassBackdrop provides (if (under) glassBackdrop else null)) {
                TGTabBarHost(store, showsBar, tabs, shownTab, unread, modern = true, onHeight = { measuredBar = it },
                    search = { tab = TGTab.Chats; searching = true }) { tab = it }
            }
        }
        val fab = shownTab == TGTab.Chats && !searching
        if (nowWide || parking) {
            TGWideSplit(store, modern = true, side = {
                val sideLayers = layers.filterNot { it.route.beside }
                stack(sideLayers, open, closeSide, movableRoot)
                if (theme.floatingButton) {
                    Box(Modifier.fillMaxSize().padding(bottom = barSpace)) {
                        TGModernFloatingButton(Icons.Filled.Create, store.t("Nuevo chat"), store.t("Move to next corner"), visible = sideLayers.isEmpty() && fab) {
                            composing = true
                        }
                    }
                }
                bar()
            }, main = {
                stack(layers.filter { it.route.beside }, openMain, closeMain) { TGWidePlaceholder(store, modern = true) }
            })
        } else {
            stack(layers, open, close, movableRoot)
            if (theme.floatingButton) {
                Box(Modifier.fillMaxSize().padding(bottom = barSpace)) {
                    TGModernFloatingButton(Icons.Filled.Create, store.t("Nuevo chat"), store.t("Move to next corner"), visible = layers.isEmpty() && fab) {
                        composing = true
                    }
                }
            }
            bar()
        }
        TGDownloadsHost(store, modern = true)
        // Phase 3s: the call on now, over every screen.
        TGCallLayer(store, modern = true)
      }
    }
    if (composing) {
        TGModernNewChatSheet(store, onDismiss = { composing = false }) { chat ->
            composing = false
            open(TGModernRoute.Chat(chat))
        }
    }
    // The forms of the contacts (phase 3b); once one has gone, the chat or the profile it leads to.
    contacts.form?.let { form ->
        key(form) {
            TGContactFormSheet(store, form, modern = true) {
                store.contacts.show(null)
                store.contacts.takeOpening()?.let { open(if (it.profile) TGModernRoute.Profile(it.chat) else TGModernRoute.Chat(it.chat)) }
            }
        }
    }
    // The chat that receives forwarded messages or contact cards (phase 3c).
    val sharing by store.sharing.state.collectAsState()
    sharing.request?.let { request ->
        key(request) { TGShareSheet(store, chats, request, modern = true) { store.sharing.cancel() } }
    }
    // Phase 3k: a secret chat's key and a chat's export, over any screen. A secret chat closed from its sheet
    // takes its screens with it.
    TGSecretHost(store, modern = true)
    TGExportHost(store, modern = true)
    TGWallpaperHost(store, modern = true)
    TGNotificationsHost(store, modern = true)
    TGTelegramPanelHost(store, modern = true) { chat, topic, profile ->
        open(when { profile -> TGModernRoute.Profile(chat); topic != null -> TGModernRoute.Topic(chat, topic); else -> TGModernRoute.Chat(chat) })
    }
    TGCallSheets(store, modern = true) { open(TGModernRoute.Profile(it)) }
    val secrets by store.secrets.state.collectAsState()
    LaunchedEffect(secrets.endings) {
        val ended = secrets.ended ?: return@LaunchedEffect
        suspended.discard(ended)
        layers.forEach { if (it.route.peer == ended) it.closing = true }
    }
}

@Composable
private fun TGModernLayerView(layer: TGModernLayer, onGone: () -> Unit, covered: Boolean = false,
                        content: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    layer.Animate(onGone)
    var origin by remember { mutableStateOf(Offset.Zero) }
    val from = layer.from
    // 5.1: mirrored in RTL: the screen comes in from, and is swiped back to, the left.
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    Box(
        Modifier
            .fillMaxSize()
            .onGloballyPositioned { origin = it.positionInRoot() }
            .graphicsLayer {
                val gone = layer.gone
                layer.width = size.width
                if (from == null || size.width <= 0f) {
                    translationX = tgLayerShift(size.width, gone, rtl)
                } else {
                    // 4.0.1: from the row's bounds to the whole screen: scaled to the row's width, cut to its
                    // height, with round corners, and clear while it is small.
                    val shown = 1f - gone
                    val small = (from.width / size.width).coerceIn(0.05f, 1f)
                    val scale = small + (1f - small) * shown
                    transformOrigin = TransformOrigin(0f, 0f)
                    scaleX = scale
                    scaleY = scale
                    translationX = (from.left - origin.x) * (1f - shown)
                    translationY = (from.top - origin.y) * (1f - shown)
                    val tall = from.height / small
                    val height = tall + (size.height - tall) * shown
                    val corner = 22.dp.toPx() * (1f - shown)
                    shape = GenericShape { box, _ ->
                        addRoundRect(RoundRect(0f, 0f, box.width, height.coerceAtMost(box.height), CornerRadius(corner / scale)))
                    }
                    clip = true
                    alpha = (0.25f + shown * 1.5f).coerceAtMost(1f)
                }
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

// ---- the list

@Composable
fun TGModernChatListScreen(
    store: TGStore,
    state: TGState,
    chats: TGChatsState,
    archive: Boolean,
    open: (TGModernRoute) -> Unit,
    close: (() -> Unit)?,
    searching: Boolean,
    onSearching: (Boolean) -> Unit,
    compose: () -> Unit,
) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    // 5.1: a chat's sheet or question left open across an account switch acted on the other account's chat.
    var menuFor by remember(chats.account) { mutableStateOf<TGChat?>(null) }
    val selection = remember(chats.account, archive) { TGListSelection() }
    // Adjacent pages are warm. Only the open folder may ask Telegram for non-members.
    val unjoined = rememberFolderUnjoined(store, chats, archive)
    val tabs = remember(chats.account, state.revision, archive) { TGFolderTabActions(store) }
    val premium = state.accounts.firstOrNull { it.key == chats.account }?.premium == true
    val section = if (archive) "archived" else "chats"
    val query = if (archive) chats.archiveQuery else chats.query
    val changeQuery: (String) -> Unit = if (archive) store.chats::searchArchive else store.chats::search
    // 5.1: one scroll position per folder (and one for the search), kept here: cancelling a search rebuilt the
    // folder's rows from the top.
    val positions = remember(chats.account, archive) { HashMap<Any, LazyListState>() }
    fun position(id: Any?): LazyListState = positions.getOrPut(id ?: "all") { LazyListState() }
    val controls = if (!archive && (theme.presentation.headerLeft.isNotBlank() || theme.presentation.headerRight.isNotBlank())) {
        tgHeaderControls(store, selection, { onSearching(true) }, compose, { open(TGModernRoute.Chat(it)) }) { action ->
            when (action) {
                TGHeaderAction.Contacts -> open(TGModernRoute.Contacts)
                TGHeaderAction.Calls -> open(TGModernRoute.Calls)
                TGHeaderAction.Stories -> open(TGModernRoute.Stories)
                TGHeaderAction.News -> open(TGModernRoute.News)
                TGHeaderAction.Archive -> open(TGModernRoute.Archive)
                TGHeaderAction.Settings -> open(TGModernRoute.Settings())
                else -> Unit
            }
        }
    } else null
    val storyFeed = rememberTGListStories(store, chats, position(chats.folder),
        !archive && !searching && !selection.active && !selection.editing, modern = true,
        open = { chat, profile -> open(if (profile) TGModernRoute.Profile(chat) else TGModernRoute.Chat(chat)) }, menu = { menuFor = it })
    val pinnedHeader = tgPinnedHeader(theme, chats, position(chats.folder),
        !archive && !searching && theme.presentation.pinnedBackground, !selection.active)
    val searchFocus = androidx.compose.ui.platform.LocalFocusManager.current
    val keyboard = androidx.compose.ui.platform.LocalSoftwareKeyboardController.current
    fun openResult(route: TGModernRoute) {
        if (route is TGModernRoute.Chat) {
            store.chats.rememberSearch(query, section)
            // Measure a result in the chat's own viewport, without the search keyboard covering the message.
            if (searching) {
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

    Box(Modifier.fillMaxSize()) { TGBackdrop(store) }
    // 4.0.1: «Modo transparente»: the bar, the search and the folders float as one island of glass over the rows,
    // which scroll under it (their first padding is its height).
    val glass = theme.transparent || theme.presentation.telegramBlur
    val ids = chats.folderIds
    val paged = !archive && chats.folders.isNotEmpty() && !searching
    val pager = rememberPagerState(initialPage = ids.indexOf(chats.folder).coerceAtLeast(0)) { ids.size }
    if (paged) TGSyncFolderPager(store, chats.folder, ids, pager)
    val badges = remember(chats.folders, chats.chats, chats.archived) { tgFolderBadges(chats) }
    val header: @Composable () -> Unit = {
        TGModernListBar(store, state, archive, searching, query, changeQuery, { store.chats.rememberSearch(query, section) }, close,
            onSearching = { value -> onSearching(value); if (!value) {
                store.chats.rememberSearch(query, section)
                if (archive) changeQuery("") else store.chats.clearSearch()
            } },
            open = open, compose = compose, controls = controls, selection = selection)
        TGExpandedStoryFaces(store)
        chats.account?.let { account ->
            TGSelectionBar(store, selection, { chats.rows(archive) }, account, modern = true)
            if (searching && !archive) TGGlobalFilterBar(store, chats, modern = true)
            if (searching && query.isEmpty() && (archive || !chats.filters.active)) TGRecentChatSearch(store, account, section, modern = true, search = changeQuery,
                modifier = Modifier.padding(horizontal = 16.dp)) { openResult(TGModernRoute.Chat(it)) }
        }
        if (paged) {
            TGFolderStrip(store, chats, tabs, modern = true, premium, !selection.active) {
                PrimaryScrollableTabRow(
                    selectedTabIndex = pager.currentPage.coerceIn(0, ids.lastIndex),
                    containerColor = Color.Transparent,
                    contentColor = theme.controlStrong,
                    edgePadding = 8.dp,
                    divider = {},
                    indicator = {
                        TabRowDefaults.PrimaryIndicator(
                            Modifier.tabIndicatorLayout { child, limits, positions ->
                                // Measure against the real, variable-width labels. The Material
                                // indicator follows the finger without a second delayed animation.
                                if (positions.isEmpty()) return@tabIndicatorLayout layout(0, 0) {}
                                val position = (pager.currentPage + pager.currentPageOffsetFraction)
                                    .coerceIn(0f, positions.lastIndex.toFloat())
                                val from = position.toInt()
                                val a = positions[from]
                                val b = positions.getOrNull(from + 1) ?: a
                                val fraction = position - from
                                val width = androidx.compose.ui.unit.lerp(a.contentWidth, b.contentWidth, fraction).roundToPx()
                                val center = androidx.compose.ui.unit.lerp(a.left + a.width / 2f, b.left + b.width / 2f, fraction)
                                val marker = child.measure(limits.copy(minWidth = width, maxWidth = width))
                                layout(if (limits.hasBoundedWidth) limits.maxWidth else positions.last().right.roundToPx(), marker.height) {
                                    marker.placeRelative((center.toPx() - width / 2f).roundToInt(), 0)
                                }
                            },
                            width = Dp.Unspecified, color = theme.controlStrong)
                    },
                ) {
                    ids.forEachIndexed { index, id ->
                        val on = pager.currentPage == index
                        val folder = chats.folders.firstOrNull { it.id == id }
                        // Same tab semantics and Material ripple, with a proper long-click action.
                        Box(Modifier.heightIn(min = 48.dp).semantics { selected = on }
                            .combinedClickable(role = Role.Tab, onLongClickLabel = store.t("More options"),
                                onLongClick = if (!selection.active && tabs.enabled) ({ tabs.menu = id ?: 0L }) else null,
                                onClick = { scope.launch { pager.tgSelectFolder(index, theme) } })
                            .padding(horizontal = 16.dp), contentAlignment = Alignment.Center) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                                TGInlineLabel(store, folder?.title ?: store.t("Todos los chats"), folder?.emoji.orEmpty(),
                                    style = theme.style(TGTextStyle.SUBHEADLINE, bold = on, color = if (on) theme.title else theme.secondary, brush = if (on) theme.titleBrush else theme.secondaryBrush),
                                    maxLines = 1)
                                folder?.let { badges[it.id] }?.let { TGFolderCount(it, modern = true) }
                            }
                            TGFolderTabMenu(store, chats, tabs, folder, premium)
                        }
                    }
                }
            }
        }
    }
    val rows: @Composable (Dp) -> Unit = { inset ->
        CompositionLocalProvider(LocalTGTopInset provides inset) {
            // Preserve the «All» page when folders arrive after the first chats.
            if (!archive && !searching) {
                TGFolderPages(pager, ids, selection.active, searching, tabs.editing,
                    blocked = !tabs.enabled || tabs.menu != null || ending != null || selection.foldersFor != null || menuFor != null) { page ->
                    val id = ids.getOrNull(page)
                    val pageChats = chats.forPage(id)
                    TGModernChatRows(store, state, pageChats, pageChats.pageRows(id), archive, ::openResult, selection,
                        position(id), unjoined.takeIf { chats.folder == id }, hidePinned = searching) { menuFor = it }
                }
            } else {
                TGModernChatRows(store, state, chats, chats.rows(archive = archive), archive, ::openResult, selection,
                    position(if (archive) null else "search"), null, hidePinned = true) { menuFor = it }
            }
        }
    }
    CompositionLocalProvider(LocalTGListStories provides storyFeed) {
        if (glass) {
            val backdrop = rememberTGGlassBackdrop()
            // Measure the floating island before its list, but still draw the list first.
            // The very first frame then has the same inset as every subsequent frame.
            SubcomposeLayout(Modifier.fillMaxSize()) { constraints ->
                val island = subcompose("header") {
                    val effect = if (theme.presentation.telegramBlur) {
                        Modifier.fillMaxWidth().clipToBounds()
                            .tgHeaderBlur(backdrop, if (pinnedHeader) theme.pinnedColor else theme.background)
                            .padding(bottom = 14.dp)
                    } else Modifier.padding(horizontal = 10.dp, vertical = 6.dp).fillMaxWidth()
                        .tgGlass(theme, RoundedCornerShape(26.dp), backdrop)
                    Column(effect) { header() }
                }.single().measure(constraints.copy(minHeight = 0))
                val top = (island.height - 2 * 6.dp.roundToPx()).coerceAtLeast(0).toDp() + 12.dp
                val list = subcompose("rows") {
                    Box(Modifier.fillMaxSize().tgGlassSource(backdrop)) { rows(top) }
                }.single().measure(constraints)
                layout(list.width, list.height) {
                    list.place(0, 0)
                    island.place(0, 0)
                }
            }
        } else {
            Column(Modifier.fillMaxSize()) {
                Column(Modifier.fillMaxWidth().background(if (pinnedHeader) theme.pinnedColor else Color.Transparent)) { header() }
                rows(0.dp)
            }
        }
    }
    menuFor?.let { chat -> TGModernChatMenu(store, chat, archive, onDismiss = { menuFor = null }, open = open, select = { selection.toggle(chat.id) },
        folders = { selection.foldersFor = listOf(chat.id) }, ask = { ending = it }) }
    ending?.let { asked -> TGEndingQuestion(store, asked, modern = true, scope = scope, onDismiss = { ending = null }) }
}

@Composable
private fun TGModernListBar(
    store: TGStore,
    state: TGState,
    archive: Boolean,
    searching: Boolean,
    query: String,
    changeQuery: (String) -> Unit,
    submit: () -> Unit,
    close: (() -> Unit)?,
    onSearching: (Boolean) -> Unit,
    open: (TGModernRoute) -> Unit,
    controls: TGHeaderControls?,
    selection: TGListSelection,
    compose: () -> Unit,
) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var menu by remember { mutableStateOf(false) }
    var designs by remember { mutableStateOf(false) }
    Row(Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        AnimatedContent(searching, transitionSpec = { fadeIn(theme.spring()) togetherWith fadeOut(theme.spring()) },
            modifier = Modifier.weight(1f), label = "bar") { search ->
            if (search) {
                val focus = remember { FocusRequester() }
                LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    IconButton({ onSearching(false) }) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.strong)
                    }
                    // 5.1: the field keeps its own text; the store's query came back a frame late and reset it,
                    // dropping letters and the keyboard's composition (tgEchoField).
                    val (field, change) = tgEchoField(query, changeQuery)
                    BasicTextField(
                        value = field,
                        onValueChange = change,
                        singleLine = true,
                        textStyle = theme.style(TGTextStyle.BODY),
                        cursorBrush = SolidColor(theme.strong),
                        keyboardActions = androidx.compose.foundation.text.KeyboardActions(onSearch = { submit(); defaultKeyboardAction(ImeAction.Search) }),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search, autoCorrectEnabled = false),
                        modifier = Modifier.weight(1f).focusRequester(focus).semantics { contentDescription = store.t("Buscar") },
                        decorationBox = { inner ->
                            Box {
                                if (field.text.isEmpty()) Text(store.t("Buscar"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
                                inner()
                            }
                        },
                    )
                    if (query.isNotEmpty()) IconButton({ changeQuery("") }) {
                        Icon(Icons.Filled.Close, store.t("Cerrar"), tint = theme.muted)
                    }
                }
            } else {
                // «Header alignment», «List title», «Title colour», «Title weight», «Header size», and
                // under it the connection, or «En linea» with «Show online status».
                val centred = theme.presentation.headerAlignment == "center"
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (close != null) IconButton(close) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong)
                    } else if (controls != null && controls.left.isNotEmpty() && !selection.active) {
                        TGHeaderButtons(store, controls, leading = true)
                    } else Spacer(Modifier.size(12.dp))
                    val connecting = state.connection.isNotEmpty() && state.connection != "online"
                    Column(Modifier.weight(1f), horizontalAlignment = if (centred) Alignment.CenterHorizontally else Alignment.Start) {
                        TGListHeadingLabel(store, if (archive) store.t("Archivados") else state.listHeading(store, theme),
                            status = if (archive) null else state.listHeadingStatus(theme), account = state.account,
                            modifier = Modifier.semantics { heading() },
                            style = theme.style(TGTextStyle.TITLE3, color = theme.title, brush = theme.titleBrush).copy(fontWeight = theme.titleWeight)
                                .let { if (theme.presentation.headerFontSize > 0) it.copy(fontSize = theme.presentation.headerFontSize.sp) else it })
                        val sub = when {
                            connecting -> store.t("Conectando...")
                            theme.presentation.showOnline && !archive -> store.t("En linea")
                            else -> null
                        }
                        AnimatedContent(sub, transitionSpec = { fadeIn(theme.spring()) togetherWith fadeOut(theme.spring()) },
                            label = "status") { text ->
                            if (text != null) Text(text, style = theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush), maxLines = 1)
                        }
                    }
                }
            }
        }
        if (selection.editing) {
            IconButton({ selection.editing = false }) { Icon(Icons.Filled.Check, store.t("Listo"), tint = theme.controlStrong) }
        } else if (!searching && controls?.contains(TGHeaderAction.Search) != true) {
            IconButton({ onSearching(true) }) { Icon(Icons.Filled.Search, store.t("Buscar"), tint = theme.controlStrong) }
        }
        if (!archive && !searching && !selection.editing) {
            val composeIcon = theme.presentation.primaryAction == "compose" && controls?.contains(TGHeaderAction.Compose) != true
            if (controls != null && !selection.active) TGHeaderButtons(store, controls, leading = false, limit = if (composeIcon) 1 else 2)
            if (composeIcon) {
                IconButton(compose) { Icon(Icons.Filled.Create, store.t("Nuevo chat"), tint = theme.controlStrong) }
            }
            Box {
                IconButton({ menu = true; designs = false }) { Icon(Icons.Filled.MoreVert, store.t("More options"), tint = theme.controlStrong) }
                TGModernMaterial {
                    TGActionDropdown(menu, { menu = false }, containerColor = theme.fill(theme.panel), shape = theme.modernFieldShape,
                        modifier = Modifier.tgPanelEffects(theme, theme.modernFieldShape)) {
                      if (designs) {
                        // «Diseños»: the designs as choices, the one in use with a check.
                        item(store.t("Diseños"), Icons.AutoMirrored.Filled.ArrowBack) { designs = false; menu = true }
                        divider()
                        TGDesign.BUILTIN.forEach { design ->
                            // 5.0.1: the design in use with Material's trailing check, as every choice list since 5.0.
                            item(store.t(design.name), checked = design.id == theme.design) {
                                menu = false
                                if (design.id != theme.design) scope.launch { store.setDesign(design.id) }
                            }
                        }
                      } else {
                        personalize(theme.presentation.menu(TGActionMenu.Chats)) {
                            // Without the floating button («Botón flotante» off) and without the compose icon.
                            if (!theme.floatingButton && theme.presentation.primaryAction != "compose") {
                                row("new_chat").item(store.t("Nuevo chat"), Icons.Filled.Create) { menu = false; compose() }
                            }
                            // 4.0.1: what the bottom tabs already open leaves the menu.
                            val tabs = TGTab.shown(store, theme)
                            if (TGTab.Contacts !in tabs) {
                                row("contacts").item(store.t("Contactos"), Icons.Filled.Person) { menu = false; open(TGModernRoute.Contacts) }
                            }
                            row("new_group").item(store.t("Nuevo grupo"), TGModernIcons.Group) {
                                menu = false
                                store.contacts.show(TGContactForm.Community(channel = false))
                            }
                            row("new_channel").item(store.t("New channel"), TGModernIcons.Channel) {
                                menu = false
                                store.contacts.show(TGContactForm.Community(channel = true))
                            }
                            row("archive").item(store.t("Archivados"), TGModernIcons.Archive) { menu = false; open(TGModernRoute.Archive) }
                            // 5.1.1 (2): the archive's row, hidden from its own menu, comes back from here (as in Telegram).
                            if (!theme.presentation.archiveRow) {
                                row("show_archive").item(store.t("Show archived chats"), TGModernIcons.Eye) { menu = false; store.showArchiveRow(true) }
                            }
                            // 4.2: with every tab hidden the bar is gone, so they come back from here (only when one is hidden).
                            if (theme.tabBar && TGHiddenTabs.names.isNotEmpty()) {
                                row("show_tabs").item(store.t("Show hidden tabs"), TGModernIcons.Eye) { menu = false; TGHiddenTabs.set(emptySet()) }
                            }
                            row("windows").item(store.t("Windows"), TGModernIcons.Chat) { menu = false; store.windows.listing(true) }
                            if (TGTab.News !in tabs) {
                                row("news").item(store.t("Noticias"), TGModernIcons.News) { menu = false; open(TGModernRoute.News) }
                            }
                            if (store.calls.historyOn && TGTab.Calls !in tabs) {
                                row("calls").item(store.t("Calls"), TGModernIcons.Call) { menu = false; open(TGModernRoute.Calls) }
                            }
                            if ("stories" !in state.featuresOff && TGTab.Stories !in tabs) {
                                row("stories").item(store.t("Stories"), TGModernIcons.Stories) { menu = false; open(TGModernRoute.Stories) }
                            }
                            row("downloads").item(store.t("Descargas"), TGModernIcons.Download) { menu = false; store.downloads.show() }
                            row("saved").item(store.t("Saved Messages"), TGModernIcons.Bookmark) {
                                menu = false
                                scope.launch { store.chats.savedMessages()?.let { open(TGModernRoute.Chat(it)) } }
                            }
                            row("reconnect").item(store.t("Reconnect"), Icons.Filled.Refresh) { menu = false; scope.launch { store.chats.reconnect() } }
                            divider()
                            if (TGTab.Settings !in tabs) {
                                row("settings").item(store.t("Ajustes"), Icons.Filled.Settings) { menu = false; open(TGModernRoute.Settings()) }
                            }
                            row("designs").item(store.t("Diseños"), TGModernIcons.Palette) { designs = true; menu = true }
                        }
                        if (items.isEmpty()) item(store.t("Cancelar"), Icons.Filled.Close) { menu = false }
                      }
                    }
                }
            }
        }
    }
}

@Composable
internal fun TGModernMenuItem(text: String, icon: ImageVector?, danger: Boolean = false, checked: Boolean = false,
                              enabled: Boolean = true, iconSlot: Boolean = true, action: () -> Unit) {
    val theme = LocalTGTheme.current
    val tint = if (danger) theme.danger else theme.text
    DropdownMenuItem(
        text = { Text(text, style = theme.style(TGTextStyle.BODY), textAlign = theme.presentation.menuAlign.text,
            modifier = Modifier.tgAlignedWidth(theme.presentation.menuAlign)) },
        leadingIcon = if (icon == null && !iconSlot) null else ({
            if (icon != null) Icon(icon, null, modifier = Modifier.size(20.dp)) else Box(Modifier.size(20.dp))
        }),
        // 5.0: the chosen option carries Material's check at the end, as every Android menu does.
        trailingIcon = if (checked) ({ Icon(Icons.Filled.Check, null, modifier = Modifier.size(20.dp)) }) else null,
        enabled = enabled,
        onClick = action,
        // 5.0.1: colours through Material's item colours, so a disabled row is dimmed (38 %) as Material asks;
        // they were fixed in the text style and an unavailable action looked like any other.
        colors = MenuDefaults.itemColors(
            textColor = tint, leadingIconColor = if (danger) theme.danger else theme.muted, trailingIconColor = theme.strong,
            disabledTextColor = theme.text.copy(alpha = 0.38f), disabledLeadingIconColor = theme.muted.copy(alpha = 0.38f),
            disabledTrailingIconColor = theme.strong.copy(alpha = 0.38f)),
    )
}

/** Material pieces (menus, sheets, pull to refresh) in the app's palette. */
@Composable
internal fun TGModernMaterial(content: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    val scheme = if (theme.dark) darkColorScheme(primary = theme.strong, onPrimary = theme.background, surface = theme.panel,
        onSurface = theme.text, surfaceContainer = theme.panel, surfaceContainerLow = theme.panel, background = theme.background)
    else lightColorScheme(primary = theme.strong, onPrimary = theme.background, surface = theme.panel, onSurface = theme.text,
        surfaceContainer = theme.panel, surfaceContainerLow = theme.panel, background = theme.background)
    MaterialTheme(colorScheme = scheme, content = content)
}

@Composable
private fun TGModernChatRows(
    store: TGStore,
    state: TGState,
    chats: TGChatsState,
    rows: List<TGChat>,
    archive: Boolean,
    open: (TGModernRoute) -> Unit,
    selection: TGListSelection,
    list: LazyListState,
    unjoined: TGFolderUnjoinedModel?,
    hidePinned: Boolean = false,
    menu: (TGChat) -> Unit,
) {
    val theme = LocalTGTheme.current
    val hero = LocalTGHero.current
    // 5.1: a row's gesture is set up once per chat id; it read the rows, pins, actions and chat of that moment and
    // carried a pin with stale positions or opened a menu with old data. It reads the latest ones.
    val latestRows by rememberUpdatedState(rows)
    val latestOpen by rememberUpdatedState(open)
    val latestMenu by rememberUpdatedState(menu)
    // 5.1: the row under the finger, shown as pressed once it rests (Compose's own tap delay), as Telegram does.
    var pressed by remember { mutableStateOf<Long?>(null) }
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    val fixedRowPx = with(LocalDensity.current) { theme.modernRowHeight.toPx() }
    // 5.1: with large text, two-line names or folder tags a row is taller than the theme's height, and a carried pin
    // landed rows away from the finger; the row's measured height is used, as in Clásico.
    var measuredRowPx by remember { mutableFloatStateOf(0f) }
    val rowPx = if (measuredRowPx > 0f) measuredRowPx else fixedRowPx
    var refreshing by remember { mutableStateOf(false) }
    var dragging by remember { mutableStateOf<Long?>(null) }
    var offset by remember { mutableFloatStateOf(0f) }
    val searching = chats.query.isNotBlank() || chats.filters.active
    val pinned = rows.indexOfFirst { !it.pinned }.let { if (it < 0) rows.size else it }
    val from = dragging?.let { peer -> rows.indexOfFirst { it.id == peer } } ?: -1
    val steps = if (from < 0) 0 else (offset / rowPx).roundToInt().coerceIn(-from, max(0, pinned - 1 - from))
    // While a pinned chat is carried, the others make room for it at once.
    val shown = if (dragging != null && from >= 0) TGChats.reordered(rows, dragging!!, steps) else rows
    val latestPinned by rememberUpdatedState(pinned)
    // The list keeps its place by key: when the first rows change order (a pin carried down, a new
    // message on top) it would follow the old first row down. At the top, the top stays in view.
    val atTop by remember(list) { derivedStateOf { list.firstVisibleItemIndex == 0 && list.firstVisibleItemScrollOffset == 0 } }
    // 5.1.1 (2): the archive row counts as the first row, so showing it again from the menu at the top brings it
    // into view instead of opening above the first chat.
    val archiveItem = !archive && !chats.unreadOnly && chats.folder == null && chats.archiveSummary.shown && theme.presentation.archiveRow && !searching &&
        !selection.active
    val first = remember(list) { TGModernFirstRow() }
    // The archive summary may arrive a frame after the chats. Place rows at their new
    // positions together instead of springing through the newly inserted archive row.
    val insertingArchive = archiveItem && first.id != Long.MIN_VALUE
    val firstId = if (archiveItem) Long.MIN_VALUE else shown.firstOrNull()?.id
    if (firstId != first.id) {
        if (atTop && first.id != null) list.requestScrollToItem(0)
        first.id = firstId
    }

    TGModernMaterial {
        val pull = androidx.compose.material3.pulltorefresh.rememberPullToRefreshState()
        val feed = LocalTGListStories.current
        TGListStoryPull(list, pull)
        PullToRefreshBox(
            state = pull, isRefreshing = refreshing,
            // 5.1: a failed or cancelled refresh left the pull spinner turning for good; it always stops now.
            // 5.1: in the archive the pull reloaded the main list and left the archive as it was.
            onRefresh = { feed?.refresh?.invoke(); scope.launch { refreshing = true; try { if (archive) store.chats.loadArchived() else store.chats.refresh() } finally { refreshing = false } } },
            modifier = Modifier.fillMaxSize(),
        ) {
            // 4.0.1: under a floating header or tab bar (Moderno's transparent mode) the rows keep clear of them.
            LazyColumn(Modifier.fillMaxSize().tgPinnedGroup(theme, list,
                if (hidePinned || searching || archive) 0 else pinned + if (archiveItem) 1 else 0), state = list,
                contentPadding = PaddingValues(top = LocalTGTopInset.current, bottom = LocalTGTabInset.current)) {
                // 5.1: a search with no chat of the list said «No hay chats.» over Telegram's own results; it says
                // nothing when those follow, and «Sin resultados.» for a single letter. Loading shows its spinner.
                val query = if (archive) chats.archiveQuery else chats.query
                if (rows.isEmpty() && (archive || !chats.filters.accepts(query))) item("empty") {
                    val loading = if (archive) chats.archived == null else !chats.loaded && state.connection != "offline"
                    Box(Modifier.fillMaxWidth().height(140.dp), contentAlignment = Alignment.Center) {
                        if (loading) CircularProgressIndicator(color = theme.muted, strokeWidth = 2.dp, modifier = Modifier.size(22.dp)
                            .semantics { contentDescription = store.t("Cargando...") })
                        else Text(store.t(if (!archive && chats.filters.active) "Enter two characters or select a media type."
                            else if (query.isNotBlank()) "Sin resultados." else "No hay chats."), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted))
                    }
                }
                // 5.1: the archive with news, as a row over «Todos los chats» (as in Telegram), while nothing is
                // searched or chosen.
                // 5.1.1 (2): unless it was hidden: held, the row offers to hide it, and the list's menu shows it again, as
                // Telegram does.
                if (archiveItem) {
                    item("archive", contentType = "archive") {
                        var archiveMenu by remember { mutableStateOf(false) }
                        Box(Modifier.animateItem(fadeInSpec = null, fadeOutSpec = null)) {
                            TGModernArchiveRow(store, chats.archiveSummary, Modifier.combinedClickable(
                                onClickLabel = store.t("Archivados"), onLongClickLabel = store.t("Hide archived chats"),
                                onLongClick = { archiveMenu = true },
                                onClick = { open(TGModernRoute.Archive) }))
                            TGPlainDropdown(archiveMenu, { archiveMenu = false }) {
                                item(store.t("Hide archived chats"), TGModernIcons.EyeOff) { store.showArchiveRow(false) }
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
                        TGModernSwipeRow(store, chat, enabled = dragging == null && !selection.active, menu = menu, folders = { selection.foldersFor = listOf(it.id) }, profile = { hero?.mark(it.id); open(TGModernRoute.Profile(it)) }) { perform ->
                            TGModernChatRowView(
                                store, chat, typing = chats.typing(chat.id), doing = chats.activity(chat.id, store::t),
                                tags = if (theme.folderTags) chats.tags(chat.id) else emptyList(),
                            showMainApp = !selecting && chat.mainApp,
                                lifted = carried, selected = chat.id in selection.ids || pressed == chat.id,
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
                                            if (selecting) selection.toggle(chat.id) else open(TGModernRoute.Chat(chat))
                                            true
                                        }
                                        onLongClick(store.t("More options")) { menu(chat); true }
                                    }
                                    .pointerInput(chat.id, canDrag, selecting) {
                                        // 5.1: a row that left mid-gesture (the chat unpinned or archived meanwhile, a search begun) kept the carried
                                        // pin hanging and its highlight on; both are let go with it.
                                        try {
                                            awaitEachGesture {
                                                val down = awaitFirstDown()
                                                var cancelled = false
                                                var up = withTimeoutOrNull(64) {
                                                    waitForUpOrCancellation().also { if (it == null) cancelled = true }
                                                }
                                                if (!cancelled && up == null) {
                                                    pressed = chat.id
                                                    up = withTimeoutOrNull(viewConfiguration.longPressTimeoutMillis - 64) {
                                                        waitForUpOrCancellation().also { if (it == null) cancelled = true }
                                                    }
                                                }
                                                pressed = null
                                                if (cancelled) return@awaitEachGesture
                                                if (up != null) {
                                                    up.consume()
                                                    if (selecting) selection.toggle(chat.id) else latestOpen(TGModernRoute.Chat(latestChat))
                                                    return@awaitEachGesture
                                                }
                                                haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                                                if (selecting) { selection.toggle(chat.id); return@awaitEachGesture }
                                                if (!canDrag) {
                                                    latestMenu(latestChat)
                                                    return@awaitEachGesture
                                                }
                                                measuredRowPx = list.layoutInfo.visibleItemsInfo.firstOrNull { it.key == chat.id }?.size?.toFloat()
                                                    ?.takeIf { it > 0f } ?: size.height.toFloat().coerceAtLeast(1f)
                                                val step = measuredRowPx
                                                dragging = chat.id
                                                offset = 0f
                                                var moved = 0f
                                                drag(down.id) { change ->
                                                    val delta = change.positionChange().y
                                                    offset += delta
                                                    moved = max(moved, abs(offset))
                                                    change.consume()
                                                }
                                                val index = latestRows.indexOfFirst { it.id == chat.id }
                                                val count = if (index < 0) 0 else (offset / step).roundToInt()
                                                    .coerceIn(-index, max(0, latestPinned - 1 - index))
                                                if (count != 0) scope.launch { store.chats.movePin(latestChat, count) }
                                                dragging = null
                                                offset = 0f
                                                if (count == 0 && moved < 12.dp.toPx()) latestMenu(latestChat)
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
                if (unjoined != null && !archive && !searching && !chats.unreadOnly) tgFolderUnjoined(store, chats, unjoined, modern = true,
                    join = { peer -> scope.launch { unjoined.join(peer, store) } },
                    open = { peer -> open(TGModernRoute.Chat(peer.chat)) })
                if (!archive && chats.filters.accepts(chats.query)) {
                    item("global-title") {
                        Text(store.t("Search in Telegram"), style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = theme.muted),
                            modifier = Modifier.padding(start = 16.dp, top = 14.dp, bottom = 6.dp))
                    }
                    val found = chats.global
                    when {
                        chats.searchError != null && found == null -> item("global-failed") { TGGlobalNext(store, chats, modern = true) }
                        found == null -> item("global-wait") {
                            Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                                CircularProgressIndicator(color = theme.muted, strokeWidth = 2.dp, modifier = Modifier.size(22.dp))
                            }
                        }
                        found.chats.isEmpty() && found.messages.isEmpty() -> item("global-none") {
                            Text(store.t("Sin resultados."), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted),
                                modifier = Modifier.padding(16.dp))
                        }
                        else -> {
                            items(found.chats, key = { "g-${it.id}" }, contentType = { "chat" }) { chat ->
                                TGModernChatRowView(store, chat, typing = false, compact = true,
                                    modifier = Modifier.clickable { if (selection.active) selection.toggle(chat.id) else open(TGModernRoute.Chat(chat)) })
                            }
                            items(found.messages, key = { "m-${it.peer}-${it.id}" }, contentType = { "found" }) { item ->
                                val chat = TGChat(id = item.peer, name = item.name, preview = item.text, date = item.date, previewEmoji = item.emoji)
                                TGModernChatRowView(store, chat, typing = false, modifier = Modifier.clickable {
                                    if (selection.active) selection.toggle(chat.id)
                                    else tgOpenGlobalMessage(store, chats, item) { open(it.modernRoute) }
                                })
                            }
                        }
                    }
                    if (found != null && (found.next.isNotBlank() || chats.searchError != null))
                        item("global-cursor/${found.next}") { TGGlobalNext(store, chats, modern = true) }
                }
                item("room") { Spacer(Modifier.height(96.dp)) }  // the floating button never hides the last row
            }
        }
    }
}

/** The first row's id the list was last composed with (not state: it changes nothing on screen). */
private class TGModernFirstRow { var id: Long? = null }

/**
 * The two swipe actions of Personalization («Al deslizar un chat hacia la derecha / izquierda»): the
 * action's colour and icon under the row, which springs back once it is done.
 */
@Composable
private fun TGModernSwipeRow(store: TGStore, chat: TGChat, enabled: Boolean, menu: (TGChat) -> Unit,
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
            "mute" -> if (row.muted) store.launch { store.chats.mute(row, false) } else menu(row)
            "folders" -> folders(row)
            "profile" -> profile(row)
            "none" -> Unit
            else -> menu(row)
        }
    }
    TGChatSwipe(store, chat, enabled, perform,
        modifier = if (LocalTGTheme.current.presentation.listAvatars) Modifier else Modifier.tgHeroSource(LocalTGHero.current, chat.id)) { content(perform) }
}

/** One chat: photo, name, time and ticks over the last message, typing or draft, and its badges. */
@Composable
fun TGModernChatRowView(store: TGStore, chat: TGChat, typing: Boolean, modifier: Modifier = Modifier, compact: Boolean = false,
                  lifted: Boolean = false, selected: Boolean = false,
                  /** 4.0.1: what someone is doing there («escribiendo…»), said instead of the last message. */
                  doing: String? = null,
                  /** 4.0.1: «Etiquetas de carpetas»: the folders the chat is in. */
                  tags: List<TGFolder> = emptyList(), showMainApp: Boolean = false) {
    // 5.1.1: the text fits the size and the lines chosen (the picker's compact rows keep the list's text).
    val theme = LocalTGTheme.current.let { if (compact) it else it.listRowTheme }
    val look = theme.presentation
    val largeText = LocalDensity.current.fontScale >= 1.3f
    val lift by animateFloatAsState(if (lifted) 1f else 0f, theme.spring(), label = "lift")
    // «Composición de la interfaz»: row height, photos and their size, times, badges, preview lines,
    // the sizes of names, previews and times, and the separators (style, colour and inset).
    // 5.1.1: marks and counters grow and shrink with the row's text («Tamaño de los chats»).
    val k = theme.listText
    val badge = (22 * k).coerceIn(16f, 32f).dp
    val avatar = if (compact && look.avatarSize == 0) minOf(42.dp, theme.modernListAvatar) else theme.modernListAvatar
    // 5.1.1: the marks, ticks and tags inside the row read the row's scaled text too.
    CompositionLocalProvider(LocalTGTheme.chat(theme)) {
    Row(
        modifier
            .fillMaxWidth()
            .heightIn(min = if (compact) CompactRowHeight else theme.modernRowHeight)
            .graphicsLayer {
                scaleX = 1f + 0.03f * lift
                scaleY = 1f + 0.03f * lift
                shadowElevation = 12.dp.toPx() * lift
            }
            .background(if (selected) theme.selected else if (lifted) theme.panel else Color.Transparent)
            .then(if (lifted) Modifier else Modifier.tgChatSeparator(theme,
                if (look.separatorInset > 0) look.separatorInset.dp else if (look.listAvatars) avatar + 24.dp else 12.dp))
            .padding(horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (look.listAvatars) {
            Box(Modifier.tgHeroSource(LocalTGHero.current, chat.id)) {
                TGListStoryAvatar(store, chat) {
                    TGModernChatAvatar(store, chat, avatar, online = theme.listActivity && chat.online)
                }
            }
            Spacer(Modifier.size(12.dp))
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(if (tags.isEmpty()) 3.dp else 1.dp * k)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = look.listNameAlign.arrangement) {
                    if (chat.kind == "group" || chat.kind == "channel") {
                        Icon(if (chat.kind == "group") TGModernIcons.Group else TGModernIcons.Channel,
                            store.t(if (chat.kind == "group") "Group" else "Channel"), tint = theme.muted,
                            modifier = Modifier.size(15.dp * k))
                        Spacer(Modifier.size(4.dp))
                    }
                    // 5.1: a secret chat is told from the normal one with the same person: a green lock and name, as in
                    // Telegram.
                    if (chat.kind == "secret") {
                        Icon(Icons.Filled.Lock, store.t("Secret chat"), tint = tgReadable(SecretGreen, theme.background), modifier = Modifier.size(15.dp * k))
                        Spacer(Modifier.size(4.dp))
                    }
                    TGVerificationIcon(store, chat.verificationIcon)
                    val peerTitle = when {
                        chat.isSelf -> null
                        chat.kind == "secret" -> tgReadable(SecretGreen, theme.background)
                        else -> theme.peer(store.peerPalette.apply(chat.peerStyle)).nameColor(theme.dark)
                    }
                    TGInlineLabel(store, if (chat.isSelf) store.t("Saved Messages") else chat.name, chat.nameEmoji, chat.emojiStatus,
                        style = theme.style(TGTextStyle.BODY, bold = true, color = peerTitle ?: theme.title,
                            brush = if (peerTitle == null) theme.titleBrush else null)
                            .copy(textAlign = look.listNameAlign.text)
                            .let { if (look.nameFontSize > 0) it.copy(fontSize = look.nameFontSize.sp) else it }, maxLines = if (largeText) Int.MAX_VALUE else 1,
                        overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false))
                    TGModernNameMarks(store, chat)
                    if (chat.muted) {
                        Spacer(Modifier.size(4.dp))
                        Icon(TGModernIcons.Muted, null, tint = theme.muted, modifier = Modifier.size(14.dp * k))
                    }
                }
                Spacer(Modifier.size(6.dp))
                if (look.listTimes) {
                    TGModernTick(store, chat.status)
                    Text(TGModernChatTime.short(chat.date), style = theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush)
                        .let { if (look.metadataFontSize > 0) it.copy(fontSize = look.metadataFontSize.sp) else it })
                }
            }
            if (!compact) Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                val excerpt = remember(chat.preview, chat.previewEmoji, chat.previewFormats) { chat.excerpt() }
                Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = look.listPreviewAlign.arrangement) {
                    if ((!theme.listActivity || !typing) && chat.draft.isEmpty()) TGListThumbnail(store, chat, 18.dp * k)
                    Box(Modifier.weight(1f, fill = look.listPreviewAlign == TGContentAlign.Auto)) {
                        AnimatedContent(typing, transitionSpec = { fadeIn(theme.spring()) togetherWith fadeOut(theme.spring()) },
                            label = "preview") { active ->
                            TGInlineLabel(store,
                                when {
                                    active && theme.listActivity -> buildAnnotatedString {
                                        // 4.0.1: what is being done (recording a voice message, sending a photo…).
                                        withStyle(SpanStyle(color = theme.strong)) { append(doing ?: store.t("Typing…")) }
                                    }
                                    chat.draft.isNotEmpty() -> buildAnnotatedString {
                                        withStyle(SpanStyle(color = theme.danger)) { append(store.t("Draft") + ": ") }
                                        append(chat.draft)
                                    }
                                    else -> buildAnnotatedString {
                                        if (chat.out && chat.preview.isNotEmpty()) {
                                            withStyle(SpanStyle(color = theme.text)) { append(store.t("Tu") + ": ") }
                                        } else chat.previewAuthor?.let { author ->
                                            // 5.1: «Ana: …» in groups, as in Telegram.
                                            withStyle(SpanStyle(color = theme.text)) { append("$author: ") }
                                        }
                                        append(excerpt.styled(theme.secondary, theme.controlStrong))
                                    }
                                },
                                emoji = if ((active && theme.listActivity)) emptyList() else if (chat.draft.isNotEmpty()) chat.draftEmoji else excerpt.emoji,
                                style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush)
                                    .copy(textAlign = look.listPreviewAlign.text)
                                    .let { if (look.previewFontSize > 0) it.copy(fontSize = look.previewFontSize.sp) else it },
                                // 5.1.1 (2): with the chat's folder tags, they take the last of the lines, as in Telegram.
                                maxLines = if (largeText) Int.MAX_VALUE else look.listPreviewLines(tags.isNotEmpty()), overflow = TextOverflow.Ellipsis,
                                minLines = if (largeText) 1 else look.listPreviewLines(tags.isNotEmpty()),
                            )
                        }
                    }
                }
                Spacer(Modifier.size(6.dp))
                if (showMainApp) TGMainAppShortcut(store, chat, modern = true)
                // 5.1: unread reactions and @-mentions before the counter, as in Telegram.
                if (look.listBadges && chat.pollVotes > 0) {
                    Box(Modifier.size(badge).clip(CircleShape).tgBadge(theme, theme.modernBadge)
                        .clearAndSetSemantics { contentDescription = store.t("Unread poll votes") + " · " + chat.pollVotes },
                        contentAlignment = Alignment.Center) {
                        Icon(TGModernIcons.Poll, null, tint = theme.background, modifier = Modifier.size(14.dp * k))
                    }
                    Spacer(Modifier.size(4.dp))
                }
                if (look.listBadges && chat.reactions > 0) {
                    // The theme's red, with the background's colour on it as every other badge.
                    Box(Modifier.size(badge).clip(CircleShape).background(theme.danger)
                        .clearAndSetSemantics { contentDescription = store.t("Unread reactions") }, contentAlignment = Alignment.Center) {
                        Icon(Icons.Filled.Favorite, null, tint = theme.background, modifier = Modifier.size(13.dp * k))
                    }
                    Spacer(Modifier.size(4.dp))
                }
                if (look.listBadges && chat.mentions > 0) {
                    Box(Modifier.size(badge).clip(CircleShape).tgBadge(theme, theme.modernBadge)
                        .clearAndSetSemantics { contentDescription = store.t("Unread mentions") }, contentAlignment = Alignment.Center) {
                        Icon(TGModernIcons.At, null, tint = theme.background, modifier = Modifier.size(14.dp * k))
                    }
                    Spacer(Modifier.size(4.dp))
                }
                if (look.listBadges) when {
                    chat.hasUnread -> Box(
                        Modifier.height(badge).widthIn(min = badge).clip(CircleShape)
                            .tgBadge(theme, if (chat.muted) theme.muted else theme.modernBadge, !chat.muted).padding(horizontal = 7.dp)
                            .clearAndSetSemantics { contentDescription = tgUnreadLabel(chat, store::t) },
                        contentAlignment = Alignment.Center,
                    ) {
                        Text(if (chat.unread > 0) (if (chat.unread > 999) "999+" else chat.unread.toString()) else "",
                            style = theme.style(TGTextStyle.CAPTION, bold = true, color = theme.background))
                    }
                    chat.pinned -> Icon(TGModernIcons.Pin, null, tint = theme.muted, modifier = Modifier.size(17.dp * k).rotate(45f))
                }
            }
            if (!compact && tags.isNotEmpty()) store.TGFolderTags(tags, modern = true)
        }
    }
    }
}

/** 5.1: Telegram's green for secret chats, made readable on each theme with [tgReadable]. */
private val SecretGreen = Color(0xFF34A853)

/** 5.1: [color] made readable on [background] (see tgReadableArgb in TGChats.kt). */
internal fun tgReadable(color: Color, background: Color): Color = Color(tgReadableArgb(color.toArgb(), background.toArgb()))

/** 5.1: Telegram's marks after a name: the verified seal, and SCAM or FAKE in a red outline (Material 3's small
 *  outlined label). */
@Composable
private fun TGModernNameMarks(store: TGStore, chat: TGChat) {
    val theme = LocalTGTheme.current
    if (chat.verified) {
        Spacer(Modifier.size(4.dp))
        Icon(Icons.Filled.CheckCircle, store.t("Verified"), tint = theme.modernBadge, modifier = Modifier.size(16.dp))
    }
    if (chat.scam || chat.fake) {
        val word = store.t(if (chat.scam) "Scam" else "Fake")
        Spacer(Modifier.size(4.dp))
        Text(word.uppercase(), style = theme.style(TGTextStyle.CAPTION, bold = true, color = theme.danger), maxLines = 1,
            modifier = Modifier.border(1.dp, theme.danger, RoundedCornerShape(4.dp)).padding(horizontal = 4.dp)
                .clearAndSetSemantics { contentDescription = word })
    }
}

/** 5.1: the archive's row at the top of the list: its box, «Archivados» and how many archived chats have news (grey
 *  when they are all muted), as a Material 3 list item. */
@Composable
private fun TGModernArchiveRow(store: TGStore, summary: TGArchiveSummary, modifier: Modifier = Modifier) {
    // 5.1.1: the same text as the chats' rows.
    val theme = LocalTGTheme.current.listRowTheme
    val look = theme.presentation
    val avatar = theme.modernListAvatar
    val spoken = if (summary.chats == 1) store.t("1 chat") else store.t("%d chats").replace("%d", summary.chats.toString())
    Row(
        modifier
            .fillMaxWidth()
            .heightIn(min = theme.modernRowHeight)
            .tgChatSeparator(theme,
                if (look.separatorInset > 0) look.separatorInset.dp else if (look.listAvatars) avatar + 24.dp else 12.dp)
            .padding(horizontal = 12.dp)
            .semantics(mergeDescendants = true) { role = Role.Button },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (look.listAvatars) {
            Box(Modifier.size(avatar).clip(CircleShape).background(theme.muted), contentAlignment = Alignment.Center) {
                Icon(TGModernIcons.Archive, null, tint = theme.background, modifier = Modifier.size(avatar * 0.45f))
            }
            Spacer(Modifier.size(12.dp))
        }
        Text(store.t("Archivados"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.strong), maxLines = 1,
            overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
        if (summary.chats > 0) Box(
            Modifier.height(22.dp).widthIn(min = 22.dp).clip(CircleShape)
                .tgBadge(theme, if (summary.unmuted) theme.modernBadge else theme.muted, summary.unmuted).padding(horizontal = 7.dp)
                .clearAndSetSemantics { contentDescription = spoken },
            contentAlignment = Alignment.Center,
        ) {
            Text(if (summary.chats > 999) "999+" else summary.chats.toString(),
                style = theme.style(TGTextStyle.CAPTION, bold = true, color = theme.background))
        }
    }
}

@Composable
internal fun TGModernTick(store: TGStore, status: String) {
    val theme = LocalTGTheme.current
    val (icon, color) = when (status) {
        "read" -> TGModernIcons.Read to theme.strong
        "sent" -> Icons.Filled.Check to theme.muted
        "pending" -> TGModernIcons.Clock to theme.muted
        "failed" -> Icons.Filled.Warning to theme.danger
        else -> return
    }
    // Phase 4b: TalkBack hears what went wrong; sent and read go unsaid, as in Clásico.
    Icon(icon, when (status) {
        "pending" -> store.t("Pendiente de envio")
        "failed" -> store.t("No enviado")
        else -> null
    }, tint = color, modifier = Modifier.size(16.dp))
    Spacer(Modifier.size(4.dp))
}

/** The chat's photo (/avatar) over its initials on Telegram's gradient while it loads or when there is none. */
@Composable
fun TGModernChatAvatar(store: TGStore, chat: TGChat, size: Dp, online: Boolean = false) {
    val (top, bottom) = if (chat.isSelf) "#72d5fd" to "#2a9ef1"
        else TGChat.PALETTE[chat.palette(LocalTGTheme.current.presentation.peerColors)]
    val photo = if (chat.isSelf) null else rememberTGAvatar(store, chat)
    Box(Modifier.size(size)) {
        Box(
            Modifier.size(size).clip(CircleShape)
                .then(if (photo == null) Modifier.background(Brush.verticalGradient(listOf(TGTheme.hex(top), TGTheme.hex(bottom)))) else Modifier),
            contentAlignment = Alignment.Center,
        ) {
            val image = photo
            when {
                chat.isSelf -> Icon(TGModernIcons.Bookmark, null, tint = Color.White, modifier = Modifier.size(size * 0.45f))
                image != null -> Image(image, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
                else -> Text(remember(chat.name) { chat.initials }, color = Color.White, fontSize = with(LocalDensity.current) { (size * 0.36f).toSp() },
                    fontWeight = androidx.compose.ui.text.font.FontWeight.SemiBold)
            }
        }
        // 4.0.1: «en línea» on the photo, as Telegram's list.
        if (online && !chat.isSelf) TGOnlineDot(size, LocalTGTheme.current.background, store.t("Online"), Modifier.align(Alignment.BottomEnd))
    }
}

// ---- the long-press sheet

/** The chat lifted over the dimmed list with what can be done to it (mute leads to its durations). */
@Composable
private fun TGModernChatMenu(store: TGStore, chat: TGChat, archive: Boolean, onDismiss: () -> Unit, open: (TGModernRoute) -> Unit,
                             select: () -> Unit, folders: () -> Unit, ask: (TGEnding) -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var muting by remember { mutableStateOf(false) }
    fun afterDismiss(action: () -> Unit) {
        scope.launch { sheet.hide() }.invokeOnCompletion { onDismiss(); action() }
    }
    // 5.1: the work ran in the sheet's own scope and was cancelled with it once the sheet had gone; it runs in the store's.
    val finish: (suspend () -> Unit) -> Unit = { work ->
        scope.launch { sheet.hide() }.invokeOnCompletion { onDismiss() }
        store.launch(work)
    }
    fun actions(durations: Boolean) = TGMenuEntries().apply {
        if (durations) {
            listOf("For 1 hour" to 3600L, "For 8 hours" to 8 * 3600L, "For 1 day" to 86400L,
                "For 7 days" to 7 * 86400L, "Forever" to null).forEach { (label, seconds) ->
                item(store.t(label), TGModernIcons.Muted) { finish { store.chats.mute(chat, true, seconds) } }
            }
            item(store.t("Cancelar"), Icons.Filled.Close) { muting = false }
        } else {
            personalize(theme.presentation.menu(TGActionMenu.Chat)) {
                row("select").item(store.t("Select"), Icons.Filled.Check) { onDismiss(); select() }
                row("folder").item(store.t("Add to folder"), TGModernIcons.FolderAdd) { onDismiss(); folders() }
                row("open").item(store.t("Abrir chat"), Icons.AutoMirrored.Filled.ArrowForward) { finish { open(TGModernRoute.Chat(chat)) } }
                // 4.3: Web's «Vista previa»: the chat opens without marking it as read.
                row("preview").item(store.t("Preview"), TGModernIcons.Eye) {
                    store.conversation.previewNext = chat.id
                    finish { open(TGModernRoute.Chat(chat)) }
                }
                // 4.3: the chat's messages for later, over the chat once it is open.
                if (chat.kind != "secret") row("scheduled").item(store.t("Scheduled messages"), TGModernIcons.Calendar) {
                    store.conversation.scheduledNext = chat.id
                    finish { open(TGModernRoute.Chat(chat)) }
                }
                row("read").item(store.t(if (chat.hasUnread) "Marcar como leido" else "Marcar como no leido"),
                    if (chat.hasUnread) TGModernIcons.Read else Icons.Filled.Email) {
                    finish { if (chat.hasUnread) store.chats.markRead(chat) else store.chats.markUnread(chat) }
                }
                row("pin").item(store.t(if (chat.pinned) "Desfijar" else "Fijar"), TGModernIcons.Pin) {
                    finish { store.chats.pin(chat, !chat.pinned) }
                }
                row("mute").item(store.t(if (chat.muted) "Activar sonido" else "Silenciar"),
                    if (chat.muted) TGModernIcons.Sound else TGModernIcons.Muted) {
                    if (chat.muted) finish { store.chats.mute(chat, false) } else muting = true
                }
                row("archive").item(store.t(if (chat.archived) "Desarchivar" else "Archivar"),
                    if (chat.archived) TGModernIcons.Unarchive else TGModernIcons.Archive) {
                    finish { store.chats.archive(chat, !chat.archived) }
                }
                if (chat.pinned) {
                    row("move_up").item(store.t("Move pin up"), Icons.Filled.KeyboardArrowUp) { finish { store.chats.movePin(chat, -1) } }
                    row("move_down").item(store.t("Move pin down"), Icons.Filled.KeyboardArrowDown) { finish { store.chats.movePin(chat, 1) } }
                }
                // Phase 3k: a secret chat with this person, a secret chat's key, or exporting the chat.
                divider()
                store.chatTools(chat) { open(TGModernRoute.Chat(it)) }.forEach { tool ->
                    row(tool.menuId(chat)).item(tool.title(modern = true), tool.icon(), checked = true.takeIf { tool.checked }) {
                        afterDismiss { store.launch(tool.work) }
                    }
                }
                // Phase 3j: «Clear history», «Leave» or «Delete chat»: the question comes once this sheet has gone.
                divider()
                store.endings(chat).forEach { (label, ending) ->
                    row(if (ending.clear) "clear" else "delete").item(store.t(label), if (ending.clear) Icons.Filled.Delete else Icons.AutoMirrored.Filled.ExitToApp,
                        danger = true) {
                        afterDismiss { ask(ending) }
                    }
                }
            }
            if (items.isEmpty()) item(store.t("Cancelar"), Icons.Filled.Close) { onDismiss() }
        }
    }.items
    @Composable fun preview() {
        Row(verticalAlignment = Alignment.CenterVertically) {
            TGModernChatAvatar(store, chat, 44.dp)
            Spacer(Modifier.size(12.dp))
            TGInlineLabel(store, if (chat.isSelf) store.t("Saved Messages") else chat.name, chat.nameEmoji, chat.emojiStatus,
                style = theme.style(TGTextStyle.HEADLINE, bold = true, color = if (chat.isSelf) theme.title else theme.peer(store.peerPalette.apply(chat.peerStyle)).nameColor(theme.dark) ?: theme.title,
                    brush = if (chat.isSelf || theme.peer(store.peerPalette.apply(chat.peerStyle)).nameColor(theme.dark) == null) theme.titleBrush else null), maxLines = 1)
        }
        TGListMenuPreview(store, chat, modern = true) {
            TGModernBubble(chat.preview, chat.out, chat.date, Modifier.padding(vertical = 12.dp), store, chat.previewEmoji, chatPreview = true)
        }
    }
    TGModernMaterial {
        ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheet, containerColor = theme.fill(theme.panel),
            shape = theme.modernSheetShape,
            dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
            // Reserve room for dismissal after the sheet has measured its handle and insets.
            BoxWithConstraints {
                val outside = (LocalConfiguration.current.screenHeightDp * 0.5f).dp
                val limit = (maxHeight - outside).coerceAtLeast(48.dp)
                Column(Modifier.heightIn(max = limit).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(bottom = 24.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    preview()
                    AnimatedContent(muting, transitionSpec = { fadeIn(theme.spring()) togetherWith fadeOut(theme.spring()) },
                        label = "menu") { durations ->
                        Column {
                            actions(durations).forEachIndexed { index, option ->
                                // 5.0.1: Material groups the tools and the destructive endings apart.
                                if (option.dividerBefore && index > 0) HorizontalDivider(Modifier.padding(vertical = 4.dp),
                                    color = theme.muted.copy(alpha = 0.25f))
                                TGModernSheetAction(option.text, option.icon, option.danger, checked = option.checked == true,
                                    action = option.action)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
internal fun TGModernSheetAction(text: String, icon: ImageVector?, danger: Boolean = false, checked: Boolean = false,
                                 action: () -> Unit) {
    val theme = LocalTGTheme.current
    // 5.0.1: an on/off tool (a secret chat's screenshot notices, a export…) shows Material's trailing check, as
    // Clásico shows «✓»; a row with no icon keeps the text aligned instead of crashing.
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp))
            .then(if (checked) Modifier.toggleable(true, role = Role.Checkbox, onValueChange = { action() })
                  else Modifier.clickable(role = Role.Button, onClick = action))
            .padding(horizontal = 8.dp, vertical = 13.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) Icon(icon, null, tint = if (danger) theme.danger else theme.muted, modifier = Modifier.size(22.dp))
        else Spacer(Modifier.size(22.dp))
        Spacer(Modifier.size(16.dp))
        Text(text, style = theme.style(TGTextStyle.BODY, color = if (danger) theme.danger else theme.text),
            textAlign = theme.presentation.menuAlign.text, modifier = Modifier.weight(1f))
        if (checked) Icon(Icons.Filled.Check, null, tint = theme.strong, modifier = Modifier.size(20.dp))
    }
}

/** The chat's last message as a bubble, in the long-press sheet of the list. */
@Composable
fun TGModernBubble(text: String, out: Boolean, date: Long?, modifier: Modifier = Modifier,
                   store: TGStore? = null, emoji: List<TGDraftEmoji> = emptyList(), chatPreview: Boolean = false) {
    val theme = LocalTGTheme.current
    if (text.isEmpty()) return
    // «Burbujas» on: bubbles with «Bubble corners»; off: the plain lines of the web, as in Clásico.
    val filled = theme.bubbles && out
    val bubble = theme.chatShape(out, modern = true, bare = !chatPreview)
    // News also uses this layout but has no chat palette or per-message overrides.
    val ink = (if (chatPreview) theme.bubbleInk(out) else null) ?: if (filled) theme.background else theme.text
    val metadata = if (chatPreview) theme.metadataInk(out) else null
    Box(modifier.fillMaxWidth(), contentAlignment = if (out && theme.bubbles) Alignment.CenterEnd else Alignment.CenterStart) {
        Row(
            Modifier.widthIn(max = 320.dp)
                .then(when {
                    !theme.bubbles -> Modifier
                    !chatPreview -> Modifier.clip(theme.modernBubbleShape).background(theme.panel)
                    else -> Modifier.clip(bubble).tgChatBubble(theme, out,
                        if (out) theme.bubbleOut ?: theme.strong else theme.bubbleIn ?: theme.panel).tgTailInset(bubble)
                })
                .drawBehind {
                    if (out && !theme.bubbles) drawLine(theme.line, Offset(1.5.dp.toPx(), 0f), Offset(1.5.dp.toPx(), size.height),
                        strokeWidth = 3.dp.toPx(), cap = StrokeCap.Round)
                }
                .padding(horizontal = 12.dp, vertical = 8.dp),
            verticalAlignment = Alignment.Bottom,
        ) {
            TGInlineLabel(store, text, emoji, style = if (chatPreview) theme.messageBody(ink, out)
                else theme.style(TGTextStyle.BODY).copy(textAlign = theme.presentation.newsAlign.text),
                modifier = Modifier.weight(1f, fill = false))
            Spacer(Modifier.size(8.dp))
            Text(TGModernChatTime.clock(date), style = theme.style(TGTextStyle.CAPTION2,
                color = metadata ?: if (filled) ink.copy(alpha = 0.7f) else theme.muted, brush = if (chatPreview) theme.metadataBrush(out) else null))
        }
    }
}

// ---- new chat and the floating button

/** «Nuevo chat»: an @username or an international phone, then the chat opens over the list. */
@Composable
private fun TGModernNewChatSheet(store: TGStore, onDismiss: () -> Unit, open: (TGChat) -> Unit) {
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
    TGModernMaterial {
        ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheet, containerColor = theme.fill(theme.panel),
            shape = theme.modernSheetShape,
            dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
            LaunchedEffect(Unit) { delay(250); runCatching { focus.requestFocus() } }
            Column(Modifier.padding(horizontal = 20.dp).padding(bottom = 20.dp).imePadding(),
                verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(store.t("Nuevo chat"), style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.title, brush = theme.titleBrush), modifier = Modifier.tgHeading())
                BasicTextField(
                    value = value,
                    onValueChange = { value = it },
                    singleLine = true,
                    readOnly = busy,
                    textStyle = theme.style(TGTextStyle.BODY),
                    cursorBrush = SolidColor(theme.strong),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Go, autoCorrectEnabled = false),
                    keyboardActions = KeyboardActions(onGo = { go() }),
                    modifier = Modifier.fillMaxWidth().tgPanelEffects(theme, theme.modernFieldShape).clip(theme.modernFieldShape)
                        .tgBackground(theme)
                        .padding(14.dp).focusRequester(focus).semantics { contentDescription = store.t("Nuevo chat") },
                )
                Text(store.t("Introduce un @usuario o telefono internacional."), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                TGModernPrimaryButton(go, enabled = ready) {
                    if (busy) CircularProgressIndicator(color = theme.accentInk, strokeWidth = 2.dp, modifier = Modifier.size(20.dp))
                    else Text(store.t("Continuar"), style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
                }
            }
        }
    }
}

/** A round button over the list that the finger can carry to any corner; it stays where it was left. */
@Composable
private fun TGModernFloatingButton(icon: ImageVector, label: String, moveLabel: String, visible: Boolean, action: () -> Unit) {
    val theme = LocalTGTheme.current
    val context = LocalContext.current
    val haptic = LocalHapticFeedback.current
    val scope = rememberCoroutineScope()
    val prefs = remember { context.getSharedPreferences("tg_native", Context.MODE_PRIVATE) }
    // 0 top start, 1 top end, 2 bottom start, 3 bottom end.
    var corner by remember { mutableIntStateOf(prefs.getInt("floating_corner", 3)) }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val density = LocalDensity.current
        val size = 58.dp
        val margin = 18.dp
        fun place(which: Int): Offset = with(density) {
            val x = if (which % 2 == 0) margin.toPx() else (maxWidth - margin - size).toPx()
            val y = if (which < 2) 120.dp.toPx() else (maxHeight - margin - size).toPx()
            Offset(x, y)
        }
        val position = remember { Animatable(place(corner), Offset.VectorConverter) }
        LaunchedEffect(maxWidth, maxHeight) { position.snapTo(place(corner)) }
        var lifted by remember { mutableStateOf(false) }
        val grow by animateFloatAsState(if (lifted) 1.12f else 1f, theme.spring(), label = "lift")
        val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
        // It shrinks into its own corner while a screen covers the list or the search is open.
        val shown by animateFloatAsState(if (visible) 1f else 0f, theme.spring(), label = "shown")
        if (shown == 0f && !visible) return@BoxWithConstraints
        Box(
            Modifier
                .offset { IntOffset(position.value.x.roundToInt(), position.value.y.roundToInt()) }
                .size(size)
                .graphicsLayer {
                    val scale = grow * (0.5f + 0.5f * shown)
                    scaleX = scale
                    scaleY = scale
                    alpha = shown
                }
                .shadow(if (lifted) 16.dp else 8.dp, CircleShape)
                .tgButtonEffects(theme, CircleShape)
                .clip(CircleShape)
                .tgAccentFill(theme, theme.controlStrong)
                .clickable(enabled = visible, role = Role.Button, onClickLabel = label) { action() }
                // 5.1: the corners are counted from the start side and the button is placed mirrored in right-to-left
                // layouts, so it moved against the finger there; the finger's sideways move is mirrored too.
                .pointerInput(rtl) {
                    var velocity = Offset.Zero
                    detectDragGestures(
                        onDragStart = { lifted = true; haptic.performHapticFeedback(HapticFeedbackType.LongPress) },
                        onDragEnd = {
                            lifted = false
                            val end = position.value + velocity * 0.12f
                            val nearest = (0..3).minBy { (place(it) - end).let { d -> hypot(d.x, d.y) } }
                            corner = nearest
                            prefs.edit().putInt("floating_corner", nearest).apply()
                            haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                            scope.launch { position.animateTo(place(nearest), theme.spring()) }
                        },
                        onDragCancel = {
                            lifted = false
                            scope.launch { position.animateTo(place(corner), theme.spring()) }
                        },
                    ) { change, drag ->
                        change.consume()
                        val amount = if (rtl) Offset(-drag.x, drag.y) else drag
                        velocity = amount / (1f / 60f)
                        scope.launch { position.snapTo(position.value + amount) }
                    }
                }
                .semantics {
                    contentDescription = label
                    customActions = listOf(CustomAccessibilityAction(moveLabel) {
                        corner = (corner + 1) % 4
                        prefs.edit().putInt("floating_corner", corner).apply()
                        scope.launch { position.animateTo(place(corner), theme.spring()) }
                        true
                    })
                },
            contentAlignment = Alignment.Center,
        ) {
            Icon(icon, null, tint = theme.accentInk, modifier = Modifier.size(24.dp))
        }
    }
}

/** The list's times: the hour today, the weekday this week, the date before (app.js's shortTime). */
object TGModernChatTime {
    fun short(seconds: Long?): String = TGChatTime.short(seconds)
    fun clock(seconds: Long?): String = TGChatTime.clock(seconds)
}
