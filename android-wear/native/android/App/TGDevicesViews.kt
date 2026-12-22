// 4.0 phase 3o: «Dispositivos» (TGDevices.kt) in «Clásico» and «Moderno»: TeleGraph's bar and dashed sections,
// or Material's bar and grouped cards. As native/ios/App/TGDevices.swift's screen.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

/** «Dispositivos»: [close] goes back to Settings. */
@Composable
internal fun TGDevicesScreen(store: TGStore, modern: Boolean, close: () -> Unit) {
    val shell by store.state.collectAsState()
    val devices = remember(shell.account) { TGDevices(store) }
    val state by devices.state.collectAsState()
    LaunchedEffect(devices) { devices.load() }
    if (modern) TGModernDevices(store, devices, state, close) else TGClassicDevices(store, devices, state, close)
    state.question?.let { question ->
        key(question) { TGSettingQuestion(store, modern, question.text, question.danger, question.action) { devices.answered() } }
    }
}

/** «End inactive sessions after»'s choices, under what shows the one in use. */
@Composable
private fun TGDevicesTtlMenu(store: TGStore, devices: TGDevices, state: TGDevices.State, modern: Boolean, open: Boolean,
                             onClose: () -> Unit) {
    val theme = LocalTGTheme.current
    TGModernMaterial {
        DropdownMenu(open, onClose, containerColor = theme.fill(theme.panel),
            shape = if (modern) RoundedCornerShape(12.dp) else theme.buttonShape) {
            devices.dayChoices.forEach { days ->
                val on = days == state.ttl
                DropdownMenuItem({
                    // 5.0.1: Clásico keeps its «✓ » and bold, as the web; Material's trailing check is Moderno's.
                    Text((if (on && !modern) "✓ " else "") + devices.daysLabel(days),
                        style = if (modern) theme.style(TGTextStyle.BODY) else theme.small(0.95f, if (on) theme.strong else theme.text, bold = on))
                }, {
                    onClose()
                    store.launch { devices.setTtl(days) }
                }, trailingIcon = if (on && modern) ({ Icon(Icons.Filled.Check, null, tint = theme.strong) }) else null)
            }
        }
    }
}

// ---- Clásico

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGClassicDevices(store: TGStore, devices: TGDevices, state: TGDevices.State, close: () -> Unit) {
    val theme = LocalTGTheme.current
    var choosing by remember { mutableStateOf(false) }
    val section: @Composable (String, @Composable ColumnScope.() -> Unit) -> Unit = { title, content ->
        Column(Modifier.fillMaxWidth().tgSeparator(theme, "dashed", color = theme.line)
            .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.6f)),
            verticalArrangement = Arrangement.spacedBy(theme.emDp(0.45f))) {
            if (title.isNotEmpty()) Text(title, style = theme.small(0.95f, theme.title, bold = true, brush = theme.titleBrush), modifier = Modifier.semantics { heading() })
            content()
        }
    }
    Box(Modifier.fillMaxSize()) {
        TGBackdrop(store)
        Column(Modifier.fillMaxSize()) {
            TGBar {
                TGSymbolButton("<", store.t("Volver"), close)
                TGBarTitle(store.t("Devices"))
            }
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = theme.emDp(2f))) {
                val failed = state.failed
                if (state.sessions == null && failed != null) item("failed") {
                    // 5.1: a list that could not be read says why and can be asked for again.
                    section("") {
                        Text(failed, style = theme.small(0.9f, theme.danger))
                        TGButton(store.t("Reintentar"), { store.launch { devices.load() } })
                    }
                } else if (state.sessions == null) item("loading") {
                    Box(Modifier.fillMaxWidth().height(120.dp)) { TGEmpty(store.t("Cargando..."), busy = true) }
                } else {
                    item("mine") { section(store.t("This device")) { state.mine.forEach { TGClassicSession(store, devices, it) } } }
                    item("others") {
                        section(store.t("Other sessions")) {
                            if (state.others.isEmpty()) Text(store.t("No other sessions."), style = theme.small(0.9f, theme.muted))
                            else {
                                state.others.forEach { TGClassicSession(store, devices, it) }
                                TGButton(store.t("End all other sessions"), { devices.endOthers() }, danger = true)
                            }
                        }
                    }
                    item("ttl") {
                        section("") {
                            FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f)),
                                verticalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
                                Text(store.t("End inactive sessions after"), style = theme.small(0.95f, theme.text, brush = theme.textBrush),
                                    modifier = Modifier.weight(1f).align(Alignment.CenterVertically))
                                Box {
                                    Box(Modifier.heightIn(min = 44.dp).clip(theme.buttonShape).border(1.dp, theme.line, theme.buttonShape)
                                        .clickable(role = Role.DropdownList, onClickLabel = store.t("End inactive sessions after")) { choosing = true }
                                        .padding(horizontal = theme.emDp(0.5f)), contentAlignment = Alignment.Center) {
                                        Text(devices.daysLabel(state.ttl) + " ▾", style = theme.small(0.95f, theme.text, brush = theme.textBrush))
                                    }
                                    TGDevicesTtlMenu(store, devices, state, modern = false, open = choosing) { choosing = false }
                                }
                            }
                        }
                    }
                    item("scan") {
                        section("") {
                            Text(store.t("Scan the login QR code shown on another device to sign it in with this account."),
                                style = theme.small(0.82f, theme.muted))
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                                TGButton(store.t("Scan QR code"), { store.launch { devices.scan() } }, primary = true)
                                TGButton(store.t("From a photo"), { store.launch { devices.photo() } }, enabled = !state.picking)
                            }
                        }
                    }
                }
            }
        }
    }
}

/** A session's card: its name, where and when, and for the others what they accept and «End session». */
@Composable
private fun TGClassicSession(store: TGStore, devices: TGDevices, session: TGSession) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().padding(vertical = theme.emDp(0.3f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
        Text(session.name.ifEmpty { store.t("Devices") }, style = theme.small(1f, if (session.current) theme.strong else theme.text, bold = true))
        if (session.details.isNotEmpty()) Text(session.details, style = theme.small(0.82f, theme.muted))
        Text(devices.times(session), style = theme.small(0.82f, theme.muted))
        if (!session.current) {
            val toggle: @Composable (String, Boolean, (Boolean) -> Unit) -> Unit = { label, on, change ->
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                    Text(label, style = theme.small(0.95f, theme.text, brush = theme.textBrush), modifier = Modifier.weight(1f))
                    TGToggle(on, label) { change(it) }
                }
            }
            toggle(store.t("Accept calls"), session.calls) { on -> store.launch { devices.flag(session, calls = on) } }
            toggle(store.t("Accept secret chats"), session.secretChats) { on -> store.launch { devices.flag(session, secretChats = on) } }
            TGButton(store.t("End session"), { devices.end(session) }, danger = true)
        }
    }
}

// ---- Moderno

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGModernDevices(store: TGStore, devices: TGDevices, state: TGDevices.State, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var refreshing by remember { mutableStateOf(false) }
    var choosing by remember { mutableStateOf(false) }
    val header: @Composable (String) -> Unit = { text ->
        Text(text, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush),
            modifier = Modifier.padding(start = 16.dp, bottom = 6.dp).semantics { heading() })
    }
    val card: @Composable (@Composable ColumnScope.() -> Unit) -> Unit = { content ->
        Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(theme.panel), content = content)
    }
    val divider: @Composable () -> Unit = { Box(Modifier.padding(start = 16.dp).fillMaxWidth().height(0.5.dp).background(theme.line)) }
    TGModernMaterial {
        Column(Modifier.fillMaxSize().tgBackground(theme)) {
            Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically) {
                IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
                Text(store.t("Devices"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = tgReadableLines(),
                    modifier = Modifier.tgHeading().weight(1f))
            }
            val failed = state.failed
            if (state.sessions == null && failed != null) {
                // 5.1: a list that could not be read says why and can be asked for again.
                Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(failed, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                    androidx.compose.material3.TextButton({ scope.launch { devices.load() } }) {
                        Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                }
                return@Column
            }
            if (state.sessions == null) {
                Row(Modifier.fillMaxSize(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                    CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.size(10.dp))
                    Text(store.t("Cargando..."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                }
                return@Column
            }
            // 5.1: a failed or cancelled refresh left the pull spinner turning for good; it always stops now.
            PullToRefreshBox(refreshing, { scope.launch { refreshing = true; try { devices.load() } finally { refreshing = false } } }, Modifier.fillMaxSize()) {
                LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 32.dp),
                    verticalArrangement = Arrangement.spacedBy(18.dp)) {
                    item("mine") {
                        Column {
                            header(store.t("This device"))
                            card { state.mine.forEachIndexed { index, it -> if (index > 0) divider(); TGModernSession(store, devices, it) } }
                        }
                    }
                    item("others") {
                        Column {
                            header(store.t("Other sessions"))
                            card {
                                if (state.others.isEmpty()) {
                                    Text(store.t("No other sessions."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush),
                                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp))
                                } else state.others.forEachIndexed { index, it -> if (index > 0) divider(); TGModernSession(store, devices, it) }
                            }
                        }
                    }
                    if (state.others.isNotEmpty()) item("end-others") {
                        card {
                            Text(store.t("End all other sessions"), style = theme.style(TGTextStyle.BODY, color = theme.danger),
                                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.Button) { devices.endOthers() }
                                    .padding(horizontal = 16.dp, vertical = 13.dp))
                        }
                    }
                    item("ttl") {
                        card {
                            Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.DropdownList) { choosing = true }
                                .padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                                Text(store.t("End inactive sessions after"), style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                                Spacer(Modifier.width(12.dp))
                                // The menu hangs from the value, as the system's pop-up buttons do.
                                Box {
                                    Text(devices.daysLabel(state.ttl) + " ▾", style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                                    TGDevicesTtlMenu(store, devices, state, modern = true, open = choosing) { choosing = false }
                                }
                            }
                        }
                    }
                    item("scan") {
                        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            card {
                                TGModernDeviceAction(TGModernIcons.QrScan, store.t("Scan QR code")) { store.launch { devices.scan() } }
                                divider()
                                TGModernDeviceAction(TGModernIcons.Photos, store.t("From a photo"), enabled = !state.picking) {
                                    store.launch { devices.photo() }
                                }
                            }
                            Text(store.t("Scan the login QR code shown on another device to sign it in with this account."),
                                style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush), modifier = Modifier.padding(horizontal = 16.dp))
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TGModernDeviceAction(icon: ImageVector, text: String, enabled: Boolean = true, onClick: () -> Unit) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(enabled = enabled, role = Role.Button, onClick = onClick)
        .padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Icon(icon, null, tint = theme.controlStrong, modifier = Modifier.size(22.dp))
        Text(text, style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
    }
}

/** A session in «Moderno»: an icon for its kind of device, its name and details, and for the others two switches. */
@Composable
private fun TGModernSession(store: TGStore, devices: TGDevices, session: TGSession) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Icon(tgDeviceIcon(session), null, tint = theme.controlStrong, modifier = Modifier.size(26.dp))
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(session.name.ifEmpty { store.t("Devices") }, style = theme.style(TGTextStyle.BODY, bold = true))
                if (session.details.isNotEmpty()) Text(session.details, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
            }
        }
        Text(devices.times(session), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
        if (!session.current) {
            val toggle: @Composable (String, Boolean, (Boolean) -> Unit) -> Unit = { label, on, change ->
                Row(Modifier.fillMaxWidth().heightIn(min = 44.dp).toggleable(on, role = Role.Switch, onValueChange = change),
                    verticalAlignment = Alignment.CenterVertically) {
                    Text(label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                    Spacer(Modifier.width(12.dp))
                    Switch(on, null, colors = SwitchDefaults.colors(checkedTrackColor = theme.controlStrong, checkedThumbColor = Color.White,
                        uncheckedTrackColor = theme.secondary.copy(alpha = 0.4f), uncheckedThumbColor = Color.White,
                        uncheckedBorderColor = Color.Transparent))
                }
            }
            toggle(store.t("Accept calls"), session.calls) { on -> store.launch { devices.flag(session, calls = on) } }
            toggle(store.t("Accept secret chats"), session.secretChats) { on -> store.launch { devices.flag(session, secretChats = on) } }
            Text(store.t("End session"), style = theme.style(TGTextStyle.BODY, color = theme.danger),
                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(role = Role.Button) { devices.end(session) }
                    .padding(vertical = 6.dp).semantics { contentDescription = store.t("End session") + ": " + session.name })
        }
    }
}

/** An icon for the kind of device a session runs on. */
private fun tgDeviceIcon(session: TGSession): ImageVector {
    val text = (session.device + " " + session.details).lowercase()
    return when {
        listOf("web", "browser", "chrome", "safari", "firefox").any { it in text } -> TGModernIcons.Web
        "ipad" in text || "tablet" in text -> TGModernIcons.Tablet
        "iphone" in text || "android" in text || "ios" in text -> TGModernIcons.Phone
        "watch" in text -> TGModernIcons.Watch
        listOf("mac", "windows", "linux", "desktop").any { it in text } -> TGModernIcons.Laptop
        else -> TGModernIcons.Desktop
    }
}
