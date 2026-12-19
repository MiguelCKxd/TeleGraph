// 4.3 (punto 22): Telegram's «Guardar en la galería», synchronized with the account. Private chats, groups and
// channels each save photos, videos (up to a size) or nothing; chats have their own exception (4.3, punto 21). No Compose here:
// the JVM test runs it. As native/ios/App/TGSettingsAutoSave.swift.
package org.tgas.nativeui

import org.json.JSONObject

internal val TG_AUTO_SAVE_KINDS = listOf("users" to "Private chats", "chats" to "Groups", "broadcasts" to "Channels")
internal val TG_AUTO_SAVE_SIZES = listOf(1L shl 20 to "1 MB", 5L shl 20 to "5 MB", 10L shl 20 to "10 MB", 50L shl 20 to "50 MB",
    100L shl 20 to "100 MB", 500L shl 20 to "500 MB", 1L shl 30 to "1 GB", 2L shl 30 to "2 GB", 4L shl 30 to "4 GB")
internal const val TG_AUTO_SAVE_DEFAULT_SIZE = 100L shl 20

internal fun TGSettings.autoSaveSections(): List<TGSettingSection> {
    // 5.1: until Telegram answers, the same sections and rows (greyed) instead of none, so «Datos» does not open short
    // and then push everything under them down when they arrive.
    val loaded = state.value.autoSave
    val waiting = loaded == null
    val data = loaded ?: JSONObject()
    val title = t("Guardar en galería")
    val sections = TG_AUTO_SAVE_KINDS.map { (kind, label) ->
        val own = data.optJSONObject(kind)
        val videos = own?.optBoolean("videos") == true
        TGSettingSection("$title · ${t(label)}", listOfNotNull(
            TGSettingRow.Toggle("as:$kind|photos", t("Photos"), own?.optBoolean("photos") == true, waiting = waiting),
            TGSettingRow.Toggle("as:$kind|videos", t("Videos"), videos, waiting = waiting),
            if (videos) sizeChoice("as:$kind|video_max_size", own) else null,
        ))
    }.toMutableList()
    val exceptions = data.optJSONArray("exceptions")
    val rows = mutableListOf<TGSettingRow>(TGSettingRow.Button("a:auto_save_add", t("Add exception")))
    val count = exceptions?.length() ?: 0
    for (index in 0 until count) {
        val item = exceptions?.optJSONObject(index) ?: continue
        val peer = item.optLong("peer", 0L).takeIf { it != 0L } ?: continue
        rows += TGSettingRow.Link("axe:$peer", item.optString("name").ifEmpty { peer.toString() }, autoSaveSummary(item))
    }
    if (count > 0) rows += TGSettingRow.Button("a:auto_save_clear", t("Delete all exceptions"), danger = true)
    sections += TGSettingSection("$title · ${t("Exceptions")}", rows)
    return sections
}

private fun TGSettings.sizeChoice(key: String, own: JSONObject?): TGSettingRow {
    val size = own?.optLong("video_max_size", TG_AUTO_SAVE_DEFAULT_SIZE) ?: TG_AUTO_SAVE_DEFAULT_SIZE
    return TGSettingRow.Choice(key, t("Maximum video size"), size.toString(), tgSizeOptions(size), numeric = true)
}

/** 5.1: a size another Telegram app set (15 MB…) showed as its bytes («15728640») with nothing ticked; it is
 *  listed among the others now, named as they are. */
internal fun tgSizeOptions(size: Long): List<TGSettingOption> {
    val options = TG_AUTO_SAVE_SIZES.map { (value, label) -> TGSettingOption(value.toString(), label) }
    if (size <= 0 || TG_AUTO_SAVE_SIZES.any { it.first == size }) return options
    return (options + TGSettingOption(size.toString(), tgSizeLabel(size))).sortedBy { it.value.toLongOrNull() ?: 0L }
}

/** A size as the list names them (binary «MB» and «GB»). */
internal fun tgSizeLabel(size: Long): String = TG_AUTO_SAVE_SIZES.firstOrNull { it.first == size }?.second ?: when {
    size >= 1L shl 30 && size % (1L shl 30) == 0L -> "${size shr 30} GB"
    size >= 1L shl 20 && size % (1L shl 20) == 0L -> "${size shr 20} MB"
    else -> TGDownload.size(size)
}

/** «Photos and videos · 100 MB», «Photos», «Never»… */
private fun TGSettings.autoSaveSummary(item: JSONObject): String {
    val size = item.optLong("video_max_size", TG_AUTO_SAVE_DEFAULT_SIZE)
    val limit = tgSizeLabel(size)
    return when {
        item.optBoolean("photos") && item.optBoolean("videos") -> t("Photos and videos") + " · " + limit
        item.optBoolean("photos") -> t("Photos")
        item.optBoolean("videos") -> t("Videos") + " · " + limit
        else -> t("Never")
    }
}

internal suspend fun TGSettings.loadAutoSave() {
    call { api.autoSave() as? JSONObject }?.getOrNull()?.let { data -> update { it.copy(autoSave = data) } }
}

/** `as:<kind>|<field>` (one of the three groups); a chat's exception has its own form (TGSettingsExceptions). */
internal suspend fun TGSettings.setAutoSave(prefix: String, name: String, value: Any): Boolean {
    val data = state.value.autoSave ?: return false
    if (prefix == "ax") return false
    val kind = name.substringBeforeLast('|')
    val field = name.substringAfterLast('|')
    if (kind == name) return false
    val own = data.optJSONObject(kind) ?: JSONObject()
    var photos = own.optBoolean("photos")
    var videos = own.optBoolean("videos")
    var size = own.optLong("video_max_size", TG_AUTO_SAVE_DEFAULT_SIZE)
    when (field) {
        "photos" -> photos = value == true
        "videos" -> videos = value == true
        "video_max_size" -> size = (value as? String)?.toLongOrNull() ?: (value as? Number)?.toLong() ?: return false
        else -> return false
    }
    return adoptAutoSave { api.setAutoSave(kind = kind, photos = photos, videos = videos, videoMaxSize = size) }
}

internal fun TGSettings.clearAutoSaveExceptions() {
    show(TGSettingsSheet.Confirm(t("Delete all exceptions?"), danger = true) {
        adoptAutoSave { api.clearAutoSaveExceptions() }
    })
}

private suspend fun TGSettings.adoptAutoSave(work: suspend () -> Any?): Boolean {
    val data = call { work() as? JSONObject }?.getOrNull() ?: return false
    update { it.copy(autoSave = data) }
    return true
}
