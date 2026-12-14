package org.tgas.nativeui

import android.content.ComponentCallbacks2
import android.content.res.Configuration
import android.graphics.BitmapFactory
import android.util.LruCache
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext

/** Both designs share images by the complete resource URL, including account, photo and server token. */
internal class TGImageCache(mib: Int, entries: Int) : LruCache<String, ImageBitmap>(mib * 1024 * 1024) {
    private val minimum = maxSize() / entries
    override fun sizeOf(key: String, value: ImageBitmap) = maxOf(minimum, value.asAndroidBitmap().allocationByteCount)
}

private val avatarCache = TGImageCache(12, 160)
internal val pictureCache = TGImageCache(16, 4)
internal val logoCache = TGImageCache(2, 4)

@Composable
internal fun TGImageMemory() {
    val context = LocalContext.current.applicationContext
    DisposableEffect(context) {
        val caches = listOf(avatarCache, pictureCache, logoCache, mediaCache)
        val callback = object : ComponentCallbacks2 {
            override fun onConfigurationChanged(newConfig: Configuration) = Unit
            @Deprecated("Legacy Android memory callback")
            override fun onLowMemory() { caches.forEach { it.evictAll() } }
            override fun onTrimMemory(level: Int) {
                if (level >= ComponentCallbacks2.TRIM_MEMORY_BACKGROUND) caches.forEach { it.evictAll() }
                else if (level >= ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN) caches.forEach { it.trimToSize(it.maxSize() / 2) }
            }
        }
        context.registerComponentCallbacks(callback)
        onDispose { context.unregisterComponentCallbacks(callback) }
    }
}

internal suspend fun fetchImage(url: String): ImageBitmap? = withContext(Dispatchers.IO) {
    runCatching {
        (java.net.URI(url).toURL().openConnection() as java.net.HttpURLConnection).run {
            connectTimeout = 5_000
            readTimeout = 15_000
            try {
                if (responseCode == 200) inputStream.use { BitmapFactory.decodeStream(it) }?.asImageBitmap() else null
            } finally {
                disconnect()
            }
        }
    }.getOrNull()
}

@Composable
internal fun rememberTGImage(cache: LruCache<String, ImageBitmap>, address: () -> String): ImageBitmap? {
    // The caller keys the bitmap by account and asset. A port change only retries a missing
    // image, leaving an already decoded avatar or background visible without a flash.
    val url = remember(LocalTGResourceKey.current) { address() }
    val cached = remember { cache.get(url) }
    return cached ?: produceState<ImageBitmap?>(null, url) {
        if (value == null) value = cache.get(url) ?: fetchImage(url)?.also { cache.put(url, it) }
    }.value
}

@Composable
internal fun rememberTGAvatar(store: TGStore, chat: TGChat): ImageBitmap? {
    val photo = chat.photo ?: return null
    val account by remember(store) { store.state.map { it.account }.distinctUntilChanged() }
        .collectAsState(store.state.value.account)
    val owner = account ?: return null
    return key(store.client, owner, chat.id, photo) {
        rememberTGImage(avatarCache) {
            store.client.resource("/avatar", mapOf("peer" to chat.id.toString(), "account_key" to owner, "p" to photo))
        }
    }
}
