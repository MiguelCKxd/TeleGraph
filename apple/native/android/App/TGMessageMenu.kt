// The pressed bubble stays in its layout. Only its drawing moves over the blurred chat, so audio,
// video, long text and animated stickers don't need a second composable or a screenshot of the list.
package org.tgas.nativeui

import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.rememberScrollableState
import androidx.compose.foundation.gestures.scrollable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.BlurEffect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.layer.GraphicsLayer
import androidx.compose.ui.graphics.layer.drawLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.boundsInRoot
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

internal class TGMessageMenuState(val layer: GraphicsLayer) {
    var root: LayoutCoordinates? = null
    var lifted by mutableStateOf<TGMessageLift?>(null)
}

internal class TGMessageLift(
    val anchor: TGMessageAnchor, val chat: TGChat, val message: TGMessage, val conversation: TGConversationState,
    val picture: Long?, val source: TGMenuRect, val visible: Rect,
) {
    fun valid(now: TGConversationState?): Boolean {
        if (now == null || conversation.account != now.account || conversation.peer != now.peer ||
            conversation.threadRoot != now.threadRoot) return false
        return message.albumItems.ifEmpty { listOf(message) }.all { original ->
            val item = now.message(original.id) ?: return false
            item.editedAt == original.editedAt && item.protected == original.protected && item.album == original.album &&
                item.text == original.text && item.caption == original.caption && item.formats == original.formats &&
                item.emoji == original.emoji
        }
    }

    val progress = Animatable(0f)
    // Local to the original drawing, before placement. Zero starts at the end of long text.
    var overflow = 0f
    var fromEnd by mutableFloatStateOf(0f)
    var after by mutableStateOf<(suspend () -> Unit)?>(null)
        private set
    fun finish(work: suspend () -> Unit) {
        if (after == null) after = work
    }

    private var revision = 0
    var frame by mutableIntStateOf(0)
        private set
    fun recorded() { frame = ++revision }
}

/** Remember coordinates without updating Compose state on every scroll. Take the uncut size and
 * the visible part separately, so a partially visible message emerges smoothly from the viewport. */
internal class TGMessageAnchor(val menu: TGMessageMenuState) {
    var coordinates: LayoutCoordinates? = null
    fun show(chat: TGChat, message: TGMessage, conversation: TGConversationState, picture: Long? = null) {
        if (menu.lifted != null) return
        val root = menu.root?.takeIf { it.isAttached } ?: return
        val bubble = coordinates?.takeIf { it.isAttached } ?: return
        if (bubble.size.width == 0 || bubble.size.height == 0) return
        val at = bubble.positionInRoot()
        val relative = at - root.positionInRoot()
        val source = TGMenuRect(relative.x.roundToInt(), relative.y.roundToInt(), bubble.size.width, bubble.size.height)
        // The row may have been edited between pointer down and long press. Resolve the
        // latest revision while keeping the anchor and recognizers of the visible bubble.
        val current = conversation.message(message.id) ?: return
        val latest = if (message.albumItems.isEmpty()) current else {
            val items = message.albumItems.map { previous ->
                conversation.message(previous.id)?.takeIf { it.album == previous.album } ?: return
            }
            current.copy(albumItems = items)
        }
        menu.lifted = TGMessageLift(this, chat, latest, conversation, picture, source, bubble.boundsInRoot().translate(-at))
    }
}

/** Install on the inner Column, before its clip and background, never on the full-width row. */
internal fun Modifier.tgMessageSource(anchor: TGMessageAnchor?): Modifier =
    if (anchor == null) this else onGloballyPositioned { anchor.coordinates = it }.drawWithContent {
        val selected = anchor.menu.lifted
        if (selected == null || selected.anchor !== anchor) drawContent()
        else {
            anchor.menu.layer.record { this@drawWithContent.drawContent() }
            selected.recorded()
        }
    }

@Composable
internal fun TGMessageMenuHost(store: TGStore, conversation: TGConversationState?, modern: Boolean,
                              content: @Composable (TGMessageMenuState) -> Unit) {
    val layer = rememberGraphicsLayer()
    val menu = remember(layer, conversation?.account, conversation?.peer, conversation?.threadRoot) { TGMessageMenuState(layer) }
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val active = menu.lifted
    val lifted = active?.takeIf { it.valid(conversation) }
    if (active != null && lifted == null) SideEffect { if (menu.lifted === active) menu.lifted = null }
    Box(Modifier.fillMaxSize().onGloballyPositioned { menu.root = it }) {
        Box(Modifier.fillMaxSize().then(if (lifted == null) Modifier else Modifier.clearAndSetSemantics {}.graphicsLayer {
            val radius = 12.dp.toPx() * lifted.progress.value
            renderEffect = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && radius >= 1f)
                BlurEffect(radius, radius, TileMode.Clamp) else null
        })) {
            content(menu)
        }
        if (lifted != null) {
            val closing = lifted.after != null
            BackHandler { lifted.finish {} }
            LaunchedEffect(lifted, closing, theme.reduceMotion, theme.motion) {
                val duration = when {
                    theme.reduceMotion -> 0
                    theme.motion == "fast" -> 140
                    theme.motion == "gentle" -> 300
                    else -> 210
                }
                // Never let a stalled frame clock leave a dismissed menu intercepting the chat.
                if (duration == 0) lifted.progress.snapTo(if (closing) 0f else 1f)
                else kotlinx.coroutines.withTimeoutOrNull(duration + 400L) {
                    lifted.progress.animateTo(if (closing) 0f else 1f, tween(duration))
                } ?: lifted.progress.snapTo(if (closing) 0f else 1f)
                if (closing && menu.lifted === lifted) {
                    menu.lifted = null
                    // The chat's scope outlives the overlay. Dispatch the chosen action just once.
                    lifted.after?.let { action ->
                        scope.launch {
                            if (!store.state.value.locked && lifted.valid(store.conversation.state.value)) action()
                        }
                    }
                }
            }
            Box(Modifier.matchParentSize().drawBehind {
                drawRect(Color.Black.copy(alpha = 0.20f * lifted.progress.value))
            }.clickable(remember { MutableInteractionSource() }, indication = null, role = Role.Button,
                onClickLabel = store.t("Cancelar")) { lifted.finish {} })
            TGMessageMenuLayout(store, lifted, modern)
        }
    }
}

/** The two panels attach to the same moving edges on entry and exit. A long menu scrolls within
 * its own viewport. Its content can neither resize nor reposition the bubble after opening. */
@Composable
private fun TGMessageMenuLayout(store: TGStore, lifted: TGMessageLift, modern: Boolean) {
    val theme = LocalTGTheme.current
    val message = lifted.message
    val chat = lifted.chat
    val conversation = lifted.conversation
    val source = lifted.source
    val finish = lifted::finish
    val title = store.t("More options")
    val shape = RoundedCornerShape(if (modern) 18.dp else theme.bubbleRadius.dp)
    val plain = !theme.bubbles && !message.round && message.kind !in listOf("round", "sticker")
    val scroll = rememberScrollableState { delta ->
        val old = lifted.fromEnd.coerceIn(0f, lifted.overflow)
        lifted.fromEnd = (old + delta).coerceIn(0f, lifted.overflow)
        lifted.fromEnd - old
    }
    // Observe unused taps in the same hit path as the preview. Children take their own
    // taps first, including selection and scrolling inside the action list.
    Layout(modifier = Modifier.fillMaxSize().pointerInput(lifted) { detectTapGestures { finish {} } }
        .imePadding().semantics { paneTitle = title }, content = {
        // The scrollable preview participates in hit-testing, so it must also dismiss on a tap.
        Spacer(Modifier.scrollable(scroll, Orientation.Vertical)
            .pointerInput(lifted) { detectTapGestures { finish {} } }
            .drawBehind {
                if (lifted.frame == 0) return@drawBehind
                val progress = lifted.progress.value
                val hidden = 1f - progress
                val start = lifted.visible
                clipRect(start.left * hidden, start.top * hidden,
                    start.right * hidden + size.width * progress,
                    start.bottom * hidden + (size.height - lifted.overflow) * progress) {
                    translate(top = -progress * (lifted.overflow - lifted.fromEnd).coerceAtLeast(0f)) {
                        if (plain) drawRect(theme.panel.copy(alpha = progress * 0.92f))
                        drawLayer(lifted.anchor.menu.layer)
                    }
                }
            })
        Box(Modifier.shadow(5.dp, CircleShape).background(theme.panel)) {
            TGQuickReactions(store, message.albumReactor, conversation, chat.kind != "secret", finish)
        }
        val scrollPanel = Modifier.pointerInput(Unit) { detectTapGestures {} }
            .verticalScroll(rememberScrollState())
        Column(Modifier.shadow(6.dp, shape).background(theme.panel).then(scrollPanel).padding(vertical = 5.dp)) {
            TGMessageMenuDates(store, chat, message, modern)
            if (modern) TGModernMaterial {
                TGModernMessageActions(store, chat, message, conversation, lifted.picture, finish)
            } else TGClassicMessageActions(store, chat, message, conversation, lifted.picture, finish)
        }
    }) { parts, constraints ->
        val width = constraints.maxWidth
        val height = constraints.maxHeight
        if (width == 0 || height == 0) return@Layout layout(width, height) { }
        val inset = minOf(8.dp.roundToPx(), width / 4, height / 10)
        val room = (width - 2 * inset).coerceAtLeast(1)
        val bubble = parts[0].measure(Constraints.fixed(source.width, source.height))
        // The asynchronous reaction choices never change the reserved height.
        val reactions = parts[1].measure(Constraints.fixed(minOf(room, 356.dp.roundToPx()), minOf(height / 4, 58.dp.roundToPx())))
        val right = (message.out && theme.bubbles) xor (layoutDirection == LayoutDirection.Rtl)
        // About 2½ commands at least and 5½ at most (with the dates): half a row shows that the list scrolls.
        val space = tgMenuSpace(width, height, source, right, reactions.height, inset, 126.dp.roundToPx(), 314.dp.roundToPx())
        val actionWidth = minOf(room, (if (modern) 280.dp else 308.dp).roundToPx())
        val actions = parts[2].measure(Constraints.fixedWidth(actionWidth).copy(maxHeight = space.actionLimit))
        val target = space.bubble(actions.height)
        lifted.overflow = (source.height - target.height / space.scale).coerceAtLeast(0f)
        val barX = space.panelLeft(target, reactions.width)
        val menuX = space.panelLeft(target, actions.width)
        layout(width, height) {
            val progress = lifted.progress.value
            val scale = 1f + progress * (space.scale - 1f)
            val root = lifted.anchor.menu.root
            val row = lifted.anchor.coordinates
            val home = if (progress < 1f && row?.isAttached == true && root?.isAttached == true)
                row.positionInRoot() - root.positionInRoot() else null
            val left = (target.left * progress + (home?.x ?: source.left.toFloat()) * (1f - progress)).roundToInt()
            val top = (target.top * progress + (home?.y ?: source.top.toFloat()) * (1f - progress)).roundToInt()
            val bottom = top + ((source.height - progress * lifted.overflow) * scale).roundToInt()
            val gap = (space.gap * progress).roundToInt()
            val center = left + source.width * scale / 2f
            bubble.placeWithLayer(left, top) {
                transformOrigin = TransformOrigin(0f, 0f)
                scaleX = scale
                scaleY = scale
            }
            reactions.placeWithLayer(barX, top - reactions.height - gap) {
                transformOrigin = TransformOrigin(((center - barX) / reactions.width).coerceIn(0f, 1f), 1f)
                scaleX = progress
                scaleY = progress
                alpha = progress
            }
            actions.placeWithLayer(menuX, bottom + gap) {
                transformOrigin = TransformOrigin(((center - menuX) / actions.width).coerceIn(0f, 1f), 0f)
                scaleX = progress
                scaleY = progress
                alpha = progress
            }
        }
    }
}

/** Reserve an actual line for eligible messages. A network response replaces only the text. */
@Composable
private fun TGMessageMenuDates(store: TGStore, chat: TGChat, message: TGMessage, modern: Boolean) {
    val theme = LocalTGTheme.current
    val eligible = remember(message, chat) { store.conversation.knowsReadTime(message, chat) }
    val edited = remember(message) { store.conversation.editedLine(message) }
    if (!eligible && edited == null) return
    val label = store.t("Read time")
    val read by produceState("$label …", message, chat) {
        if (eligible) value = store.conversation.readLine(message, chat)?.removePrefix("✓✓ ") ?: "$label —"
    }
    val style = if (modern) theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted)
    listOfNotNull(read.takeIf { eligible }, edited).forEachIndexed { index, text ->
        Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 7.dp),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (eligible && index == 0) {
                // 5.0.1: Moderno draws Material's double tick, as its message ticks; Clásico keeps the web's «✓✓».
                if (modern) Icon(TGModernIcons.Read, null, tint = style.color, modifier = Modifier.size(18.dp))
                else Text("✓✓", style = style)
            }
            else Icon(Icons.Filled.Edit, null, tint = style.color, modifier = Modifier.size(18.dp))
            Text(text, style = style, maxLines = 1, softWrap = false, modifier = Modifier.horizontalScroll(rememberScrollState()))
        }
    }
    HorizontalDivider(color = theme.line)
}

/** Multiple split panes can share one activity. Keep protection while any pane still displays
 * restricted media, and leave an existing application or device policy intact. */
private class TGSecureLease(val inherited: Boolean, var owners: Int = 0)
private val secureWindows = java.util.WeakHashMap<android.view.Window, TGSecureLease>()

@Composable
internal fun TGProtectedWindow(enabled: Boolean) {
    if (!enabled) return
    val view = androidx.compose.ui.platform.LocalView.current
    val window = (view.parent as? androidx.compose.ui.window.DialogWindowProvider)?.window
        ?: generateSequence(view.context) { (it as? android.content.ContextWrapper)?.baseContext }
            .filterIsInstance<android.app.Activity>().firstOrNull()?.window ?: return
    DisposableEffect(window) {
        val flag = android.view.WindowManager.LayoutParams.FLAG_SECURE
        val lease = secureWindows.getOrPut(window) { TGSecureLease((window.attributes.flags and flag) != 0) }
        if (++lease.owners == 1 && !lease.inherited) window.addFlags(flag)
        onDispose {
            if (--lease.owners == 0) {
                secureWindows.remove(window)
                if (!lease.inherited) window.clearFlags(flag)
            }
        }
    }
}
