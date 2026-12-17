// Telegram message accents and profile backgrounds, shared with the Premium preview.
package org.tgas.nativeui

import androidx.compose.runtime.remember
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.produceState
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

// Telegram leaves the seven built-in palettes empty. Match the desktop's light and dark defaults.
private val day = listOf("#c5424b", "#a46019", "#7654b0", "#387e28", "#208688", "#2979ac", "#b04488")
private val night = listOf("#e17076", "#eda86c", "#a695e7", "#7bc862", "#6ec9cb", "#65aadd", "#e98abd")

fun TGPeerStyle.nameColors(dark: Boolean): List<Color> {
    val palette = if (dark && this.dark.isNotEmpty()) this.dark else light
    if (palette.isNotEmpty()) return palette.take(3).map(TGTheme::hex)
    val id = color?.takeIf { it >= 0 } ?: return emptyList()
    return listOf(TGTheme.hex((if (dark) night else day)[id % day.size]))
}

fun TGPeerStyle.nameColor(dark: Boolean): Color? = nameColors(dark).firstOrNull()

fun TGPeerStyle.profileColors(dark: Boolean, fallback: List<Color> = emptyList()): List<Color> {
    val palette = if (dark && profileDark.isNotEmpty()) profileDark else profileLight
    if (palette.isNotEmpty()) return palette.map(TGTheme::hex)
    if (fallback.isNotEmpty()) return fallback
    val id = profileColor?.takeIf { it >= 0 } ?: return emptyList()
    val (top, bottom) = TGChat.PALETTE[id % TGChat.PALETTE.size]
    return listOf(TGTheme.hex(top), TGTheme.hex(bottom))
}

fun TGPeerStyle.Companion.ink(colors: List<Color>): Color =
    if (colors.isNotEmpty() && colors.sumOf { it.luminance().toDouble() } / colors.size > 0.179) Color.Black else Color.White

/** A single solid rail, or a diagonal repeat of the two or three supplied colors. */
@Composable
fun TGPeerStripe(colors: List<Color>, modifier: Modifier = Modifier) {
    Canvas(modifier.width(3.dp).clip(CircleShape)) {
        val count = minOf(3, colors.size)
        if (count == 0 || size.width <= 0) return@Canvas
        drawRect(colors.first())
        if (count == 1) return@Canvas
        val width = size.width
        val step = width * 2.5f
        val stripe = Path()
        var index = 1
        while (index * step < size.height + width) {
            if (index % count != 0) {
                val top = index * step
                stripe.reset()
                stripe.moveTo(0f, top)
                stripe.lineTo(width, top - width)
                stripe.lineTo(width, top - width + step)
                stripe.lineTo(0f, top + step)
                stripe.close()
                drawPath(stripe, colors[index % count])
            }
            index++
        }
    }
}

/** Draw the entire decoration from one account-bound custom emoji. */
@Composable
fun TGPeerPattern(store: TGStore, icon: String?, color: Color, modifier: Modifier = Modifier, profile: Boolean = false) {
    if (icon == null || (icon.toLongOrNull() ?: 0L) <= 0L) return
    // 5.0.1: only the account and the lock; the whole state redrew every reply background on any change.
    val shell by remember(store) { store.state.map { it.account to it.locked }.distinctUntilChanged() }
        .collectAsState(store.state.value.account to store.state.value.locked)
    val account = shell.first ?: return
    if (shell.second) return
    val url = store.client.forAccount(account).resource("/sticker", mapOf("id" to icon))
    val image by key(url) {
        produceState(stickerCache.get(url)) {
            if (value == null) value = fetchImage(url)?.also { stickerCache.put(url, it) }
        }
    }
    val frame by stickerFrame(store, url)
    val stamp = frame ?: image ?: return
    Canvas(modifier) {
        val tint = ColorFilter.tint(color)
        fun draw(x: Float, y: Float, side: Float, alpha: Float) {
            val pixels = side.roundToInt().coerceAtLeast(1)
            drawImage(stamp, dstOffset = IntOffset((x - side / 2).roundToInt(), (y - side / 2).roundToInt()),
                dstSize = IntSize(pixels, pixels), alpha = alpha, colorFilter = tint)
        }
        if (profile) {
            val unit = minOf(size.width / 4f, size.height / 2.4f)
            for (ring in 0..2) {
                val count = 9 + ring * 5
                val radius = unit * (0.68f + ring * 0.42f)
                repeat(count) { i ->
                    val angle = (i * 2 * PI / count + ring * 0.32).toFloat()
                    draw(center.x + cos(angle) * radius, center.y + sin(angle) * radius,
                        unit * (0.18f - ring * 0.025f), 0.23f - ring * 0.065f)
                }
            }
        } else {
            for (column in 0..4) {
                val x = size.width - (13 + column * 23).dp.toPx()
                if (x <= 0f) break
                var y = (if (column % 2 == 0) 11 else 23).dp.toPx()
                while (y < size.height + 5.dp.toPx()) {
                    draw(x, y, 15.dp.toPx(), 0.21f - column * 0.04f)
                    y += 27.dp.toPx()
                }
            }
        }
    }
}
