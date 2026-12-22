// 5.1.1: «Buscar en el chat» as Telegram does it. The chat's header becomes a field, the composer a bar with
// «3 of 12», the arrows and the calendar, and each result is gone to in the chat itself (the newest first), or
// picked from a list over the messages. The sheet of 5.1 (TGChatSearchSheet) stays behind «Classic in-chat search».
package org.tgas.nativeui

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.SizeTransform
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDefaults
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.text.DateFormat
import java.util.Calendar
import java.util.TimeZone

/** 5.1.1: where a search belongs: the account and the chat, the topic or the post whose comments these are. A
 *  post's comments keep their channel and post while their messages move to the discussion group's peer. */
internal fun TGConversationState.searchPlace(): Any? =
    peer?.let { listOf(account, discussion?.source ?: it, discussion?.post, topic?.id) }

/**
 * 5.1.1: the search in the open chat, as Telegram's (owned by [TGConversation], which ends it when the chat closes
 * or changes). What it shows is Compose state, read by the chat screens of both designs.
 */
class TGChatFinder internal constructor(
    private val store: TGStore,
    private val conversation: TGConversation,
    private val scope: CoroutineScope,
) {
    /** Searching: the chat's header is the field and its composer the bar of results. */
    var active by mutableStateOf(false)
        private set
    /** The chat it searches ([searchPlace]); another chat's screen does not show it. */
    var place by mutableStateOf<Any?>(null)
        private set
    var query by mutableStateOf("")
        private set
    /** What the last search found, the newest first, and the one gone to. */
    var results by mutableStateOf<List<TGMessage>>(emptyList())
        private set
    var index by mutableIntStateOf(0)
        private set
    /** A search is on its way (or waiting for the typing to pause). */
    var searching by mutableStateOf(false)
        private set
    /** The search for [query] has answered: no results then reads «No results». */
    var searched by mutableStateOf(false)
        private set
    /** Why the last search failed (the core's reason); null when it did not. */
    var failure by mutableStateOf<String?>(null)
        private set
    /** The results as a list over the messages instead of in the chat. */
    var listing by mutableStateOf(false)
        private set
    /** Bumped when the field should take the keyboard. */
    var fieldFocus by mutableIntStateOf(0)
        private set

    private var asking: Job? = null
    private var dating: Job? = null
    /** Only the newest request may answer: each new query (and the end) makes the older ones stale. */
    private var serial = 0
    /** Jumps go one at a time, and one already overtaken by a newer result is skipped. */
    private val jumps = Mutex()
    private var target: Long? = null

    /** Starts searching the open chat; with [words] (a hashtag) they are searched at once, else the keyboard opens. */
    fun start(words: String = "") {
        val where = conversation.state.value.searchPlace() ?: return
        end()
        place = where
        active = true
        query = words
        if (words.isBlank()) fieldFocus++ else submit()
    }

    /** The field now says [text]: searched once typing pauses. */
    fun type(text: String) {
        if (!active || text == query) return
        query = text
        ask(text, pause = 350L)
    }

    /** «Search» on the keyboard: no need to wait for the pause. */
    fun submit() {
        if (active) ask(query, pause = 0L)
    }

    /** Empties the field and gives it the keyboard again. */
    fun clear() {
        if (!active) return
        query = ""
        ask("", pause = 0L)
        fieldFocus++
    }

    private fun ask(text: String, pause: Long) {
        asking?.cancel()
        val request = ++serial
        failure = null
        val words = text.trim()
        if (words.isEmpty()) {
            results = emptyList()
            index = 0
            listing = false
            searching = false
            searched = false
            return
        }
        searching = true
        searched = false
        val where = place
        asking = scope.launch {
            if (pause > 0) delay(pause)
            val answer = runCatching { conversation.search(words) }
            answer.exceptionOrNull()?.let { if (it is CancellationException) throw it }
            if (request != serial || !active || place != where || conversation.state.value.searchPlace() != where) return@launch
            searching = false
            searched = true
            answer.onSuccess { list ->
                val found = list.distinctBy { it.id }.sortedByDescending { it.id }
                results = found
                index = 0
                if (found.isEmpty()) listing = false
                found.firstOrNull()?.let { go(it.id) }
            }.onFailure { error ->
                results = emptyList()
                listing = false
                failure = (error as? TGClientError.Core)?.message ?: store.t("Error")
            }
        }
    }

    /** The up arrow: the next older result. */
    fun older() {
        if (searching || index >= results.lastIndex) return
        index++
        go(results[index].id)
    }

    /** The down arrow: the next newer result. */
    fun newer() {
        if (searching || index <= 0) return
        index--
        go(results[index].id)
    }

    /** A result picked from the list: the list closes and the chat goes to it. */
    fun choose(position: Int) {
        val message = results.getOrNull(position) ?: return
        listing = false
        index = position
        go(message.id)
    }

    fun toggleList() {
        listing = !listing && results.isNotEmpty()
    }

    /** The calendar: the chat goes to the first message of [day] (as the old sheet's day without words). */
    fun jumpToDay(day: Calendar) {
        if (!active) return
        val where = place
        dating?.cancel()
        dating = scope.launch {
            val answer = runCatching { conversation.search("", day) }
            answer.exceptionOrNull()?.let { if (it is CancellationException) throw it }
            if (!active || place != where || conversation.state.value.searchPlace() != where) return@launch
            answer.onSuccess { list ->
                val first = list.firstOrNull()
                if (first == null) store.showToast(store.t("No results"))
                else {
                    listing = false
                    go(first.id)
                }
            }.onFailure { error -> store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error")) }
        }
    }

    /** «Cancelar», back, or the chat closing: the header and the composer come back; the chat stays where it is. */
    fun end() {
        asking?.cancel()
        asking = null
        dating?.cancel()
        dating = null
        serial++
        target = null
        active = false
        place = null
        query = ""
        results = emptyList()
        index = 0
        searching = false
        searched = false
        failure = null
        listing = false
    }

    /** The chat brings [id] into view and lights it (the conversation's own jump, which loads what is around it). */
    private fun go(id: Long) {
        target = id
        scope.launch {
            jumps.withLock {
                if (target != id || !active) return@withLock
                conversation.jump(id)
            }
        }
    }
}

/** 5.1.1: whether this chat screen shows the search: it is the screen on top and the search is its chat's. */
@Composable
internal fun rememberChatSearching(store: TGStore, conversation: TGConversationState?): Boolean {
    val finder = store.conversation.finder
    val active = LocalTGChatActive.current
    return finder.active && active && conversation != null && finder.place == conversation.searchPlace()
}

/** 5.1.1: «Cancelar»: the keyboard goes down with the field. */
@Composable
internal fun rememberChatSearchCancel(finder: TGChatFinder): () -> Unit {
    val keyboard = LocalSoftwareKeyboardController.current
    val focus = LocalFocusManager.current
    return remember(finder, keyboard, focus) {
        {
            keyboard?.hide()
            focus.clearFocus()
            finder.end()
        }
    }
}

/** 5.1.1: back while searching ends the search, not the chat. */
@Composable
internal fun TGChatSearchBack(finder: TGChatFinder, searching: Boolean) {
    val cancel = rememberChatSearchCancel(finder)
    // A screen opened over the chat (a sender's profile) closes first.
    BackHandler(enabled = searching && !LocalTGChatCovered.current) { cancel() }
}

/** 5.1.1: the header or the composer, and the search's own while searching: they fade into each other. */
@Composable
internal fun TGChatSearchSwap(searching: Boolean, label: String, search: @Composable () -> Unit, content: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    AnimatedContent(searching, transitionSpec = {
        (fadeIn(theme.spring()) togetherWith fadeOut(theme.spring())).using(SizeTransform(clip = false) { _, _ -> theme.spring() })
    }, label = label) { shown -> if (shown) search() else content() }
}

/** The field of both headers: the keyboard opens when the search starts empty; «Search» searches at once. */
@Composable
private fun TGChatSearchField(store: TGStore, finder: TGChatFinder, modern: Boolean, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    val keyboard = LocalSoftwareKeyboardController.current
    val focus = remember { FocusRequester() }
    val asked = finder.fieldFocus
    LaunchedEffect(asked) {
        if (asked == 0) return@LaunchedEffect
        // The field may be measured a frame after it came in (the header fading into it).
        repeat(5) {
            withFrameNanos {}
            if (runCatching { focus.requestFocus() }.isSuccess) {
                keyboard?.show()
                return@LaunchedEffect
            }
        }
    }
    val prompt = store.t("Buscar en el chat")
    BasicTextField(finder.query, finder::type, singleLine = true,
        textStyle = if (modern) theme.style(TGTextStyle.BODY, color = theme.text, brush = theme.textBrush) else theme.style(TGTextStyle.BODY),
        cursorBrush = SolidColor(if (modern) theme.strong else theme.text),
        keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = {
            finder.submit()
            keyboard?.hide()
        }),
        modifier = modifier.fillMaxWidth().focusRequester(focus).semantics { contentDescription = prompt },
        decorationBox = { inner ->
            Box(contentAlignment = Alignment.CenterStart) {
                if (finder.query.isEmpty()) Text(prompt, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1,
                    overflow = TextOverflow.Ellipsis)
                inner()
            }
        })
}

/**
 * 5.1.1: «Moderno»'s header while searching, as Telegram's toolbar: the arrow that ends the search, the field and
 * its «×». [bar] is the header's own strip (or island of glass), [field] the glass pill the field sits on and
 * [circle] the arrow's glass circle, when the chat is drawn under glass.
 */
@Composable
internal fun TGModernChatSearchHeader(store: TGStore, finder: TGChatFinder, bar: Modifier, field: Modifier = Modifier,
                                      circle: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    val cancel = rememberChatSearchCancel(finder)
    Row(bar.heightIn(min = 60.dp), verticalAlignment = Alignment.CenterVertically) {
        IconButton(cancel, circle) {
            Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Cancelar"), tint = theme.controlStrong)
        }
        Row(Modifier.weight(1f).heightIn(min = 48.dp).then(field).padding(start = 8.dp),
            verticalAlignment = Alignment.CenterVertically) {
            TGChatSearchField(store, finder, modern = true, Modifier.weight(1f))
            if (finder.query.isNotEmpty()) IconButton(finder::clear) {
                Icon(Icons.Filled.Close, store.t("Quitar"), tint = theme.secondary)
            }
        }
    }
}

/** 5.1.1: «Clásico»'s bar while searching: the classic field, «×» and «Cancelar». */
@Composable
internal fun TGClassicChatSearchHeader(store: TGStore, finder: TGChatFinder) {
    val theme = LocalTGTheme.current
    val cancel = rememberChatSearchCancel(finder)
    TGBar {
        Row(Modifier.weight(1f).clip(theme.buttonShape).background(theme.fill(theme.panel)).border(1.dp, theme.line, theme.buttonShape)
            .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.45f)), verticalAlignment = Alignment.CenterVertically) {
            TGChatSearchField(store, finder, modern = false, Modifier.weight(1f))
        }
        if (finder.query.isNotEmpty()) TGSymbolButton("×", store.t("Quitar"), finder::clear)
        TGButton(store.t("Cancelar"), cancel)
    }
}

/** What the bar says in its middle: «3 of 12», «No results», why it failed, or nothing while the field is empty. */
private fun TGChatFinder.summary(store: TGStore): String? = when {
    failure != null -> failure
    query.isBlank() -> null
    results.isNotEmpty() -> store.t("{current} of {total}").replace("{current}", (index + 1).toString())
        .replace("{total}", results.size.toString())
    searched -> store.t("No results")
    else -> null
}

/**
 * 5.1.1: the bar that takes the composer's place while searching: the calendar, the list, «3 of 12» (or the search
 * on its way) and the arrows (up: an older result, down: a newer one).
 */
@Composable
internal fun TGChatSearchBar(store: TGStore, finder: TGChatFinder, modern: Boolean) {
    val theme = LocalTGTheme.current
    var picking by remember { mutableStateOf(false) }
    val busy = finder.searching && finder.failure == null
    val text = finder.summary(store)
    val found = finder.results.isNotEmpty()
    val canOlder = !finder.searching && finder.index < finder.results.lastIndex
    val canNewer = !finder.searching && finder.index > 0
    val listLabel = store.t(if (finder.listing) "Show results in the chat" else "Show results as a list")
    if (modern) {
        Box(Modifier.fillMaxWidth().background(if (theme.transparent) Color.Transparent else theme.fill(theme.bar))
            .padding(horizontal = 8.dp, vertical = 6.dp)) {
            Row(Modifier.fillMaxWidth().heightIn(min = 46.dp).then(if (theme.transparent) Modifier.tgGlass(theme, RoundedCornerShape(23.dp))
                else Modifier), verticalAlignment = Alignment.CenterVertically) {
                IconButton({ picking = true }) { Icon(Icons.Filled.DateRange, store.t("Jump to date"), tint = theme.controlStrong) }
                if (found) IconButton(finder::toggleList) {
                    Icon(if (finder.listing) TGModernIcons.Chat else Icons.AutoMirrored.Filled.List, listLabel, tint = theme.controlStrong)
                }
                Box(Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite }, contentAlignment = Alignment.Center) {
                    if (busy) {
                        val loading = store.t("Cargando...")
                        CircularProgressIndicator(Modifier.size(20.dp).semantics { contentDescription = loading },
                            color = theme.controlStrong, strokeWidth = 2.dp)
                    } else if (text != null) {
                        Text(text, style = theme.style(TGTextStyle.SUBHEADLINE, color = if (finder.failure != null) theme.danger else theme.text),
                            textAlign = TextAlign.Center, maxLines = tgReadableLines(2), overflow = TextOverflow.Ellipsis)
                    }
                }
                IconButton(finder::older, enabled = canOlder) {
                    Icon(Icons.Filled.KeyboardArrowUp, store.t("Previous result"),
                        tint = if (canOlder) theme.controlStrong else theme.muted.copy(alpha = 0.5f))
                }
                IconButton(finder::newer, enabled = canNewer) {
                    Icon(Icons.Filled.KeyboardArrowDown, store.t("Next result"),
                        tint = if (canNewer) theme.controlStrong else theme.muted.copy(alpha = 0.5f))
                }
            }
        }
    } else {
        Row(Modifier.fillMaxWidth().tgPanel(theme).tgTopLine(theme.line).padding(theme.emDp(0.4f)),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
            TGSymbolButton("▦", store.t("Jump to date"), { picking = true })
            if (found) TGButton("≣", finder::toggleList, symbol = "≣", label = listLabel, primary = finder.listing)
            Box(Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite }, contentAlignment = Alignment.Center) {
                if (busy) {
                    val loading = store.t("Cargando...")
                    Box(Modifier.semantics { contentDescription = loading }) { TGSpinner(theme.muted) }
                } else if (text != null) {
                    Text(text, style = theme.small(0.9f, if (finder.failure != null) theme.danger else theme.text),
                        textAlign = TextAlign.Center, maxLines = tgReadableLines(2), overflow = TextOverflow.Ellipsis)
                }
            }
            TGSymbolButton("▲", store.t("Previous result"), finder::older, enabled = canOlder)
            TGSymbolButton("▼", store.t("Next result"), finder::newer, enabled = canNewer)
        }
    }
    if (picking) TGChatSearchDayPicker(store, { picking = false }) { day -> finder.jumpToDay(day) }
}

/** A day here as the calendar gives it back: its midnight. */
private fun tgDayStart(calendar: Calendar): Calendar = (calendar.clone() as Calendar).apply {
    set(Calendar.HOUR_OF_DAY, 0)
    set(Calendar.MINUTE, 0)
    set(Calendar.SECOND, 0)
    set(Calendar.MILLISECOND, 0)
}

/** 5.1.1: the calendar of «Jump to date» (both designs): days up to today. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGChatSearchDayPicker(store: TGStore, dismiss: () -> Unit, pick: (Calendar) -> Unit) {
    val theme = LocalTGTheme.current
    val shell by store.state.collectAsState()
    val locale = tgLocale(shell.language)
    val dates = rememberDatePickerState(
        initialSelectedDateMillis = remember {
            // The picker counts days in UTC.
            val here = Calendar.getInstance()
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
        DatePickerDialog(onDismissRequest = dismiss, confirmButton = {
            TextButton({
                dismiss()
                dates.selectedDateMillis?.let { utc ->
                    val picked = Calendar.getInstance(TimeZone.getTimeZone("UTC")).apply { timeInMillis = utc }
                    pick(tgDayStart(Calendar.getInstance().apply {
                        clear()
                        set(picked.get(Calendar.YEAR), picked.get(Calendar.MONTH), picked.get(Calendar.DAY_OF_MONTH))
                    }))
                }
            }) { Text(store.t("Buscar"), color = theme.controlStrong) }
        }, dismissButton = {
            TextButton(dismiss) { Text(store.t("Cancelar"), color = theme.controlStrong) }
        }, colors = DatePickerDefaults.colors(containerColor = theme.fill(theme.panel))) {
            // Inside the dialog: its own window gives the device's language back.
            CompositionLocalProvider(LocalConfiguration provides localized) {
                DatePicker(dates, title = null, showModeToggle = false,
                    colors = DatePickerDefaults.colors(containerColor = theme.fill(theme.panel)))
            }
        }
    }
}

/**
 * 5.1.1: the results as a list over the messages (between the header and the bar): who wrote each, when, and a line
 * or two of it. A tap closes the list and goes to it in the chat. [top] keeps the first row clear of a glass header.
 */
@Composable
internal fun TGChatSearchResults(store: TGStore, finder: TGChatFinder, modern: Boolean, modifier: Modifier = Modifier,
                                 top: androidx.compose.ui.unit.Dp = 0.dp) {
    val theme = LocalTGTheme.current
    val shell by store.state.collectAsState()
    val locale = tgLocale(shell.language)
    val formats = remember(locale) {
        DateFormat.getTimeInstance(DateFormat.SHORT, locale) to DateFormat.getDateInstance(DateFormat.SHORT, locale)
    }
    // Today's results say their time; older ones their date (as Telegram's list).
    val today = remember { tgDayStart(Calendar.getInstance()).timeInMillis }
    val stamp: (TGMessage) -> String = { message ->
        message.date?.let { seconds ->
            val at = java.util.Date(seconds * 1000)
            if (seconds * 1000 >= today) formats.first.format(at) else formats.second.format(at)
        } ?: message.time
    }
    LazyColumn(modifier.fillMaxSize().tgBackground(theme),
        contentPadding = PaddingValues(top = top + if (modern) 4.dp else 0.dp, bottom = if (modern) 4.dp else 0.dp)) {
        itemsIndexed(finder.results, key = { _, message -> message.id }) { position, message ->
            val current = position == finder.index
            val who = if (message.out) store.t("Tú") else message.sender
            if (modern) {
                Column(Modifier.fillMaxWidth()
                    .then(if (current) Modifier.background(theme.selected.copy(alpha = 0.6f)) else Modifier)
                    .clickable(role = Role.Button, onClickLabel = store.t("Go to message")) { finder.choose(position) }
                    .padding(horizontal = 16.dp, vertical = 10.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(who, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true,
                            color = theme.peer(message.peerStyle).nameColor(theme.dark) ?: theme.strong), maxLines = tgReadableLines(),
                            overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                        Spacer(Modifier.width(8.dp))
                        Text(stamp(message), style = theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush))
                    }
                    TGInlineLabel(store, message.quote(), message.emoji, style = theme.style(TGTextStyle.BODY, color = theme.text, brush = theme.textBrush),
                        maxLines = tgReadableLines(2), overflow = TextOverflow.Ellipsis)
                }
            } else {
                Column(Modifier.fillMaxWidth()
                    .then(if (current) Modifier.background(theme.selected) else Modifier)
                    .tgSeparator(theme, "solid", color = theme.line)
                    .clickable(role = Role.Button, onClickLabel = store.t("Go to message")) { finder.choose(position) }
                    .padding(horizontal = theme.emDp(0.7f), vertical = theme.emDp(0.45f))) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(who, style = theme.small(0.9f, theme.strong, bold = true), maxLines = tgReadableLines(),
                            overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                        Spacer(Modifier.width(theme.emDp(0.4f)))
                        Text(stamp(message), style = theme.small(0.8f, theme.muted))
                    }
                    TGInlineLabel(store, message.quote(), message.emoji, style = theme.small(0.9f, theme.text, brush = theme.textBrush),
                        maxLines = tgReadableLines(2), overflow = TextOverflow.Ellipsis)
                }
            }
        }
    }
}
