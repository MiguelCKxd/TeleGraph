// 4.1: Telegram Premium's profile and message styles. Keep both drafts until «Apply style».
package org.tgas.nativeui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject

private fun JSONArray?.entries() = (0 until (this?.length() ?: 0)).mapNotNull { this?.optJSONObject(it) }

private fun JSONObject.styleColors(): List<String> {
    val list = optJSONArray("colors") ?: return emptyList()
    return (0 until minOf(3, list.length())).mapNotNull {
        list.optString(it).takeIf { value -> value.length == 7 && value.startsWith("#") && value.drop(1).toIntOrNull(16) != null }
    }
}

// Document and gift identifiers stay decimal strings. The colour ID 0 is a real choice.
private fun JSONObject.styleId(key: String) = optString(key).takeIf { it.toLongOrNull() != null }

private data class StyleChoice(val color: Int? = null, val icon: String? = null, val gift: String? = null) {
    companion object {
        fun from(item: JSONObject?) = StyleChoice((item?.opt("color") as? Number)?.toInt(),
            item?.styleId("background_emoji_id"), item?.styleId("collectible"))
    }
}

private data class StyleGift(val id: String, val title: String, val emoji: String?, val icon: String?, val colors: List<String>)

private class StyleTab(val profile: Boolean) {
    val field = if (profile) "profile_color" else "name_color"
    var saved by mutableStateOf(StyleChoice())
    var draft by mutableStateOf(StyleChoice())
    var palette by mutableStateOf(emptyList<TGPaletteOption>())
    private var initialColors = emptyList<String>()

    fun load(details: JSONObject) {
        val style = details.optJSONObject(if (profile) "profile_style" else "name_style")
        saved = StyleChoice.from(style)
        draft = saved
        initialColors = style?.styleColors().orEmpty()
    }

    fun options(data: JSONObject) {
        palette = data.optJSONArray(if (profile) "profile_colors" else "name_colors").entries().mapNotNull {
            val id = it.optInt("id", -1)
            if (id >= 0) TGPaletteOption(id, it.styleColors()) else null
        }.distinctBy { it.id }.sortedBy { it.colors.size }
    }

    fun chooseColor(id: Int) {
        draft = StyleChoice(color = id, icon = draft.icon.takeIf { draft.gift == null })
    }

    fun chooseIcon(id: String?) {
        draft = StyleChoice(color = draft.color, icon = id)
    }

    fun style(catalogue: TGPeerPalette, gifts: List<StyleGift>, choice: StyleChoice = draft): TGPeerStyle {
        val gift = choice.gift?.let { id -> gifts.firstOrNull { it.id == id } }
        val colors = when {
            choice.gift != null -> gift?.colors ?: initialColors
            // The first seven name colors have separate light and dark defaults in TGPeerStyle.
            !profile && choice.color != null && choice.color in 0..6 -> emptyList()
            else -> palette.firstOrNull { it.id == choice.color }?.colors.orEmpty()
        }
        val icon = gift?.icon ?: choice.icon
        return catalogue.apply(if (profile) TGPeerStyle(profileColor = choice.color, profileIcon = icon, profileLight = colors)
            else TGPeerStyle(color = choice.color, icon = icon, light = colors))
    }
}

private class StyleEditor(val store: TGStore, val owner: String, field: String) {
    val profile = StyleTab(true)
    val name = StyleTab(false)
    var tab by mutableStateOf(if (field == "name_color") name else profile)
    val client = store.client.forAccount(owner)
    private val revision = store.state.value.revision
    var user by mutableStateOf("")
    var status by mutableStateOf<TGEmojiStatus?>(null)
    var ready by mutableStateOf(false)
    var saving by mutableStateOf(false)
    var failure by mutableStateOf<String?>(null)
    var gifts by mutableStateOf<List<StyleGift>?>(null)
    var giftsError by mutableStateOf<String?>(null)
    var icons by mutableStateOf<List<TGStickerDoc>?>(null)
    var iconsError by mutableStateOf<String?>(null)

    fun current(state: TGState = store.state.value) = !state.locked && state.account == owner && state.revision == revision

    private suspend fun attempt(error: (String) -> Unit, work: suspend () -> Unit) {
        if (!current()) return
        try {
            work()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            if (current()) error(tgFailure(store, e))
        }
    }

    suspend fun load() {
        failure = null
        attempt({ failure = it }) {
            coroutineScope {
                val settings = async { client.api.premiumSettings() as JSONObject }
                val details = if (ready) null else client.api.accountDetails(account = owner) as JSONObject
                val premium = settings.await()
                if (!current()) return@coroutineScope
                if (details != null) {
                    user = listOf("first", "last").mapNotNull { details.opt(it) as? String }.joinToString(" ").trim()
                        .ifEmpty { store.state.value.accounts.firstOrNull { it.key == owner }?.label.orEmpty() }
                    profile.load(details)
                    name.load(details)
                }
                status = premium.optJSONObject("emoji_status")?.let { item ->
                    item.styleId("id")?.let { TGEmojiStatus(it, (item.opt("until") as? Number)?.toLong()).active() }
                }
                profile.options(premium)
                name.options(premium)
                ready = true
            }
        }
    }

    suspend fun loadGifts() {
        giftsError = null
        attempt({ giftsError = it }) {
            gifts = (client.api.styleGifts(account = owner) as JSONArray).entries().mapNotNull { row ->
                val id = row.styleId("id") ?: return@mapNotNull null
                val title = row.optString("title").ifEmpty { store.t("Gift") }
                val number = row.optInt("num").takeIf { it > 0 }?.let { " #$it" }.orEmpty()
                StyleGift(id, title + number, row.styleId("emoji"), row.styleId("background_emoji_id"), row.styleColors())
            }.distinctBy { it.id }
        }
    }

    suspend fun loadIcons() {
        iconsError = null
        attempt({ iconsError = it }) {
            icons = TGStickerDoc.list(client.api.styleIcons(account = owner)).filter { it.docId != null }.distinctBy { it.docId }
        }
    }

    suspend fun apply(close: () -> Unit) {
        if (saving || !ready || !current()) return
        saving = true
        try {
            for (page in listOf(profile, name)) {
                if (!current()) return
                val value = page.draft
                if (page.saved == value) continue
                attempt({ tab = page; failure = it }) {
                    if (value.gift != null) client.api.setStyle(field = page.field, collectible = value.gift, account = owner)
                    else client.api.setStyle(field = page.field, color = value.color ?: Unset,
                        backgroundEmoji = value.icon ?: Unset, account = owner)
                    // If the second tab fails, retry only its unsaved change.
                    page.saved = value
                }
                if (!current() || page.saved != value) return
            }
            store.play(TGHaptic.SUCCESS)
            close()
        } finally {
            saving = false
        }
    }
}

@Composable
fun TGProfileStyleScreen(store: TGStore, modern: Boolean, field: String, close: () -> Unit) {
    val base = LocalTGTheme.current
    if (!modern) {
        StyleContent(store, false, field, close)
        return
    }
    // Neutral surfaces keep the sample swatches independent of the selected chat theme.
    val neutral = remember(base) {
        val ink = if (base.dark) Color(0xFFF4F4F7) else Color(0xFF17171A)
        base.copy(
            background = if (base.dark) Color.Black else Color(0xFFF2F2F7),
            panel = if (base.dark) Color(0xFF1D1D20) else Color.White,
            selected = if (base.dark) Color(0xFF37373B) else Color(0xFFE6EBF4),
            muted = if (base.dark) Color(0xFFAEADB5) else Color(0xFF5F626A),
            line = if (base.dark) Color(0xFF36363B) else Color(0xFFE0E0E6),
            text = ink, strong = ink, font = "system",
            presentation = base.presentation.copy(titleColor = ink, secondaryColor = null,
                controlColor = if (base.dark) Color(0xFF69A9FF) else Color(0xFF0562C7)),
        )
    }
    CompositionLocalProvider(LocalTGTheme provides neutral) { StyleContent(store, true, field, close) }
}

@Composable
private fun StyleContent(store: TGStore, modern: Boolean, field: String, close: () -> Unit) {
    val state by store.state.collectAsState()
    val editor = remember(store, field) { state.account?.let { StyleEditor(store, it, field) } }
    if (editor == null || !editor.current(state)) {
        LaunchedEffect(Unit) { close() }
        return
    }
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val page = editor.tab
    var picking by remember { mutableStateOf(false) }
    var browsing by remember { mutableStateOf(false) }
    val scroll = rememberScrollState()
    val enabled = !editor.saving
    LaunchedEffect(editor) { editor.load() }
    LaunchedEffect(editor) { editor.loadGifts() }
    LaunchedEffect(page) { scroll.scrollTo(0) }
    BackHandler { if (enabled) close() }

    TGModernMaterial {
        Box(Modifier.fillMaxSize().background(theme.background), contentAlignment = Alignment.TopCenter) {
            Column(Modifier.widthIn(max = 600.dp).fillMaxSize()) {
                Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 6.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    if (modern) IconButton(close, Modifier.background(theme.panel, CircleShape), enabled = enabled) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.strong)
                    } else TGSymbolButton("<", store.t("Volver"), close, enabled)
                    Box(Modifier.weight(1f), contentAlignment = Alignment.Center) {
                        Row(Modifier.clip(if (modern) CircleShape else RoundedCornerShape(0.dp)).background(theme.panel)
                            .padding(3.dp).selectableGroup()) {
                            listOf(editor.profile, editor.name).forEach { tab ->
                                val active = page === tab
                                Text(store.t(if (tab.profile) "Profile" else "Name"), textAlign = TextAlign.Center,
                                    style = theme.style(TGTextStyle.SUBHEADLINE, active, if (active) theme.strong else theme.secondary),
                                    modifier = Modifier.clip(if (modern) CircleShape else RoundedCornerShape(0.dp))
                                        .background(if (active) theme.selected else Color.Transparent)
                                        .selectable(active, enabled, Role.Tab) { editor.tab = tab }
                                        .padding(horizontal = 16.dp, vertical = 12.dp))
                            }
                        }
                    }
                    Spacer(Modifier.width(48.dp))
                }
                if (!editor.ready) {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        StyleLoading(store, editor.failure) { scope.launch { editor.load() } }
                    }
                    return@Column
                }
                val style = page.style(state.peerPalette, editor.gifts.orEmpty())
                val shape = RoundedCornerShape(if (modern) 22.dp else 0.dp)
                val iconsLabel = store.t(if (page.profile) "Add icons to profile" else "Add icons to replies")
                Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(scroll).padding(horizontal = 14.dp, vertical = 8.dp)) {
                    Column(Modifier.fillMaxWidth().clip(shape).background(theme.panel)) {
                        if (page.profile) StyleProfilePreview(editor, style) else StyleNamePreview(editor, style, modern)
                        if (page.palette.isEmpty()) {
                            StyleLoading(store, store.t("No colors available.")) { scope.launch { editor.load() } }
                        } else StylePalette(editor, state.peerPalette)
                        HorizontalDivider(Modifier.padding(horizontal = 16.dp), color = theme.line)
                        Row(Modifier.fillMaxWidth().clickable(enabled, role = Role.Button) { picking = true }
                            .heightIn(min = 52.dp).padding(horizontal = 14.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(iconsLabel, Modifier.weight(1f), style = theme.style(TGTextStyle.SUBHEADLINE))
                            (style.profileIcon ?: style.icon)?.let { icon ->
                                Box(Modifier.background(Color.Black.copy(alpha = if (theme.dark) 0f else 0.12f), CircleShape).padding(2.dp)) {
                                    key(icon) { TGStickerImage(store, icon, "", 24.dp, client = editor.client) }
                                }
                            }
                            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = theme.muted)
                        }
                    }
                    if (page.profile) {
                        Row(Modifier.fillMaxWidth().clickable(enabled, role = Role.Button) { editor.tab = editor.name }
                            .heightIn(min = 52.dp).padding(horizontal = 12.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(store.t("You can change your name color and customize replies to your messages."),
                                Modifier.weight(1f), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary))
                            Text(store.t("Change"), style = theme.style(TGTextStyle.FOOTNOTE, true, theme.controlStrong))
                            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = theme.controlStrong, modifier = Modifier.size(18.dp))
                        }
                    } else Text(store.t("This color will be used for your name, links you send and replies to your messages."),
                        Modifier.padding(horizontal = 12.dp, vertical = 10.dp), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary))
                    if (page.draft != StyleChoice()) {
                        Spacer(Modifier.height(12.dp))
                        Box(Modifier.fillMaxWidth().clip(shape).background(theme.panel)
                            .clickable(enabled, role = Role.Button) { page.draft = StyleChoice() }
                            .heightIn(min = 50.dp).padding(horizontal = 16.dp, vertical = 10.dp), contentAlignment = Alignment.CenterStart) {
                            Text(store.t(if (page.profile) "Reset profile color" else "Reset name color"),
                                style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.controlStrong))
                        }
                    }
                    StyleGifts(editor, modern) { browsing = true }
                }
                val apply = { scope.launch { editor.apply(close) }; Unit }
                Box(Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 10.dp), contentAlignment = Alignment.Center) {
                    if (editor.saving) CircularProgressIndicator(Modifier.size(42.dp), color = theme.controlStrong)
                    else if (modern) Button(apply, Modifier.fillMaxWidth().heightIn(min = 52.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF2674DB), contentColor = Color.White)) {
                        Text(store.t("Apply style"), style = theme.style(TGTextStyle.HEADLINE, true, Color.White))
                    } else TGButton(store.t("Apply style"), apply, Modifier.fillMaxWidth(), primary = true)
                }
                if (picking) StyleIconSheet(editor, modern, iconsLabel) { picking = false }
                if (browsing) StyleGiftSheet(editor, modern) { browsing = false }
                editor.failure?.let { error ->
                    val dismiss = { editor.failure = null }
                    AlertDialog(onDismissRequest = dismiss, title = { Text(store.t("Error")) }, text = { Text(error) },
                        confirmButton = { TextButton(dismiss) { Text(store.t("Cerrar")) } })
                }
            }
        }
    }
}

@Composable
private fun StyleLoading(store: TGStore, error: String?, retry: () -> Unit) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().padding(12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        if (error == null) CircularProgressIndicator(Modifier.size(32.dp), color = theme.controlStrong)
        else {
            Text(error, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary))
            TextButton(retry) { Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong)) }
        }
    }
}

@Composable
private fun StyleProfilePreview(editor: StyleEditor, style: TGPeerStyle) {
    val theme = LocalTGTheme.current
    val colors = style.profileColors(theme.dark)
    val ink = if (colors.isEmpty()) theme.title else TGPeerStyle.ink(colors)
    val background = when (colors.size) {
        0 -> Modifier.background(theme.panel)
        1 -> Modifier.background(colors.first())
        else -> Modifier.background(Brush.linearGradient(colors))
    }
    Column(Modifier.fillMaxWidth().clipToBounds().then(background)
        .padding(start = 16.dp, end = 16.dp, top = 42.dp, bottom = 26.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Box(Modifier.size(96.dp)) {
            Box(Modifier.matchParentSize().wrapContentSize(Alignment.Center, unbounded = true).size(208.dp)
                .background(Brush.radialGradient(listOf(Color.White.copy(alpha = 0.18f), Color.Transparent))))
            TGPeerPattern(editor.store, style.profileIcon, ink, Modifier.matchParentSize()
                .wrapContentSize(Alignment.Center, unbounded = true).size(384.dp, 230.dp), profile = true)
            TGAccountAvatar(editor.store, 96.dp)
        }
        Spacer(Modifier.height(12.dp))
        TGInlineLabel(editor.store, editor.user, status = editor.status, account = editor.owner,
            style = theme.style(TGTextStyle.TITLE2, bold = true, color = ink).copy(textAlign = TextAlign.Center),
            maxLines = 2, overflow = TextOverflow.Ellipsis)
        Text(editor.store.t("Online").lowercase(), style = theme.style(TGTextStyle.SUBHEADLINE, color = ink.copy(alpha = 0.85f)))
    }
}

@Composable
private fun StyleNamePreview(editor: StyleEditor, style: TGPeerStyle, modern: Boolean) {
    val theme = LocalTGTheme.current
    val store = editor.store
    val colors = style.nameColors(theme.dark).ifEmpty { listOf(theme.controlStrong) }
    val accent = colors.first()
    val shape = RoundedCornerShape(if (modern) 16.dp else 0.dp)
    val sample: @Composable (String, String) -> Unit = { name, line ->
        Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(if (modern) 5.dp else 0.dp)).background(accent.copy(alpha = 0.12f))) {
            TGPeerPattern(store, style.icon, accent, Modifier.matchParentSize())
            Box(Modifier.matchParentSize()) { TGPeerStripe(colors, Modifier.fillMaxHeight()) }
            Column(Modifier.padding(start = 10.dp, end = 6.dp, top = 4.dp, bottom = 4.dp)) {
                Text(name, style = theme.style(TGTextStyle.CAPTION, true, accent), maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(line, style = theme.style(TGTextStyle.CAPTION))
            }
        }
    }
    Box(Modifier.fillMaxWidth().background(theme.background), contentAlignment = Alignment.Center) {
        if (modern) Canvas(Modifier.matchParentSize()) {
            val step = 32.dp.toPx()
            val outline = Stroke(1.3.dp.toPx())
            val tint = accent.copy(alpha = 0.24f)
            val diamond = Path()
            for (row in 0..(size.height / step).toInt()) {
                for (col in 0..(size.width / step).toInt()) {
                    val x = step * (col + if (row % 2 == 0) 0.2f else 0.7f)
                    val y = step * (row + 0.38f)
                    val r = step * 0.23f
                    if ((row + col) % 3 == 0) drawCircle(tint, r, Offset(x, y), style = outline)
                    else {
                        diamond.reset()
                        diamond.moveTo(x, y - r)
                        diamond.quadraticTo(x, y, x + r, y)
                        diamond.quadraticTo(x, y, x, y + r)
                        diamond.quadraticTo(x, y, x - r, y)
                        diamond.quadraticTo(x, y, x, y - r)
                        drawPath(diamond, tint, style = outline)
                    }
                }
            }
        } else Box(Modifier.matchParentSize()) { TGBackdrop(store) }
        Column(Modifier.fillMaxWidth(0.85f).padding(vertical = 8.dp).clip(shape).background(theme.panel)
            .background(Brush.linearGradient(listOf(accent.copy(alpha = 0.12f), theme.selected.copy(alpha = 0.32f))))
            .padding(horizontal = 10.dp, vertical = 7.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(editor.user, style = theme.style(TGTextStyle.FOOTNOTE, true, accent), maxLines = 1, overflow = TextOverflow.Ellipsis)
            sample(editor.user, store.t("Reply to your message"))
            Text(store.t("Your name and replies to your messages will be shown in the selected color."),
                style = theme.style(TGTextStyle.SUBHEADLINE))
            sample("Telegram", store.t("Link preview") + "\n" + store.t("Previews of links you send will also use this color."))
            val clock = remember { java.text.DateFormat.getTimeInstance(java.text.DateFormat.SHORT, tgDateLocale).format(java.util.Date()) }
            Text(clock, Modifier.align(Alignment.End), style = theme.style(TGTextStyle.CAPTION2, color = theme.secondary))
        }
    }
}

/** A diagonal split for pairs, plus the third colour in the centre diamond for triples. */
@Composable
private fun StyleSwatch(colors: List<Color>, chosen: Boolean) {
    val panel = LocalTGTheme.current.panel
    Canvas(Modifier.padding(4.dp).size(34.dp)) {
        val radius = size.minDimension / 2f
        val first = colors.first()
        drawCircle(first, radius)
        if (colors.size >= 2) drawArc(colors[1], -45f, 180f, true, Offset(center.x - radius, center.y - radius),
            Size(radius * 2f, radius * 2f))
        if (colors.size >= 3) {
            val r = radius * 0.52f
            val diamond = Path().apply {
                moveTo(center.x, center.y - r)
                lineTo(center.x + r, center.y)
                lineTo(center.x, center.y + r)
                lineTo(center.x - r, center.y)
                close()
            }
            drawPath(diamond, colors[2])
        }
        if (chosen) drawCircle(panel, radius * 0.8f, style = Stroke(width = 2.dp.toPx()))
    }
}

@Composable
private fun StylePalette(editor: StyleEditor, catalogue: TGPeerPalette) {
    val theme = LocalTGTheme.current
    val tab = editor.tab
    val title = editor.store.t(if (tab.profile) "Profile color" else "Name color")
    BoxWithConstraints(Modifier.fillMaxWidth().padding(horizontal = 4.dp, vertical = 8.dp)) {
        val count = minOf(if (tab.profile) 8 else 7, (maxWidth / 38.dp).toInt().coerceAtLeast(1))
        Column(Modifier.selectableGroup()) {
            tab.palette.chunked(count).forEach { row ->
                Row(Modifier.fillMaxWidth()) {
                    row.forEach { option ->
                        val style = tab.style(catalogue, emptyList(), StyleChoice(color = option.id))
                        val colors = if (tab.profile) style.profileColors(theme.dark) else style.nameColors(theme.dark)
                        val selected = tab.draft.color == option.id && tab.draft.gift == null
                        Box(Modifier.weight(1f).height(44.dp).clip(CircleShape)
                            .selectable(selected, !editor.saving, Role.RadioButton) { tab.chooseColor(option.id) }
                            .semantics { contentDescription = "$title ${option.id}, " + option.colors.joinToString(" ") },
                            contentAlignment = Alignment.Center) {
                            StyleSwatch(colors.ifEmpty { listOf(theme.strong) }, selected)
                        }
                    }
                    if (row.size < count) Spacer(Modifier.weight((count - row.size).toFloat()))
                }
            }
        }
    }
}

@Composable
private fun StyleGiftPicture(editor: StyleEditor, gift: StyleGift, large: Boolean) {
    val side = if (large) 70.dp else 26.dp
    if (gift.emoji == null) Text("🎁", textAlign = TextAlign.Center)
    else key(gift.emoji) { TGStickerImage(editor.store, gift.emoji, "🎁", side, client = editor.client) }
}

private fun StyleTab.chooseGift(gift: StyleGift) {
    draft = StyleChoice(icon = gift.icon, gift = gift.id)
}

@Composable
private fun StyleGifts(editor: StyleEditor, modern: Boolean, browse: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val store = editor.store
    val tab = editor.tab
    val gifts = editor.gifts
    Text(store.t("Use a gift").uppercase(), Modifier.semantics { heading() }.padding(start = 14.dp, top = 24.dp, bottom = 6.dp),
        style = theme.style(TGTextStyle.CAPTION, color = theme.secondary))
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(if (modern) 22.dp else 0.dp)).background(theme.panel)
        .padding(vertical = 10.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        if (gifts == null) StyleLoading(store, editor.giftsError) { scope.launch { editor.loadGifts() } }
        else if (gifts.isEmpty()) Text(store.t("No gifts with a style yet."), Modifier.padding(12.dp),
            style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary))
        else {
            val chosen = gifts.firstOrNull { it.id == tab.draft.gift }
            val chip = if (modern) CircleShape else RoundedCornerShape(0.dp)
            LazyRow(Modifier.fillMaxWidth(), contentPadding = PaddingValues(horizontal = 10.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                item {
                    Text(store.t("My gifts"), Modifier.clip(chip).background(if (chosen == null) theme.selected else Color.Transparent)
                        .clickable(!editor.saving, role = Role.Button, onClick = browse).padding(horizontal = 12.dp, vertical = 13.dp),
                        style = theme.style(TGTextStyle.FOOTNOTE, true, theme.strong))
                }
                items(gifts, key = { it.id }) { gift ->
                    val active = gift == chosen
                    Row(Modifier.clip(chip).background(if (active) theme.selected else Color.Transparent)
                        .selectable(active, !editor.saving, Role.RadioButton) { tab.chooseGift(gift) }
                        .padding(horizontal = 10.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        StyleGiftPicture(editor, gift, false)
                        Text(gift.title, style = theme.style(TGTextStyle.FOOTNOTE, active, theme.strong))
                    }
                }
            }
            Box(Modifier.fillMaxWidth().heightIn(min = 82.dp).clickable(!editor.saving, role = Role.Button,
                onClickLabel = store.t("My gifts"), onClick = browse), contentAlignment = Alignment.Center) {
                if (chosen != null) StyleGiftPicture(editor, chosen, true)
                else Text("🎨", style = theme.style(TGTextStyle.LARGE_TITLE).copy(fontSize = theme.ems(3.2f)))
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun StylePicker(store: TGStore, modern: Boolean, title: String, close: () -> Unit,
                        content: @Composable ColumnScope.(dismiss: () -> Unit) -> Unit) {
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val scope = rememberCoroutineScope()
    // 5.1: a choice or «Cerrar» took the sheet away in one frame; it slides down first, then goes.
    val dismiss: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { close() } }
    if (modern) TGToolModernSheet(sheet, title, store.t("Cerrar"), dismiss, close) { content(dismiss) }
    else TGSheet(close, sheet, title) {
        content(dismiss)
        TGSheetItem(store.t("Cerrar"), onClick = dismiss)
    }
}

@Composable
private fun StyleGiftSheet(editor: StyleEditor, modern: Boolean, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val tab = editor.tab
    StylePicker(editor.store, modern, editor.store.t("My gifts"), close) { dismiss ->
        LazyColumn(Modifier.fillMaxWidth().weight(1f, fill = false).tgSheetCap(0.66f).selectableGroup()) {
            items(editor.gifts.orEmpty(), key = { it.id }) { gift ->
                val active = gift.id == tab.draft.gift
                Row(Modifier.fillMaxWidth().background(if (active) theme.selected else Color.Transparent)
                    .selectable(active, role = Role.RadioButton) { tab.chooseGift(gift); dismiss() }
                    .heightIn(min = 54.dp).padding(horizontal = 14.dp), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    StyleGiftPicture(editor, gift, false)
                    Text(gift.title, Modifier.weight(1f), style = theme.style(TGTextStyle.BODY, active))
                    if (gift.colors.isNotEmpty()) StyleSwatch(gift.colors.map(TGTheme::hex), active)
                }
            }
        }
    }
}

@Composable
private fun StyleIconSheet(editor: StyleEditor, modern: Boolean, title: String, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val tab = editor.tab
    val store = editor.store
    val icons = editor.icons
    LaunchedEffect(editor) { if (editor.icons == null) editor.loadIcons() }
    StylePicker(store, modern, title, close) { dismiss ->
        if (tab.draft.icon != null) TextButton({ tab.chooseIcon(null); dismiss() }, Modifier.fillMaxWidth()) {
            Text(store.t("Remove icon"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.controlStrong))
        }
        if (icons.isNullOrEmpty()) {
            StyleLoading(store, if (icons == null) editor.iconsError else store.t("No icons available.")) {
                scope.launch { editor.icons = null; editor.loadIcons() }
            }
        } else LazyVerticalGrid(GridCells.Adaptive(52.dp), Modifier.fillMaxWidth().weight(1f, fill = false)
            .tgSheetCap(0.64f).selectableGroup(), contentPadding = PaddingValues(10.dp)) {
            items(icons, key = { it.docId!! }) { item ->
                val id = item.docId!!
                val active = tab.draft.icon == id
                Box(Modifier.height(54.dp).clip(CircleShape).background(if (active) theme.selected else Color.Transparent)
                    .selectable(active, role = Role.RadioButton) { tab.chooseIcon(id); dismiss() }
                    .semantics { contentDescription = item.emoji.ifEmpty { id } }, contentAlignment = Alignment.Center) {
                    TGStickerImage(store, id, item.emoji, 36.dp, client = editor.client)
                }
            }
        }
    }
}
