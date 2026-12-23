// 4.0.1: the bottom tabs («Pestañas inferiores», a native option) of Clásico and Moderno: the chats and the
// screens the list's menu opened, each the base of its own layers. Moderno: a floating bar that imitates
// Telegram's Liquid Glass on iOS 26 (translucent, with its light edge and shadow); Clásico: a terminal line,
// «[Chats]  Contactos  Ajustes». As TGWide.swift's TGTabBar on iOS.
package org.tgas.nativeui

import androidx.compose.ui.semantics.onLongClick
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.platform.LocalLayoutDirection
import android.os.Build
import androidx.compose.runtime.Stable
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.runtime.collectAsState
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.withLock
import androidx.compose.material.icons.filled.Check
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.layout.boundsInRoot
import androidx.compose.ui.graphics.BlurEffect
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.layer.GraphicsLayer
import androidx.compose.ui.graphics.layer.drawLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.ui.input.pointer.PointerEventPass
import kotlin.math.abs
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.IntOffset
import kotlin.math.roundToInt
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

enum class TGTab(
    /** The tab's name, a key the list's menu already translated. */
    val label: String,
) {
    Chats("Chats"), Contacts("Contactos"), Calls("Calls"), Stories("Stories"), News("Noticias"), Settings("Ajustes");

    companion object {
        fun ordered(keys: String): List<TGTab> = if (keys.isBlank()) emptyList() else
            keys.split(',').mapNotNull { key -> entries.firstOrNull { it.name.equals(key, ignoreCase = true) } }.distinct()

        /** The tabs [store] offers, in Telegram's order with Settings last; none when the option is off. */
        fun shown(store: TGStore, theme: TGTheme): List<TGTab> = if (!theme.tabBar) emptyList() else buildList {
            add(Chats)
            add(Contacts)
            if (store.calls.historyOn) add(Calls)
            if ("stories" !in store.state.value.featuresOff) add(Stories)
            add(News)
            add(Settings)
        }.let { available ->
            val custom = ordered(theme.presentation.tabOrder)
            if (custom.isEmpty()) available else custom.filter { it in available }
        }.filter { it.name !in TGHiddenTabs.names }.let { tabs ->
            // A single tab has no bar. Keep its destination available from the list's menu.
            if (tabs.size == 1 && Chats !in tabs) emptyList() else tabs
        }
    }
}

/** 4.0.2: the bottom tabs hidden with «Hide tab» (held on the tab, as Telegram), kept on this device. */
object TGHiddenTabs {
    var names by mutableStateOf(emptySet<String>())
        private set
    private var prefs: android.content.SharedPreferences? = null

    fun load(context: android.content.Context) {
        if (prefs != null) return
        prefs = context.getSharedPreferences("tg.tabs", android.content.Context.MODE_PRIVATE)
        names = prefs?.getStringSet("hidden", emptySet()).orEmpty().toSet()
    }

    fun set(next: Set<String>) {
        names = next
        prefs?.edit()?.putStringSet("hidden", next)?.apply()
    }
}

/** 4.0.2: «Actualizar» or a section («added», «for_you») chosen from the held «News» tab. */
val tgNewsCommands = kotlinx.coroutines.flow.MutableSharedFlow<String>(extraBufferCapacity = 4)

/** What a floating header covers of a list that scrolls under it (Moderno's transparent mode), as its first padding. */
val LocalTGTopInset = compositionLocalOf { 0.dp }

/** 4.0.1: Moderno's glass, imitated: the panel partly clear (enough to read over the rows, since Compose cannot
 *  blur what lies behind a view), lighter at the top, with a thin bright edge and a soft shadow. */
@Composable
fun Modifier.tgGlass(theme: TGTheme, shape: androidx.compose.ui.graphics.Shape, backdrop: TGGlassBackdrop? = null,
                     clear: Boolean = theme.transparent): Modifier =
    shadow(14.dp, shape, ambientColor = Color.Black.copy(alpha = 0.25f), spotColor = Color.Black.copy(alpha = 0.25f))
        .clip(shape)
        // With a blurred backdrop under it the tint can be clearer.
        .then(if (clear) Modifier.tgGlassBlur(backdrop, theme.background) else Modifier)
        .background(theme.panel.copy(alpha = if (!clear) 0.9f else if (backdrop != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) 0.55f else 0.82f))
        .background(Brush.verticalGradient(listOf(Color.White.copy(alpha = 0.10f), Color.Transparent)))
        .border(0.6.dp, Brush.verticalGradient(listOf(Color.White.copy(alpha = 0.35f), theme.line.copy(alpha = 0.25f))), shape)

/** The screen is a bottom tab's base: its «<» (Clásico) or arrow (Moderno) is left out. */
val LocalTGTabRoot = staticCompositionLocalOf { false }

/** What the tab bar covers of a list that scrolls under it (Moderno's transparent mode), as its last padding. */
val LocalTGTabInset = compositionLocalOf { 0.dp }

private fun TGTab.icon(): ImageVector = when (this) {
    TGTab.Chats -> TGModernIcons.Chat
    TGTab.Contacts -> Icons.Filled.Person
    TGTab.Calls -> TGModernIcons.Call
    TGTab.Stories -> TGModernIcons.Stories
    TGTab.News -> TGModernIcons.News
    TGTab.Settings -> Icons.Filled.Settings
}

/** Long-press actions are identical in both layouts. Only the presentation differs. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGTabMenu(store: TGStore, tab: TGTab, open: Boolean, close: () -> Unit, choose: (TGTab) -> Unit, chosen: TGTab,
                      classic: Boolean = false, editFolders: () -> Unit) {
    val theme = LocalTGTheme.current
    if (!classic) {
        androidx.compose.material3.DropdownMenu(open, close, containerColor = theme.fill(theme.panel)) {
            TGTabItems(store, tab, choose, chosen, editFolders, classic = false) { run -> close(); run() }
        }
        return
    }
    if (!open) return
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val scope = rememberCoroutineScope()
    var closing by remember { mutableStateOf(false) }
    fun pick(run: () -> Unit) {
        if (closing) return
        closing = true
        scope.launch {
            try {
                sheet.hide()
                close()
                run()
            } finally {
                closing = false
            }
        }
    }
    TGSheet(close, sheet, store.t(tab.label)) {
        Column(Modifier.verticalScroll(rememberScrollState())) {
            TGTabItems(store, tab, choose, chosen, editFolders, classic = true, pick = ::pick)
            TGSheetItem(store.t("Cancelar")) { pick {} }
        }
    }
}

/** Emoji equivalence, never account labels or photos. The store drops this map at lock/account changes. */
private class TGMenuEmojiCache {
    val answers = LinkedHashMap<String, String>()
    val lock = kotlinx.coroutines.sync.Mutex()
}

@Composable
private fun menuEmoji(store: TGStore, status: TGEmojiStatus?): String {
    val active = status?.active() ?: return ""
    val owner by store.rememberShell { if (it.locked || it.asciiText) null else it.account }
    val current = owner ?: return ""
    val cache = remember(store, current) { store.tabModel("menu_emoji") { TGMenuEmojiCache() } }
    return androidx.compose.runtime.key(active, current) {
        val equivalent by androidx.compose.runtime.produceState(cache.answers[active.id].orEmpty()) {
            fun valid() = store.state.value.let { !it.locked && it.account == current && !it.asciiText }
            try {
                value = cache.lock.withLock {
                    if (!valid()) return@withLock ""
                    cache.answers[active.id] ?: run {
                        val row = store.client.forAccount(current).callOnce("telegram_panel",
                            mapOf("account" to current, "page" to "account_emoji",
                                "args" to org.json.JSONObject().put("id", active.id))) as? org.json.JSONObject
                        if (!valid() || row == null) return@withLock ""
                        val text = (row.opt("emoji") as? String).orEmpty().trim()
                        if (cache.answers.size >= 64) cache.answers.remove(cache.answers.keys.first())
                        cache.answers[active.id] = text
                        text
                    }
                }
                active.until?.let {
                    kotlinx.coroutines.delay((it * 1000 - System.currentTimeMillis()).coerceAtLeast(0))
                    value = ""
                }
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                value = ""
            }
        }
        equivalent
    }
}

/** Measure the status before the alias. Neither it nor the number should disappear behind ellipsis. */
@Composable
internal fun TGMenuAccountLabel(store: TGStore, account: TGAccount, fullName: String,
                                modifier: Modifier = Modifier, classic: Boolean = false) {
    val theme = LocalTGTheme.current
    val mode = theme.presentation.accountMenuStatus
    // Resolve public status documents through the active session only. Inactive windows cannot fetch media.
    val owner by store.rememberShell { if (it.locked) null else it.account }
    val badge = if (mode == "unicode" || mode == "photo") null else account.emojiStatus
    val emoji = if (mode == "unicode") menuEmoji(store, account.emojiStatus) else ""
    val number = if (account.alias.isEmpty()) "" else " (" + account.label.ifEmpty { "…" } + ")"
    val style = theme.style(TGTextStyle.BODY, color = if (classic) theme.control else theme.text)
    Column(modifier, horizontalAlignment = theme.presentation.menuAlign.horizontal) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            val prefix = if (classic && theme.decorated) "> " else ""
            Text(prefix + fullName.removeSuffix(number), style = style, maxLines = 1,
                modifier = Modifier.weight(1f, fill = false), overflow = TextOverflow.Ellipsis)
            if (badge != null && owner != null) TGInlineLabel(store, "", status = badge, account = owner, style = style,
                maxLines = 1, matchEmojiSize = true)
            if (emoji.isNotEmpty()) Text(" $emoji", style = style, maxLines = 1)
        }
        if (number.isNotEmpty()) Text(number.trim(), style = theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush),
            maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun TGTabItems(store: TGStore, tab: TGTab, choose: (TGTab) -> Unit, chosen: TGTab, editFolders: () -> Unit,
                       classic: Boolean, pick: (() -> Unit) -> Unit) {
    val theme = LocalTGTheme.current
    val t = store::t
    val go: (TGTab) -> Unit = { if (it != chosen) choose(it) }
    @Composable
    fun divider() {
        HorizontalDivider(modifier = if (classic) Modifier.padding(vertical = theme.emDp(0.3f)) else Modifier,
            color = theme.line)
    }
    @Composable
    fun item(text: String, on: Boolean = false, danger: Boolean = false, note: String? = null, account: TGAccount? = null, run: () -> Unit) {
        if (classic) {
            val label = (if (on) "✓ " else "") + text + (note?.let { " ($it)" } ?: "")
            if (account == null) TGSheetItem(label, danger) { pick(run) }
            else TGSheetItem(label, danger, store, emptyList(), account) { pick(run) }
            return
        }
        androidx.compose.material3.DropdownMenuItem(
            text = {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (account != null) TGMenuAccountLabel(store, account, text, Modifier.weight(1f, fill = false))
                    else Text(text, style = theme.style(TGTextStyle.BODY, color = if (danger) theme.danger else theme.text),
                        modifier = Modifier.weight(1f, fill = false), maxLines = 1, overflow = TextOverflow.Ellipsis)
                    note?.let { Text("  $it", style = theme.style(TGTextStyle.CAPTION, color = theme.muted)) }
                }
            },
            leadingIcon = if (account == null) null else ({ TGAccountPortrait(store, account.key, 0, 30) }),
            trailingIcon = if (on) ({ Icon(Icons.Filled.Check, null, tint = theme.strong) }) else null,
            onClick = { pick(run) },
        )
    }
    when (tab) {
        TGTab.Chats -> {
            val state = store.chats.state.collectAsState().value
            item(t("Edit folders"), run = editFolders)
            divider()
            val badges = remember(state.folders, state.chats, state.archived) { tgFolderBadges(state) }
            state.folderIds.forEach { id ->
                val folder = state.folders.firstOrNull { it.id == id }
                val count = folder?.let { badges[it.id] }?.count ?: 0
                item(folder?.title ?: t("Todos los chats"), on = state.folder == id, note = count.takeIf { it > 0 }?.toString()) {
                    go(TGTab.Chats); store.chats.selectFolder(id)
                }
            }
        }
        TGTab.Contacts -> item(t("Add contact")) {
            go(TGTab.Contacts); store.contacts.show(TGContactForm.Contact(null, "", "", "", adding = true))
        }
        TGTab.Calls -> if (store.calls.featureOn) item(t("New call")) {
            store.tabModel("calls") { TGCallHistory(store) }.picking(true)
            go(TGTab.Calls)
        }
        TGTab.News -> {
            item(t("Actualizar")) { go(TGTab.News); tgNewsCommands.tryEmit("refresh") }
            divider()
            TGNews.SECTIONS.forEach { (key, label) -> item(t(label)) { go(TGTab.News); tgNewsCommands.tryEmit(key) } }
            divider()
            // 4.3: Telegram's News settings, from the tab as in the original Android app.
            item(t("News settings")) { go(TGTab.News); store.openNewsSettings() }
        }
        TGTab.Settings -> {
            // 5.1: a failure (the core restarting, an error of its own) was thrown out of the store's scope and closed
            // the app; the core's own text is shown instead, as Settings › Account does.
            item(t("Añadir cuenta")) {
                store.launch {
                    runCatching { store.client.api.accountAdd() }.onFailure { error ->
                        if (error is kotlinx.coroutines.CancellationException) throw error
                        (error as? TGClientError.Core)?.message?.let(store::showToast)
                    }
                }
            }
            val accounts by store.rememberShell { if (it.locked) emptyList() else it.accounts }
            if (!classic || accounts.isNotEmpty()) divider()
            accounts.forEach { account ->
                androidx.compose.runtime.key(account.key) {
                    item(tgAccountName(account), on = account.current, account = account) {
                        if (!account.current) store.launch { store.switchKeepingPlace(account) }
                    }
                }
            }
        }
        TGTab.Stories -> {}
    }
    // The iOS sheet groups the restore actions separately. Keep the existing dropdown dividers.
    if (classic && tab != TGTab.Stories && TGHiddenTabs.names.isNotEmpty()) divider()
    if (TGTab.Chats.name in TGHiddenTabs.names) item(t("Chats")) {
        TGHiddenTabs.set(TGHiddenTabs.names - TGTab.Chats.name)
        go(TGTab.Chats)
    }
    if (TGHiddenTabs.names.isNotEmpty()) item(t("Show hidden tabs")) { TGHiddenTabs.set(emptySet()) }
    if (!classic || tab != TGTab.Stories || TGHiddenTabs.names.isNotEmpty()) divider()
    item(t("Hide tab"), danger = true) {
        // The open tab hidden (Chats too): the next one still on the bar, as on the iPhone.
        if (chosen == tab) choose(TGTab.shown(store, theme).firstOrNull { it != tab } ?: TGTab.Chats)
        TGHiddenTabs.set(TGHiddenTabs.names + tab.name)
    }
}

/** Only the Chats tab owns this counter. Keep the two original layouts for Automatic. */
@Composable
private fun TGTabCounter(theme: TGTheme, count: String, modern: Boolean, modifier: Modifier) {
    val ui = theme.presentation
    val shape = ui.tabBadgeShape
    val ink = ui.tabBadgeTextColor ?: if (shape == "number") theme.text else theme.background
    val inkBrush = theme.brush("p:tab_badge_text_color")
    val fill = ui.tabBadgeColor ?: if (modern) theme.modernBadge else theme.strong
    val fillBrush = theme.brush("p:tab_badge_color")
    val font = if (modern) theme.style(TGTextStyle.CAPTION, bold = true, color = ink, brush = inkBrush)
        .copy(fontSize = 10.sp) else theme.small(.6f, ink, bold = true, brush = inkBrush)
    val counter = when (shape) {
        "number" -> modifier
        "auto" -> if (modern) modifier.widthIn(min = 17.dp).clip(CircleShape)
            .tgFill(fill, fillBrush).padding(horizontal = 4.dp)
            else modifier.tgFill(fill, fillBrush).padding(horizontal = 3.dp)
        else -> {
            val bounds = modifier.widthIn(min = 16.dp).heightIn(min = 16.dp)
            when (shape) {
                "capsule" -> bounds.clip(CircleShape)
                "rounded" -> bounds.clip(RoundedCornerShape(4.dp))
                else -> bounds
            }.tgFill(fill, fillBrush).padding(horizontal = if (shape == "capsule") 4.dp else 2.dp)
        }
    }
    Box(counter, contentAlignment = if (shape == "auto") Alignment.TopStart else Alignment.Center) {
        Text(count, style = font, maxLines = 1, softWrap = false)
    }
}

@Composable
fun TGTabBar(store: TGStore, tabs: List<TGTab>, chosen: TGTab, unread: Int, modern: Boolean,
             modifier: Modifier = Modifier, choose: (TGTab) -> Unit) {
    val base = LocalTGTheme.current
    val look = base.presentation
    val tint = when (look.tabStyle) {
        "telegram" -> if (base.dark) Color(0xFF3C99FF) else Color(0xFF007AFF)
        "custom" -> look.tabColor ?: base.strong
        else -> base.strong
    }
    val chosenBrush = when {
        look.tabStyle == "telegram" -> null
        look.tabStyle == "custom" && look.tabColor != null -> base.brush("p:tab_color")
        else -> base.accentPaint?.brush
    }
    val theme = if (tint == base.strong) base else base.copy(strong = tgReadable(tint, base.panel))
    val haptic = LocalHapticFeedback.current
    val tap: (TGTab) -> Unit = {
        if (theme.haptics) haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
        choose(it)
    }
    val count: (TGTab) -> String? = { if (it == TGTab.Chats && unread > 0) (if (unread > 99) "99+" else unread.toString()) else null }
    // 4.0.2: the tab whose menu is open (held still).
    var menu by remember { mutableStateOf<TGTab?>(null) }
    val context = androidx.compose.ui.platform.LocalContext.current
    LaunchedEffect(Unit) { TGHiddenTabs.load(context) }
    // 4.1: «Noticias» starts loading in the background, so it is ready when opened.
    // 5.1: only the account: the whole state recomposed the bar on every toast, connection or busy change.
    val account by store.rememberShell { it.account }
    var editing by remember(account) { mutableStateOf(false) }
    if (editing) TGFoldersScreen(store, modern) { editing = false }
    LaunchedEffect(account, TGTab.News in tabs) {
        if (account == null || TGTab.News !in tabs) return@LaunchedEffect
        kotlinx.coroutines.delay(1500)
        TGNews.warm(store)
    }
    val hold: (TGTab) -> Unit = {
        if (theme.haptics) haptic.performHapticFeedback(HapticFeedbackType.LongPress)
        menu = it
    }
    if (modern) {
        val shape = RoundedCornerShape(percent = 50)
        val density = LocalDensity.current
        // 4.0.2: the drop. A finger held and moved along the bar carries a drop of glass that lights the tab under it
        // (with a tick); letting go chooses that tab. A tap still chooses at once.
        var width by remember { mutableIntStateOf(0) }
        var height by remember { mutableIntStateOf(0) }
        var finger by remember { mutableStateOf<Float?>(null) }
        var over by remember { mutableStateOf<TGTab?>(null) }
        // 5.0.1: the row runs right to left in Arabic, Hebrew or Persian; a finger's x maps to the mirrored slot.
        val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
        fun tabAt(x: Float): TGTab? {
            if (width <= 0 || tabs.isEmpty()) return null
            val slot = (x / width * tabs.size).toInt().coerceIn(0, tabs.size - 1)
            return tabs[if (rtl) tabs.size - 1 - slot else slot]
        }
        val lit = over ?: chosen
        Box(modifier.padding(horizontal = if (tabs.size > 4) 12.dp else 24.dp, vertical = 6.dp).fillMaxWidth()) {
        Row(
            Modifier
                .fillMaxWidth()
                .tgGlass(theme, shape, LocalTGGlassBackdrop.current, clear = theme.transparent || look.tabStyle == "telegram")
                .padding(4.dp)
                .onSizeChanged { width = it.width; height = it.height }
                // 5.1: restarted with the chosen tab too: it kept the one chosen when it began, so after a tap on another
                // tab, sliding back to the first and letting go did nothing (it was still «the chosen one»).
                .pointerInput(tabs, rtl, chosen, look.longPressMs) {
                    // 4.0.2: the drop lifts when the finger slides along the bar, or when it holds a tab still for a
                    // quarter of a second (as iOS's own glass bar); from then on the bar keeps the finger, so the tab
                    // under it does not take the release as a tap.
                    awaitEachGesture {
                        val down = awaitFirstDown(requireUnconsumed = false)
                        val slop = viewConfiguration.touchSlop
                        var x = down.position.x
                        // Default: lift at 250 ms, menu at 450 ms. Keep both phases for a custom hold.
                        val holdMillis = if (look.longPressMs == 0) 450L else viewConfiguration.longPressTimeoutMillis
                        val lift = holdMillis * 5 / 9
                        val lifted = withTimeoutOrNull(lift) {
                            while (true) {
                                val change = awaitPointerEvent(PointerEventPass.Initial).changes
                                    .firstOrNull { it.id == down.id } ?: return@withTimeoutOrNull false
                                if (!change.pressed) return@withTimeoutOrNull false
                                val dx = change.position.x - down.position.x
                                val dy = change.position.y - down.position.y
                                x = change.position.x
                                if (abs(dx) > slop && abs(dx) > abs(dy)) return@withTimeoutOrNull true
                                if (abs(dy) > slop) return@withTimeoutOrNull false
                            }
                            @Suppress("UNREACHABLE_CODE") false
                        } ?: true
                        if (!lifted) return@awaitEachGesture
                        // 4.0.2: held still a little longer, the tab opens its menu (as Telegram); moved, the drop
                        // follows the finger.
                        if (abs(x - down.position.x) <= slop) {
                            var still = true
                            val left = withTimeoutOrNull(holdMillis - lift) {
                                while (true) {
                                    val change = awaitPointerEvent(PointerEventPass.Initial).changes
                                        .firstOrNull { it.id == down.id } ?: return@withTimeoutOrNull true
                                    if (!change.pressed) return@withTimeoutOrNull true
                                    x = change.position.x
                                    if (abs(x - down.position.x) > slop) { still = false; return@withTimeoutOrNull false }
                                }
                                @Suppress("UNREACHABLE_CODE") false
                            }
                            if (left == true) return@awaitEachGesture
                            if (still) {
                                tabAt(down.position.x)?.let(hold)
                                // The finger is the menu's now: the tab under it does not take the release as a tap.
                                while (true) {
                                    val change = awaitPointerEvent(PointerEventPass.Initial).changes
                                        .firstOrNull { it.id == down.id } ?: return@awaitEachGesture
                                    change.consume()
                                    if (!change.pressed) return@awaitEachGesture
                                }
                            }
                        }
                        fun follow(at: Float) {
                            val clamped = at.coerceIn(0f, width.toFloat())
                            finger = clamped
                            val now = tabAt(clamped)
                            if (now != over) {
                                over = now
                                if (theme.haptics) haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                            }
                        }
                        try {
                            follow(x)
                            while (true) {
                                val change = awaitPointerEvent(PointerEventPass.Initial).changes
                                    .singleOrNull() ?: return@awaitEachGesture
                                if (change.id != down.id || change.isConsumed) return@awaitEachGesture
                                change.consume()
                                if (!change.pressed) {
                                    over?.let { if (it != chosen) choose(it) }
                                    return@awaitEachGesture
                                }
                                follow(change.position.x)
                            }
                        } finally {
                            // A tab change or pointer cancellation can end input without an UP.
                            finger = null
                            over = null
                        }
                    }
                },
        ) {
            // 5.1: keyed by tab, so hiding one does not hand its highlight's animation (and press state) to its neighbour.
            tabs.forEach { tab -> key(tab) {
                val selected = tab == lit
                val pill by animateColorAsState(if (selected) theme.text.copy(alpha = 0.1f) else Color.Transparent, theme.spring(), label = "pill")
                Column(
                    Modifier.weight(1f).heightIn(min = 52.dp).clip(shape).drawBehind { drawRect(pill) }
                        .clickable(remember { MutableInteractionSource() }, null, role = Role.Tab) { tap(tab) }
                        .semantics(mergeDescendants = true) {
                            this.selected = selected
                            if (!look.tabLabels) contentDescription = store.t(tab.label)
                            count(tab)?.let { stateDescription = it }
                            // 5.0.1: TalkBack reaches the tab's menu (the bar's hold is a pointer gesture it can't make).
                            onLongClick(store.t("More options")) { hold(tab); true }
                        },
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.Center,
                ) {
                    Box {
                        TGTabMenu(store, tab, menu == tab, { menu = null }, choose, chosen) { editing = true }
                        if (tab == TGTab.Settings && account != null) {
                            // 4.1: «Settings» shows the account's photo, or Telegram's default one (its initials on its
                            // colour), as Telegram's bar (ringed when chosen).
                            Box(Modifier.size(26.dp).clip(CircleShape)
                                .then(if (selected) Modifier.border(1.5.dp, theme.strong, CircleShape) else Modifier)) {
                                TGAccountAvatar(store, 26.dp)
                            }
                        } else {
                            Icon(tab.icon(), null, tint = if (selected) theme.strong else theme.text,
                                modifier = Modifier.size(24.dp).tgGlyph(if (selected) chosenBrush else theme.textBrush))
                        }
                        count(tab)?.let {
                            TGTabCounter(theme, it, modern = true,
                                modifier = Modifier.align(Alignment.TopEnd).offset(x = 12.dp, y = (-5).dp))
                        }
                    }
                    if (look.tabLabels) Text(store.t(tab.label), style = theme.style(TGTextStyle.CAPTION, bold = true,
                        color = if (selected) theme.strong else theme.text, brush = if (selected) chosenBrush else theme.textBrush).copy(fontSize = 10.sp),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            } }
        }
        // The drop: a little larger than a tab, over the bar, following the finger.
        val dragging by remember { derivedStateOf { finger != null } }
        if (dragging && width > 0 && height > 0) {
            val tab = width.toFloat() / tabs.size
            // 4.0.2: a lens larger than the bar, as the system's own glass: it stands out above, below and at the ends.
            val dropWidth = minOf(tab * 1.45f, width * 0.6f)
            val dropHeight = height * 1.55f
            val inset = with(density) { 4.dp.toPx() }
            val spill = with(density) { 14.dp.toPx() }
            Box(
                Modifier
                    .offset {
                        val left = ((finger ?: 0f) - dropWidth / 2).coerceIn(-spill, width - dropWidth + spill)
                        // Pointer X is physical, whereas offset() counts from the start edge.
                        val start = if (rtl) width - left - dropWidth else left
                        IntOffset((inset + start).roundToInt(), (inset + (height - dropHeight) / 2).roundToInt())
                    }
                    .size(with(density) { dropWidth.toDp() }, with(density) { dropHeight.toDp() })
                    // Clear glass: the tab under it shows through, with a bright rim and a faint sheen.
                    .shadow(6.dp, shape, ambientColor = Color.Black.copy(alpha = 0.25f), spotColor = Color.Black.copy(alpha = 0.25f))
                    .background(Brush.verticalGradient(listOf(Color.White.copy(alpha = 0.16f), Color.White.copy(alpha = 0.04f))), shape)
                    .border(1.dp, Brush.verticalGradient(listOf(Color.White.copy(alpha = 0.45f), Color.White.copy(alpha = 0.12f))), shape),
            )
        }
        }
    } else {
        // 4.1: Clásico's bar, cleaner and aligned: every tab the same width, its symbol over its name, the chosen one
        // marked by a line above it and in the strong colour; the unread count in a small box by the symbol, as the
        // list's own counts. Nothing changes width when the tab changes, so the names never move.
        Row(
            modifier.fillMaxWidth()
                .background(if (theme.translucent) theme.background.copy(alpha = 0.9f) else theme.background)
                .drawBehind { drawLine(theme.line, Offset(0f, 0f), Offset(size.width, 0f), 1.dp.toPx()) }
                .padding(start = 6.dp, end = 6.dp, top = 6.dp, bottom = 4.dp),
        ) {
            tabs.forEach { tab ->
                val selected = tab == chosen
                val tint = if (selected) theme.strong else theme.secondary
                Box(
                    Modifier.weight(1f).heightIn(min = 52.dp)
                        .drawBehind {
                            if (selected) {
                                val inset = 12.dp.toPx()
                                val from = Offset(inset, -6.dp.toPx())
                                val to = Offset(size.width - inset, -6.dp.toPx())
                                if (chosenBrush != null) drawLine(chosenBrush.tgFrame(), from, to, 2.dp.toPx())
                                else drawLine(theme.strong, from, to, 2.dp.toPx())
                            }
                        }
                        .combinedClickable(role = Role.Tab, onLongClick = { hold(tab) }) { tap(tab) }
                        .semantics(mergeDescendants = true) {
                            this.selected = selected
                            contentDescription = store.t(tab.label)
                            count(tab)?.let { stateDescription = it }
                        },
                    contentAlignment = Alignment.Center,
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Box {
                            Icon(tab.icon(), null, tint = tint, modifier = Modifier.size(22.dp).tgGlyph(if (selected) chosenBrush else theme.secondaryBrush))
                            count(tab)?.let {
                                TGTabCounter(theme, it, modern = false,
                                    modifier = Modifier.align(Alignment.TopEnd).offset(x = 14.dp, y = (-4).dp))
                            }
                        }
                        Spacer(Modifier.size(5.dp))
                        if (look.tabLabels) Text(store.t(tab.label), style = theme.small(0.68f, tint, bold = selected, brush = if (selected) chosenBrush else theme.secondaryBrush),
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    TGTabMenu(store, tab, menu == tab, { menu = null }, choose, chosen, classic = true) { editing = true }
                }
            }
        }
    }
}

/** The space a bar of [modern] takes, for what sits above it (the floating button, a list's last row). */
fun tgTabBarHeight(modern: Boolean): Dp = if (modern) 72.dp else 62.dp

/** 4.0.2: the room a shown bar takes: its measured height (a larger text makes it taller), never less than the usual. */
fun tgTabBarSpace(modern: Boolean, measured: Dp): Dp = maxOf(measured, tgTabBarHeight(modern))

/** The bar at the bottom of [visible]'s box: it slides away with the first screen pushed, as Telegram's. */
@Composable
fun TGTabBarHost(store: TGStore, visible: Boolean, tabs: List<TGTab>, chosen: TGTab, unread: Int, modern: Boolean,
                 onHeight: (Dp) -> Unit = {}, search: () -> Unit = {}, choose: (TGTab) -> Unit) {
    val theme = LocalTGTheme.current
    val density = androidx.compose.ui.platform.LocalDensity.current
    Box(androidx.compose.ui.Modifier.fillMaxSize(), contentAlignment = Alignment.BottomCenter) {
        androidx.compose.animation.AnimatedVisibility(
            visible,
            // 5.1: the fades follow the app's motion too («Disable all animations» left them at the default speed).
            enter = androidx.compose.animation.slideInVertically(theme.spring()) { it } + androidx.compose.animation.fadeIn(theme.spring()),
            exit = androidx.compose.animation.slideOutVertically(theme.spring()) { it } + androidx.compose.animation.fadeOut(theme.spring()),
        ) {
            Row(Modifier.fillMaxWidth().onSizeChanged { onHeight(with(density) { it.height.toDp() }) },
                verticalAlignment = Alignment.CenterVertically) {
                TGTabBar(store, tabs, chosen, unread, modern, Modifier.weight(1f), choose = choose)
                if (theme.presentation.tabSearch) {
                    val bubble = if (modern) Modifier.tgGlass(theme, CircleShape, LocalTGGlassBackdrop.current)
                        else Modifier.background(theme.panel, theme.buttonShape)
                    Box(Modifier.padding(end = 10.dp).size(52.dp).then(bubble).clip(CircleShape)
                        .clickable(role = Role.Button, onClick = search), contentAlignment = Alignment.Center) {
                        Icon(Icons.Filled.Search, store.t("Buscar"), tint = theme.text)
                    }
                }
            }
        }
    }
}

/** The keyboard is up: the bar steps aside (the root already shrank the screen above it). */
@OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
@Composable
fun tgKeyboardUp(): Boolean = androidx.compose.foundation.layout.WindowInsets.isImeVisible

/** 4.0.1: what lies under Moderno's glass islands with «Modo transparente»: [source] records what it draws each
 *  frame and the islands draw it again behind themselves, blurred (Android 12 and later; before it, the clearness
 *  of [tgGlass] alone). */
@Stable
class TGGlassBackdrop(internal val layer: GraphicsLayer, internal val blurred: GraphicsLayer) {
    internal var origin by mutableStateOf(Offset.Zero)
    // Only the islands should observe frame. Reading it in the source draw pass
    // would invalidate that same pass on every write, even on a still screen.
    private var revision = 0
    internal var frame by mutableIntStateOf(0)
        private set
    internal fun recorded() { frame = ++revision }
}

@Composable
fun rememberTGGlassBackdrop(): TGGlassBackdrop {
    val layer = rememberGraphicsLayer()
    val blurred = rememberGraphicsLayer()
    return remember(layer, blurred) { TGGlassBackdrop(layer, blurred) }
}

/** The tab bar's backdrop (Moderno's home sets it over the tab's base). */
val LocalTGGlassBackdrop = staticCompositionLocalOf<TGGlassBackdrop?> { null }

/** Records what this draws for [backdrop]'s islands; nothing when [backdrop] is null. */
fun Modifier.tgGlassSource(backdrop: TGGlassBackdrop?): Modifier =
    if (backdrop == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.S) this
    else onGloballyPositioned { backdrop.origin = it.positionInRoot() }
        .drawWithContent {
            backdrop.layer.record { this@drawWithContent.drawContent() }
            drawLayer(backdrop.layer)
            backdrop.recorded()
        }

/** Draws [backdrop]'s source behind this island, blurred, where it lies under it. Before [tgGlass]'s clip. */
@Composable
fun Modifier.tgGlassBlur(backdrop: TGGlassBackdrop?, ground: Color): Modifier {
    if (backdrop == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.S) return this
    var at by remember { mutableStateOf(Offset.Zero) }
    return onGloballyPositioned { at = it.positionInRoot() }
        .drawBehind {
            backdrop.frame
            // The rows are clear: the screen's ground first, so only their blurred copy shows through.
            drawRect(ground)
            val radius = 28.dp.toPx()
            backdrop.blurred.renderEffect = BlurEffect(radius, radius, TileMode.Clamp)
            backdrop.blurred.record(backdrop.layer.size) { drawLayer(backdrop.layer) }
            translate(backdrop.origin.x - at.x, backdrop.origin.y - at.y) { drawLayer(backdrop.blurred) }
        }
}

/** 4.0.1: Moderno's contact card opens from where it is touched. The rows that can open it keep their bounds here;
 *  the one touched marks itself just before it opens the card, whose layer grows out of those bounds and shrinks
 *  back into them when it closes (as iOS 18's zoom). */
class TGHero {
    private val bounds = HashMap<Long, Rect>()
    private var marked: Pair<Long, Rect>? = null

    internal fun place(id: Long, rect: Rect) { bounds[id] = rect }

    /** The row of [id] was touched to open its card. */
    fun mark(id: Long) { marked = bounds[id]?.let { id to it } }

    /** 4.3 (point 16): the card of [id] grows from [rect] (the chat header's photo, which the list's row of the
     *  same chat, still laid out underneath, must not stand in for). */
    fun markAt(id: Long, rect: Rect) { marked = id to rect }

    /** The bounds to grow the card of [id] from, once. */
    fun take(id: Long): Rect? = marked?.takeIf { it.first == id }?.second.also { marked = null }
}

/** Moderno's hero, on one column and with animations (null otherwise). */
val LocalTGHero = staticCompositionLocalOf<TGHero?> { null }

/** The row or photo a contact card may grow from. */
fun Modifier.tgHeroSource(hero: TGHero?, id: Long): Modifier =
    if (hero == null) this else onGloballyPositioned { hero.place(id, it.boundsInRoot()) }

/** A single feathered sampling layer for the entire header. Sample only its height plus a
 * blur margin, leaving the underlying pinned/ordinary transition at the exact scroll offset. */
@Composable
internal fun Modifier.tgHeaderBlur(backdrop: TGGlassBackdrop?, ground: Color): Modifier {
    val supported = backdrop != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S
    val opacity = if (supported) 0.62f else 0.96f
    val shade = Brush.verticalGradient(0f to ground.copy(alpha = opacity), 0.74f to ground.copy(alpha = opacity * 0.94f),
        1f to ground.copy(alpha = 0f))
    if (!supported) return background(shade)
    val sample = rememberGraphicsLayer()
    val mask = rememberGraphicsLayer()
    var at by remember { mutableStateOf(Offset.Zero) }
    return onGloballyPositioned { at = it.positionInRoot() }.drawBehind {
        if (size.width < 1f || size.height < 1f || backdrop.frame == 0) {
            drawRect(shade)
            return@drawBehind
        }
        val blur = 15.dp.toPx()
        val margin = (blur * 2f).toInt()
        sample.renderEffect = BlurEffect(blur, blur, TileMode.Clamp)
        sample.record(androidx.compose.ui.unit.IntSize(size.width.toInt(), size.height.toInt() + 2 * margin)) {
            drawRect(ground)
            translate(backdrop.origin.x - at.x, backdrop.origin.y - at.y + margin) { drawLayer(backdrop.layer) }
        }
        mask.compositingStrategy = androidx.compose.ui.graphics.layer.CompositingStrategy.Offscreen
        mask.record {
            translate(0f, -margin.toFloat()) { drawLayer(sample) }
            drawRect(shade)
            drawRect(Brush.verticalGradient(0f to Color.Black, 0.78f to Color.Black, 1f to Color.Transparent),
                blendMode = androidx.compose.ui.graphics.BlendMode.DstIn)
        }
        drawLayer(mask)
    }
}
