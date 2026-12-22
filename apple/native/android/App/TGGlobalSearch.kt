package org.tgas.nativeui

import android.app.DatePickerDialog
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.text.DateFormat
import java.util.Calendar
import java.util.Date

private val mediaFilters = linkedMapOf("all" to "All", "photos" to "Photos", "video" to "Videos", "files" to "Files",
    "music" to "Music", "voice" to "Voice messages", "links" to "Links", "gifs" to "GIF", "round" to "Video messages", "polls" to "Polls")
private val sourceFilters = linkedMapOf("all" to "All", "users" to "Private chats", "groups" to "Groups", "channels" to "Channels")

@Composable
internal fun TGGlobalFilterBar(store: TGStore, chats: TGChatsState, modern: Boolean) {
    val owner = chats.account ?: return
    val postsOwner by store.rememberShell { it.publicPostsOwner }
    var show by remember(owner) { mutableStateOf(false) }
    val filters = chats.filters
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 12.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
        TGComposeButton(store.t("Search filters"), modern, { show = true }, primary = filters.active)
        if (postsOwner == owner) {
            TGComposeButton(store.t("Public posts"), modern, {
                if (store.state.value.publicPostsOwner == owner) store.openPanel("posts")
            })
        }
        if (filters.active) {
            val names = listOfNotNull(
                if (filters.kind != "all") mediaFilters[filters.kind] else null,
                if (filters.scope != "all") sourceFilters[filters.scope] else null,
                if (filters.archived) "Archived chats" else null,
                if (filters.minDate + filters.maxDate > 0) "Date" else null)
            Text(names.joinToString(" · ") { store.t(it) }, Modifier.widthIn(max = 220.dp),
                style = theme.small(0.82f, theme.secondary, brush = theme.secondaryBrush), maxLines = 1, overflow = TextOverflow.Ellipsis)
            TGComposeButton(store.t("Reset"), modern, { store.chats.filterSearch(TGGlobalFilters()) })
        }
    }
    if (!show) return
    var edit by remember(owner) { mutableStateOf(filters) }
    var calendar by remember { mutableStateOf<Boolean?>(null) }
    val datesOK = edit.minDate == 0L || edit.maxDate == 0L || edit.minDate < edit.maxDate
    TGComposeForm(store, store.t("Search filters"), store.t("Apply"), modern, datesOK, submit = {
        val ok = store.state.value.account == owner && !store.state.value.locked
        if (ok) store.chats.filterSearch(edit)
        ok
    }, onGone = { show = false }) {
        TGSearchOptions(store, modern, "Media type", mediaFilters, edit.kind) { edit = edit.copy(kind = it) }
        TGSearchOptions(store, modern, "Chat type", sourceFilters, edit.scope) { edit = edit.copy(scope = it) }
        TGComposeToggle(store.t("Archived chats only"), edit.archived, { edit = edit.copy(archived = it) }, modern)
        for (start in listOf(true, false)) {
            val value = if (start) edit.minDate else edit.maxDate
            val date = if (value == 0L) "" else " · " + DateFormat.getDateInstance(DateFormat.MEDIUM)
                .format(Date(value * 1000L - if (start) 0L else 1L))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                TGComposeButton(store.t(if (start) "From date" else "To date") + date, modern, { calendar = start }, modifier = Modifier.weight(1f))
                if (value > 0) TGComposeButton(store.t("Clear"), modern, {
                    edit = if (start) edit.copy(minDate = 0) else edit.copy(maxDate = 0)
                })
            }
        }
        if (!datesOK) Text(store.t("Check the date range."), style = theme.small(0.9f, theme.danger))
        else if (edit.active && !edit.accepts(chats.query)) Text(store.t("Enter two characters or select a media type."), style = theme.small(0.9f, theme.secondary, brush = theme.secondaryBrush))
        TGComposeButton(store.t("Reset"), modern, { edit = TGGlobalFilters() })
    }
    calendar?.let { start ->
        val context = LocalContext.current
        DisposableEffect(start, context) {
            val date = Calendar.getInstance()
            val old = if (start) edit.minDate else edit.maxDate
            if (old > 0) date.timeInMillis = old * 1000L - if (start) 0L else 1L
            val dialog = DatePickerDialog(context, { _, y, m, d ->
                // Exclusive upper bound: midnight of the following local day, including DST changes.
                date.clear()
                date.set(y, m, d)
                if (!start) date.add(Calendar.DAY_OF_MONTH, 1)
                val value = date.timeInMillis / 1000L
                edit = if (start) edit.copy(minDate = value) else edit.copy(maxDate = value)
            }, date.get(Calendar.YEAR), date.get(Calendar.MONTH), date.get(Calendar.DAY_OF_MONTH))
            dialog.datePicker.minDate = 1_375_315_200_000L
            dialog.datePicker.maxDate = System.currentTimeMillis()
            dialog.setOnDismissListener { calendar = null }
            dialog.show()
            onDispose { dialog.dismiss() }
        }
    }
}

@Composable
private fun TGSearchOptions(store: TGStore, modern: Boolean, title: String, choices: Map<String, String>, choice: String, set: (String) -> Unit) {
    val theme = LocalTGTheme.current
    Text(store.t(title), style = theme.style(TGTextStyle.HEADLINE, bold = true))
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        choices.forEach { (key, name) ->
            TGComposeButton(store.t(name), modern, { set(key) }, modifier = Modifier.semantics { selected = key == choice }, primary = key == choice)
        }
    }
}

@Composable
internal fun TGGlobalNext(store: TGStore, chats: TGChatsState, modern: Boolean) {
    val theme = LocalTGTheme.current
    val problem = chats.searchError
    Column(Modifier.fillMaxWidth().padding(12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        if (problem != null) {
            Text(problem, style = theme.small(0.9f, theme.secondary, brush = theme.secondaryBrush))
            TGComposeButton(store.t("Reintentar"), modern, store.chats::nextSearchPage)
        } else {
            TGSpinner(theme.muted)
            if (!chats.searching && !LocalTGChatCovered.current) LaunchedEffect(chats.global?.next) {
                if (store.chats.state.value.global === chats.global) store.chats.nextSearchPage()
            }
        }
    }
}

internal fun tgOpenGlobalMessage(store: TGStore, chats: TGChatsState, item: TGFoundMessage, open: (TGGalleryTarget) -> Unit) {
    val shell = store.state.value
    if (shell.locked || shell.account != chats.account) return
    val chat = chats.chat(item.peer) ?: chats.global?.chats?.find { it.id == item.peer } ?: TGChat(item.peer, item.name)
    val target = TGGalleryTarget(item.peer, chat, item.id, topic = item.topic?.takeIf { it > 0 }?.let { TGForumTopic(it, chat.name) })
    open(target)
    store.launch { target.reveal(store, shell.revision) }
}
