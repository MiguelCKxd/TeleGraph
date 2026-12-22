package org.tgas.nativeui

import androidx.compose.foundation.layout.BoxScope
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.vector.ImageVector

internal class TGSystemItem(
    val text: String,
    val icon: ImageVector? = null,
    val danger: Boolean = false,
    val enabled: Boolean = true,
    val checked: Boolean? = null,
    val dividerBefore: Boolean = false,
    val iconSlot: Boolean = true,
    val action: () -> Unit,
)

/** Ordered actions shared by the Compose menus. */
internal class TGMenuEntries {
    val items = mutableListOf<TGSystemItem>()
    private var divider = false
    fun divider() { divider = true }
    fun item(text: String, icon: ImageVector? = null, danger: Boolean = false, enabled: Boolean = true,
             checked: Boolean? = null, iconSlot: Boolean = true, action: () -> Unit) {
        items += TGSystemItem(text, icon, danger, enabled, checked, dividerBefore = divider, iconSlot = iconSlot, action = action)
        divider = false
    }
}

@Composable
internal fun BoxScope.TGActionDropdown(
    open: Boolean, close: () -> Unit, containerColor: Color, shape: Shape,
    modifier: Modifier = Modifier, entries: TGMenuEntries.() -> Unit,
) {
    val theme = LocalTGTheme.current
    DropdownMenu(open, close, containerColor = containerColor, shape = shape, modifier = modifier) {
        TGMenuEntries().apply(entries).items.forEach { option ->
            if (option.dividerBefore) HorizontalDivider(color = theme.muted.copy(alpha = 0.25f))
            TGModernMenuItem(option.text, option.icon, option.danger, checked = option.checked == true,
                enabled = option.enabled, iconSlot = option.iconSlot, action = option.action)
        }
    }
}

@Composable
internal fun BoxScope.TGPlainDropdown(open: Boolean, close: () -> Unit, entries: TGMenuEntries.() -> Unit) {
    val theme = LocalTGTheme.current
    val items = TGMenuEntries().apply(entries).items
    // 5.0.1: the icons and dividers callers pass (News' Refresh and Read, the endings) were dropped.
    val icons = items.any { it.icon != null }
    val list: @Composable () -> Unit = {
        DropdownMenu(open, close) {
            items.forEachIndexed { index, option ->
                if (option.dividerBefore && index > 0) HorizontalDivider(color = theme.muted.copy(alpha = 0.25f))
                if (theme.modern) TGModernMenuItem(option.text, option.icon, option.danger, checked = option.checked == true,
                    enabled = option.enabled, iconSlot = icons, action = { close(); option.action() })
                else DropdownMenuItem(text = { Text(option.text, color = if (option.danger) theme.danger else Color.Unspecified,
                    textAlign = theme.presentation.menuAlign.text, modifier = Modifier.tgAlignedWidth(theme.presentation.menuAlign)) },
                    enabled = option.enabled, onClick = { close(); option.action() },
                    trailingIcon = if (option.checked == true) ({ Icon(Icons.Filled.Check, null) }) else null)
            }
        }
    }
    val menu: @Composable () -> Unit = if (theme.modern) list else ({ TGSystemMaterial(theme.dark, list) })
    if (theme.modern) TGModernMaterial(menu) else menu()
}

/** 5.1: Clásico's menus keep the system's look (Material You from Android 12) in the palette's brightness. With no
 *  theme around them they took Material's fixed light colours, a pale menu over a dark palette with its red unreadable. */
@Composable
private fun TGSystemMaterial(dark: Boolean, content: @Composable () -> Unit) {
    val context = LocalContext.current
    val scheme = remember(dark, context) {
        when {
            android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.S ->
                if (dark) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
            dark -> darkColorScheme()
            else -> lightColorScheme()
        }
    }
    MaterialTheme(colorScheme = scheme, content = content)
}
