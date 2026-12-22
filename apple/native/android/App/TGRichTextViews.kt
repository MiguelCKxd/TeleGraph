// 4.0 phase 3i: a message's formatting and links on Android, as app.js formatText and linkify, the
// composer's formatting (its format bar and the words drawn as they will go) and «Buscar en el chat»
// (searchInChat), in «Clásico» and «Moderno». TGRichText.kt holds what they show.
package org.tgas.nativeui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDefaults
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.SheetState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.foundation.Image
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.widthIn
import androidx.compose.runtime.key
import androidx.compose.runtime.produceState
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalViewConfiguration
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.platform.ViewConfiguration
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.text
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextLinkStyles
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.OffsetMapping
import androidx.compose.ui.text.input.TransformedText
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withLink
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch
import java.text.DateFormat
import java.util.Calendar
import java.util.TimeZone
import androidx.compose.foundation.text.InlineTextContent
import androidx.compose.foundation.text.appendInlineContent
import androidx.compose.ui.text.Placeholder
import androidx.compose.ui.text.PlaceholderVerticalAlign
import androidx.compose.ui.unit.em

/** What a chat's texts show and where a tap on their links goes; each chat screen has its own. */
internal class TGTextLinks(val formats: Boolean, val links: Boolean, val spoiler: String, val follow: ((TGTextLink) -> Unit)?)

internal val LocalTGTextLinks = staticCompositionLocalOf { TGTextLinks(formats = true, links = false, spoiler = "Spoiler", follow = null) }

/**
 * A chat's links (app.js linkify): web and mail addresses open in what the system has for them, a @username
 * opens its chat ([openChat]) and a #hashtag «Buscar en el chat»; nothing while messages are being chosen.
 * Formatting stays off with «Texto ASCII», and links with Settings › Advanced features › Links.
 */
@Composable
internal fun TGTextLinksProvider(store: TGStore, openChat: (TGChat) -> Unit, content: @Composable () -> Unit) {
    val shell by store.state.collectAsState()
    // Only the visible conversation supplies a peer. Notifications, profiles and inbound intents
    // use the root handler, so no unrelated chat is attached to their Mini App links.
    val parent = LocalUriHandler.current
    val miniApps = LocalTGMiniApps.current
    val handler = remember(store, miniApps, parent) {
        object : UriHandler {
            override fun openUri(uri: String) {
                val current = store.conversation.state.value
                if (miniApps != null && current.account == miniApps.account && miniApps.openLink(uri, current.peer)) return
                parent.openUri(uri)
            }
        }
    }
    val scope = rememberCoroutineScope()
    val opening by rememberUpdatedState(openChat)
    val opener by rememberUpdatedState(handler)
    // 5.1.1: a #hashtag searches the chat as «Buscar en el chat» does (the old sheet with «Classic in-chat search»).
    val classicSearch by rememberUpdatedState(LocalTGTheme.current.presentation.classicChatSearch)
    val spoiler = store.t("Spoiler")
    val links = remember(shell.asciiText, "links" in shell.featuresOff, spoiler) {
        TGTextLinks(formats = !shell.asciiText, links = "links" !in shell.featuresOff, spoiler = spoiler) { link ->
            if (store.conversation.state.value.selection == null) when (link.kind) {
                TGTextLink.Kind.WEB, TGTextLink.Kind.MAIL -> runCatching { opener.openUri(link.target) }
                TGTextLink.Kind.MENTION -> scope.launch { store.conversation.chatNamed(link.target)?.let { opening(it) } }
                TGTextLink.Kind.HASHTAG -> store.conversation.findInChat(link.target, classic = classicSearch)
            }
        }
    }
    CompositionLocalProvider(LocalTGTextLinks provides links, LocalUriHandler provides handler, content = content)
}

/**
 * A message's text with its formatting and links (app.js formatText): its paragraphs, and its quotes with a
 * line at their side (a collapsed one shows three lines until it is tapped). A spoiler hides its words
 * until one is tapped, as Telegram uncovers them all. Links take [linkColor] (the text's by default).
 */
@Composable
internal fun TGRichText(theme: TGTheme, text: String, formats: List<TGFormat>, style: TextStyle, modifier: Modifier = Modifier,
                        linkColor: Color? = null, store: TGStore? = null, emoji: List<TGDraftEmoji> = emptyList(),
                        client: TGClient? = store?.client, quoteStyle: TGPeerStyle = TGPeerStyle(), sourceMessage: TGMessage? = null) {
    val context = LocalTGTextLinks.current
    val shown = if (context.formats) formats else emptyList()
    val custom = if (context.formats && client != null && store != null) emoji else emptyList()
    if (store != null && theme.presentation.largeEmoji && context.formats && shown.isEmpty() && custom.isEmpty() && text.isSingleEmoji()) {
        // 5.1: the frames are read while drawing only (each one composed the whole message again).
        val frame = standardFrame(store, text, 128, client ?: store.client)
        Box(modifier.size(48.dp), contentAlignment = Alignment.Center) {
            if (rememberHasFrame(frame)) Box(Modifier.matchParentSize().semantics { contentDescription = text }.tgStickerFrame(frame))
            else Text(text, fontSize = 36.sp, maxLines = 1)
        }
        return
    }
    // Ordinary words need neither a link regex nor a paragraph and span tree.
    if (shown.isEmpty() && custom.isEmpty() && (!context.links || !TGTextLink.mayContainLink(text))) {
        TGMessageText(theme, text, style, modifier)
        return
    }
    val blocks = remember(text, shown, context.links) { TGRichText.blocks(text, shown, context.links) }
    if (blocks.isEmpty() || (custom.isEmpty() && blocks.size == 1 && blocks[0].plain && blocks[0].start == 0 && blocks[0].end == text.length)) {
        TGMessageText(theme, text, style, modifier)
        return
    }
    var revealed by remember(text) { mutableStateOf(false) }
    val opened = remember(text) { mutableStateMapOf<Int, Boolean>() }
    val ink = style.color.takeIf { it != Color.Unspecified } ?: theme.text
    val tint = linkColor ?: ink
    // A link takes only the taps on its words: Compose would widen a short one to 48 dp, over the line
    // under it.
    val base = LocalViewConfiguration.current
    val exact = remember(base) {
        object : ViewConfiguration by base {
            override val minimumTouchTargetSize: DpSize get() = DpSize.Zero
        }
    }
    val inline = remember(store, client, custom) {
        if (store == null || client == null || custom.isEmpty()) emptyMap() else custom.associate { item ->
            item.id to InlineTextContent(Placeholder(1.15.em, 1.15.em, PlaceholderVerticalAlign.TextCenter)) { fallback ->
                TGStickerImage(store, item.id, fallback, 48.dp, client = client)
            }
        }
    }
    var dateSelection by remember(sourceMessage?.id, text) { mutableStateOf<String?>(null) }
    if (store != null && sourceMessage != null) {
        dateSelection?.let { TGDateActions(store, sourceMessage, it) { dateSelection = null } }
    }
    val localContext = androidx.compose.ui.platform.LocalContext.current
    val hasRelative = remember(shown) { shown.any { it.style == "date" && it.argument.endsWith(":1") } }
    val clock = if (hasRelative) produceState(System.currentTimeMillis(), text) {
        while (true) { kotlinx.coroutines.delay(1000L); value = System.currentTimeMillis() }
    }.value else 0L
    CompositionLocalProvider(LocalViewConfiguration provides exact) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(4.dp),
        horizontalAlignment = when (style.textAlign) {
            androidx.compose.ui.text.style.TextAlign.Left -> androidx.compose.ui.AbsoluteAlignment.Left
            androidx.compose.ui.text.style.TextAlign.Right -> androidx.compose.ui.AbsoluteAlignment.Right
            androidx.compose.ui.text.style.TextAlign.Center -> Alignment.CenterHorizontally
            else -> Alignment.Start
        }) {
        blocks.forEachIndexed { index, block ->
            val words = remember(theme, text, block, ink, tint, revealed, context, custom, sourceMessage?.id, sourceMessage?.protected, clock) {
                tgAnnotated(theme, text, block, ink, tint, revealed, { revealed = true }, context.follow, custom, clock,
                    date = { if (store != null && sourceMessage != null && store.conversation.state.value.selection == null) dateSelection = it },
                    copy = { range ->
                        if (store != null && sourceMessage?.protected == false && store.conversation.state.value.selection == null) {
                            val clipboard = localContext.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                            clipboard.setPrimaryClip(android.content.ClipData.newPlainText(store.t("Code"), text.substring(range.start, range.end)))
                            store.showToast(store.t("Copied."))
                        }
                    })
            }
            // Phase 4b: hidden words are only drawn transparent, so TalkBack read them; it says «[Spoiler]» and can show them.
            val said = if (revealed || block.runs.none { it.spoiler }) Modifier else {
                val spoken = block.runs.joinToString("") { if (it.spoiler) "[${context.spoiler}]" else text.substring(it.start, it.end) }
                Modifier.clearAndSetSemantics {
                    this.text = AnnotatedString(spoken)
                    customActions = listOf(CustomAccessibilityAction(context.spoiler) { revealed = true; true })
                }
            }
            if (!block.quote) TGEffectText(theme, words, style, said, inlineContent = inline)
            else {
                val open = !block.collapsed || opened[index] == true
                TGPeerBlock(store, quoteStyle, tint, modern = true,
                    modifier = Modifier.fillMaxWidth().then(if (block.collapsed)
                        Modifier.clickable(role = Role.Button) { opened[index] = !open } else Modifier)) {
                    TGEffectText(theme, words, style, said, maxLines = if (open) Int.MAX_VALUE else 3, inlineContent = inline)
                }
            }
        }
    }
    }
}

/** A block's runs as Compose draws them: links and hidden spoilers take taps. */
private fun tgAnnotated(theme: TGTheme, text: String, block: TGTextBlock, ink: Color, tint: Color, revealed: Boolean,
                        reveal: () -> Unit, follow: ((TGTextLink) -> Unit)?, emoji: List<TGDraftEmoji>, now: Long,
                        date: (String) -> Unit, copy: (TGTextRun) -> Unit): AnnotatedString = buildAnnotatedString {
    fun AnnotatedString.Builder.appendRun(run: TGTextRun) {
        var offset = run.start
        for (item in emoji) {
            // 5.1: an emoji without its words (appendInlineContent throws on an empty alternative) or whose words
            // are no longer there (an edited message with stale offsets) stays as text.
            if (item.alt.isEmpty() || item.at < offset || item.at + item.alt.length > run.end ||
                !text.startsWith(item.alt, item.at)) continue
            append(theme.messageText(text.substring(offset, item.at)))
            appendInlineContent(item.id, item.alt)
            offset = item.at + item.alt.length
        }
        append(theme.messageText(text.substring(offset, run.end)))
    }
    for (run in block.runs) {
        val link = run.link
        var span = tgSpan(run.styles, ink)
        if (link != null) {
            span = span.copy(color = tint, textDecoration = TextDecoration.combine(listOfNotNull(span.textDecoration, TextDecoration.Underline)))
        }
        when {
            run.spoiler && !revealed -> withLink(LinkAnnotation.Clickable("spoiler",
                TextLinkStyles(span.copy(color = Color.Transparent, background = ink.copy(alpha = 0.32f), textDecoration = null))) { reveal() }) {
                append(theme.messageText(text.substring(run.start, run.end)))
            }
            run.date != null -> withLink(LinkAnnotation.Clickable("date", TextLinkStyles(
                span.copy(color = tint, textDecoration = TextDecoration.Underline))) { date(run.date) }) {
                append(tgDateLabel(run.date, text.substring(run.start, run.end), now))
            }
            run.blockCode -> withLink(LinkAnnotation.Clickable("pre", TextLinkStyles(span)) { copy(run) }) {
                append(text.substring(run.start, run.end))
            }
            link != null && follow != null -> withLink(LinkAnnotation.Clickable(link.target, TextLinkStyles(span)) { follow(link) }) {
                append(theme.messageText(text.substring(run.start, run.end)))
            }
            else -> withStyle(span) { appendRun(run) }
        }
    }
}

/** The look of [styles] over text of colour [ink]. */
internal fun tgSpan(styles: Collection<String>, ink: Color): SpanStyle {
    val lines = listOfNotNull(TextDecoration.Underline.takeIf { "underline" in styles }, TextDecoration.LineThrough.takeIf { "strike" in styles })
    return SpanStyle(
        fontWeight = if ("bold" in styles) FontWeight.Bold else null,
        fontStyle = if ("italic" in styles) FontStyle.Italic else null,
        fontFamily = if ("code" in styles) FontFamily.Monospace else null,
        background = if ("code" in styles) ink.copy(alpha = 0.1f) else Color.Unspecified,
        textDecoration = if (lines.isEmpty()) null else TextDecoration.combine(lines),
    )
}

/**
 * The composer's words with their formatting, as the message will show them (the field draws them so,
 * instead of the web's preview). Spoilers are shaded, links take the theme's strong colour.
 */
internal fun tgFormatTransformation(theme: TGTheme, formats: List<TGDraftFormat>, ink: Color): VisualTransformation =
    if (formats.isEmpty()) VisualTransformation.None else VisualTransformation { text ->
        val words = AnnotatedString.Builder(text).apply {
            for (format in formats) {
                val start = format.start.coerceIn(0, text.length)
                val end = format.end.coerceIn(0, text.length)
                if (start >= end) continue
                addStyle(when (format.style) {
                    "spoiler" -> SpanStyle(background = ink.copy(alpha = 0.25f))
                    "link", "date" -> SpanStyle(color = theme.strong, textDecoration = TextDecoration.Underline)
                    "pre" -> tgSpan(listOf("code"), ink)
                    "quote", "collapsed_quote" -> SpanStyle(fontStyle = FontStyle.Italic, background = ink.copy(alpha = 0.07f))
                    else -> tgSpan(listOf(format.style), ink)
                }, start, end)
            }
        }.toAnnotatedString()
        TransformedText(words, OffsetMapping.Identity)
    }

/** A format bar button's face (app.js FORMAT_BUTTONS). */
private val FORMAT_FACES = mapOf("bold" to "B", "italic" to "I", "underline" to "U", "strike" to "S", "spoiler" to "▒",
    "code" to "</>", "pre" to "{}", "date" to "📅", "link" to "🔗", "quote" to "❝", "collapsed_quote" to "❝…", "clear" to "✕")

/** Both toolbar positions and the native selection menu share one set of commands. */
@Composable
internal fun TGFormatBar(store: TGStore, formatting: TGComposerFormatting, modern: Boolean) {
    val theme = LocalTGTheme.current
    AnimatedVisibility(formatting.visible) {
        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(top = if (modern) 6.dp else 0.dp),
            horizontalArrangement = Arrangement.spacedBy(if (modern) 6.dp else theme.emDp(0.2f)),
            verticalAlignment = Alignment.CenterVertically) {
            TGDraftFormat.STYLES.forEach { (style, name) ->
                val label = store.t(name)
                val face = FORMAT_FACES.getValue(style)
                val apply: () -> Unit = { formatting.apply(style) }
                if (!modern) TGButton(face, apply, label = label)
                else Box(Modifier.heightIn(min = 34.dp).clip(RoundedCornerShape(10.dp)).background(theme.text.copy(alpha = 0.08f))
                    .clickable(role = Role.Button, onClickLabel = label, onClick = apply)
                    .semantics { contentDescription = label }.padding(horizontal = 12.dp), contentAlignment = Alignment.Center) {
                    Text(face, style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush).merge(tgSpan(listOf(style), theme.text)
                        .copy(background = Color.Unspecified)))
                }
            }
        }
    }
}

// ---- «Buscar en el chat»

/** A day here as the core wants it: its midnight (in milliseconds). */
private fun tgMidnight(calendar: Calendar): Long = (calendar.clone() as Calendar).apply {
    set(Calendar.HOUR_OF_DAY, 0)
    set(Calendar.MINUTE, 0)
    set(Calendar.SECOND, 0)
    set(Calendar.MILLISECOND, 0)
}.timeInMillis

/**
 * «Buscar en el chat» (app.js searchInChat): words and a day, in «Clásico»'s sheet or «Moderno»'s. A result
 * goes to its message; a day without words, to its first message. In a topic it searches the topic.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGChatSearchSheet(store: TGStore, sheet: SheetState, modern: Boolean, tool: TGMessageTool.Search,
                               then: (() -> Unit) -> Unit, run: (suspend () -> Unit) -> Unit, gone: () -> Unit, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val shell by store.state.collectAsState()
    val locale = tgLocale(shell.language)
    val today = remember { tgMidnight(Calendar.getInstance()) }
    var query by remember { mutableStateOf(tool.query) }
    /** The day chosen (its midnight here), or none. */
    var day by remember { mutableStateOf<Long?>(null) }
    var found by remember { mutableStateOf<List<TGMessage>>(emptyList()) }
    var status by remember { mutableStateOf("") }
    var picking by remember { mutableStateOf(false) }
    val asked = remember { intArrayOf(0) }
    val goTo: (Long) -> Unit = { id -> then { run { store.conversation.jump(id) } } }
    val search: () -> Unit = {
        val words = query.trim()
        val chosen = day
        val request = ++asked[0]
        if (words.isEmpty() && chosen == null) {
            found = emptyList()
            status = ""
        } else scope.launch {
            status = store.t("Cargando...")
            val result = runCatching {
                store.conversation.search(words, chosen?.let { Calendar.getInstance().apply { timeInMillis = it } })
            }
            if (request != asked[0]) return@launch
            result.onSuccess { list ->
                if (words.isEmpty() && list.isNotEmpty()) goTo(list.first().id)
                else {
                    found = list
                    status = if (list.isEmpty()) store.t("Sin resultados.") else ""
                }
            }.onFailure { error ->
                if (error is kotlinx.coroutines.CancellationException) throw error
                found = emptyList()
                status = (error as? TGClientError.Core)?.message ?: store.t("Error")
            }
        }
    }
    LaunchedEffect(Unit) { if (query.isNotBlank()) search() }
    val dayLabel: (Long) -> String = { midnight ->
        when (midnight) {
            today -> store.t("Hoy")
            tgMidnight(Calendar.getInstance().apply { add(Calendar.DAY_OF_YEAR, -1) }) -> store.t("Ayer")
            else -> DateFormat.getDateInstance(DateFormat.MEDIUM, locale).format(java.util.Date(midnight))
        }
    }
    val stamp: (TGMessage) -> String = { message ->
        message.date?.let { DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT, locale).format(java.util.Date(it * 1000)) }
            ?: message.time
    }
    val field: @Composable () -> Unit = {
        val prompt = store.t("Buscar en el chat")
        BasicTextField(query, { query = it }, singleLine = true,
            textStyle = theme.style(TGTextStyle.BODY),
            cursorBrush = SolidColor(if (modern) theme.strong else theme.text),
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { search() }),
            modifier = Modifier.fillMaxWidth().semantics { contentDescription = prompt },
            decorationBox = { inner ->
                if (modern) {
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(theme.text.copy(alpha = 0.08f))
                        .padding(horizontal = 12.dp, vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Filled.Search, null, tint = theme.muted, modifier = Modifier.size(20.dp))
                        Spacer(Modifier.width(8.dp))
                        Box(Modifier.weight(1f)) {
                            if (query.isEmpty()) Text(prompt, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1)
                            inner()
                        }
                    }
                } else {
                    Box(Modifier.fillMaxWidth().clip(theme.buttonShape).background(theme.fill(theme.panel))
                        .border(1.dp, theme.line, theme.buttonShape)
                        .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.45f))) {
                        if (query.isEmpty()) Text(prompt, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1)
                        inner()
                    }
                }
            })
    }
    if (!modern) {
        TGSheet(gone, sheet, store.t("Buscar en el chat")) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                Box(Modifier.weight(1f)) { field() }
                TGButton(store.t("Buscar"), search, primary = true)
            }
            // The day: from today back, one at a time («‹» an earlier one, «›» a later one).
            Row(Modifier.padding(top = theme.emDp(0.3f)), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                val shownDay = day
                Text(store.t("Date") + ":", style = theme.small(0.9f, theme.muted))
                TGSymbolButton("‹", store.t("Date") + " −1", {
                    day = tgMidnight(Calendar.getInstance().apply { timeInMillis = shownDay ?: (today + 86_400_000L); add(Calendar.DAY_OF_YEAR, -1) })
                })
                Text(shownDay?.let(dayLabel) ?: "—", style = theme.small(1f, theme.strong, bold = true))
                TGSymbolButton("›", store.t("Date") + " +1", {
                    val next = tgMidnight(Calendar.getInstance().apply { timeInMillis = shownDay ?: today; add(Calendar.DAY_OF_YEAR, 1) })
                    day = if (next > today) null else next
                }, enabled = shownDay != null)
                if (shownDay != null) TGSymbolButton("×", store.t("Cancelar"), { day = null })
            }
            if (status.isNotEmpty()) Text(status, style = theme.small(0.9f, theme.muted),
                modifier = Modifier.padding(horizontal = theme.emDp(0.4f), vertical = theme.emDp(0.3f)))
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.5f).verticalScroll(rememberScrollState())) {
                found.forEach { message ->
                    TGSheetItem(stamp(message) + " " + (if (message.out) store.t("Tú") else message.sender) + ": " + message.quote().take(120), store = store, emoji = message.emoji) {
                        goTo(message.id)
                    }
                }
            }
            TGSheetItem(store.t("Cancelar"), onClick = close)
        }
    } else {
        TGToolModernSheet(sheet, store.t("Buscar en el chat"), store.t("Cancelar"), close, gone) {
            Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                field()
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Row(Modifier.clip(RoundedCornerShape(16.dp)).background(theme.text.copy(alpha = 0.08f))
                        .clickable(role = Role.Button) { picking = true }.padding(horizontal = 12.dp, vertical = 7.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Filled.DateRange, null, tint = theme.controlStrong, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(6.dp))
                        Text(day?.let(dayLabel) ?: store.t("Date"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                    if (day != null) IconButton({ day = null; search() }) {
                        Icon(Icons.Filled.Close, store.t("Cancelar"), tint = theme.muted)
                    }
                }
                if (status.isNotEmpty()) Text(status, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                Column(Modifier.tgSheetCap(0.55f).verticalScroll(rememberScrollState())) {
                    found.forEach { message ->
                        Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                            .clickable(role = Role.Button, onClickLabel = store.t("Go to message")) { goTo(message.id) }
                            .padding(horizontal = 4.dp, vertical = 8.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(if (message.out) store.t("Tú") else message.sender, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true,
                                    color = theme.peer(message.peerStyle).nameColor(theme.dark) ?: theme.strong), maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                                Text(stamp(message), style = theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush))
                            }
                            TGInlineLabel(store, message.quote(), message.emoji, style = theme.style(TGTextStyle.BODY), maxLines = 2, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
            }
        }
        if (picking) {
            val dates = rememberDatePickerState(
                initialSelectedDateMillis = (day ?: today).let { local ->
                    // The picker counts days in UTC.
                    val here = Calendar.getInstance().apply { timeInMillis = local }
                    Calendar.getInstance(TimeZone.getTimeZone("UTC")).apply {
                        clear()
                        set(here.get(Calendar.YEAR), here.get(Calendar.MONTH), here.get(Calendar.DAY_OF_MONTH))
                    }.timeInMillis
                },
                selectableDates = object : SelectableDates {
                    override fun isSelectableDate(utcTimeMillis: Long) = utcTimeMillis <= System.currentTimeMillis()
                },
            )
            val configuration = LocalConfiguration.current
            val localized = remember(configuration, locale) { android.content.res.Configuration(configuration).apply { setLocale(locale) } }
            TGModernMaterial {
                    DatePickerDialog(onDismissRequest = { picking = false }, confirmButton = {
                        TextButton({
                            picking = false
                            dates.selectedDateMillis?.let { utc ->
                                val picked = Calendar.getInstance(TimeZone.getTimeZone("UTC")).apply { timeInMillis = utc }
                                day = Calendar.getInstance().apply {
                                    clear()
                                    set(picked.get(Calendar.YEAR), picked.get(Calendar.MONTH), picked.get(Calendar.DAY_OF_MONTH))
                                }.timeInMillis
                                search()
                            }
                        }) { Text(store.t("Buscar"), color = theme.controlStrong) }
                    }, dismissButton = {
                        TextButton({ picking = false }) { Text(store.t("Cancelar"), color = theme.controlStrong) }
                    }, colors = DatePickerDefaults.colors(containerColor = theme.fill(theme.panel))) {
                        // Inside the dialog: its own window gives the device's language back.
                        CompositionLocalProvider(LocalConfiguration provides localized) {
                            DatePicker(dates, title = null, showModeToggle = false,
                                colors = DatePickerDefaults.colors(containerColor = theme.fill(theme.panel)))
                        }
                    }
            }
        }
    }
}

/** One shared rail and emoji pattern for a reply, quote, or preview. Decorations don't affect measurement. */
@Composable
private fun TGPeerBlock(
    store: TGStore?, style: TGPeerStyle, fallback: Color, modern: Boolean, panel: Boolean = false,
    modifier: Modifier = Modifier, content: @Composable (Color) -> Unit,
) {
    val theme = LocalTGTheme.current
    val colors = style.nameColors(theme.dark)
    val accent = colors.firstOrNull() ?: fallback
    Box(modifier.clip(RoundedCornerShape(if (modern) 6.dp else 2.dp))
        .then(if (panel) Modifier.background(theme.panel) else Modifier)
        .background(accent.copy(alpha = 0.10f))) {
        if (store != null && style.icon != null) TGPeerPattern(store, style.icon, accent, Modifier.matchParentSize())
        Box(Modifier.matchParentSize()) {
            TGPeerStripe(colors.ifEmpty { listOf(fallback) }, Modifier.fillMaxHeight())
        }
        val vertical = if (modern) 4.dp else 3.dp
        Box(Modifier.padding(start = 10.dp, end = 7.dp, top = vertical, bottom = vertical)) { content(accent) }
    }
}

@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
@Composable
internal fun TGReplyPreview(
    store: TGStore, chat: TGChat, candidate: TGMessage?, reply: TGMessage, modern: Boolean,
    fallback: Color, quiet: Color, jump: (() -> Unit)?, menu: (() -> Unit)?,
) {
    val theme = LocalTGTheme.current
    // A cross-chat quote may share its message id with an unrelated local message.
    val original = candidate.takeIf { reply.quotePeer == null || reply.quotePeer == chat.id }
    val fragment = reply.replyQuote.ifBlank { original?.quote().orEmpty() }
    val quotedEmoji = when {
        original == null -> emptyList()
        reply.replyQuote.isEmpty() -> original.emoji
        else -> tgQuotedEmoji(original, reply.replyQuote, reply.quoteOffset)
    }
    val source = original?.authorStyle(chat)?.takeUnless { it.isEmpty } ?: reply.replyStyle
    val style = theme.peer(store.peerPalette.apply(source))
    val name = original?.who(store, chat) ?: reply.replySender
        ?: reply.quotePeer?.let { store.chats.state.value.chat(it)?.name } ?: "↩"
    val custom = !style.isEmpty
    val textColor = if (custom) theme.text else quiet
    val action = if (jump == null) Modifier else Modifier.combinedClickable(role = Role.Button,
        onClickLabel = store.t("Go to message"), onClick = jump, onLongClick = menu)
    TGPeerBlock(store, style, if (custom) theme.strong else fallback, modern, panel = custom, modifier = action) { accent ->
        if (modern) {
            Column {
                Text(name, style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = accent), maxLines = tgReadableLines())
                if (fragment.isNotBlank()) TGInlineLabel(store, fragment, quotedEmoji,
                    style = theme.style(TGTextStyle.FOOTNOTE, color = textColor), maxLines = tgReadableLines(),
                    overflow = TextOverflow.Ellipsis)
            }
        } else {
            val label = buildAnnotatedString {
                withStyle(SpanStyle(color = accent)) { append(name); if (fragment.isNotBlank()) append(": ") }
                append(fragment)
            }
            TGInlineLabel(store, label, quotedEmoji.map { it.copy(at = it.at + name.length + 2) },
                style = theme.small(0.82f, textColor),
                maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
        }
    }
}

/** The composer's reply bar follows the same author as a reply in the conversation. */
@Composable
internal fun TGReplyTarget(
    store: TGStore, chat: TGChat, target: TGMessage, editing: Boolean, modern: Boolean, modifier: Modifier,
) {
    val theme = LocalTGTheme.current
    val style = if (editing) TGPeerStyle() else theme.peer(store.peerPalette.apply(target.authorStyle(chat)))
    val name = if (editing) store.t("Editando mensaje") else target.who(store, chat)
    val photo = !editing && target.album != null && target.visual
    val quote = if (photo) store.t(target.mediaLabel ?: "Foto") + " × 1" else target.quote()
    val emoji = if (photo) emptyList() else target.emoji
    TGPeerBlock(store, style, theme.strong, modern, modifier = modifier) { accent ->
      Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (photo) TGMediaPreview(store, chat.id, target, 38.dp, theme.panel, theme.text,
            shape = RoundedCornerShape(5.dp), modern = modern, tile = DpSize(38.dp, 38.dp))
        if (modern) {
            Column {
                Text(name, style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = accent), maxLines = tgReadableLines())
                TGInlineLabel(store, quote, emoji, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted),
                    maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
            }
        } else {
            val label = buildAnnotatedString {
                withStyle(SpanStyle(color = accent)) {
                    if (!editing) append(store.t("Respondiendo a") + " ")
                    append(name + ": ")
                }
                append(quote)
            }
            TGInlineLabel(store, label, emoji, style = theme.small(0.82f, theme.muted),
                maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
        }
      }
    }
}

@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
@Composable
internal fun TGLinkPreviewCard(
    store: TGStore, chat: TGChat, message: TGMessage, page: TGLinkPreview, author: TGPeerStyle, modern: Boolean,
    fallback: Color, ink: Color, menu: (() -> Unit)?,
) {
    val theme = LocalTGTheme.current
    val context = LocalTGTextLinks.current
    val custom = !author.isEmpty
    val textColor = if (custom) theme.text else ink
    val action = if (!context.links || context.follow == null) Modifier else Modifier.combinedClickable(role = Role.Button,
        onClick = { context.follow.invoke(TGTextLink(TGTextLink.Kind.WEB, page.url)) }, onLongClick = menu)
    TGPeerBlock(store, author, if (custom) theme.strong else fallback, modern, panel = custom, modifier = action) { accent ->
        val heading = if (modern) theme.style(TGTextStyle.FOOTNOTE, bold = true, color = textColor)
            else theme.small(0.85f, textColor, bold = true)
        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(page.site, style = heading.copy(color = accent), maxLines = 1, overflow = TextOverflow.Ellipsis)
            if (page.title.isNotEmpty()) Text(page.title, style = heading, maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (page.summary.isNotEmpty()) Text(page.summary, style = heading.copy(fontWeight = FontWeight.Normal),
                maxLines = 4, overflow = TextOverflow.Ellipsis)
            if (page.photo && store.state.value.inlineMedia) {
                val url = store.client.resource("/media", mapOf("peer" to chat.id.toString(), "id" to message.id.toString(),
                    "thumb" to "1"))
                key(url) {
                    // 5.0.1: through the media cache, as the message's own pictures: scrolling back downloaded and
                    // decoded the photo again, and the card grew when it arrived.
                    // 5.1: its box is reserved before the photo comes (the card grew under the reader when it did),
                    // and it is decoded at the size it is drawn. Only a photo that cannot come gives its room back.
                    val compact = message.previewSize == "small"
                    val side = if (compact) 72.dp else if (message.previewSize == "large") 332.dp else 268.dp
                    val decodeSide = tgPreviewSide(side)
                    var missing by remember { mutableStateOf(false) }
                    val photo by produceState(mediaCache.get(url)) {
                        if (value == null) value = fetchImage(url, decodeSide, fit = true)?.also { mediaCache.keep(url, it) }
                        if (value == null) missing = true
                    }
                    if (!missing) Box(Modifier.widthIn(max = side).fillMaxWidth().aspectRatio(if (compact) 1f else 16f / 9f)
                        .clip(RoundedCornerShape(4.dp)), contentAlignment = Alignment.Center) {
                        photo?.let { Image(it, null, modifier = Modifier.matchParentSize(), contentScale = ContentScale.Fit) }
                    }
                }
            }
        }
    }
}
