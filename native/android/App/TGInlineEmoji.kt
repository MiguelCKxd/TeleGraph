package org.tgas.nativeui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.input.TransformedText
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import kotlin.math.roundToInt

/** Keep the field's characters, selection, formatting and IME offsets intact. Only hide a fallback
 * once its image is available. The field and its decoration scroll in the same coordinate system. */
internal class TGComposerArt(
    val transformation: VisualTransformation,
    val lines: Int = 6,
    val layout: (TextLayoutResult) -> Unit = {},
    val content: @Composable (@Composable () -> Unit) -> Unit = { it() },
)

@Composable
internal fun tgComposerArt(store: TGStore, state: TGConversationState, field: TextFieldValue): TGComposerArt {
    val theme = LocalTGTheme.current
    val emoji = state.visibleEmoji(field.text)
    val formats = if (state.editing == null) tgFormatTransformation(theme, state.composerFormats, theme.text)
        else VisualTransformation.None
    if (emoji.isEmpty() || store.state.value.asciiText) return TGComposerArt(formats)
    val images = mutableMapOf<String, ImageBitmap>()
    for (id in emoji.map { it.id }.distinct()) {
        val url = store.client.resource("/sticker", mapOf("id" to id))
        key(url) {
            val image by produceState(stickerCache.get(url), url) {
                if (value == null) value = fetchImage(url)?.also { stickerCache.put(url, it) }
            }
            image?.let { images[id] = it }
        }
    }
    val spans = emoji.filter { it.id in images && field.text.startsWith(it.alt, it.at) }
    if (spans.isEmpty()) return TGComposerArt(formats)
    val transform = VisualTransformation { input ->
        val styled = formats.filter(input)
        val words = AnnotatedString.Builder(styled.text)
        for (span in spans) if (input.text.startsWith(span.alt, span.at)) {
            words.addStyle(SpanStyle(color = Color.Transparent), span.at, span.at + span.alt.length)
        }
        TransformedText(words.toAnnotatedString(), styled.offsetMapping)
    }
    var layout by remember { mutableStateOf<TextLayoutResult?>(null) }
    val scroll = rememberScrollState()
    val height = with(LocalDensity.current) { (theme.style(TGTextStyle.BODY).fontSize * 8f).toDp() }
    LaunchedEffect(layout, field.selection, scroll.viewportSize) {
        val result = layout ?: return@LaunchedEffect
        if (result.layoutInput.text.text != field.text || scroll.viewportSize == 0) return@LaunchedEffect
        val rect = result.getCursorRect(field.selection.end)
        if (rect.top < scroll.value) scroll.scrollTo(rect.top.toInt())
        else if (rect.bottom > scroll.value + scroll.viewportSize) scroll.scrollTo(rect.bottom.roundToInt() - scroll.viewportSize)
    }
    return TGComposerArt(transform, Int.MAX_VALUE, { layout = it }) { inner ->
        Box(Modifier.heightIn(max = height).verticalScroll(scroll).drawWithContent {
            drawContent()
            val result = layout ?: return@drawWithContent
            if (result.layoutInput.text.text != field.text) return@drawWithContent
            for (span in spans) {
                val box = result.getBoundingBox(span.at)
                val side = minOf(box.width, box.height).roundToInt().coerceAtLeast(1)
                drawImage(images.getValue(span.id), dstSize = IntSize(side, side),
                    dstOffset = IntOffset((box.center.x - side / 2f).roundToInt(), (box.center.y - side / 2f).roundToInt()))
            }
        }) { inner() }
    }
}
