package org.tgas.nativeui

import android.view.View
import androidx.activity.ComponentActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.compose.ui.unit.LayoutDirection
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.cancel

/** The system task has its own subscriptions and scoped client. It never uses the main activity's root. */
object TGWindowsHost {
    private class Session(val store: TGStore, val scope: CoroutineScope) {
        private var closing = false
        private var closed = false
        private val afterClose = mutableListOf<Runnable>()

        fun close(after: Runnable? = null) {
            if (closed) { after?.run(); return }
            if (after != null) afterClose.add(after)
            if (closing) return
            closing = true
            scope.launch {
                try { store.windows.stopAndFlush() }
                finally {
                    store.stop()
                    closed = true
                    scope.cancel()
                    afterClose.toList().forEach { it.run() }
                    afterClose.clear()
                }
            }
        }
    }

    /** Finish the previous design's draft and window lease before its replacement opens the same chat. */
    @JvmStatic fun release(view: View, after: Runnable) {
        (view.tag as? Session)?.close(after) ?: after.run()
    }

    @JvmStatic
    fun create(activity: ComponentActivity, port: Int, token: String, peer: Long, account: String): ComposeView {
        val scope = MainScope()
        val store = TGStore(TGClient(port, token, windowAccount = account), scope)
        val session = Session(store, scope)
        return ComposeView(activity).apply {
            tag = session
            setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
            setContent {
                val state by store.state.collectAsState()
                val theme = remember(state.look) { TGTheme.from(state.look) }
                DisposableEffect(store) {
                    store.start()
                    onDispose { session.close() }
                }
                CompositionLocalProvider(
                    LocalTGResourceKey provides state.resourceKey,
                    LocalTGSeconds provides state.showSeconds,
                    LocalTGAvatarOwner provides state.account?.takeUnless { state.locked },
                    LocalTGPreviewOwner provides state.account?.takeIf { !state.locked && state.inlineMedia },
                    LocalTGMediaShell provides state.mediaShell(),
                    LocalTGStickerMotion provides (state.animatedEmoji && !state.locked && !theme.reduceMotion && !rememberTGSaving().battery),
                    LocalTGTheme provides theme,
                    androidx.compose.ui.platform.LocalViewConfiguration provides theme.presentation.gestureConfiguration(),
                    LocalLayoutDirection provides if (state.rtl) LayoutDirection.Rtl else LayoutDirection.Ltr,
                ) {
                    Box(Modifier.fillMaxSize().tgBackground(theme)) {
                        TGSystemChatWindow(store, peer, account, theme.design == "modern", activity::finishAndRemoveTask)
                    }
                }
            }
        }
    }
}
