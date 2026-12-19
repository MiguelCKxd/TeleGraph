package org.tgas.nativeui

import android.os.SystemClock
import androidx.activity.compose.PredictiveBackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.animate
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.util.VelocityTracker1D
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.unit.LayoutDirection
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlin.math.abs

/** Each pane owns its drag. Opening another layer or cancelling a previous gesture cannot move it. */
@Stable
internal open class TGLayerMotion {
    private val shift = Animatable(1f)
    var closing by mutableStateOf(false)
    var back by mutableFloatStateOf(0f)
    var returning: Job? = null
    // 5.1: the width the layer was last drawn at (px), so a back swipe moves it as far as the finger moved; and the
    // speed (fractions of that width per second) the finger let go at, which the closing spring starts from.
    var width = 0f
    var releaseVelocity = 0f

    // Only the drawing phase reads every frame. Input and TalkBack change at the endpoints.
    val gone get() = maxOf(shift.value, back).coerceIn(0f, 1f)
    val covered by derivedStateOf { gone == 0f }
    val leaving by derivedStateOf { closing || back > 0f }

    @Composable
    fun Animate(onGone: () -> Unit) {
        val theme = LocalTGTheme.current
        LaunchedEffect(closing) {
            if (closing) {
                returning?.cancel()
                shift.snapTo(gone)
                // 5.1: a flung screen kept flying instead of stopping dead and starting again at the spring's pace.
                val velocity = releaseVelocity
                releaseVelocity = 0f
                shift.animateTo(1f, theme.spring(), initialVelocity = velocity)
                onGone()
            } else shift.animateTo(0f, theme.spring())
        }
    }
}

@Composable
internal fun TGBackGesture(layers: List<TGLayerMotion>) {
    val scope = rememberCoroutineScope()
    val theme = LocalTGTheme.current
    val density = LocalDensity.current.density
    val window = LocalWindowInfo.current
    val current = layers.lastOrNull { !it.closing }
    PredictiveBackHandler(enabled = current != null) { progress ->
        val layer = current ?: return@PredictiveBackHandler
        layer.returning?.cancel()
        // 5.1: the system's progress is eased and lags behind the finger, and letting go dropped the speed: the
        // screen now moves exactly as far as the finger (from either edge, and mirrored in RTL by the layer's own
        // drawing), and the spring that finishes or undoes the swipe starts at the speed the finger had.
        val tracker = VelocityTracker1D(isDataDifferential = false)
        var startX = Float.NaN
        var startProgress = 0f
        var lastAt = 0L
        fun width() = layer.width.takeIf { it > 0f } ?: window.containerSize.width.toFloat()
        try {
            progress.collect { event ->
                if (startX.isNaN()) {
                    startX = event.touchX
                    startProgress = event.progress
                }
                val moved = abs(event.touchX - startX)
                val wide = width()
                layer.back = if (wide > 0f && (moved > 0f || event.progress == 0f)) {
                    (startProgress + moved / wide).coerceIn(0f, 1f)
                } else event.progress  // no finger position (a keyboard or an old system): the system's progress
                lastAt = SystemClock.uptimeMillis()
                tracker.addDataPoint(lastAt, layer.back)
            }
            layer.releaseVelocity = if (lastAt == 0L) 0f else tracker.calculateVelocity().coerceAtLeast(0f)
            layer.closing = true
        } catch (error: CancellationException) {
            if (!layer.closing) {
                val velocity = if (lastAt == 0L) 0f else tracker.calculateVelocity()
                // 5.1: a quick flick towards closing (over ~1000 dp/s, just as the finger lifted) closes the screen
                // even when it travelled little, as in Telegram; anything else goes back with the finger's speed.
                val flung = SystemClock.uptimeMillis() - lastAt < 120 && velocity * width() / density > 1000f
                if (flung) {
                    layer.releaseVelocity = velocity
                    layer.closing = true
                } else layer.returning = scope.launch {
                    animate(layer.back, 0f, initialVelocity = velocity.coerceAtMost(0f), animationSpec = theme.spring()) { value, _ ->
                        layer.back = value
                    }
                }
            }
            throw error
        }
    }
}

/** 5.1: the horizontal shift of a layer that is [gone] of the way out, towards the end edge (the left one in RTL). */
internal fun tgLayerShift(width: Float, gone: Float, rtl: Boolean) = width * gone * (if (rtl) -1f else 1f)

@Composable
internal fun TGPaneBase(top: TGLayerMotion?, slide: Float, base: @Composable () -> Unit) {
    // 5.1: in RTL screens come in from the left, so the one underneath slides away to the right.
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    Box(Modifier.fillMaxSize().graphicsLayer {
        translationX = -tgLayerShift(size.width, slide * (1f - (top?.gone ?: 1f)), rtl)
    }.tgCovered(top?.covered == true)) { base() }
    if (top != null) Box(Modifier.fillMaxSize().drawBehind {
        drawRect(Color.Black, alpha = 0.45f * (1f - top.gone))
    })
}

/** Stop taps on a departing screen, including while a predictive back gesture is in progress. */
@Composable
internal fun TGLeavingShield(layer: TGLayerMotion) {
    if (layer.leaving) {
        Box(Modifier.fillMaxSize().pointerInput(Unit) {
            awaitPointerEventScope { while (true) awaitPointerEvent().changes.forEach { it.consume() } }
        })
    }
}
