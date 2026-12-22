// 4.0 phase 4a: tablets, foldables and wide windows. The list stays on one side and the conversation
// opens beside it, as app.js render() does when WIDE() holds:
// - «Vista» (automatic, single or double) and the window's width decide it (TGWindowWorkspace), live:
//   turning the device, unfolding it, resizing a free-form window;
// - the divider between both is dragged and keeps its place in `side_width` (1: the list is hidden;
//   a list that covers nearly all the window opens chats full screen); a double tap puts it back;
// - on one stack (a phone), the screens go one over another, as before.
package org.tgas.nativeui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.systemGestureExclusion
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.util.VelocityTracker
import androidx.compose.ui.input.pointer.util.addPointerInputChange
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.onLongClick
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.setProgress
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt

/** What opens beside the list (render(): chat, profile, shared); the lists stay on its side. */
internal val TGRoute.section: TGTab?
    get() = when (this) {
        TGRoute.Contacts -> TGTab.Contacts
        TGRoute.News -> TGTab.News
        TGRoute.Calls -> TGTab.Calls
        TGRoute.Stories -> TGTab.Stories
        is TGRoute.Settings, TGRoute.Devices -> TGTab.Settings
        TGRoute.Archive -> TGTab.Chats
        else -> null
    }

internal val TGRoute.splitTarget: TGSplitTarget?
    get() = when (this) {
        is TGRoute.Chat -> TGSplitTarget(chat)
        is TGRoute.Topic -> TGSplitTarget(chat, topic = topic)
        is TGRoute.Comments -> TGSplitTarget(chat, post = post)
        else -> null
    }

internal val TGRoute.beside: Boolean
    get() = when (this) {
        is TGRoute.Chat, is TGRoute.Topic, is TGRoute.Comments, is TGRoute.Profile, is TGRoute.Shared,
        is TGRoute.Members -> true
        TGRoute.Archive, TGRoute.Contacts, is TGRoute.Settings, TGRoute.Devices, TGRoute.Stories, TGRoute.Calls, TGRoute.News -> false
    }

internal val TGModernRoute.section: TGTab?
    get() = when (this) {
        TGModernRoute.Contacts -> TGTab.Contacts
        TGModernRoute.News -> TGTab.News
        TGModernRoute.Calls -> TGTab.Calls
        TGModernRoute.Stories -> TGTab.Stories
        is TGModernRoute.Settings, TGModernRoute.Devices -> TGTab.Settings
        TGModernRoute.Archive -> TGTab.Chats
        else -> null
    }

internal val TGModernRoute.splitTarget: TGSplitTarget?
    get() = when (this) {
        is TGModernRoute.Chat -> TGSplitTarget(chat)
        is TGModernRoute.Topic -> TGSplitTarget(chat, topic = topic)
        is TGModernRoute.Comments -> TGSplitTarget(chat, post = post)
        else -> null
    }

internal val TGModernRoute.beside: Boolean
    get() = when (this) {
        is TGModernRoute.Chat, is TGModernRoute.Topic, is TGModernRoute.Comments, is TGModernRoute.Profile,
        is TGModernRoute.Shared, is TGModernRoute.Members -> true
        TGModernRoute.Archive, TGModernRoute.Contacts, is TGModernRoute.Settings, TGModernRoute.Devices,
        TGModernRoute.Stories, TGModernRoute.Calls, TGModernRoute.News -> false
    }

/** How much the text grows («Font size» of the system). The web's px grow with the browser's zoom, which
 *  also narrows the window it measures: its widths (WIDE(), the list's) grow with the text here. */
@Composable
internal fun tgTextScale(): Float = LocalDensity.current.fontScale.coerceAtLeast(1f)

/** listCoversAll(): a list dragged over nearly all the window, where a chat opens full screen. */
internal fun tgListCoversAll(sideWidth: Double, viewport: Int, text: Float = 1f): Boolean =
    sideWidth >= 2 && sideWidth >= viewport - 160 * text

/** `.side`'s width (dp): clamp(300px, 34vw, 430px) by default, `side_width` once dragged, 0 when hidden. */
internal fun tgSideWidth(saved: Double, viewport: Int, total: Float, grip: Float, text: Float = 1f): Float = when {
    saved == 1.0 -> 0f
    saved >= 2 -> minOf(saved.toFloat(), total - grip)
    else -> minOf(maxOf(300f * text, viewport * 0.34f), 430f * text, total - grip)
}

/** Row uses absolute offsets. Keep both composition slots, scroll state and
 * the ambient text direction in place; only move the measured panels. */
internal fun tgPanelPositions(total: Int, sizes: IntArray, fromRight: Boolean, out: IntArray) {
    var cursor = if (fromRight) total else 0
    sizes.forEachIndexed { index, size ->
        if (fromRight) cursor -= size
        out[index] = cursor
        if (!fromRight) cursor += size
    }
}

internal fun tgPanelDelta(delta: Float, rtl: Boolean, swap: Boolean): Float =
    if (rtl xor swap) -delta else delta

private object TGSwappedPanels : Arrangement.Horizontal {
    override fun Density.arrange(totalSize: Int, sizes: IntArray, layoutDirection: LayoutDirection, outPositions: IntArray) {
        tgPanelPositions(totalSize, sizes, layoutDirection == LayoutDirection.Ltr, outPositions)
    }
}

/** The list's side, the divider and the conversation's side (`#app.wide`). */
@Composable
internal fun TGWideSplit(
    store: TGStore,
    modern: Boolean,
    side: @Composable BoxScope.() -> Unit,
    main: @Composable BoxScope.() -> Unit,
) {
    val theme = LocalTGTheme.current
    val windows by store.windows.state.collectAsState()
    val viewport = LocalTGWindowWidth.current
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    val density = LocalDensity.current
    val haptics = LocalHapticFeedback.current
    // The web's 7 px bar in Clásico; a hairline with room for a finger in Moderno.
    val grip = if (modern) 16f else 7f
    val swap = theme.presentation.swapPanels
    val owner = store.state.value.account
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val total = maxWidth.value
        var dragging by remember(total, rtl, swap, owner) { mutableStateOf<Float?>(null) }
        var anchor by remember(total, rtl, swap, owner) { mutableStateOf<Int?>(null) }
        val base = tgSideWidth(windows.sideWidth, viewport, total, grip, tgTextScale())
        val width = dragging ?: base
        val shown by animateFloatAsState(width, if (dragging != null) snap() else theme.spring(), label = "side")
        val current by rememberUpdatedState(width)
        val label = store.t("Reset panel sizes")
        val swapLabel = store.t("Swap panels")
        // 5.1: the hidden list was disposed (`if (shown >= 1f)`), so showing it again rebuilt every screen
        // of its side and lost their scroll. It stays composed now, laid out at its last open width and
        // clipped to nothing, out of reach of touch and accessibility.
        val open = remember { floatArrayOf(maxOf(base, 300f)) }
        if (shown >= 1f) open[0] = shown
        val hidden = shown < 1f
        Row(Modifier.fillMaxSize(), horizontalArrangement = if (swap) TGSwappedPanels else Arrangement.Start) {
            Box(
                Modifier
                    .clipToBounds()
                    .then(if (hidden) Modifier.clearAndSetSemantics {} else Modifier)
                    .layout { measurable, constraints ->
                        val reported = if (hidden) 0 else shown.dp.roundToPx()
                        val inner = maxOf(reported, open[0].dp.roundToPx())
                        val placeable = measurable.measure(constraints.copy(minWidth = inner, maxWidth = inner))
                        layout(reported, placeable.height) { placeable.place(0, 0) }
                    }
                    .fillMaxHeight(),
                content = side,
            )
            Box(
                Modifier
                    .width(grip.dp)
                    .fillMaxHeight()
                    // With the list hidden the divider is at the window's edge: the system's back gesture
                    // does not take it there.
                    .systemGestureExclusion()
                    .pointerInput(total, rtl, swap, owner) {
                        var start = 0f
                        val tracker = VelocityTracker()
                        detectHorizontalDragGestures(
                            onDragStart = { start = current; tracker.resetTracking() },
                            onDragEnd = {
                                val final = dragging ?: return@detectHorizontalDragGestures
                                // 5.1: only the distance decided; a quick flick towards the edge left the list
                                // half open. A fast flick now hides it (or opens a hidden one at its default width).
                                val speed = with(density) { tgPanelDelta(tracker.calculateVelocity().x, rtl, swap).toDp().value }
                                // 1 = the list is hidden; a width close to the window hides the chat instead.
                                store.windows.saveSide(when {
                                    final < 80f && speed > 1000f -> 0.0
                                    final < 80f || (final < 200f && speed < -1000f) -> 1.0
                                    else -> final.roundToInt().toDouble()
                                })
                                haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                                dragging = null
                            },
                            onDragCancel = { dragging = null },
                        ) { change, amount ->
                            change.consume()
                            tracker.addPointerInputChange(change)
                            start += with(density) { tgPanelDelta(amount, rtl, swap).toDp().value }
                            val next = start.coerceIn(0f, total - grip)
                            dragging = if (next < 80f) 0f else next
                        }
                    }
                    .pointerInput(total, rtl, swap, owner) {
                        detectTapGestures(
                            onDoubleTap = { store.windows.saveSide(0.0) },
                            onLongPress = {
                                if (dragging == null) {
                                    haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                                    anchor = it.y.roundToInt().coerceIn(0, size.height)
                                }
                            },
                        )
                    }
                    .semantics {
                        contentDescription = label
                        role = Role.Button
                        onClick(label) { store.windows.saveSide(0.0); true }
                        onLongClick(swapLabel) { anchor = 0; true }
                        progressBarRangeInfo = ProgressBarRangeInfo(width, 0f..(total - grip).coerceAtLeast(1f))
                        setProgress { target ->
                            val next = target.coerceIn(0f, total - grip)
                            store.windows.saveSide(if (next < 80f) 1.0 else next.roundToInt().toDouble())
                            true
                        }
                    },
                contentAlignment = Alignment.Center,
            ) {
                anchor?.let { y ->
                    Box(Modifier.align(Alignment.TopCenter).offset { IntOffset(0, y) }) {
                        TGPlainDropdown(true, { anchor = null }) {
                            item(label) { store.windows.saveSide(0.0) }
                            item(swapLabel, checked = swap) {
                                if (owner != null && store.state.value.let { it.account == owner && !it.locked }) {
                                    val settings = store.tabModel("settings") { TGSettings(store) }
                                    store.launch { if (settings.current()) settings.set("p:swap_panels", !swap) }
                                }
                            }
                        }
                    }
                }
                val active = dragging != null
                if (modern) {
                    Box(Modifier.width(if (active) 2.dp else 1.dp).fillMaxHeight().background(theme.separator))
                    Box(Modifier.width(4.dp).height(40.dp).clip(RoundedCornerShape(2.dp))
                        .background(theme.muted.copy(alpha = if (active) 0.9f else 0.35f)))
                } else {
                    Box(Modifier.fillMaxSize().background(if (active) theme.text else theme.line.copy(alpha = 0.35f)))
                }
            }
            Box(Modifier.weight(1f).fillMaxHeight().clipToBounds(), content = main)
        }
    }
}

/** The conversation's side with no chat open: the app's logo, quiet, and «Chats» (`.placeholder`). */
@Composable
internal fun TGWidePlaceholder(store: TGStore, modern: Boolean) {
    val theme = LocalTGTheme.current
    Column(
        Modifier.fillMaxSize().tgBackground(theme).padding(32.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        TGLogo(store, Modifier.widthIn(max = 300.dp).alpha(0.55f))
        Text(store.t("Chats"), style = theme.style(if (modern) TGTextStyle.SUBHEADLINE else TGTextStyle.BODY, color = theme.muted))
    }
}
