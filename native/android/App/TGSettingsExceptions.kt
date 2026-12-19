// 4.3 (punto 21): exceptions in the settings, as in Telegram. Privacy (Cuenta): every privacy setting with who may and
// the people always or never allowed, on Telegram's server. Automatic media download (Datos): photos, videos and files
// by contacts, other private chats, groups and channels. «Guardar en la galería»: a chat's own exception, added from a
// list of chats, with its own photos, videos and size. No Compose here: the JVM test runs it. As
// native/ios/App/TGSettingsExceptions.swift; TGSettingsViews.kt draws the forms.
package org.tgas.nativeui

import org.json.JSONArray
import org.json.JSONObject

/** The privacy settings, in Telegram's order. */
internal val TG_PRIVACY_KEYS = listOf("Phone number", "Last seen and online", "Profile photo", "Bio", "Birthday",
    "Forwarded messages", "Calls", "Peer-to-peer calls", "Groups and channels", "Voice messages", "Find me by phone")
internal val TG_PRIVACY_BASES = listOf("Everyone", "Contacts only", "Nobody")
internal val TG_AUTO_DOWNLOAD_MEDIA = listOf("photos" to "Photos", "videos" to "Videos", "files" to "Files")
internal val TG_AUTO_DOWNLOAD_PEERS = listOf("contacts" to "Contactos", "private" to "Other private chats",
    "groups" to "Groups", "channels" to "Channels")

data class TGPerson(val id: Long, val name: String)

/** A privacy setting as its form changes it. */
data class TGPrivacyRule(
    val key: String,
    val base: String,
    val allow: List<TGPerson>,
    val deny: List<TGPerson>,
    val allowChats: Int = 0,
    val denyChats: Int = 0,
    val everyoneOrContacts: Boolean = false,
) {
    /** Telegram shows «Never allow» unless nobody may, and «Always allow» unless everyone may. */
    val showsAllow: Boolean get() = base != "Everyone"
    val showsDeny: Boolean get() = base != "Nobody"

    companion object {
        fun from(json: JSONObject): TGPrivacyRule {
            fun people(field: String): List<TGPerson> {
                val list = json.optJSONArray(field) ?: return emptyList()
                return (0 until list.length()).mapNotNull(list::optJSONObject).mapNotNull { item ->
                    item.optLong("id", 0L).takeIf { it != 0L }?.let { TGPerson(it, item.optString("name")) }
                }
            }
            return TGPrivacyRule(json.optString("key"), json.optString("base", "Nobody"), people("allow"), people("deny"),
                json.optInt("allow_chats"), json.optInt("deny_chats"), json.optBoolean("everyone_or_contacts"))
        }
    }
}

/** A chat's exception of «Guardar en la galería» as its form changes it; [existing] is false while it is being added. */
data class TGAutoSaveException(val peer: Long, val name: String, val photos: Boolean, val videos: Boolean, val size: Long,
                               val existing: Boolean)

// ---- privacy

internal suspend fun TGSettings.loadPrivacy(quiet: Boolean = false) {
    ask(quiet) { api.privacyRules(account = owner) as? JSONArray }?.let { list -> update { it.copy(privacyRules = list) } }
}

internal fun TGSettings.privacyRule(key: String): TGPrivacyRule? {
    val list = state.value.privacyRules ?: return null
    return (0 until list.length()).mapNotNull(list::optJSONObject).firstOrNull { it.optString("key") == key }?.let(TGPrivacyRule::from)
}

internal fun TGSettings.privacySections(): List<TGSettingSection> {
    if ((state.value.privacyRules?.length() ?: 0) == 0) return emptyList()
    val rows = TG_PRIVACY_KEYS.mapNotNull { key ->
        privacyRule(key)?.let { TGSettingRow.Link("pv:$key", t(key), privacySummary(it)) }
    }
    return listOf(TGSettingSection(t("Privacy"), rows))
}

/** «Contacts only (−2, +1)», as Telegram's list. */
internal fun TGSettings.privacySummary(rule: TGPrivacyRule): String {
    val denied = if (rule.showsDeny) rule.deny.size + rule.denyChats else 0
    val allowed = if (rule.showsAllow) rule.allow.size + rule.allowChats else 0
    val counts = listOfNotNull(if (denied > 0) "−$denied" else null, if (allowed > 0) "+$allowed" else null)
    return t(rule.base) + if (counts.isEmpty()) "" else " (" + counts.joinToString(", ") + ")"
}

/** «Add exception» of a list: the private chats not on either list; the form comes back with the person added. */
internal fun TGSettings.pickPerson(rule: TGPrivacyRule, allow: Boolean) {
    val taken = (rule.allow + rule.deny).map { it.id }.toSet()
    // 5.1: once per person, as the list's rows are keyed by it (a repeated key closes the app).
    val people = shell.chats.state.value.chats.filter { it.kind == "user" && !it.isSelf && it.id !in taken }.distinctBy { it.id }
    show(TGSettingsSheet.Pick("privacy", t(if (allow) "Always allow" else "Never allow"), people.map { chat ->
        TGSettingItem(chat.name) {
            val person = TGPerson(chat.id, chat.name)
            show(TGSettingsSheet.Privacy(if (allow) rule.copy(allow = rule.allow + person) else rule.copy(deny = rule.deny + person)))
        }.id(chat.id)
    }, back = TGSettingsSheet.Privacy(rule)))
}

/** «Guardar» of a privacy setting. */
internal suspend fun TGSettings.savePrivacy(rule: TGPrivacyRule): Boolean {
    val ids = { list: List<TGPerson> -> JSONArray(list.map { it.id }) }
    val saved = call {
        api.setPrivacyRule(key = rule.key, base = rule.base, allow = ids(rule.allow), deny = ids(rule.deny), account = owner) as? JSONObject
    }?.getOrNull() ?: return false
    update { state ->
        val list = state.privacyRules ?: JSONArray()
        val changed = JSONArray()
        for (index in 0 until list.length()) {
            val item = list.optJSONObject(index) ?: continue
            changed.put(if (item.optString("key") == rule.key) saved else item)
        }
        state.copy(privacyRules = changed)
    }
    shell.showToast(t("Saved."))
    shell.play(TGHaptic.SUCCESS)
    return true
}

// ---- automatic media download

internal suspend fun TGSettings.loadAutoDownload() {
    call { api.autoDownload(account = owner) as? JSONObject }?.getOrNull()?.let { data -> update { it.copy(autoDownload = data) } }
}

/** 5.1: the shape the core gives before anything is changed (exceptions.py DEFAULTS), drawn greyed until the real
 *  settings arrive so «Datos» keeps its sections and rows from the first frame. */
private val TG_AUTO_DOWNLOAD_SHAPE: JSONObject get() = JSONObject().put("enabled", true)
    .put("photos", JSONObject().put("contacts", true).put("private", true).put("groups", true).put("channels", true))
    .put("videos", JSONObject().put("contacts", true).put("private", true).put("groups", false).put("channels", false)
        .put("max_size", 10L shl 20))
    .put("files", JSONObject().put("contacts", true).put("private", true).put("groups", false).put("channels", false)
        .put("max_size", 1L shl 20))

internal fun TGSettings.autoDownloadSections(): List<TGSettingSection> {
    val loaded = state.value.autoDownload
    val waiting = loaded == null
    val data = loaded ?: TG_AUTO_DOWNLOAD_SHAPE
    val title = t("Automatic media download")
    val on = data.optBoolean("enabled", true)
    val sections = mutableListOf(TGSettingSection(title, listOf(
        TGSettingRow.Toggle("ad:enabled", title, on, waiting = waiting),
        TGSettingRow.Button("a:auto_download_reset", t("Restablecer")),
    )))
    if (!on) return sections
    for ((media, label) in TG_AUTO_DOWNLOAD_MEDIA) {
        val own = data.optJSONObject(media)
        val rows = TG_AUTO_DOWNLOAD_PEERS.map { (peer, name) ->
            TGSettingRow.Toggle("ad:$media|$peer", t(name), own?.optBoolean(peer) == true, waiting = waiting) as TGSettingRow
        }.toMutableList()
        if (own != null && own.has("max_size")) {
            rows += TGSettingRow.Choice("ad:$media|max_size", t(if (media == "videos") "Maximum video size" else "Maximum file size"),
                own.optLong("max_size").toString(), tgSizeOptions(own.optLong("max_size")), numeric = true, waiting = waiting)
        }
        sections += TGSettingSection("$title · ${t(label)}", rows)
    }
    return sections
}

/** `ad:enabled` or `ad:<media>|<contacts, private, groups, channels or max_size>`. */
internal suspend fun TGSettings.setAutoDownload(name: String, value: Any): Boolean {
    val result = if (name == "enabled") {
        call { api.setAutoDownload(name = "enabled", value = value == true, account = owner) as? JSONObject }
    } else {
        val media = name.substringBeforeLast('|')
        val field = name.substringAfterLast('|')
        if (media == name) return false
        val sent: Any = if (field == "max_size") (value as? String)?.toLongOrNull() ?: (value as? Number)?.toLong() ?: return false
        else value == true
        call { api.setAutoDownload(name = field, value = sent, account = owner, media = media) as? JSONObject }
    }?.getOrNull() ?: return false
    update { it.copy(autoDownload = result) }
    return true
}

internal suspend fun TGSettings.resetAutoDownload() {
    call { api.resetAutoDownload(account = owner) as? JSONObject }?.getOrNull()?.let { data ->
        update { it.copy(autoDownload = data) }
        shell.showToast(t("Saved."))
    }
}

// ---- exceptions of «Guardar en la galería»

/** «Add exception»: the chats that have none yet. */
internal fun TGSettings.pickAutoSaveChat() {
    val exceptions = state.value.autoSave?.optJSONArray("exceptions")
    val taken = if (exceptions == null) emptySet() else (0 until exceptions.length()).mapNotNull(exceptions::optJSONObject)
        .map { it.optLong("peer") }.toSet()
    // 5.1: once per chat (the list's rows are keyed by it).
    val chats = shell.chats.state.value.chats.filter { it.id !in taken }.distinctBy { it.id }
    show(TGSettingsSheet.Pick("auto-save", t("Add exception"), chats.map { chat ->
        TGSettingItem(chat.name) {
            show(TGSettingsSheet.AutoSaveException(TGAutoSaveException(chat.id, chat.name, photos = true, videos = true,
                size = TG_AUTO_SAVE_DEFAULT_SIZE, existing = false)))
        }.id(chat.id)
    }))
}

internal fun TGSettings.editAutoSaveException(peer: Long) {
    val exceptions = state.value.autoSave?.optJSONArray("exceptions") ?: return
    val item = (0 until exceptions.length()).mapNotNull(exceptions::optJSONObject).firstOrNull { it.optLong("peer") == peer } ?: return
    show(TGSettingsSheet.AutoSaveException(TGAutoSaveException(peer, item.optString("name").ifEmpty { peer.toString() },
        item.optBoolean("photos"), item.optBoolean("videos"), item.optLong("video_max_size", TG_AUTO_SAVE_DEFAULT_SIZE), existing = true)))
}

internal suspend fun TGSettings.saveAutoSaveException(exception: TGAutoSaveException): Boolean {
    val data = call {
        api.setAutoSaveException(peer = exception.peer, photos = exception.photos, videos = exception.videos,
            videoMaxSize = exception.size) as? JSONObject
    }?.getOrNull() ?: return false
    update { it.copy(autoSave = data) }
    return true
}

internal suspend fun TGSettings.removeAutoSaveException(peer: Long) {
    val data = call { api.removeAutoSaveException(peer = peer) as? JSONObject }?.getOrNull() ?: return
    update { it.copy(autoSave = data) }
    shell.play(TGHaptic.SUCCESS)
}

/** The buttons of these screens; false for any other. */
internal suspend fun TGSettings.exceptionAct(key: String): Boolean {
    when {
        key.startsWith("pv:") -> privacyRule(key.removePrefix("pv:"))?.let { show(TGSettingsSheet.Privacy(it)) }
        key.startsWith("axe:") -> key.removePrefix("axe:").toLongOrNull()?.let(::editAutoSaveException)
        key == "a:auto_save_add" -> pickAutoSaveChat()
        key == "a:auto_download_reset" -> resetAutoDownload()
        else -> return false
    }
    return true
}
