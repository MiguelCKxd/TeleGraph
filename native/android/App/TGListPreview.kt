package org.tgas.nativeui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import org.json.JSONObject

/** Use the message's UTF-16 offsets before adding a sender or draft prefix. No interactive links in a row. */
internal fun TGListExcerpt.styled(ink: Color, accent: Color): AnnotatedString = buildAnnotatedString {
    append(text)
    for (span in formats) {
        val style = when (span.style) {
            "link", "date" -> SpanStyle(color = accent, textDecoration = TextDecoration.Underline)
            "quote", "collapsed_quote" -> SpanStyle(fontStyle = FontStyle.Italic, color = accent)
            "pre" -> tgSpan(listOf("code"), ink)
            else -> tgSpan(listOf(span.style), ink)
        }
        addStyle(style, span.start, span.end)
    }
}

private fun tgPreviewSymbol(kind: String): String = when (kind) {
    "video", "round", "animation", "gif" -> "▶"
    "voice", "audio", "music" -> "♫"
    "sticker" -> "☺"
    "document", "file" -> "▤"
    "photo", "image" -> "▧"
    else -> ""
}

/** Reserve a fixed spot. Scrolling past a row does not start a download or reflow the text. */
@Composable
internal fun TGListThumbnail(store: TGStore, chat: TGChat, side: Dp) {
    if (chat.previewMedia.isEmpty()) return
    val symbol = tgPreviewSymbol(chat.previewMedia)
    val owner by store.rememberShell { if (it.inlineMedia && !it.locked) it.account else null }
    val fetch = owner != null && chat.previewThumb && chat.previewId > 0 && !chat.protected && chat.kind != "secret"
        && chat.previewFormats.none { it.style == "spoiler" }
    if (!fetch && symbol.isEmpty()) return
    val theme = LocalTGTheme.current
    val image = if (fetch) key(owner, chat.id, chat.previewId, chat.previewRevision, LocalTGResourceKey.current) {
        val url = remember { store.client.forAccount(requireNotNull(owner)).resource("/media",
            mapOf("peer" to chat.id.toString(), "id" to chat.previewId.toString(), "thumb" to "1", "v" to chat.previewRevision)) }
        val bitmap by produceState<ImageBitmap?>(listThumbnailCache.get(url), url) {
            if (value == null) {
                delay(110)
                if (store.state.value.let { it.account == owner && !it.locked && it.inlineMedia }) {
                    val photo = listThumbnailCache.get(url) ?: fetchImage(url, maxSide = 96, fit = true)
                    if (photo != null && store.state.value.let { it.account == owner && !it.locked && it.inlineMedia }) {
                        listThumbnailCache.put(url, photo)
                        value = photo
                    }
                }
            }
        }
        bitmap
    } else null
    Box(Modifier.padding(end = 4.dp).size(side).clip(RoundedCornerShape(4.dp)),
        contentAlignment = Alignment.Center) {
        if (image != null) Image(image, null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
        else Text(symbol, style = theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush), maxLines = 1)
    }
}

/** Read-only snapshot. Never opens a conversation, plays media or commits read receipts. */
@Composable
internal fun TGListMenuPreview(store: TGStore, chat: TGChat, modern: Boolean, fallback: @Composable () -> Unit) {
    if (chat.kind == "secret" || chat.protected || chat.id == 0L) return
    val account by store.rememberShell { if (it.locked || it.stage != TGStage.READY) null else it.account }
    val owner = account ?: return
    val revision by store.rememberShell { it.revision }
    val rows = key(owner, revision, chat.id) {
        val loaded by produceState<List<TGChat>>(emptyList()) {
            fun current() = store.state.value.let { !it.locked && it.account == owner && it.revision == revision && it.stage == TGStage.READY }
            delay(85)
            if (!current()) return@produceState
            try {
                val data = store.client.forAccount(owner).callOnce("telegram_panel",
                    mapOf("account" to owner, "page" to "chat_preview", "peer" to chat.id, "args" to JSONObject())) as? JSONObject
                if (current() && data != null) {
                    val previews = withContext(Dispatchers.Default) { chat.peekRows(data) }
                    if (current()) value = previews
                }
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                // The latest entry in the local list is still available offline.
            }
        }
        loaded
    }
    val short = LocalConfiguration.current.screenHeightDp < 480
    if (rows.isEmpty() && chat.previewFormats.isEmpty() && chat.previewMedia.isBlank()) {
        TGChatThemeProvider(store, chat.id) { fallback() }
        return
    }
    val visible = if (rows.isEmpty()) listOf(chat) else rows.takeLast(if (short) 1 else 3)
    val theme = LocalTGTheme.current
    TGChatThemeProvider(store, chat.id) {
        val incoming = LocalTGIncoming.current
        val shape = RoundedCornerShape(if (modern) 16.dp else 2.dp)
        Box(Modifier.fillMaxWidth().padding(vertical = 6.dp).clip(shape).background(theme.panel.copy(alpha = 1f))) {
            if (incoming != null) Box(Modifier.matchParentSize().tgBackground(theme)) {
                TGChatBackdropView(store, chat.id, preview = true)
            }
            TGListPreviewRows(store, visible, theme, modern, short)
        }
    }
}

@Composable
private fun TGListPreviewRows(store: TGStore, visible: List<TGChat>, theme: TGTheme, modern: Boolean, short: Boolean) {
    val palette = LocalTGTheme.current
    val incoming = LocalTGIncoming.current
    Column(Modifier.fillMaxWidth().padding(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        for ((index, row) in visible.withIndex()) {
            val filled = row.out && theme.bubbles
            val adapted = !row.out && (incoming != null || LocalTGOpaqueIncoming.current)
            val ink = palette.bubbleInk(row.out) ?: if (filled && modern) theme.background else palette.text
            val metadata = palette.metadataInk(row.out) ?: ink.copy(alpha = 0.72f)
            val color = when {
                !theme.bubbles -> Color.Transparent
                filled -> palette.bubbleOut ?: if (modern) palette.strong else palette.selected
                palette.bubbleIn != null -> palette.bubbleIn
                else -> theme.text.copy(alpha = 0.06f)
            }
            val excerpt = remember(row) { row.excerpt() }
            val group = if (!palette.tails) TGBubbleGroup.Alone else TGBubbleGroup.of(
                index > 0 && tgPreviewJoin(visible[index - 1], row),
                index < visible.lastIndex && tgPreviewJoin(row, visible[index + 1]))
            val shape = palette.chatShape(row.out, modern, group, bare = row.previewMedia in listOf("round", "sticker"),
                regularRadius = if (modern) 15 else theme.bubbleRadius)
            Row(Modifier.align(if (row.out) Alignment.End else Alignment.Start).widthIn(max = 330.dp)
                .clip(shape).tgChatBubble(palette, row.out, color).tgTailInset(shape)
                .padding(horizontal = 10.dp, vertical = 7.dp), verticalAlignment = Alignment.CenterVertically) {
                TGListThumbnail(store, row, 32.dp)
                val label = buildAnnotatedString {
                    row.previewAuthor?.let { append("$it: ") }
                    append(excerpt.styled(ink, if (filled || adapted) ink else theme.controlStrong))
                }
                TGInlineLabel(store, label, excerpt.emoji, style = theme.style(TGTextStyle.SUBHEADLINE, color = ink, brush = palette.messageBrush(row.out))
                    .copy(textAlign = palette.presentation.messageAlign.text),
                    modifier = Modifier.weight(1f, fill = false), maxLines = if (short) 1 else 2, overflow = TextOverflow.Ellipsis)
                Spacer(Modifier.width(6.dp))
                Text(TGChatTime.clock(row.date), style = theme.style(TGTextStyle.CAPTION2, color = metadata, brush = palette.metadataBrush(row.out)))
            }
        }
    }
}
