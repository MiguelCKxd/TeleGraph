package org.tgas.nativeui

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.vector.ImageVector

/** Collect the screen's original callbacks only after its membership and permissions checks. */
internal class TGEditableMenu {
    private val callbacks = mutableListOf<Pair<String, TGSystemItem>>()
    private var divider = false
    fun divider() { divider = true }
    fun row(id: String) = Entry(id)

    inner class Entry(private val id: String) {
        fun item(text: String, icon: ImageVector? = null, danger: Boolean = false,
                 checked: Boolean? = null, action: () -> Unit) {
            callbacks.add(id to TGSystemItem(text, icon, danger, checked = checked, dividerBefore = divider, action = action))
            divider = false
        }
    }

    fun ordered(order: TGMenuOrder) = order.arrange(callbacks)
}

internal fun TGMenuEntries.personalize(order: TGMenuOrder, content: TGEditableMenu.() -> Unit) {
    items.addAll(TGEditableMenu().apply(content).ordered(order))
}

@Composable
internal fun TGClassicActions(order: TGMenuOrder, content: TGEditableMenu.() -> Unit) {
    TGEditableMenu().apply(content).ordered(order).forEach { option ->
        TGSheetItem(option.text, option.danger, option.action)
    }
}
