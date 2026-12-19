package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import org.json.JSONArray
import org.json.JSONObject

// 5.1: built once, not on every keystroke.
private val hexColor = Regex("#[0-9a-fA-F]{6}")

@Composable
internal fun TGProfileAppearance(model: TGProfileModel, modern: Boolean, close: () -> Unit) {
    val store = model.store
    val theme = LocalTGTheme.current
    val title = store.t("Apariencia")
    var config by remember(model) { mutableStateOf<JSONObject?>(null) }
    var draft by remember(model) { mutableStateOf(JSONObject()) }
    var loading by remember(model) { mutableStateOf(true) }
    var retry by remember(model) { mutableIntStateOf(0) }
    LaunchedEffect(model, retry) {
        loading = true
        config = model.answer { model.client.api.contactCardAppearance(model.account) }?.getOrNull() as? JSONObject
        config?.optJSONObject("values")?.let { draft = JSONObject(it.toString()) }
        loading = false
    }
    fun put(key: String, value: Any) { draft = JSONObject(draft.toString()).put(key, value) }
    val numbers = listOf(Triple("card_width", "Ancho de la tarjeta (px)", 320..1200),
        Triple("avatar_size", "Tamaño del avatar (px)", 48..192), Triple("border_width", "Grosor del borde (px)", 0..8))
    val colors = listOf("background" to "Fondo de cabecera", "text" to "Texto de cabecera",
        "accent" to "Acento del avatar", "border_color" to "Borde de cabecera")
    val valid = config != null && numbers.all { (key, _, range) -> draft.optString("contact_$key").toIntOrNull() in range } &&
        colors.all { (key, _) -> draft.optString("contact_$key").let { it.isEmpty() || it.matches(hexColor) } }
    TGComposeForm(store, title, store.t("Guardar"), modern, valid, submit = {
        val changes = JSONObject()
        // 5.1: optJSONObject; an answer without «values» threw out of the save.
        val previous = config?.optJSONObject("values")
        for (key in draft.keys()) {
            val value = draft.get(key)
            if (previous?.opt(key).toString() != value.toString()) {
                changes.put(key, if (numbers.any { "contact_" + it.first == key }) draft.getInt(key)
                    else if (colors.any { "contact_" + it.first == key }) draft.getString(key).lowercase() else value)
            }
        }
        val fresh = model.answer { model.client.api.contactCardAppearance(model.account, changes) }?.getOrNull() as? JSONObject
        fresh?.optJSONObject("values")?.let(model::applyCard)
        fresh != null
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
                TGComposeField(store.t(label), draft.optString("contact_$key"), { put("contact_$key", it) }, modern, prompt = "#RRGGBB", capitalize = false)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    draft.optString("contact_$key").takeIf { it.matches(hexColor) }?.let {
                        Spacer(Modifier.size(24.dp).background(TGTheme.hex(it)))
                    }
                    ProfileButton(store, "Default", modern, enabled = draft.optString("contact_$key").isNotEmpty()) { put("contact_$key", "") }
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
                config?.optJSONObject("defaults")?.let { draft = JSONObject(it.toString()) }
            }
        }
    }
}
