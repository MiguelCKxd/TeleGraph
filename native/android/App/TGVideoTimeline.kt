package org.tgas.nativeui

import java.io.File
import kotlin.math.PI
import kotlin.math.atan2

internal const val VIDEO_NOTE_MAX_MS = 60_000L
internal const val VIDEO_NOTE_MIN_MS = 300L
internal const val VIDEO_NOTE_SIDE = 384

/** An interval in the original file. Changing cameras or resuming never recompresses earlier takes. */
internal data class TGVideoClip(val file: File, val mirror: Boolean, val from: Long, val until: Long) {
    init { require(0 <= from && from < until) }
    val length: Long get() = until - from
}

internal fun List<TGVideoClip>.durationMs() = sumOf { it.length }

/** Match the trim bar's concatenated time to a *clipped* player item, which starts at zero. */
internal fun List<TGVideoClip>.previewFrame(at: Long): Pair<Int, Long> {
    var ms = at.coerceAtLeast(0)
    forEachIndexed { index, clip ->
        if (ms < clip.length || index == lastIndex) return index to minOf(ms, clip.length - 1)
        ms -= clip.length
    }
    error("No video to preview")
}

/** Freeze the initial cut for a gesture. An interior drag moves both handles together. */
internal class TGVideoTrimDrag(
    private val start: Long, private val end: Long, private val duration: Long,
    positionDp: Float, widthDp: Float,
) {
    private val left = positionDp - widthDp * start / duration
    private val right = widthDp * end / duration - positionDp
    private val range = left > 14 && right > 14 && end - start < duration
    val trailing = !range && left >= right

    fun moved(delta: Long): LongRange {
        val minimum = minOf(VIDEO_NOTE_MIN_MS, duration)
        if (range) {
            val shift = delta.coerceIn(-start, duration - end)
            return (start + shift)..(end + shift)
        }
        return if (trailing) start..(end + delta).coerceIn(start + minimum, duration)
            else (start + delta).coerceIn(0L, end - minimum)..end
    }
}

/** The handles are offsets on the concatenated timeline, the result offsets in each original file. */
internal fun List<TGVideoClip>.trimmed(start: Long, end: Long): List<TGVideoClip> {
    var position = 0L
    val limit = minOf(end, start + VIDEO_NOTE_MAX_MS)
    return mapNotNull { clip ->
        val low = maxOf(0, start - position)
        val high = minOf(clip.length, limit - position)
        position += clip.length
        if (high <= low) null else clip.copy(from = clip.from + low, until = clip.from + high)
    }
}

internal fun videoClock(ms: Long, precise: Boolean = true): String {
    val t = ms.coerceAtLeast(0)
    val value = "${t / 60_000}:" + (t / 1000 % 60).toString().padStart(2, '0')
    return if (precise) value + "," + (t / 10 % 100).toString().padStart(2, '0') else value
}

/** Twelve o'clock is zero. Dragging clockwise goes forward. */
internal fun videoAngle(x: Float, y: Float): Float = ((atan2(x.toDouble(), -y.toDouble()) / (2 * PI) + 1) % 1).toFloat()

internal enum class TGVideoDrag { HOLD, LOCK, CANCEL }
internal fun videoDrag(dxDp: Float, dyDp: Float): TGVideoDrag = when {
    dxDp <= -76f && dxDp < dyDp -> TGVideoDrag.CANCEL
    dyDp <= -68f -> TGVideoDrag.LOCK
    else -> TGVideoDrag.HOLD
}

/** Only emit a change when the audible note crosses the edge. The row can disappear
 * without a last position callback (a page was replaced, for example). */
internal class TGVideoVisibility(private val changed: (Boolean) -> Unit) {
    private var owner: Any? = null
    private var visible = true
    private var top = 0f
    private var bottom = 0f
    private var height = 0f
    private var start = Float.NEGATIVE_INFINITY
    private var end = Float.POSITIVE_INFINITY

    fun viewport(start: Float, end: Float) {
        this.start = start
        this.end = end
        if (owner != null) update()
    }

    fun place(token: Any, top: Float, bottom: Float, height: Float) {
        owner = token
        this.top = top
        this.bottom = bottom
        this.height = height
        update()
    }

    fun leave(token: Any) {
        if (owner != null && owner !== token) return
        owner = null
        report(false)
    }

    private fun update() {
        val overlap = minOf(end, bottom) - maxOf(start, top)
        report(height > 0 && overlap >= height * 0.2f)
    }

    private fun report(value: Boolean) {
        if (value == visible) return
        visible = value
        changed(value)
    }
}
