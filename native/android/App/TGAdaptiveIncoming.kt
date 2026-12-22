package org.tgas.nativeui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.drawscope.inset
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt

/** Saved to this account's local appearance immediately, independently of wallpaper/theme uploads. */
@Composable
internal fun TGIncomingControl(store: TGStore, modern: Boolean, chat: TGChat? = null, palette: String? = null,
                               dark: Boolean = LocalTGTheme.current.dark, enabled: Boolean = true) {
    val theme = LocalTGTheme.current
    val owner by store.rememberShell { if (it.locked) null else it.account }
    val settings = remember(owner) { store.tabModel("settings") { TGSettings(store) } }
    val wallpapers by store.wallpapers.state.collectAsState()
    val options = wallpapers.look.incoming
    val peer = chat?.takeUnless { it.isAll || palette != null }?.target
    val target = peer ?: palette
    val selectedValue = when {
        peer != null -> options.chats[peer]
        palette != null -> options.themes[palette]
        else -> options.enabled
    }
    val selectedSource = when {
        peer != null -> options.chatSources[peer]
        palette != null -> options.themeSources[palette]
        else -> options.source
    }
    var saving by remember(owner, target) { mutableStateOf(false) }
    val active = enabled && owner != null && !saving
    fun save(value: Boolean?) {
        if (!active || saving || value == selectedValue) return
        saving = true
        store.launch {
            try { settings.setIncoming(peer, palette, value) } finally { saving = false }
        }
    }
    fun source(value: TGIncomingMode?) {
        if (!active || saving || value == selectedSource) return
        saving = true
        store.launch {
            try { settings.setIncomingSource(peer, palette, value) } finally { saving = false }
        }
    }
    if (target != null) TGIncomingChoice(store, dark, selectedValue, active, ::save, selectedSource, ::source)
    else Column(Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        TGComposeToggle(store.t("Adapt incoming bubbles to wallpaper"), selectedValue == true, ::save, modern, enabled = active)
        if (selectedValue == true) TGIncomingSelector(store, selectedSource, active, false, ::source)
        if (!dark) Text(store.t("Light themes keep incoming bubbles opaque."), style = theme.small(0.85f, theme.secondary, brush = theme.secondaryBrush))
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun TGIncomingChoice(store: TGStore, dark: Boolean, selection: Boolean?, enabled: Boolean, change: (Boolean?) -> Unit,
                              source: TGIncomingMode?, onSource: (TGIncomingMode?) -> Unit) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(store.t("Adapt incoming bubbles to wallpaper"), style = theme.style(TGTextStyle.BODY))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            listOf(null to "Default", true to "Always", false to "Never").forEach { (value, label) ->
                val chosen = value == selection
                TGButton(store.t(label), { change(value) }, Modifier.semantics { selected = chosen },
                    primary = chosen, enabled = enabled)
            }
        }
        if (selection != false) TGIncomingSelector(store, source, enabled, true, onSource)
        Text(store.t(if (dark) "Only on this device" else "Light themes keep incoming bubbles opaque."),
            style = theme.small(0.85f, theme.secondary, brush = theme.secondaryBrush))
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGIncomingSelector(store: TGStore, selected: TGIncomingMode?, enabled: Boolean, inherited: Boolean,
                               change: (TGIncomingMode?) -> Unit) {
    Text(store.t("Incoming bubble color source"), style = LocalTGTheme.current.style(TGTextStyle.BODY))
    FlowRow(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        val choices = if (inherited) listOf(null) + TGIncomingMode.entries else TGIncomingMode.entries
        choices.forEach { mode ->
            val chosen = mode == selected
            TGButton(mode?.title(store::t) ?: store.t("Default"), { change(mode) },
                Modifier.semantics { this.selected = chosen }, primary = chosen, enabled = enabled)
        }
    }
}

/** One field per visible conversation. Geometry, tilt and the small PNG are read only while drawing. */
internal class TGIncomingLayer(val base: Color) {
    var frame by mutableStateOf(Rect.Zero)
    var source by mutableStateOf<TGIncomingSource?>(null)
}

internal data class TGIncomingSource(
    val image: ImageBitmap, val stretch: Boolean, val veil: Float, val tilt: State<Offset>?,
)

internal val LocalTGIncoming = compositionLocalOf<TGIncomingLayer?> { null }
internal val LocalTGOpaqueIncoming = compositionLocalOf { false }

/** Night's default, unless the user's text requires the original panel to stay legible. */
internal val TGTheme.adaptiveFill: Color get() =
    bubbleIn ?: Color(0xff1d1d1d).takeIf { text.readableOver(it) } ?: panel

@Composable
internal fun Modifier.tgIncomingBackdrop(layer: TGIncomingLayer?, url: String? = null, stretch: Boolean = false,
                                         veil: Float = 0f, tilt: State<Offset>? = null): Modifier {
    if (layer == null) return this
    // A changed file or owner must never sample the previous picture during the next request.
    val image = if (url == null) null else key(url) {
        produceState<ImageBitmap?>(null) { value = fetchImage("$url&bubble=1", maxSide = 256) }.value
    }
    SideEffect { layer.source = image?.let { TGIncomingSource(it, stretch, veil, tilt) } }
    return onGloballyPositioned {
        layer.frame = Rect(it.positionInRoot(), Size(it.size.width.toFloat(), it.size.height.toFloat()))
    }
}

/** Clip a common, clean wallpaper to this bubble, then lay the incoming colour or gradient over it.
 * The editor can supply its live gradient directly before a wallpaper file exists. */
@Composable
internal fun Modifier.tgIncomingBubble(layer: TGIncomingLayer, color: Color, brush: Brush?,
                                       preview: (DrawScope.() -> Unit)? = null): Modifier {
    var position by remember { mutableStateOf(Offset.Zero) }
    return onGloballyPositioned { position = it.positionInRoot() }.drawBehind {
        val frame = layer.frame
        val source = layer.source
        drawRect(layer.base)
        if (!frame.isEmpty) clipRect {
            val left = frame.left - position.x
            val top = frame.top - position.y
            if (source != null) {
                val tilt = source.tilt?.value ?: Offset.Zero
                val rect = tgIncomingRect(left, top, frame.width, frame.height,
                    source.image.width, source.image.height, source.stretch, source.tilt != null, tilt.x, tilt.y)
                drawImage(source.image, dstOffset = IntOffset(rect.left.roundToInt(), rect.top.roundToInt()),
                    dstSize = IntSize(rect.width.roundToInt(), rect.height.roundToInt()))
                if (source.veil > 0f) drawRect(layer.base, alpha = source.veil)
            } else if (preview != null) {
                inset(left, top, size.width - frame.width - left, size.height - frame.height - top, preview)
            }
        }
        if (brush == null) drawRect(color.copy(alpha = .9f)) else drawRect(brush.tgFrame(), alpha = .9f)
    }
}
