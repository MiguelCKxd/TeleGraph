// 4.0: a bare activity that hosts the Compose interface against tools/native_preview.py (the real
// server with a synthetic core), to look at the screens in an emulator without TeleGraph, Python,
// an account or network. `adb reverse tcp:8765 tcp:8765` makes the Mac's 127.0.0.1:8765 reachable.
// Not part of the app.
package org.tgas.nativepreview

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import org.tgas.nativeui.TGHomeIcons
import org.tgas.nativeui.TGNativeRoot
import org.tgas.windows.ChatWindowActivity

class TGPreviewActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        // Phase 4b: `am start … --ef fontScale 2.0` lays the interface out at that text size without the
        // system's settings (Compose reads it from the configuration when the content is set).
        val scale = intent.getFloatExtra("fontScale", 0f)
        if (scale > 0f) {
            @Suppress("DEPRECATION")
            resources.updateConfiguration(android.content.res.Configuration(resources.configuration).apply { fontScale = scale },
                resources.displayMetrics)
        }
        val port = intent.getIntExtra("port", 8765)
        val token = intent.getStringExtra("token") ?: "preview"
        // The shipping app installs this bridge from Python. This isolated preview has only
        // tools/native_preview.py's two synthetic profiles and cannot open real accounts.
        TGHomeIcons.sync(this, """[
            {"key":"account","name":"Personal","active":true,"unread":2},
            {"key":"work","name":"Work","active":false,"unread":48}
        ]""", false, "{}", true, 0xff3688ff.toInt())
        TGHomeIcons.takePending(this)?.let { android.util.Log.i("TeleGraphPreview", "Icon target $it") }
        TGNativeRoot.attach(this, port, token)
        ChatWindowActivity.configure(port, token, true)
        if (savedInstanceState == null && intent.hasExtra("windowPeer")) {
            val peer = intent.getLongExtra("windowPeer", 0)
            val account = intent.getStringExtra("windowAccount") ?: "account"
            window.decorView.post {
                ChatWindowActivity.openNative(this, peer, peer.toString(), account,
                    { android.util.Log.i("TeleGraphPreview", "System chat window opened") },
                    { android.util.Log.i("TeleGraphPreview", "System multi-window unavailable") })
            }
        }
    }

    override fun onDestroy() {
        TGNativeRoot.detach(this)
        super.onDestroy()
    }
}
