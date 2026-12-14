// 4.0 «Diseños», design «Moderno» (the «4 beta» line): the chat list with the
// system's controls and movements. Shares the store and TGTheme with «Clásico»; TGRoot picks the design.
@file:OptIn(ExperimentalMaterial3Api::class)

package org.tgas.nativeui

import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState

import android.content.Context
import android.graphics.BitmapFactory
import android.util.LruCache
import androidx.activity.compose.BackHandler
import androidx.activity.compose.PredictiveBackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.VectorConverter
import androidx.compose.animation.core.animate
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.material.icons.filled.Settings
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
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
import androidx.compose.material3.SwipeToDismissBox
import androidx.compose.material3.SwipeToDismissBoxValue
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRowDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.material3.rememberSwipeToDismissBoxState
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
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.scale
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
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.asImageBitmap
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
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.roundToInt
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map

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
    data class Shared(val chat: TGChat, val kind: String) : TGModernRoute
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
private class TGModernLayer(val id: Int, val route: TGModernRoute, val from: Rect? = null) {
    val shift = Animatable(1f)
    var closing by mutableStateOf(false)
}

private val RowHeight = 76.dp

// Moderno with the person's Personalization: their corners when set, its own round ones otherwise.
private val TGTheme.modernButtonShape get() = RoundedCornerShape(if (buttonRadius > 0) buttonRadius.dp else 14.dp)
internal val TGTheme.modernFieldShape get() = RoundedCornerShape(if (menuRadius > 0) menuRadius.dp else 12.dp)
internal val TGTheme.modernSheetShape: Shape @Composable
    get() = if (menuRadius > 0) RoundedCornerShape(topStart = menuRadius.dp, topEnd = menuRadius.dp) else BottomSheetDefaults.ExpandedShape
internal val TGTheme.modernBubbleShape get() = RoundedCornerShape(if (bubbleRadius > 0) bubbleRadius.dp else 18.dp)
/** The list title: «List title» or the app's name. */
private val TGTheme.listTitle get() = presentation.listTitle.ifEmpty { name }
/** Badges: «Badge colour», or the accent. */
internal val TGTheme.modernBadge get() = presentation.badgeColor ?: strong
/** A row's height: «Row height» when taller, and room for «Preview lines». */
private val TGTheme.modernRowHeight: Dp
    get() = maxOf(presentation.rowHeight.dp, RowHeight) + (20 * (presentation.previewLines - 1)).dp

/** The signed-in app: the list, the screens layered over it and the floating button. */
@Composable
fun TGModernHome(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val chats by store.chats.state.collectAsState()
    val contacts by store.contacts.state.collectAsState()
    val forums by store.forums.state.collectAsState()
    val scope = rememberCoroutineScope()
    val layers = remember { mutableStateListOf<TGModernLayer>() }
    var next by remember { mutableIntStateOf(0) }
    var back by remember { mutableFloatStateOf(0f) }
    var searching by remember { mutableStateOf(false) }
    var composing by remember { mutableStateOf(false) }
    // Phase 4a: the list and the conversation side by side (TGWide.kt), as the workspace measured it.
    var wide by remember { mutableStateOf(false) }
    // 4.0.1: the bottom tab chosen (TGTabs.kt); the tabs on offer follow the option and the settings.
    var tab by remember { mutableStateOf(TGTab.Chats) }
    val tabs = TGTab.shown(store, theme)
    val shownTab = if (tab in tabs) tab else TGTab.Chats
    val keyboard = tgKeyboardUp()
    val unread = chats.chats.count { it.hasUnread && !it.muted }
    val heroes = remember { TGHero() }
    val hero = heroes.takeIf { !wide && !theme.reduceMotion }
    // A screen from the list's side; [fromMain] from the conversation's side, where a chat goes over the
    // chat instead of in its place.
    fun push(route: TGModernRoute, fromMain: Boolean) {
        if (wide && route.beside && !fromMain) layers.removeAll { it.route.beside }
        // 4.0.1: a contact card opened from a row grows out of it.
        // 4.3 (point 16): from a chat, out of the header's photo.
        val from = (route as? TGModernRoute.Profile)?.let { hero?.take(it.chat.id) }
        layers.add(TGModernLayer(next++, route, from))
    }
    val open: (TGModernRoute) -> Unit = { push(it, fromMain = false) }
    val openMain: (TGModernRoute) -> Unit = { push(it, fromMain = true) }
    val close: () -> Unit = { layers.lastOrNull { !it.closing }?.closing = true }
    // On two sides, a screen's «<» closes the top screen of its own side.
    val closeSide: () -> Unit = { layers.lastOrNull { !it.closing && !(wide && it.route.beside) }?.closing = true }
    val closeMain: () -> Unit = { layers.lastOrNull { !it.closing && (!wide || it.route.beside) }?.closing = true }

    LaunchedEffect(chats.account) {
        layers.clear()
        // Phase 3p: «Diseños» of Settings leads back to Settings in the new design.
        store.reopened("modern")?.let { open(TGModernRoute.Settings(it)) }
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
        store.chats.search("")
        searching = false
    }
    // The system's back gesture drags the top screen with the finger (Android 14+ shows it live).
    // 4.0.1: back on another tab's base goes to the chats, as Telegram.
    BackHandler(enabled = layers.isEmpty() && !searching && shownTab != TGTab.Chats) { tab = TGTab.Chats }
    PredictiveBackHandler(enabled = layers.any { !it.closing }) { progress ->
        try {
            progress.collect { back = it.progress }
            close()
        } catch (error: CancellationException) {
            scope.launch { animate(back, 0f, animationSpec = theme.spring()) { value, _ -> back = value } }
            throw error
        }
    }

    TGWindowWorkspace(store, modern = true, openMain = { open(TGModernRoute.Chat(it)) }) {
      CompositionLocalProvider(LocalTGHero provides hero) {
        val windows by store.windows.state.collectAsState()
        val viewport = LocalTGWindowWidth.current
        val nowWide = LocalTGWindowWide.current &&
            !(tgListCoversAll(windows.sideWidth, viewport, tgTextScale()) && layers.any { it.route.beside })
        SideEffect { wide = nowWide }
        val top = layers.lastOrNull()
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
                ) { TGModernSharedScreen(store, route.chat, route.kind, close) }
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
                TGModernRoute.Stories -> TGStoriesScreen(store, modern = true, { open(TGModernRoute.Chat(it)) }, close)
                TGModernRoute.News -> TGNewsScreen(store, modern = true, { chat, message ->
                    open(TGModernRoute.Chat(chat))
                    store.launch { store.conversation.jumpWhenOpen(chat.id, message) }
                }, close)
                TGModernRoute.Calls -> TGCallsScreen(store, modern = true, { open(TGModernRoute.Chat(it)) }, close)
            }
        }
        // The screens of one side over [base] (the list, or the empty side): it slides away under the top one.
        val stack: @Composable (List<TGModernLayer>, (TGModernRoute) -> Unit, () -> Unit, @Composable () -> Unit) -> Unit =
            { pane, go, shut, base ->
                val paneTop = pane.lastOrNull()
                val drag = if (paneTop != null && paneTop === top) back else 0f
                val cover = paneTop?.let { 1f - max(it.shift.value, drag) }?.coerceIn(0f, 1f) ?: 0f
                // Phase 4b: what a screen covers whole is out of TalkBack's reach (it read the list's rows under the chat).
                // 4.0.1: under a card that grows from its row the base stays in place.
                val slide = if (paneTop?.from == null) 0.22f else 0f
                Box(Modifier.fillMaxSize().graphicsLayer { translationX = -size.width * slide * cover }.tgCovered(cover >= 1f)) { base() }
                if (cover > 0f) Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = 0.45f * cover)))
                pane.forEach { layer ->
                    key(layer.id) {
                        TGModernLayerView(layer, if (layer === top) back else 0f, onGone = { layers.remove(layer); back = 0f },
                            covered = cover >= 1f && layer !== paneTop) {
                            CompositionLocalProvider(LocalTGChatActive provides (layer.id == talking)) { screen(layer.route, go, shut) }
                        }
                    }
                }
            }
        val list: @Composable () -> Unit = {
            TGModernChatListScreen(store, state, chats, archive = false, open = open, close = null,
                searching = searching, onSearching = { searching = it }, compose = { composing = true })
        }
        // 4.0.1: the bottom tabs: over the base of a tab, without a search or the keyboard up.
        val atRoot = if (nowWide) layers.none { !it.route.beside } else layers.isEmpty()
        val showsBar = tabs.isNotEmpty() && atRoot && !searching && !keyboard
        var measuredBar by remember { mutableStateOf(0.dp) }
        val barHeight = tgTabBarSpace(modern = true, measuredBar)
        // With the transparent mode the chats scroll under the floating bar (their last padding keeps the last row
        // clear of it); the other bases end above it.
        val under = theme.transparent && shownTab == TGTab.Chats
        val glassBackdrop = rememberTGGlassBackdrop()
        val barSpace = if (showsBar) barHeight else 0.dp
        val root: @Composable () -> Unit = {
            val route = when (shownTab) {
                TGTab.Chats -> null
                TGTab.Contacts -> TGModernRoute.Contacts
                TGTab.Calls -> TGModernRoute.Calls
                TGTab.Stories -> TGModernRoute.Stories
                TGTab.News -> TGModernRoute.News
                TGTab.Settings -> TGModernRoute.Settings()
            }
            Box(Modifier.fillMaxSize().padding(bottom = if (under) 0.dp else barSpace).tgGlassSource(if (under) glassBackdrop else null)) {
                if (route == null) CompositionLocalProvider(LocalTGTabInset provides (if (under) barSpace else 0.dp)) { list() }
                else CompositionLocalProvider(LocalTGTabRoot provides true) { key(shownTab) { screen(route, open) {} } }
            }
        }
        val bar: @Composable () -> Unit = {
            CompositionLocalProvider(LocalTGGlassBackdrop provides (if (under) glassBackdrop else null)) {
                TGTabBarHost(store, showsBar, tabs, shownTab, unread, modern = true, onHeight = { measuredBar = it }) { tab = it }
            }
        }
        val fab = shownTab == TGTab.Chats && !searching
        if (nowWide) {
            TGWideSplit(store, modern = true, side = {
                val sideLayers = layers.filterNot { it.route.beside }
                stack(sideLayers, open, closeSide, root)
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
            stack(layers, open, close, root)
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
    TGCallSheets(store, modern = true) { open(TGModernRoute.Profile(it)) }
    val secrets by store.secrets.state.collectAsState()
    LaunchedEffect(secrets.endings) {
        val ended = secrets.ended ?: return@LaunchedEffect
        layers.forEach { if (it.route.peer == ended) it.closing = true }
    }
}

@Composable
private fun TGModernLayerView(layer: TGModernLayer, back: Float, onGone: () -> Unit, covered: Boolean = false,
                        content: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    LaunchedEffect(layer.closing) {
        if (!layer.closing) layer.shift.animateTo(0f, theme.spring())
        else {
            layer.shift.snapTo(max(layer.shift.value, back))
            layer.shift.animateTo(1f, theme.spring())
            onGone()
        }
    }
    var origin by remember { mutableStateOf(Offset.Zero) }
    val from = layer.from
    Box(
        Modifier
            .fillMaxSize()
            .onGloballyPositioned { origin = it.positionInRoot() }
            .graphicsLayer {
                val gone = max(layer.shift.value, back)
                if (from == null || size.width <= 0f) {
                    translationX = size.width * gone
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
            .background(theme.background)
            // Touches stop at this layer: the list underneath is not tapped through it.
            .pointerInput(Unit) { awaitPointerEventScope { while (true) awaitPointerEvent() } }
            .tgCovered(covered)
    ) {
        content()
        // 4.3 (point 16): once it starts to go (back pressed or the back gesture begun), the screen takes no more
        // touches; if the gesture is abandoned, it takes them again.
        if (layer.closing || back > 0f) {
            Box(Modifier.matchParentSize().pointerInput(Unit) {
                awaitPointerEventScope { while (true) awaitPointerEvent().changes.forEach { it.consume() } }
            })
        }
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
    var menuFor by remember { mutableStateOf<TGChat?>(null) }
    val selection = remember(chats.account, archive) { TGListSelection() }
    val section = if (archive) "archived" else "chats"
    val query = if (archive) chats.archiveQuery else chats.query
    val changeQuery: (String) -> Unit = if (archive) store.chats::searchArchive else store.chats::search
    fun openResult(route: TGModernRoute) {
        if (route is TGModernRoute.Chat) store.chats.rememberSearch(query, section)
        open(route)
    }
    // Phase 3j: «Clear history», «Leave» or «Delete chat» asked for in a chat's sheet.
    var ending by remember { mutableStateOf<TGEnding?>(null) }
    if (archive) {
        LaunchedEffect(Unit) { store.chats.loadArchived() }
        DisposableEffect(Unit) { onDispose { store.chats.closeArchive() } }
    }

    Box(Modifier.fillMaxSize()) { TGBackdrop(store) }
    // 4.0.1: «Modo transparente»: the bar, the search and the folders float as one island of glass over the rows,
    // which scroll under it (their first padding is its height).
    val glass = theme.transparent
    val density = LocalDensity.current
    var headerHeight by remember { mutableStateOf(0.dp) }
    val ids = listOf<Long?>(null) + chats.folders.map { it.id }
    val paged = !archive && chats.folders.isNotEmpty() && !searching
    val pager = rememberPagerState(initialPage = ids.indexOf(chats.folder).coerceAtLeast(0)) { ids.size }
    if (paged) TGSyncFolderPager(store, chats.folder, ids, pager)
    val header: @Composable () -> Unit = {
        TGModernListBar(store, state, archive, searching, query, changeQuery, { store.chats.rememberSearch(query, section) }, close,
            onSearching = { value -> onSearching(value); if (!value) { store.chats.rememberSearch(query, section); changeQuery("") } },
            open = open, compose = compose)
        chats.account?.let { account ->
            TGSelectionBar(store, selection, chats.rows(archive), account, modern = true)
            if (searching && query.isEmpty()) TGRecentChatSearch(store, account, section, modern = true, search = changeQuery,
                modifier = Modifier.padding(horizontal = 16.dp)) { openResult(TGModernRoute.Chat(it)) }
        }
        if (paged) {
            PrimaryScrollableTabRow(
                selectedTabIndex = pager.currentPage.coerceIn(0, ids.lastIndex),
                containerColor = Color.Transparent,
                contentColor = theme.controlStrong,
                edgePadding = 8.dp,
                divider = {},
                indicator = {
                    TabRowDefaults.PrimaryIndicator(
                        Modifier.tabIndicatorOffset(pager.currentPage.coerceIn(0, ids.lastIndex), matchContentSize = true),
                        width = Dp.Unspecified, color = theme.controlStrong)
                },
            ) {
                ids.forEachIndexed { index, id ->
                    val on = pager.currentPage == index
                    Tab(selected = on, onClick = { scope.launch { pager.animateScrollToPage(index) } },
                        selectedContentColor = theme.controlStrong, unselectedContentColor = theme.secondary,
                        text = {
                            val folder = chats.folders.firstOrNull { it.id == id }
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                                TGInlineLabel(store, folder?.title ?: store.t("Todos los chats"), folder?.emoji.orEmpty(),
                                    style = theme.style(TGTextStyle.SUBHEADLINE, bold = on, color = if (on) theme.controlStrong else theme.secondary),
                                    maxLines = 1)
                                if (folder != null) TGFolderCount(remember(folder, chats.chats) { folder.unreadChats(chats.chats) }, modern = true)
                            }
                        })
                }
            }
        }
    }
    val rows: @Composable () -> Unit = {
        CompositionLocalProvider(LocalTGTopInset provides (if (glass) headerHeight else 0.dp)) {
            if (paged) {
                HorizontalPager(pager, Modifier.fillMaxSize(), key = { ids.getOrNull(it) ?: -1L }, beyondViewportPageCount = 1) { page ->
                    TGModernChatRows(store, state, chats, chats.rows(folderId = ids.getOrNull(page)), archive, ::openResult, selection) { menuFor = it }
                }
            } else {
                TGModernChatRows(store, state, chats, chats.rows(archive = archive), archive, ::openResult, selection) { menuFor = it }
            }
        }
    }
    if (glass) {
        val backdrop = rememberTGGlassBackdrop()
        Box(Modifier.fillMaxSize()) {
            Box(Modifier.fillMaxSize().tgGlassSource(backdrop)) { rows() }
            Column(
                Modifier.padding(horizontal = 10.dp, vertical = 6.dp).fillMaxWidth()
                    .tgGlass(theme, RoundedCornerShape(26.dp), backdrop)
                    .onSizeChanged { headerHeight = with(density) { it.height.toDp() } + 12.dp },
            ) { header() }
        }
    } else {
        Column(Modifier.fillMaxSize()) {
            header()
            rows()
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
                    BasicTextField(
                        value = query,
                        onValueChange = changeQuery,
                        singleLine = true,
                        textStyle = theme.style(TGTextStyle.BODY),
                        cursorBrush = SolidColor(theme.strong),
                        keyboardActions = androidx.compose.foundation.text.KeyboardActions(onSearch = { submit(); defaultKeyboardAction(ImeAction.Search) }),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search, autoCorrectEnabled = false),
                        modifier = Modifier.weight(1f).focusRequester(focus).semantics { contentDescription = store.t("Buscar") },
                        decorationBox = { field ->
                            Box {
                                if (query.isEmpty()) Text(store.t("Buscar"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
                                field()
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
                    } else Spacer(Modifier.size(12.dp))
                    val connecting = state.connection.isNotEmpty() && state.connection != "online"
                    Column(Modifier.weight(1f), horizontalAlignment = if (centred) Alignment.CenterHorizontally else Alignment.Start) {
                        Text(if (archive) store.t("Archivados") else theme.listTitle, modifier = Modifier.semantics { heading() },
                            style = theme.style(TGTextStyle.TITLE3, color = theme.title).copy(fontWeight = theme.titleWeight)
                                .let { if (theme.presentation.headerFontSize > 0) it.copy(fontSize = theme.presentation.headerFontSize.sp) else it },
                            maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
                        val sub = when {
                            connecting -> store.t("Conectando...")
                            theme.presentation.showOnline && !archive -> store.t("En linea")
                            else -> null
                        }
                        AnimatedContent(sub, transitionSpec = { fadeIn(theme.spring()) togetherWith fadeOut(theme.spring()) },
                            label = "status") { text ->
                            if (text != null) Text(text, style = theme.style(TGTextStyle.CAPTION, color = theme.secondary), maxLines = 1)
                        }
                    }
                }
            }
        }
        if (!searching) IconButton({ onSearching(true) }) { Icon(Icons.Filled.Search, store.t("Buscar"), tint = theme.controlStrong) }
        if (!archive && !searching) {
            if (theme.presentation.primaryAction == "compose") {
                IconButton(compose) { Icon(Icons.Filled.Create, store.t("Nuevo chat"), tint = theme.controlStrong) }
            }
            Box {
                IconButton({ menu = true; designs = false }) { Icon(Icons.Filled.MoreVert, store.t("More options"), tint = theme.controlStrong) }
                TGModernMaterial {
                    androidx.compose.runtime.key(theme.systemMenus && designs) {
                        TGActionDropdown(menu, { menu = false }, containerColor = theme.fill(theme.panel), shape = theme.modernFieldShape,
                            modifier = Modifier.tgPanelEffects(theme, theme.modernFieldShape)) {
                          if (designs) {
                            // «Diseños»: the designs as choices, the one in use with a check.
                            item(store.t("Diseños"), Icons.AutoMirrored.Filled.ArrowBack) { designs = false; menu = true }
                            divider()
                            TGDesign.BUILTIN.forEach { design ->
                                item(store.t(design.name), if (design.id == theme.design) Icons.Filled.Check else null) {
                                    menu = false
                                    if (design.id != theme.design) scope.launch { store.setDesign(design.id) }
                                }
                            }
                          } else {
                            // Without the floating button («Botón flotante» off) and without the compose icon.
                            if (!theme.floatingButton && theme.presentation.primaryAction != "compose") {
                                item(store.t("Nuevo chat"), Icons.Filled.Create) { menu = false; compose() }
                            }
                            // 4.0.1: what the bottom tabs already open leaves the menu.
                            val tabs = TGTab.shown(store, theme)
                            if (TGTab.Contacts !in tabs) {
                                item(store.t("Contactos"), Icons.Filled.Person) { menu = false; open(TGModernRoute.Contacts) }
                            }
                            item(store.t("Nuevo grupo"), TGModernIcons.Group) {
                                menu = false
                                store.contacts.show(TGContactForm.Community(channel = false))
                            }
                            item(store.t("New channel"), TGModernIcons.Channel) {
                                menu = false
                                store.contacts.show(TGContactForm.Community(channel = true))
                            }
                            item(store.t("Archivados"), TGModernIcons.Archive) { menu = false; open(TGModernRoute.Archive) }
                            // 4.2: with every tab hidden the bar is gone, so they come back from here (only when one is hidden).
                            if (theme.tabBar && TGHiddenTabs.names.isNotEmpty()) {
                                item(store.t("Show hidden tabs"), TGModernIcons.Eye) { menu = false; TGHiddenTabs.set(emptySet()) }
                            }
                            item(store.t("Windows"), TGModernIcons.Chat) { menu = false; store.windows.listing(true) }
                            if (TGTab.News !in tabs) {
                                item(store.t("Noticias"), TGModernIcons.News) { menu = false; open(TGModernRoute.News) }
                            }
                            if (store.calls.historyOn && TGTab.Calls !in tabs) {
                                item(store.t("Calls"), TGModernIcons.Call) { menu = false; open(TGModernRoute.Calls) }
                            }
                            if ("stories" !in state.featuresOff && TGTab.Stories !in tabs) {
                                item(store.t("Stories"), TGModernIcons.Stories) { menu = false; open(TGModernRoute.Stories) }
                            }
                            item(store.t("Descargas"), TGModernIcons.Download) { menu = false; store.downloads.show() }
                            item(store.t("Saved Messages"), TGModernIcons.Bookmark) {
                                menu = false
                                scope.launch { store.chats.savedMessages()?.let { open(TGModernRoute.Chat(it)) } }
                            }
                            item(store.t("Reconnect"), Icons.Filled.Refresh) { menu = false; scope.launch { store.chats.reconnect() } }
                            divider()
                            if (TGTab.Settings !in tabs) {
                                item(store.t("Ajustes"), Icons.Filled.Settings) { menu = false; open(TGModernRoute.Settings()) }
                            }
                            item(store.t("Diseños"), TGModernIcons.Palette) { designs = true; menu = true }
                          }
                        }
                    }
                }
            }
        }
    }
}

@Composable
internal fun TGModernMenuItem(text: String, icon: ImageVector?, danger: Boolean = false, action: () -> Unit) {
    val theme = LocalTGTheme.current
    DropdownMenuItem(
        text = { Text(text, style = theme.style(TGTextStyle.BODY, color = if (danger) theme.danger else theme.text)) },
        leadingIcon = {
            if (icon != null) Icon(icon, null, tint = if (danger) theme.danger else theme.muted, modifier = Modifier.size(20.dp))
            else Box(Modifier.size(20.dp))
        },
        onClick = action,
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
    menu: (TGChat) -> Unit,
) {
    val theme = LocalTGTheme.current
    val hero = LocalTGHero.current
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    val rowPx = with(LocalDensity.current) { theme.modernRowHeight.toPx() }
    var refreshing by remember { mutableStateOf(false) }
    var dragging by remember { mutableStateOf<Long?>(null) }
    var offset by remember { mutableFloatStateOf(0f) }
    val searching = chats.query.isNotBlank()
    val pinned = rows.takeWhile { it.pinned }.size
    val from = rows.indexOfFirst { it.id == dragging }
    val steps = if (from < 0) 0 else (offset / rowPx).roundToInt().coerceIn(-from, max(0, pinned - 1 - from))
    // While a pinned chat is carried, the others make room for it at once.
    val shown = if (dragging != null && from >= 0) TGChats.reordered(rows, dragging!!, steps) else rows
    // The list keeps its place by key: when the first rows change order (a pin carried down, a new
    // message on top) it would follow the old first row down. At the top, the top stays in view.
    val list = rememberLazyListState()
    val atTop by remember { derivedStateOf { list.firstVisibleItemIndex == 0 && list.firstVisibleItemScrollOffset == 0 } }
    val first = remember { TGModernFirstRow() }
    val firstId = shown.firstOrNull()?.id
    if (firstId != first.id) {
        if (atTop && first.id != null) list.requestScrollToItem(0)
        first.id = firstId
    }

    val unjoined = rememberFolderUnjoined(store, chats, archive)
    TGModernMaterial {
        PullToRefreshBox(
            isRefreshing = refreshing,
            onRefresh = { scope.launch { refreshing = true; store.chats.refresh(); refreshing = false } },
            modifier = Modifier.fillMaxSize(),
        ) {
            // 4.0.1: under a floating header or tab bar (Moderno's transparent mode) the rows keep clear of them.
            LazyColumn(Modifier.fillMaxSize(), state = list,
                contentPadding = PaddingValues(top = LocalTGTopInset.current, bottom = LocalTGTabInset.current)) {
                if (rows.isEmpty()) item("empty") {
                    val loading = if (archive) chats.archived == null else !chats.loaded && state.connection != "offline"
                    Box(Modifier.fillMaxWidth().height(140.dp), contentAlignment = Alignment.Center) {
                        Text(store.t(if (loading) "Cargando..." else "No hay chats."), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted))
                    }
                }
                items(shown, key = { it.id }, contentType = { "chat" }) { chat ->
                    val carried = chat.id == dragging
                    val selecting = selection.ids.isNotEmpty()
                    val canDrag = chat.pinned && !searching && !selecting
                    Box(
                        (if (carried) Modifier.zIndex(1f) else Modifier.animateItem(fadeInSpec = null, fadeOutSpec = null,
                            placementSpec = theme.spring()))
                    ) {
                        TGModernSwipeRow(store, chat, enabled = dragging == null && selection.ids.isEmpty(), menu = menu, folders = { selection.foldersFor = listOf(it.id) }, profile = { hero?.mark(it.id); open(TGModernRoute.Profile(it)) }) { perform ->
                            TGModernChatRowView(
                                store, chat, typing = chats.typing(chat.id), doing = chats.activity(chat.id, store::t),
                                tags = if (theme.folderTags) chats.tags(chat.id) else emptyList(),
                                lifted = carried, selected = chat.id in selection.ids,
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
                                        awaitEachGesture {
                                            val down = awaitFirstDown()
                                            var cancelled = false
                                            val up = withTimeoutOrNull(viewConfiguration.longPressTimeoutMillis) {
                                                waitForUpOrCancellation().also { if (it == null) cancelled = true }
                                            }
                                            if (cancelled) return@awaitEachGesture
                                            if (up != null) {
                                                up.consume()
                                                if (selecting) selection.toggle(chat.id) else open(TGModernRoute.Chat(chat))
                                                return@awaitEachGesture
                                            }
                                            haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                                            if (selecting) { selection.toggle(chat.id); return@awaitEachGesture }
                                            if (!canDrag) {
                                                menu(chat)
                                                return@awaitEachGesture
                                            }
                                            dragging = chat.id
                                            offset = 0f
                                            var moved = 0f
                                            drag(down.id) { change ->
                                                val delta = change.positionChange().y
                                                offset += delta
                                                moved = max(moved, abs(offset))
                                                change.consume()
                                            }
                                            val index = rows.indexOfFirst { it.id == chat.id }
                                            val count = if (index < 0) 0 else (offset / rowPx).roundToInt()
                                                .coerceIn(-index, max(0, pinned - 1 - index))
                                            if (count != 0) scope.launch { store.chats.movePin(chat, count) }
                                            dragging = null
                                            offset = 0f
                                            if (count == 0 && moved < 12.dp.toPx()) menu(chat)
                                        }
                                    },
                            )
                        }
                    }
                }
                // 4.3 (punto 18): the open shared folder's chats you are not in, with «Join».
                if (!archive && !searching) tgFolderUnjoined(store, chats, unjoined, modern = true,
                    join = { peer -> scope.launch { unjoined.join(peer, store) } },
                    open = { peer -> open(TGModernRoute.Chat(peer.chat)) })
                if (!archive && chats.query.trim().length >= 2) {
                    item("global-title") {
                        Text(store.t("Search in Telegram"), style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = theme.muted),
                            modifier = Modifier.padding(start = 16.dp, top = 14.dp, bottom = 6.dp))
                    }
                    val found = chats.global
                    when {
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
                                    modifier = Modifier.clickable { if (selection.ids.isNotEmpty()) selection.toggle(chat.id) else open(TGModernRoute.Chat(chat)) })
                            }
                            items(found.messages.size, key = { "m-$it" }, contentType = { "found" }) { index ->
                                val item = found.messages[index]
                                val chat = TGChat(id = item.peer, name = item.name, preview = item.text, date = item.date, previewEmoji = item.emoji)
                                TGModernChatRowView(store, chat, typing = false, modifier = Modifier.clickable { if (selection.ids.isNotEmpty()) selection.toggle(chat.id) else open(TGModernRoute.Chat(chat)) })
                            }
                        }
                    }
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
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    val current by rememberUpdatedState(chat)
    // The web reads the finger's direction on screen; in right-to-left layouts «start» is the right.
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    val toEnd = if (rtl) theme.swipeLeft else theme.swipeRight
    val toStart = if (rtl) theme.swipeRight else theme.swipeLeft
    val perform: (String) -> Unit = { action ->
        val row = current
        haptic.performHapticFeedback(HapticFeedbackType.LongPress)
        when (action) {
            "read" -> scope.launch { if (row.hasUnread) store.chats.markRead(row) else store.chats.markUnread(row) }
            "archive" -> scope.launch { store.chats.archive(row, !row.archived) }
            "pin" -> scope.launch { store.chats.pin(row, !row.pinned) }
            "mute" -> if (row.muted) scope.launch { store.chats.mute(row, false) } else menu(row)
            "folders" -> folders(row)
            "profile" -> profile(row)
            "none" -> Unit
            else -> menu(row)
        }
    }
    val swipe = rememberSwipeToDismissBoxState(
        confirmValueChange = { value ->
            when (value) {
                SwipeToDismissBoxValue.StartToEnd -> perform(toEnd)
                SwipeToDismissBoxValue.EndToStart -> perform(toStart)
                SwipeToDismissBoxValue.Settled -> Unit
            }
            false
        },
        positionalThreshold = { it * 0.32f },
    )
    SwipeToDismissBox(
        // 4.2: the card grows from the row's photo (TGModernChatRowView); from the row when photos are hidden.
        modifier = if (LocalTGTheme.current.presentation.listAvatars) Modifier else Modifier.tgHeroSource(LocalTGHero.current, chat.id),
        state = swipe,
        enableDismissFromStartToEnd = enabled && toEnd != "none",
        enableDismissFromEndToStart = enabled && toStart != "none",
        backgroundContent = {
            val direction = swipe.dismissDirection
            val action = if (direction == SwipeToDismissBoxValue.StartToEnd) toEnd else toStart
            val armed = swipe.targetValue != SwipeToDismissBoxValue.Settled
            val color by animateColorAsState(
                if (direction == SwipeToDismissBoxValue.Settled) Color.Transparent else when (action) {
                    "read" -> Color(0xFF2F7DE1)
                    "pin" -> Color(0xFFF0932B)
                    "archive" -> Color(0xFF6D7A72)
                    "mute" -> Color(0xFF5B5FC7)
                    else -> theme.selected
                }, label = "swipe")
            val grow by animateFloatAsState(if (armed) 1.15f else 0.85f, theme.spring(), label = "icon")
            Box(Modifier.fillMaxSize().background(color).padding(horizontal = 28.dp),
                contentAlignment = if (direction == SwipeToDismissBoxValue.StartToEnd) Alignment.CenterStart else Alignment.CenterEnd) {
                if (direction != SwipeToDismissBoxValue.Settled) {
                    val (icon, label) = when (action) {
                        "read" -> (if (chat.hasUnread) TGModernIcons.Read else Icons.Filled.Email) to
                            (if (chat.hasUnread) "Marcar como leido" else "Marcar como no leido")
                        "pin" -> TGModernIcons.Pin to (if (chat.pinned) "Desfijar" else "Fijar")
                        "archive" -> (if (chat.archived) TGModernIcons.Unarchive else TGModernIcons.Archive) to
                            (if (chat.archived) "Desarchivar" else "Archivar")
                        "mute" -> (if (chat.muted) TGModernIcons.Sound else TGModernIcons.Muted) to
                            (if (chat.muted) "Activar sonido" else "Silenciar")
                        else -> Icons.Filled.MoreVert to "Menú del chat"
                    }
                    val tint = if (action in setOf("read", "pin", "archive", "mute")) Color.White else theme.strong
                    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.scale(grow)) {
                        Icon(icon, null, tint = tint)
                        Text(store.t(label), style = theme.style(TGTextStyle.CAPTION2, color = tint), maxLines = 1)
                    }
                }
            }
        },
    ) { content(perform) }
}

/** One chat: photo, name, time and ticks over the last message, typing or draft, and its badges. */
@Composable
fun TGModernChatRowView(store: TGStore, chat: TGChat, typing: Boolean, modifier: Modifier = Modifier, compact: Boolean = false,
                  lifted: Boolean = false, selected: Boolean = false,
                  /** 4.0.1: what someone is doing there («escribiendo…»), said instead of the last message. */
                  doing: String? = null,
                  /** 4.0.1: «Etiquetas de carpetas»: the folders the chat is in. */
                  tags: List<TGFolder> = emptyList()) {
    val theme = LocalTGTheme.current
    val look = theme.presentation
    val largeText = LocalDensity.current.fontScale >= 1.3f
    val lift by animateFloatAsState(if (lifted) 1f else 0f, theme.spring(), label = "lift")
    // «Composición de la interfaz»: row height, photos and their size, times, badges, preview lines,
    // the sizes of names, previews and times, and the separators (style, colour and inset).
    val avatar = if (look.avatarSize > 0) look.avatarSize.dp else if (compact) 42.dp else 54.dp
    Row(
        modifier
            .fillMaxWidth()
            .heightIn(min = if (compact) 60.dp else theme.modernRowHeight)
            .graphicsLayer {
                scaleX = 1f + 0.03f * lift
                scaleY = 1f + 0.03f * lift
                shadowElevation = 12.dp.toPx() * lift
            }
            .background(if (selected) theme.selected else if (lifted) theme.panel else Color.Transparent)
            .then(if (lifted) Modifier else Modifier.tgSeparator(theme, if (look.separators == "none") "none" else "solid",
                if (look.separatorInset > 0) look.separatorInset.dp else if (look.listAvatars) avatar + 24.dp else 12.dp))
            .padding(horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (look.listAvatars) {
            Box(Modifier.tgHeroSource(LocalTGHero.current, chat.id)) {
                TGModernChatAvatar(store, chat, avatar, online = theme.listActivity && chat.online)
            }
            Spacer(Modifier.size(12.dp))
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                if (chat.kind == "group" || chat.kind == "channel") {
                    Icon(if (chat.kind == "group") TGModernIcons.Group else TGModernIcons.Channel,
                        store.t(if (chat.kind == "group") "Group" else "Channel"), tint = theme.muted,
                        modifier = Modifier.size(15.dp))
                    Spacer(Modifier.size(4.dp))
                }
                Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically) {
                    TGInlineLabel(store, if (chat.isSelf) store.t("Saved Messages") else chat.name, chat.nameEmoji, chat.emojiStatus,
                        style = theme.style(TGTextStyle.BODY, bold = true, color = if (chat.isSelf) theme.strong else store.peerPalette.apply(chat.peerStyle).nameColor(theme.dark) ?: theme.strong)
                            .let { if (look.nameFontSize > 0) it.copy(fontSize = look.nameFontSize.sp) else it }, maxLines = if (largeText) Int.MAX_VALUE else 1,
                        overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false))
                    if (chat.muted) {
                        Spacer(Modifier.size(4.dp))
                        Icon(TGModernIcons.Muted, null, tint = theme.muted, modifier = Modifier.size(14.dp))
                    }
                }
                Spacer(Modifier.size(6.dp))
                if (look.listTimes) {
                    TGModernTick(store, chat.status)
                    Text(TGModernChatTime.short(chat.date), style = theme.style(TGTextStyle.CAPTION, color = theme.secondary)
                        .let { if (look.metadataFontSize > 0) it.copy(fontSize = look.metadataFontSize.sp) else it })
                }
            }
            if (!compact) Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.weight(1f)) {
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
                                    }
                                    append(chat.preview)
                                }
                            },
                            emoji = if ((active && theme.listActivity)) emptyList() else if (chat.draft.isNotEmpty()) chat.draftEmoji else chat.previewEmoji,
                    style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary)
                                .let { if (look.previewFontSize > 0) it.copy(fontSize = look.previewFontSize.sp) else it },
                            maxLines = if (largeText) Int.MAX_VALUE else look.previewLines, overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
                Spacer(Modifier.size(6.dp))
                if (look.listBadges) when {
                    chat.hasUnread -> Box(
                        Modifier.height(22.dp).widthIn(min = 22.dp).clip(CircleShape)
                            .background(if (chat.muted) theme.muted else theme.modernBadge).padding(horizontal = 7.dp),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text(if (chat.unread > 0) (if (chat.unread > 999) "999+" else chat.unread.toString()) else "",
                            style = theme.style(TGTextStyle.CAPTION, bold = true, color = theme.background))
                    }
                    chat.pinned -> Icon(TGModernIcons.Pin, null, tint = theme.muted, modifier = Modifier.size(17.dp).rotate(45f))
                }
            }
            if (!compact && tags.isNotEmpty()) TGFolderTags(tags, modern = true)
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

/** Photos already shown, so rows that scroll back in do not ask the core again. */
private val avatarCache = LruCache<String, ImageBitmap>(160)

/** The chat's photo (/avatar) over its initials on Telegram's gradient while it loads or when there is none. */
@Composable
fun TGModernChatAvatar(store: TGStore, chat: TGChat, size: Dp, online: Boolean = false) {
    val (top, bottom) = TGChat.PALETTE[chat.palette]
    // 4.2: only the account: a photo does not draw again with every change of the store (a toast, the connection).
    val account = remember(store) { store.state.map { it.account }.distinctUntilChanged() }.collectAsState(store.state.value.account).value
    val url = if (chat.photo != null && account != null && !chat.isSelf)
        store.client.resource("/avatar", mapOf("peer" to chat.id.toString(), "account_key" to account, "p" to chat.photo)) else null
    val photo by produceState(url?.let { avatarCache.get(it) }, url) {
        if (url == null || value != null) return@produceState
        value = withContext(Dispatchers.IO) {
            runCatching {
                (java.net.URI(url).toURL().openConnection() as java.net.HttpURLConnection).run {
                    connectTimeout = 5_000
                    readTimeout = 15_000
                    try {
                        if (responseCode == 200) inputStream.use { BitmapFactory.decodeStream(it) }?.asImageBitmap() else null
                    } finally {
                        disconnect()
                    }
                }
            }.getOrNull()
        }?.also { avatarCache.put(url, it) }
    }
    Box(Modifier.size(size)) {
        Box(
            Modifier.size(size).clip(CircleShape).background(Brush.verticalGradient(listOf(TGTheme.hex(top), TGTheme.hex(bottom)))),
            contentAlignment = Alignment.Center,
        ) {
            val image = photo
            when {
                chat.isSelf -> Icon(TGModernIcons.Bookmark, null, tint = Color.White, modifier = Modifier.size(size * 0.45f))
                image != null -> Image(image, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
                else -> Text(chat.initials, color = Color.White, fontSize = with(LocalDensity.current) { (size * 0.36f).toSp() },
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
        if (theme.systemMenus) { onDismiss(); action() }
        else scope.launch { sheet.hide() }.invokeOnCompletion { onDismiss(); action() }
    }
    val finish: (suspend () -> Unit) -> Unit = { work ->
        if (theme.systemMenus) { onDismiss(); store.launch(work) }
        else {
            scope.launch { sheet.hide() }.invokeOnCompletion { onDismiss() }
            scope.launch { work() }
        }
    }
    fun actions(durations: Boolean) = TGMenuEntries().apply {
        if (durations) {
            listOf("For 1 hour" to 3600L, "For 8 hours" to 8 * 3600L, "For 1 day" to 86400L,
                "For 7 days" to 7 * 86400L, "Forever" to null).forEach { (label, seconds) ->
                item(store.t(label), TGModernIcons.Muted) { finish { store.chats.mute(chat, true, seconds) } }
            }
            item(store.t("Cancelar"), Icons.Filled.Close) { muting = false }
        } else {
            item(store.t("Select"), Icons.Filled.Check) { onDismiss(); select() }
            item(store.t("Add to folder"), TGModernIcons.Archive) { onDismiss(); folders() }
            item(store.t("Abrir chat"), Icons.AutoMirrored.Filled.ArrowForward) { finish { open(TGModernRoute.Chat(chat)) } }
            // 4.3: Web's «Vista previa»: the chat opens without marking it as read.
            item(store.t("Preview"), TGModernIcons.Eye) {
                store.conversation.previewNext = chat.id
                finish { open(TGModernRoute.Chat(chat)) }
            }
            // 4.3: the chat's messages for later, over the chat once it is open.
            if (chat.kind != "secret") item(store.t("Scheduled messages"), TGModernIcons.Calendar) {
                store.conversation.scheduledNext = chat.id
                finish { open(TGModernRoute.Chat(chat)) }
            }
            item(store.t(if (chat.hasUnread) "Marcar como leido" else "Marcar como no leido"),
                if (chat.hasUnread) TGModernIcons.Read else Icons.Filled.Email) {
                finish { if (chat.hasUnread) store.chats.markRead(chat) else store.chats.markUnread(chat) }
            }
            item(store.t(if (chat.pinned) "Desfijar" else "Fijar"), TGModernIcons.Pin) {
                finish { store.chats.pin(chat, !chat.pinned) }
            }
            item(store.t(if (chat.muted) "Activar sonido" else "Silenciar"),
                if (chat.muted) TGModernIcons.Sound else TGModernIcons.Muted) {
                if (chat.muted) finish { store.chats.mute(chat, false) } else muting = true
            }
            item(store.t(if (chat.archived) "Desarchivar" else "Archivar"),
                if (chat.archived) TGModernIcons.Unarchive else TGModernIcons.Archive) {
                finish { store.chats.archive(chat, !chat.archived) }
            }
            if (chat.pinned) {
                item(store.t("Move pin up"), Icons.Filled.KeyboardArrowUp) { finish { store.chats.movePin(chat, -1) } }
                item(store.t("Move pin down"), Icons.Filled.KeyboardArrowDown) { finish { store.chats.movePin(chat, 1) } }
            }
            // Phase 3k: a secret chat with this person, a secret chat's key, or exporting the chat.
            store.chatTools(chat) { open(TGModernRoute.Chat(it)) }.forEach { tool ->
                item(tool.title(modern = true), tool.icon(), checked = true.takeIf { tool.checked }) {
                    afterDismiss { store.launch(tool.work) }
                }
            }
            // Phase 3j: «Clear history», «Leave» or «Delete chat»: the question comes once this sheet has gone.
            store.endings(chat).forEach { (label, ending) ->
                item(store.t(label), if (ending.clear) Icons.Filled.Delete else Icons.AutoMirrored.Filled.ExitToApp,
                    danger = true) {
                    afterDismiss { ask(ending) }
                }
            }
        }
    }.items
    @Composable fun preview() {
        Row(verticalAlignment = Alignment.CenterVertically) {
            TGModernChatAvatar(store, chat, 44.dp)
            Spacer(Modifier.size(12.dp))
            TGInlineLabel(store, if (chat.isSelf) store.t("Saved Messages") else chat.name, chat.nameEmoji, chat.emojiStatus,
                style = theme.style(TGTextStyle.HEADLINE, bold = true, color = if (chat.isSelf) theme.strong else store.peerPalette.apply(chat.peerStyle).nameColor(theme.dark) ?: theme.strong), maxLines = 1)
        }
        TGModernBubble(chat.preview, chat.out, chat.date, Modifier.padding(vertical = 12.dp), store, chat.previewEmoji)
    }
    if (theme.systemMenus) {
        TGSystemDialog(null, onDismiss) {
            androidx.compose.foundation.layout.BoxWithConstraints(Modifier.fillMaxWidth().background(theme.panel)) {
                val previewHeight = maxHeight * 0.4f
                Column {
                    Column(Modifier.heightIn(max = previewHeight).verticalScroll(rememberScrollState()).padding(16.dp)) {
                        preview()
                    }
                    TGSystemList(actions(muting), Modifier.fillMaxWidth())
                }
            }
        }
        return
    }
    TGModernMaterial {
        ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheet, containerColor = theme.fill(theme.panel),
            shape = theme.modernSheetShape,
            dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
            Column(Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                preview()
                AnimatedContent(muting, transitionSpec = { fadeIn(theme.spring()) togetherWith fadeOut(theme.spring()) },
                    label = "menu") { durations ->
                    Column {
                        actions(durations).forEach { option ->
                            TGModernSheetAction(option.text, requireNotNull(option.icon), option.danger, option.action)
                        }
                    }
                }
            }
        }
    }
}

@Composable
internal fun TGModernSheetAction(text: String, icon: ImageVector, danger: Boolean = false, action: () -> Unit) {
    val theme = LocalTGTheme.current
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button, onClick = action)
            .padding(horizontal = 8.dp, vertical = 13.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, null, tint = if (danger) theme.danger else theme.muted, modifier = Modifier.size(22.dp))
        Spacer(Modifier.size(16.dp))
        Text(text, style = theme.style(TGTextStyle.BODY, color = if (danger) theme.danger else theme.text))
    }
}

/** The chat's last message as a bubble, in the long-press sheet of the list. */
@Composable
fun TGModernBubble(text: String, out: Boolean, date: Long?, modifier: Modifier = Modifier,
                   store: TGStore? = null, emoji: List<TGDraftEmoji> = emptyList()) {
    val theme = LocalTGTheme.current
    if (text.isEmpty()) return
    // «Burbujas» on: bubbles with «Bubble corners»; off: the plain lines of the web, as in Clásico.
    val filled = theme.bubbles && out
    Box(modifier.fillMaxWidth(), contentAlignment = if (out && theme.bubbles) Alignment.CenterEnd else Alignment.CenterStart) {
        Row(
            Modifier.widthIn(max = 320.dp)
                .then(if (theme.bubbles) Modifier.clip(theme.modernBubbleShape).background(if (out) theme.strong else theme.panel)
                      else Modifier)
                .drawBehind {
                    if (out && !theme.bubbles) drawLine(theme.line, Offset(1.5.dp.toPx(), 0f), Offset(1.5.dp.toPx(), size.height),
                        strokeWidth = 3.dp.toPx(), cap = StrokeCap.Round)
                }
                .padding(horizontal = 12.dp, vertical = 8.dp),
            verticalAlignment = Alignment.Bottom,
        ) {
            TGInlineLabel(store, text, emoji, style = theme.style(TGTextStyle.BODY, color = if (filled) theme.background else theme.text),
                modifier = Modifier.weight(1f, fill = false))
            Spacer(Modifier.size(8.dp))
            Text(TGModernChatTime.clock(date), style = theme.style(TGTextStyle.CAPTION2,
                color = if (filled) theme.background.copy(alpha = 0.7f) else theme.muted))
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
                Text(store.t("Nuevo chat"), style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.strong), modifier = Modifier.tgHeading())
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
                        .background(theme.background)
                        .padding(14.dp).focusRequester(focus).semantics { contentDescription = store.t("Nuevo chat") },
                )
                Text(store.t("Introduce un @usuario o telefono internacional."), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                TGModernPrimaryButton(go, enabled = ready) {
                    if (busy) CircularProgressIndicator(color = theme.background, strokeWidth = 2.dp, modifier = Modifier.size(20.dp))
                    else Text(store.t("Continuar"), style = theme.style(TGTextStyle.HEADLINE, color = theme.background))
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
                .background(theme.controlStrong)
                .clickable(enabled = visible, role = Role.Button, onClickLabel = label) { action() }
                .pointerInput(Unit) {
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
                    ) { change, amount ->
                        change.consume()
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
            Icon(icon, null, tint = theme.background, modifier = Modifier.size(24.dp))
        }
    }
}

/** The list's times: the hour today, the weekday this week, the date before (app.js's shortTime). */
object TGModernChatTime {
    fun short(seconds: Long?): String {
        if (seconds == null || seconds <= 0) return ""
        val date = Date(seconds * 1000)
        val now = Calendar.getInstance()
        val then = Calendar.getInstance().apply { time = date }
        if (now.get(Calendar.YEAR) == then.get(Calendar.YEAR) && now.get(Calendar.DAY_OF_YEAR) == then.get(Calendar.DAY_OF_YEAR)) {
            return clock(seconds)
        }
        if (System.currentTimeMillis() - date.time < 7 * 86_400_000L) return SimpleDateFormat("EEE", tgDateLocale).format(date)
        return SimpleDateFormat("dd/MM/yy", Locale.getDefault()).format(date)
    }

    fun clock(seconds: Long?): String =
        if (seconds == null || seconds <= 0) "" else SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(seconds * 1000))
}
