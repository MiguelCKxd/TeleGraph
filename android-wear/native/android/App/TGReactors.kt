// 4.3 (point 10): who reacted to a message, as Telegram shows it on a long press of a reaction: a tab
// for all and one per reaction with its count, then each person with their photo, name, when they
// reacted and with what; a custom emoji reaction says which pack it comes from, and opens it.
// As native/ios/App/TGReactors.swift.
package org.tgas.nativeui

import android.text.format.DateUtils
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.SheetState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import org.json.JSONObject

/** One person who reacted (core reaction_list.entries). */
data class TGReactor(val peer: Long, val name: String, val value: String, val date: Double) {
    companion object {
        fun from(json: JSONObject?): TGReactor? {
            json ?: return null
            val peer = json.optLong("peer", 0L).takeIf { it != 0L } ?: return null
            val value = json.optString("value").takeIf { it.isNotEmpty() && !json.isNull("value") } ?: return null
            return TGReactor(peer, json.optString("name"), value, json.optDouble("date", 0.0))
        }
    }
}

/** When someone reacted, as Telegram writes it: «today at 20:45», «yesterday at 07:23» or the date and time. */
internal fun tgReactedAt(store: TGStore, seconds: Double): String {
    if (seconds <= 0) return ""
    val millis = (seconds * 1000).toLong()
    val locale = tgLocale(store.state.value.language)
    val style = if (store.state.value.showSeconds) java.text.DateFormat.MEDIUM else java.text.DateFormat.SHORT
    val time = java.text.DateFormat.getTimeInstance(style, locale).format(java.util.Date(millis))
    val now = System.currentTimeMillis()
    return if (now - millis < 2 * DateUtils.DAY_IN_MILLIS && (DateUtils.isToday(millis) || DateUtils.isToday(millis + DateUtils.DAY_IN_MILLIS)))
        DateUtils.getRelativeTimeSpanString(millis, now, DateUtils.DAY_IN_MILLIS).toString() + " · " + time
    else java.text.DateFormat.getDateInstance(java.text.DateFormat.MEDIUM, locale).format(java.util.Date(millis)) + " · " + time
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGReactorsSheet(
    store: TGStore, sheet: SheetState, modern: Boolean, tool: TGMessageTool.Reactors,
    then: (() -> Unit) -> Unit, gone: () -> Unit,
) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var shown by remember { mutableStateOf(tool.value) }
    var people by remember { mutableStateOf<List<TGReactor>>(emptyList()) }
    var next by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(false) }
    var failure by remember { mutableStateOf<String?>(null) }
    var pack by remember { mutableStateOf<String?>(null) }
    val total = tool.reactions.sumOf { it.count }
    // 5.1: one tab per reaction: the same one twice crashed the row of tabs (two items with one key).
    val tabs = remember(tool.reactions) { tool.reactions.distinctBy { it.value } }
    // 5.1: the request on its way. Switching tabs quickly left the list blank: the new tab's load returned because
    // the old one was still loading, and the old one's answer was then dropped as stale. A new tab now cancels
    // the old request and asks for its own; only «more» waits for one already on its way.
    var request by remember { mutableStateOf<kotlinx.coroutines.Job?>(null) }
    val load: (Boolean) -> Unit = load@{ more ->
        if (more && loading) return@load
        request?.cancel()
        loading = true
        val value = shown
        val job = scope.launch(start = kotlinx.coroutines.CoroutineStart.LAZY) {
            try {
                val (page, after) = store.conversation.reactors(tool.id, value.ifEmpty { null }, if (more) next else null)
                if (value == shown) {
                    // 5.0.1: compare by the list's key: the same person with a changed name or date crashed it.
                    val seen = people.mapTo(HashSet()) { "${it.peer}·${it.value}" }
                    people = if (more) people + page.filter { seen.add("${it.peer}·${it.value}") } else page.distinctBy { "${it.peer}·${it.value}" }
                    next = after
                    failure = null
                }
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                if (value == shown) failure = (error as? TGClientError.Core)?.message ?: store.t("Error")
            } finally {
                if (request === kotlinx.coroutines.currentCoroutineContext()[kotlinx.coroutines.Job]) {
                    loading = false
                    request = null
                }
            }
        }
        request = job
        job.start()
    }
    LaunchedEffect(shown) {
        pack = null
        load(false)
        val value = shown
        if (tgCustomReaction(value)) {
            pack = try { store.conversation.packOf(value).pack.title.takeIf { value == shown } } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                null
            }
        }
    }
    val choose: (String) -> Unit = { value ->
        if (value != shown) {
            shown = value
            people = emptyList()
            next = null
            failure = null
        }
    }
    val body: @Composable () -> Unit = {
        Column(Modifier.padding(horizontal = if (modern) 16.dp else theme.emDp(0.4f)).padding(bottom = 12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                item { TGReactorsTab(store, "", total, shown.isEmpty(), modern) { choose("") } }
                items(tabs, key = { it.value }) { reaction ->
                    TGReactorsTab(store, reaction.value, reaction.count, shown == reaction.value, modern) { choose(reaction.value) }
                }
            }
            pack?.let { title ->
                Text(store.t("This reaction is from the pack") + " " + title,
                    style = theme.small(0.85f, theme.strong),
                    modifier = Modifier.clip(theme.buttonShape).clickable(role = Role.Button) {
                        then { store.conversation.showTool(TGMessageTool.Pack(shown, custom = true)) }
                    }.padding(vertical = 4.dp))
            }
            // 5.1: a list that failed can be asked for again (it stayed empty, or stopped half way, for good).
            failure?.let { problem ->
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(problem, style = theme.small(0.85f, theme.danger), modifier = Modifier.weight(1f))
                    Text(store.t("Reintentar"), style = theme.small(0.85f, theme.strong),
                        modifier = Modifier.clip(theme.buttonShape).clickable(role = Role.Button) {
                            failure = null
                            load(people.isNotEmpty() && next != null)
                        }.padding(horizontal = 6.dp, vertical = 4.dp))
                }
            }
            if (people.isEmpty() && failure == null && loading) Text(store.t("Cargando..."), style = theme.small(0.85f, theme.muted))
            LazyColumn(Modifier.heightIn(max = 420.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                items(people, key = { "${it.peer}·${it.value}" }) { person ->
                    if (person == people.lastOrNull() && next != null) LaunchedEffect(person) { load(true) }
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        val chat = TGChat(id = person.peer, name = person.name, photo = "r")
                        if (modern) TGModernChatAvatar(store, chat, 38.dp) else TGChatAvatar(store, chat, 38.dp)
                        Column(Modifier.weight(1f)) {
                            Text(person.name, style = theme.style(TGTextStyle.BODY, color = theme.text, brush = theme.textBrush), maxLines = 1,
                                overflow = TextOverflow.Ellipsis)
                            Text(tgReactedAt(store, person.date), style = theme.small(0.8f, theme.muted), maxLines = 1)
                        }
                        TGReactionEmoji(store, person.value, theme.style(TGTextStyle.TITLE3), 24.dp)
                    }
                }
            }
        }
    }
    if (!modern) {
        TGSheet(gone, sheet, store.t("Reactions")) {
            body()
            Box(Modifier.padding(top = theme.emDp(0.3f))) { TGSheetItem(store.t("Cancelar"), onClick = { then {} }) }
        }
    } else {
        TGToolModernSheet(sheet, store.t("Reactions"), store.t("Cancelar"), { then {} }, gone) { body() }
    }
}

/** A tab of the list: all reactions (a heart and the total) or one reaction with its count. */
@Composable
private fun TGReactorsTab(store: TGStore, value: String, count: Int, chosen: Boolean, modern: Boolean, onClick: () -> Unit) {
    val theme = LocalTGTheme.current
    val style = theme.small(0.85f, if (chosen) theme.background else theme.text)
    Row(Modifier.clip(if (modern) CircleShape else theme.buttonShape)
            .background(if (chosen) theme.strong else theme.text.copy(alpha = 0.08f))
            .clickable(role = Role.Tab, onClick = onClick)
            .semantics { selected = chosen }
            .padding(horizontal = 10.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        if (value.isEmpty()) Text("♥", style = style) else TGReactionEmoji(store, value, style, 18.dp)
        Text(count.toString(), style = style)
    }
}
