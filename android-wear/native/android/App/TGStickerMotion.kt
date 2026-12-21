package org.tgas.nativeui

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.Base64
import android.util.LruCache
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import kotlin.math.roundToInt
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

    init {
        // 5.1: the loops go when the system asks for memory back.
        TGMediaMemory.onTrim { all -> if (all) cache.evictAll() else cache.trimToSize(cache.maxSize() / 2) }
    }
    /** 5.1: compiled once, not for every sticker that starts moving. */
    private val LOCAL_ORIGIN = Regex("http://127[.]0[.]0[.]1:[0-9]+")
    private val gates = mutableMapOf<String, Mutex>()
    private val slots = Semaphore(3)
    private var page: WebView? = null
    private var location: String? = null
    private var serial = 0L

    // 5.1: whether the page loaded. Before, a page that failed to load (or whose renderer died) was polled for 25 s
    // by every sticker, each holding one of the three slots, so no sticker moved again until the app restarted.
    private var loaded: CompletableDeferred<Boolean>? = null
    private var failedAt = 0L

    /** Drops [view] (the page failed or its renderer is gone); renders on it notice and give up. */
    private fun drop(view: WebView) {
        if (page !== view) return
        page = null
        location = null
        loaded = null
        failedAt = android.os.SystemClock.uptimeMillis()
        runCatching { view.destroy() }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun decoder(context: Context, origin: String): WebView? {
        val existing = page
        if (existing != null && location == origin) return existing
        // A page that just failed is not built again at once for every sticker on screen: they stay still a while.
        if (existing == null && android.os.SystemClock.uptimeMillis() - failedAt < 30_000 && failedAt != 0L) return null
        existing?.destroy()
        location = origin
        val signal = CompletableDeferred<Boolean>()
        loaded = signal
        return WebView(context.applicationContext).apply {
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            settings.javaScriptEnabled = true
            webViewClient = object : WebViewClient() {
                override fun onPageFinished(view: WebView, url: String?) { signal.complete(true) }
                override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                    if (request.isForMainFrame) signal.complete(false)
                }
                override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, response: WebResourceResponse) {
                    if (request.isForMainFrame) signal.complete(false)
                }
                override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                    signal.complete(false)
                    drop(view)
                    return true
                }
            }
            loadUrl(origin + "/sticker_frames.html")
            page = this
        }
    }

    /** 5.1: null when the page does not answer within 2 s (a destroyed page never calls back). */
    private suspend fun WebView.evaluate(script: String): String? = withTimeoutOrNull(2_000) {
        suspendCancellableCoroutine { continuation ->
            evaluateJavascript(script) { result ->
                if (continuation.isActive) continuation.resume(result?.takeUnless { it == "null" })
            }
        }
    }

    private suspend fun render(context: Context, url: String, size: Int): String? {
        val origin = url.substringBefore("/sticker?")
        if (!origin.matches(LOCAL_ORIGIN)) return null
        val view = decoder(context, origin) ?: return null
        val signal = loaded
        // The first page can take a few seconds to start; one that failed says so at once.
        if (withTimeoutOrNull(10_000) { signal?.await() } != true) {
            drop(view)
            return null
        }
        val key = ++serial
        try {
            return withTimeoutOrNull(25_000) {
                val start = "window.startSticker && startSticker(" + key + "," + JSONObject.quote(url) + "," + size + ")"
                // 5.1: a page that does not take the sticker within 2 s frees the slot (the still picture stays).
                val started = withTimeoutOrNull(2_000) {
                    while (page === view && view.evaluate(start) != "true") delay(50)
                    page === view
                }
                if (started != true) return@withTimeoutOrNull null
                var answer: String? = null
                while (answer == null) {
                    delay(50)
                    // The page was replaced (another port) or dropped: this render is over.
                    if (page !== view) return@withTimeoutOrNull null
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
    // 5.1: still in Battery Saver too, as Telegram.
    val play = enabled && !LocalTGTheme.current.reduceMotion && !rememberTGSaving().battery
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

/** 5.1: draws an animated frame (or [fallback] while there is none) fitted in the element. The frame is read
 *  while drawing only: read in composition, each of its 24 frames a second composed the whole message again. */
internal fun Modifier.tgStickerFrame(frame: State<ImageBitmap?>, fallback: ImageBitmap? = null,
                                    tint: androidx.compose.ui.graphics.Color? = null): Modifier = drawBehind {
    val image = frame.value ?: fallback ?: return@drawBehind
    if (image.width <= 0 || image.height <= 0) return@drawBehind
    val scale = minOf(size.width / image.width, size.height / image.height)
    val width = (image.width * scale).roundToInt()
    val height = (image.height * scale).roundToInt()
    drawImage(image, dstOffset = IntOffset(((size.width - width) / 2).roundToInt(), ((size.height - height) / 2).roundToInt()),
        dstSize = IntSize(width, height), colorFilter = tint?.let { androidx.compose.ui.graphics.ColorFilter.tint(it) })
}

/** 5.1: whether [frame] has a picture, as a value that changes only when that does (not with every frame). */
@Composable
internal fun rememberHasFrame(frame: State<ImageBitmap?>): Boolean {
    val has by remember(frame) { derivedStateOf { frame.value != null } }
    return has
}

/** Photo exports need a real frame even when Telegram only supplies an outline. */
internal suspend fun stickerFirstFrame(context: Context, url: String): ImageBitmap? =
    StickerMotion.load(context, url, 128)?.frames?.firstOrNull()

/** One pass from frame zero. Skip late frames instead of slowing the effect down after a busy frame. */
internal suspend fun playStickerEffect(context: Context, url: String, draw: (ImageBitmap) -> Unit) {
    val loop = StickerMotion.load(context, url, 192) ?: return
    val start = android.os.SystemClock.uptimeMillis()
    while (currentCoroutineContext().isActive) {
        val elapsed = android.os.SystemClock.uptimeMillis() - start
        if (elapsed >= loop.duration) break
        draw(loop.frames[(elapsed * loop.frames.size / loop.duration).toInt()])
        delay((loop.duration / loop.frames.size).coerceAtLeast(16))
    }
}
