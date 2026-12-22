package org.tgas.nativeui

import android.os.Looper
import android.view.Choreographer
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.Dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import kotlin.math.sin

/**
 * One demand-driven clock for the window. Only draw passes (including Compose's text
 * shader) sample this state. Offscreen gradients naturally stop requesting frames.
 */
@Stable
class TGGradientClock internal constructor() : Choreographer.FrameCallback {
    private val phase = mutableFloatStateOf(0f)
    private var running = false
    private var posted = false
    private var origin = 0L

    internal fun sample(): Float {
        if (running && !posted && Looper.myLooper() == Looper.getMainLooper()) {
            posted = true
            Choreographer.getInstance().postFrameCallbackDelayed(this, 24)
        }
        return phase.floatValue
    }

    override fun doFrame(frameTimeNanos: Long) {
        posted = false
        if (!running) return
        if (origin == 0L) origin = frameTimeNanos
        // Smooth reversal. Mirrored ends never leave empty space or a jump at a boundary.
        val elapsed = (frameTimeNanos - origin) % 8_000_000_000L
        phase.floatValue = (.38 * sin(elapsed * (Math.PI / 4_000_000_000.0))).toFloat()
    }

    private fun setRunning(enabled: Boolean) {
        if (running == enabled) return
        running = enabled
        if (posted) Choreographer.getInstance().removeFrameCallback(this)
        posted = false
        origin = 0L
        // Invalidate only live shader observations when motion is enabled again.
        phase.floatValue = if (enabled) .000001f else 0f
    }

    @Composable
    internal fun Bind(disabled: Boolean) {
        val life = LocalView.current.findViewTreeLifecycleOwner()?.lifecycle
        DisposableEffect(this, life, disabled) {
            fun refresh() { setRunning(!disabled && life?.currentState?.isAtLeast(Lifecycle.State.RESUMED) == true) }
            val observer = LifecycleEventObserver { _, _ -> refresh() }
            life?.addObserver(observer)
            refresh()
            onDispose { life?.removeObserver(observer); setRunning(false) }
        }
    }
}

/** Text paints obtain the current shader from createShader. Drawing primitives also
 * cache a shader by size, so share a single frame brush across their equal stops. */
private class TGMovingGradient(val colors: List<Color>, val clock: TGGradientClock) : ShaderBrush() {
    private var previous = Float.NaN
    private var cached: Brush? = null

    override fun createShader(size: Size): Shader {
        val f = clock.sample()
        return LinearGradientShader(Offset(size.width * f, size.height * f),
            Offset(size.width * (1f + f), size.height * (1f + f)), colors, tileMode = TileMode.Mirror)
    }

    fun frame(): Brush {
        val f = clock.sample()
        cached?.let { if (previous == f) return it }
        previous = f
        return object : ShaderBrush() {
            override fun createShader(size: Size): Shader = this@TGMovingGradient.createShader(size)
        }.also { cached = it }
    }
}

internal fun tgGradient(colors: List<Color>, clock: TGGradientClock?) =
    if (clock == null) Brush.linearGradient(colors) else TGMovingGradient(colors, clock)

internal fun Brush.tgFrame(): Brush = if (this is TGMovingGradient) frame() else this

internal fun Modifier.tgBrush(brush: Brush, alpha: Float = 1f): Modifier =
    if (brush is TGMovingGradient) drawBehind { drawRect(brush.frame(), alpha = alpha) }
    else background(brush, alpha = alpha)

internal fun Modifier.tgBorder(width: Dp, brush: Brush, shape: Shape): Modifier {
    if (brush !is TGMovingGradient) return border(width, brush, shape)
    return drawWithContent {
        drawContent()
        val stroke = width.toPx().coerceIn(0f, size.minDimension / 2f)
        if (stroke <= 0f) return@drawWithContent
        val outline = shape.createOutline(Size(size.width - stroke, size.height - stroke), layoutDirection, this)
        translate(stroke/2, stroke/2) { drawOutline(outline, brush.frame(), style = Stroke(stroke)) }
    }
}
