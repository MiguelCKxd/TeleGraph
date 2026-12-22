package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import org.json.JSONArray
import org.json.JSONObject

/** Card colours are local. Never send these preferences to a Telegram profile colour method. */
internal fun JSONObject.contactColors(key: String): List<String> {
    val first = optString(key).takeIf(TG_COLOR::matches) ?: return emptyList()
    val source = optJSONObject("color_stops")?.optJSONArray("c:$key") ?: return listOf(first)
    if (source.length() !in 2..4) return listOf(first)
    val stops = List(source.length()) { source.optString(it) }
    return if (stops.all(TG_COLOR::matches) && stops.first().equals(first, true)) stops else listOf(first)
}

internal fun JSONObject.contactBrush(key: String, theme: TGTheme) = contactColors(key).takeIf { it.size > 1 }
    ?.map(TGTheme::hex)?.let { colors ->
        tgGradient(colors, theme.gradientClock.takeIf { TGColorMotion.read(this).on("c:$key") })
    }

private fun JSONObject.contactMotion(source: JSONObject?): JSONObject =
    put("animate_color_stops", source?.optBoolean("animate_color_stops") == true)
        .put("color_motion_exceptions", source?.optString("color_motion_exceptions").orEmpty())

@Composable
internal fun TGProfileAppearance(model: TGProfileModel, modern: Boolean, close: () -> Unit) {
    val store = model.store
    val theme = LocalTGTheme.current
    val title = store.t("Apariencia")
    var config by remember(model) { mutableStateOf<JSONObject?>(null) }
    var draft by remember(model) { mutableStateOf(JSONObject()) }
    var palette by remember(model) { mutableStateOf<String?>(null) }
    var complete by remember(model) { mutableStateOf(true) }
    var loading by remember(model) { mutableStateOf(true) }
    var retry by remember(model) { mutableIntStateOf(0) }
    LaunchedEffect(model, retry) {
        loading = true
        config = model.answer { model.client.api.contactCardAppearance(model.account) }?.getOrNull() as? JSONObject
        config?.optJSONObject("values")?.let {
            draft = JSONObject(it.toString()).contactMotion(config).put("color_stops", config?.optJSONObject("color_stops") ?: JSONObject())
        }
        loading = false
    }
    fun put(key: String, value: Any) { draft = JSONObject(draft.toString()).put(key, value) }
    val numbers = listOf(Triple("card_width", "Ancho de la tarjeta (px)", 320..1200),
        Triple("avatar_size", "Tamaño del avatar (px)", 48..192), Triple("border_width", "Grosor del borde (px)", 0..8))
    val colors = listOf("background" to "Fondo de cabecera", "text" to "Texto de cabecera",
        "accent" to "Acento del avatar", "border_color" to "Borde de cabecera")
    val valid = config != null && complete && numbers.all { (key, _, range) -> draft.optString("contact_$key").toIntOrNull() in range } &&
        colors.all { (key, _) -> draft.optString("contact_$key").let { it.isEmpty() || it.matches(TG_COLOR) } }
    TGComposeForm(store, title, store.t("Guardar"), modern, valid, submit = {
        val changes = JSONObject()
        // 5.1: optJSONObject; an answer without «values» threw out of the save.
        val previous = config?.optJSONObject("values")
        val gradients = JSONObject()
        for ((key, _) in colors) {
            val name = "contact_$key"
            val old = config?.optJSONObject("color_stops")?.strings("c:$name").orEmpty()
                .ifEmpty { listOfNotNull(previous?.optString(name)?.takeIf(TG_COLOR::matches)) }
            val stops = draft.contactColors(name)
            if (old != stops) gradients.put("c:$name", JSONArray(stops))
        }
        if (gradients.length() > 0) changes.put("color_stops", gradients)
        for (key in draft.keys()) {
            if (key == "color_motion_exceptions") {
                if (config?.optString(key) != draft.optString(key)) changes.put(key, draft.optString(key))
                continue
            }
            if (key == "animate_color_stops" || key == "color_stops" || colors.any { "contact_" + it.first == key }) continue
            val value = draft.get(key)
            if (previous?.opt(key).toString() != value.toString()) {
                changes.put(key, if (numbers.any { "contact_" + it.first == key }) draft.getInt(key)
                    else value)
            }
        }
        val fresh = model.answer { model.client.api.contactCardAppearance(model.account, changes) }?.getOrNull() as? JSONObject
        fresh?.optJSONObject("values")?.let { values ->
            model.applyCard(values.contactMotion(fresh).put("color_stops", fresh.optJSONObject("color_stops") ?: JSONObject()))
            true
        } ?: false
    }, onGone = close) {
        if (loading) Text(store.t("Cargando..."), style = theme.style(TGTextStyle.BODY))
        else if (config == null) ProfileButton(store, "Reintentar", modern) { retry++ }
        else {
            for ((key, label, options) in listOf(
                Triple("density", "Densidad", listOf("compact" to "Compacta", "comfortable" to "Normal", "spacious" to "Amplia")),
                Triple("alignment", "Alineación", listOf("left" to "Al inicio", "center" to "Centrada")))) {
                Text(store.t(label), style = theme.style(TGTextStyle.HEADLINE))
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    for ((value, text) in options) ProfileButton(store, text, modern, enabled = draft.optString("contact_$key") != value) {
                        put("contact_$key", value)
                    }
                }
            }
            numbers.forEach { (key, label, range) ->
                // An empty prompt keeps the name above the number in «Moderno» too (as iOS's LabeledContent).
                TGComposeField(store.t(label) + " (${range.first}–${range.last})", draft.optString("contact_$key"),
                    { put("contact_$key", it) }, modern, prompt = "", keyboard = KeyboardType.Number)
            }
            TGComposeToggle(store.t("Avatar circular"), draft.optBoolean("contact_round_avatar"), { put("contact_round_avatar", it) }, modern)
            colors.forEach { (key, label) ->
                val field = "contact_$key"
                val selected = draft.contactColors(field)
                val fallback = when (key) {
                    "text" -> theme.title
                    "background" -> theme.panel
                    "border_color" -> theme.line
                    else -> theme.strong
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Spacer(Modifier.size(28.dp).tgFill(selected.firstOrNull()?.let(TGTheme::hex) ?: fallback, draft.contactBrush(field, theme)))
                    ProfileButton(store, label, modern, enabled = complete) { palette = if (palette == field) null else field }
                }
                if (palette == field) key(field) {
                    val motion = TGColorMotion.read(draft)
                    TGPaletteControls(store, store.t(label), modern, selected, fallback, complete, { complete = it },
                        animate = motion.on("c:$field"), onMotion = { put("color_motion_exceptions", motion.changing("c:$field", it)) }) { values ->
                        val next = JSONObject(draft.toString())
                        val stops = next.optJSONObject("color_stops") ?: JSONObject()
                        if (values.size > 1) stops.put("c:$field", JSONArray(values)) else stops.remove("c:$field")
                        if (values.size < 2) next.put("color_motion_exceptions", motion.changing("c:$field", motion.global))
                        draft = next.put(field, values.firstOrNull().orEmpty()).put("color_stops", stops)
                    }
                }
            }
            for ((group, label, names) in listOf(Triple("section", "Secciones", profileSections), Triple("action", "Botones", profileActions))) {
                var expanded by remember { mutableStateOf(false) }
                ProfileButton(store, label, modern) { expanded = !expanded }
                if (!expanded) continue
                val orderKey = "contact_${group}_order"
                val hiddenKey = "contact_hidden_${group}s"
                val order = draft.strings(orderKey)
                val hidden = draft.strings(hiddenKey)
                for ((i, key) in order.withIndex()) {
                    val text = store.t(names[key] ?: key)
                    TGComposeToggle(text, key !in hidden, { visible ->
                        put(hiddenKey, JSONArray(if (visible) hidden - key else (hidden + key).distinct()))
                    }, modern, enabled = key != "settings" && key != "manage")
                    Row {
                        for ((step, direction) in listOf(-1 to "Subir", 1 to "Bajar")) {
                            ProfileButton(store, direction, modern, enabled = i + step in order.indices) {
                                val moved = order.toMutableList()
                                moved.add(i + step, moved.removeAt(i))
                                put(orderKey, JSONArray(moved))
                            }
                        }
                    }
                }
            }
            // 5.1: without «defaults» in the answer the button crashed the app; it is off then.
            ProfileButton(store, "Restaurar ficha predeterminada", modern, enabled = config?.optJSONObject("defaults") != null) {
                config?.optJSONObject("defaults")?.let {
                    palette = null
                    complete = true
                    draft = JSONObject(it.toString())
                }
            }
        }
    }
}
