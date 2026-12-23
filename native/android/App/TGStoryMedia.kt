@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package org.tgas.nativeui

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.media.MediaMetadataRetriever
import android.net.Uri
import androidx.core.content.ContextCompat
import androidx.media3.common.MimeTypes
import androidx.media3.effect.Presentation
import androidx.media3.transformer.*
import java.io.File
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlin.math.max
import kotlin.math.roundToInt
import kotlinx.coroutines.*

internal data class TGStorySource(val file: File, val duration: Long = 0L, val from: Long = 0L, val until: Long = duration) {
    val video get() = duration > 0L
    val pieces = tgStoryParts(until - from).map { (it.first + from)..(it.last + from) }
}

/** The dispatcher can discard an already-produced result on cancellation. Until the
 * calling screen receives it, the temporary file still belongs to this operation. */
internal suspend fun tgStoryOutput(work: suspend () -> TGStorySource): TGStorySource {
    var pending: TGStorySource? = null
    try {
        return withContext(Dispatchers.IO) { work().also { pending = it } }
    } catch (error: Throwable) {
        pending?.file?.delete()
        throw error
    }
}

internal fun Context.storyTemp(ext: String): File {
    val dir = File(cacheDir, "story-capture").apply { mkdirs() }
    return File.createTempFile("capture-", ".$ext", dir)
}

internal fun tgStoryEncode(context: Context, images: List<File>, columns: Int, pip: TGStoryInset? = null): File {
    val width = 1080
    val height = 1920
    val result = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
    try {
        val canvas = Canvas(result)
        val rows = images.size / columns
        val paint = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG)
        images.forEachIndexed { index, file ->
            val window = if (index > 0) pip?.rect(width, height) else null
            val dest = when {
                window != null -> Rect(window.left, window.top, window.left + window.width, window.top + window.height)
                pip != null -> Rect(0, 0, width, height)
                else -> Rect((index % columns) * width / columns, index / columns * height / rows,
                    (index % columns + 1) * width / columns, (index / columns + 1) * height / rows)
            }
            val image = decodePhoto(file, max(dest.width(), dest.height()))
            try {
                val scale = max(dest.width() / image.width.toFloat(), dest.height() / image.height.toFloat())
                val padX = ((image.width - dest.width() / scale) / 2).roundToInt().coerceAtLeast(0)
                val padY = ((image.height - dest.height() / scale) / 2).roundToInt().coerceAtLeast(0)
                if (window != null && window.radius > 0f) {
                    val clamp = android.graphics.Shader.TileMode.CLAMP
                    paint.shader = android.graphics.BitmapShader(image, clamp, clamp).apply {
                        setLocalMatrix(android.graphics.Matrix().apply {
                            setScale(scale, scale)
                            postTranslate(dest.exactCenterX() - image.width * scale / 2f, dest.exactCenterY() - image.height * scale / 2f)
                        })
                    }
                    canvas.drawRoundRect(android.graphics.RectF(dest), window.radius, window.radius, paint)
                    paint.shader = null
                } else canvas.drawBitmap(image, Rect(padX, padY, image.width - padX, image.height - padY), dest, paint)
            } finally { image.recycle() }
        }
        val out = context.storyTemp("jpg")
        try {
            out.outputStream().use { check(result.compress(Bitmap.CompressFormat.JPEG, 95, it)) }
            return out
        } catch (e: Throwable) { out.delete(); throw e }
    } finally { result.recycle() }
}

internal fun tgStoryVideoDuration(file: File): Long {
    val reader = MediaMetadataRetriever()
    return try {
        reader.setDataSource(file.absolutePath)
        check(reader.extractMetadata(MediaMetadataRetriever.METADATA_KEY_HAS_VIDEO) == "yes")
        requireNotNull(reader.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull())
            .also { check(it in 1..Int.MAX_VALUE.toLong()) }
    } finally { reader.release() }
}

/** Copy one URI granted by the system picker, never a path from another app. */
internal suspend fun tgStoryImport(context: Context, uri: Uri): TGStorySource {
    require(uri.scheme == "content")
    val type = context.contentResolver.getType(uri).orEmpty()
    val video = type.startsWith("video/")
    require(video || type.startsWith("image/"))
    val file = context.storyTemp(if (video) "mp4" else "jpg")
    try {
        val block = ByteArray(64 * 1024)
        requireNotNull(context.contentResolver.openInputStream(uri)).use { source ->
            file.outputStream().use { sink ->
                var available = (file.usableSpace - 16 * 1024 * 1024L).coerceAtMost(2_000_000_000L)
                while (true) {
                    currentCoroutineContext().ensureActive()
                    val n = source.read(block)
                    if (n < 0) break
                    available -= n
                    check(available >= 0)
                    sink.write(block, 0, n)
                }
            }
        }
        if (video) return TGStorySource(file, tgStoryVideoDuration(file))
        return TGStorySource(tgStoryEncode(context, listOf(file), 1)).also { file.delete() }
    } catch (error: Throwable) { file.delete(); throw error }
}

/** Force precise non-keyframe boundaries and the portrait crop shown by the preview. */
internal suspend fun tgStoryVideoPart(context: Context, media: TGStorySource, part: LongRange, muted: Boolean): File {
    val encoded = context.storyTemp("mp4")
    val limited = context.storyTemp("mp4")
    var ready: File? = null
    try {
        val clip = TGVideoClip(media.file, false, part.first, part.last + 1)
        val portrait = Presentation.createForWidthAndHeight(720, 1280, Presentation.LAYOUT_SCALE_TO_FIT_WITH_CROP)
        val edit = EditedMediaItem.Builder(clip.item()).setRemoveAudio(muted)
            .setEffects(Effects(emptyList(), listOf(portrait))).build()
        val composition = Composition.Builder(EditedMediaItemSequence.Builder(listOf(edit)).build()).build()
        suspendCancellableCoroutine<Unit> { continuation ->
            val transformer = Transformer.Builder(context).setPortraitEncodingEnabled(true).setVideoMimeType(MimeTypes.VIDEO_H264)
                .setAudioMimeType(MimeTypes.AUDIO_AAC).addListener(object : Transformer.Listener {
                    override fun onCompleted(composition: Composition, exportResult: ExportResult) {
                        if (exportResult.videoFrameCount <= 0) continuation.resumeWithException(IllegalStateException())
                        else continuation.resume(Unit)
                    }
                    override fun onError(composition: Composition, exportResult: ExportResult, exportException: ExportException) {
                        continuation.resumeWithException(exportException)
                    }
                }).build()
            continuation.invokeOnCancellation { ContextCompat.getMainExecutor(context).execute { transformer.cancel() } }
            transformer.start(composition, encoded.absolutePath)
        }
        ready = limitTrackEnds(encoded, limited, part.last + 1 - part.first)
        return ready
    } finally {
        if (encoded != ready) encoded.delete()
        if (limited != ready) limited.delete()
    }
}
