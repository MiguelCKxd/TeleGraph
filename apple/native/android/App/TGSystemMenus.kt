// Android's own menus for the optional system presentation of Moderno.
// Callers keep the same actions, icons and check marks as the themed presentation.
package org.tgas.nativeui

import android.app.AlertDialog
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Typeface
import android.graphics.drawable.BitmapDrawable
import android.os.Build
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.style.ForegroundColorSpan
import android.text.style.ImageSpan
import android.text.style.RelativeSizeSpan
import android.text.style.StyleSpan
import android.text.style.TypefaceSpan
import android.view.ContextThemeWrapper
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.widget.BaseAdapter
import android.widget.CheckedTextView
import android.widget.ListView
import android.widget.PopupMenu
import android.widget.TextView
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Canvas
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.findViewTreeLifecycleOwner
import androidx.lifecycle.findViewTreeViewModelStoreOwner
import androidx.lifecycle.setViewTreeLifecycleOwner
import androidx.lifecycle.setViewTreeViewModelStoreOwner
import androidx.savedstate.findViewTreeSavedStateRegistryOwner
import androidx.savedstate.setViewTreeSavedStateRegistryOwner
import kotlin.math.roundToInt

internal class TGSystemItem(
    val text: String,
    val icon: ImageVector? = null,
    val danger: Boolean = false,
    val enabled: Boolean = true,
    val checked: Boolean? = null,
    val note: String? = null,
    val dividerBefore: Boolean = false,
    val fontFamily: String? = null,
    val action: () -> Unit,
)

/** Declare the options once, including conditions, so both menu styles always offer the same operations. */
internal class TGMenuEntries {
    val items = mutableListOf<TGSystemItem>()
    private var divider = false
    fun divider() { divider = true }
    fun item(text: String, icon: ImageVector? = null, danger: Boolean = false, enabled: Boolean = true,
             checked: Boolean? = null, action: () -> Unit) {
        items += TGSystemItem(text, icon, danger, enabled, checked, dividerBefore = divider, action = action)
        divider = false
    }
}

/** Android can deliver onDismiss after the click, including when a submenu is already visible. */
internal class TGSystemSelection(private val items: () -> List<TGSystemItem>, private val close: () -> Unit) {
    private var finished = false
    fun choose(index: Int) {
        val item = items().getOrNull(index) ?: return
        if (finished || !item.enabled) return
        dismiss()
        item.action()
    }
    fun dismiss() {
        if (finished) return
        finished = true
        close()
    }
    fun dispose() { finished = true }
}

@Composable
internal fun BoxScope.TGActionDropdown(
    open: Boolean, close: () -> Unit, containerColor: Color, shape: Shape,
    modifier: Modifier = Modifier, entries: TGMenuEntries.() -> Unit,
) {
    val theme = LocalTGTheme.current
    if (theme.systemMenus) {
        if (open) TGSystemPopup(true, close, TGMenuEntries().apply(entries).items, Modifier.matchParentSize())
    } else DropdownMenu(open, close, containerColor = containerColor, shape = shape, modifier = modifier) {
        TGMenuEntries().apply(entries).items.forEach { option ->
            if (option.dividerBefore) HorizontalDivider(color = theme.muted.copy(alpha = 0.25f))
            TGModernMenuItem(option.text, option.icon, option.danger, option.action)
        }
    }
}

@Composable
internal fun BoxScope.TGPlainDropdown(open: Boolean, close: () -> Unit, entries: TGMenuEntries.() -> Unit) {
    val theme = LocalTGTheme.current
    if (theme.systemMenus) {
        if (open) TGSystemPopup(true, close, TGMenuEntries().apply(entries).items, Modifier.matchParentSize())
    } else DropdownMenu(open, close) {
        TGMenuEntries().apply(entries).items.forEach { option ->
            DropdownMenuItem(text = { Text(option.text, color = if (option.danger) theme.danger else Color.Unspecified) },
                enabled = option.enabled, onClick = { close(); option.action() },
                trailingIcon = if (option.checked == true) ({ Icon(Icons.Filled.Check, null) }) else null)
        }
    }
}

@Composable
private fun systemContext(): Context {
    val context = LocalContext.current
    val dark = LocalTGTheme.current.dark
    return remember(context, dark) {
        ContextThemeWrapper(context, if (dark) android.R.style.Theme_Material else android.R.style.Theme_Material_Light)
    }
}

private data class NativeRow(
    val text: String, val icon: Bitmap?, val enabled: Boolean, val checked: Boolean?, val note: String?,
    val danger: Int?, val divider: Boolean, val fontFamily: String?,
) {
    fun label(): SpannableStringBuilder = SpannableStringBuilder(text).apply {
        if (fontFamily != null) {
            setSpan(TypefaceSpan(fontFamily), 0, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            setSpan(StyleSpan(Typeface.BOLD), 0, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        }
        if (danger != null) setSpan(ForegroundColorSpan(danger), 0, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        if (!note.isNullOrEmpty()) {
            append('\n').append(note)
            setSpan(RelativeSizeSpan(0.85f), text.length + 1, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        }
    }
}

/** Rasterize the actual vector at the device density. ImageSpan also covers PopupMenu before API 29. */
@Composable
private fun nativeRows(items: List<TGSystemItem>): List<NativeRow> {
    val theme = LocalTGTheme.current
    val density = LocalDensity.current
    val direction = LocalLayoutDirection.current
    val side = with(density) { 22.dp.roundToPx() }
    return items.map { item ->
        val tint = if (item.danger) theme.danger else if (theme.dark) Color.White else Color(0xff333333)
        val image = item.icon?.let { vector ->
            val painter = rememberVectorPainter(vector)
            remember(vector, density, direction, tint) {
                val bitmap = ImageBitmap(side, side)
                CanvasDrawScope().draw(density, direction, Canvas(bitmap), Size(side.toFloat(), side.toFloat())) {
                    with(painter) { draw(size, colorFilter = ColorFilter.tint(tint)) }
                }
                bitmap.asAndroidBitmap()
            }
        }
        NativeRow(item.text, image, item.enabled, item.checked, item.note, if (item.danger) tint.toArgb() else null,
            item.dividerBefore, item.fontFamily)
    }
}

private fun PopupMenu.replace(context: Context, rows: List<NativeRow>) {
    menu.clear()
    if (Build.VERSION.SDK_INT >= 28) menu.setGroupDividerEnabled(true)
    if (Build.VERSION.SDK_INT >= 29) setForceShowIcon(rows.any { it.icon != null })
    var group = 0
    rows.forEachIndexed { index, row ->
        if (row.divider) group++
        val title = row.label()
        val icon = row.icon?.let { BitmapDrawable(context.resources, it) }
        if (icon != null && Build.VERSION.SDK_INT < 29) {
            icon.setBounds(0, 0, icon.intrinsicWidth, icon.intrinsicHeight)
            title.insert(0, "  ")
            title.setSpan(ImageSpan(icon), 0, 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        }
        menu.add(group, index + 1, index, title).apply {
            isEnabled = row.enabled
            if (icon != null && Build.VERSION.SDK_INT >= 29) setIcon(icon)
            if (row.checked != null) {
                isCheckable = true
                isChecked = row.checked
            }
        }
    }
}

/** The anchor is laid out with its button, including inside lazy lists, dialogs and the tab bar. */
@Composable
internal fun TGSystemPopup(open: Boolean, onDismiss: () -> Unit, items: List<TGSystemItem>, modifier: Modifier = Modifier) {
    if (!open) return
    val context = systemContext()
    val anchor = remember(context) { View(context).apply { importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO } }
    AndroidView(factory = { anchor }, modifier = modifier.size(1.dp))
    val rows = nativeRows(items)
    val latest by rememberUpdatedState(items)
    val close by rememberUpdatedState(onDismiss)
    val popup = remember(anchor) { PopupMenu(context, anchor) }
    // Changing a check mark, unread count or a disabled state must not restart the popup.
    DisposableEffect(popup, rows) {
        popup.replace(context, rows)
        onDispose {}
    }
    DisposableEffect(popup) {
        val selection = TGSystemSelection({ latest }, { close() })
        popup.setOnMenuItemClickListener { button ->
            selection.choose(button.itemId - 1)
            true
        }
        popup.setOnDismissListener { selection.dismiss() }
        val show = Runnable { if (anchor.isAttachedToWindow) popup.show() }
        anchor.post(show)
        onDispose {
            selection.dispose()
            anchor.removeCallbacks(show)
            popup.setOnDismissListener(null)
            popup.dismiss()
        }
    }
}

private class SystemAdapter(private val context: Context, private val multiple: Boolean = false) : BaseAdapter() {
    private var rows = emptyList<NativeRow>()
    private val dp = context.resources.displayMetrics.density
    fun replace(value: List<NativeRow>) {
        if (rows != value) {
            rows = value
            notifyDataSetChanged()
        }
    }
    override fun getCount() = rows.size
    override fun getItem(position: Int) = rows[position]
    override fun getItemId(position: Int) = position.toLong()
    override fun areAllItemsEnabled() = false
    override fun isEnabled(position: Int) = rows[position].enabled
    override fun getViewTypeCount() = 2
    override fun getItemViewType(position: Int) = if (rows[position].checked == null) 0 else 1

    override fun getView(position: Int, recycled: View?, parent: ViewGroup): View {
        val row = rows[position]
        val layout = when {
            row.checked == null -> android.R.layout.simple_list_item_1
            multiple -> android.R.layout.simple_list_item_multiple_choice
            else -> android.R.layout.simple_list_item_single_choice
        }
        val view = recycled as? TextView ?: LayoutInflater.from(context).inflate(layout, parent, false) as TextView
        view.layoutParams = android.widget.AbsListView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        view.minHeight = (48 * dp).roundToInt()
        view.setSingleLine(false)
        view.maxLines = Int.MAX_VALUE
        view.setPaddingRelative((16 * dp).roundToInt(), ((if (row.divider) 20 else 10) * dp).roundToInt(),
            (16 * dp).roundToInt(), (10 * dp).roundToInt())
        view.text = row.label()
        view.isEnabled = row.enabled
        if (view is CheckedTextView) view.isChecked = row.checked == true
        view.compoundDrawablePadding = (16 * dp).roundToInt()
        view.setCompoundDrawablesRelativeWithIntrinsicBounds(row.icon?.let { BitmapDrawable(context.resources, it) }, null, null, null)
        return view
    }
}

/** A measured, scrollable Android list for menus with their own preview, reaction bar or other controls. */
@Composable
internal fun TGSystemList(items: List<TGSystemItem>, modifier: Modifier = Modifier, multiple: Boolean = false) {
    val context = systemContext()
    val rows = nativeRows(items)
    val adapter = remember(context, multiple) { SystemAdapter(context, multiple) }
    val latest by rememberUpdatedState(items)
    key(adapter) {
        AndroidView(factory = {
            ListView(context).apply {
                this.adapter = adapter
                divider = null
                setOnItemClickListener { _, _, index, _ ->
                    latest.getOrNull(index)?.takeIf { it.enabled }?.action?.invoke()
                }
            }
        }, update = { adapter.replace(rows) }, modifier = modifier)
    }
}

/** Native list dialog. Disabled explanations, check marks, icons, notes and destructive actions survive. */
@Composable
internal fun TGSystemActions(title: String?, onDismiss: () -> Unit, items: List<TGSystemItem>,
                             cancel: String? = null, note: String? = null) {
    val context = systemContext()
    val list = if (note.isNullOrEmpty()) items else listOf(TGSystemItem(note, enabled = false) {}) + items
    val rows = nativeRows(list)
    val adapter = remember(context) { SystemAdapter(context) }
    val latest by rememberUpdatedState(list)
    val close by rememberUpdatedState(onDismiss)
    SideEffect { adapter.replace(rows) }
    DisposableEffect(context, title, cancel) {
        val selection = TGSystemSelection({ latest }, { close() })
        val builder = AlertDialog.Builder(context).setTitle(title).setAdapter(adapter) { _, index ->
            selection.choose(index)
        }
        if (cancel != null) builder.setNegativeButton(cancel, null)
        val dialog = builder.create()
        dialog.setOnDismissListener { selection.dismiss() }
        dialog.show()
        onDispose {
            selection.dispose()
            dialog.setOnDismissListener(null)
            dialog.dismiss()
        }
    }
}

/** Compose content in a separate platform window needs the host's owners and composition locals. */
private fun nativeContent(context: Context, host: View, parent: CompositionContext, content: @Composable () -> Unit) =
    ComposeView(context).apply {
        setViewTreeLifecycleOwner(host.findViewTreeLifecycleOwner())
        setViewTreeViewModelStoreOwner(host.findViewTreeViewModelStoreOwner())
        setViewTreeSavedStateRegistryOwner(host.findViewTreeSavedStateRegistryOwner())
        setParentCompositionContext(parent)
        setContent(content)
    }

@Composable
internal fun TGSystemDialog(title: String?, onDismiss: () -> Unit, cancel: String? = null,
                            cancelable: Boolean = true, content: @Composable () -> Unit) {
    val context = systemContext()
    val parent = rememberCompositionContext()
    val host = LocalView.current
    val latest by rememberUpdatedState(content)
    val close by rememberUpdatedState(onDismiss)
    DisposableEffect(context, host, parent, title, cancel, cancelable) {
        val body = nativeContent(context, host, parent) { latest() }
        val builder = AlertDialog.Builder(context).setTitle(title).setView(body)
        builder.setCancelable(cancelable)
        if (cancel != null && cancelable) builder.setNegativeButton(cancel, null)
        val dialog = builder.create()
        dialog.setOnDismissListener { close() }
        dialog.show()
        // A Compose search field is not an EditText when AlertDialog inspects its custom view.
        dialog.window?.clearFlags(WindowManager.LayoutParams.FLAG_ALT_FOCUSABLE_IM)
        dialog.window?.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        onDispose {
            dialog.setOnDismissListener(null)
            dialog.dismiss()
            body.disposeComposition()
        }
    }
}
