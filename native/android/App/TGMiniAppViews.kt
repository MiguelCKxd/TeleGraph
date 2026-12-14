// Shared by the two chat designs. Always keep the title, origin and exit control outside the page.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.delay
import org.json.JSONObject

@Composable
internal fun TGMiniAppButton(store: TGStore, chat: TGChat, modern: Boolean) {
    val apps = LocalTGMiniApps.current ?: return
    val menu by produceState<TGMiniMenu?>(null, apps, chat.id) { value = apps.menu(chat) }
    val item = menu ?: return
    val theme = LocalTGTheme.current
    val label = item.text.ifBlank { store.t("Open app") }
    val open = { apps.ask(TGMiniRequest(item.bot, peer = chat.id)) }
    if (!modern) TGButton(label, open, Modifier.fillMaxWidth(), primary = true)
    else Row(Modifier.fillMaxWidth().padding(bottom = 6.dp).clip(RoundedCornerShape(18.dp))
        .background(theme.controlStrong.copy(alpha = 0.12f)).clickable(role = Role.Button, onClick = open)
        .heightIn(min = 40.dp).padding(horizontal = 12.dp), horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = theme.controlStrong),
            maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
internal fun TGMiniAppHost(apps: TGMiniApps) {
    val theme = LocalTGTheme.current
    val incoming by pendingMiniAppLink.collectAsState()
    val request = apps.request
    DisposableEffect(apps) { onDispose { apps.dispose() } }
    LaunchedEffect(apps, incoming, request) {
        val link = incoming ?: return@LaunchedEffect
        if (request == null && apps.account != null && pendingMiniAppLink.compareAndSet(link, null)) apps.openLink(link.url)
    }
    if (request == null) return
    val page = apps.page
    if (page == null) {
        TGMiniQuestion(apps.store, "Open mini app?", request.title, "Open", apps::close, apps.opening) { apps.confirm(theme) }
        return
    }
    val closed by apps.store.miniAppClosed.collectAsState()
    LaunchedEffect(page, closed) {
        if (closed == page.session) apps.close()
    }
    LaunchedEffect(page, theme) { page.updateTheme(theme) }
    LaunchedEffect(page) {
        while (apps.active(page)) {
            delay(50_000L)
            apps.prolong(page)
        }
    }
    key(page) { TGMiniSheet(page) }
}

@Composable
private fun TGMiniQuestion(store: TGStore, title: String, detail: String, action: String,
                           cancel: () -> Unit, busy: Boolean = false, accept: () -> Unit) {
    val theme = LocalTGTheme.current
    @Composable fun button(label: String, enabled: Boolean, click: () -> Unit) {
        if (theme.modern) TextButton(click, enabled = enabled) { Text(store.t(label), color = theme.controlStrong) }
        else TGButton(store.t(label), click, enabled = enabled)
    }
    TGModernMaterial {
        AlertDialog(onDismissRequest = cancel, containerColor = theme.panel,
            shape = RoundedCornerShape(if (theme.modern) 24.dp else theme.menuRadius.dp),
            title = { Text(store.t(title), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.strong)) },
            text = {
                Column {
                    Text(detail, style = theme.style(TGTextStyle.BODY), maxLines = 5, overflow = TextOverflow.Ellipsis)
                    if (busy) LinearProgressIndicator(Modifier.fillMaxWidth().padding(top = 12.dp), color = theme.strong)
                }
            },
            confirmButton = { button(action, !busy, accept) },
            dismissButton = { button("Cancelar", true, cancel) })
    }
}

@Composable
private fun TGMiniSheet(page: TGMiniPage) {
    val theme = LocalTGTheme.current
    val store = page.apps.store
    val links = LocalUriHandler.current
    Dialog(onDismissRequest = page::goBack,
        properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        Column(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing)) {
            if (!page.expanded) Spacer(Modifier.fillMaxWidth().fillMaxHeight(0.23f)
                .clickable(onClickLabel = store.t("Cerrar"), onClick = page::requestClose))
            val radius = if (page.expanded) 0.dp else if (theme.modern) 22.dp else theme.menuRadius.dp
            Column(Modifier.fillMaxSize().clip(RoundedCornerShape(topStart = radius, topEnd = radius))
                .background(page.background ?: theme.background)) {
                TGMiniHeader(page)
                Box(Modifier.fillMaxWidth().weight(1f)) {
                    TGMiniBrowser(page, Modifier.fillMaxSize())
                    if (page.loading || page.sending) {
                        LinearProgressIndicator(Modifier.fillMaxWidth().align(Alignment.TopCenter), color = theme.controlStrong)
                    }
                }
                TGMiniActions(page)
            }
        }
        if (page.confirmClose) {
            TGMiniQuestion(store, "Close mini app?", page.title, "Cerrar", { page.confirmClose = false }) {
                page.apps.close()
            }
        } else if (page.popup != null) {
            page.popup?.let { popup -> TGMiniPopup(page, popup) }
        } else page.nextLink?.let { raw ->
            TGMiniQuestion(store, "Open link?", raw, "Open", { page.nextLink = null }) {
                page.nextLink = null
                if (TGMiniAppPolicy.link(raw) != null) page.apps.close()
                runCatching { links.openUri(raw) }
            }
        }
    }
}

@Composable
private fun TGMiniPopup(page: TGMiniPage, data: JSONObject) {
    val theme = LocalTGTheme.current
    val store = page.apps.store
    val buttons = data.optJSONArray("buttons") ?: return
    val options = (0 until buttons.length()).mapNotNull { i ->
        val item = buttons.optJSONObject(i) ?: return@mapNotNull null
        val type = item.optString("type")
        val label = when (type) {
            "close" -> store.t("Close")
            "cancel" -> store.t("Cancelar")
            "ok" -> store.t("Confirm")
            else -> item.optString("text").take(64).ifBlank { store.t("Confirm") }
        }
        TGSystemItem(label, danger = type == "destructive") { page.dismissPopup(item.optString("id")) }
    }
    @Composable fun message() {
        if (data.optString("title").isNotBlank()) {
            Text(data.optString("title").take(64), style = theme.style(TGTextStyle.BODY, bold = true))
        }
        Text(data.optString("message"), style = theme.style(TGTextStyle.BODY))
    }
    if (theme.systemMenus) {
        // Selection and outside dismissal have different payloads. Emit exactly one of them.
        TGSystemDialog(page.title, { page.dismissPopup(null) }) {
            TGSystemList(listOfNotNull(
                data.optString("title").take(64).takeIf { it.isNotBlank() }?.let { TGSystemItem(it, enabled = false) {} },
                TGSystemItem(data.optString("message"), enabled = false) {}
            ) + options, Modifier.fillMaxWidth())
        }
        return
    }
    TGModernMaterial {
        AlertDialog(onDismissRequest = { page.dismissPopup(null) }, containerColor = theme.panel,
            shape = RoundedCornerShape(if (theme.modern) 24.dp else theme.menuRadius.dp),
            title = { Text(page.title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.strong)) },
            text = { Column { message() } },
            confirmButton = {
                Column(horizontalAlignment = Alignment.End) {
                    options.forEach { option ->
                        if (theme.modern) TextButton(option.action) {
                            Text(option.text, color = if (option.danger) theme.danger else theme.controlStrong)
                        } else TGButton(option.text, option.action, danger = option.danger)
                    }
                }
            })
    }
}

@Composable
private fun TGMiniHeader(page: TGMiniPage) {
    val store = page.apps.store
    val theme = LocalTGTheme.current
    val ink = page.header?.let { TGTheme.gradientInk(listOf(it)) }
    @Composable fun action(symbol: String, icon: ImageVector, label: String, click: () -> Unit) {
        if (theme.modern) IconButton(click) { Icon(icon, store.t(label), tint = ink ?: theme.controlStrong) }
        else CompositionLocalProvider(LocalTGTheme provides if (ink == null) theme else theme.copy(
            presentation = theme.presentation.copy(controlColor = ink))) {
            TGSymbolButton(symbol, store.t(label), click)
        }
    }
    Row(Modifier.fillMaxWidth().background(page.header ?: theme.bar).heightIn(min = 54.dp).padding(horizontal = 4.dp),
        verticalAlignment = Alignment.CenterVertically) {
        if (page.back) action("<", Icons.AutoMirrored.Filled.ArrowBack, "Volver", page::goBack)
        Column(Modifier.weight(1f).padding(horizontal = 8.dp, vertical = 6.dp)) {
            Text(page.title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = ink ?: theme.strong),
                maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(page.origin.removePrefix("https://"), style = theme.style(TGTextStyle.CAPTION, color = ink ?: theme.secondary),
                maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        if (page.settings) action("⚙", Icons.Filled.Settings, "Ajustes") { page.pressed("settings_button_pressed") }
        if (!page.expanded) action("↑", Icons.Filled.KeyboardArrowUp, "Expand") {
            page.expanded = true
            page.viewport()
        }
        action("x", Icons.Filled.Close, "Cerrar", page::requestClose)
    }
}

@Composable
private fun TGMiniActions(page: TGMiniPage) {
    val main = page.main
    val secondary = page.secondary
    if (main == null && secondary == null) return
    val theme = LocalTGTheme.current
    @Composable fun action(button: TGMiniButton, event: String, modifier: Modifier) {
        val ink = button.foreground?.let { TGTheme.hex(it) } ?: theme.background
        val fill = button.background?.let { TGTheme.hex(it) } ?: theme.controlStrong
        Row(modifier.clip(RoundedCornerShape(if (theme.modern) 14.dp else theme.buttonRadius.dp))
            .alpha(if (button.enabled) 1f else 0.55f).background(fill)
            .clickable(enabled = button.enabled && !page.sending, role = Role.Button) { page.pressed(event) }
            .heightIn(min = 46.dp).padding(horizontal = 10.dp), horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically) {
            if (button.progress) CircularProgressIndicator(Modifier.padding(end = 8.dp).size(18.dp), color = ink, strokeWidth = 2.dp)
            Text(button.text, style = theme.style(TGTextStyle.BODY, bold = true, color = ink),
                maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
    val actions = listOfNotNull(main?.let { it to "main_button_pressed" }, secondary?.let { it to "secondary_button_pressed" })
        .let { if (secondary?.position == "top" || secondary?.position == "left") it.reversed() else it }
    val modifier = Modifier.fillMaxWidth().background(page.bottom ?: theme.bar).padding(8.dp)
    if (secondary?.position == "top" || secondary?.position == "bottom") {
        Column(modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
            actions.forEach { (button, event) -> action(button, event, Modifier.fillMaxWidth()) }
        }
    } else Row(modifier, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        actions.forEach { (button, event) -> action(button, event, Modifier.weight(1f)) }
    }
}
