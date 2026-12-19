// 4.0: the Compose interface inside TeleGraph's Android activity. app.py calls it through Chaquopy
// (jclass('org.tgas.nativeui.TGNativeRoot')), as it calls TGNativeRoot.swift through rubicon on iOS:
// the Compose view is laid over the activity's content (the web view stays underneath, unloaded,
// as the fallback) and removed again when the person goes back to the web interface.
package org.tgas.nativeui

import android.app.Activity
import android.os.Build
import android.view.Choreographer
import android.view.HapticFeedbackConstants
import android.view.View
import android.view.ViewGroup
import androidx.activity.ComponentActivity
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import kotlinx.coroutines.CoroutineExceptionHandler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.plus

object TGNativeRoot {
    private var view: ComposeView? = null
    private var scope: CoroutineScope? = null
    private var store: TGStore? = null
    private var release: Job? = null

    /** Compose needs an androidx activity (lifecycle and saved state owners). */
    @JvmStatic
    fun isSupported(activity: Activity): Boolean = activity is ComponentActivity

    @JvmStatic
    fun isAttached(): Boolean = view?.isAttachedToWindow == true

    /** Shows the native interface over [activity]'s content. False if it cannot be shown there. */
    @JvmStatic
    fun attach(activity: Activity, port: Int, token: String): Boolean {
        if (!isSupported(activity)) return false
        view?.let { current ->
            if (current.isAttachedToWindow && current.context === activity) {
                setPort(port, token)
                return true
            }
            detach(activity)
        }
        val compose = ComposeView(activity).apply {
            setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
            id = View.generateViewId()
        }
        activity.addContentView(compose, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.MATCH_PARENT))
        view = compose
        bind(compose, port, token)
        return true
    }

    /** The core's local server restarted on another port (the app came back from the background). */
    @JvmStatic
    fun setPort(port: Int, token: String) {
        store?.reconnect(port, token)
    }

    @JvmStatic
    fun detach(activity: Activity) {
        releaseStore()
        view?.let { (it.parent as? ViewGroup)?.removeView(it) }
        view = null
    }

    private fun bind(compose: ComposeView, port: Int, token: String) {
        releaseStore()
        val previous = release
        // 5.1: a failure no action caught (a core error in a menu's work, a malformed answer) ended the whole app: the
        // store's scope had no handler, so the main thread rethrew it. It is logged and the rest goes on.
        val fresh = MainScope() + CoroutineExceptionHandler { _, error ->
            android.util.Log.e("TeleGraph", "Unhandled failure in the native interface", error)
        }
        scope = fresh
        val next = TGStore(TGClient(port, token), fresh, haptic = { haptic(compose, it) })
        store = next
        // 5.1: setContent waited for the previous store's flush, leaving a transparent view over the unloaded
        // web view meanwhile. The interface is set at once; only the store's start waits for that flush.
        next.startGate = previous?.takeIf { it.isActive }
        compose.setContent { TGRoot(next) }
        fresh.launch {
            // Phase 4c: the launch ends when the chats are on screen ("Fully drawn" in the system log,
            // time to full display in Android vitals); the system counts only the first call.
            val ready = next.state.first { it.started && (it.startupRows.isNotEmpty() || it.stage == TGStage.READY) }
            if (ready.startupRows.isEmpty()) next.chats.state.first { it.loaded }
            Choreographer.getInstance().postFrameCallback {
                compose.post {
                    val activity = compose.context as? Activity
                    if (store === next && activity?.isFinishing == false) activity.reportFullyDrawn()
                }
            }
        }
    }

    /** Flush the previous window registrations and drafts before another root restores them. */
    private fun releaseStore() {
        val old = store ?: return
        val priorScope = scope ?: return
        val previous = release
        store = null
        scope = null
        old.stop()
        release = priorScope.launch {
            try {
                previous?.join()
                old.windows.stopAndFlush()
            } finally { priorScope.cancel() }
        }
    }

    private fun haptic(view: View, kind: TGHaptic) {
        val constant = if (Build.VERSION.SDK_INT >= 30) {
            if (kind == TGHaptic.ERROR) HapticFeedbackConstants.REJECT else HapticFeedbackConstants.CONFIRM
        } else {
            if (kind == TGHaptic.ERROR) HapticFeedbackConstants.LONG_PRESS else HapticFeedbackConstants.VIRTUAL_KEY
        }
        view.performHapticFeedback(constant)
    }
}
