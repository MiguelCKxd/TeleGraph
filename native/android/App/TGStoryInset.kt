package org.tgas.nativeui

import kotlin.math.roundToInt

internal enum class TGInsetShape(val key: String, val label: String, val square: Boolean, val rounding: Float) {
    Rectangle("rect", "Original", false, 0f),
    Rounded("rounded", "Rounded", false, .14f),
    Square("square", "Square", true, 0f),
    Circle("circle", "Circle", true, .5f),
}

/** The centre is relative to the upright story, never to the phone or the layout direction.
 * Preserve the Android camera's bottom-right starting position. */
internal data class TGStoryInset(val shape: TGInsetShape = TGInsetShape.Rectangle,
                                 val x: Float = .8f, val y: Float = .81f) {
    fun bounded(): TGStoryInset {
        val halfHeight = if (shape.square) .15f * 9f / 16f else .15f
        return copy(x = (if (x.isFinite()) x else .8f).coerceIn(.175f, .825f),
            y = (if (y.isFinite()) y else .81f).coerceIn(.1f + halfHeight, .975f - halfHeight))
    }

    /** One pixel geometry for the two previews, the JPEG and the recorded frames. */
    fun rect(width: Int, height: Int): TGInsetRect {
        val center = bounded()
        val w = (width * .3f).roundToInt().coerceAtLeast(1)
        val h = if (shape.square) w else (height * .3f).roundToInt().coerceAtLeast(1)
        return TGInsetRect((center.x * width - w / 2f).roundToInt(),
            (center.y * height - h / 2f).roundToInt(), w, h, w * shape.rounding)
    }
}

internal data class TGInsetRect(val left: Int, val top: Int, val width: Int, val height: Int, val radius: Float)
