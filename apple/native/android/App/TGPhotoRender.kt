package org.tgas.nativeui

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.RectF
import android.graphics.Typeface
import android.media.ExifInterface
import android.os.Build
import android.text.Layout
import android.text.SpannableString
import android.text.Spanned
import android.text.StaticLayout
import android.text.TextPaint
import android.text.style.ReplacementSpan
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.unit.IntSize
import java.io.File
import kotlin.math.*
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

internal enum class PhotoBrush(val label: String) {
    PENCIL("Pencil"), MARKER("Marker"), HIGHLIGHT("Highlighter"), NEON("Neon"), ARROW("Arrow"), ERASER("Eraser")
}

internal data class PhotoInk(
    val brush: PhotoBrush = PhotoBrush.PENCIL, val color: Int = Color.WHITE, val width: Float = .013f
)

internal data class PhotoStroke(val frame: PhotoFrame, val ink: PhotoInk, val points: List<Offset>)

internal data class PhotoLettering(
    val words: PhotoWords = PhotoWords(), val color: Int = Color.WHITE, val font: String = "sans-serif",
    val style: Int = 0, val align: Paint.Align = Paint.Align.CENTER, val pictures: Map<String, Bitmap> = emptyMap()
) {
    val content get() = words.content

    fun updated(next: PhotoWords, doc: TGStickerDoc? = null, picture: Bitmap? = null): PhotoLettering {
        val images = if (doc?.docId != null && picture != null) pictures + (doc.docId to picture) else pictures
        val ids = next.spans.mapTo(mutableSetOf()) { it.id }
        return copy(words = next, pictures = images.filterKeys { it in ids })
    }
}

/** Draw the picked artwork at the font's size, including on the higher-resolution exported photo.
 * StaticLayout handles bidi, line breaks and alignment for runs around a replacement. */
private class PhotoEmojiSpan(private val image: Bitmap) : ReplacementSpan() {
    override fun getSize(paint: Paint, text: CharSequence, start: Int, end: Int, fm: Paint.FontMetricsInt?): Int =
        paint.textSize.roundToInt().coerceAtLeast(1)

    override fun draw(canvas: Canvas, text: CharSequence, start: Int, end: Int, x: Float,
                      top: Int, y: Int, bottom: Int, paint: Paint) {
        if (paint.style == Paint.Style.STROKE) return
        val side = paint.textSize
        val t = y + (paint.ascent() + paint.descent() - side) / 2f
        canvas.drawBitmap(image, null, RectF(x, t, x + side, t + side), Paint(Paint.FILTER_BITMAP_FLAG))
    }
}

internal data class PhotoLayer(
    val frame: PhotoFrame, val sticker: Bitmap? = null, val text: PhotoLettering = PhotoLettering(),
    val at: Offset = Offset(.5f, .5f), val scale: Float = 1f, val rotation: Float = 0f, val emoji: Boolean = false
) {
    val isText get() = sticker == null && !emoji

    fun duplicate(): PhotoLayer {
        fun shifted(value: Float) = value + if (value > .8f) -.07f else .07f
        return copy(at = Offset(shifted(at.x), shifted(at.y)))
    }

    /** Vectors in the original stamp frame, measured from its fixed centre. */
    fun turned(start: Offset, end: Offset): PhotoLayer {
        val before = start.getDistance()
        val after = end.getDistance()
        if (before < .001f || start == end) return this
        val delta = atan2(end.y, end.x) - atan2(start.y, start.x)
        val raw = (rotation + delta * (180 / PI).toFloat()) % 360f
        val nearest = (raw / 90f).roundToInt() * 90f
        val angle = if (after < .001f) rotation else if (abs(raw - nearest) < 3f) nearest else raw
        return copy(scale = (scale * after / before).coerceIn(.18f, 4f), rotation = angle)
    }
}

/** Screen-space handles use the same transform as the painted stamp, including
 * crops and changes of perspective made since it was added. Never exported. */
internal class PhotoSelection(private val transform: Matrix, bounds: RectF, private val density: Float) {
    private val dp = density / transform.mapRadius(1f).coerceAtLeast(.001f)
    private val halfWidth = max(38 * dp, bounds.width() / 2 + 10 * dp)
    private val halfHeight = max(20 * dp, bounds.height() / 2 + 6 * dp)
    private val box = RectF(-halfWidth, -halfHeight, halfWidth, halfHeight)
    val screen = RectF().also { transform.mapRect(it, box) }
    private val handles = floatArrayOf(-halfWidth, 0f, halfWidth, 0f).also { transform.mapPoints(it) }

    fun onHandle(point: Offset) = (0..2 step 2).any { i ->
        hypot(point.x - handles[i], point.y - handles[i + 1]) <= 22 * density
    }

    fun draw(canvas: Canvas) {
        val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            style = Paint.Style.STROKE
            strokeWidth = dp * 1.3f
            pathEffect = DashPathEffect(floatArrayOf(7 * dp, 5 * dp), 0f)
        }
        canvas.save()
        canvas.concat(transform)
        canvas.drawRoundRect(box, 10 * dp, 10 * dp, ink)
        canvas.restore()
        ink.style = Paint.Style.FILL
        ink.pathEffect = null
        for (i in 0..2 step 2) {
            ink.color = Color.WHITE
            canvas.drawCircle(handles[i], handles[i + 1], 6 * density, ink)
            ink.color = 0xff168cff.toInt()
            canvas.drawCircle(handles[i], handles[i + 1], 4.5f * density, ink)
        }
    }
}

internal data class PhotoEdits(
    val frame: PhotoFrame = PhotoFrame(), val tuning: PhotoTuning = PhotoTuning(),
    val strokes: List<PhotoStroke> = emptyList(), val layers: List<PhotoLayer> = emptyList(),
    val pose: StickerPose = StickerPose(), val mask: StickerMask = StickerMask()
)

internal fun decodePhoto(file: File, limit: Int): Bitmap {
    if (Build.VERSION.SDK_INT >= 28) {
        return ImageDecoder.decodeBitmap(ImageDecoder.createSource(file)) { decoder, info, _ ->
            decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            val scale = limit.toFloat() / max(info.size.width, info.size.height)
            if (scale < 1) decoder.setTargetSize(max(1, (info.size.width * scale).roundToInt()), max(1, (info.size.height * scale).roundToInt()))
        }
    }
    // 5.1: inSampleSize starts at 0, so the loop divided by zero and no photo opened in the editor before Android 9.
    val options = BitmapFactory.Options().apply { inJustDecodeBounds = true; inSampleSize = 1 }
    BitmapFactory.decodeFile(file.path, options)
    options.inJustDecodeBounds = false
    while (max(options.outWidth, options.outHeight) / options.inSampleSize > limit) options.inSampleSize *= 2
    val original = requireNotNull(BitmapFactory.decodeFile(file.path, options))
    val orientation = ExifInterface(file.path).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1)
    val matrix = Matrix()
    when (orientation) {
        3, 4 -> matrix.setRotate(180f)
        5, 6 -> matrix.setRotate(90f)
        7, 8 -> matrix.setRotate(-90f)
    }
    if (orientation in listOf(2, 4, 5, 7)) matrix.postScale(-1f, 1f)
    if (matrix.isIdentity) return original
    // 5.1: the unrotated copy is not kept alongside the turned one.
    return Bitmap.createBitmap(original, 0, 0, original.width, original.height, matrix, true).also {
        if (it !== original) original.recycle()
    }
}

/** The preview, export, overlay positioning and hit testing all share the same projection.
 * A layer keeps the frame at creation, not a series of resampled, increasingly blurry bitmaps. */
internal class PhotoProjection(val source: Bitmap, val frame: PhotoFrame) {
    private val w = if (frame.swapped) source.height else source.width
    private val h = if (frame.swapped) source.width else source.height
    val width = (w * frame.box.width).roundToInt().coerceAtLeast(1)
    val height = (h * frame.box.height).roundToInt().coerceAtLeast(1)
    private val transform = Matrix().apply {
        val x = w.toFloat()
        val y = h.toFloat()
        check(setPolyToPoly(frame.corners(source.width, source.height), 0,
            floatArrayOf(0f, 0f, x, 0f, x, y, 0f, y), 0, 4))
        postTranslate(-frame.box.left * w, -frame.box.top * h)
    }

    private fun from(other: PhotoProjection): Matrix = Matrix().also {
        check(other.transform.invert(it))
        it.postConcat(transform)
    }

    fun toLayer(layer: PhotoLayer, point: Offset): Offset {
        if (layer.frame == frame) return point
        val before = PhotoProjection(source, layer.frame)
        val mapped = floatArrayOf(point.x * width, point.y * height)
        before.from(this).mapPoints(mapped)
        return Offset(mapped[0] / before.width, mapped[1] / before.height)
    }

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    suspend fun filtered(tune: PhotoTuning): Bitmap {
        val context = currentCoroutineContext()
        context.ensureActive()
        val result = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        try {
            Canvas(result).drawBitmap(source, transform, paint)
            applyFilters(result, tune)
            context.ensureActive()
            return result
        } catch (error: Throwable) {
            // The caller only takes ownership once the preview or export has finished rendering.
            result.recycle()
            throw error
        }
    }

    fun selection(layer: PhotoLayer, display: IntSize, density: Float): PhotoSelection {
        val view = if (layer.frame == frame) this else PhotoProjection(source, layer.frame)
        val matrix = Matrix().apply {
            setScale(layer.scale, layer.scale)
            postRotate(layer.rotation)
            postTranslate(layer.at.x * view.width, layer.at.y * view.height)
            if (view !== this@PhotoProjection) postConcat(from(view))
            postScale(display.width.toFloat() / width, display.height.toFloat() / height)
        }
        return PhotoSelection(matrix, view.stamp(null, layer), density)
    }

    fun vector(layer: PhotoLayer, point: Offset): Offset {
        val view = if (layer.frame == frame) this else PhotoProjection(source, layer.frame)
        val d = toLayer(layer, point) - layer.at
        return Offset(d.x * view.width, d.y * view.height)
    }

    fun decorate(canvas: Canvas, edits: PhotoEdits, active: PhotoStroke? = null) {
        if (edits.strokes.isEmpty() && edits.layers.isEmpty() && active == null) return
        val previous = mutableMapOf(frame to this)
        fun viewOf(frame: PhotoFrame) = previous.getOrPut(frame) { PhotoProjection(source, frame) }
        if (edits.strokes.isNotEmpty() || active != null) {
            // CLEAR erases only the drawing, leaving the photograph and the independent stamps intact.
            val erasing = active?.ink?.brush == PhotoBrush.ERASER || edits.strokes.any { it.ink.brush == PhotoBrush.ERASER }
            if (erasing) canvas.saveLayer(0f, 0f, width.toFloat(), height.toFloat(), null)
            for (stroke in edits.strokes) {
                val view = viewOf(stroke.frame)
                canvas.save()
                if (view !== this) canvas.concat(from(view))
                view.stroke(canvas, stroke)
                canvas.restore()
            }
            // The stroke under the finger always uses the current projection.
            if (active != null) stroke(canvas, active)
            if (erasing) canvas.restore()
        }
        for (layer in edits.layers) {
            val view = viewOf(layer.frame)
            canvas.save()
            if (view !== this) canvas.concat(from(view))
            canvas.translate(layer.at.x * view.width, layer.at.y * view.height)
            canvas.rotate(layer.rotation)
            canvas.scale(layer.scale, layer.scale)
            view.stamp(canvas, layer)
            canvas.restore()
        }
    }

    fun contains(layer: PhotoLayer, point: Offset): Boolean {
        val view = if (frame == layer.frame) this else PhotoProjection(source, layer.frame)
        val p = toLayer(layer, point) - layer.at
        val x = p.x * view.width / layer.scale
        val y = p.y * view.height / layer.scale
        val a = -layer.rotation * (PI / 180).toFloat()
        val bounds = view.stamp(null, layer)
        val pad = .035f * view.unit / layer.scale
        bounds.inset(-pad, -pad)
        return bounds.contains(x * cos(a) - y * sin(a), x * sin(a) + y * cos(a))
    }

    private val unit = min(width, height).toFloat()

    private fun stroke(canvas: Canvas, line: PhotoStroke) {
        val points = line.points
        if (points.isEmpty()) return
        val brush = line.ink.brush
        val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            color = line.ink.color
            strokeWidth = max(1f, unit * line.ink.width) * when (brush) {
                PhotoBrush.MARKER -> 2f
                PhotoBrush.HIGHLIGHT, PhotoBrush.ERASER -> 3f
                else -> 1f
            }
            strokeCap = if (brush == PhotoBrush.MARKER || brush == PhotoBrush.HIGHLIGHT) Paint.Cap.SQUARE else Paint.Cap.ROUND
            strokeJoin = Paint.Join.ROUND
            if (brush == PhotoBrush.HIGHLIGHT) alpha = 95
            if (brush == PhotoBrush.MARKER) alpha = 210
            if (brush == PhotoBrush.ERASER) xfermode = PorterDuffXfermode(PorterDuff.Mode.CLEAR)
        }
        val start = points.first()
        val end = points.last()
        val path = Path().apply {
            moveTo(start.x * width, start.y * height)
            if (points.size == 1) rLineTo(.01f, 0f)
            if (brush == PhotoBrush.ARROW) {
                val x = end.x * width
                val y = end.y * height
                val dx = (end.x - start.x) * width
                val dy = (end.y - start.y) * height
                val theta = atan2(dy, dx)
                val head = min(ink.strokeWidth * 5, hypot(dx, dy) * .5f)
                lineTo(x, y)
                for (a in listOf(theta + .6f, theta - .6f)) {
                    moveTo(x, y)
                    lineTo(x - cos(a) * head, y - sin(a) * head)
                }
            } else {
                for (i in 1 until points.size) {
                    val p = points[i - 1]
                    val q = points[i]
                    quadTo(p.x * width, p.y * height, (p.x + q.x) * width / 2, (p.y + q.y) * height / 2)
                }
                lineTo(end.x * width, end.y * height)
            }
        }
        if (brush == PhotoBrush.NEON) {
            val core = ink.strokeWidth
            for (i in 5 downTo 1) {
                ink.alpha = 64 / i
                ink.strokeWidth = core * (i + 1)
                canvas.drawPath(path, ink)
            }
            ink.alpha = 255
            ink.strokeWidth = core * 1.4f
            canvas.drawPath(path, ink)
            ink.color = Color.WHITE
            ink.strokeWidth = core * .55f
        }
        canvas.drawPath(path, ink)
    }

    private fun richStamp(canvas: Canvas?, format: PhotoLettering): RectF {
        val text = SpannableString(format.content)
        for (span in format.words.spans) {
            val image = format.pictures[span.id] ?: continue
            if (format.content.startsWith(span.alt, span.at)) {
                text.setSpan(PhotoEmojiSpan(image), span.at, span.at + span.alt.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            }
        }
        // Keep sub-pixel sizes legible when scaled down by laying out above the preview resolution.
        val ink = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            color = format.color
            typeface = Typeface.create(format.font, Typeface.BOLD)
            textSize = 128f
        }
        val alignment = when (format.align) {
            Paint.Align.LEFT -> Layout.Alignment.ALIGN_NORMAL
            Paint.Align.RIGHT -> Layout.Alignment.ALIGN_OPPOSITE
            else -> Layout.Alignment.ALIGN_CENTER
        }
        val widthPx = ceil(Layout.getDesiredWidth(text, ink)).toInt().coerceAtLeast(1)
        val layout = StaticLayout.Builder.obtain(text, 0, text.length, ink, widthPx)
            .setAlignment(alignment).setIncludePad(false).build()
        val scale = minOf(unit * .09f / ink.textSize, width * .88f / widthPx, height * .88f / layout.height)
        val w = widthPx * scale / 2
        val h = layout.height * scale / 2
        val bounds = RectF(-w, -h, w, h)
        val contrast = if (Color.luminance(format.color) < .35f) Color.WHITE else Color.BLACK
        if (format.style == 2) {
            val pad = ink.textSize * .2f * scale
            bounds.inset(-pad, -pad / 2)
            canvas?.drawRoundRect(bounds, pad, pad, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = contrast })
        }
        if (canvas == null) return bounds
        canvas.save()
        canvas.translate(-w, -h)
        canvas.scale(scale, scale)
        if (format.style == 1) {
            ink.style = Paint.Style.STROKE
            ink.strokeJoin = Paint.Join.ROUND
            ink.strokeWidth = ink.textSize * .12f
            ink.color = contrast
            layout.draw(canvas)
            ink.color = format.color
            ink.style = Paint.Style.FILL
        }
        layout.draw(canvas)
        canvas.restore()
        return bounds
    }

    private fun stamp(canvas: Canvas?, layer: PhotoLayer): RectF {
        layer.sticker?.let { bitmap ->
            val scale = unit * .32f / max(bitmap.width, bitmap.height)
            val w = bitmap.width * scale / 2
            val h = bitmap.height * scale / 2
            val rect = RectF(-w, -h, w, h)
            canvas?.drawBitmap(bitmap, null, rect, paint)
            return rect
        }
        val format = layer.text
        if (format.words.spans.isNotEmpty()) return richStamp(canvas, format)
        val lines = format.content.lines()
        val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = format.color
            typeface = Typeface.create(format.font, if (layer.emoji) Typeface.NORMAL else Typeface.BOLD)
            textAlign = format.align
            textSize = unit * if (layer.emoji) .24f else .09f
        }
        val longest = max(1f, lines.maxOf { ink.measureText(it) })
        ink.textSize *= minOf(1f, width * .88f / longest, height * .88f / (lines.size * ink.fontSpacing))
        val halfWidth = lines.maxOf { ink.measureText(it) } / 2
        val halfHeight = (ink.descent() - ink.ascent() + (lines.size - 1) * ink.fontSpacing) / 2
        val bounds = RectF(-halfWidth, -halfHeight, halfWidth, halfHeight)
        val contrast = if (Color.luminance(format.color) < .35f) Color.WHITE else Color.BLACK
        if (format.style == 2) {
            val pad = ink.textSize * .2f
            bounds.inset(-pad, -pad / 2)
            canvas?.drawRoundRect(bounds, pad, pad, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = contrast })
        }
        if (canvas == null) return bounds
        val x = when (format.align) {
            Paint.Align.LEFT -> -halfWidth
            Paint.Align.RIGHT -> halfWidth
            else -> 0f
        }
        for ((i, line) in lines.withIndex()) {
            val y = -halfHeight - ink.ascent() + i * ink.fontSpacing
            if (format.style == 1) {
                ink.style = Paint.Style.STROKE
                ink.strokeJoin = Paint.Join.ROUND
                ink.strokeWidth = ink.textSize * .12f
                ink.color = contrast
                canvas.drawText(line, x, y, ink)
                ink.color = format.color
                ink.style = Paint.Style.FILL
            }
            canvas.drawText(line, x, y, ink)
        }
        return bounds
    }
}

/** Bound temporary buffers to a few scanlines and a small downsample, even at export size. */
private suspend fun PhotoProjection.applyFilters(result: Bitmap, tune: PhotoTuning) {
    val colour = tune.hasColourEdits
    if (!colour && !tune.blurs) return
    val context = currentCoroutineContext()
    val filter = PhotoFilter(tune, width, height)
    val out = IntArray(width)
    fun read(y: Int, row: IntArray) = result.getPixels(row, 0, width, 0, y, width, 1)
    fun write(y: Int) = result.setPixels(out, 0, width, 0, y, width, 1)
    if (colour && filter.independent) {
        // A strip per JNI crossing instead of two bitmap calls per scanline.
        val lines = min(height, 16)
        val pixels = IntArray(width * lines)
        for (y in 0 until height step lines) {
            context.ensureActive()
            val n = min(lines, height - y)
            result.getPixels(pixels, 0, width, 0, y, width, n)
            filter.mapChannels(pixels, pixels, width * n)
            result.setPixels(pixels, 0, width, 0, y, width, n)
        }
    } else if (colour) {
        val rows = Array(3) { IntArray(width) }
        read(0, rows[0])
        rows[0].copyInto(rows[2])
        for (y in 0 until height) {
            if (y % 32 == 0) context.ensureActive()
            read(min(y + 1, height - 1), rows[(y + 1) % 3])
            filter.adjust(y, rows[(y + 2) % 3], rows[y % 3], rows[(y + 1) % 3], out)
            write(y)
        }
    }
    if (tune.blurs) {
        val scale = min(1f, 288f / max(width, height))
        val w = max(1, (width * scale).roundToInt())
        val h = max(1, (height * scale).roundToInt())
        val small = Bitmap.createScaledBitmap(result, w, h, true)
        val pixels = IntArray(w * h)
        small.getPixels(pixels, 0, w, 0, 0, w, h)
        softenPhoto(pixels, w, h, max(1, (min(w, h) * .055f * tune.intensity).roundToInt()))
        val soft = Bitmap.createBitmap(pixels, w, h, Bitmap.Config.ARGB_8888)
        if (small !== result) small.recycle()
        val strip = Bitmap.createBitmap(width, 1, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(strip)
        val ink = Paint(Paint.FILTER_BITMAP_FLAG)
        val blurred = IntArray(width)
        val destination = RectF(0f, 0f, width.toFloat(), height.toFloat())
        try {
            for (y in 0 until height) {
                if (y % 32 == 0) context.ensureActive()
                destination.offsetTo(0f, -y.toFloat())
                canvas.drawBitmap(soft, null, destination, ink)
                strip.getPixels(blurred, 0, width, 0, 0, width, 1)
                read(y, out)
                filter.blend(y, out, blurred)
                write(y)
            }
        } finally {
            strip.recycle()
            soft.recycle()
        }
    }
}
