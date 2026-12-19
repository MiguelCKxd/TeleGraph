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
import androidx.compose.foundation.layout.Row
import androidx.compose.ui.Alignment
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
    // 5.1: Locale.ROOT, so the digits are always 0-9 whatever the phone's language (the hex is saved and parsed).
    String.format(java.util.Locale.ROOT, "#%06x", android.graphics.Color.HSVToColor(floatArrayOf(hue, saturation, brightness)) and 0xffffff)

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
internal fun TGColourSpectrum(value: String, fallback: Color, modern: Boolean, label: String, brightnessLabel: String? = null,
                              clearLabel: String? = null, onValid: (Boolean) -> Unit = {}, onChange: (String) -> Unit) {
    val theme = LocalTGTheme.current
    // The theme editor uses hue/saturation in the square, with brightness on its own rail.
    val editing = brightnessLabel != null
    val changed by rememberUpdatedState(onChange)
    val valid by rememberUpdatedState(onValid)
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
        valid(true)
        changed(hex)
    }
    val shown = tgHsvHex(hue, saturation, brightness)
    val shape = RoundedCornerShape(if (modern) 12.dp else theme.buttonRadius.dp)
    val square = { offset: Offset, size: IntSize ->
        val x = (offset.x / size.width.coerceAtLeast(1)).coerceIn(0f, 1f)
        val y = 1f - (offset.y / size.height.coerceAtLeast(1)).coerceIn(0f, 1f)
        if (editing) { hue = x * 360f; saturation = y }
        else { saturation = x; brightness = y }
        send()
    }
    val bar = { offset: Offset, size: IntSize ->
        val position = (offset.x / size.width.coerceAtLeast(1)).coerceIn(0f, 1f)
        if (editing) brightness = position else hue = position * 360f
        send()
    }
    val spectrum = remember { Brush.horizontalGradient((0..6).map { Color.hsv((it * 60f) % 360f, 1f, 1f) }) }
    val field: @Composable () -> Unit = {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) {
                TGComposeField("#rrggbb", typed, { text ->
                    typed = if (editing) "#" + text.removePrefix("#").take(6) else text.take(7)
                    val hsv = tgHexHsv(typed)
                    valid(hsv != null)
                    if (hsv != null) {
                        hue = hsv[0]; saturation = hsv[1]; brightness = hsv[2]
                        sent = typed.trim().lowercase()
                        changed(sent)
                    }
                }, modern, capitalize = false)
            }
            if (clearLabel != null) TGSymbolButton("×", clearLabel, { typed = ""; valid(false) })
        }
    }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        if (editing) field()
        Box(Modifier.fillMaxWidth().height(if (editing) 128.dp else 180.dp).clip(shape)
            .background(if (editing) spectrum else Brush.horizontalGradient(listOf(Color.White, Color.hsv(hue % 360f, 1f, 1f))))
            .background(Brush.verticalGradient(listOf(Color.Transparent, if (editing) Color.White else Color.Black)))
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
                val at = if (editing) Offset(hue / 360f * size.width, (1f - saturation) * size.height)
                    else Offset(saturation * size.width, (1f - brightness) * size.height)
                drawCircle(Color.Black, radius = 11.dp.toPx(), center = at, style = Stroke(4.dp.toPx()))
                drawCircle(Color.White, radius = 11.dp.toPx(), center = at, style = Stroke(2.dp.toPx()))
            }
            .semantics { contentDescription = label; stateDescription = shown })
        Box(Modifier.fillMaxWidth().height(28.dp).clip(shape)
            .background(if (editing) Brush.horizontalGradient(listOf(Color.Black, Color.hsv(hue % 360f, saturation, 1f))) else spectrum)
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
                val x = (if (editing) brightness else hue / 360f) * size.width
                drawLine(Color.Black, Offset(x, 0f), Offset(x, size.height), strokeWidth = 5.dp.toPx())
                drawLine(Color.White, Offset(x, 0f), Offset(x, size.height), strokeWidth = 3.dp.toPx())
            }
            // TalkBack moves the rail with its volume keys or swipes (the field takes any colour typed).
            .semantics {
                contentDescription = brightnessLabel ?: label
                stateDescription = shown
                progressBarRangeInfo = if (editing) ProgressBarRangeInfo(brightness, 0f..1f, steps = 99)
                    else ProgressBarRangeInfo(hue, 0f..360f, steps = 35)
                setProgress { target ->
                    if (editing) brightness = target.coerceIn(0f, 1f) else hue = target.coerceIn(0f, 360f)
                    send()
                    true
                }
            })
        if (!editing) field()
    }
}
