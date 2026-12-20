// 4.0 «Diseños», design «Moderno» (the «4 beta» line): the rounded buttons with the
// system's controls and movements. Shares the store and TGTheme with «Clásico»; TGRoot picks the design.
package org.tgas.nativeui

import androidx.compose.animation.core.FiniteAnimationSpec
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.animation.core.animateFloatAsState

private val ButtonShape = RoundedCornerShape(14.dp)

/** The app's main button: full width, the accent colour, a press that shrinks it slightly. */
@Composable
fun TGModernPrimaryButton(onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true,
                    content: @Composable RowScope.() -> Unit) {
    val theme = LocalTGTheme.current
    TGModernButtonFrame(onClick, modifier.defaultMinSize(minHeight = 50.dp), enabled, theme.strong.copy(alpha = if (enabled) 1f else 0.4f),
        pressedScale = 0.97f, pressedAlpha = 1f, primary = true, content = content)
}

/** Secondary actions: the accent text on the panel colour. */
@Composable
fun TGModernSecondaryButton(onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true,
                      content: @Composable RowScope.() -> Unit) {
    val theme = LocalTGTheme.current
    TGModernButtonFrame(onClick, modifier.defaultMinSize(minHeight = 46.dp), enabled, theme.panel,
        pressedScale = 0.98f, pressedAlpha = 0.7f, content = content)
}

@Composable
private fun TGModernButtonFrame(onClick: () -> Unit, modifier: Modifier, enabled: Boolean, fill: Color, pressedScale: Float,
                          pressedAlpha: Float, primary: Boolean = false, content: @Composable RowScope.() -> Unit) {
    val theme = LocalTGTheme.current
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val scale by animateFloatAsState(if (pressed) pressedScale else 1f, theme.spring(), label = "press")
    Row(
        modifier = modifier
            .fillMaxWidth()
            .scale(scale)
            .alpha(if (pressed) pressedAlpha else 1f)
            .clip(ButtonShape)
            .then(if (primary && theme.accentPaint != null) Modifier.background(theme.accentPaint.brush, alpha = fill.alpha)
                else Modifier.background(fill))
            .clickable(interactionSource = interaction, indication = null, enabled = enabled, role = Role.Button,
                onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
        content = content,
    )
}
