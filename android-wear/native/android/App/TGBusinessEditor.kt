package org.tgas.nativeui

import android.app.TimePickerDialog
import android.text.format.DateFormat
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import java.util.Locale
import java.util.TimeZone

private val weekDays = listOf("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

@Composable
internal fun TGBusinessEditor(model: TGProfileModel, hours: Boolean, modern: Boolean, close: () -> Unit) {
    val owner = model.account ?: return
    val store = model.store
    val theme = LocalTGTheme.current
    val title = store.t(if (hours) "Business hours" else "Business location")
    var retry by remember { mutableIntStateOf(0) }
    var data by remember(model) { mutableStateOf<JSONObject?>(null) }
    var loading by remember { mutableStateOf(true) }
    LaunchedEffect(model, retry) {
        loading = true
        data = model.answer {
            val answer = model.client.api.businessInfo(owner) as JSONObject
            if (hours && answer.optBoolean("allowed")) tgBusinessWeek(answer.getJSONArray("hours"))
            answer
        }?.getOrNull() as? JSONObject
        loading = false
    }
    val info = data
    when {
        info?.optBoolean("allowed") != true -> TGComposeForm(store, title, store.t("Save"), modern, false, { false }, close) {
            when {
                loading -> TGSpinner(theme.secondary)
                info == null -> TGComposeButton(store.t("Reintentar"), modern, { retry++ })
                else -> Text(store.t("You need Telegram Business to edit this information."), style = theme.style(TGTextStyle.BODY))
            }
        }
        hours -> TGBusinessWeekEditor(model, owner, info, modern, title, close)
        else -> {
            fun coordinate(key: String) = (info.opt(key) as? Number)?.toString().orEmpty()
            val original = remember(info) { TGBusinessPlace(info.optString("address"), coordinate("lat"), coordinate("lon")) }
            var value by remember(original) { mutableStateOf(original) }
            TGComposeForm(store, title, store.t("Save"), modern, value.valid && value != original, {
                model.answer { model.client.api.businessLocation(owner, value.address.trim(), value.lat, value.lon) }?.getOrNull() == true
            }, close) {
                TGComposeField(store.t("Address (up to 96 characters)"), value.address, { value = value.copy(address = it) }, modern, lines = 2)
                Text("${value.addressLength} / ${TGBusinessPlace.MAX_LENGTH}", style = theme.small(0.82f,
                    if (value.addressLength > TGBusinessPlace.MAX_LENGTH) theme.danger else theme.muted))
                TGComposeField(store.t("Latitude"), value.latitude, { value = value.copy(latitude = it) }, modern, capitalize = false)
                TGComposeField(store.t("Longitude"), value.longitude, { value = value.copy(longitude = it) }, modern, capitalize = false)
                Text(store.t(if (value.valid) "Use both coordinates or leave both blank." else "Check the address and coordinates."),
                    style = theme.small(0.9f, if (value.valid) theme.secondary else theme.danger))
                if (original.address.isNotBlank()) TGComposeButton(store.t("Remove location"), modern, {
                    value = TGBusinessPlace("", "", "")
                }, danger = true)
            }
        }
    }
}

@Composable
private fun TGBusinessWeekEditor(model: TGProfileModel, owner: String, info: JSONObject, modern: Boolean,
                                 title: String, close: () -> Unit) {
    val store = model.store
    val theme = LocalTGTheme.current
    val zones = remember(info) {
        val data = info.optJSONArray("zones")
        (0 until (data?.length() ?: 0)).mapNotNull { i ->
            val item = data?.optJSONObject(i) ?: return@mapNotNull null
            val id = item.optString("id").takeIf { it.isNotBlank() } ?: return@mapNotNull null
            val offset = item.optInt("offset") / 60
            val text = String.format(Locale.ROOT, "UTC%s%02d:%02d", if (offset >= 0) "+" else "−",
                kotlin.math.abs(offset) / 60, kotlin.math.abs(offset) % 60)
            id to listOf(text, item.optString("name"), id).filter(String::isNotBlank).distinct().joinToString(" · ")
        }.toMap()
    }
    val previous = remember(info) { tgBusinessWeek(info.getJSONArray("hours")) }
    var shifts by remember(info) { mutableStateOf(previous) }
    val originalZone = info.optString("timezone")
    var zone by remember(info) { mutableStateOf(originalZone.ifBlank { TimeZone.getDefault().id.takeIf { it in zones }.orEmpty() }) }
    var choosing by remember { mutableStateOf(false) }
    var changing by remember { mutableStateOf<Pair<Int, Boolean>?>(null) }
    fun display(minutes: Int) = String.format(Locale.ROOT, "%02d:%02d", minutes / 60, minutes % 60)
    if (choosing) {
        TGSettingList(store, modern, store.t("Time zone"), zones.map { (id, name) ->
            TGSettingItem(name, chosen = id == zone) { zone = id }.id(id)
        }, { choosing = false }, search = true)
        return
    }
    val valid = shifts.all { it.valid } && (shifts.isEmpty() || zone in zones)
    val changed = previous != shifts || (shifts.isNotEmpty() && zone != originalZone)
    TGComposeForm(store, title, store.t("Save"), modern, valid && changed, {
        model.answer { model.client.api.businessHours(owner, zone, tgBusinessRanges(shifts)) }?.getOrNull() == true
    }, close) {
        Text(store.t("Time zone"), style = theme.style(TGTextStyle.HEADLINE, bold = true))
        TGComposeButton(zones[zone] ?: store.t("Choose a time zone"), modern, { choosing = true }, modifier = Modifier.fillMaxWidth())
        weekDays.forEachIndexed { day, key ->
            val indices = shifts.indices.filter { shifts[it].day == day }
            TGComposeToggle(store.t(key), indices.isNotEmpty(), { on ->
                shifts = if (on) shifts + TGBusinessShift(day, 540, 1020) else shifts.filterNot { it.day == day }
            }, modern)
            for (index in indices) {
                val shift = shifts[index]
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                    TGComposeButton(display(shift.start), modern, { changing = index to true }, label = store.t("Opening time") + " " + display(shift.start))
                    Text("–", style = theme.style(TGTextStyle.BODY))
                    val end = display(shift.end) + if (shift.closesTomorrow) " · " + store.t("Tomorrow") else ""
                    TGComposeButton(end, modern, { changing = index to false }, label = store.t("Closing time") + " " + end)
                    IconButton({ shifts = shifts.toMutableList().apply { removeAt(index) } }) {
                        Icon(Icons.Default.Delete, store.t("Remove interval"), tint = theme.danger)
                    }
                }
            }
            if (indices.isNotEmpty()) {
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TGComposeButton(store.t("Add interval"), modern, {
                        val start = ((indices.maxOfOrNull { shifts[it].end } ?: 0) + 60).takeIf { it < 1440 } ?: 540
                        shifts = shifts + TGBusinessShift(day, start, minOf(1440, start + 120))
                    })
                    TGComposeButton(store.t("Open 24 hours"), modern, {
                        shifts = shifts.filterNot { it.day == day } + TGBusinessShift(day, 0, 1440)
                    })
                }
            }
        }
        if (!valid) Text(store.t("Check the opening and closing times."), style = theme.small(0.9f, theme.danger))
        if (previous.isNotEmpty()) TGComposeButton(store.t("Remove business hours"), modern, { shifts = emptyList() }, danger = true)
    }
    changing?.let { (index, start) ->
        val item = shifts.getOrNull(index) ?: return@let
        val context = LocalContext.current
        DisposableEffect(index, start, context) {
            val value = if (start) item.start else item.end % 1440
            val picker = TimePickerDialog(context, { _, h, m ->
                val minute = h * 60 + m
                shifts = shifts.toMutableList().apply {
                    this[index] = if (start) item.copy(start = minute) else item.copy(end = minute.takeIf { it > 0 } ?: 1440)
                }
            }, value / 60, value % 60, DateFormat.is24HourFormat(context))
            picker.setOnDismissListener { changing = null }
            picker.show()
            onDispose { picker.dismiss() }
        }
    }
}
