// Narrow, string-only messages. No raw JavaScript or native objects cross the bridge.
package org.tgas.nativeui

import org.json.JSONObject
import org.json.JSONTokener

internal data class TGMiniEvent(val name: String, val data: JSONObject) {
    companion object {
        private val eventName = Regex("web_app_[a-z0-9_]{1,70}")

        fun read(raw: String): TGMiniEvent? {
            if (raw.length > 32768) return null
            val body = runCatching {
                val reader = JSONTokener(raw)
                (reader.nextValue() as? JSONObject)?.takeIf { reader.nextClean() == '\u0000' }
            }.getOrNull() ?: return null
            val name = body.opt("eventType") as? String ?: return null
            if (!eventName.matches(name)) return null
            val data = body.optJSONObject("eventData") ?: return null
            return TGMiniEvent(name, data)
        }

        /** Check again at evaluation time in case of a navigation between the callback and the script. */
        fun script(origin: String, event: String, data: JSONObject): String {
            val payload = JSONObject.quote(data.toString()).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
            return "if(window.location.origin === " + JSONObject.quote(origin) + "){" +
                "(window.Telegram?.WebView || window.TelegramGameProxy)?.receiveEvent(" +
                JSONObject.quote(event) + ",JSON.parse($payload))}"
        }
    }
}

internal data class TGMiniButton(
    val text: String,
    val enabled: Boolean,
    val progress: Boolean,
    val background: String?,
    val foreground: String?,
    val position: String,
) {
    companion object {
        private val hex = Regex("#[a-fA-F0-9]{6}")

        // Inspect the displayed prefix. Preserve joiners in emoji sequences and marks in real words.
        private fun visible(code: Int): Boolean = when (code) {
            0x115F, 0x1160, 0x2800, 0x3164, 0xFFA0 -> false
            else -> when (Character.getType(code).toByte()) {
                Character.CONTROL, Character.FORMAT, Character.SPACE_SEPARATOR, Character.LINE_SEPARATOR,
                Character.PARAGRAPH_SEPARATOR, Character.NON_SPACING_MARK, Character.COMBINING_SPACING_MARK,
                Character.ENCLOSING_MARK, Character.SURROGATE, Character.UNASSIGNED -> false
                else -> true
            }
        }

        fun from(data: JSONObject): TGMiniButton? {
            if (data.opt("is_visible") as? Boolean != true) return null
            val label = (data.opt("text") as? String)?.trim() ?: return null
            val text = label.substring(0, label.offsetByCodePoints(0, minOf(64, label.codePointCount(0, label.length))))
            if (text.codePoints().noneMatch(::visible)) return null
            return TGMiniButton(text, data.optBoolean("is_active", true), data.optBoolean("is_progress_visible"),
                data.optString("color").takeIf(hex::matches), data.optString("text_color").takeIf(hex::matches),
                data.optString("position"))
        }
    }
}

/** AndroidX gives each injected JS object its own reply proxy. A URL may span many documents. */
internal class TGMiniDocument<T : Any> {
    var current: T? = null
        private set

    private val retired = java.util.WeakHashMap<T, Boolean>()

    fun reset() {
        current?.let { retired[it] = true }
        current = null
    }

    fun accept(proxy: T, raw: String): TGMiniEvent? {
        if (raw == START) {
            if (current == null && proxy !in retired) current = proxy
            return null
        }
        val event = TGMiniEvent.read(raw) ?: return null
        if (event.name == "web_app_setup_main_button" || event.name == "web_app_setup_secondary_button") {
            if (proxy !== current) return null
        }
        return event
    }

    companion object {
        const val START = "tg_document_start"
        // This runs once per top-level document, never on a fragment change or pushState.
        val bootstrap = """
            if (window === window.top && window.TeleGraph) {
                window.TeleGraph.onmessage = event => {
                    if (event.data === 'main_button_pressed' || event.data === 'secondary_button_pressed')
                        (window.Telegram?.WebView || window.TelegramGameProxy)?.receiveEvent(event.data, {});
                };
                window.TeleGraph.postMessage('$START');
            }
        """.trimIndent()
    }
}
