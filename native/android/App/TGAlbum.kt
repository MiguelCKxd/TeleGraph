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
    Column(Modifier.width(side).clip(shape).then(if (border != null) Modifier.border(1.dp, border, shape) else Modifier),
        verticalArrangement = Arrangement.spacedBy(TGAlbumLayout.gap)) {
        TGAlbumLayout.rows(items.size).forEach { row ->
            val count = row.last - row.first + 1
            val width = (side - TGAlbumLayout.gap * (count - 1)) / count
            val first = items.first()
            val height = when {
                count == 1 && first.width > 0 && first.height > 0 ->
                    (side * (first.height.toFloat() / first.width)).coerceIn(side * TGAlbumLayout.TOP_MIN, side * TGAlbumLayout.TOP_MAX)
                count == 2 -> width * 0.85f
                else -> width
            }
            Row(horizontalArrangement = Arrangement.spacedBy(TGAlbumLayout.gap)) {
                row.forEach { index ->
                    val item = items[index]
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
                    Box {
                        TGMediaPreview(store, peer, item, side, fill = fill, ink = ink, modern = modern,
                            tile = DpSize(width, height),
                            modifier = touch.semantics {
                                contentDescription = store.t(item.mediaLabel ?: "Foto") + " ${index + 1}/${items.size}"
                            })
                        if (chosen != null) TGPickCircle(chosen, Modifier.align(Alignment.TopEnd).padding(6.dp))
                    }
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
