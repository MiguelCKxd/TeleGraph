// 4.0 phase 3b: the contacts (app.js's contactsView), adding and editing a contact (contactForm), adding
// one by username (addByUsername) and creating groups and channels (newGroup, createCommunity), as
// native/ios/App/TGContacts.swift. The model lives on the store, so the contacts screen, a profile and the
// list's menu ask for the same forms; the home shows them and, once one has gone, the chat or profile it
// leads to. Plain Kotlin like TGChats: it runs (and is tested) on a desktop JVM; TGContactsViews.kt draws it.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject

/** A contact of Core.api_contacts. */
data class TGContact(
    val id: Long,
    val name: String,
    val first: String = "",
    val last: String = "",
    val phone: String = "",
    val username: String = "",
    val status: String = "",
    val emojiStatus: TGEmojiStatus? = null,
    val nameEmoji: List<TGDraftEmoji> = emptyList(),
    val peerStyle: TGPeerStyle = TGPeerStyle(),
) {
    /** Its chat, for opening it and for its photo when the list has it. */
    val chat: TGChat get() = TGChat(id = id, name = name, kind = "user", emojiStatus = emojiStatus, nameEmoji = nameEmoji, peerStyle = peerStyle)

    /** «@username · status», as the web's row. */
    val detail: String
        get() = listOfNotNull(username.takeIf { it.isNotEmpty() }?.let { "@$it" }, status.takeIf { it.isNotEmpty() })
            .joinToString(" · ")

    /** The web's search: the name or the @username, or three digits or more of the phone. */
    fun matches(query: String): Boolean {
        val text = query.trim().lowercase().removePrefix("@")
        if (text.isEmpty()) return true
        val digits = text.filter { it.isDigit() }
        return name.lowercase().contains(text) || username.lowercase().contains(text) ||
            (digits.length >= 3 && phone.contains(digits))
    }

    companion object {
        fun from(value: Any?): TGContact? {
            val item = value as? JSONObject ?: return null
            if (!item.has("id")) return null
            fun text(key: String) = if (item.isNull(key)) "" else item.optString(key)
            val id = item.optLong("id")
            return TGContact(id, if (item.has("name")) text("name") else id.toString(), text("first"), text("last"),
                text("phone"), text("username"), text("status"), TGEmojiStatus.from(item),
                TGDraftEmoji.placed(item.optJSONArray("name_emojis"), text("name")), TGPeerStyle.from(item.optJSONObject("peer_style")))
        }

        fun list(value: Any?): List<TGContact> {
            val items = value as? JSONArray ?: return emptyList()
            return (0 until items.length()).mapNotNull { from(items.opt(it)) }
        }
    }
}

/** A form of this phase, shown by the home. */
sealed interface TGContactForm {
    /** A new contact by phone (peer null), or the person shown saved or edited. */
    data class Contact(val peer: Long?, val first: String, val last: String, val phone: String, val adding: Boolean) : TGContactForm
    data object Username : TGContactForm
    /** «Nuevo grupo» or «New channel» from the list's menu. */
    data class Community(val channel: Boolean) : TGContactForm
    /** A group with the contacts chosen in the list. */
    data class Group(val people: List<Long>) : TGContactForm
}

/** Where a form leads once it has gone: a chat, or a person's profile. */
data class TGContactsOpening(val chat: TGChat, val profile: Boolean = false)

data class TGContactsState(
    /** Sorted by name, as the core lists them; null until they arrive. */
    val items: List<TGContact>? = null,
    val failed: String? = null,
    val query: String = "",
    /** The contacts chosen for a group or a card; empty while «Nuevo grupo» waits for them. */
    val selection: Set<Long>? = null,
    /** The form on screen; the home shows it. */
    val form: TGContactForm? = null,
    /** Bumped when a contact is added, changed or deleted: a profile on screen asks again. */
    val revision: Int = 0,
    /** Where a form leads once it has gone (a new chat, a group, a person found by username). */
    val opening: TGContactsOpening? = null,
) {
    // 5.1: filtered once per state; it was filtered again on every recomposition of the list (a selection, a toast).
    val visible: List<TGContact> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        if (query.isEmpty()) items.orEmpty() else items.orEmpty().filter { it.matches(query) }
    }
}

class TGContacts(private val store: TGStore, private val scope: CoroutineScope) {
    private val mutable = MutableStateFlow(TGContactsState())
    val state: StateFlow<TGContactsState> = mutable.asStateFlow()
    private val api get() = store.client.api
    private var owner: String? = null
    private var ownerRevision = -1

    /** Another account, the lock or signing out: nothing of the previous one stays. */
    fun follow() {
        val shell = store.state.value
        if (owner == shell.account && ownerRevision == shell.revision) return
        owner = shell.account
        ownerRevision = shell.revision
        mutable.value = TGContactsState()
    }

    private fun live(account: String, revision: Int): Boolean =
        store.state.value.let { it.account == account && it.revision == revision && !it.locked }

    private fun message(error: Exception): String = (error as? TGClientError.Core)?.message ?: store.t("Error")

    private fun report(error: Exception, account: String, revision: Int) {
        if (!live(account, revision)) return
        store.showToast(message(error))
        store.play(TGHaptic.ERROR)
    }

    /** The account and its revision now, or null while signed out or locked. */
    private fun context(): Pair<String, Int>? =
        store.state.value.let { shell -> shell.account?.takeIf { !shell.locked }?.let { it to shell.revision } }

    suspend fun load() {
        follow()
        val (account, revision) = context() ?: return
        try {
            val answer = api.contacts()
            if (!live(account, revision)) return
            // 5.1: a long address book was parsed on the main thread, and the list stuttered as it opened.
            val items = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) { TGContact.list(answer) }
            if (!live(account, revision)) return
            mutable.update { it.copy(items = items, failed = null) }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (!live(account, revision)) return
            mutable.update { if (it.items == null) it.copy(failed = message(error)) else it }
        }
    }

    fun search(query: String) = mutable.update { it.copy(query = query) }

    // ---- selection

    fun toggle(id: Long) = mutable.update { state ->
        val chosen = state.selection.orEmpty().let { if (id in it) it - id else it + id }
        state.copy(selection = chosen.ifEmpty { null })
    }

    fun selectAll() = mutable.update { state -> state.copy(selection = state.visible.map { it.id }.toSet()) }

    fun clearSelection() = mutable.update { it.copy(selection = null) }

    /** «Nuevo grupo»: with contacts chosen, its name; without, choose them in the list first. */
    fun newGroup() {
        val chosen = mutable.value.selection
        if (!chosen.isNullOrEmpty()) {
            mutable.update { state -> state.copy(form = TGContactForm.Group(state.items.orEmpty().map { it.id }.filter { it in chosen })) }
        } else {
            store.showToast(store.t("Selecciona participantes en la lista."))
            mutable.update { it.copy(selection = emptySet()) }
        }
    }

    // ---- forms

    fun show(form: TGContactForm?) = mutable.update { it.copy(form = form) }

    /** Where the last form leads, once: the home opens it when the form has gone. */
    fun takeOpening(): TGContactsOpening? {
        val opening = mutable.value.opening ?: return null
        mutable.update { it.copy(opening = null) }
        return opening
    }

    // ---- actions

    /** add_contact: a new contact by phone, or the person shown saved; a new one's chat opens. */
    suspend fun save(peer: Long?, first: String, last: String, phone: String): Boolean {
        val (account, revision) = context() ?: return false
        return try {
            val answer = api.addContact(first = first, last = last, phone = phone, peer = peer ?: Unset)
            if (!live(account, revision)) return false
            store.showToast(store.t("Saved."))
            store.play(TGHaptic.SUCCESS)
            val id = (answer as? JSONObject)?.takeIf { it.has("id") }?.optLong("id")
            if (peer == null && id != null) {
                val chat = store.chats.state.value.chat(id)
                    ?: TGChat(id = id, name = listOf(first, last).joinToString(" ").trim(), kind = "user")
                mutable.update { it.copy(opening = TGContactsOpening(chat)) }
            }
            changed()
            true
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            report(error, account, revision)
            false
        }
    }

    suspend fun delete(id: Long) {
        val (account, revision) = context() ?: return
        try {
            val answer = api.deleteContact(peer = id)
            if (!live(account, revision)) return
            if ((answer as? JSONObject)?.optBoolean("queued") == true) {
                store.showToast(store.t("Accion guardada; se enviara al volver la conexion."))
            }
            mutable.update { state ->
                state.copy(items = state.items?.filter { it.id != id },
                    selection = state.selection?.let { (it - id).ifEmpty { null } })
            }
            changed()
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            report(error, account, revision)
        }
    }

    /** 4.2: a person found by «Add with QR code» or «Scan QR code»: their contact card opens. */
    fun openProfile(chat: TGChat) = mutable.update { it.copy(opening = TGContactsOpening(chat, profile = true)) }

    /** The person behind an @username, whose profile then opens (only people: not channels or groups). */
    suspend fun addByUsername(value: String): Boolean {
        val chat = store.chats.resolve(value) ?: return false
        if (chat.kind != "user") {
            store.showToast(store.t("Choose a person, not a channel or group."))
            store.play(TGHaptic.ERROR)
            return false
        }
        mutable.update { it.copy(opening = TGContactsOpening(chat, profile = true)) }
        return true
    }

    /** create_group with the contacts chosen; its chat opens. */
    suspend fun createGroup(title: String, people: List<Long>): Boolean {
        val (account, revision) = context() ?: return false
        return try {
            val answer = api.createGroup(title = title, people = JSONArray(people))
            if (!live(account, revision)) return false
            val chat = TGChat.from(answer) ?: return false
            if (((answer as? JSONObject)?.optInt("missing") ?: 0) > 0) {
                store.showToast(store.t("Grupo creado; algunos usuarios no pudieron ser invitados."))
            }
            mutable.update {
                it.copy(selection = null, opening = TGContactsOpening(if (chat.kind.isEmpty()) chat.copy(kind = "group") else chat))
            }
            true
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            report(error, account, revision)
            false
        }
    }

    /** create_community: a group (maybe organised by topics) or a channel; its chat opens. */
    suspend fun createCommunity(title: String, about: String, channel: Boolean, forum: Boolean): Boolean {
        val (account, revision) = context() ?: return false
        return try {
            val answer = api.createCommunity(title = title, about = about, channel = channel, account = account,
                forum = !channel && forum)
            if (!live(account, revision)) return false
            val chat = TGChat.from(answer) ?: return false
            mutable.update { it.copy(opening = TGContactsOpening(chat)) }
            true
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            report(error, account, revision)
            false
        }
    }

    /** Something changed: the list asks again (when it has been shown) and a profile on screen too. */
    private fun changed() {
        mutable.update { it.copy(revision = it.revision + 1) }
        if (mutable.value.items != null) scope.launch { load() }
    }
}
