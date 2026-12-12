// 4.0 phase 3p: the colour picker of «Ajustes» and of «Fondo del chat». Android has no colour picker of its
// own, so this one has the whole spectrum: saturation and brightness in a square, the hue in a bar under it, and
// a colour typed as #rrggbb. iOS opens the system's (UIColorPickerViewController, native/ios/App/TGSettingsViews.swift).
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.setProgress
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp

private val TG_HEX = Regex("#[0-9a-fA-F]{6}")

/** #rrggbb for a hue (0 to 360), a saturation and a brightness (0 to 1). */
internal fun tgHsvHex(hue: Float, saturation: Float, brightness: Float): String =
    String.format("#%06x", android.graphics.Color.HSVToColor(floatArrayOf(hue, saturation, brightness)) and 0xffffff)

/** The hue, saturation and brightness of a colour. */
private fun tgHsv(colour: Int): FloatArray = FloatArray(3).also { android.graphics.Color.colorToHSV(colour, it) }

/** The hue, saturation and brightness of #rrggbb (null: it is not one). */
private fun tgHexHsv(value: String): FloatArray? =
    value.trim().takeIf { TG_HEX.matches(it) }?.let { tgHsv(android.graphics.Color.parseColor(it)) }

/**
 * Any colour. A touch or a drag in the square sets the saturation (across) and the brightness (down), in the
 * bar the hue; the field takes one typed. [onChange] has each colour as #rrggbb while it changes; [value] empty
 * shows [fallback] (the theme's own), and a [value] from outside («Restablecer») moves the marks.
 */
@Composable
internal fun TGColourSpectrum(value: String, fallback: Color, modern: Boolean, label: String, onChange: (String) -> Unit) {
    val theme = LocalTGTheme.current
    val changed by rememberUpdatedState(onChange)
    val start = remember { tgHexHsv(value) ?: tgHsv(fallback.toArgb()) }
    var hue by remember { mutableFloatStateOf(start[0]) }
    var saturation by remember { mutableFloatStateOf(start[1]) }
    var brightness by remember { mutableFloatStateOf(start[2]) }
    var typed by remember { mutableStateOf(value) }
    var sent by remember { mutableStateOf(value) }
    LaunchedEffect(value) {
        if (value == sent) return@LaunchedEffect
        val hsv = tgHexHsv(value) ?: tgHsv(fallback.toArgb())
        hue = hsv[0]; saturation = hsv[1]; brightness = hsv[2]
        typed = value
        sent = value
    }
    val send = {
        val hex = tgHsvHex(hue, saturation, brightness)
        typed = hex
        sent = hex
        changed(hex)
    }
    val shown = tgHsvHex(hue, saturation, brightness)
    val shape = RoundedCornerShape(if (modern) 12.dp else theme.buttonRadius.dp)
    val square = { offset: Offset, size: IntSize ->
        saturation = (offset.x / size.width.coerceAtLeast(1)).coerceIn(0f, 1f)
        brightness = 1f - (offset.y / size.height.coerceAtLeast(1)).coerceIn(0f, 1f)
        send()
    }
    val bar = { offset: Offset, size: IntSize ->
        hue = (offset.x / size.width.coerceAtLeast(1)).coerceIn(0f, 1f) * 360f
        send()
    }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Box(Modifier.fillMaxWidth().height(180.dp).clip(shape)
            .background(Brush.horizontalGradient(listOf(Color.White, Color.hsv(hue.coerceIn(0f, 360f) % 360f, 1f, 1f))))
            .background(Brush.verticalGradient(listOf(Color.Transparent, Color.Black)))
            .border(1.dp, theme.line, shape)
            .pointerInput(Unit) { detectTapGestures { square(it, size) } }
            .pointerInput(Unit) {
                detectDragGestures(onDragStart = { square(it, size) }) { change, _ ->
                    change.consume()
                    square(change.position, size)
                }
            }
            .drawWithContent {
                drawContent()
                val at = Offset(saturation * size.width, (1f - brightness) * size.height)
                drawCircle(Color.Black, radius = 11.dp.toPx(), center = at, style = Stroke(4.dp.toPx()))
                drawCircle(Color.White, radius = 11.dp.toPx(), center = at, style = Stroke(2.dp.toPx()))
            }
            .semantics { contentDescription = label; stateDescription = shown })
        Box(Modifier.fillMaxWidth().height(28.dp).clip(shape)
            .background(Brush.horizontalGradient((0..6).map { Color.hsv((it * 60f) % 360f, 1f, 1f) }))
            .border(1.dp, theme.line, shape)
            .pointerInput(Unit) { detectTapGestures { bar(it, size) } }
            .pointerInput(Unit) {
                detectDragGestures(onDragStart = { bar(it, size) }) { change, _ ->
                    change.consume()
                    bar(change.position, size)
                }
            }
            .drawWithContent {
                drawContent()
                val x = hue / 360f * size.width
                drawLine(Color.Black, Offset(x, 0f), Offset(x, size.height), strokeWidth = 5.dp.toPx())
                drawLine(Color.White, Offset(x, 0f), Offset(x, size.height), strokeWidth = 3.dp.toPx())
            }
            // TalkBack moves the hue with its volume keys or swipes (the field takes any colour typed).
            .semantics {
                contentDescription = label
                stateDescription = shown
                progressBarRangeInfo = ProgressBarRangeInfo(hue, 0f..360f, steps = 35)
                setProgress { target ->
                    hue = target.coerceIn(0f, 360f)
                    send()
                    true
                }
            })
        TGComposeField("#rrggbb", typed, { text ->
            typed = text.take(7)
            tgHexHsv(typed)?.let { hsv ->
                hue = hsv[0]; saturation = hsv[1]; brightness = hsv[2]
                sent = typed.trim().lowercase()
                changed(sent)
            }
        }, modern, capitalize = false)
    }
}
