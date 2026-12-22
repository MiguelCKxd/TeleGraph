package org.tgas.nativeui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import org.json.JSONArray
import java.util.Calendar

internal data class TGBirthday(val id: Long, val name: String, val date: String, val relative: Int)

@Composable
internal fun rememberContactBirthdays(store: TGStore, owner: String?, revision: Int, refresh: Int): List<TGBirthday> {
    var rows by remember(owner, revision) { mutableStateOf(emptyList<TGBirthday>()) }
    val active = !LocalTGChatCovered.current
    LaunchedEffect(owner, revision, active, refresh) {
        if (owner == null || !active) return@LaunchedEffect
        val client = store.client.forAccount(owner)
        fun current() = with(store.state.value) { !locked && account == owner && this.revision == revision }
        while (current()) {
            try {
                val answer = client.api.birthdays(owner) as JSONArray
                if (!current()) return@LaunchedEffect
                rows = (0 until answer.length()).mapNotNull { index ->
                    val item = answer.optJSONObject(index) ?: return@mapNotNull null
                    val peer = item.optLong("id")
                    val day = item.optInt("day")
                    val month = item.optInt("month")
                    val relative = item.optInt("when", 2)
                    if (peer == 0L || day !in 1..31 || month !in 1..12 || relative !in -1..1) return@mapNotNull null
                    val year = item.optInt("year").takeIf { it > 0 }
                    val date = "%02d/%02d".format(day, month) + (year?.let { "/$it" } ?: "")
                    TGBirthday(peer, item.optString("name"), date, relative)
                }.distinctBy { it.id }.sortedBy { if (it.relative == -1) 2 else it.relative }
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                // Optional list. A failed refresh must never replace contacts or start a retry loop.
            }
            val tomorrow = Calendar.getInstance().apply {
                add(Calendar.DAY_OF_MONTH, 1)
                set(Calendar.HOUR_OF_DAY, 0)
                set(Calendar.MINUTE, 0)
                set(Calendar.SECOND, 0)
                set(Calendar.MILLISECOND, 0)
            }
            delay((tomorrow.timeInMillis - System.currentTimeMillis()).coerceIn(5_000L, 6 * 3_600_000L))
        }
    }
    return rows
}

internal fun LazyListScope.tgBirthdays(store: TGStore, rows: List<TGBirthday>, chats: TGChatsState,
                                      modern: Boolean, profile: (TGChat) -> Unit, chat: (TGChat) -> Unit) {
    if (rows.isEmpty()) return
    fun heading(id: String, key: String) = item(id) {
        val theme = LocalTGTheme.current
        if (!modern) TGSectionTitle(store.t(key))
        else Text(store.t(key), style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = theme.secondary, brush = theme.secondaryBrush),
            modifier = Modifier.padding(start = 16.dp, top = 14.dp, bottom = 6.dp).semantics { heading() })
    }
    heading("birthdays", "Birthdays")
    items(rows, key = { "birthday-${it.id}" }) { entry ->
        val theme = LocalTGTheme.current
        val person = chats.chat(entry.id) ?: TGChat(entry.id, entry.name, kind = "user")
        Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClickLabel = store.t("Profile")) { profile(person) }
            .padding(start = 16.dp, end = 6.dp, top = 5.dp, bottom = 5.dp), verticalAlignment = Alignment.CenterVertically) {
            if (modern) TGModernChatAvatar(store, person, 42.dp) else TGChatAvatar(store, person, theme.emDp(2.4f))
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Text(person.name, style = theme.style(TGTextStyle.BODY, bold = true), maxLines = 1, overflow = TextOverflow.Ellipsis)
                val whenLabel = when (entry.relative) { 0 -> "Today"; 1 -> "Tomorrow"; else -> "Yesterday" }
                Text("🎂 " + store.t(whenLabel) + " · " + entry.date,
                    style = theme.small(0.88f, if (entry.relative == 0) theme.controlStrong else theme.secondary))
            }
            IconButton({ chat(person) }) { Icon(TGModernIcons.Chat, store.t("Open chat"), tint = theme.controlStrong) }
        }
    }
    heading("all-contacts", "Contacts")
}
