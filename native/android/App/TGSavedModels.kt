// Saved Messages uses its own pin namespace and opaque cursors. Keep these helpers free of Compose.
package org.tgas.nativeui

import org.json.JSONArray
import org.json.JSONObject

internal data class TGSavedOrigin(
    val id: Long, val name: String, val preview: String, val date: Long?,
    val pinned: Boolean, val notes: Boolean, val anonymous: Boolean,
) {
    companion object {
        fun from(row: JSONObject): TGSavedOrigin {
            val id = row.getLong("id")
            require(id != 0L)
            val anonymous = row.optBoolean("anonymous") || id == 2666000L
            val notes = !anonymous && row.optBoolean("self")
            // Never use a contact-card lookup or an old local name for Hidden Author.
            return TGSavedOrigin(id, if (anonymous || notes) "" else row.optString("name"),
                row.optString("preview"), row.optLong("date").takeIf { it > 0L }, row.optBoolean("pinned"),
                notes, anonymous)
        }
    }
}

internal data class TGSavedTag(val value: String, val title: String = "", val count: Int = 0)

internal data class TGSavedTags(
    val premium: Boolean,
    val tags: Map<String, TGSavedTag>,
    val defaults: List<String>,
) {
    companion object {
        fun from(data: JSONObject): TGSavedTags {
            val tags = data.getJSONArray("tags")
            val values = (0 until tags.length()).map { i ->
                val row = tags.getJSONObject(i)
                TGSavedTag(row.getString("value"), row.optString("title"), row.optInt("count"))
            }.filter { it.value.isNotBlank() }.associateBy { it.value }
            return TGSavedTags(data.optBoolean("premium"), values, tgSavedValues(data.optJSONArray("defaults")))
        }
    }
}

internal fun tgSavedValues(items: JSONArray?): List<String> {
    if (items == null || items.length() == 0) return emptyList()
    return (0 until items.length()).mapNotNull { (items.opt(it) as? String)?.takeIf(String::isNotBlank) }.distinct()
}

/** Reordering sends all pinned peers. Never truncate a set split at a page boundary. */
internal fun tgSavedOrder(rows: List<TGSavedOrigin>, hasMore: Boolean, id: Long, delta: Int): List<Long>? {
    if (delta != -1 && delta != 1) return null
    if (hasMore && rows.all { it.pinned }) return null
    val pins = rows.filter { it.pinned }.map { it.id }.distinct().toMutableList()
    val from = pins.indexOf(id)
    if (from < 0 || from + delta !in pins.indices) return null
    pins.add(from + delta, pins.removeAt(from))
    return pins
}
