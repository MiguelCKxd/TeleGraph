package org.tgas.nativeui

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.net.URI
import kotlinx.coroutines.CancellationException
import org.json.JSONArray
import org.json.JSONObject

@Composable
internal fun TGStoryCaption(s: TGStoryStudio, policy: TGStoryPolicy) {
    val t = s.t
    val theme = LocalTGTheme.current
    var field by remember(s) { mutableStateOf(TextFieldValue(s.plan.caption)) }
    val spans = s.plan.entities
    val length = field.text.codePointCount(0, field.text.length)
    OutlinedTextField(field, { next ->
        field = next
        if (next.text != s.plan.caption)
            s.plan = s.plan.copy(caption = next.text, entities = TGDraftFormat.follow(spans, next.text))
    }, Modifier.fillMaxWidth(), label = { Text(t("Caption")) }, maxLines = 6, isError = length > policy.limit,
        textStyle = theme.style(TGTextStyle.BODY, color = theme.text),
        visualTransformation = tgFormatTransformation(theme, spans, theme.text),
        supportingText = { Text("$length / ${policy.limit}", color = if (length > policy.limit) theme.danger else theme.secondary) })
    if (!policy.record.optBoolean("entities") || field.selection.collapsed) return
    val from = field.selection.min
    val until = field.selection.max
    var link by remember { mutableStateOf(false) }
    fun apply(style: String, arg: String = "") {
        val updated = if (style == "clear") TGDraftFormat.cleared(spans, from, until)
            else TGDraftFormat.applied(spans, field.text, from, until, style, arg)
        if (updated.size <= 100) s.plan = s.plan.copy(entities = updated)
        else s.error = t("Check your story settings.")
    }
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) {
        TGDraftFormat.STYLES.filterNot { it.first in listOf("date", "pre", "collapsed_quote") }.forEach { (style, name) ->
            TGComposeButton(t(name), s.modern, { if (style == "link") link = true else apply(style) },
                primary = spans.any { it.style == style && it.start == from && it.end == until })
        }
    }
    if (link) {
        var address by remember { mutableStateOf(spans.find { it.style == "link" && it.start == from && it.end == until }?.argument ?: "https://") }
        AlertDialog({ link = false }, text = { TGComposeField(t("Link"), address, { address = it }, s.modern, capitalize = false) },
            confirmButton = { TextButton({ apply("link", address); link = false }, enabled = webAddress(address)) { Text(t("Done")) } },
            dismissButton = { TextButton({ link = false }) { Text(t("Cancelar")) } })
    }
}

private fun webAddress(input: String) = runCatching {
    val url = URI(input)
    input.length <= 2048 && url.scheme?.lowercase() in listOf("http", "https") &&
        !url.host.isNullOrEmpty() && url.rawUserInfo == null
}.getOrDefault(false)

@Composable
internal fun TGStoryElement(s: TGStoryStudio) {
    val t = s.t
    val type = s.modal
    val title = when (type) {
        "location" -> "Add location"
        "reaction" -> "Add reaction"
        "weather" -> "Add weather"
        else -> "Add link"
    }
    var a by remember(type) { mutableStateOf(if (type == "link") "https://" else "") }
    var b by remember(type) { mutableStateOf("") }
    var emoji by remember(type) { mutableStateOf(if (type == "weather") "☀️" else TG_STORY_REACTIONS.first()) }
    var tone by remember(type) { mutableStateOf(Color.White) }
    val x = a.replace(',', '.').toDoubleOrNull()
    val y = b.replace(',', '.').toDoubleOrNull()
    val marker = when (type) {
        "location" -> if (x != null && x in -90.0..90.0 && y != null && y in -180.0..180.0)
            TGStoryMarker(type, "📍 $a, $b", JSONObject().put("lat", x).put("lon", y)) else null
        "weather" -> if (x != null && x in -150.0..150.0) TGStoryMarker(type, "$emoji $a °C",
            JSONObject().put("emoji", emoji).put("temperature", x).put("color", tone.toArgb())) else null
        "reaction" -> TGStoryMarker(type, emoji, JSONObject().put("emoji", emoji))
        else -> if (webAddress(a)) TGStoryMarker(type, URI(a).host, JSONObject().put("url", a)) else null
    }
    val theme = LocalTGTheme.current
    AlertDialog(s::back, title = { Text(t(title)) }, text = {
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (type == "link") TGComposeField(t("Story link"), a, { a = it }, s.modern, keyboard = KeyboardType.Uri, capitalize = false)
            if (type == "location") {
                TGComposeField(t("Latitude"), a, { a = it }, s.modern, capitalize = false)
                TGComposeField(t("Longitude"), b, { b = it }, s.modern, capitalize = false)
            }
            if (type == "weather" || type == "reaction") {
                Row(Modifier.horizontalScroll(rememberScrollState())) {
                    val options = if (type == "weather") listOf("☀️","⛅","☁️","🌧️","⛈️","🌨️","🌫️","🌙") else TG_STORY_REACTIONS
                    options.forEach { option ->
                        TextButton({ emoji = option }, modifier = Modifier.background(if (option == emoji) theme.selected
                            else Color.Transparent, RoundedCornerShape(18.dp))) { Text(option) }
                    }
                }
            }
            if (type == "weather") {
                TGComposeField(t("Temperature (°C)"), a, { a = it }, s.modern, capitalize = false)
                Row(Modifier.horizontalScroll(rememberScrollState()), verticalAlignment = Alignment.CenterVertically) {
                    Text(t("Color"), color = theme.text)
                    listOf(Color.White, theme.strong, Color.Black, Color(0xff3995f7), Color(0xffd96a56)).distinct().forEach { color ->
                        Box(Modifier.size(44.dp).clickable(onClickLabel = t("Color")) { tone = color }.padding(6.dp)
                            .border(if (tone == color) 3.dp else 1.dp, theme.strong, RoundedCornerShape(22.dp))
                            .padding(3.dp).background(color, RoundedCornerShape(22.dp)))
                    }
                }
            }
        }
    }, confirmButton = {
        TextButton({
            if (marker != null) {
                val n = s.plan.areas.size
                s.plan = s.plan.copy(areas = s.plan.areas + marker.moved(0f, (n%5)*10f))
                s.modal = ""
            }
        }, enabled = marker != null) { Text(t("Add")) }
    }, dismissButton = { TextButton(s::back) { Text(t("Cancelar")) } })
}

@Composable
internal fun TGStoryPeopleOrMusic(s: TGStoryStudio) {
    val t = s.t
    val music = s.modal == "music"
    val include = s.modal == "include"
    val contacts by s.store.contacts.state.collectAsState()
    val theme = LocalTGTheme.current
    var selected by remember { mutableStateOf(if (include) s.plan.include else s.plan.exclude) }
    var query by remember { mutableStateOf("") }
    var request by remember { mutableIntStateOf(0) }
    var loading by remember { mutableStateOf(true) }
    var songs by remember { mutableStateOf(emptyList<JSONObject>()) }
    var failed by remember { mutableStateOf(false) }
    LaunchedEffect(request) {
        loading = true
        failed = false
        try {
            if (music) {
                val rows = s.client.api.profileMusicSearch(s.owner, query.trim()) as JSONArray
                songs = (0 until rows.length()).mapNotNull { rows.optJSONObject(it) }.filter {
                    it.optLong("peer") != 0L && it.optInt("message") > 0 && it.optString("id").isNotBlank()
                }
            } else if (contacts.items == null) s.store.contacts.load()
        } catch (e: CancellationException) { throw e }
        catch (_: Exception) { failed = true }
        finally { loading = false }
    }
    AlertDialog(s::back, title = { Text(t(if (music) "Music" else if (include) "Selected people" else "Exclude people")) },
        containerColor = theme.background, titleContentColor = theme.title, text = {
            Column(Modifier.fillMaxWidth()) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.weight(1f)) { TGComposeField(t("Buscar"), query, { query = it }, s.modern) }
                    if (music) TGComposeButton(t("Buscar"), s.modern, { request++ }, enabled = !loading)
                }
                val rows = remember(contacts.items, query) { contacts.items.orEmpty().filter { it.id > 0 && it.matches(query) } }
                when {
                    loading -> CircularProgressIndicator(color = theme.strong)
                    failed || !music && contacts.items == null -> TGComposeButton(t("Reintentar"), s.modern, { request++ })
                    if (music) songs.isEmpty() else rows.isEmpty() -> Text(t("Sin resultados."), color = theme.secondary)
                    else -> LazyColumn(Modifier.fillMaxWidth().heightIn(max = 350.dp)) {
                        if (music) items(songs) { song ->
                            val name = listOf(song.optString("title"), song.optString("performer")).filter { it.isNotBlank() }.joinToString(" · ")
                            Text(name.ifBlank { t("Music") }, maxLines = 3, overflow = TextOverflow.Ellipsis, color = theme.text,
                                modifier = Modifier.fillMaxWidth().clickable {
                                    s.plan = s.plan.copy(music = JSONObject().put("peer", song.getLong("peer"))
                                        .put("id", song.getInt("message")).put("expected", song.getString("id")).put("title", name))
                                    s.modal = ""
                                }.padding(vertical = 14.dp))
                        } else items(rows, key = { it.id }) { contact ->
                            TGComposeToggle(contact.name, contact.id in selected, { on ->
                                selected = if (on) selected + contact.id else selected - contact.id
                            }, s.modern, enabled = contact.id in selected || selected.size < 200)
                        }
                    }
                }
            }
        }, confirmButton = {
            if (!music) TextButton({
                s.plan = if (include) s.plan.copy(include = selected) else s.plan.copy(exclude = selected)
                s.modal = ""
            }, enabled = !include || selected.isNotEmpty()) { Text(t("Done") + " · " + selected.size) }
        }, dismissButton = { TextButton(s::back) { Text(t("Cancelar")) } })
}
