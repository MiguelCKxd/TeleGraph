// 4.0 phase 3o: «Cuenta» and «Telegram Premium» of Settings (app.js myProfileSection, accountsSection, lockSection,
// chooseSiriChats, premiumSection and chooseEmojiStatus): what their rows show and what they do. «Devices» is
// TGDevices.kt; TGSettingsAccountViews.kt draws the sheets. No Compose here: the JVM test runs it. As
// native/ios/App/TGSettingsAccount.swift.
package org.tgas.nativeui

import org.json.JSONArray
import org.json.JSONObject

/** The forms of the app lock (enableLock, changeLock, disableLock): what each field asks. */
data class TGPinForm(val kind: Kind, val title: String, val fields: List<TGPinField>, val action: String, val note: String = "") {
    enum class Kind { ENABLE, CHANGE, DISABLE }
}

/** A field of a lock form: its label and the hint inside it. */
data class TGPinField(val label: String, val hint: String = "")

/** «Name color» or «Profile color»: Telegram's choices and the one in use (null: the default). */
data class TGPalette(val field: String, val title: String, val options: List<TGPaletteOption>, val current: Int?)

data class TGPaletteOption(val id: Int, val colors: List<String>)

/** A chat of «Nombres de chats para Siri». */
data class TGSiriChat(val id: Long, val name: String, val selected: Boolean)

/** How long an emoji status lasts (chooseEmojiStatus): null is forever. */
private val STATUS_DURATIONS: List<Pair<String, Int?>> = listOf("Forever" to null, "For 1 hour" to 3600, "For 8 hours" to 8 * 3600,
    "For 1 day" to 86400, "For 7 days" to 7 * 86400)

/** «Lock after» (Core.LOCK_DELAYS). */
private val LOCK_DELAYS = listOf(0 to "Immediately", 60 to "1 minute", 300 to "5 minutes", 3600 to "1 hour")

/** What «Included in this app» lists (premiumSection). */
private val PREMIUM_INCLUDED = listOf("Automatic translation (Premium)", "Transcribe audio", "Custom emoji", "Custom reactions",
    "Read time", "Show folder tags (Premium)")

/** my.telegram.org, where Telegram deletes an account (accountsSection). */
const val TG_DELETE_ACCOUNT_URL = "https://my.telegram.org/auth?to=delete"

/** What an account is called in a list: its alias with its number, or its number (accountsSection). */
fun tgAccountName(account: TGAccount): String {
    val label = account.label.ifEmpty { "…" }
    return if (account.alias.isEmpty()) label else "${account.alias} ($label)"
}

/** What failed, as the core said it; null when there is nothing to say. */
internal fun tgFailure(store: TGStore, error: Exception): String = (error as? TGClientError.Core)?.message ?: store.t("Error")

/**
 * A QR code read by the camera or in a photo (approveScanned): a Telegram login signs that device in with the
 * account in use, after a question ([ask] shows it); anything else says so.
 */
internal fun tgApproveScanned(store: TGStore, result: JSONObject, ask: (String, suspend () -> Unit) -> Unit,
                              done: suspend () -> Unit = {}) {
    val text = result.optString("text")
    if (text.isEmpty() || result.isNull("text")) return
    if (!result.optBoolean("login")) {
        store.showToast(store.t("This is not a Telegram login code."))
        store.play(TGHaptic.ERROR)
        return
    }
    val account = store.state.value.accounts.firstOrNull { it.current }
    val name = account?.let { it.alias.ifEmpty { it.label } }.orEmpty()
    val question = store.t("Sign in the device showing this code with {account}? Only scan codes from your own devices.")
        .replace("{account}", name)
    val owner = store.state.value.account
    ask(question) {
        if (store.state.value.account != owner || store.state.value.locked) return@ask
        try {
            store.client.api.approveLogin(url = text)
            if (store.state.value.account != owner) return@ask
            store.showToast(store.t("Device signed in."))
            store.play(TGHaptic.SUCCESS)
            done()
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            store.showToast(tgFailure(store, error))
            store.play(TGHaptic.ERROR)
        }
    }
}

private fun JSONObject.text(key: String): String = if (isNull(key)) "" else optString(key)

/**
 * What a tab asks the core for as it shows (or a search begins): «Cuenta» its profile and the lock, «Telegram
 * Premium» its settings, «App logos» (phase 3p) its catalogue.
 */
internal suspend fun TGSettings.loadTab(tab: TGSettingsTab) {
    if (tab in asking) return
    // 5.1: a search asked again at every keystroke for what had failed, each time with an error notice and a
    // vibration, and «App logos» flickered between «Cargando...» and «Reintentar». What a search fetches ahead is
    // asked for once per Settings screen, quietly; the tab itself, when opened, still says what went wrong.
    val quiet = state.value.query.isNotEmpty()
    if (quiet && !searchAsked.getOrPut(this) { mutableSetOf() }.add(tab)) return
    asking += tab
    try {
        when (tab) {
            TGSettingsTab.ACCOUNT -> {
                if (state.value.me == null) ask(quiet) { api.myProfile() as? JSONObject }?.let { me -> update { it.copy(me = me) } }
                val lock = runCatching { api.lockInfo() }.getOrNull()
                if (lock != null && current()) shell.adoptLock(lock)
                loadPrivacy(quiet)
            }
            TGSettingsTab.PREMIUM -> if (state.value.premium == null) {
                ask(quiet) { api.premiumSettings() as? JSONObject }?.let { data -> update { it.copy(premium = data) } }
            }
            TGSettingsTab.LOGOS -> loadLogos(quiet)
            TGSettingsTab.NOTIFICATIONS -> call { api.accountNotifications() as? JSONArray }?.getOrNull()?.let { list ->
                update { it.copy(accountNotify = (0 until list.length()).mapNotNull(list::optJSONObject)) }
            }
            TGSettingsTab.DATA -> {
                loadAutoSave()
                loadAutoDownload()
            }
            else -> {}
        }
    } finally {
        asking -= tab
    }
}

/** The tabs a search of each Settings screen has already fetched ahead. */
private val searchAsked = java.util.WeakHashMap<TGSettings, MutableSet<TGSettingsTab>>()

/** One call to the core: as [TGSettings.call], or with [quiet] without a notice or a vibration when it fails. */
internal suspend fun <T> TGSettings.ask(quiet: Boolean, work: suspend () -> T): T? {
    if (!quiet) return call(work)?.getOrNull()
    if (!current()) return null
    return try {
        work().takeIf { current() }
    } catch (error: Exception) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        null
    }
}

// ---- what «Cuenta» and «Telegram Premium» show

private fun TGSettings.profile(key: String): String = state.value.me?.text(key).orEmpty()

internal fun TGSettings.accountSections(): List<TGSettingSection> {
    val sections = mutableListOf(TGSettingSection(t("My profile"), listOf(
        TGSettingRow.Button("a:edit_account", t("Edit profile")),
        TGSettingRow.Field("m:first", t("First name"), profile("first"), "", 64),
        TGSettingRow.Field("m:last", t("Last name"), profile("last"), "", 64),
        TGSettingRow.Field("m:username", t("Username"), profile("username"), "", 32),
        TGSettingRow.Field("m:about", t("Bio"), profile("about"), "", 140),
    )))
    val shellState = shell.state.value
    val accounts: MutableList<TGSettingRow> = shellState.accounts.map { account ->
        TGSettingRow.Link("c:" + account.key, tgAccountName(account) + (if (account.failure.isEmpty()) "" else " · " + account.failure),
            if (account.current) "✓" else "")
    }.toMutableList()
    accounts += listOf(
        TGSettingRow.Button("a:account_add", t("Añadir cuenta")),
        TGSettingRow.Button("a:delete_account", t("Eliminar mi cuenta de Telegram")),
        TGSettingRow.Link("a:devices", t("Devices"), ""),
        TGSettingRow.Link("a:privacy_panel", t("Privacy"), ""),
        TGSettingRow.Link("a:ttl", t("Auto-delete messages"), ""),
        TGSettingRow.Link("a:business_panel", t("Telegram Business"), ""),
        TGSettingRow.Link("a:telegram_tools", t("Telegram tools"), ""),
        TGSettingRow.Button("a:qr_code", t("QR code")),
        TGSettingRow.Button("a:scan_qr", t("Scan QR code")),
    )
    if (shellState.accounts.size > 1) {
        accounts += TGSettingRow.Toggle("s:ask_account_startup", t("Choose account at startup when several are saved"),
            bool("ask_account_startup", true))
    }
    sections += TGSettingSection(t("Cuentas"), accounts)
    val lock = shellState.lock
    val locking = mutableListOf<TGSettingRow>()
    if (lock.enabled) {
        if (lock.biometricAvailable) locking += TGSettingRow.Toggle("k:biometric", t("Use device authentication"), lock.biometric)
        locking += listOf(
            TGSettingRow.Choice("k:delay", t("Lock after"), lock.delay.toString(),
                LOCK_DELAYS.map { TGSettingOption(it.first.toString(), t(it.second)) }, numeric = true),
            TGSettingRow.Button("a:lock_now", t("Lock now")),
            TGSettingRow.Button("a:lock_change", t("Change app password")),
            TGSettingRow.Button("a:lock_disable", t("Disable app lock"), danger = true),
        )
    } else {
        locking += TGSettingRow.Button("a:lock_enable", t("Enable app lock"))
    }
    sections += TGSettingSection(t("App lock"), locking)
    sections += privacySections()  // 4.3 (punto 21).
    if (device == "iOS") sections += TGSettingSection("Siri", listOf(TGSettingRow.Button("a:siri", t("Nombres de chats para Siri"))))
    return sections
}

/** While the core answers it says so (the search finds its options once it has). */
internal fun TGSettings.premiumSections(searching: Boolean = false): List<TGSettingSection> {
    val data = state.value.premium
        ?: return if (searching) emptyList() else listOf(TGSettingSection(t("Telegram Premium"),
            listOf(TGSettingRow.Note("premium:loading", t("Cargando...")))))
    val premium = data.optBoolean("premium")
    val rows = mutableListOf<TGSettingRow>(TGSettingRow.Info("premium:status", t("Telegram Premium"), if (premium) "✓" else "—"))
    if (!premium) {
        rows += TGSettingRow.Note("premium:note", t("Some of these options need Telegram Premium; Telegram decides what your account can use."))
    }
    val status = data.optJSONObject("emoji_status")?.text("id").orEmpty()
    rows += listOf(
        TGSettingRow.Button("a:emoji_status", t("Emoji status"), status.ifEmpty { "—" }),
        TGSettingRow.Swatch("a:name_color", t("Name color"), colors(data, "name_color")),
        TGSettingRow.Swatch("a:profile_color", t("Profile color"), colors(data, "profile_color")),
    )
    val sections = mutableListOf(TGSettingSection(t("Telegram Premium"), rows))
    data.optJSONObject("privacy")?.let { privacy ->
        val toggle = { key: String, label: String -> TGSettingRow.Toggle("g:$key", t(label), privacy.optBoolean(key)) }
        sections += TGSettingSection(t("Privacy"), listOf(
            toggle("hide_read_marks", "Hide read time"),
            toggle("new_noncontact_peers_require_premium", "Only contacts and Premium users can message me"),
            toggle("archive_and_mute_new_noncontact_peers", "Archive and mute new chats from non-contacts"),
        ))
    }
    sections += TGSettingSection(t("Included in this app"), listOf(
        TGSettingRow.Note("premium:included", PREMIUM_INCLUDED.joinToString(" · ") { t(it) })))
    return sections
}

private fun strings(items: JSONArray?): List<String> = items?.let { list -> (0 until list.length()).mapNotNull { list.opt(it) as? String } }.orEmpty()

/** The id of a colour, or null for the default. */
private fun JSONObject.colour(key: String): Int? = if (isNull(key) || !has(key)) null else (opt(key) as? Number)?.toInt()

/** The colours of the name or profile colour in use; none for the default. */
private fun colors(data: JSONObject, field: String): List<String> {
    val id = data.colour(field) ?: return emptyList()
    val options = data.optJSONArray(field + "s") ?: return emptyList()
    return (0 until options.length()).mapNotNull { options.optJSONObject(it) }.firstOrNull { it.colour("id") == id }
        ?.let { strings(it.optJSONArray("colors")) }.orEmpty()
}

// ---- what their rows save

/** One field of «My profile»: the four go together (save_my_profile), as the web's «Save». */
internal suspend fun TGSettings.saveProfile(name: String, value: String): Boolean {
    if (state.value.me == null) {
        val profile = call { api.myProfile() as? JSONObject }?.getOrNull() ?: return false
        update { it.copy(me = profile) }
    }
    val values = mutableMapOf("first" to profile("first"), "last" to profile("last"), "about" to profile("about"),
        "username" to profile("username"))
    values[name] = value
    val saved = call {
        api.saveMyProfile(first = values["first"].orEmpty(), last = values["last"].orEmpty(), about = values["about"].orEmpty(),
            username = values["username"].orEmpty()) as? JSONObject
    }?.getOrNull() ?: return false
    update { it.copy(me = saved) }
    shell.showToast(t("Saved."))
    shell.play(TGHaptic.SUCCESS)
    return true
}

/** «Use device authentication» or «Lock after». */
internal suspend fun TGSettings.lockOption(name: String, value: Any): Boolean {
    val result = call { (if (name == "biometric") api.lockOptions(biometric = value) else api.lockOptions(delay = value)) as? JSONObject }
        ?.getOrNull() ?: return false
    shell.adoptLock(result)
    return true
}

/** One of Telegram's privacy options of «Telegram Premium». */
internal suspend fun TGSettings.privacy(name: String, on: Boolean): Boolean {
    val result = call { api.globalPrivacy(changes = JSONObject().put(name, on)) as? JSONObject }?.getOrNull() ?: return false
    update { it.copy(premium = result) }
    return true
}

/** An account's alias (aliasPrompt); empty takes it away. */
internal suspend fun TGSettings.alias(key: String, value: String): Boolean {
    val list = call { api.alias(key = key, alias = value) as? JSONArray }?.getOrNull() ?: return false
    shell.adoptAccounts(list)
    return true
}

// ---- what their buttons do

internal suspend fun TGSettings.accountAct(key: String) {
    when (key) {
        "a:account_add" -> call { api.accountAdd() }
        "a:delete_account" -> show(TGSettingsSheet.Actions("delete-account", t("Eliminar mi cuenta de Telegram"), listOf(
            TGSettingItem(t("Continuar en Telegram para confirmar la eliminación definitiva"), danger = true) {
                update { it.copy(route = TG_DELETE_ACCOUNT_URL) }
            },
        )))
        "a:devices" -> update { it.copy(route = "devices") }
        "a:privacy_panel" -> shell.openPanel("privacy")
        "a:ttl" -> shell.openPanel("ttl")
        "a:business_panel" -> shell.openPanel("business")
        "a:telegram_tools" -> shell.openPanel("home")
        "a:qr_code" -> shell.qrCode.value = TGQRRequest(null)
        "a:scan_qr" -> {
            val result = call { api.scanQr() as? JSONObject }?.getOrNull() ?: return
            tgApproveScanned(shell, result, { text, action -> show(TGSettingsSheet.Confirm(text, danger = false, action)) })
        }
        "a:lock_enable" -> show(TGSettingsSheet.Pin(TGPinForm(TGPinForm.Kind.ENABLE, t("Enable app lock"),
            listOf(TGPinField(t("PIN o contraseña")), TGPinField(t("Repetir"))), t("Enable app lock"),
            t("Remember this password. It is separate from your Telegram password and cannot be recovered."))))
        "a:lock_change" -> show(TGSettingsSheet.Pin(TGPinForm(TGPinForm.Kind.CHANGE, t("Change app password"),
            listOf(TGPinField(t("PIN o contraseña")), TGPinField(t("Change app password"), "••••"), TGPinField(t("Repetir"))),
            t("Guardar"))))
        "a:lock_disable" -> show(TGSettingsSheet.Pin(TGPinForm(TGPinForm.Kind.DISABLE, t("Disable app lock"),
            listOf(TGPinField(t("PIN o contraseña"))), t("Disable app lock"))))
        // The core says so with its lock event, and the lock screen comes over everything.
        "a:lock_now" -> call { api.lockNow() }
        "a:siri" -> siri()
        "a:emoji_status" -> emojiStatus()
        "a:edit_account" -> show(TGSettingsSheet.AccountEditor)
        "a:name_color", "a:profile_color" -> show(TGSettingsSheet.ProfileStyle(key.removePrefix("a:")))
        else -> if (key.startsWith("c:")) accountMenu(key.removePrefix("c:"))
    }
}

/** What can be done with an account (accountsSection): use it, move it up, its alias, sign it out. */
private fun TGSettings.accountMenu(key: String) {
    val accounts = shell.state.value.accounts
    val index = accounts.indexOfFirst { it.key == key }
    if (index < 0) return
    val account = accounts[index]
    val items = mutableListOf<TGSettingItem>()
    // 5.1: «Usar» opened the other account at the chats (and Settings at «Apariencia»); it stays where it was.
    if (!account.current) items += TGSettingItem(t("Usar")) { shell.switchKeepingPlace(account, state.value.tab, pushed) }
    if (index > 0) items += TGSettingItem(t("Subir")) { moveUp(key) }
    items += TGSettingItem(t("Alias")) {
        show(TGSettingsSheet.Prompt("alias:$key", t("Alias"), account.alias, t("Nombre visible solo en este dispositivo"), 64))
    }
    items += TGSettingItem(t("Cerrar sesion"), danger = true) {
        show(TGSettingsSheet.Confirm(t("¿Cerrar la sesion de esta cuenta en este dispositivo?"), danger = true) {
            call { api.logout(key = key) }
        })
    }
    show(TGSettingsSheet.Actions("account-$key", tgAccountName(account), items))
}

private suspend fun TGSettings.moveUp(key: String) {
    val keys = shell.state.value.accounts.map { it.key }.toMutableList()
    val index = keys.indexOf(key)
    if (index <= 0) return
    keys[index] = keys[index - 1].also { keys[index - 1] = keys[index] }
    val list = call { api.accountReorder(keys = JSONArray(keys)) as? JSONArray }?.getOrNull() ?: return
    shell.adoptAccounts(list)
}

/** A form of the app lock was sent: false keeps it open (the passwords differ, or the core said no). */
internal suspend fun TGSettings.pin(form: TGPinForm, typed: List<String>): Boolean {
    fun mismatch(): Boolean {
        shell.showToast(t("The passwords do not match."))
        shell.play(TGHaptic.ERROR)
        return false
    }
    val result = when (form.kind) {
        TGPinForm.Kind.ENABLE -> {
            if (typed.size != 2) return false
            if (typed[0] != typed[1]) return mismatch()
            call { api.lockSet(pin = typed[0]) as? JSONObject }
        }
        TGPinForm.Kind.CHANGE -> {
            if (typed.size != 3) return false
            if (typed[1] != typed[2]) return mismatch()
            call { api.lockSet(pin = typed[1], current = typed[0]) as? JSONObject }
        }
        TGPinForm.Kind.DISABLE -> {
            val pin = typed.firstOrNull() ?: return false
            call { api.lockRemove(pin = pin) as? JSONObject }
        }
    }?.getOrNull() ?: return false
    shell.adoptLock(result)
    if (form.kind == TGPinForm.Kind.CHANGE) shell.showToast(t("Saved."))
    shell.play(TGHaptic.SUCCESS)
    return true
}

/** «Nombres de chats para Siri»: the account's chats, those Siri knows ticked. */
private suspend fun TGSettings.siri() {
    val list = call { api.siriChats(account = owner) as? JSONArray }?.getOrNull() ?: return
    show(TGSettingsSheet.Siri((0 until list.length()).mapNotNull { list.optJSONObject(it) }.mapNotNull { item ->
        (item.opt("id") as? Number)?.toLong()?.let { TGSiriChat(it, item.text("name"), item.optBoolean("selected")) }
    }))
}

/** Its «Guardar». */
internal suspend fun TGSettings.saveSiri(chosen: Set<Long>): Boolean =
    call { api.siriChats(account = owner, peers = JSONArray(chosen.sorted())) } != null

/** «Emoji status»: the custom emoji at once, or first whether to change or remove the one in use. */
private fun TGSettings.emojiStatus() {
    val status = state.value.premium?.optJSONObject("emoji_status")?.text("id").orEmpty()
    if (status.isEmpty()) {
        show(TGSettingsSheet.EmojiStatus)
        return
    }
    show(TGSettingsSheet.Actions("emoji-status", t("Emoji status"), listOf(
        TGSettingItem(t("Choose")) { show(TGSettingsSheet.EmojiStatus) },
        TGSettingItem(t("Remove"), danger = true) { setStatus(null, null) },
    )))
}

/** A custom emoji was chosen: for how long. */
fun TGSettings.statusChosen(id: String) {
    show(TGSettingsSheet.Actions("status-duration", t("Emoji status"), STATUS_DURATIONS.map { (label, seconds) ->
        TGSettingItem(t(label)) { setStatus(id, seconds) }
    }))
}

private suspend fun TGSettings.setStatus(id: String?, seconds: Int?) {
    val result = call { api.setEmojiStatus(id = id ?: Unset, duration = seconds ?: Unset) as? JSONObject }?.getOrNull() ?: return
    update { it.copy(premium = result) }
    shell.play(TGHaptic.SUCCESS)
}

/** 4.1 (point 16): once Telegram's «Profile / Name» screen goes, «Telegram Premium» shows what was applied there. */
internal suspend fun TGSettings.refreshPremium() {
    call { api.premiumSettings() as? JSONObject }?.getOrNull()?.let { data -> update { it.copy(premium = data) } }
}

/** One of them chosen, or null for the default. */
internal suspend fun TGSettings.setColor(field: String, id: Int?) {
    val result = call { api.setColor(field = field, color = id ?: Unset) as? JSONObject }?.getOrNull() ?: return
    update { it.copy(premium = result) }
    shell.play(TGHaptic.SUCCESS)
}
