package org.tgas.nativeui

import android.annotation.SuppressLint
import android.content.Context
import android.view.TextureView
import androidx.camera.core.*
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.video.*
import androidx.camera.video.VideoCapture
import androidx.camera.view.PreviewView
import androidx.compose.runtime.*
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import java.io.File

/** An instance is owned by a single camera screen. Stale callbacks delete their private output. */
internal class TGStoryCamera(
    private val context: Context,
    private val received: (List<File>, Long) -> Unit,
    private val unavailable: (Boolean) -> Unit,
) {
    private val executor = ContextCompat.getMainExecutor(context)
    private var service: ProcessCameraProvider? = null
    private var cameras = emptyList<Camera>()
    private var useCases = emptyList<UseCase>()
    private var picture = emptyList<ImageCapture>()
    private var clip: VideoCapture<Recorder>? = null
    private var active: Recording? = null
    private var compositor: TGStoryDualVideo? = null
    private var mainSelfie = false
    private var closed = false
    private var concurrent = false
    var switchable by mutableStateOf(false)
        private set
    var dual by mutableStateOf(false)
        private set
    var ready by mutableStateOf(false)
        private set
    var hasFlash by mutableStateOf(false)
        private set
    var recording by mutableStateOf(false)
        private set
    var elapsed by mutableLongStateOf(0L)
        private set
    var flash by mutableStateOf(false)
        private set

    fun bind(owner: LifecycleOwner, main: PreviewView, inset: PreviewView?, video: Boolean, selfie: Boolean, combined: Boolean,
             movie: TextureView?, layout: TGStoryInset) {
        val future = ProcessCameraProvider.getInstance(context)
        future.addListener({
            if (closed) return@addListener
            try {
                val manager = future.get()
                service = manager
                val front = CameraSelector.DEFAULT_FRONT_CAMERA
                val back = CameraSelector.DEFAULT_BACK_CAMERA
                val frontPresent = manager.hasCamera(front)
                val backPresent = manager.hasCamera(back)
                switchable = frontPresent && backPresent
                val first = if (frontPresent && (selfie || !backPresent)) front else back
                val pair = if (switchable) runCatching {
                    manager.availableConcurrentCameraInfos.firstOrNull { infos ->
                        infos.any { it.lensFacing == CameraSelector.LENS_FACING_FRONT } &&
                            infos.any { it.lensFacing == CameraSelector.LENS_FACING_BACK }
                    }
                }.getOrNull() else null
                dual = pair != null
                fun group(view: PreviewView): UseCaseGroup {
                    val finder = Preview.Builder().build().apply { setSurfaceProvider(view.surfaceProvider) }
                    val group = UseCaseGroup.Builder().addUseCase(finder)
                    useCases += finder
                    if (video) {
                        val recorder = Recorder.Builder().setQualitySelector(QualitySelector.from(Quality.HD,
                            FallbackStrategy.higherQualityOrLowerThan(Quality.HD))).build()
                        val capture = VideoCapture.withOutput(recorder)
                        clip = capture
                        useCases += capture
                        group.addUseCase(capture)
                    } else {
                        val still = ImageCapture.Builder().setCaptureMode(ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY).build()
                        picture += still
                        useCases += still
                        group.addUseCase(still)
                    }
                    return group.build()
                }
                if (combined) {
                    requireNotNull(pair)
                    val selected = if (first === front) CameraSelector.LENS_FACING_FRONT else CameraSelector.LENS_FACING_BACK
                    mainSelfie = selected == CameraSelector.LENS_FACING_FRONT
                    val mixer = movie?.let {
                        TGStoryDualVideo(context, it, mainSelfie, layout,
                            onReady = { ready = true }, elapsed = { elapsed = it },
                            saved = { file, duration ->
                                ready = true
                                recording = false
                                received(listOf(file), duration)
                            },
                            failed = { release(); unavailable(true) })
                    }
                    compositor = mixer
                    // Retain CameraX's fixed composition for devices missing recordable EGL surfaces.
                    val shared = if (video && mixer == null) group(main) else null
                    val configs = listOf(main, inset).mapIndexed { index, view ->
                        val selector = pair.first { (it.lensFacing == selected) == (index == 0) }.cameraSelector
                        if (mixer != null) {
                            val finder = mixer.stream(index)
                            useCases += finder
                            ConcurrentCamera.SingleCameraConfig(selector, UseCaseGroup.Builder().addUseCase(finder).build(), owner)
                        } else if (shared == null) ConcurrentCamera.SingleCameraConfig(selector, group(requireNotNull(view)), owner)
                        else {
                            val layout = CompositionSettings.Builder().apply {
                                if (index == 1) setScale(.31f, .31f).setOffset(.6f, -.62f)
                            }.build()
                            ConcurrentCamera.SingleCameraConfig(selector, shared, layout, owner)
                        }
                    }
                    cameras = manager.bindToLifecycle(configs).cameras
                    concurrent = true
                } else cameras = listOf(manager.bindToLifecycle(owner, first, group(main)))
                hasFlash = cameras.firstOrNull()?.cameraInfo?.hasFlashUnit() == true
                ready = compositor == null
            } catch (_: Exception) {
                release()
                unavailable(combined)
            }
        }, executor)
    }

    fun move(layout: TGStoryInset) { compositor?.inset = layout }

    fun toggleFlash() {
        if (!ready || !hasFlash) return
        flash = !flash
        if (clip == null && compositor == null) picture.firstOrNull()?.flashMode =
            if (flash) ImageCapture.FLASH_MODE_ON else ImageCapture.FLASH_MODE_OFF
        else cameras.firstOrNull()?.cameraControl?.enableTorch(flash)
    }

    fun snap() {
        if (!ready || picture.isEmpty()) return
        ready = false
        val files = mutableListOf<File>()
        var failed = false
        var waiting = picture.size
        fun arrived(ok: Boolean) {
            if (!ok) failed = true
            if (--waiting != 0) return
            if (closed || failed) {
                files.forEach { it.delete() }
                if (!closed) { ready = true; unavailable(concurrent) }
            } else {
                ready = true
                received(files, 0)
            }
        }
        picture.forEachIndexed { index, capture ->
            try {
                val file = context.storyTemp("jpg")
                files.add(file)
                val options = ImageCapture.OutputFileOptions.Builder(file)
                if (picture.size > 1) options.setMetadata(ImageCapture.Metadata().apply {
                    isReversedHorizontal = mainSelfie == (index == 0)
                })
                capture.takePicture(options.build(), executor,
                    object : ImageCapture.OnImageSavedCallback {
                        override fun onImageSaved(output: ImageCapture.OutputFileResults) = arrived(true)
                        override fun onError(error: ImageCaptureException) = arrived(false)
                    })
            } catch (_: Exception) { arrived(false) }
        }
    }

    @SuppressLint("MissingPermission") // The camera button checks RECORD_AUDIO immediately before capture.
    fun start() {
        if (closed || recording || !ready) return
        compositor?.let {
            recording = true
            elapsed = 0
            it.start()
            return
        }
        if (clip == null) return
        var temp: File? = null
        try {
            val file = context.storyTemp("mp4")
            temp = file
            val out = FileOutputOptions.Builder(file).build()
            recording = true
            active = requireNotNull(clip).output.prepareRecording(context, out).withAudioEnabled().start(executor) { event ->
                elapsed = event.recordingStats.recordedDurationNanos / 1_000_000L
                if (event is VideoRecordEvent.Finalize) {
                    active = null
                    recording = false
                    ready = !closed
                    if (closed || event.hasError() || elapsed <= 0L) {
                        file.delete()
                        if (!closed) unavailable(concurrent)
                    } else received(listOf(file), elapsed)
                }
            }
        } catch (_: Exception) {
            temp?.delete()
            recording = false
            unavailable(concurrent)
        }
    }

    fun finish() {
        if (!ready || !recording) return
        ready = false
        compositor?.finish() ?: active?.stop()
    }

    fun release() {
        if (closed) return
        closed = true
        ready = false
        runCatching { active?.stop() }
        active = null
        runCatching {
            // CameraX only accepts unbindAll in concurrent mode. Do not disturb any other use case.
            if (concurrent && useCases.all { service?.isBound(it) == true }) service?.unbindAll()
            else if (useCases.isNotEmpty()) service?.unbind(*useCases.toTypedArray())
        }
        compositor?.close()
        compositor = null
        service = null
    }
}
