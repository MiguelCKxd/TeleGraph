package org.tgas.nativeui

import kotlin.math.*

/** Coordinates on the square canvas are fractions of its side. A mask uses the original
 * photo's centre and longest side instead, so moving the photo also moves every correction. */
internal data class StickerPoint(val x: Float, val y: Float) {
    fun rotated(degrees: Float, scale: Float): StickerPoint {
        val angle = degrees * (PI / 180).toFloat()
        val c = cos(angle) * scale
        val s = sin(angle) * scale
        return StickerPoint(x * c - y * s, x * s + y * c)
    }
}

internal data class StickerPose(
    val x: Float = .5f, val y: Float = .5f, val scale: Float = .9f, val angle: Float = 0f
) {
    fun source(point: StickerPoint) = StickerPoint(point.x - x, point.y - y).rotated(-angle, 1f / scale)

    /** Pan, twist and zoom around the fingers, including when a zoom reaches its limit. */
    fun move(focus: StickerPoint, dx: Float, dy: Float, zoom: Float, rotation: Float): StickerPose {
        val size = (scale * zoom).coerceIn(.08f, 8f)
        val offset = StickerPoint(x - focus.x, y - focus.y).rotated(rotation, size / scale)
        return StickerPose((focus.x + dx + offset.x).coerceIn(-size / 2f, 1f + size / 2f),
            (focus.y + dy + offset.y).coerceIn(-size / 2f, 1f + size / 2f), size, (angle + rotation) % 360f)
    }
}

internal data class StickerBrush(val restore: Boolean, val width: Float, val points: List<StickerPoint>)
internal data class StickerMask(
    val cut: Boolean = false, val strokes: List<StickerBrush> = emptyList(), val outline: Boolean = false
)
internal enum class StickerMode { MOVE, ERASE, RESTORE }

/** Inline replacements are keyed by document, not by their fallback. Two copies of the
 * same standard emoji can have different artwork. Selection and IME positions are UTF-16. */
internal data class PhotoWords(val content: String = "", val spans: List<TGDraftEmoji> = emptyList()) {
    /** The caret disambiguates edits between identical fallback strings. For replacements by
     * an IME outside the selected range, fall back to comparing the unchanged prefix and suffix. */
    fun edit(next: String, from: Int, to: Int, caret: Int): PhotoWords {
        val delta = next.length - content.length
        val start = min(from, caret)
        val end = caret - delta
        if (start in 0..caret && caret <= next.length && end in max(start, to)..content.length &&
            content.regionMatches(0, next, 0, start) && content.regionMatches(end, next, caret, content.length - end)) {
            return insert(start, end, next.substring(start, caret), null)
        }
        return PhotoWords(next, TGDraftEmoji.follow(spans, content, next))
    }

    fun insert(from: Int, to: Int, alt: String, id: String?): PhotoWords {
        require(from in 0..to && to <= content.length)
        val next = content.replaceRange(from, to, alt)
        val change = alt.length - (to - from)
        val remaining = spans.mapNotNull {
            when {
                it.at + it.alt.length <= from -> it
                it.at >= to -> it.copy(at = it.at + change)
                else -> null
            }
        }
        val added = if (id == null) remaining else remaining + TGDraftEmoji(id, alt, from)
        return PhotoWords(next, added.sortedBy { it.at })
    }
}

private fun stickerBase(point: Int) = point in 0x1f000..0x1faff || point in 0x2600..0x27ff ||
    when (point) { 0xa9, 0xae, 0x3030, 0x303d, 0x3297, 0x3299 -> true; else -> false }

internal fun String.isSingleEmoji(): Boolean {
    if (isEmpty() || length > 24 || (!stickerBase(codePointAt(0)) && last() != '\u20e3')) return false
    val iterator = java.text.BreakIterator.getCharacterInstance(java.util.Locale.ROOT)
    iterator.setText(this)
    return iterator.next() == length
}

/** Match the server's emoji ranges without splitting skin tones, keycaps, flags or ZWJ groups. */
internal fun stickerEmoji(input: String): String {
    val iterator = java.text.BreakIterator.getCharacterInstance(java.util.Locale.ROOT)
    iterator.setText(input)
    var start = iterator.first()
    val result = StringBuilder()
    var count = 0
    var points = 0
    while (count < 5) {
        val end = iterator.next()
        if (end == java.text.BreakIterator.DONE) break
        val first = input.codePointAt(start)
        val length = input.codePointCount(start, end)
        if (stickerBase(first) || input[end - 1] == '\u20e3') {
            if (points + length > 64) break
            result.append(input, start, end)
            count++
            points += length
        }
        start = end
    }
    return result.toString()
}
