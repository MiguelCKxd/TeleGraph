package org.tgas.nativeui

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
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch

/** Each pane owns its drag. Opening another layer or cancelling a previous gesture cannot move it. */
@Stable
internal open class TGLayerMotion {
    private val shift = Animatable(1f)
    var closing by mutableStateOf(false)
    var back by mutableFloatStateOf(0f)
    var returning: Job? = null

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
                shift.animateTo(1f, theme.spring())
                onGone()
            } else shift.animateTo(0f, theme.spring())
        }
    }
}

@Composable
internal fun TGBackGesture(layers: List<TGLayerMotion>) {
    val scope = rememberCoroutineScope()
    val theme = LocalTGTheme.current
    val current = layers.lastOrNull { !it.closing }
    PredictiveBackHandler(enabled = current != null) { progress ->
        val layer = current ?: return@PredictiveBackHandler
        layer.returning?.cancel()
        try {
            progress.collect { layer.back = it.progress }
            layer.closing = true
        } catch (error: CancellationException) {
            if (!layer.closing) layer.returning = scope.launch {
                animate(layer.back, 0f, animationSpec = theme.spring()) { value, _ -> layer.back = value }
            }
            throw error
        }
    }
}

@Composable
internal fun TGPaneBase(top: TGLayerMotion?, slide: Float, base: @Composable () -> Unit) {
    Box(Modifier.fillMaxSize().graphicsLayer {
        translationX = -size.width * slide * (1f - (top?.gone ?: 1f))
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
