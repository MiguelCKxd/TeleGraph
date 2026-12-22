package org.tgas.nativeui

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.Shader
import android.graphics.drawable.AdaptiveIconDrawable
import android.graphics.drawable.ColorDrawable
import android.os.Build
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import org.json.JSONObject

/**
 * Coordinates belong to the unit square, independent of gallery resolution, screen rotation
 * and launcher density. The editor, PNG, shortcut and widget all use the same drawing code.
 */
internal data class TGIconArt(
    val zoom: Float = 1f, val x: Float = 0f, val y: Float = 0f, val turns: Int = 0,
    val shape: String = "auto", val radius: Float = .225f,
    val fill: String = "transparent", val first: Int = 0xff357ced.toInt(),
    val second: Int = 0xff9f40f7.toInt(), val angle: Float = 45f
) {
    fun json(): String = JSONObject().put("zoom", zoom).put("x", x).put("y", y).put("turns", turns)
        .put("shape", shape).put("radius", radius).put("fill", fill).put("first", first)
        .put("second", second).put("angle", angle).toString()

    companion object {
        const val EXPORT = 1024
        const val SOURCE = 2048
        const val MIN_ZOOM = .1f
        const val MAX_ZOOM = 5f

        fun read(value: String): TGIconArt {
            val obj = runCatching { JSONObject(value) }.getOrNull() ?: return TGIconArt()
            fun number(key: String, fallback: Float, low: Float, high: Float) =
                obj.optDouble(key).toFloat().takeIf { it.isFinite() }?.coerceIn(low, high) ?: fallback
            return TGIconArt(
                number("zoom", 1f, MIN_ZOOM, MAX_ZOOM), number("x", 0f, -10000f, 10000f),
                number("y", 0f, -10000f, 10000f), obj.optInt("turns") and 3,
                obj.optString("shape").takeIf { it in setOf("round", "square", "circle") } ?: "auto",
                number("radius", .225f, 0f, .5f),
                obj.optString("fill").takeIf { it in setOf("color", "gradient") } ?: "transparent",
                obj.optInt("first", TGIconArt().first) or -0x1000000, obj.optInt("second", TGIconArt().second) or -0x1000000,
                number("angle", 45f, 0f, 360f)
            )
        }
    }

    /** Keep a patch of the photograph on screen, even for an extreme panorama or a zoomed-out image. */
    fun range(photo: Bitmap, horizontal: Boolean): Float {
        val width = (turns % 2 == 0) == horizontal
        val length = (if (width) photo.width else photo.height).toFloat() / min(photo.width, photo.height)
        return (.5f * (1f + length * zoom) - .12f).coerceAtLeast(.4f)
    }

    fun fit(photo: Bitmap) = copy(
        x = range(photo, true).let { x.coerceIn(-it, it) },
        y = range(photo, false).let { y.coerceIn(-it, it) }
    )

    /** The pinch anchor moves with the fingers. Screen coordinates have their origin at the centre. */
    fun move(photo: Bitmap, anchorX: Float, anchorY: Float, dx: Float, dy: Float, factor: Float): TGIconArt {
        val next = (zoom * factor).coerceIn(MIN_ZOOM, MAX_ZOOM)
        return copy(zoom = next, x = anchorX + (x - anchorX) * next / zoom + dx,
            y = anchorY + (y - anchorY) * next / zoom + dy).fit(photo)
    }

    fun rotate(): TGIconArt = copy(turns = (turns + 1) % 4, x = -y, y = x)

    /** Use the launcher's cutout for Auto. The adaptive shortcut supplies that cutout itself. */
    private fun outline(size: Int): Path {
        if (shape == "auto" && Build.VERSION.SDK_INT >= 26) {
            val icon = AdaptiveIconDrawable(ColorDrawable(0xff000000.toInt()), ColorDrawable(0))
            icon.setBounds(0, 0, size, size)
            return Path(icon.iconMask)
        }
        val s = size.toFloat()
        val r = s * when (shape) { "square" -> 0f; "circle" -> .5f; "round" -> radius; else -> .225f }
        return Path().apply { addRoundRect(0f, 0f, s, s, r, r, Path.Direction.CW) }
    }

    fun draw(canvas: Canvas, photo: Bitmap, size: Int, adaptiveShortcut: Boolean = false) {
        if (size <= 0) return
        val s = size.toFloat()
        val clip = shape != "square" && !(adaptiveShortcut && shape == "auto")
        if (clip) canvas.saveLayer(0f, 0f, s, s, null) else canvas.save()
        canvas.clipRect(0, 0, size, size)
        val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
        if (fill != "transparent") {
            paint.color = first
            if (fill == "gradient") {
                val radians = Math.toRadians(angle.toDouble())
                val x = cos(radians).toFloat()
                val y = sin(radians).toFloat()
                val span = s * .5f * (abs(x) + abs(y))
                paint.shader = LinearGradient(s / 2 - x * span, s / 2 - y * span,
                    s / 2 + x * span, s / 2 + y * span, first, second, Shader.TileMode.CLAMP)
            }
            canvas.drawRect(0f, 0f, s, s, paint)
            paint.shader = null
        }
        canvas.save()
        canvas.translate((.5f + x) * s, (.5f + y) * s)
        canvas.rotate(90f * turns)
        val scale = s * zoom / min(photo.width, photo.height)
        canvas.scale(scale, scale)
        val hw = photo.width / 2f
        val hh = photo.height / 2f
        canvas.drawBitmap(photo, null, android.graphics.RectF(-hw, -hh, hw, hh), paint)
        canvas.restore()
        if (clip) {
            val outside = outline(size).apply { toggleInverseFillType() }
            paint.xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_OUT)
            canvas.drawPath(outside, paint)
        }
        canvas.restore()
    }

    fun render(photo: Bitmap, adaptiveShortcut: Boolean = false): Bitmap =
        Bitmap.createBitmap(EXPORT, EXPORT, Bitmap.Config.ARGB_8888).also {
            draw(Canvas(it), photo, EXPORT, adaptiveShortcut)
        }
}
