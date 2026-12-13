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
