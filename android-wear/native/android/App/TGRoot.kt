// 4.0: the Compose interface's root and its first screens: start, sign-in, lock and account choice.
// Once signed in it shows the chat list (TGChatList.kt); the rest arrives in phases 2b and 3
// (native/PANTALLAS-4.0.md).
package org.tgas.nativeui

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.exclude
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.key
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.hapticfeedback.HapticFeedback
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.graphics.toArgb
import androidx.core.view.WindowCompat
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay

/** The haptic engine with «Vibración» off. */
private object TGQuietHaptics : HapticFeedback {
    override fun performHapticFeedback(hapticFeedbackType: HapticFeedbackType) = Unit
}

/**
 * The room the host view already leaves around this interface inside the window, in pixels: none in
 * an edge-to-edge activity (the preview), the system bars and the keyboard in TeleGraph's activity,
 * whose content is laid out between them.
 */
@Composable
private fun rememberHostInsets(): WindowInsets {
    val view = LocalView.current
    var room by remember { mutableStateOf(IntArray(4)) }
    DisposableEffect(view) {
        fun measure() {
            val place = IntArray(2)
            view.getLocationInWindow(place)
            val window = view.rootView
            val next = intArrayOf(place[0], place[1], (window.width - place[0] - view.width).coerceAtLeast(0),
                (window.height - place[1] - view.height).coerceAtLeast(0))
            if (!next.contentEquals(room)) room = next
        }
        val listener = android.view.View.OnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> measure() }
        view.addOnLayoutChangeListener(listener)
        measure()
        onDispose { view.removeOnLayoutChangeListener(listener) }
    }
    return WindowInsets(room[0], room[1], room[2], room[3])
}

private enum class Screen { STARTING, LOCK, CHOOSER, LOGIN, READY }

/** Only readers of local resources need to rebuild their addresses on a server change. */
internal val LocalTGResourceKey = compositionLocalOf<Any?> { null }

private fun screenOf(state: TGState): Screen = when {
    !state.started -> Screen.STARTING
    state.locked -> Screen.LOCK
    state.stage == TGStage.CHOOSE_ACCOUNT -> Screen.CHOOSER
    state.stage == TGStage.READY -> Screen.READY
    state.stage == TGStage.LOADING -> Screen.STARTING
    else -> Screen.LOGIN
}

@Composable
fun TGRoot(store: TGStore) {
    TGImageMemory()
    val state by store.state.collectAsState()
    val theme = remember(state.look) { TGTheme.from(state.look) }
    DisposableEffect(store) {
        store.start()
        onDispose { store.stop() }
    }
    // The status and navigation bars in the palette's background, with light or dark icons to match
    // it (not the system theme). TeleGraph's activity keeps its content between the bars, which show
    // the window background on Android 15+ and their own colour before, so both are painted; the web
    // interface's colours come back on leaving.
    val view = LocalView.current
    DisposableEffect(view) {
        val window = (view.context as? android.app.Activity)?.window
        val controller = window?.let { WindowCompat.getInsetsController(it, view) }
        @Suppress("DEPRECATION") val before = window?.let { intArrayOf(it.statusBarColor, it.navigationBarColor) }
        val light = controller?.let { booleanArrayOf(it.isAppearanceLightStatusBars, it.isAppearanceLightNavigationBars) }
        val background = window?.decorView?.background
        // The view TeleGraph's activity paints behind the status bar (tools/android/keyboard_insets.py).
        val statusBar = window?.decorView?.findViewWithTag<android.view.View>("tg-status-bar")
        val statusBackground = statusBar?.background
        onDispose {
            statusBar?.background = statusBackground
            if (window != null && before != null && controller != null && light != null) {
                window.decorView.background = background
                @Suppress("DEPRECATION") window.statusBarColor = before[0]
                @Suppress("DEPRECATION") window.navigationBarColor = before[1]
                controller.isAppearanceLightStatusBars = light[0]
                controller.isAppearanceLightNavigationBars = light[1]
            }
        }
    }
    SideEffect {
        val window = (view.context as? android.app.Activity)?.window ?: return@SideEffect
        val colour = theme.background.toArgb()
        window.decorView.setBackgroundColor(colour)
        window.decorView.findViewWithTag<android.view.View>("tg-status-bar")?.setBackgroundColor(colour)
        @Suppress("DEPRECATION") window.statusBarColor = colour
        @Suppress("DEPRECATION") window.navigationBarColor = colour
        WindowCompat.getInsetsController(window, view).apply {
            isAppearanceLightStatusBars = !theme.dark
            isAppearanceLightNavigationBars = !theme.dark
        }
    }
    val systemHaptics = LocalHapticFeedback.current
    // Phase 3w: a link that leaves for another app does not lock TeleGraph meanwhile.
    val systemLinks = LocalUriHandler.current
    val miniApps = remember(store, state.revision) { TGMiniApps(store, state.account, state.revision) }
    val links = remember(store, systemLinks, miniApps) {
        object : UriHandler {
            override fun openUri(uri: String) {
                // 4.2: a chat folder link opens «Add folder» here instead of leaving for Telegram.
                if (tgIsFolderLink(uri)) { store.folderLink.value = uri; return }
                if (miniApps.openLink(uri)) return
                store.expectExternal()
                systemLinks.openUri(uri)
            }
        }
    }
    CompositionLocalProvider(
        LocalUriHandler provides links,
        LocalTGResourceKey provides state.resourceKey,
        LocalTGMiniApps provides miniApps,
        LocalTGTheme provides theme,
        // «Vibración» off: the screens' haptic taps go nowhere.
        LocalHapticFeedback provides if (theme.haptics) systemHaptics else TGQuietHaptics,
        LocalLayoutDirection provides if (state.rtl) LayoutDirection.Rtl else LayoutDirection.Ltr,
    ) {
        Box(
            Modifier
                .fillMaxSize()
                .background(theme.background)
                // The web view stays underneath: no touch reaches it while this interface is shown.
                .pointerInput(Unit) { awaitPointerEventScope { while (true) awaitPointerEvent() } }
                // Only the part of the system bars and keyboard the host has not already left out: in
                // TeleGraph's activity the content sits between the bars and shrinks with the keyboard.
                .windowInsetsPadding(WindowInsets.safeDrawing.exclude(rememberHostInsets()))
                .consumeWindowInsets(WindowInsets.safeDrawing)
        ) {
            AnimatedContent(
                targetState = screenOf(state),
                transitionSpec = {
                    if (targetState == Screen.LOCK) (fadeIn(theme.spring()) + scaleIn(theme.spring(), initialScale = 1.04f))
                        .togetherWith(fadeOut(theme.spring()))
                    else fadeIn(theme.spring()).togetherWith(fadeOut(theme.spring()) + scaleOut(theme.spring(), targetScale = 0.98f))
                },
                label = "screen",
            ) { screen ->
                // «Diseños»: «Moderno» draws the system's pieces (TGModern*.kt), «Clásico» TeleGraph's own.
                if (screen == Screen.STARTING && state.started && state.stage == TGStage.LOADING && !state.locked &&
                    state.cachedChats && state.startupRows.isNotEmpty()) {
                    key(state.revision) { TGStartupList(store, state) }
                } else if (theme.modern) when (screen) {
                    Screen.STARTING -> TGModernStartingView(store)
                    Screen.LOCK -> TGModernLockView(store, state)
                    Screen.CHOOSER -> TGModernChooserView(store, state)
                    Screen.LOGIN -> TGModernLoginView(store, state)
                    // READY can change owners without a login screen in between. Keep navigation
                    // across a port change, but never carry another account's sheets or selection.
                    Screen.READY -> key(state.account) { TGModernHome(store, state) }
                } else when (screen) {
                    Screen.STARTING -> TGStartingView(store)
                    Screen.LOCK -> TGLockView(store, state)
                    Screen.CHOOSER -> TGChooserView(store, state)
                    Screen.LOGIN -> TGLoginView(store, state)
                    Screen.READY -> key(state.account) { TGHome(store, state) }
                }
            }
            if (!state.started) return@Box
            if (theme.modern) TGModernToast(store, state.toast, Modifier.align(Alignment.TopCenter))
            else TGToast(store, state.toast, Modifier.align(Alignment.BottomCenter))
            // Phase 3w: a new message while the app is open, over every screen of the app in use.
            TGNoticeLayer(store, Modifier.align(Alignment.TopCenter))
            val folderLink by store.folderLink.collectAsState()
            folderLink?.let { link -> key(link) { TGFolderJoinSheet(store, link, theme.modern) { store.folderLink.value = null } } }
            // 4.2: the QR code screen (Settings › Account, a contact card), over everything.
            val qrCode by store.qrCode.collectAsState()
            qrCode?.let { request -> key(request.id) { TGQRScreen(store, request, theme.modern) { store.qrCode.value = null } } }
            if (screenOf(state) == Screen.READY) TGMiniAppHost(miniApps)
        }
    }
}

/** Same rows as the live list, without swipe, pull-to-refresh, menus or calls to open or mark read. */
@Composable
private fun TGStartupList(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().background(theme.bar).padding(16.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(store.t("Conectando..."), style = theme.style(TGTextStyle.BODY, color = theme.title))
            TGSpinner(theme.muted)
        }
        LazyColumn(Modifier.fillMaxSize()) {
            items(state.startupRows, key = { it.id }) { row ->
                val selected = row.id == state.startupPeer
                val tap = Modifier.clickable(onClickLabel = store.t("Abrir chat")) {
                    store.selectStartupChat(state.revision, row.id)
                }
                if (theme.modern) TGModernChatRowView(store, row, false, tap, selected = selected)
                else TGChatRowView(store, row, false, tap, pressed = selected)
            }
        }
    }
}

/** The app's logo over «Conectando... |», as the web's start screen. */
@Composable
fun TGStartingView(store: TGStore) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(18.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally) {
        TGLogo(store)
        // The web's «Conectando... |» with its turning bar.
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(store.t("Conectando...") + " ", style = theme.style(TGTextStyle.BODY, color = theme.muted))
            TGSpinner(theme.muted)
        }
    }
}

/** «TeleGraph» (or the name the person gave the app) in the app's typeface. */
@Composable
fun TGWordmark(modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    Text(theme.name, style = theme.style(TGTextStyle.LARGE_TITLE, bold = true, color = theme.strong),
        modifier = modifier.semantics { heading() })
}

/** Short messages from the core (`toast` events), as the web's #toast: a box on the panel colour
 *  framed in the text colour near the bottom; it rises in and leaves alone. */
@Composable
fun TGToast(store: TGStore, text: String?, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    var shown by remember { mutableStateOf("") }
    if (text != null) shown = text
    LaunchedEffect(text) {
        if (text != null) {
            delay(3_000)
            store.dismissToast(text)
        }
    }
    AnimatedVisibility(
        visible = text != null,
        enter = slideInVertically(theme.spring()) { it } + fadeIn(theme.spring()),
        exit = slideOutVertically(theme.spring()) { it } + fadeOut(theme.spring()),
        modifier = modifier.padding(bottom = theme.emDp(5.5f), start = 16.dp, end = 16.dp),
    ) {
        Text(
            shown,
            style = theme.style(TGTextStyle.BODY),
            textAlign = TextAlign.Center,
            modifier = Modifier
                .fillMaxWidth()
                .clip(theme.menuShape)
                .background(theme.panel)
                .border(1.dp, theme.text, theme.menuShape)
                .clickable { store.dismissToast() }
                .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.6f))
                .semantics { liveRegion = LiveRegionMode.Polite },
        )
    }
}
