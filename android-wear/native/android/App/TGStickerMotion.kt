package org.tgas.nativeui

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.Base64
import android.util.LruCache
import android.webkit.WebView
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.LocalWindowInfo
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit
import org.json.JSONObject
import kotlin.coroutines.resume

private class StickerLoop(val frames: List<ImageBitmap>, val duration: Long) {
    val cost = frames.sumOf { it.width * it.height * 4 }.coerceAtLeast(256 * 1024)
}

// All bookkeeping and WebView calls run on the main dispatcher. Only one local
// page per app, with no JS interface or access to files. Nothing is sent to a CDN.
private object StickerMotion {
    // 5.0.1: loops now hold 24 frames a second (up to 72), the cost of smooth playback.
    private val cache = object : LruCache<String, StickerLoop>(72 * 1024 * 1024) {
        override fun sizeOf(key: String, value: StickerLoop) = value.cost
    }
    private val still = LruCache<String, Boolean>(800)
    private val gates = mutableMapOf<String, Mutex>()
    private val slots = Semaphore(3)
    private var page: WebView? = null
    private var location: String? = null
    private var serial = 0L

    @SuppressLint("SetJavaScriptEnabled")
    private fun decoder(context: Context, origin: String): WebView {
        val existing = page
        if (existing != null && location == origin) return existing
        existing?.destroy()
        location = origin
        return WebView(context.applicationContext).apply {
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            settings.javaScriptEnabled = true
            loadUrl(origin + "/sticker_frames.html")
            page = this
        }
    }

    private suspend fun WebView.evaluate(script: String): String? =
        suspendCancellableCoroutine { continuation ->
            evaluateJavascript(script) { result ->
                if (continuation.isActive) continuation.resume(result?.takeUnless { it == "null" })
            }
        }

    private suspend fun render(context: Context, url: String, size: Int): String? {
        val origin = url.substringBefore("/sticker?")
        if (!origin.matches(Regex("http://127[.]0[.]0[.]1:[0-9]+"))) return null
        val view = decoder(context, origin)
        val key = ++serial
        try {
            return withTimeoutOrNull(25_000) {
                val start = "window.startSticker && startSticker(" + key + "," + JSONObject.quote(url) + "," + size + ")"
                while (view.evaluate(start) != "true") delay(50)
                var answer: String? = null
                while (answer == null) {
                    delay(50)
                    answer = view.evaluate("window.takeSticker && takeSticker(" + key + ")")
                }
                answer.removeSurrounding("\"")
            }
        } finally {
            if (page === view) view.evaluateJavascript("window.takeSticker && takeSticker(" + key + ",true)", null)
        }
    }

    private fun decode(raw: String, size: Int): StickerLoop? {
        val parts = raw.split(',', limit = 3)
        if (parts.size != 3) return null
        val count = parts[0].toIntOrNull()?.takeIf { it in 2..72 } ?: return null
        val duration = parts[1].toLongOrNull()?.takeIf { it in 1..10000 } ?: return null
        val bytes = Base64.decode(parts[2], Base64.DEFAULT)
        val sheet = BitmapFactory.decodeByteArray(bytes, 0, bytes.size) ?: return null
        if (sheet.width != 6 * size || sheet.height != (count + 5) / 6 * size) return null
        val frames = List(count) {
            Bitmap.createBitmap(sheet, it % 6 * size, it / 6 * size, size, size).asImageBitmap()
        }
        sheet.recycle()
        return StickerLoop(frames, duration)
    }

    suspend fun load(context: Context, url: String, size: Int): StickerLoop? {
        val key = "$url@$size"
        cache.get(key)?.let { return it }
        if (still.get(url) == true) return null
        delay(100) // skip rows passing through during fast scrolling
        val gate = gates.getOrPut(key) { Mutex() }
        return gate.withLock {
            try {
                slots.withPermit {
                    cache.get(key)?.let { return@withPermit it }
                    if (still.get(url) == true) return@withPermit null
                    val raw = render(context, url, size) ?: return@withPermit null
                    if (raw == "still") still.put(url, true)
                    withContext(Dispatchers.Default) { decode(raw, size) }?.also { cache.put(key, it) }
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                null // The still thumbnail remains usable even on devices without WebView or VP9.
            } finally {
                if (gates[key] === gate) gates.remove(key)
            }
        }
    }
}

@Composable
internal fun stickerFrame(store: TGStore, url: String, size: Int = 64): State<ImageBitmap?> {
    val view = LocalView.current
    val enabled by remember(store) {
        store.state.map { it.animatedEmoji && !it.locked }.distinctUntilChanged()
    }.collectAsState(store.state.value.let { it.animatedEmoji && !it.locked })
    val window = LocalWindowInfo.current
    val play = enabled && !LocalTGTheme.current.reduceMotion
    return key(url, play, size) {
        produceState<ImageBitmap?>(null) {
            if (!play) return@produceState
            // Keep the frame while another window has focus. No timers or decode work while hidden.
            snapshotFlow { window.isWindowFocused }.collectLatest { focused ->
                if (!focused) return@collectLatest
                val loop = StickerMotion.load(view.context, url, size) ?: return@collectLatest
                while (isActive) {
                    val time = android.os.SystemClock.uptimeMillis() % loop.duration
                    value = loop.frames[(time * loop.frames.size / loop.duration).toInt()]
                    delay((loop.duration / loop.frames.size).coerceAtLeast(32))
                }
            }
        }
    }
}

@Composable
internal fun standardFrame(store: TGStore, emoji: String, size: Int = 64, client: TGClient = store.client): State<ImageBitmap?> {
    val owner = client.windowAccount ?: store.state.value.account
    val url = remember(client, LocalTGResourceKey.current, owner, emoji) {
        (owner?.let(client::forAccount) ?: client).resource("/sticker", mapOf("emoji" to emoji))
    }
    return stickerFrame(store, url, size)
}

/** Photo exports need a real frame even when Telegram only supplies an outline. */
internal suspend fun stickerFirstFrame(context: Context, url: String): ImageBitmap? =
    StickerMotion.load(context, url, 128)?.frames?.firstOrNull()
