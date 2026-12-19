package org.tgas.nativeui

import android.content.BroadcastReceiver
import android.content.ComponentCallbacks2
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.res.Configuration
import android.net.ConnectivityManager
import android.os.PowerManager
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/** 5.1: Battery Saver and Data Saver, which silent loops and animated stickers follow as Telegram does (nothing
 *  did: they kept spending the battery and the data plan). */
internal data class TGSaving(val battery: Boolean, val data: Boolean)

/** One receiver for the whole app: every sticker on screen asks, and one receiver each would be hundreds. */
internal object TGMediaSaving {
    private var watching = false
    private val current = MutableStateFlow(TGSaving(battery = false, data = false))
    val state: StateFlow<TGSaving> get() = current

    private fun read(context: Context): TGSaving {
        val power = context.getSystemService(Context.POWER_SERVICE) as? PowerManager
        val network = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
        // Data Saver only limits metered networks; on Wi-Fi the loops play.
        val data = network != null && network.isActiveNetworkMetered &&
            network.restrictBackgroundStatus == ConnectivityManager.RESTRICT_BACKGROUND_STATUS_ENABLED
        return TGSaving(power?.isPowerSaveMode == true, data)
    }

    /** Main thread only (it is called while composing). */
    fun watch(context: Context) {
        val app = context.applicationContext
        if (!watching) {
            watching = true
            val filter = IntentFilter().apply {
                addAction(PowerManager.ACTION_POWER_SAVE_MODE_CHANGED)
                addAction(ConnectivityManager.ACTION_RESTRICT_BACKGROUND_CHANGED)
                addAction(@Suppress("DEPRECATION") ConnectivityManager.CONNECTIVITY_ACTION)
            }
            ContextCompat.registerReceiver(app, object : BroadcastReceiver() {
                override fun onReceive(c: Context?, intent: Intent?) { current.value = read(app) }
            }, filter, ContextCompat.RECEIVER_NOT_EXPORTED)
        }
        current.value = read(app)
    }
}

@Composable
internal fun rememberTGSaving(): TGSaving {
    val context = LocalContext.current
    remember(context.applicationContext) {
        TGMediaSaving.watch(context)
        TGMediaMemory.watch(context)
    }
    return TGMediaSaving.state.collectAsState().value
}

/** 5.1: the media caches let go of their pictures when the system asks for memory back (nothing did: a long scroll
 *  through a media chat with the viewer and the sticker panel open could get the app killed). */
internal object TGMediaMemory {
    private var watching = false
    private val extra = mutableListOf<(Boolean) -> Unit>()

    /** [trim] is told whether everything should go (true) or only the less used half. */
    fun onTrim(trim: (Boolean) -> Unit) = synchronized(extra) { extra += trim }

    fun watch(context: Context) {
        if (watching) return
        watching = true
        context.applicationContext.registerComponentCallbacks(object : ComponentCallbacks2 {
            @Suppress("DEPRECATION")
            override fun onTrimMemory(level: Int) {
                // Hidden or in the background: the less used half; running low while shown, or about to be
                // killed: all of it.
                val all = level >= ComponentCallbacks2.TRIM_MEMORY_COMPLETE ||
                    level == ComponentCallbacks2.TRIM_MEMORY_RUNNING_CRITICAL ||
                    level == ComponentCallbacks2.TRIM_MEMORY_RUNNING_LOW
                for (cache in listOf(mediaCache, sharpCache, pictureCache)) {
                    if (all) cache.evictAll() else cache.trimToSize(cache.maxSize() / 2)
                }
                synchronized(extra) { extra.toList() }.forEach { it(all) }
            }
            override fun onConfigurationChanged(newConfig: Configuration) {}
            @Deprecated("Deprecated in Java")
            @Suppress("DEPRECATION")
            override fun onLowMemory() = onTrimMemory(ComponentCallbacks2.TRIM_MEMORY_COMPLETE)
        })
    }
}
