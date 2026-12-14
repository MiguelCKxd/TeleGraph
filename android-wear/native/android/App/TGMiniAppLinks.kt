// External intents contain a Telegram link only. The normal launcher still owns login and unlocking.
package org.tgas.nativeui

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import kotlinx.coroutines.flow.MutableStateFlow

internal val pendingMiniAppLink = MutableStateFlow<TGMiniLink?>(null)

class TGMiniAppLinkActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        try {
            if (savedInstanceState != null || intent?.action != Intent.ACTION_VIEW) return
            val link = TGMiniAppPolicy.link(intent.dataString ?: return) ?: return
            val launcher = packageManager.getLaunchIntentForPackage(packageName) ?: return
            // Never forward the sender's extras, categories, flags, URI grants or the original URI.
            pendingMiniAppLink.value = link
            runCatching { startActivity(launcher) }.onFailure { pendingMiniAppLink.compareAndSet(link, null) }
        } finally {
            finish()
        }
    }
}
