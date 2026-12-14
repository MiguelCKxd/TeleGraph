// Narrow, string-only messages. No raw JavaScript or native objects cross the bridge.
package org.tgas.nativeui

import org.json.JSONObject

internal data class TGMiniEvent(val name: String, val data: JSONObject) {
    companion object {
        fun read(raw: String): TGMiniEvent? {
            if (raw.length > 32768) return null
            val body = runCatching { JSONObject(raw) }.getOrNull() ?: return null
            val name = body.opt("eventType") as? String ?: return null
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

        fun from(data: JSONObject): TGMiniButton? {
            if (!data.optBoolean("is_visible")) return null
            val text = (data.opt("text") as? String)?.trim()?.takeIf { it.isNotEmpty() } ?: return null
            return TGMiniButton(text.take(64), data.optBoolean("is_active", true), data.optBoolean("is_progress_visible"),
                data.optString("color").takeIf(hex::matches), data.optString("text_color").takeIf(hex::matches),
                data.optString("position"))
        }
    }
}
