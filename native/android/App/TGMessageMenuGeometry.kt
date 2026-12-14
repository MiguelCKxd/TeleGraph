// The message menu works in physical pixels local to the chat, including in a split window.
package org.tgas.nativeui

import kotlin.math.roundToInt

internal data class TGMenuRect(val left: Int, val top: Int, val width: Int, val height: Int) {
    val bottom get() = top + height
}

internal data class TGMenuSpace(
    val width: Int, val margin: Int, val gap: Int, val source: TGMenuRect, val right: Boolean,
    val scale: Float, val firstTop: Int, val lastBottom: Int, val actionLimit: Int,
) {
    private val previewWidth = (source.width * scale).roundToInt().coerceAtLeast(1)
    val previewHeight = (source.height * scale).roundToInt().coerceIn(1, maxOf(1, lastBottom - firstTop - actionLimit))

    /** After the action column has been measured once, shift only the missing distance. */
    fun bubble(actionHeight: Int): TGMenuRect {
        val x = source.left + if (right) source.width - previewWidth else 0
        val lastTop = maxOf(firstTop, lastBottom - actionHeight - previewHeight)
        return TGMenuRect(x.coerceIn(0, maxOf(0, width - previewWidth)),
            source.top.coerceIn(firstTop, lastTop), previewWidth, previewHeight)
    }

    fun panelLeft(bubble: TGMenuRect, panelWidth: Int): Int {
        val x = bubble.left + if (right) bubble.width - panelWidth else 0
        return x.coerceIn(margin, maxOf(margin, width - margin - panelWidth))
    }
}

/**
 * Reserve only about 2½ actions under the message. Give the scroll viewport every remaining
 * pixel below the original position, without pushing the message up to show more actions.
 * A tall message opens at its end, at its normal type size. A larger portion of the screen
 * goes to the commands when that message already requires a scrolling preview.
 */
internal fun tgMenuSpace(width: Int, height: Int, source: TGMenuRect, right: Boolean,
                        reactions: Int, inset: Int, minimumActions: Int,
                        maximumActions: Int = Int.MAX_VALUE): TGMenuSpace {
    val margin = minOf(inset, width / 4, height / 10)
    val gap = margin
    val first = margin + reactions + if (reactions > 0) gap else 0
    val last = height - margin - gap
    val usable = maxOf(2, last - first)
    val minimum = minimumActions.coerceIn(1, maxOf(1, usable / 2))
    val scale = minOf(1f, width.toFloat() / source.width.coerceAtLeast(1))
    val preview = (scale * source.height).roundToInt().coerceAtLeast(1)
    val preferred = minOf(minimum * 2, usable / 2)
    val reserve = when {
        preview > usable - minimum -> preferred
        preview > usable / 2 -> minOf(preferred, usable - preview)
        else -> minimum
    }
    // 4.3 (point 28): the list stops at `maximumActions` and scrolls for the rest, as in Telegram.
    val limit = maxOf(reserve, minOf(maximumActions, last - maxOf(first, source.top) - preview))
    return TGMenuSpace(width, margin, gap, source, right, scale, first, last, limit)
}
