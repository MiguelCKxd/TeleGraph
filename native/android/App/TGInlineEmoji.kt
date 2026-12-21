package org.tgas.nativeui

import androidx.compose.foundation.text.InlineTextContent
import androidx.compose.foundation.text.appendInlineContent
import androidx.compose.material3.Text
import androidx.compose.ui.text.Placeholder
import androidx.compose.ui.text.PlaceholderVerticalAlign
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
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
    val formats = remember(theme, state.composerFormats) {
        tgFormatTransformation(theme, state.composerFormats, theme.text)
    }
    val plain = remember(formats) { TGComposerArt(formats) }
    if (emoji.isEmpty() || store.state.value.asciiText) return plain
    val images = mutableMapOf<String, ImageBitmap>()
    val motion = mutableMapOf<String, State<ImageBitmap?>>()
    val ids = remember(emoji) { emoji.mapTo(linkedSetOf()) { it.id } }
    val owner = store.state.value.account
    val client = remember(store.client, owner) { owner?.let(store.client::forAccount) ?: store.client }
    for (id in ids) key(id) {
        val url = remember(client, LocalTGResourceKey.current) { client.resource("/sticker", mapOf("id" to id)) }
        motion[id] = stickerFrame(store, url)
        (rememberStickerPicture(url) ?: motion.getValue(id).value)?.let { images[id] = it }
    }
    val spans = remember(emoji, images, field.text) {
        emoji.filter { it.id in images && field.text.startsWith(it.alt, it.at) }
    }
    if (spans.isEmpty()) return plain
    val transform = remember(formats, spans) {
        VisualTransformation { input ->
            val styled = formats.filter(input)
            val words = AnnotatedString.Builder(styled.text)
            for (span in spans) if (input.text.startsWith(span.alt, span.at)) {
                words.addStyle(SpanStyle(color = Color.Transparent), span.at, span.at + span.alt.length)
            }
            TransformedText(words.toAnnotatedString(), styled.offsetMapping)
        }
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
                drawImage(motion[span.id]?.value ?: images.getValue(span.id), dstSize = IntSize(side, side),
                    dstOffset = IntOffset((box.center.x - side / 2f).roundToInt(), (box.center.y - side / 2f).roundToInt()))
            }
        }) { inner() }
    }
}

/** Text, including its original styles, stays selectable and readable by TalkBack. */
@Composable
internal fun TGInlineLabel(
    store: TGStore?, text: String, emoji: List<TGDraftEmoji> = emptyList(), status: TGEmojiStatus? = null,
    style: TextStyle, modifier: Modifier = Modifier, maxLines: Int = Int.MAX_VALUE,
    overflow: TextOverflow = TextOverflow.Clip, account: String? = null, minLines: Int = 1, matchEmojiSize: Boolean = false,
) = TGInlineLabel(store, AnnotatedString(text), emoji, status, style, modifier, maxLines, overflow, account, minLines, matchEmojiSize)

@Composable
internal fun TGInlineLabel(
    store: TGStore?, text: AnnotatedString, emoji: List<TGDraftEmoji> = emptyList(), status: TGEmojiStatus? = null,
    style: TextStyle, modifier: Modifier = Modifier, maxLines: Int = Int.MAX_VALUE,
    overflow: TextOverflow = TextOverflow.Clip, account: String? = null,
    /** 5.1.1: the lines a chat list row reserves, so every row of a list is equally tall. */
    minLines: Int = 1, matchEmojiSize: Boolean = false,
) {
    val least = minLines.coerceIn(1, maxLines)
    if (store == null || (emoji.isEmpty() && status == null) || store.state.value.asciiText) {
        Text(text, style = style, modifier = modifier, maxLines = maxLines, minLines = least, overflow = overflow)
        return
    }
    // 5.1: once per account: forAccount builds a new client, and this label is drawn in every row.
    val client = remember(store.client, account) { account?.let { store.client.forAccount(it) } ?: store.client }
    val badge by produceState(status?.active(), status) {
        value = status?.active()
        status?.until?.let { until ->
            kotlinx.coroutines.delay((until * 1000 - System.currentTimeMillis()).coerceAtLeast(0))
            value = null
        }
    }
    // Folder tags use a much smaller typeface. Their temporary alt glyph and
    // decoded picture should have exactly the same footprint as the 1 em slot.
    val glyphSide = if (matchEmojiSize && style.fontSize.isSp) with(LocalDensity.current) { style.fontSize.toDp() } else 48.dp
    val content = mutableMapOf<String, InlineTextContent>()
    val words = buildAnnotatedString {
        fun glyph(id: String, alt: String, statusIcon: Boolean = false) {
            val slot = if (statusIcon) "status/$id" else id
            content[slot] = InlineTextContent(Placeholder(1.em, 1.em, PlaceholderVerticalAlign.TextCenter)) { fallback ->
                TGStickerImage(store, id, fallback, glyphSide, client = client,
                    tint = if (statusIcon) tgStatusColor(store, client, id) else null)
            }
            appendInlineContent(slot, alt)
        }
        var start = 0
        for (item in emoji) {
            if (item.alt.isEmpty()) continue
            val at = if (item.at >= start && text.text.startsWith(item.alt, item.at)) item.at
                else text.text.indexOf(item.alt, start)
            if (at < 0) continue
            append(text.subSequence(start, at))
            glyph(item.id, item.alt)
            start = at + item.alt.length
        }
        append(text.subSequence(start, text.length))
        badge?.let { append(" "); glyph(it.id, "★", statusIcon = true) }
    }
    Text(words, style = style, inlineContent = content, modifier = modifier, maxLines = maxLines, minLines = least, overflow = overflow)
}
