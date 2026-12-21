// 4.0 phase 3m: members and administration of groups and channels, as app.js's manageCommunity (the group's
// or channel's «Ajustes»), inviteCommunityMembers, discussionGroups, communityMembers (the members, by tab,
// searched and 50 at a time) and communityMember (what an administrator may do with one of them). As
// native/ios/App/TGCommunity.swift. Plain Kotlin like TGWallpapers.kt: it runs (and is tested) on a desktop
// JVM; TGCommunityViews.kt draws it.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import org.json.JSONArray
import org.json.JSONObject

/** A group or channel as its profile gives it (Core.api_profile): what the account may change there and how
 *  it is set now. */
data class TGCommunityInfo(
    val id: Long,
    val name: String = "",
    val kind: String = "",
    val about: String = "",
    val username: String = "",
    val editInfo: Boolean = false,
    val changeUsername: Boolean = false,
    val setTtl: Boolean = false,
    val ban: Boolean = false,
    val manageReactions: Boolean = false,
    val invite: Boolean = false,
    val viewMembers: Boolean = false,
    val addAdmins: Boolean = false,
    val creator: Boolean = false,
    val addMembers: Boolean = false,
    val linkDiscussion: Boolean = false,
    /** A supergroup or a channel (Telegram's Channel); a basic group is not. */
    val channel: Boolean = false,
    val forum: Boolean = false,
    val photo: Boolean = false,
    val ttl: Int = 0,
    val slowmode: Int = 0,
    val reactions: String = "all",
    val canViewStats: Boolean = false,
) {
    val group: Boolean get() = kind == "group"

    /** «Ajustes» shows (app.js profileView's canManage). */
    val manages: Boolean
        get() = editInfo || ban || setTtl || manageReactions || changeUsername || invite || addMembers || linkDiscussion

    /** A member's row opens what an administrator may do with them; else their profile. */
    val managesMembers: Boolean get() = addAdmins || ban

    /** The tabs of «Members»: restricted and removed ones only where the account may ban. */
    val memberTabs: List<Pair<String, String>>
        get() = listOf("members" to "Members", "admins" to "Administrators") +
            if (channel && ban) listOf("restricted" to "Restricted", "removed" to "Removed") else emptyList()

    companion object {
        fun from(value: Any?): TGCommunityInfo? {
            val item = value as? JSONObject ?: return null
            val kind = item.optString("kind")
            if (!item.has("id") || kind != "group" && kind != "channel") return null
            val rights = item.optJSONObject("rights") ?: JSONObject()
            val names = item.optJSONArray("usernames")
            return TGCommunityInfo(
                id = item.optLong("id"), name = item.optString("name"), kind = kind,
                about = if (item.isNull("about")) "" else item.optString("about"),
                username = names?.optString(0).orEmpty(),
                editInfo = rights.optBoolean("can_edit_info"), changeUsername = rights.optBoolean("can_change_username"),
                setTtl = rights.optBoolean("can_set_ttl"), ban = rights.optBoolean("can_ban"),
                manageReactions = rights.optBoolean("can_manage_reactions"), invite = rights.optBoolean("can_invite"),
                viewMembers = rights.optBoolean("can_view_members"), addAdmins = item.optBoolean("add_admins"),
                creator = item.optBoolean("creator"), addMembers = item.optBoolean("can_add_members"),
                linkDiscussion = item.optBoolean("can_link_discussion"), channel = item.optBoolean("is_channel"),
                forum = item.optBoolean("forum"), photo = item.optBoolean("has_photo"), ttl = item.optInt("ttl"),
                slowmode = item.optInt("slowmode"), reactions = item.optString("reactions", "all"),
                canViewStats = rights.opt("can_view_stats") == true,
            )
        }
    }
}

/** A member in the list (Core.api_members). */
data class TGMember(val id: Long, val name: String, val role: String = "", val rank: String = "", val status: String = "") {
    /** «Administrator · Android · en línea» (communityMembers' row). */
    fun line(t: (String) -> String): String =
        listOf(if (role.isEmpty()) "" else t(role), rank, status).filter { it.isNotEmpty() }.joinToString(" · ")

    val chat: TGChat get() = TGChat(id = id, name = name, kind = "user")

    companion object {
        fun list(value: Any?): List<TGMember> {
            val items = value as? JSONArray ?: return emptyList()
            return (0 until items.length()).mapNotNull { index ->
                val item = items.optJSONObject(index) ?: return@mapNotNull null
                if (!item.has("id")) null else TGMember(item.optLong("id"), item.optString("name"), item.optString("role"),
                    item.optString("rank"), item.optString("status"))
            }
        }
    }
}

/** A right or a permission of a form: on or off, and whether the account may give it. */
data class TGRight(val key: String, val label: String, val on: Boolean, val grantable: Boolean = true) {
    companion object {
        /** `[key, label, on, grantable?]` rows, as the core sends them. */
        fun list(value: Any?): List<TGRight> {
            val rows = value as? JSONArray ?: return emptyList()
            return (0 until rows.length()).mapNotNull { index ->
                val row = rows.optJSONArray(index) ?: return@mapNotNull null
                TGRight(row.optString(0), row.optString(1), row.optBoolean(2), if (row.length() > 3) row.optBoolean(3) else true)
            }
        }
    }
}

/** One member as Core.api_member gives it: their role, what the account may do with them and their rights. */
data class TGMemberDetails(
    val role: String,
    val rank: String = "",
    val canAdmin: Boolean = false,
    val canBan: Boolean = false,
    /** In a basic group: administrator or not, and only «Remove member». */
    val basic: Boolean = false,
    val canRestrict: Boolean = false,
    val adminRights: List<TGRight> = emptyList(),
    val permissions: List<TGRight> = emptyList(),
    /** Until when a restriction or a ban lasts (seconds since 1970); null for ever. */
    val until: Long? = null,
) {
    val removed: Boolean get() = role == "Removed"

    /** The rights of «Administrator permissions»: in a basic group, only being one. */
    fun adminRows(t: (String) -> String): List<TGRight> =
        if (basic) listOf(TGRight("administrator", t("Administrator"), role == "Administrator")) else adminRights

    companion object {
        fun from(value: Any?): TGMemberDetails? {
            val item = value as? JSONObject ?: return null
            return TGMemberDetails(
                role = item.optString("role"), rank = item.optString("rank"), canAdmin = item.optBoolean("can_admin"),
                canBan = item.optBoolean("can_ban"), basic = item.optBoolean("basic"), canRestrict = item.optBoolean("can_restrict"),
                adminRights = TGRight.list(item.optJSONArray("admin_rights")),
                permissions = TGRight.list(item.optJSONArray("permissions")),
                until = if (item.isNull("until") || !item.has("until")) null else item.optLong("until"),
            )
        }
    }
}

/** A group a channel's discussion may be (Core.api_discussion_groups). */
data class TGDiscussionGroup(val id: Long, val name: String, val basic: Boolean)

/** The channel's linked discussion group (Telegram's own id, [linked]) and the groups it may be. */
data class TGLinkedChats(val linked: Long?, val groups: List<TGDiscussionGroup>) {
    /** The linked group as a chat id (app.js: -1000000000000 - linked). */
    val existing: Long? get() = linked?.let { -1_000_000_000_000L - it }

    /** The groups it could be instead. */
    val others: List<TGDiscussionGroup> get() = groups.filter { it.id != existing }
}

/** «Ajustes»'s choices (manageCommunity), by the text they show. */
enum class TGCommunityAction(val key: String) {
    FORUM_ON("Activar temas"), FORUM_OFF("Desactivar temas"), TITLE("Edit title"), ABOUT("Description"),
    PHOTO("Change photo"), REMOVE_PHOTO("Remove photo"), USERNAME("Change username"), TTL("Auto-delete messages"),
    PERMISSIONS("Permissions"), SLOWMODE("Slow mode"), REACTIONS("Reactions"), ADD("Add members"),
    INVITE("Invite link"), LINKED("Manage linked chats"),
}

/** What a member's sheet offers (communityMember). */
enum class TGMemberAction(val key: String, val danger: Boolean = false) {
    PROFILE("Contact card"), ADMIN("Administrator permissions"), RESTRICT("Apply member permissions"),
    UNRESTRICT("Remove restrictions"), REMOVE("Remove member", true), BAN("Ban member", true), UNBAN("Unban member"),
}

/** One choice of a sheet of choices: what it says and the value it sets. */
data class TGCommunityChoice(val value: Any, val label: String, val chosen: Boolean = false)

/** The sheet over the profile or the members. */
sealed class TGCommunitySheet {
    /** «Ajustes»: [actions] in order. */
    data class Manage(val actions: List<TGCommunityAction>) : TGCommunitySheet()

    /** The title, the description or the username. */
    data class Text(val field: String, val title: String, val value: String, val limit: Int) : TGCommunitySheet()

    /** Auto-delete, slow mode or reactions. */
    data class Choose(val field: String, val title: String, val choices: List<TGCommunityChoice>) : TGCommunitySheet()

    /** What members may do by default. */
    data class Permissions(val rights: List<TGRight>) : TGCommunitySheet()

    /** «Add members»: the contacts, [limit] at once (one in a basic group). */
    data class Invite(val contacts: List<TGContact>, val limit: Int) : TGCommunitySheet()

    /** A new invite link, to copy. */
    data class Link(val link: String) : TGCommunitySheet()

    /** «Manage linked chats». */
    data class Discussion(val data: TGLinkedChats) : TGCommunitySheet()

    /** A question before [action]. */
    class Confirm(val text: String, val danger: Boolean, val action: suspend () -> Unit) : TGCommunitySheet()

    /** A member's sheet, with what the account may do with them. */
    data class Member(val member: TGMember, val details: TGMemberDetails, val actions: List<TGMemberAction>) : TGCommunitySheet()

    /** «Administrator permissions» of a member, with their title. */
    data class Admin(val member: TGMember, val details: TGMemberDetails) : TGCommunitySheet()

    /** «Apply member permissions» (restrict) or «Ban member» (ban), each with how long. */
    data class Restrict(val member: TGMember, val details: TGMemberDetails, val action: String,
                        val durations: List<TGCommunityChoice>) : TGCommunitySheet()
}

/** Somewhere to go from a sheet: a chat (the linked group, a forum just made) or a member's profile. */
sealed class TGCommunityOpen {
    data class Chat(val chat: TGChat) : TGCommunityOpen()
    data class Profile(val chat: TGChat) : TGCommunityOpen()
}

/**
 * A group's or channel's management on one screen (its profile or its members): the sheet it shows and what
 * each choice does. [changed] runs after a change Telegram accepted (the profile or the list again).
 */
class TGCommunity(private val store: TGStore, val peer: Long, private val changed: suspend () -> Unit = {}) {
    data class State(
        val sheet: TGCommunitySheet? = null,
        /** Where to go once the sheet has gone. */
        val open: TGCommunityOpen? = null,
        /** Android's picker is up for «Change photo» (the core raises it). */
        val picking: Boolean = false,
    )

    private val mutable = MutableStateFlow(State())
    val state: StateFlow<State> = mutable.asStateFlow()
    private val api get() = store.client.api
    private val account = store.state.value.account
    private var busy = false
    /** The group or channel as its profile last said. */
    var info: TGCommunityInfo? = null

    private fun current(): Boolean = store.state.value.let { it.account == account && !it.locked }

    fun dismiss() = mutable.update { it.copy(sheet = null) }
    fun opened() = mutable.update { it.copy(open = null) }
    private fun show(sheet: TGCommunitySheet) = mutable.update { it.copy(sheet = sheet) }
    private fun go(open: TGCommunityOpen) = mutable.update { it.copy(sheet = null, open = open) }

    /** One call to the core, or null once it has said what failed. */
    private suspend fun <T> call(work: suspend () -> T): Result<T>? {
        if (!current()) return null
        return try {
            val result = work()
            if (current()) Result.success(result) else null
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current()) {
                store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                store.play(TGHaptic.ERROR)
            }
            null
        }
    }

    // ---- «Ajustes» (manageCommunity)

    /** Its choices, those the account may use, in app.js's order. */
    fun actions(info: TGCommunityInfo): List<TGCommunityAction> = buildList {
        if (info.creator && info.group) add(if (info.forum) TGCommunityAction.FORUM_OFF else TGCommunityAction.FORUM_ON)
        if (info.editInfo) {
            add(TGCommunityAction.TITLE)
            add(TGCommunityAction.ABOUT)
            add(TGCommunityAction.PHOTO)
            if (info.photo) add(TGCommunityAction.REMOVE_PHOTO)
        }
        if (info.changeUsername) add(TGCommunityAction.USERNAME)
        if (info.setTtl) add(TGCommunityAction.TTL)
        if (info.ban && info.group) add(TGCommunityAction.PERMISSIONS)
        if (info.ban && info.group && info.channel) add(TGCommunityAction.SLOWMODE)
        if (info.manageReactions) add(TGCommunityAction.REACTIONS)
        if (info.addMembers) add(TGCommunityAction.ADD)
        if (info.invite) add(TGCommunityAction.INVITE)
        if (info.linkDiscussion) add(TGCommunityAction.LINKED)
    }

    /** «Ajustes» from the profile. */
    fun manage(info: TGCommunityInfo) {
        this.info = info
        show(TGCommunitySheet.Manage(actions(info)))
    }

    /** One of «Ajustes»'s choices, once its sheet has gone. */
    suspend fun choose(action: TGCommunityAction) {
        val info = info ?: return
        val t = store::t
        when (action) {
            TGCommunityAction.FORUM_ON, TGCommunityAction.FORUM_OFF -> show(TGCommunitySheet.Confirm(
                t(if (info.forum) "Volver a mostrar todos los mensajes juntos"
                  else "Organizar este grupo por temas. Un grupo básico se convertirá en supergrupo."), danger = false) {
                toggleForum(!info.forum, migrate = !info.channel)
            })
            TGCommunityAction.TITLE -> show(TGCommunitySheet.Text("title", t("Edit title"), info.name, 128))
            TGCommunityAction.ABOUT -> show(TGCommunitySheet.Text("about", t("Description"), info.about, 255))
            TGCommunityAction.USERNAME -> show(TGCommunitySheet.Text("username", t("Change username"), info.username, 32))
            TGCommunityAction.PHOTO -> pickPhoto()
            TGCommunityAction.REMOVE_PHOTO -> show(TGCommunitySheet.Confirm(t("Remove photo") + "?", danger = true) {
                change("photo")
            })
            TGCommunityAction.TTL -> show(TGCommunitySheet.Choose("ttl", t("Auto-delete messages"),
                listOf(0 to "Off", 86400 to "1 day", 604800 to "1 week", 2678400 to "1 month").map { (value, label) ->
                    TGCommunityChoice(value, t(label), info.ttl == value)
                }))
            TGCommunityAction.SLOWMODE -> show(TGCommunitySheet.Choose("slowmode", t("Slow mode"),
                listOf(TGCommunityChoice(0, t("Off"), info.slowmode == 0)) +
                    listOf(10, 30, 60, 300, 900, 3600).map { TGCommunityChoice(it, seconds(it), info.slowmode == it) }))
            TGCommunityAction.REACTIONS -> show(TGCommunitySheet.Choose("reactions", t("Reactions"),
                listOf("all" to "All", "none" to "Off").map { (value, label) -> TGCommunityChoice(value, t(label), info.reactions == value) }))
            TGCommunityAction.PERMISSIONS -> permissions()
            TGCommunityAction.ADD -> invite()
            TGCommunityAction.INVITE -> inviteLink()
            TGCommunityAction.LINKED -> discussion()
        }
    }

    /** «10 s», «3.600 s» (app.js: Intl's unit «second»). */
    private fun seconds(value: Int): String =
        java.text.NumberFormat.getIntegerInstance(tgLocale(store.state.value.language)).format(value) + " s"

    /** One setting of the group or channel (group_change); the answer, or null once it said what failed. */
    suspend fun change(field: String, value: Any? = null, key: String? = null): Any? {
        if (busy) return null
        busy = true
        try {
            val result = call {
                api.groupChange(peer = peer, field = field, value = value ?: Unset, key = key ?: Unset, account = account)
            } ?: return null
            store.play(TGHaptic.SUCCESS)
            changed()
            return result.getOrNull() ?: true
        } finally {
            busy = false
        }
    }

    /** A text form's «Guardar»: done when Telegram took it. */
    suspend fun save(field: String, text: String): Boolean = change(field, text) != null

    /** A choice of auto-delete, slow mode or reactions. */
    suspend fun set(field: String, value: Any) {
        change(field, value)
    }

    /** «Change photo»: one picture from the system's picker, staged by the core, then the group's photo. */
    private suspend fun pickPhoto() {
        mutable.update { it.copy(picking = true) }
        val chosen = try {
            call { TGAttachment.list(api.pickFiles(kind = "gallery")).map { it.key } }?.getOrNull()
        } finally {
            mutable.update { it.copy(picking = false) }
        }
        val key = chosen?.firstOrNull() ?: return
        val extra = chosen.drop(1)
        if (extra.isNotEmpty()) runCatching { api.discardFiles(keys = JSONArray(extra)) }
        photo(key)
    }

    /** A picture staged in the core under [key] (iOS's picker uploads it itself) becomes the group's photo. */
    suspend fun photo(key: String) {
        if (change("photo", key = key) == null) runCatching { api.discardFiles(keys = JSONArray(listOf(key))) }
    }

    /** «Permissions»: what members may do by default. */
    private suspend fun permissions() {
        val rows = call { TGRight.list(api.communityPermissions(peer = peer)) }?.getOrNull() ?: return
        show(TGCommunitySheet.Permissions(rows))
    }

    /** «Guardar» of «Permissions»: only what changed; nothing changed closes it. */
    suspend fun savePermissions(rows: List<TGRight>, chosen: Map<String, Boolean>): Boolean {
        val changes = rows.filter { chosen[it.key] != null && chosen[it.key] != it.on }.associate { it.key to chosen.getValue(it.key) }
        return changes.isEmpty() || change("permissions", JSONObject(changes)) != null
    }

    /** «Add members»: the contacts, fifty at once in a supergroup or channel, one in a basic group. */
    private suspend fun invite() {
        val contacts = call { TGContact.list(api.contacts()) }?.getOrNull() ?: return
        show(TGCommunitySheet.Invite(contacts, if (info?.channel == true) 50 else 1))
    }

    /** «Confirm» of «Add members»: says how many Telegram let in. */
    suspend fun addMembers(people: List<Long>): Boolean {
        if (people.isEmpty()) {
            store.showToast(store.t("Selecciona participantes en la lista."))
            return false
        }
        val result = call { api.membersAdd(peer = peer, users = JSONArray(people), account = account) }?.getOrNull() ?: return false
        val missing = (result as? JSONObject)?.optInt("missing") ?: 0
        store.showToast(if (missing > 0) store.t("Add members") + " · ${people.size - missing}/${people.size}" else store.t("Saved."))
        store.play(TGHaptic.SUCCESS)
        changed()
        return true
    }

    /** «Invite link»: a new one, to copy. */
    private suspend fun inviteLink() {
        val link = (change("invite") as? JSONObject)?.optString("link").orEmpty()
        if (link.isNotEmpty()) show(TGCommunitySheet.Link(link))
    }

    /** «Activar temas» or «Desactivar temas»; the group (a supergroup now, maybe) opens. */
    private suspend fun toggleForum(enabled: Boolean, migrate: Boolean) {
        val result = call { api.forumToggle(peer = peer, enabled = enabled, migrate = migrate, account = account) }?.getOrNull() ?: return
        store.play(TGHaptic.SUCCESS)
        changed()
        TGChat.from(result)?.let { go(TGCommunityOpen.Chat(it)) }
    }

    /** «Manage linked chats»: the channel's discussion group and the groups it could be. */
    private suspend fun discussion() {
        val result = call { api.discussionGroups(peer = peer) }?.getOrNull() as? JSONObject ?: return
        val items = result.optJSONArray("items") ?: JSONArray()
        show(TGCommunitySheet.Discussion(TGLinkedChats(
            if (result.isNull("linked") || !result.has("linked")) null else result.optLong("linked"),
            (0 until items.length()).mapNotNull { index ->
                items.optJSONObject(index)?.let { TGDiscussionGroup(it.optLong("id"), it.optString("name"), it.optBoolean("basic")) }
            })))
    }

    /** «Open linked group». */
    fun openLinked(data: TGLinkedChats) {
        val id = data.existing ?: return
        go(TGCommunityOpen.Chat(TGChat(id = id, name = data.groups.firstOrNull { it.id == id }?.name ?: store.t("Link discussion group"),
            kind = "group")))
    }

    /** «Unlink discussion group» or a group of the list, each after its question. */
    fun askLink(data: TGLinkedChats, group: TGDiscussionGroup?) {
        val t = store::t
        val text = if (group == null) t("Unlink discussion group") + "?"
        else group.name + " · " + t(if (group.basic) "Linking makes the discussion history visible to new members. A basic group must be upgraded first."
                                    else "Link this discussion group and make its history visible?")
        show(TGCommunitySheet.Confirm(text, danger = group == null) { link(data, group) })
    }

    private suspend fun link(data: TGLinkedChats, group: TGDiscussionGroup?) {
        saveMember {
            api.setDiscussion(peer = peer, group = group?.id ?: Unset, expected = data.linked ?: Unset,
                expose = group != null, migrate = group?.basic == true, account = account)
        }
    }

    // ---- a member (communityMember)

    /** A member's row: what an administrator may do with them, or their profile. */
    suspend fun member(member: TGMember, manages: Boolean) {
        if (!manages) return go(TGCommunityOpen.Profile(member.chat))
        val details = call { TGMemberDetails.from(api.member(peer = peer, user = member.id, account = account)) }?.getOrNull() ?: return
        show(TGCommunitySheet.Member(member, details, memberActions(details)))
    }

    /** What the account may do with them, in app.js's order. */
    fun memberActions(details: TGMemberDetails): List<TGMemberAction> = buildList {
        add(TGMemberAction.PROFILE)
        if (details.canAdmin && !details.removed) add(TGMemberAction.ADMIN)
        if (details.canRestrict && !details.removed) add(TGMemberAction.RESTRICT)
        if (details.canBan && details.role == "Restricted") add(TGMemberAction.UNRESTRICT)
        if (details.canBan && !details.removed) add(TGMemberAction.REMOVE)
        if (details.canBan && !details.basic && !details.removed) add(TGMemberAction.BAN)
        if (details.canBan && details.removed) add(TGMemberAction.UNBAN)
    }

    /** One choice of a member's sheet, once it has gone. */
    fun act(member: TGMember, details: TGMemberDetails, action: TGMemberAction) {
        val t = store::t
        when (action) {
            TGMemberAction.PROFILE -> go(TGCommunityOpen.Profile(member.chat))
            TGMemberAction.ADMIN -> show(TGCommunitySheet.Admin(member, details))
            TGMemberAction.RESTRICT -> show(TGCommunitySheet.Restrict(member, details, "restrict", durations(details, "restrict")))
            TGMemberAction.BAN -> show(TGCommunitySheet.Restrict(member, details, "ban", durations(details, "ban")))
            TGMemberAction.UNRESTRICT, TGMemberAction.REMOVE, TGMemberAction.UNBAN -> {
                val verb = if (action == TGMemberAction.REMOVE) "remove" else "unban"
                show(TGCommunitySheet.Confirm(t(action.key) + ": " + member.name + "?", danger = action.danger) {
                    restrict(member, verb)
                })
            }
        }
    }

    /** How long a restriction or a ban lasts: for ever, an hour, a day, a week, or until when it ends now. */
    fun durations(details: TGMemberDetails, action: String, now: Long = System.currentTimeMillis() / 1000): List<TGCommunityChoice> {
        val t = store::t
        val choices = mutableListOf(TGCommunityChoice("", t("Forever"), true), TGCommunityChoice(3600, t("For 1 hour")),
            TGCommunityChoice(86400, t("For 1 day")), TGCommunityChoice(604800, t("For 7 days")))
        val until = details.until
        if (action == "restrict" && until != null && until - now >= 60) {
            val format = java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT,
                tgLocale(store.state.value.language))
            choices[0] = choices[0].copy(chosen = false)
            choices.add(0, TGCommunityChoice("current", format.format(java.util.Date(until * 1000)), true))
        }
        return choices
    }

    /** «Guardar» of «Administrator permissions»: only what changed; nothing at all just closes it. */
    suspend fun saveAdmin(member: TGMember, details: TGMemberDetails, chosen: Map<String, Boolean>, rank: String): Boolean {
        val rows = details.adminRows(store::t)
        val changes = rows.filter { chosen[it.key] != null && chosen[it.key] != it.on }.associate { it.key to chosen.getValue(it.key) }
        val title = if (!details.basic && rank != details.rank) rank else null
        if (changes.isEmpty() && title == null) return true
        return saveMember { api.memberAdmin(peer = peer, user = member.id, changes = JSONObject(changes), rank = title ?: Unset, account = account) }
    }

    /** «Confirm» of «Apply member permissions» or «Ban member»: what changed and for how long. */
    suspend fun saveRestriction(member: TGMember, sheet: TGCommunitySheet.Restrict, chosen: Map<String, Boolean>, duration: Any,
                                now: Long = System.currentTimeMillis() / 1000): Boolean {
        val rows = if (sheet.action == "restrict") sheet.details.permissions else emptyList()
        val changes = rows.filter { chosen[it.key] != null && chosen[it.key] != it.on }.associate { it.key to chosen.getValue(it.key) }
        val seconds: Any = when (duration) {
            "current" -> maxOf(60L, (sheet.details.until ?: now) - now)
            "" -> Unset
            else -> duration
        }
        return saveMember {
            api.memberRestrict(peer = peer, user = member.id, changes = if (sheet.action == "restrict") JSONObject(changes) else Unset,
                action = sheet.action, duration = seconds, account = account)
        }
    }

    /** «Remove member», «Remove restrictions» or «Unban member». */
    suspend fun restrict(member: TGMember, action: String) {
        saveMember { api.memberRestrict(peer = peer, user = member.id, action = action, account = account) }
    }

    private suspend fun saveMember(work: suspend () -> Any?): Boolean {
        if (busy) return false
        busy = true
        try {
            call { work() } ?: return false
            store.play(TGHaptic.SUCCESS)
            changed()
            return true
        } finally {
            busy = false
        }
    }
}

/**
 * The members of a group or channel (communityMembers): one tab at a time, searched (a moment after the
 * last letter) and 50 at a time.
 */
class TGMembers(private val store: TGStore, val peer: Long, val tabs: List<Pair<String, String>>) {
    data class State(
        val mode: String = "members",
        val query: String = "",
        /** Null while the first page comes. */
        val items: List<TGMember>? = null,
        val more: Boolean = false,
        val next: Int = 0,
        val loading: Boolean = false,
        /** What failed, with «Reintentar» under it. */
        val failed: String? = null,
    ) {
        /** The administrators' tab is not searched. */
        val searches: Boolean get() = mode != "admins"
    }

    private val mutable = MutableStateFlow(State())
    val state: StateFlow<State> = mutable.asStateFlow()
    private val account = store.state.value.account
    private var generation = 0
    private var waiting: Job? = null

    private fun current(): Boolean = store.state.value.let { it.account == account && !it.locked }

    fun select(mode: String) {
        mutable.update { it.copy(mode = mode) }
        reload()
    }

    fun search(query: String) {
        mutable.update { it.copy(query = query) }
        // 5.1: each letter emptied the list into «Cargando...» until the answer came; the rows stay until then.
        reload(keep = true)
    }

    /** The first page again, a moment later (app.js: 220 ms after the last change); [keep] leaves the rows
     *  shown until it comes (a search, or the list again after a change), not a tab of other people. */
    fun reload(wait: Long = 220, keep: Boolean = false) {
        waiting?.cancel()
        val mine = ++generation
        mutable.update { it.copy(items = if (keep) it.items else null, more = false, next = 0, failed = null, loading = true) }
        waiting = store.launchJob {
            delay(wait)
            load(0, mine)
        }
    }

    /** The next page, when the end of the list shows (or «Más»). */
    fun more() {
        val now = mutable.value
        if (now.loading || !now.more) return
        mutable.update { it.copy(loading = true) }
        val mine = generation
        store.launch { load(now.next, mine) }
    }

    /** «Reintentar»: the page that failed. */
    fun retry() {
        val now = mutable.value
        if (now.items == null) return reload(0)
        mutable.update { it.copy(failed = null, loading = true) }
        val mine = generation
        store.launch { load(now.next, mine) }
    }

    suspend fun load(offset: Int, mine: Int = generation) {
        val asked = mutable.value
        try {
            val result = store.client.api.members(peer = peer, offset = offset, query = if (asked.searches) asked.query.trim() else "",
                admins = asked.mode == "admins", mode = if (asked.mode == "admins") "members" else asked.mode) as? JSONObject
            if (mine != generation || !current()) return
            val items = TGMember.list(result?.optJSONArray("items"))
            val next = result?.optInt("next") ?: offset
            mutable.update {
                // 5.0.1: pages are fetched by offset; someone joining or leaving between two pages repeats a member,
                // and a repeated key crashes the LazyColumn.
                val shown = if (offset == 0) emptyList() else it.items.orEmpty()
                val seen = shown.mapTo(HashSet()) { member -> member.id }
                it.copy(items = shown + items.filter { member -> seen.add(member.id) },
                    more = result?.optBoolean("more") == true && next > offset, next = next, loading = false, failed = null)
            }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (mine != generation || !current()) return
            mutable.update {
                it.copy(items = if (offset == 0) emptyList() else it.items, loading = false,
                    failed = (error as? TGClientError.Core)?.message ?: store.t("Error"))
            }
        }
    }
}
