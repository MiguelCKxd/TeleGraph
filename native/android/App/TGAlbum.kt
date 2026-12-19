package org.tgas.nativeui

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp

/** 4.3 (point 9): an album as Telegram draws it. Two pictures side by side; from three on, the first
 *  across the top and the rest below in rows of three or two. Each one opens the viewer on itself. */
internal object TGAlbumLayout {
    val gap = 2.dp
    /** The first picture's height, as a share of the width: between a wide strip and a square. */
    const val TOP_MIN = 0.5f
    const val TOP_MAX = 0.95f

    /** Which pictures go in each row. */
    fun rows(count: Int): List<IntRange> {
        if (count <= 2) return listOf(0 until count)
        val rows = mutableListOf(0 until 1)
        var start = 1
        var left = count - 1
        while (left > 0) {
            val size = if (left == 2 || left == 4) 2 else minOf(3, left)
            rows += start until start + size
            start += size
            left -= size
        }
        return rows
    }

    /** 5.1: where each picture goes in an album [width] wide, from their shapes (height ÷ width, when known): two
     *  portraits make a tall pair, two wide ones go one above the other, a portrait first picture of three or four
     *  takes the left with the others stacked beside it, and a pair is as tall as its pictures. Everything was cut
     *  to the same 0.85 pair or an almost square top, so heads were cropped. */
    fun frames(count: Int, shapes: List<Float?>, width: Float): List<androidx.compose.ui.geometry.Rect> {
        val gap = this.gap.value
        fun shape(i: Int) = shapes.getOrNull(i) ?: 1f
        val out = mutableListOf<androidx.compose.ui.geometry.Rect>()
        if (count == 2 && shape(0) < 0.8f && shape(1) < 0.8f) {
            var top = 0f
            for (i in 0 until 2) {
                val h = width * shape(i).coerceIn(0.4f, 0.8f)
                out += androidx.compose.ui.geometry.Rect(0f, top, width, top + h)
                top += h + gap
            }
            return out
        }
        val first = shapes.firstOrNull()
        if ((count == 3 || count == 4) && first != null && first > 1.1f) {
            val others = count - 1
            val left = (width - gap) * if (count == 3) 0.6f else 0.62f
            val h = (left * first).coerceIn(left * 1.05f, left * 1.6f)
            val cell = (h - gap * (others - 1)) / others
            out += androidx.compose.ui.geometry.Rect(0f, 0f, left, h)
            for (i in 0 until others) {
                val y = i * (cell + gap)
                out += androidx.compose.ui.geometry.Rect(left + gap, y, width, y + cell)
            }
            return out
        }
        var top = 0f
        for (row in rows(count)) {
            val n = row.last - row.first + 1
            val tile = maxOf(0f, (width - gap * (n - 1)) / n)
            val h = when {
                n == 1 && first != null -> (width * first).coerceIn(width * TOP_MIN, width * TOP_MAX)
                n == 1 -> width * 0.75f
                n == 2 -> tile * (row.map(::shape).average().toFloat()).coerceIn(0.6f, 1.35f)
                else -> tile
            }
            for (c in 0 until n) out += androidx.compose.ui.geometry.Rect(c * (tile + gap), top, c * (tile + gap) + tile, top + h)
            top += h + gap
        }
        return out
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
internal fun TGAlbumGrid(
    store: TGStore, peer: Long, items: List<TGMessage>, side: Dp, fill: Color, ink: Color,
    shape: Shape = RectangleShape, border: Color? = null, modern: Boolean = false,
    open: (TGMessage) -> Unit,
    /** A picture's long press: the message's menu, knowing which picture was pressed («Reply to photo»). */
    hold: ((TGMessage) -> Unit)? = null,
    /** While choosing messages: the chosen ones; each picture then shows its own circle and a tap chooses it. */
    picked: Set<Long>? = null,
    pick: ((Long) -> Unit)? = null,
) {
    val haptic = LocalHapticFeedback.current
    // 5.1: laid out for the width the bubble offers (`side` at most): a fixed width ran past the bubble and off small
    // screens. The tiles follow the pictures' shapes (TGAlbumLayout.frames), as Telegram's mosaic.
    BoxWithConstraints(Modifier.widthIn(max = side)) {
        val width = minOf(side, maxWidth)
        val shapes = items.map { if (it.width > 0 && it.height > 0) it.height.toFloat() / it.width else null }
        val frames = TGAlbumLayout.frames(items.size, shapes, width.value)
        val height = (frames.maxOfOrNull { it.bottom } ?: 0f).dp
        Box(Modifier.size(width, height).clip(shape).then(if (border != null) Modifier.border(1.dp, border, shape) else Modifier)) {
            items.forEachIndexed { index, item ->
                val place = frames.getOrNull(index) ?: return@forEachIndexed
                val chosen = picked?.contains(item.id)
                val touch = if (chosen != null && pick != null) Modifier
                    .semantics { selected = chosen }
                    .clickable(role = Role.Checkbox) {
                        haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                        pick(item.id)
                    }
                else Modifier.combinedClickable(
                    onClick = { if (item.viewable) open(item) },
                    onLongClick = hold?.let { { haptic.performHapticFeedback(HapticFeedbackType.LongPress); it(item) } },
                    onClickLabel = store.t("Open"),
                )
                Box(Modifier.offset(place.left.dp, place.top.dp)) {
                    TGMediaPreview(store, peer, item, side, fill = fill, ink = ink, modern = modern,
                        tile = DpSize(place.width.dp, place.height.dp),
                        modifier = touch.semantics {
                            contentDescription = store.t(if (item.kind == "gif") "GIF" else item.mediaLabel ?: "Foto") +
                                " ${index + 1}/${items.size}"
                        })
                    if (chosen != null) TGPickCircle(chosen, Modifier.align(Alignment.TopEnd).padding(6.dp))
                }
            }
        }
    }
}

/** The round mark of something chosen while choosing messages (Telegram's check circle). */
@Composable
internal fun TGPickCircle(chosen: Boolean, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    Box(modifier.size(22.dp).clip(CircleShape)
        .background(if (chosen) theme.controlStrong else Color.Black.copy(alpha = 0.25f))
        .border(1.5.dp, Color.White, CircleShape), contentAlignment = Alignment.Center) {
        if (chosen) Icon(Icons.Filled.Check, null, tint = Color.White, modifier = Modifier.size(14.dp))
    }
}

/** An album of files (documents or songs sent together): one under the other, in the same message. */
@Composable
internal fun TGAlbumFiles(items: List<TGMessage>, file: @Composable (TGMessage) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) { items.forEach { file(it) } }
}
