package org.tgas.nativeui

import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.asComposePath
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp

/** The grouping of one visual row. Stickers belong to the run even when displayed without a bubble. */
internal enum class TGBubbleGroup(val above: Boolean, val below: Boolean) {
    Alone(false, false), First(false, true), Middle(true, true), Last(true, false);

    companion object {
        fun of(above: Boolean, below: Boolean) = when {
            above && below -> Middle
            above -> Last
            below -> First
            else -> Alone
        }
    }
}

private fun closeInTime(first: Long?, second: Long?): Boolean =
    first != null && second != null && first > 0 && second > 0 &&
        kotlin.math.abs(first - second) < 600 && tgLocalDay(first) == tgLocalDay(second)

private fun TGMessage.groupable() = !service && !round && kind != "round" && kind != "expired"

internal fun tgJoinMessages(upper: TGMessage, lower: TGMessage, saved: Boolean): Boolean {
    if (!upper.groupable() || !lower.groupable() || upper.keyboard.isNotEmpty() || upper.out != lower.out) return false
    val senderMatches = if (upper.senderId != null || lower.senderId != null) upper.senderId == lower.senderId
        else upper.sender == lower.sender
    if (!senderMatches || saved && (upper.forwarded != lower.forwarded || upper.forwardFrom != lower.forwardFrom)) return false
    return closeInTime(upper.date, lower.date)
}

private fun tgMerge(upper: TGChatLine, lower: TGChatLine, saved: Boolean): Boolean = when (upper) {
    is TGChatLine.Message -> when (lower) {
        is TGChatLine.Message -> tgJoinMessages(upper.message, lower.message, saved)
        is TGChatLine.Pending -> upper.message.out && upper.message.groupable() && upper.message.keyboard.isEmpty() &&
            (!saved || upper.message.forwarded == null) &&
            (lower.pending.senderId == null || lower.pending.senderId == upper.message.senderId) &&
            closeInTime(upper.message.date, lower.pending.created)
    }
    is TGChatLine.Pending -> lower is TGChatLine.Pending && upper.pending.senderId == lower.pending.senderId &&
        closeInTime(upper.pending.created, lower.pending.created)
}

/** The conversation uses reverse layout. Its album grouping is already reflected in the row indices. */
internal fun TGChatLines.bubbleGroup(index: Int, line: TGChatLine, saved: Boolean, unread: Long?, pendingBubbles: Boolean): TGBubbleGroup {
    val older = if (index + 1 < size) this[index + 1] else null
    val newer = if (index > 0 && (pendingBubbles || !isPending(index - 1))) this[index - 1] else null
    return TGBubbleGroup.of(
        older != null && (unread == null || (line as? TGChatLine.Message)?.message?.id != unread) && tgMerge(older, line, saved),
        newer != null && (unread == null || (newer as? TGChatLine.Message)?.message?.id != unread) && tgMerge(line, newer, saved),
    )
}

internal fun tgPreviewJoin(upper: TGChat, lower: TGChat): Boolean = upper.out == lower.out &&
    upper.previewAuthor == lower.previewAuthor && upper.previewMedia != "round" && lower.previewMedia != "round" &&
    closeInTime(upper.date, lower.date)

internal val TGTheme.tails get() = bubbles && presentation.bubbleTails

/** The extra 6 dp are inside the measured and clipped bubble. A single clip spans background, gradient,
 * wallpaper sampling and border. No overlaid triangle or fixed-colour patch is needed. */
internal fun Modifier.tgTailInset(shape: Shape): Modifier = when {
    shape !is TGTailShape -> this
    shape.out -> padding(end = 6.dp)
    else -> padding(start = 6.dp)
}

@Composable
internal fun TGTheme.chatShape(out: Boolean, modern: Boolean, group: TGBubbleGroup = TGBubbleGroup.Alone,
                              bare: Boolean = false, regularRadius: Int = if (modern && bubbleRadius <= 0) 18 else bubbleRadius): Shape {
    if (!tails || bare) return RoundedCornerShape(regularRadius.dp)
    val radius = if (modern && bubbleRadius > 0) bubbleRadius else regularRadius
    return remember(out, radius, group) { TGTailShape(out, radius, group) }
}

private class TGTailShape(val out: Boolean, val radius: Int, val group: TGBubbleGroup) : Shape {
    override fun createOutline(size: Size, layoutDirection: LayoutDirection, density: Density): Outline {
        val width = size.width
        val height = size.height
        if (width <= 0f || height <= 0f) return Outline.Rectangle(androidx.compose.ui.geometry.Rect.Zero)
        val px = minOf(density.density, height / 33f, width / 39f)
        val right = width - 6f * px
        val round = (radius.coerceAtLeast(0) * density.density).coerceAtMost(minOf(right, height) * .5f)
        val joined = minOf(round, 4f * density.density)
        val top = if (group.above) joined else round
        val bottom = if (group.below) joined else minOf(round, 16.5f * px)
        val direction = android.graphics.Path.Direction.CW
        val body = android.graphics.Path().apply {
            addRoundRect(0f, 0f, right, height, floatArrayOf(round, round, top, top, bottom, bottom, round, round), direction)
        }
        if (!group.below) {
            // Telegram's 33 x 33 source patch, stretched only through its centre. Rebuild the 6 x 17 edge.
            fun x(v: Float) = right + (v - 33f) * px
            fun y(v: Float) = height + (v - 33f) * px
            val tail = android.graphics.Path().apply {
                moveTo(x(16.5f), y(16f))
                lineTo(x(33f), y(16f))
                lineTo(x(33f), y(24.5f))
                lineTo(x(51f), y(24.5f))
                if (radius >= 14) {
                    quadTo(x(51f), y(33f), x(37.5f), y(33f))
                    quadTo(x(24f), y(33f), x(24f), y(24.5f))
                } else {
                    lineTo(x(51f), y(33f))
                    lineTo(x(22f), y(33f))
                    lineTo(x(22f), y(24.5f))
                }
                lineTo(x(16.5f), y(24.5f))
                close()
            }
            val cut = android.graphics.Path().apply { addOval(x(33f), y(14f), x(56f), y(35f), direction) }
            val bounds = android.graphics.Path().apply { addRect(0f, 0f, width, height, direction) }
            if (tail.op(cut, android.graphics.Path.Op.DIFFERENCE) && tail.op(bounds, android.graphics.Path.Op.INTERSECT))
                body.op(tail, android.graphics.Path.Op.UNION)
        }
        if (out != (layoutDirection == LayoutDirection.Ltr)) {
            body.transform(android.graphics.Matrix().apply { setScale(-1f, 1f, width / 2f, height / 2f) })
        }
        return Outline.Generic(body.asComposePath())
    }
}
