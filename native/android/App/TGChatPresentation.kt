package org.tgas.nativeui

import android.icu.lang.UCharacter
import android.icu.lang.UProperty
import android.icu.text.BreakIterator
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import org.json.JSONObject

@Composable
internal fun tgPhotoGeometry(store: TGStore, message: TGMessage): TGPhotoGeometry? {
    if (!message.visual || message.kind == "sticker" || message.round || message.kind == "round") return null
    val enabled by remember(store) { store.state.map { it.inlineMedia }.distinctUntilChanged() }
        .collectAsState(store.state.value.inlineMedia)
    if (!enabled) return null
    val screen = LocalConfiguration.current
    val regular = screen.smallestScreenWidthDp >= 600
    val room = (screen.screenWidthDp * .88f).toInt() - 4
    return if (message.visualAlbum) TGPhotoGeometry(minOf(room.coerceAtLeast(1), if (regular) 440 else 300), 0, false)
    else TGPhotoGeometry.measure(message.width, message.height, room, regular, message.kind == "video")
}

@Composable
internal fun BoxScope.TGPhotoClock(store: TGStore, message: TGMessage) {
    val theme = LocalTGTheme.current
    val ink = theme.metadataInk(message.out) ?: Color.White
    val time = message.displayTime()
    val words = listOfNotNull(store.t("editado").takeIf { message.edited }, time).joinToString(" ")
    Text(words + if (!message.out) "" else if (message.read) "  ✓✓" else "  ✓",
        style = theme.style(TGTextStyle.CAPTION2, color = ink, brush = theme.metadataBrush(message.out)),
        modifier = Modifier.align(Alignment.BottomEnd).padding(6.dp)
            .background(Color.Black.copy(alpha = .56f), RoundedCornerShape(12.dp))
            .padding(horizontal = 6.dp, vertical = 2.dp).clearAndSetSemantics { contentDescription = words })
}

internal data class TGEmojiGlyph(val alt: String, val id: String? = null)
internal data class TGEmojiDisplay(val rows: List<List<TGEmojiGlyph>>, val size: Int) {
    val single: String? get() = rows.singleOrNull()?.singleOrNull()?.alt
}

/** Use Android ICU grapheme boundaries, including ZWJ and modifiers. An isolated digit is text,
 * even though Unicode marks it as an emoji base because it can participate in a keycap. */
internal fun TGMessage.largeEmoji(): TGEmojiDisplay? {
    if (kind != null || service || formats.isNotEmpty() || poll != null || body.isBlank()) return null
    val text = body
    if (emoji.isEmpty() && text.firstOrNull { !it.isWhitespace() }?.isLetter() == true) return null
    val custom = emoji.associateBy { it.at }
    val clusters = BreakIterator.getCharacterInstance(java.util.Locale.ROOT).apply { setText(text) }
    val lines = mutableListOf<MutableList<TGEmojiGlyph>>(mutableListOf())
    var i = 0
    var count = 0
    while (i < text.length) {
        val embedded = custom[i]
        val end = if (embedded != null && embedded.alt.isNotEmpty() && text.startsWith(embedded.alt, i))
            i + embedded.alt.length else clusters.following(i)
        if (end <= i || end > text.length) return null
        val part = text.substring(i, end)
        val code = text.codePointAt(i)
        when {
            part.contains('\n') -> lines.add(mutableListOf())
            part.isBlank() -> Unit
            embedded == null && (!UCharacter.hasBinaryProperty(code, UProperty.EMOJI) ||
                code < 128 && !part.contains('\u20e3') || part.contains('\ufe0e')) -> return null
            else -> {
                lines.last().add(TGEmojiGlyph(part, embedded?.id))
                count++
            }
        }
        i = end
    }
    if (count == 0) return null
    return TGEmojiDisplay(lines, tgLargeEmojiSize(lines.size, lines.maxOf { it.size }))
}

@Composable
internal fun TGLargeEmoji(store: TGStore, display: TGEmojiDisplay, message: TGMessage) {
    val theme = LocalTGTheme.current
    val density = LocalDensity.current
    BoxWithConstraints(Modifier.clearAndSetSemantics { contentDescription = message.body }) {
        val max = display.rows.maxOf { it.size }.coerceAtLeast(1)
        // Long emoji-only posts use the normal text renderer so their lines can wrap.
        if (display.size.dp * max > maxWidth || display.rows.size > 10) {
            val font = with(density) { display.size.dp.toSp() }
            TGInlineLabel(store, message.body, message.emoji, style = theme.messageBody(theme.messageInk(message.out) ?: theme.text, message.out)
                .copy(fontSize = font, lineHeight = font * 1.18f))
        } else {
            val side = display.size.dp
            val font = with(density) { (side * .89f).toSp() }
            val style = theme.messageBody(theme.messageInk(message.out) ?: theme.text, message.out).copy(fontSize = font, lineHeight = font)
            Column(horizontalAlignment = if (message.out) Alignment.End else Alignment.Start) {
                for (line in display.rows) Row(Modifier.height(side)) {
                    for (glyph in line) Box(Modifier.size(side), contentAlignment = Alignment.Center) {
                        if (glyph.id != null) TGStickerImage(store, glyph.id, glyph.alt, side)
                        else if (display.single != null) {
                            val frame = standardFrame(store, glyph.alt, 192)
                            if (rememberHasFrame(frame)) Box(Modifier.matchParentSize().tgStickerFrame(frame))
                            else Text(glyph.alt, style = style)
                        } else Text(glyph.alt, style = style)
                    }
                }
            }
        }
    }
}

internal class TGEffectTrigger(val emoji: String?, val sticker: String?, val peer: Long, val source: Long?) {
    var play by mutableIntStateOf(0)
    fun restart() { play++ }
}

@Composable
internal fun rememberMessageEffect(store: TGStore, peer: Long, message: TGMessage, emoji: TGEmojiDisplay?): TGEffectTrigger? {
    val sticker = message.stickerId.takeIf { message.stickerEffect }
    val single = emoji?.single
    val source = message.id.takeIf { message.effectId.isNotBlank() }
    if (single == null && sticker == null && source == null) return null
    val effect = remember(peer, message.id, single, sticker, source) { TGEffectTrigger(single, sticker, peer, source) }
    LaunchedEffect(effect) {
        if (store.conversation.takeArrival(peer, message.id)) effect.restart()
    }
    return effect
}

/** A one-shot overlay, separate from the looping emoji or sticker. A new tap cancels the last play.
 * The overlay does not intercept gestures or change the measured height of the row. */
@Composable
internal fun BoxScope.TGMessageEffect(store: TGStore, out: Boolean, effect: TGEffectTrigger?) {
    if (effect == null || effect.play == 0 || LocalTGTheme.current.reduceMotion || rememberTGSaving().battery) return
    val focused = LocalWindowInfo.current.isWindowFocused
    val enabled by remember(store) {
        store.state.map { if (!it.locked && it.animatedEmoji) it.account else null }.distinctUntilChanged()
    }.collectAsState(store.state.value.let { if (!it.locked && it.animatedEmoji) it.account else null })
    val owner = enabled ?: return
    val context = LocalView.current.context
    val frame = remember(effect) { mutableStateOf<ImageBitmap?>(null) }
    val play = effect.play
    LaunchedEffect(effect, play, owner, focused) {
        frame.value = null
        if (!focused) { effect.play = 0; return@LaunchedEffect }
        try {
            val client = store.client.forAccount(owner)
            val data = when {
                effect.source != null -> client.callOnce("telegram_panel", mapOf("page" to "effects", "peer" to effect.peer,
                    "account" to owner, "args" to JSONObject().put("message_id", effect.source)))
                effect.sticker != null -> client.api.messageEffect(sticker = effect.sticker)
                else -> client.api.messageEffect(emoji = effect.emoji)
            }
            val key = if (effect.source != null) "animation_id" else "id"
            val id = (data as? JSONObject)?.optString(key)?.toLongOrNull() ?: return@LaunchedEffect
            val url = client.resource("/sticker", mapOf("id" to id.toString()))
            playStickerEffect(context, url) { frame.value = it }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
        } finally {
            if (effect.play == play) {
                frame.value = null
                effect.play = 0
            }
        }
    }
    val alignment = if (out) Alignment.CenterEnd else Alignment.CenterStart
    Box(Modifier.matchParentSize().wrapContentSize(alignment, unbounded = true).size(248.dp).tgStickerFrame(frame))
}
