// The editor's geometry and pixel pipeline are independent of Compose, bitmap size and screen density.
package org.tgas.nativeui

import kotlin.math.*

internal data class PhotoBox(val left: Float = 0f, val top: Float = 0f, val right: Float = 1f, val bottom: Float = 1f) {
    val width get() = right - left
    val height get() = bottom - top

    fun move(dx: Float, dy: Float): PhotoBox {
        val x = dx.coerceIn(-left, 1f - right)
        val y = dy.coerceIn(-top, 1f - bottom)
        return PhotoBox(left + x, top + y, right + x, bottom + y)
    }

    companion object {
        /** [aspect] is the desired aspect ratio divided by the upright image's ratio. */
        fun fit(aspect: Float?): PhotoBox {
            if (aspect == null) return PhotoBox()
            val w = min(1f, aspect)
            val h = min(1f, 1f / aspect)
            return PhotoBox((1 - w) / 2, (1 - h) / 2, (1 + w) / 2, (1 + h) / 2)
        }

        fun drag(x: Float, y: Float, toX: Float, toY: Float, aspect: Float?): PhotoBox {
            var w = abs(toX - x)
            var h = abs(toY - y)
            if (aspect != null) {
                w = min(w, h * aspect)
                h = w / aspect
            }
            val left = if (toX >= x) x else x - w
            val top = if (toY >= y) y else y - h
            return PhotoBox(left, top, left + w, top + h)
        }
    }
}

internal data class PhotoFrame(
    val turns: Int = 0, val mirror: Boolean = false, val straighten: Float = 0f,
    val horizontal: Float = 0f, val vertical: Float = 0f, val box: PhotoBox = PhotoBox()
) {
    val swapped get() = turns % 2 != 0

    /** Inverse project the four corners into source pixels. Scale the trapezoid about the
     * centre until all four corners lie in the photo, so straightening never leaves black edges. */
    fun corners(w: Int, h: Int): FloatArray {
        val halfW = (if (swapped) h else w) / 2f
        val halfH = (if (swapped) w else h) / 2f
        val a = -straighten * (PI / 180).toFloat()
        val ca = cos(a)
        val sa = sin(a)
        val q = floatArrayOf(-1f, -1f, 1f, -1f, 1f, 1f, -1f, 1f)
        var fit = 1f
        for (i in q.indices step 2) {
            val scale = 1f / (1f + 0.28f * (q[i] * horizontal + q[i + 1] * vertical))
            val x = q[i] * halfW * scale
            val y = q[i + 1] * halfH * scale
            val u = (x * ca - y * sa) * (if (mirror) -1 else 1)
            val v = x * sa + y * ca
            q[i] = when (turns) { 0 -> u; 1 -> v; 2 -> -u; else -> -v }
            q[i + 1] = when (turns) { 0 -> v; 1 -> -u; 2 -> -v; else -> u }
            fit = maxOf(fit, 2 * abs(q[i]) / w, 2 * abs(q[i + 1]) / h)
        }
        for (i in q.indices) q[i] = (if (i % 2 == 0) w else h) / 2f + q[i] / fit
        return q
    }
}

internal enum class PhotoAdjustment(val label: String, val signed: Boolean = false) {
    ENHANCE("Enhance"), BRIGHTNESS("Brightness", true), CONTRAST("Contrast", true),
    EXPOSURE("Exposure", true), SATURATION("Saturation", true), WARMTH("Warmth", true),
    FADE("Fade"), HIGHLIGHTS("Highlights", true), SHADOWS("Shadows", true),
    VIGNETTE("Vignette"), GRAIN("Grain"), SHARPEN("Sharpen")
}

internal enum class PhotoBlur(val label: String) { OFF("Off"), RADIAL("Radial"), LINEAR("Linear") }

internal data class PhotoTint(val color: Int, val amount: Float = 0f)

internal data class PhotoTuning(
    val values: Map<PhotoAdjustment, Float> = emptyMap(),
    val shadows: PhotoTint = PhotoTint(0xff3995ff.toInt()),
    val lights: PhotoTint = PhotoTint(0xffffb82e.toInt()),
    val blur: PhotoBlur = PhotoBlur.OFF, val radius: Float = 0.28f, val angle: Float = 0f,
    val centerX: Float = 0.5f, val centerY: Float = 0.5f, val intensity: Float = 0.55f,
    val channels: List<List<Float>> = List(4) { neutral }
) {
    operator fun get(key: PhotoAdjustment) = values[key] ?: 0f
    val hasColourEdits get() = values.values.any { it != 0f } || shadows.amount != 0f ||
        lights.amount != 0f || channels.any { it != neutral }
    val blurs get() = blur != PhotoBlur.OFF && intensity > 0f

    companion object {
        val neutral = listOf(0f, .25f, .5f, .75f, 1f)
        /** Five knots, cubic interpolation. The endpoint tangents are linear extrapolations. */
        fun curve(knots: List<Float>, x: Float): Float {
            val step = (x * 4f).coerceIn(0f, 4f)
            val i = min(step.toInt(), 3)
            val u = step - i
            val a = knots[i]
            val b = knots[i + 1]
            val left = if (i == 0) b - a else (b - knots[i - 1]) / 2f
            val right = if (i == 3) b - a else (knots[i + 2] - a) / 2f
            return (a + u * (left + u * (3 * (b - a) - 2 * left - right +
                u * (2 * (a - b) + left + right)))).coerceIn(0f, 1f)
        }
    }
}

private fun Float.byte() = (this + 0.5f).toInt().coerceIn(0, 255)
private fun Int.channel(shift: Int) = this ushr shift and 255
private fun rgb(r: Int, g: Int, b: Int) = (r shl 16) or (g shl 8) or b

/** Sliding-window box filter on a small copy of the colour-corrected photo. Two passes
 * per axis give a tent kernel. Both work and memory stay bounded on full size exports. */
internal fun softenPhoto(pixels: IntArray, w: Int, h: Int, radius: Int) {
    if (radius < 1) return
    val temp = IntArray(pixels.size)
    fun pass(from: IntArray, to: IntArray, lines: Int, length: Int, step: Int, stride: Int) {
        val count = radius * 2 + 1
        for (line in 0 until lines) {
            val start = line * stride
            var r = 0
            var g = 0
            var b = 0
            for (p in -radius..radius) {
                val value = from[start + p.coerceIn(0, length - 1) * step]
                r += value.channel(16)
                g += value.channel(8)
                b += value.channel(0)
            }
            for (x in 0 until length) {
                to[start + x * step] = -0x1000000 or rgb(r / count, g / count, b / count)
                val add = from[start + min(x + radius + 1, length - 1) * step]
                val sub = from[start + max(x - radius, 0) * step]
                r += add.channel(16) - sub.channel(16)
                g += add.channel(8) - sub.channel(8)
                b += add.channel(0) - sub.channel(0)
            }
        }
    }
    repeat(2) {
        pass(pixels, temp, h, w, 1, w)
        pass(temp, pixels, w, h, w, 1)
    }
}

/** A single row and its two unmodified neighbours suffice for all adjustments,
 * including the high-pass sharpening filter. Curves and exposure are computed once. */
internal class PhotoFilter(private val tune: PhotoTuning, private val width: Int, private val height: Int) {
    private val enhance = tune[PhotoAdjustment.ENHANCE]
    private val gain = 2f.pow(2f * tune[PhotoAdjustment.EXPOSURE])
    private val offset = tune[PhotoAdjustment.BRIGHTNESS] * 100f
    private val contrast = 1f + tune[PhotoAdjustment.CONTRAST] * 0.9f + enhance * 0.2f
    private val saturation = 1f + tune[PhotoAdjustment.SATURATION] + enhance * 0.3f
    private val warmth = tune[PhotoAdjustment.WARMTH] * 55f
    private val fade = tune[PhotoAdjustment.FADE] * 0.5f
    private val lights = tune[PhotoAdjustment.HIGHLIGHTS] * 95f
    private val shadows = tune[PhotoAdjustment.SHADOWS] * 95f + enhance * 26f
    private val vignette = tune[PhotoAdjustment.VIGNETTE] * 0.65f
    private val noise = tune[PhotoAdjustment.GRAIN] * 45f
    private val sharp = tune[PhotoAdjustment.SHARPEN] * 2.4f + enhance * 0.25f
    private val fx = cos(tune.angle * (PI / 180).toFloat())
    private val fy = sin(tune.angle * (PI / 180).toFloat())
    // For independent channels fold the complete colour transform into the curve table.
    // These edits need neither a luminance calculation nor the neighbouring scanlines.
    val independent = saturation == 1f && sharp == 0f && lights == 0f && shadows == 0f &&
        vignette == 0f && noise == 0f && tune.shadows.amount == 0f && tune.lights.amount == 0f
    private val lut = Array(3) { c ->
        IntArray(256) { input ->
            val value = if (independent) {
                val shifted = (input * gain - 127.5f) * contrast + 127.5f + offset + (1 - c) * warmth
                (shifted * (1f - fade) + 127.5f * fade).byte()
            } else input
            val master = PhotoTuning.curve(tune.channels[0], value / 255f)
            (PhotoTuning.curve(tune.channels[c + 1], master) * 255f).byte()
        }
    }
    private val shadowTint = FloatArray(3) { (tune.shadows.color.channel(16 - 8 * it) - 128) * tune.shadows.amount }
    private val lightTint = FloatArray(3) { (tune.lights.color.channel(16 - 8 * it) - 128) * tune.lights.amount }

    fun mapChannels(source: IntArray, out: IntArray, count: Int) {
        val red = lut[0]
        val green = lut[1]
        val blue = lut[2]
        for (i in 0 until count) {
            val pixel = source[i]
            out[i] = (pixel and -0x1000000) or rgb(red[pixel.channel(16)], green[pixel.channel(8)], blue[pixel.channel(0)])
        }
    }

    fun adjust(y: Int, above: IntArray, row: IntArray, below: IntArray, out: IntArray) {
        if (independent) return mapChannels(row, out, row.size)
        val dy = (y + .5f) * 2 / height - 1
        var seed = y * 1_103_515_245
        for (x in row.indices) {
            val pixel = row[x]
            val lum = pixel.channel(16) * .299f + pixel.channel(8) * .587f + pixel.channel(0) * .114f
            val hi = (lum / 255f) * (lum / 255f)
            val lo = (1 - lum / 255f) * (1 - lum / 255f)
            val dx = (x + .5f) * 2 / width - 1
            val falloff = 1f - min(1f, dx * dx + dy * dy) * vignette
            seed = seed * 1_664_525 + 1_013_904_223
            val lift = offset + lo * shadows + hi * lights + noise * (seed shr 16) / 32768f
            var result = pixel and -0x1000000
            for (c in 0..2) {
                val shift = 16 - c * 8
                val raw = pixel.channel(shift)
                var value = lum + (raw - lum) * saturation
                if (sharp > 0) {
                    val average = (above[x].channel(shift) + below[x].channel(shift) +
                        row[max(0, x - 1)].channel(shift) + row[min(width - 1, x + 1)].channel(shift)) * .25f
                    value += (raw - average) * sharp
                }
                value = (value * gain - 127.5f) * contrast + 127.5f + lift + (1 - c) * warmth
                value += lo * shadowTint[c] + hi * lightTint[c]
                value = (value * (1f - fade) + 127.5f * fade) * falloff
                result = result or (lut[c][value.byte()] shl shift)
            }
            out[x] = result
        }
    }

    fun blurWeight(x: Int, y: Int): Float {
        if (tune.blur == PhotoBlur.OFF) return 0f
        val unit = min(width, height)
        val dx = (x + .5f - width * tune.centerX) / unit
        val dy = (y + .5f - height * tune.centerY) / unit
        val distance = if (tune.blur == PhotoBlur.RADIAL) hypot(dx, dy) else abs(dx * fy - dy * fx)
        val t = ((distance - tune.radius) / .16f).coerceIn(0f, 1f)
        return t * t * (3 - 2 * t)
    }

    fun blend(y: Int, row: IntArray, blurred: IntArray) {
        for (x in row.indices) {
            val weight = blurWeight(x, y)
            if (weight <= 0f) continue
            val a = row[x]
            val b = blurred[x]
            var result = a and -0x1000000
            if (weight >= 1f) {
                row[x] = result or (b and 0xffffff)
                continue
            }
            for (c in 0..2) {
                val shift = c * 8
                val raw = a.channel(shift)
                result = result or ((raw + (b.channel(shift) - raw) * weight).byte() shl shift)
            }
            row[x] = result
        }
    }
}
