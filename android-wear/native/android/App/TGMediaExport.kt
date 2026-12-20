@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package org.tgas.nativeui

import android.content.Context
import android.media.MediaMetadataRetriever
import android.net.Uri
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.effect.Presentation
import androidx.media3.transformer.*
import kotlinx.coroutines.*
import java.io.File
import kotlin.math.roundToInt

/** Single-use Media3 export. No activity or file descriptors retained after completion. */
class TGMediaExport private constructor() {
    @Volatile var stateCode = 0
        private set
    private lateinit var task: Job
    fun cancel() { task.cancel() }

    companion object {
        @JvmStatic fun start(context: Context, source: String, target: String, limit: Int): TGMediaExport {
            val job = TGMediaExport()
            val app = context.applicationContext
            job.task = CoroutineScope(Dispatchers.Main).launch {
                try {
                    val size = withContext(Dispatchers.IO) { dimensions(source, limit) }
                    if (size == null) job.stateCode = 2 else {
                        transfer(app, source, target, size)
                        job.stateCode = 1
                    }
                } catch (_: Exception) { job.stateCode = -1 }
            }
            // Cancellation before dispatch skips the entire coroutine body, including its catch.
            // Signal the outbox only after the writer and its cancellation handler have finished.
            job.task.invokeOnCompletion { if (job.stateCode == 0) job.stateCode = -1 }
            return job
        }

        private fun dimensions(source: String, limit: Int): Pair<Int, Int>? {
            val info = MediaMetadataRetriever()
            try {
                info.setDataSource(source)
                val width = requireNotNull(info.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH)).toInt()
                val height = requireNotNull(info.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT)).toInt()
                val rotation = info.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION)?.toIntOrNull() ?: 0
                require(width in 1..16384 && height in 1..16384)
                val edge = when (limit) { 480 -> 640; 720 -> 1280; 1080 -> 1920; else -> error("Invalid resolution") }
                val ratio = minOf(edge.toDouble() / maxOf(width, height), limit.toDouble() / minOf(width, height))
                if (ratio >= 1) return null
                fun even(n: Int) = maxOf(2, (n * ratio / 2).roundToInt() * 2)
                return if (rotation % 180 != 0) even(height) to even(width) else even(width) to even(height)
            } finally { info.release() }
        }

        private suspend fun transfer(context: Context, source: String, target: String, size: Pair<Int, Int>) {
            val fit = Presentation.createForWidthAndHeight(size.first, size.second, Presentation.LAYOUT_SCALE_TO_FIT)
            val item = EditedMediaItem.Builder(MediaItem.fromUri(Uri.fromFile(File(source))))
                .setEffects(Effects(emptyList(), listOf(fit))).build()
            val done = CompletableDeferred<Unit>()
            val transformer = Transformer.Builder(context).setVideoMimeType(MimeTypes.VIDEO_H264)
                .setAudioMimeType(MimeTypes.AUDIO_AAC).addListener(object : Transformer.Listener {
                    override fun onCompleted(composition: Composition, exportResult: ExportResult) {
                        if (exportResult.videoFrameCount > 0) done.complete(Unit)
                        else done.completeExceptionally(IllegalStateException("Empty video"))
                    }
                    override fun onError(composition: Composition, exportResult: ExportResult, exportException: ExportException) {
                        done.completeExceptionally(exportException)
                    }
                }).build()
            try {
                transformer.start(item, target)
                done.await()
            } finally {
                if (!done.isCompleted) transformer.cancel()
            }
        }
    }
}
