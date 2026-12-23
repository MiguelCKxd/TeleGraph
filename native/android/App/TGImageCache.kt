package org.tgas.nativeui

import android.content.ComponentCallbacks2
import android.content.res.Configuration
import android.graphics.BitmapFactory
import android.util.LruCache
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext

/** Both designs share images by the complete resource URL, including account, photo and server token. */
internal class TGImageCache(mib: Int, entries: Int) : LruCache<String, ImageBitmap>(mib * 1024 * 1024) {
    private val minimum = maxSize() / entries
    override fun sizeOf(key: String, value: ImageBitmap) = maxOf(minimum, value.asAndroidBitmap().allocationByteCount)
}

private val avatarCache = TGImageCache(12, 160)
internal val pictureCache = TGImageCache(16, 4)
internal val listThumbnailCache = TGImageCache(2, 64)
internal val logoCache = TGImageCache(2, 4)

@Composable
internal fun TGImageMemory() {
    val context = LocalContext.current.applicationContext
    DisposableEffect(context) {
        val caches = listOf(avatarCache, pictureCache, logoCache, mediaCache, listThumbnailCache, TGStoryPictures.cache)
        val callback = object : ComponentCallbacks2 {
            override fun onConfigurationChanged(newConfig: Configuration) = Unit
            @Deprecated("Legacy Android memory callback")
            override fun onLowMemory() { caches.forEach { it.evictAll() } }
            override fun onTrimMemory(level: Int) {
                if (level >= ComponentCallbacks2.TRIM_MEMORY_BACKGROUND ||
                    level == ComponentCallbacks2.TRIM_MEMORY_RUNNING_LOW ||
                    level == ComponentCallbacks2.TRIM_MEMORY_RUNNING_CRITICAL) caches.forEach { it.evictAll() }
                else if (level >= ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN) caches.forEach { it.trimToSize(it.maxSize() / 2) }
            }
        }
        context.registerComponentCallbacks(callback)
        onDispose { context.unregisterComponentCallbacks(callback) }
    }
}

/**
 * 5.0.1: one loader for every picture.
 * - Requests for the same address share one download (neighbouring folder pages, a News avatar per post).
 * - At most four run at once, so after a fling the rows on screen are not queued behind the ones scrolled past.
 * - A download nobody waits for any more stops between chunks, before decoding.
 * - Pictures are decoded at most [maxSide] pixels on their long side: a photo sent as a file is its own
 *   preview (up to 4 MB) and decoded whole it could take the shared cache by itself.
 */
private object TGImageLoader {
    private class Shared(val job: kotlinx.coroutines.Deferred<ImageBitmap?>) { var waiting = 0 }
    private val running = HashMap<String, Shared>()
    private val gate = kotlinx.coroutines.sync.Semaphore(4)
    private val scope = kotlinx.coroutines.CoroutineScope(kotlinx.coroutines.SupervisorJob() + Dispatchers.IO)

    suspend fun load(url: String, maxSide: Int, fit: Boolean): ImageBitmap? {
        val key = "$maxSide|$fit|$url"
        val shared = synchronized(running) {
            running.getOrPut(key) {
                Shared(scope.async(start = kotlinx.coroutines.CoroutineStart.LAZY) { gate.withPermit { download(url, maxSide, fit) } })
            }.also { it.waiting++ }
        }
        try {
            shared.job.start()
            return shared.job.await()
        } finally {
            synchronized(running) {
                shared.waiting--
                if (shared.job.isCompleted) { if (running[key] === shared) running.remove(key) }
                else if (shared.waiting == 0) { running.remove(key); shared.job.cancel() }
            }
        }
    }

    private suspend fun download(url: String, maxSide: Int, fit: Boolean): ImageBitmap? = runCatching {
        val bytes = (java.net.URI(url).toURL().openConnection() as java.net.HttpURLConnection).run {
            connectTimeout = 5_000
            readTimeout = 15_000
            try {
                if (responseCode != 200) return@runCatching null
                inputStream.use { input ->
                    val out = java.io.ByteArrayOutputStream(contentLength.coerceIn(16 * 1024, 512 * 1024))
                    val chunk = ByteArray(32 * 1024)
                    while (true) {
                        kotlinx.coroutines.currentCoroutineContext().ensureActive()
                        val read = input.read(chunk)
                        if (read < 0) break
                        out.write(chunk, 0, read)
                    }
                    out.toByteArray()
                }
            } finally {
                disconnect()
            }
        }
        kotlinx.coroutines.currentCoroutineContext().ensureActive()
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
        var sample = 1
        val side = maxOf(bounds.outWidth, bounds.outHeight)
        if (minOf(bounds.outWidth, bounds.outHeight) <= 0) return@runCatching null
        while (maxSide > 0 && side / 2 / sample >= maxSide) sample *= 2
        // Sampling by the long side alone permits a 5119 x 5119 intermediate for a
        // 2560 px story. Bound the decoded pixel count before allocating the bitmap.
        fun sampled(n: Int) = (n.toLong() + sample - 1) / sample
        while (sampled(bounds.outWidth) * sampled(bounds.outHeight) > 8L * 1024 * 1024) sample *= 2
        val decoded = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply { inSampleSize = sample })
            ?: return@runCatching null
        // 5.1: sampling only halves, so a preview asked for at 840 px could still decode at up to 1679 px (four
        // times the pixels) and push the other pictures out of the cache. [fit] scales it down to [maxSide].
        val long = maxOf(decoded.width, decoded.height)
        if (!fit || maxSide <= 0 || long <= maxSide) return@runCatching decoded.asImageBitmap()
        kotlinx.coroutines.currentCoroutineContext().ensureActive()
        val scale = maxSide.toFloat() / long
        val scaled = android.graphics.Bitmap.createScaledBitmap(decoded, maxOf(1, (decoded.width * scale).toInt()),
            maxOf(1, (decoded.height * scale).toInt()), true)
        if (scaled !== decoded) decoded.recycle()
        scaled.asImageBitmap()
    }.getOrElse { if (it is kotlinx.coroutines.CancellationException) throw it else null }
}

/** [fit]: the picture is scaled down to [maxSide] on its long side (a preview at the size it is drawn), not
 *  only sampled down by halves. */
internal suspend fun fetchImage(url: String, maxSide: Int = 2048, fit: Boolean = false): ImageBitmap? =
    TGImageLoader.load(url, maxSide, fit)

/** 5.1: the long side, in pixels, a preview drawn [size] across is decoded at: its drawn size, at least 480 px (a
 *  picture first decoded for a small spot may be reused for its bubble) and at most 1280 px. */
@Composable
internal fun tgPreviewSide(size: androidx.compose.ui.unit.Dp): Int =
    with(androidx.compose.ui.platform.LocalDensity.current) { size.roundToPx() }.coerceIn(480, 1280)

/** 5.1: android.util.LruCache drops every entry, the new one included, for an entry larger than the cache. One over
 *  [limit] (a third of the cache unless said) is not kept at all, so one huge picture cannot empty it of the others. */
internal fun LruCache<String, ImageBitmap>.keep(key: String, bitmap: ImageBitmap, limit: Int = maxSize() / 3) {
    if (bitmap.asAndroidBitmap().allocationByteCount <= limit) put(key, bitmap)
}

@Composable
internal fun rememberTGImage(cache: LruCache<String, ImageBitmap>, address: () -> String): ImageBitmap? {
    // The caller keys the bitmap by account and asset. A port change only retries a missing
    // image, leaving an already decoded avatar or background visible without a flash.
    val url = remember(LocalTGResourceKey.current) { address() }
    val cached = remember { cache.get(url) }
    return cached ?: produceState<ImageBitmap?>(null, url) {
        if (value == null) value = cache.get(url) ?: fetchImage(url)?.also { cache.keep(url, it, cache.maxSize()) }
    }.value
}

@Composable
internal fun rememberTGAvatar(store: TGStore, chat: TGChat): ImageBitmap? {
    val photo = chat.photo ?: return null
    val owner = LocalTGAvatarOwner.current ?: return null
    return key(store.client, owner, chat.id, photo) {
        rememberTGImage(avatarCache) {
            store.client.resource("/avatar", mapOf("peer" to chat.id.toString(), "account_key" to owner, "p" to photo))
        }
    }
}
