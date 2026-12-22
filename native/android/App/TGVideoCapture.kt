@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package org.tgas.nativeui

import android.annotation.SuppressLint
import android.content.Context
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMuxer
import android.net.Uri
import android.os.SystemClock
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.video.FallbackStrategy
import androidx.camera.video.FileOutputOptions
import androidx.camera.video.Quality
import androidx.camera.video.QualitySelector
import androidx.camera.video.Recorder
import androidx.camera.video.Recording
import androidx.camera.video.VideoCapture
import androidx.camera.video.VideoRecordEvent
import androidx.camera.view.PreviewView
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.geometry.Offset
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.effect.Presentation
import androidx.media3.effect.ScaleAndRotateTransformation
import androidx.media3.transformer.Composition
import androidx.media3.transformer.EditedMediaItem
import androidx.media3.transformer.EditedMediaItemSequence
import androidx.media3.transformer.Effects
import androidx.media3.transformer.ExportException
import androidx.media3.transformer.ExportResult
import androidx.media3.transformer.Transformer
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.withContext
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.nio.ByteBuffer
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

internal fun TGVideoClip.item(): MediaItem = MediaItem.Builder().setUri(Uri.fromFile(file))
    .setClippingConfiguration(MediaItem.ClippingConfiguration.Builder()
        .setStartPositionMs(from).setEndPositionMs(until).build()).build()

/** Crops the same centre square shown by PreviewView. Each clip can have its own orientation and lens.
 * The circle is only a display mask. Other Telegram clients expect the full square in the MP4. */
private suspend fun exportVideoNote(context: Context, clips: List<TGVideoClip>, muted: Boolean, output: File) {
    val square = Presentation.createForWidthAndHeight(VIDEO_NOTE_SIDE, VIDEO_NOTE_SIDE, Presentation.LAYOUT_SCALE_TO_FIT_WITH_CROP)
    val flip = ScaleAndRotateTransformation.Builder().setScale(-1f, 1f).build()
    val edits = clips.map { clip ->
        val effects = if (clip.mirror) listOf(flip, square) else listOf(square)
        EditedMediaItem.Builder(clip.item()).setRemoveAudio(muted)
            .setEffects(Effects(emptyList(), effects)).build()
    }
    val composition = Composition.Builder(EditedMediaItemSequence.Builder(edits).build()).build()
    suspendCancellableCoroutine<Unit> { continuation ->
        val transformer = Transformer.Builder(context).setVideoMimeType(MimeTypes.VIDEO_H264)
            .setAudioMimeType(MimeTypes.AUDIO_AAC).addListener(object : Transformer.Listener {
                override fun onCompleted(composition: Composition, exportResult: ExportResult) {
                    if (exportResult.width != VIDEO_NOTE_SIDE || exportResult.height != VIDEO_NOTE_SIDE ||
                        exportResult.videoMimeType != MimeTypes.VIDEO_H264 || exportResult.videoFrameCount <= 0) {
                        continuation.resumeWithException(IllegalStateException("Video note encoder format"))
                    } else continuation.resume(Unit)
                }
                override fun onError(composition: Composition, exportResult: ExportResult, exportException: ExportException) {
                    continuation.resumeWithException(exportException)
                }
            }).build()
        continuation.invokeOnCancellation { ContextCompat.getMainExecutor(context).execute { transformer.cancel() } }
        transformer.start(composition, output.absolutePath)
    }
}

/**
 * Some AAC encoders pad the last packet past the trim handles. At 8 kHz this can turn
 * a 59.96 s recording into an invalid 60.35 s MP4. Clip the encoded packets without a
 * second encode, marking the actual last sample duration on each affected track.
 */
internal suspend fun limitTrackEnds(file: File, output: File, ms: Long): File = withContext(Dispatchers.IO) {
    val endUs = minOf(ms, VIDEO_NOTE_MAX_MS) * 1000L
    val extractor = MediaExtractor()
    try {
        extractor.setDataSource(file.absolutePath)
        val formats = List(extractor.trackCount) { extractor.getTrackFormat(it) }
        val over = formats.map { !it.containsKey(MediaFormat.KEY_DURATION) || it.getLong(MediaFormat.KEY_DURATION) > endUs }
        if (over.none { it }) return@withContext file
        val muxer = MediaMuxer(output.absolutePath, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4)
        try {
            val tracks = formats.mapIndexed { index, format ->
                extractor.selectTrack(index)
                if (format.containsKey(MediaFormat.KEY_ROTATION)) muxer.setOrientationHint(format.getInteger(MediaFormat.KEY_ROTATION))
                muxer.addTrack(format)
            }
            muxer.start()
            val block = ByteBuffer.allocateDirect(1024 * 1024)
            val info = MediaCodec.BufferInfo()
            while (extractor.sampleTrackIndex >= 0) {
                val pts = extractor.sampleTime
                if (pts < endUs) {
                    block.clear()
                    val count = extractor.readSampleData(block, 0)
                    if (count < 0) break
                    val key = extractor.sampleFlags and MediaExtractor.SAMPLE_FLAG_SYNC != 0
                    info.set(0, count, pts, if (key) MediaCodec.BUFFER_FLAG_KEY_FRAME else 0)
                    muxer.writeSampleData(tracks[extractor.sampleTrackIndex], block, info)
                }
                if (!extractor.advance()) break
            }
            for (index in tracks.indices) if (over[index]) {
                info.set(0, 0, endUs, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                muxer.writeSampleData(tracks[index], block, info)
            }
            muxer.stop()
            output
        } finally { muxer.release() }
    } finally { extractor.release() }
}

internal enum class TGCameraPhase { CAPTURING, FINISHING, REVIEW, SENDING }

/** One recording belongs to one chat and one account. CameraX finalizes a take asynchronously:
 * do not switch lenses or read the file until its Finalize event, even on a very quick slide. */
internal class TGVideoCapture(
    private val context: Context, private val store: TGStore, private val scope: CoroutineScope,
    private val origin: TGConversationState, private val finished: () -> Unit,
) {
    private enum class After { REVIEW, SWITCH, SEND }

    private val executor = ContextCompat.getMainExecutor(context)
    private var provider: ProcessCameraProvider? = null
    private var preview: Preview? = null
    private var capture: VideoCapture<Recorder>? = null
    private var camera: Camera? = null
    private var recording: Recording? = null
    private var after = After.REVIEW
    private var closed = false
    private var sending: Job? = null
    private val files = mutableSetOf<File>()
    private var started by mutableLongStateOf(0L)
    private var progress by mutableLongStateOf(0L)
    private var front = true
    private var torch = false
    var phase by mutableStateOf(TGCameraPhase.CAPTURING)
        private set
    var locked by mutableStateOf(false)
    var slide by mutableStateOf(Offset.Zero)
    var ready by mutableStateOf(false)
        private set
    var canSwitch by mutableStateOf(false)
        private set
    var flash by mutableStateOf(false)
        private set
    var screenLight by mutableStateOf(false)
        private set
    var muted by mutableStateOf(false)
    var clips by mutableStateOf(emptyList<TGVideoClip>())
        private set
    var start by mutableLongStateOf(0L)
        private set
    var end by mutableLongStateOf(0L)
        private set

    val clipsMs by derivedStateOf { clips.durationMs() }
    val currentMs: Long
        get() = if (phase == TGCameraPhase.REVIEW || phase == TGCameraPhase.SENDING) end - start
        else minOf(VIDEO_NOTE_MAX_MS, clipsMs + if (started == 0L) progress
            else maxOf(progress, SystemClock.elapsedRealtime() - started))

    fun matches(talk: TGConversationState) = talk.peer == origin.peer && talk.account == origin.account &&
        talk.threadRoot == origin.threadRoot && talk.topic?.id == origin.topic?.id && talk.canWrite &&
        store.state.value.account == origin.account

    private fun temporary(): File = File.createTempFile("round-", ".mp4", context.cacheDir).also { files.add(it) }

    fun open(owner: LifecycleOwner, view: PreviewView) {
        if (closed || phase != TGCameraPhase.CAPTURING || recording != null) return
        val future = ProcessCameraProvider.getInstance(context)
        future.addListener({
            if (!closed && phase == TGCameraPhase.CAPTURING && recording == null) {
                try {
                    bind(future.get(), owner, view)
                } catch (_: Exception) {
                    problem()
                }
            }
        }, executor)
    }

    @SuppressLint("MissingPermission") // Both runtime permissions checked by TGVideoButton just before opening.
    private fun bind(service: ProcessCameraProvider, owner: LifecycleOwner, view: PreviewView) {
        val hasFront = service.hasCamera(CameraSelector.DEFAULT_FRONT_CAMERA)
        val hasBack = service.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA)
        canSwitch = hasFront && hasBack
        front = hasFront && (front || !hasBack)
        provider = service
        val finder = Preview.Builder().build().apply { setSurfaceProvider(view.surfaceProvider) }
        val recorder = Recorder.Builder()
            .setQualitySelector(QualitySelector.from(Quality.SD, FallbackStrategy.higherQualityOrLowerThan(Quality.SD)))
            .build()
        val video = VideoCapture.withOutput(recorder)
        val lens = if (front) CameraSelector.DEFAULT_FRONT_CAMERA else CameraSelector.DEFAULT_BACK_CAMERA
        preview = finder
        capture = video
        camera = service.bindToLifecycle(owner, lens, finder, video)
        torch = camera?.cameraInfo?.hasFlashUnit() == true
        val file = temporary()
        val remaining = VIDEO_NOTE_MAX_MS - clipsMs
        val options = FileOutputOptions.Builder(file).setDurationLimitMillis(remaining).build()
        recording = recorder.prepareRecording(context, options).withAudioEnabled().start(executor) { event ->
            if (closed) {
                if (event is VideoRecordEvent.Finalize) file.delete()
                return@start
            }
            progress = (event.recordingStats.recordedDurationNanos / 1_000_000L).coerceIn(0L, remaining)
            if (event is VideoRecordEvent.Start) {
                started = SystemClock.elapsedRealtime()
                ready = true
            }
            if (event is VideoRecordEvent.Finalize) {
                val duration = progress
                releaseCamera()
                val limit = event.error == VideoRecordEvent.Finalize.ERROR_DURATION_LIMIT_REACHED
                if ((event.hasError() && !limit) || duration <= 0L) {
                    file.delete()
                    problem()
                    return@start
                }
                clips = clips + TGVideoClip(file, front, 0, duration)
                start = 0
                end = clipsMs
                when {
                    after == After.SEND -> send()
                    after == After.SWITCH && end + VIDEO_NOTE_MIN_MS < VIDEO_NOTE_MAX_MS -> {
                        front = !front
                        after = After.REVIEW
                        phase = TGCameraPhase.CAPTURING
                    }
                    else -> review()
                }
            }
        }
    }

    fun light() {
        flash = !flash
        if (torch) camera?.cameraControl?.enableTorch(flash) else screenLight = flash
    }

    private fun releaseCamera() {
        if (torch) camera?.cameraControl?.enableTorch(false)
        torch = false
        screenLight = false
        flash = false
        ready = false
        canSwitch = false
        started = 0
        progress = 0
        recording = null
        provider?.unbind(*listOfNotNull(preview, capture).toTypedArray())
        camera = null
        preview = null
        capture = null
        provider = null
    }

    private fun problem(error: Exception? = null) {
        releaseCamera()
        store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
        store.play(TGHaptic.ERROR)
        if (clips.isEmpty()) cancel() else review()
    }

    private fun review() {
        phase = TGCameraPhase.REVIEW
        after = After.REVIEW
        locked = true
    }

    private fun stop(action: After) {
        if (phase == TGCameraPhase.FINISHING) {
            after = action
            return
        }
        if (phase != TGCameraPhase.CAPTURING) return
        if (recording == null) {
            // Finger lifted before the camera opened. Never send an empty clip or leave the camera open.
            if (clips.isEmpty()) cancel() else review()
            return
        }
        after = action
        phase = TGCameraPhase.FINISHING
        recording?.stop()
    }

    fun switchLens() { if (canSwitch && ready) stop(After.SWITCH) }
    fun pause() = stop(After.REVIEW)
    fun releaseFinger() { if (!locked && !closed) stop(After.SEND) }

    fun trim(first: Long, last: Long) {
        val duration = clipsMs
        val minimum = minOf(VIDEO_NOTE_MIN_MS, duration)
        start = first.coerceIn(0, duration - minimum)
        end = last.coerceIn(start + minimum, duration)
    }

    fun resume() {
        if (phase != TGCameraPhase.REVIEW || currentMs + VIDEO_NOTE_MIN_MS > VIDEO_NOTE_MAX_MS) return
        clips = clips.trimmed(start, end)
        start = 0L
        end = clipsMs
        after = After.REVIEW
        phase = TGCameraPhase.CAPTURING
    }

    fun send() {
        if (closed || phase == TGCameraPhase.SENDING) return
        if (recording != null || phase == TGCameraPhase.CAPTURING) {
            stop(After.SEND)
            return
        }
        val selected = clips.trimmed(start, end)
        if (selected.durationMs() < VIDEO_NOTE_MIN_MS) {
            store.showToast(store.t("Hold to record"))
            review()
            return
        }
        phase = TGCameraPhase.SENDING
        sending = scope.launch {
            var staged: String? = null
            try {
                val encoded = temporary()
                val milliseconds = selected.durationMs()
                exportVideoNote(context, selected, muted, encoded)
                val file = limitTrackEnds(encoded, temporary(), milliseconds)
                // 5.1: another chat or account by now: the note is dropped. It returned with «Enviando...» on screen
                // for good, and Back does nothing while sending.
                if (closed) return@launch
                if (!matches(store.conversation.state.value)) { this@TGVideoCapture.cancel(); return@launch }
                staged = (store.client.upload(file, "video.mp4") as? JSONObject)?.optJSONObject("result")
                    ?.optString("key")?.takeIf { it.isNotBlank() } ?: throw IllegalStateException()
                if (closed) return@launch
                if (!matches(store.conversation.state.value)) { this@TGVideoCapture.cancel(); return@launch }
                store.client.api.sendVideoNote(peer = origin.peer, key = staged, duration = milliseconds / 1000.0,
                    replyTo = origin.replyTo ?: JSONObject.NULL, account = origin.account,
                    threadRoot = origin.threadRoot ?: Unset, topicId = origin.topic?.id ?: Unset)
                staged = null // The outbox now owns the file.
                if (matches(store.conversation.state.value) && origin.replyTo != null &&
                    store.conversation.state.value.replyTo == origin.replyTo) store.conversation.reply(null)
                store.play(TGHaptic.SUCCESS)
                close()
                finished()
            } catch (error: CancellationException) {
                // 5.1: called off with the screen that started it, not by [cancel]: nothing is left waiting on it.
                if (!closed) {
                    close()
                    finished()
                }
                throw error
            } catch (error: Exception) {
                if (!closed) problem(error)
            } finally {
                staged?.let { key -> store.launch { runCatching { store.client.api.discardFiles(JSONArray(listOf(key))) } } }
            }
        }
    }

    private fun close() {
        closed = true
        recording?.stop()
        releaseCamera()
        files.forEach { it.delete() }
        files.clear()
    }

    fun cancel() {
        if (closed) return
        sending?.cancel()
        close()
        finished()
    }
}
