// Shared by the two chat designs. Always keep the title, origin and exit control outside the page.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Refresh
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
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.DialogWindowProvider
import android.view.WindowManager
import androidx.core.view.WindowCompat
import kotlinx.coroutines.delay
import org.json.JSONObject

@Composable
internal fun TGMiniAppButton(store: TGStore, chat: TGChat, modern: Boolean) {
    val apps = LocalTGMiniApps.current ?: return
    // 5.1: a menu that could not be asked for (a moment without connection) is asked again a few times, instead of
    // the bot's app button staying away until the chat is opened again.
    val menu by produceState(apps.knownMenu(chat.id), apps, chat.id) {
        var wait = 2_000L
        repeat(4) {
            value = apps.menu(chat)
            if (apps.knowsMenu(chat.id)) return@produceState
            delay(wait)
            wait *= 2
        }
    }
    val item = menu ?: return
    val theme = LocalTGTheme.current
    val label = item.text.ifBlank { store.t("Open app") }
    val open = { apps.ask(TGMiniRequest(item.bot, peer = chat.id)) }
    if (!modern) TGButton(label, open, Modifier.fillMaxWidth(), primary = true)
    else Row(Modifier.fillMaxWidth().padding(bottom = 6.dp).clip(RoundedCornerShape(18.dp))
        .background(theme.controlStrong.copy(alpha = 0.12f)).clickable(role = Role.Button, onClick = open)
        .heightIn(min = 40.dp).padding(horizontal = 12.dp), horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush),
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
        if (apps.failed) TGMiniQuestion(apps.store, "Mini app unavailable.", request.title, "Retry", apps::close) {
            apps.retry(theme)
        } else TGMiniQuestion(apps.store, "Open mini app?", request.title, "Open", apps::close, apps.opening) { apps.confirm(theme) }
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
            title = { Text(store.t(title), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush)) },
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
        val view = LocalView.current
        val headerColor = page.header ?: theme.bar
        // 5.1: the keyboard resizes the page on every Android version (below 11 the dialog panned it, hiding the
        // field being typed in), and expanded, the status bar's icons stay readable over the app's header.
        SideEffect {
            (view.parent as? DialogWindowProvider)?.window?.let { window ->
                @Suppress("DEPRECATION")
                window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
                if (page.expanded) WindowCompat.getInsetsController(window, view).isAppearanceLightStatusBars =
                    headerColor.luminance() > 0.5f
            }
        }
        Column(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal))) {
            // 5.1: TalkBack read the area above the sheet as an unnamed button.
            if (!page.expanded) Spacer(Modifier.fillMaxWidth().fillMaxHeight(0.23f)
                .semantics { contentDescription = store.t("Cerrar") }
                .clickable(role = Role.Button, onClick = page::requestClose))
            val radius = if (page.expanded) 0.dp else if (theme.modern) 22.dp else theme.menuRadius.dp
            Column(Modifier.fillMaxSize().clip(RoundedCornerShape(topStart = radius, topEnd = radius))
                .background(page.background ?: theme.background)) {
                // 5.1: expanded, the header's colour goes under the status bar, as in Telegram, instead of a dimmed
                // strip of the chat above the app.
                if (!page.fullscreen) Box(Modifier.fillMaxWidth().background(headerColor)
                    .then(if (page.expanded) Modifier.windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top))
                        else Modifier)) {
                    TGMiniHeader(page)
                }
                val hasActions = page.main != null || page.secondary != null
                val safeBottom = Modifier.windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom))
                Box(Modifier.fillMaxWidth().weight(1f).then(if (hasActions) Modifier else safeBottom)) {
                    TGMiniBrowser(page, Modifier.fillMaxSize())
                    if (page.fullscreen) {
                        val density = LocalDensity.current
                        val status = WindowInsets.safeDrawing.getTop(density)
                        var height by remember { mutableIntStateOf(0) }
                        LaunchedEffect(status, height, density) {
                            page.insets((status / density.density).toInt(), (height / density.density).toInt())
                        }
                        Box(Modifier.fillMaxWidth().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top))
                            .onSizeChanged { height = it.height }) { TGMiniHeader(page) }
                    }
                    if (page.loading || page.sending) {
                        LinearProgressIndicator(Modifier.fillMaxWidth().align(Alignment.TopCenter), color = theme.controlStrong)
                    }
                }
                if (hasActions) {
                    Column(Modifier.fillMaxWidth().background(page.bottom ?: theme.bar).then(safeBottom)) {
                        TGMiniActions(page)
                    }
                }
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
    TGModernMaterial {
        AlertDialog(onDismissRequest = { page.dismissPopup(null) }, containerColor = theme.panel,
            shape = RoundedCornerShape(if (theme.modern) 24.dp else theme.menuRadius.dp),
            title = { Text(page.title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush)) },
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

/** 5.1: as in Telegram, «Close» (or «Back» when the app asks for it) in words, and every other action named in
 *  the menu. The bare «<», «⚙», «↑» and «x» of Clásico did not say what they did. */
@Composable
private fun TGMiniHeader(page: TGMiniPage) {
    val store = page.apps.store
    val theme = LocalTGTheme.current
    val ink = if (page.fullscreen) Color.White else page.header?.let { TGTheme.gradientInk(listOf(it)) }
    val pill = if (page.fullscreen) Modifier.clip(CircleShape).background(Color.Black.copy(alpha = 0.72f)) else Modifier
    var more by remember(page) { mutableStateOf(false) }
    Row(Modifier.fillMaxWidth().background(if (page.fullscreen) Color.Transparent else page.header ?: theme.bar)
        .heightIn(min = 54.dp).padding(horizontal = 8.dp), horizontalArrangement = Arrangement.spacedBy(6.dp),
        verticalAlignment = Alignment.CenterVertically) {
        TextButton(page::goBack, pill.widthIn(max = 132.dp)) {
            if (page.back) Icon(Icons.AutoMirrored.Filled.ArrowBack, null, Modifier.padding(end = 4.dp).size(20.dp),
                tint = ink ?: theme.controlStrong)
            Text(store.t(if (page.back) "Back" else "Close"), maxLines = 1, overflow = TextOverflow.Ellipsis,
                style = theme.style(TGTextStyle.BODY, color = ink ?: theme.controlStrong))
        }
        Column(Modifier.weight(1f).then(pill).padding(horizontal = 8.dp, vertical = 6.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(page.title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = ink ?: theme.title),
                maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(page.origin.removePrefix("https://"), style = theme.style(TGTextStyle.CAPTION, color = ink ?: theme.secondary),
                maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        Box(pill) {
            IconButton({ more = true }) { Icon(Icons.Filled.MoreVert, store.t("More options"), tint = ink ?: theme.controlStrong) }
            TGPlainDropdown(more, { more = false }) {
                if (page.settings) item(store.t("Settings"), Icons.Filled.Settings) { page.pressed("settings_button_pressed") }
                item(store.t("Reload"), Icons.Filled.Refresh, action = page::reload)
                if (page.fullscreen) item(store.t("Minimize"), Icons.Filled.KeyboardArrowDown) { page.fullscreen(false) }
                else item(store.t("Full screen"), Icons.Filled.KeyboardArrowUp) { page.fullscreen(true) }
                if (!page.expanded) item(store.t("Expand"), Icons.Filled.KeyboardArrowUp) {
                    page.expanded = true
                    page.viewport()
                } else if (!page.fullscreen) item(store.t("Minimize"), Icons.Filled.KeyboardArrowDown) {
                    page.expanded = false
                    page.viewport()
                }
                divider()
                item(store.t("Close"), Icons.Filled.Close, action = page::requestClose)
            }
        }
    }
}

@Composable
private fun TGMiniActions(page: TGMiniPage) {
    val main = page.main
    val secondary = page.secondary
    if (main == null && secondary == null) return
    val theme = LocalTGTheme.current
    @Composable fun action(button: TGMiniButton, event: String, modifier: Modifier) {
        val fill = button.background?.let { TGTheme.hex(it) } ?: theme.controlStrong
        val ink = button.foreground?.let(TGTheme::hex)?.takeIf {
            val a = it.luminance() + 0.05f
            val b = fill.luminance() + 0.05f
            maxOf(a, b) / minOf(a, b) >= 4.5f
        } ?: TGTheme.gradientInk(listOf(fill))
        Row(modifier.clip(RoundedCornerShape(if (theme.modern) 14.dp else theme.buttonRadius.dp))
            .alpha(if (button.enabled) 1f else 0.55f).background(fill)
            .clickable(enabled = button.enabled && !page.sending, role = Role.Button) { page.pressAction(event, button) }
            .heightIn(min = 46.dp).padding(horizontal = 10.dp), horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically) {
            if (button.progress) CircularProgressIndicator(Modifier.padding(end = 8.dp).size(18.dp), color = ink, strokeWidth = 2.dp)
            Text(button.text, style = theme.style(TGTextStyle.BODY, bold = true, color = ink),
                textAlign = androidx.compose.ui.text.style.TextAlign.Center, maxLines = 3, overflow = TextOverflow.Ellipsis)
        }
    }
    val actions = listOfNotNull(main?.let { it to "main_button_pressed" }, secondary?.let { it to "secondary_button_pressed" })
        .let { if (secondary?.position == "top" || secondary?.position == "left") it.reversed() else it }
    val modifier = Modifier.fillMaxWidth().background(page.bottom ?: theme.bar).padding(8.dp)
    if (secondary?.position == "top" || secondary?.position == "bottom" ||
        actions.size > 1 && (LocalDensity.current.fontScale > 1.2f || actions.any { it.first.text.length > 16 })) {
        Column(modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
            actions.forEach { (button, event) -> action(button, event, Modifier.fillMaxWidth()) }
        }
    } else Row(modifier, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        actions.forEach { (button, event) -> action(button, event, Modifier.weight(1f)) }
    }
}

internal fun TGStore.botAudience(count: Long): String =
    java.text.NumberFormat.getIntegerInstance(tgLocale(state.value.language)).format(count) + " " + t("monthly users")

/** Telegram's third-party marks precede the name. Never substitute the official checkmark. */
@Composable
internal fun TGVerificationIcon(store: TGStore, document: String?) {
    if (document == null) return
    Box(Modifier.padding(end = 4.dp).semantics(mergeDescendants = true) {
        contentDescription = store.t("Third-party verification")
    }) { TGStickerImage(store, document, "◆", 18.dp) }
}

@Composable
internal fun TGMainAppShortcut(store: TGStore, chat: TGChat, modern: Boolean) {
    val apps = LocalTGMiniApps.current ?: return
    val theme = LocalTGTheme.current
    val action = store.t("Open app")
    val open = { apps.ask(TGMiniRequest(chat.name, peer = chat.id, main = true)) }
    val shape = if (modern) CircleShape else theme.buttonShape
    val fill = theme.controlStrong
    Box(Modifier.padding(horizontal = 4.dp).widthIn(max = 112.dp).heightIn(min = 34.dp)
        .clickable(role = Role.Button, onClickLabel = action, onClick = open), contentAlignment = Alignment.Center) {
        Text(if (modern) store.t("Open").uppercase(tgLocale(store.state.value.language)) else "[" + store.t("Open") + "]",
            style = theme.style(TGTextStyle.CAPTION, bold = true, color = TGTheme.gradientInk(listOf(fill))),
            maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.clip(shape).background(fill)
                .padding(horizontal = 10.dp, vertical = 5.dp))
    }
}
