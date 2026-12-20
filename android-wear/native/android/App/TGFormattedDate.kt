package org.tgas.nativeui

import android.app.DatePickerDialog
import android.app.TimePickerDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.provider.CalendarContract
import android.text.format.DateUtils
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import java.text.DateFormat
import java.text.ParsePosition
import java.util.Calendar
import java.util.Date

/** The entity always points to a UTC instant. A zero mask keeps the chosen words. */
internal fun tgDateLabel(argument: String, words: String, now: Long): String {
    val millis = argument.substringBefore(':').toLongOrNull()?.takeIf { it in 0..Int.MAX_VALUE.toLong() }
        ?.times(1000L) ?: return words
    val flags = argument.substringAfter(':', "0").toIntOrNull() ?: return words
    if (flags == 0) return words
    if (flags == 1) return DateUtils.getRelativeTimeSpanString(millis, now, DateUtils.SECOND_IN_MILLIS).toString()
    val value = Date(millis)
    return listOfNotNull(
        if (flags and 32 != 0) java.text.SimpleDateFormat("EEEE", java.util.Locale.getDefault()).format(value) else null,
        if (flags and 6 != 0) DateFormat.getTimeInstance(if (flags and 4 != 0) DateFormat.MEDIUM else DateFormat.SHORT).format(value) else null,
        if (flags and 24 != 0) DateFormat.getDateInstance(if (flags and 16 != 0) DateFormat.LONG else DateFormat.MEDIUM).format(value) else null
    ).joinToString(" ").ifBlank { words }
}

@Composable
internal fun TGFormatDateDialog(store: TGStore, selectedText: String, onClose: () -> Unit, onDate: (String) -> Unit) {
    val initial = remember(selectedText) {
        val text = selectedText.trim()
        listOf(DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT), DateFormat.getDateInstance(DateFormat.SHORT),
               DateFormat.getDateInstance(DateFormat.LONG)).firstNotNullOfOrNull { f ->
            val pos = ParsePosition(0)
            f.isLenient = false
            f.parse(text, pos)?.takeIf { pos.index == text.length }?.time
        } ?: System.currentTimeMillis()
    }
    TGDateDialog(store, initial, false, onClose) { seconds, _, _ ->
        require(selectedText.length in 1..127) { store.t("Select up to 127 characters for a date.") }
        onDate(seconds.toString())
        true
    }
}

@Composable
internal fun TGDateDialog(store: TGStore, initial: Long, reminder: Boolean, close: () -> Unit,
                          submit: suspend (Long, Int, Boolean) -> Boolean) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val latest = remember { System.currentTimeMillis() + 1098L * DateUtils.DAY_IN_MILLIS }
    var selected by remember { mutableStateOf(initial.coerceIn(0L, latest)) }
    var silent by remember { mutableStateOf(false) }
    var period by remember { mutableIntStateOf(0) }
    var choosing by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val periods = mapOf(0 to "Never", 1 to "Every day", 7 to "Every week", 14 to "Every two weeks",
                        30 to "Every month", 91 to "Every three months", 182 to "Every six months", 365 to "Every year")
    fun calendar() = Calendar.getInstance().apply { timeInMillis = selected }
    AlertDialog(
        onDismissRequest = { if (!busy) close() },
        title = { Text(store.t(if (reminder) "Reminder" else "Date")) },
        text = {
            Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState())) {
                TextButton(enabled = !busy, onClick = {
                    val current = calendar()
                    DatePickerDialog(context, { _, y, m, d ->
                        selected = calendar().apply { set(y, m, d) }.timeInMillis
                    }, current[Calendar.YEAR], current[Calendar.MONTH], current[Calendar.DAY_OF_MONTH]).apply {
                        datePicker.minDate = if (reminder) System.currentTimeMillis() else 0L
                        datePicker.maxDate = latest
                        show()
                    }
                }) { Text(DateFormat.getDateInstance(DateFormat.LONG).format(Date(selected))) }
                TextButton(enabled = !busy, onClick = {
                    val current = calendar()
                    TimePickerDialog(context, { _, h, m ->
                        selected = calendar().apply { set(Calendar.HOUR_OF_DAY, h); set(Calendar.MINUTE, m); set(Calendar.SECOND, 0) }.timeInMillis
                    }, current[Calendar.HOUR_OF_DAY], current[Calendar.MINUTE], android.text.format.DateFormat.is24HourFormat(context)).show()
                }) { Text(store.t("Time") + " · " + DateFormat.getTimeInstance(DateFormat.SHORT).format(Date(selected))) }
                if (reminder) {
                    Box {
                        TextButton(onClick = { choosing = true }, enabled = !busy) {
                            Text(store.t("Repeat") + " · " + store.t(periods.getValue(period)))
                        }
                        DropdownMenu(expanded = choosing, onDismissRequest = { choosing = false }) {
                            periods.forEach { (days, key) ->
                                DropdownMenuItem(text = { Text(store.t(key)) }, onClick = { period = days; choosing = false })
                            }
                        }
                    }
                    Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                        Checkbox(checked = silent, onCheckedChange = { silent = it }, enabled = !busy)
                        Text(store.t("Send without sound"))
                    }
                    if (period != 0) Text(store.t("Repeating reminders require Telegram Premium."), style = MaterialTheme.typography.bodySmall)
                }
                error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            }
        },
        confirmButton = {
            TextButton(enabled = !busy, onClick = {
                if (selected > latest || reminder && selected < System.currentTimeMillis() + 16000) {
                    error = store.t("Choose a later time.")
                } else {
                    busy = true
                    scope.launch {
                        try {
                            if (submit(selected / 1000, period * 86400, silent)) close()
                            else error = store.state.value.toast ?: store.t("Error")
                        } catch (e: CancellationException) { throw e }
                        catch (e: Exception) { error = e.message ?: store.t("Error") }
                        finally { busy = false }
                    }
                }
            }) { Text(store.t(if (reminder) "Create a reminder" else "Add date")) }
        },
        dismissButton = { TextButton(onClick = close, enabled = !busy) { Text(store.t("Cancelar")) } }
    )
}

@Composable
internal fun TGDateActions(store: TGStore, message: TGMessage, argument: String, close: () -> Unit) {
    val context = LocalContext.current
    val origin = remember(message.id) { store.conversation.state.value }
    val owner = origin.account ?: return
    val peer = origin.peer ?: return
    val millis = argument.substringBefore(':').toLongOrNull()?.times(1000L) ?: return
    val date = Date(millis)
    var reminder by remember { mutableStateOf(false) }
    if (reminder) {
        val now = System.currentTimeMillis()
        TGDateDialog(store, if (millis > now + 16000) millis else now + 300000, true, close) { time, period, silent ->
            val current = store.conversation.state.value
            check(current.account == owner && current.peer == peer && current.message(message.id)?.protected == false)
            store.client.forAccount(owner).api.dateReminder(owner, peer, message.id, time.toString(), period, silent)
            store.showToast(store.t("You created a reminder in Saved Messages."))
            true
        }
        return
    }
    val stamp = DateFormat.getDateTimeInstance(DateFormat.LONG, DateFormat.SHORT).format(date)
    AlertDialog(onDismissRequest = close, title = { Text(stamp) }, text = {
        Column {
            if (!message.protected) TextButton(onClick = {
                (context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager)
                    .setPrimaryClip(ClipData.newPlainText(store.t("Date"), stamp))
                store.showToast(store.t("Date copied to clipboard."))
                close()
            }) { Text(store.t("Copy date")) }
            TextButton(onClick = {
                val intent = Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI)
                    .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, millis)
                    .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, millis + DateUtils.HOUR_IN_MILLIS)
                store.expectExternal()
                runCatching { context.startActivity(intent) }.onFailure { store.showToast(store.t("No disponible")) }
                close()
            }) { Text(store.t("Add to calendar")) }
            if (!message.protected) TextButton(onClick = { reminder = true }) { Text(store.t("Create a reminder")) }
        }
    }, confirmButton = { TextButton(onClick = close) { Text(store.t("Cerrar")) } })
}

@Composable
internal fun TGReminderInput(store: TGStore, origin: TGConversationState, loaded: (List<TGMessage>) -> Unit) {
    val owner = origin.account ?: return
    val peer = origin.peer ?: return
    var text by remember(owner) { mutableStateOf("") }
    var creating by remember(owner) { mutableStateOf(false) }
    Row(Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
        OutlinedTextField(text, { text = it }, Modifier.weight(1f), maxLines = 4,
                          placeholder = { Text(store.t("Escribe un mensaje")) })
        TextButton(onClick = { creating = true }, enabled = text.isNotBlank()) { Text(store.t("Reminder")) }
    }
    if (creating) TGDateDialog(store, System.currentTimeMillis() + 300000L, true, { creating = false }) { instant, period, silent ->
        val current = store.conversation.state.value
        check(current.account == owner && current.peer == peer)
        store.client.forAccount(owner).api.noteReminder(owner, peer, text, instant.toString(), period, silent)
        text = ""
        store.conversation.scheduledMessages()?.let(loaded)
        true
    }
}
