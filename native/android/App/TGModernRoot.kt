// 4.0 «Diseños», design «Moderno» (the «4 beta» line): start screen and toasts with the
// system's controls and movements. Shares the store and TGTheme with «Clásico»; TGRoot picks the design.
package org.tgas.nativeui

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay

/** The app's name over a quiet progress ring, as the launch screen. */
@Composable
fun TGModernStartingView(store: TGStore) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(18.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally) {
        TGModernWordmark()
        CircularProgressIndicator(color = theme.muted, strokeWidth = 2.dp, modifier = Modifier.size(24.dp))
        Text(store.t("Conectando..."), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
    }
}

/** «TeleGraph» (or the name the person gave the app) in the app's typeface. */
@Composable
fun TGModernWordmark(modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    Text(theme.name, style = theme.style(TGTextStyle.LARGE_TITLE, bold = true, color = theme.title, brush = theme.titleBrush),
        modifier = modifier.semantics { heading() })
}

/** Short messages from the core (`toast` events): they slide in from the top and leave alone. */
@Composable
fun TGModernToast(store: TGStore, text: String?, modifier: Modifier = Modifier, serial: Int = 0) {
    val theme = LocalTGTheme.current
    var shown by remember { mutableStateOf("") }
    if (text != null) shown = text
    // 5.1: keyed on the serial too: the same text again restarts its three seconds (it was cut short).
    // 5.1: as the system's snackbars, longer when the person asked Android for more time to read («Time to take action»).
    val accessibility = androidx.compose.ui.platform.LocalAccessibilityManager.current
    LaunchedEffect(text, serial) {
        if (text != null) {
            delay(accessibility?.calculateRecommendedTimeoutMillis(3_000L, containsText = true, containsControls = true) ?: 3_000L)
            store.dismissToast(text)
        }
    }
    AnimatedVisibility(
        visible = text != null,
        enter = slideInVertically(theme.spring()) { -it } + fadeIn(theme.spring()),
        exit = slideOutVertically(theme.spring()) { -it } + fadeOut(theme.spring()),
        modifier = modifier.padding(top = 8.dp, start = 16.dp, end = 16.dp),
    ) {
        Text(
            shown,
            style = theme.style(TGTextStyle.SUBHEADLINE),
            textAlign = TextAlign.Center,
            modifier = Modifier
                .clip(CircleShape)
                .background(theme.panel.copy(alpha = 0.94f))
                .clickable { store.dismissToast() }
                .padding(horizontal = 16.dp, vertical = 10.dp)
                .semantics { liveRegion = LiveRegionMode.Polite },
        )
    }
}
