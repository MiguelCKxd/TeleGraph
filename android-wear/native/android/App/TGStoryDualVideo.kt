package org.tgas.nativeui

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.SurfaceTexture
import android.media.MediaRecorder
import android.opengl.EGL14.*
import android.opengl.EGLConfig
import android.opengl.EGLExt
import android.opengl.EGLSurface
import android.opengl.GLES20
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.util.Size
import android.view.Surface
import android.view.TextureView
import androidx.camera.core.AspectRatio
import androidx.camera.core.Preview
import androidx.camera.core.SurfaceRequest
import androidx.camera.core.resolutionselector.AspectRatioStrategy
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import java.io.File
import java.util.concurrent.Executor

/** CameraX composition in 1.5 has a fixed rectangular inset. In dual mode request
 * one preview per sensor and draw both into the viewfinder and a single H.264
 * encoder. Driver failures return to CameraX's built-in dual composition. */
internal class TGStoryDualVideo(
    private val context: Context,
    private val view: TextureView,
    private val selfie: Boolean,
    initial: TGStoryInset,
    private val onReady: () -> Unit,
    private val elapsed: (Long) -> Unit,
    private val saved: (File, Long) -> Unit,
    private val failed: () -> Unit,
) : TextureView.SurfaceTextureListener {
    @Volatile private var closed = false
    @Volatile var inset = initial
    private val main = Handler(Looper.getMainLooper())
    private val thread = HandlerThread("TeleGraph-Dual").apply { start() }
    private val worker = Handler(thread.looper)
    private val executor = Executor { task -> if (closed || !worker.post(task)) task.run() }
    // Apart from close/inset, all the mutable state below belongs to this one
    // worker. A request result can arrive after shutdown and only frees buffers.
    private var aborted = false
    private var ready = false
    private var display = EGL_NO_DISPLAY
    private lateinit var config: EGLConfig
    private var eglContext = EGL_NO_CONTEXT
    private var idle = EGL_NO_SURFACE
    private var preview = EGL_NO_SURFACE
    private var encoder = EGL_NO_SURFACE
    private var renderer: TGStoryDualGL? = null
    private var recorder: MediaRecorder? = null
    private var recordingSurface: Surface? = null
    private var recordingFile: File? = null
    private var started = 0L
    private var reported = 0L
    private var width = 0
    private var height = 0

    private class Input(var frame: TGStoryFrame) {
        var oriented = false
        var filled = false
    }
    private val inputs = arrayOfNulls<Input>(2)

    init {
        view.surfaceTextureListener = this
        view.surfaceTexture?.let { onSurfaceTextureAvailable(it, view.width, view.height) }
        worker.postDelayed({ if (!ready) abort() }, 8000)
    }

    private fun abort() {
        if (closed || aborted) return
        aborted = true
        discardRecorder()
        main.post { if (!closed) failed() }
    }

    private inline fun attempt(block: () -> Unit) {
        if (!closed && !aborted) try { block() } catch (_: Exception) { abort() }
    }

    fun stream(index: Int): Preview {
        val selector = ResolutionSelector.Builder()
            .setAspectRatioStrategy(AspectRatioStrategy(AspectRatio.RATIO_16_9, AspectRatioStrategy.FALLBACK_RULE_AUTO))
            .setResolutionStrategy(ResolutionStrategy(if (index == 0) Size(1280, 720) else Size(640, 360),
                ResolutionStrategy.FALLBACK_RULE_CLOSEST_LOWER_THEN_HIGHER)).build()
        return Preview.Builder().setResolutionSelector(selector).build().also { use ->
            use.setSurfaceProvider(executor) { request ->
                if (closed || aborted) request.willNotProvideSurface()
                else try { supply(request, index) }
                catch (_: Exception) { request.willNotProvideSurface(); abort() }
            }
        }
    }

    private fun supply(request: SurfaceRequest, index: Int) {
        ensureContext()
        current(idle)
        val texture = TGStoryDualGL.texture()
        val producer = SurfaceTexture(texture)
        val size = request.resolution
        producer.setDefaultBufferSize(size.width, size.height)
        val input = Input(TGStoryFrame(texture, size.width, size.height, 0,
            if (index == 0) selfie else !selfie, FloatArray(16)))
        inputs[index] = input
        request.setTransformationInfoListener(executor) { info ->
            if (!closed && inputs[index] === input) {
                input.frame = input.frame.copy(rotation = info.rotationDegrees)
                input.oriented = true
            }
        }
        producer.setOnFrameAvailableListener({ textureView ->
            if (inputs[index] === input) attempt {
                textureView.updateTexImage()
                textureView.getTransformMatrix(input.frame.matrix)
                input.filled = true
                if (index == 0 || !ready) render()
            }
        }, worker)
        val surface = Surface(producer)
        request.provideSurface(surface, executor) {
            producer.setOnFrameAvailableListener(null)
            surface.release()
            producer.release()
            if (!closed) {
                if (inputs[index] === input) inputs[index] = null
                GLES20.glDeleteTextures(1, intArrayOf(texture), 0)
            }
        }
    }

    private fun current(output: EGLSurface) {
        check(eglMakeCurrent(display, output, output, eglContext))
    }

    private fun ensureContext() {
        if (renderer != null) return
        display = eglGetDisplay(EGL_DEFAULT_DISPLAY)
        check(display != EGL_NO_DISPLAY && eglInitialize(display, null, 0, null, 0))
        val attributes = intArrayOf(EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8,
            EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_SURFACE_TYPE, EGL_WINDOW_BIT or EGL_PBUFFER_BIT,
            0x3142, 1, EGL_NONE) // EGL_RECORDABLE_ANDROID
        val candidates = arrayOfNulls<EGLConfig>(1)
        check(eglChooseConfig(display, attributes, 0, candidates, 0, 1, IntArray(1), 0))
        config = requireNotNull(candidates[0])
        eglContext = eglCreateContext(display, config, EGL_NO_CONTEXT,
            intArrayOf(EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE), 0)
        check(eglContext != EGL_NO_CONTEXT)
        idle = eglCreatePbufferSurface(display, config, intArrayOf(EGL_WIDTH, 1, EGL_HEIGHT, 1, EGL_NONE), 0)
        check(idle != EGL_NO_SURFACE)
        current(idle)
        renderer = TGStoryDualGL()
    }

    private fun output(target: Any): EGLSurface =
        eglCreateWindowSurface(display, config, target, intArrayOf(EGL_NONE), 0).also { check(it != EGL_NO_SURFACE) }

    private fun render() {
        val first = inputs[0]?.takeIf { it.oriented && it.filled } ?: return
        val second = inputs[1]?.takeIf { it.oriented && it.filled } ?: return
        val gl = renderer ?: return
        val layout = inset
        if (preview != EGL_NO_SURFACE && width > 0 && height > 0) {
            current(preview)
            gl.draw(width, height, first.frame, second.frame, layout)
            check(eglSwapBuffers(display, preview))
            if (!ready) {
                ready = true
                main.post { if (!closed) onReady() }
            }
        }
        if (encoder != EGL_NO_SURFACE) {
            current(encoder)
            val now = System.nanoTime()
            gl.draw(720, 1280, first.frame, second.frame, layout)
            check(EGLExt.eglPresentationTimeANDROID(display, encoder, now))
            check(eglSwapBuffers(display, encoder))
            val ms = (now - started) / 1_000_000L
            if (ms - reported >= 200) {
                reported = ms
                main.post { if (!closed) elapsed(ms) }
            }
        }
    }

    @Suppress("DEPRECATION")
    @SuppressLint("MissingPermission") // The existing camera button checks RECORD_AUDIO.
    fun start() {
        worker.post { attempt {
            check(ready && recorder == null)
            val file = context.storyTemp("mp4")
            recordingFile = file
            val movie = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(context) else MediaRecorder()
            recorder = movie
            movie.setOnErrorListener { _, _, _ -> if (recorder === movie) abort() }
            movie.setAudioSource(MediaRecorder.AudioSource.MIC)
            movie.setVideoSource(MediaRecorder.VideoSource.SURFACE)
            movie.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
            movie.setVideoSize(720, 1280)
            movie.setVideoFrameRate(30)
            movie.setVideoEncodingBitRate(4_200_000)
            movie.setVideoEncoder(MediaRecorder.VideoEncoder.H264)
            movie.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            movie.setAudioSamplingRate(44_100)
            movie.setAudioEncodingBitRate(96_000)
            movie.setOutputFile(file.absolutePath)
            movie.prepare()
            val surface = movie.surface
            recordingSurface = surface
            encoder = output(surface)
            if (!closed) {
                movie.start()
                started = System.nanoTime()
                reported = 0L
            }
        } }
    }

    fun finish() {
        worker.post { attempt {
            // Android rejects stop before the encoder has had time to deliver
            // any data. Defer a very short second tap without blocking the GL queue.
            val remaining = 300L - (System.nanoTime() - started) / 1_000_000L
            if (remaining > 0) {
                worker.postDelayed({ if (!closed) finish() }, remaining)
                return@attempt
            }
            val file = requireNotNull(recordingFile)
            requireNotNull(recorder).stop()
            recordingFile = null
            discardRecorder()
            try {
                val duration = tgStoryVideoDuration(file)
                main.post { if (closed) file.delete() else saved(file, duration) }
            } catch (e: Exception) { file.delete(); throw e }
        } }
    }

    private fun discardRecorder() {
        if (encoder != EGL_NO_SURFACE) {
            eglMakeCurrent(display, idle, idle, eglContext)
            eglDestroySurface(display, encoder)
            encoder = EGL_NO_SURFACE
        }
        recordingSurface?.release()
        recordingSurface = null
        runCatching { recorder?.release() }
        recorder = null
        recordingFile?.delete()
        recordingFile = null
    }

    override fun onSurfaceTextureAvailable(surface: SurfaceTexture, w: Int, h: Int) {
        worker.post { attempt {
            ensureContext()
            width = w
            height = h
            preview = output(surface)
        } }
    }

    override fun onSurfaceTextureSizeChanged(surface: SurfaceTexture, w: Int, h: Int) {
        worker.post { width = w; height = h }
    }

    override fun onSurfaceTextureDestroyed(surface: SurfaceTexture): Boolean {
        if (closed) return true
        worker.post {
            if (preview != EGL_NO_SURFACE) {
                eglMakeCurrent(display, idle, idle, eglContext)
                eglDestroySurface(display, preview)
                preview = EGL_NO_SURFACE
            }
            surface.release()
        }
        return false
    }

    override fun onSurfaceTextureUpdated(surface: SurfaceTexture) = Unit

    fun close() {
        if (closed) return
        closed = true
        view.surfaceTextureListener = null
        worker.post {
            discardRecorder()
            if (display != EGL_NO_DISPLAY) {
                renderer?.close()
                eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT)
                if (preview != EGL_NO_SURFACE) eglDestroySurface(display, preview)
                if (idle != EGL_NO_SURFACE) eglDestroySurface(display, idle)
                if (eglContext != EGL_NO_CONTEXT) eglDestroyContext(display, eglContext)
                eglReleaseThread()
                eglTerminate(display)
            }
            thread.quitSafely()
        }
    }
}
