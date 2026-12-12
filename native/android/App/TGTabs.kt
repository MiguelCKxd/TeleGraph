// 4.0.1: the bottom tabs («Pestañas inferiores», a native option) of Clásico and Moderno: the chats and the
// screens the list's menu opened, each the base of its own layers. Moderno: a floating bar that imitates
// Telegram's Liquid Glass on iOS 26 (translucent, with its light edge and shadow); Clásico: a terminal line,
// «[Chats]  Contactos  Ajustes». As TGWide.swift's TGTabBar on iOS.
package org.tgas.nativeui

import android.os.Build
import androidx.compose.runtime.Stable
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.layout.boundsInRoot
import androidx.compose.ui.graphics.BlurEffect
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.layer.GraphicsLayer
import androidx.compose.ui.graphics.layer.drawLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

enum class TGTab(
    /** The tab's name, a key the list's menu already translated. */
    val label: String,
) {
    Chats("Chats"), Contacts("Contactos"), Calls("Calls"), Stories("Stories"), News("Noticias"), Settings("Ajustes");

    companion object {
        /** The tabs [store] offers, in Telegram's order with Settings last; none when the option is off. */
        fun shown(store: TGStore, theme: TGTheme): List<TGTab> = if (!theme.tabBar) emptyList() else buildList {
            add(Chats)
            add(Contacts)
            if (store.calls.historyOn) add(Calls)
            if ("stories" !in store.state.value.featuresOff) add(Stories)
            add(News)
            add(Settings)
        }
    }
}

/** What a floating header covers of a list that scrolls under it (Moderno's transparent mode), as its first padding. */
val LocalTGTopInset = compositionLocalOf { 0.dp }

/** 4.0.1: Moderno's glass, imitated: the panel partly clear (enough to read over the rows, since Compose cannot
 *  blur what lies behind a view), lighter at the top, with a thin bright edge and a soft shadow. */
@Composable
fun Modifier.tgGlass(theme: TGTheme, shape: androidx.compose.ui.graphics.Shape, backdrop: TGGlassBackdrop? = null,
                     clear: Boolean = theme.transparent): Modifier =
    shadow(14.dp, shape, ambientColor = Color.Black.copy(alpha = 0.25f), spotColor = Color.Black.copy(alpha = 0.25f))
        .clip(shape)
        // With a blurred backdrop under it the tint can be clearer.
        .then(if (clear) Modifier.tgGlassBlur(backdrop, theme.background) else Modifier)
        .background(theme.panel.copy(alpha = if (!clear) 0.9f else if (backdrop != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) 0.55f else 0.82f))
        .background(Brush.verticalGradient(listOf(Color.White.copy(alpha = 0.10f), Color.Transparent)))
        .border(0.6.dp, Brush.verticalGradient(listOf(Color.White.copy(alpha = 0.35f), theme.line.copy(alpha = 0.25f))), shape)

/** The screen is a bottom tab's base: its «<» (Clásico) or arrow (Moderno) is left out. */
val LocalTGTabRoot = staticCompositionLocalOf { false }

/** What the tab bar covers of a list that scrolls under it (Moderno's transparent mode), as its last padding. */
val LocalTGTabInset = compositionLocalOf { 0.dp }

private fun TGTab.icon(): ImageVector = when (this) {
    TGTab.Chats -> TGModernIcons.Chat
    TGTab.Contacts -> Icons.Filled.Person
    TGTab.Calls -> TGModernIcons.Call
    TGTab.Stories -> TGModernIcons.Stories
    TGTab.News -> TGModernIcons.News
    TGTab.Settings -> Icons.Filled.Settings
}

@Composable
fun TGTabBar(store: TGStore, tabs: List<TGTab>, chosen: TGTab, unread: Int, modern: Boolean,
             modifier: Modifier = Modifier, choose: (TGTab) -> Unit) {
    val theme = LocalTGTheme.current
    val haptic = LocalHapticFeedback.current
    val tap: (TGTab) -> Unit = {
        if (theme.haptics) haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
        choose(it)
    }
    val count: (TGTab) -> String? = { if (it == TGTab.Chats && unread > 0) (if (unread > 99) "99+" else unread.toString()) else null }
    if (modern) {
        val shape = RoundedCornerShape(percent = 50)
        Row(
            modifier
                .padding(horizontal = if (tabs.size > 4) 12.dp else 24.dp, vertical = 6.dp)
                .fillMaxWidth()
                .tgGlass(theme, shape, LocalTGGlassBackdrop.current)
                .padding(4.dp),
        ) {
            tabs.forEach { tab ->
                val selected = tab == chosen
                val pill by animateColorAsState(if (selected) theme.text.copy(alpha = 0.1f) else Color.Transparent, theme.spring(), label = "pill")
                Column(
                    Modifier.weight(1f).heightIn(min = 52.dp).clip(shape).background(pill)
                        .clickable(remember { MutableInteractionSource() }, null, role = Role.Tab) { tap(tab) }
                        .semantics(mergeDescendants = true) {
                            this.selected = selected
                            count(tab)?.let { stateDescription = it }
                        },
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.Center,
                ) {
                    Box {
                        Icon(tab.icon(), null, tint = if (selected) theme.strong else theme.text, modifier = Modifier.size(24.dp))
                        count(tab)?.let {
                            Text(it, style = theme.style(TGTextStyle.CAPTION, bold = true, color = theme.background).copy(fontSize = 10.sp),
                                modifier = Modifier.align(Alignment.TopEnd).offset(x = 12.dp, y = (-5).dp)
                                    .widthIn(min = 17.dp).clip(CircleShape).background(theme.modernBadge)
                                    .padding(horizontal = 4.dp), maxLines = 1)
                        }
                    }
                    Text(store.t(tab.label), style = theme.style(TGTextStyle.CAPTION, bold = true,
                        color = if (selected) theme.strong else theme.text).copy(fontSize = 10.sp),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }
    } else {
        Row(
            modifier.fillMaxWidth()
                .background(if (theme.translucent) theme.background.copy(alpha = 0.9f) else theme.background)
                .border(1.dp, theme.line, RoundedCornerShape(0.dp))
                .padding(horizontal = theme.emDp(0.3f)),
        ) {
            tabs.forEach { tab ->
                val selected = tab == chosen
                val name = store.t(tab.label) + (count(tab)?.let { "($it)" } ?: "")
                // Each name as wide as its letters (a monospaced line), so «[Chats(2)]» is not cut.
                Box(
                    Modifier.weight(name.length + (if (selected) 3f else 1f)).heightIn(min = 44.dp)
                        .clickable(role = Role.Tab) { tap(tab) }
                        .semantics(mergeDescendants = true) {
                            this.selected = selected
                            contentDescription = store.t(tab.label)
                            count(tab)?.let { stateDescription = it }
                        },
                    contentAlignment = Alignment.Center,
                ) {
                    Text(if (selected) "[$name]" else name, style = theme.small(0.85f, if (selected) theme.strong else theme.secondary, bold = selected),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }
    }
}

/** The space a bar of [modern] takes, for what sits above it (the floating button, a list's last row). */
fun tgTabBarHeight(modern: Boolean): Dp = if (modern) 72.dp else 46.dp

/** The bar at the bottom of [visible]'s box: it slides away with the first screen pushed, as Telegram's. */
@Composable
fun TGTabBarHost(store: TGStore, visible: Boolean, tabs: List<TGTab>, chosen: TGTab, unread: Int, modern: Boolean,
                 choose: (TGTab) -> Unit) {
    val theme = LocalTGTheme.current
    Box(androidx.compose.ui.Modifier.fillMaxSize(), contentAlignment = Alignment.BottomCenter) {
        androidx.compose.animation.AnimatedVisibility(
            visible,
            enter = androidx.compose.animation.slideInVertically(theme.spring()) { it } + androidx.compose.animation.fadeIn(),
            exit = androidx.compose.animation.slideOutVertically(theme.spring()) { it } + androidx.compose.animation.fadeOut(),
        ) { TGTabBar(store, tabs, chosen, unread, modern, choose = choose) }
    }
}

/** The keyboard is up: the bar steps aside (the root already shrank the screen above it). */
@OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
@Composable
fun tgKeyboardUp(): Boolean = androidx.compose.foundation.layout.WindowInsets.isImeVisible

/** 4.0.1: what lies under Moderno's glass islands with «Modo transparente»: [source] records what it draws each
 *  frame and the islands draw it again behind themselves, blurred (Android 12 and later; before it, the clearness
 *  of [tgGlass] alone). */
@Stable
class TGGlassBackdrop(internal val layer: GraphicsLayer, internal val blurred: GraphicsLayer) {
    internal var origin by mutableStateOf(Offset.Zero)
    /** Bumped by each frame of the source, so the islands draw again with it. */
    internal var frame by mutableIntStateOf(0)
}

@Composable
fun rememberTGGlassBackdrop(): TGGlassBackdrop {
    val layer = rememberGraphicsLayer()
    val blurred = rememberGraphicsLayer()
    return remember(layer, blurred) { TGGlassBackdrop(layer, blurred) }
}

/** The tab bar's backdrop (Moderno's home sets it over the tab's base). */
val LocalTGGlassBackdrop = staticCompositionLocalOf<TGGlassBackdrop?> { null }

/** Records what this draws for [backdrop]'s islands; nothing when [backdrop] is null. */
fun Modifier.tgGlassSource(backdrop: TGGlassBackdrop?): Modifier =
    if (backdrop == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.S) this
    else onGloballyPositioned { backdrop.origin = it.positionInRoot() }
        .drawWithContent {
            backdrop.layer.record { this@drawWithContent.drawContent() }
            drawLayer(backdrop.layer)
            backdrop.frame++
        }

/** Draws [backdrop]'s source behind this island, blurred, where it lies under it. Before [tgGlass]'s clip. */
@Composable
fun Modifier.tgGlassBlur(backdrop: TGGlassBackdrop?, ground: Color): Modifier {
    if (backdrop == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.S) return this
    var at by remember { mutableStateOf(Offset.Zero) }
    return onGloballyPositioned { at = it.positionInRoot() }
        .drawBehind {
            backdrop.frame
            // The rows are clear: the screen's ground first, so only their blurred copy shows through.
            drawRect(ground)
            val radius = 28.dp.toPx()
            backdrop.blurred.renderEffect = BlurEffect(radius, radius, TileMode.Clamp)
            backdrop.blurred.record(backdrop.layer.size) { drawLayer(backdrop.layer) }
            translate(backdrop.origin.x - at.x, backdrop.origin.y - at.y) { drawLayer(backdrop.blurred) }
        }
}

/** 4.0.1: Moderno's contact card opens from where it is touched. The rows that can open it keep their bounds here;
 *  the one touched marks itself just before it opens the card, whose layer grows out of those bounds and shrinks
 *  back into them when it closes (as iOS 18's zoom). */
class TGHero {
    private val bounds = HashMap<Long, Rect>()
    private var marked: Pair<Long, Rect>? = null

    internal fun place(id: Long, rect: Rect) { bounds[id] = rect }

    /** The row of [id] was touched to open its card. */
    fun mark(id: Long) { marked = bounds[id]?.let { id to it } }

    /** The bounds to grow the card of [id] from, once. */
    fun take(id: Long): Rect? = marked?.takeIf { it.first == id }?.second.also { marked = null }
}

/** Moderno's hero, on one column and with animations (null otherwise). */
val LocalTGHero = staticCompositionLocalOf<TGHero?> { null }

/** The row or photo a contact card may grow from. */
fun Modifier.tgHeroSource(hero: TGHero?, id: Long): Modifier =
    if (hero == null) this else onGloballyPositioned { hero.place(id, it.boundsInRoot()) }
