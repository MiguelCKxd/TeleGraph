package org.tgas.nativeui

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.RectF
import android.util.Base64
import java.io.ByteArrayOutputStream
import kotlin.math.*
import kotlinx.coroutines.*

internal const val STICKER_SIDE = 512

private fun Bitmap.png(): String {
    val stream = ByteArrayOutputStream()
    check(compress(Bitmap.CompressFormat.PNG, 100, stream))
    return Base64.encodeToString(stream.toByteArray(), Base64.NO_WRAP)
}

internal suspend fun stickerCutout(client: TGClient, source: Bitmap): Bitmap = withContext(Dispatchers.Default) {
    val reply = client.api.stickerCutout(png = source.png()) as org.json.JSONObject
    val data = Base64.decode(reply.getString("png"), Base64.DEFAULT)
    val mask = requireNotNull(BitmapFactory.decodeByteArray(data, 0, data.size))
    check(mask.width == source.width && mask.height == source.height)
    mask
}

/** The square never contains the checkerboard. Both the preview and the final PNG use
 * this exact transform of the masked image, independently of the size of the phone. */
internal class StickerSubject(private val bitmap: Bitmap, private val side: Int) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val rect = RectF(-bitmap.width / 2f, -bitmap.height / 2f, bitmap.width / 2f, bitmap.height / 2f)

    fun draw(canvas: Canvas, pose: StickerPose) {
        canvas.save()
        canvas.translate(pose.x * STICKER_SIDE, pose.y * STICKER_SIDE)
        canvas.rotate(pose.angle)
        val scale = STICKER_SIDE * pose.scale / side
        canvas.scale(scale, scale)
        canvas.drawBitmap(bitmap, null, rect, paint)
        canvas.restore()
    }
}

/** Rebuild the alpha mask from immutable strokes, not from already erased pixels. Restoring
 * always reveals the source, including anything missed by the automatic cut. The outline
 * has its own margin so it continues around subjects touching an edge of the source photo. */
internal suspend fun stickerSubject(
    source: Bitmap, cutout: Bitmap?, mask: StickerMask, tuning: PhotoTuning
): StickerSubject {
    val context = currentCoroutineContext()
    val side = max(source.width, source.height)
    if (mask == StickerMask() && !tuning.hasColourEdits && !tuning.blurs) return StickerSubject(source, side)
    val filtered = PhotoProjection(source, PhotoFrame()).filtered(tuning)
    try {
        if (mask.cut || mask.strokes.isNotEmpty()) {
            // DST_IN needs a colour source. Android treats an ALPHA_8 bitmap as coverage
            // and skips fully transparent pixels, which would keep the erased background.
            val alpha = Bitmap.createBitmap(source.width, source.height, Bitmap.Config.ARGB_8888)
            try {
                val canvas = Canvas(alpha)
                val rect = RectF(0f, 0f, source.width.toFloat(), source.height.toFloat())
                if (mask.cut) canvas.drawBitmap(requireNotNull(cutout), null, rect, null)
                else canvas.drawColor(Color.WHITE)
                val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = Color.WHITE
                    style = Paint.Style.STROKE
                    strokeCap = Paint.Cap.ROUND
                    strokeJoin = Paint.Join.ROUND
                }
                canvas.translate(source.width / 2f, source.height / 2f)
                val clear = PorterDuffXfermode(PorterDuff.Mode.CLEAR)
                for (stroke in mask.strokes) {
                    context.ensureActive()
                    ink.strokeWidth = stroke.width * side
                    ink.xfermode = if (stroke.restore) null else clear
                    val path = Path()
                    for ((i, point) in stroke.points.withIndex()) {
                        if (i == 0) path.moveTo(point.x * side, point.y * side)
                        else path.lineTo(point.x * side, point.y * side)
                    }
                    if (stroke.points.size == 1) path.rLineTo(.01f, 0f)
                    canvas.drawPath(path, ink)
                }
                Canvas(filtered).drawBitmap(alpha, null, rect, Paint().apply {
                    xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_IN)
                })
            } finally { alpha.recycle() }
        }
        if (!mask.outline) return StickerSubject(filtered, side)
        val pad = (side * .018f).roundToInt().coerceAtLeast(1)
        val result = Bitmap.createBitmap(source.width + pad * 2, source.height + pad * 2, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(result)
        val white = Paint(Paint.FILTER_BITMAP_FLAG).apply { color = Color.WHITE }
        val alpha = filtered.extractAlpha()
        try {
            // Stamp the silhouette on two concentric rings, once per mask, not per animation frame.
            for (i in 0 until 36) {
                context.ensureActive()
                val a = i * (PI / 12).toFloat()
                val r = if (i < 24) pad.toFloat() else pad * .5f
                canvas.drawBitmap(alpha, pad + cos(a) * r, pad + sin(a) * r, white)
            }
        } finally { alpha.recycle() }
        canvas.drawBitmap(filtered, pad.toFloat(), pad.toFloat(), null)
        filtered.recycle()
        return StickerSubject(result, side)
    } catch (error: Throwable) {
        filtered.recycle()
        throw error
    }
}

internal suspend fun makeSticker(source: Bitmap, cutout: Bitmap?, edits: PhotoEdits): Bitmap =
    withContext(Dispatchers.Default) {
        val subject = stickerSubject(source, cutout, edits.mask, edits.tuning)
        val result = Bitmap.createBitmap(STICKER_SIDE, STICKER_SIDE, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(result)
        subject.draw(canvas, edits.pose)
        PhotoProjection(result, PhotoFrame()).decorate(canvas, edits)
        result
    }

internal suspend fun encodeSticker(bitmap: Bitmap) = withContext(Dispatchers.Default) { bitmap.png() }
