package org.tgas.nativeui

import kotlin.math.abs
import kotlin.math.roundToInt

/** Telegram's constrained image layout, in logical points. The caller supplies the width
 * available inside the bubble. Only mosaics deliberately crop the individual pictures. */
internal data class TGPhotoGeometry(val width: Int, val height: Int, val fit: Boolean) {
    companion object {
        fun measure(w: Int, h: Int, available: Int, regular: Boolean, video: Boolean): TGPhotoGeometry {
            val ratio = if (w > 0 && h > 0) w.toDouble() / h else 4.0 / 3.0
            val maxWidth = if (regular) 440 else 300
            val maxHeight = when {
                video -> if (ratio > 1) 250 else 360
                regular -> 440
                else -> 380
            }
            val intrinsic = w.takeIf { it > 0 && h > 0 } ?: maxWidth
            val ideal = minOf(intrinsic, maxWidth, (maxHeight * ratio).roundToInt()).coerceAtLeast(170)
            val width = minOf(ideal, available.coerceAtLeast(1))
            val height = (width / ratio).roundToInt().coerceIn(74, maxHeight)
            val overflow = if (ratio > width.toDouble() / height) height * ratio - width else width / ratio - height
            return TGPhotoGeometry(width, height, abs(overflow) > 4)
        }
    }
}

/** One family, a flag or a custom document counts as one visible emoji. */
internal fun tgLargeEmojiSize(lines: Int, widest: Int) =
    (94 * doubleArrayOf(1.0, .84, .69, .53, .46, .38, .32, .27, .24, .21)[maxOf(lines, widest).coerceIn(1, 10) - 1]).toInt()
