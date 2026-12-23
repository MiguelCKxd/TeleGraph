// Android chat-list swipe shared by Classic and Modern. Geometry, timing and colours follow
// Telegram Android's DialogCell and DialogsActivity.SwipeController (4a0740dc2a41).
package org.tgas.nativeui

import android.view.HapticFeedbackConstants
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animate
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.tween
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.awaitTouchSlopOrCancellation
import androidx.compose.foundation.gestures.drag
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.util.VelocityTracker
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.roundToInt

/** The active root pager supplies this. Archive and search surfaces always keep their actions. */
internal val LocalTGFolderSwipe = androidx.compose.runtime.staticCompositionLocalOf { "actions" }

private fun swipeArmed(offset: Float, width: Float, distance: Float = 1f) =
    width > 0f && abs(offset) >= width * 0.45f * distance

private fun swipeTravel(offset: Float, dx: Float) = dx.coerceIn(minOf(0f, offset), maxOf(0f, offset))

/** Only a fresh, mainly horizontal fling in the drag direction can finish a short swipe. */
private fun swipeAction(left: String, right: String, offset: Float, width: Float, released: Boolean,
                        vx: Float, vy: Float, idleMillis: Long, distance: Float = 1f): String? {
    if (!released || offset == 0f || width <= 0f) return null
    val fling = abs(vx) >= 3500f && abs(vx) > abs(vy) && vx * offset > 0f && idleMillis in 0L..49L
    if (!swipeArmed(offset, width, distance) && !fling) return null
    return (if (offset < 0f) left else right).takeUnless { it == "none" }
}

/** Search, the archive and non-root surfaces keep the existing row actions. */
internal fun tgFolderSwipeMode(mode: String, hasFolders: Boolean, searching: Boolean): String = when {
    searching -> "actions"
    mode == "folders" || mode == "telegram_android" && hasFolders -> "folders"
    mode == "mixed" && hasFolders -> "mixed"
    else -> "actions"
}

// Capture the initial pointer zone, independent of the current displacement and layout direction.
internal fun swipeFoldersHere(mixed: Boolean, x: Float, width: Float, density: Float): Boolean {
    if (!mixed || width <= 0f) return false
    val edge = (width / 6f).coerceIn(22f * density, 80f * density)
    return x >= edge && x <= width - edge
}

@Composable
internal fun TGChatSwipe(store: TGStore, chat: TGChat, enabled: Boolean, perform: (String) -> Unit,
                         modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    val mixed = LocalTGFolderSwipe.current == "mixed"
    val folders = LocalTGFolderSwipe.current == "folders"
    val left = if (folders) "none" else theme.swipeLeft
    val right = if (folders) "none" else theme.swipeRight
    val distance = theme.presentation.swipeScale
    val view = LocalView.current
    val runAction by rememberUpdatedState(perform)
    val settings by rememberUpdatedState(theme)
    val scope = rememberCoroutineScope()
    var offset by remember(chat.id) { mutableFloatStateOf(0f) }
    var armed by remember(chat.id) { mutableStateOf(false) }
    val side by remember(chat.id) { derivedStateOf { offset.compareTo(0f) } }
    // A row's translations are physical, also in RTL. Leave disabled directions to the folder
    // pager and keep the tap, story, vertical scroll and long-press handlers until horizontal slop.
    val gesture = if (!enabled || left == "none" && right == "none") Modifier else
        Modifier.pointerInput(chat.id, left, right, distance, mixed) {
            var returning: Job? = null
            try {
                awaitEachGesture {
                    // Story rings and the bot button consume DOWN. Let them retain a tap, while
                    // a real horizontal drag still cancels the click before it can open anything.
                    val down = awaitFirstDown(requireUnconsumed = false)
                    if (swipeFoldersHere(mixed, down.position.x, size.width.toFloat(), density)) return@awaitEachGesture
                    val first = awaitTouchSlopOrCancellation(down.id) { change, over ->
                        if (abs(over.x) > abs(over.y) && (if (over.x < 0f) left else right) != "none")
                            change.consume()
                    } ?: return@awaitEachGesture
                    returning?.cancel()
                    val tracker = VelocityTracker()
                    tracker.addPosition(down.uptimeMillis, down.position)
                    val width = size.width.toFloat()
                    if (width <= 0f) return@awaitEachGesture
                    val min = if (left == "none") 0f else -width
                    val max = if (right == "none") 0f else width
                    // A second drag can interrupt the return. Pick up its visual offset,
                    // but do not count the previous gesture towards another action.
                    val start = offset
                    var travel = 0f
                    armed = false
                    fun move(dx: Float) {
                        offset = (start + dx).coerceIn(min, max)
                        travel = swipeTravel(offset, dx)
                        val crossed = swipeArmed(travel, width, distance)
                        if (crossed != armed) {
                            armed = crossed
                            if (settings.haptics) view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
                        }
                    }
                    var single = first.id == down.id && currentEvent.changes.size == 1
                    var trackerTime = first.uptimeMillis
                    tracker.addPosition(first.uptimeMillis, first.position)
                    move(first.position.x - down.position.x)
                    val released = drag(first.id) { change ->
                        single = single && change.id == down.id && currentEvent.changes.size == 1 &&
                            size.width.toFloat() == width && view.hasWindowFocus()
                        trackerTime = change.uptimeMillis
                        tracker.addPosition(change.uptimeMillis, change.position)
                        move(change.position.x - down.position.x)
                        change.consume()
                    }
                    val up = currentEvent.changes.singleOrNull()
                    val velocity = tracker.calculateVelocity()
                    if (up != null) {
                        swipeAction(left, right, travel, width, released && single && !up.pressed &&
                            up.id == down.id && size.width.toFloat() == width && view.hasWindowFocus(),
                            velocity.x, velocity.y, up.uptimeMillis - trackerTime, distance)?.let(runAction)
                    }
                    if (settings.reduceMotion) {
                        offset = 0f
                        armed = false
                    } else {
                        returning = scope.launch {
                            animate(offset, 0f, animationSpec = tween(200)) { x, _ -> offset = x }
                            armed = false
                        }
                    }
                }
            } finally {
                // A gesture cancelled by a row removal, selection, rotation or pin drag never commits.
                returning?.cancel()
                offset = 0f
                armed = false
            }
        }
    // If a side is disabled, give the pager (and vertical list) the entire Main pass.
    // Only cancel a leftover horizontal drag in Final, before it becomes a tap or long press
    // on a chat, e.g. in a search, in selection mode or on an account without folders.
    val cancelTap = if (enabled && !mixed && left != "none" && right != "none") Modifier else
        Modifier.pointerInput(chat.id, enabled, left, right, mixed) {
            awaitEachGesture {
                // A clickable avatar may already have consumed DOWN in Main. Start watching
                // for movement on the following event, leaving a stationary tap intact.
                val down = awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Final)
                val paging = swipeFoldersHere(mixed, down.position.x, size.width.toFloat(), density)
                while (true) {
                    val change = awaitPointerEvent(PointerEventPass.Final).changes
                        .firstOrNull { it.id == down.id } ?: break
                    if (!change.pressed || change.isConsumed) break
                    val delta = change.position - down.position
                    if (delta.getDistance() <= viewConfiguration.touchSlop) continue
                    if (abs(delta.x) > abs(delta.y) && (paging || !enabled || (if (delta.x < 0f) left else right) == "none"))
                        change.consume()
                    break
                }
            }
        }
    Box(modifier.fillMaxWidth().then(cancelTap).then(gesture).drawWithContent {
        if (offset == 0f) drawContent() else clipRect { this@drawWithContent.drawContent() }
    }) {
        Box(Modifier.graphicsLayer { translationX = offset }) { content() }
        if (side != 0) key(side) {
            val action = if (side < 0) left else right
            // Keep the original label during the return even if the server updates the row.
            val original = remember { chat }
            SwipeReveal(store, original, action, side < 0, armed, { offset }, Modifier.matchParentSize())
        }
    }
}

@Composable
private fun SwipeReveal(store: TGStore, chat: TGChat, action: String, fromRight: Boolean, armed: Boolean,
                        offset: () -> Float, modifier: Modifier) {
    val theme = LocalTGTheme.current
    val (icon, label) = when (action) {
        "read" -> if (chat.hasUnread) TGModernIcons.Read to "Marcar como leido" else Icons.Filled.Email to "Marcar como no leido"
        "archive" -> if (chat.archived) TGModernIcons.Unarchive to "Desarchivar" else TGModernIcons.Archive to "Archivar"
        "mute" -> if (chat.muted) TGModernIcons.Sound to "Activar sonido" else TGModernIcons.Muted to "Silenciar"
        "pin" -> TGModernIcons.Pin to if (chat.pinned) "Desfijar" else "Fijar"
        "folders" -> TGModernIcons.FolderAdd to "Add to folder"
        "profile" -> TGModernIcons.Person to "Profile"
        else -> Icons.Filled.MoreVert to "Menú del chat"
    }
    val painter = rememberVectorPainter(icon)
    val text = store.t(label)
    val measure = rememberTextMeasurer()
    val blue = if (theme.dark) Color(0xff458ad2) else Color(0xff229af0)
    val muted = if (theme.dark) Color(0xff303030) else Color(0xff9faab3)
    val reverse = action == "archive" && chat.archived
    val reveal = remember { Animatable(0f) }
    val scale = remember { Animatable(1f) }
    val corner = remember { Animatable(0f) }
    val reduced = theme.reduceMotion
    val start = with(LocalDensity.current) { 43.dp.toPx() }
    val intro = remember { Animatable(if (reduced) 1f else 0f) }
    // Start the vector motion once, when the finger uncovers the icon centre.
    LaunchedEffect(start, reduced) {
        if (reduced) intro.snapTo(1f) else {
            snapshotFlow { abs(offset()) > start }.first { it }
            intro.animateTo(1f, tween(when (action) {
                "archive" -> 416
                "mute", "pin" -> 300
                else -> 170
            }))
        }
    }
    LaunchedEffect(reduced) {
        if (reduced) corner.snapTo(1f) else corner.animateTo(1f, tween(150, easing = LinearEasing))
    }
    LaunchedEffect(armed, reduced) {
        val target = if (armed) 1f else 0f
        if (reduced) reveal.snapTo(target) else {
            launch {
                reveal.animateTo(target, tween((300 * abs(target - reveal.value)).roundToInt(), easing = LinearEasing))
            }
            if (armed) scale.animateTo(1f, keyframes {
                durationMillis = 170
                1.10f at 56
                0.95f at 114
            }) else scale.snapTo(1f)
        }
    }
    // Only the uncovered strip and the two small corners are painted. A transparent chat row
    // can keep showing the user's wallpaper, and dragging a pinned row is never clipped.
    Box(modifier.drawWithCache {
        val inset = 43.dp.toPx()
        val cx = if (fromRight) size.width - inset else inset
        val cy = size.height / 2f - 8.dp.toPx()
        val radius = hypot(size.width - inset, size.height - cy)
        val tint = ColorFilter.tint(Color.White)
        val path = Path()
        val unit = 36.dp.toPx()
        val maxCorner = 8.dp.toPx()
        fun layout(font: Int, width: Int) = measure.measure(
            text, TextStyle(color = Color.White, fontWeight = FontWeight.Medium, fontSize = font.dp.toSp(),
                textAlign = TextAlign.Center), maxLines = 2, overflow = TextOverflow.Ellipsis,
            constraints = Constraints.fixedWidth(width.dp.roundToPx()))
        val title = layout(13, 80).let { if (it.lineCount > 1) layout(11, 82) else it }
        val textY = (cy + unit / 2 - if (title.lineCount > 1) 4.dp.toPx() else 0f)
            .coerceAtMost(size.height - title.size.height)
        onDrawBehind {
            val edge = if (fromRight) size.width else 0f
            val split = edge + offset()
            val r = maxCorner * corner.value
            val outer = split + if (fromRight) -r else r
            path.reset()
            path.moveTo(edge, 0f)
            path.lineTo(outer, 0f)
            path.quadraticTo(split, 0f, split, r)
            path.lineTo(split, size.height - r)
            path.quadraticTo(split, size.height, outer, size.height)
            path.lineTo(edge, size.height)
            path.close()
            clipPath(path) {
                drawRect(if (reverse) muted else blue)
                val p = reveal.value
                if (p > 0f) drawCircle(if (reverse) blue else muted, radius * p * p, Offset(cx, cy))
                val remaining = 1f - intro.value
                val extent = unit * scale.value * (1f - remaining * if (action == "archive") 0.30f else 0.18f)
                val shift = if (action == "archive") unit * remaining * (if (reverse) 0.2f else -0.2f) else 0f
                val tilt = if (action == "pin") 25f * remaining - 17f else 0f
                rotate(tilt, Offset(cx, cy)) {
                    translate(cx - extent / 2, cy - extent / 2 + shift) {
                        with(painter) { draw(Size(extent, extent), colorFilter = tint) }
                    }
                }
                drawText(title, topLeft = Offset(cx - title.size.width / 2f, textY))
            }
        }
    })
}
