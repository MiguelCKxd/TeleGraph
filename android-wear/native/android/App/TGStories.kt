// 4.0 phase 3q: «Historias» (stories.js): the active stories of the people and channels this account follows,
// asked for only when the section opens and grouped by who posted them (yours first, then the new ones and the
// seen ones, or the hidden ones), and the viewer with every action Telegram allows on a story: reactions, a
// private reply, sharing, the link, hiding someone's stories and reporting; on your own, who saw it, keeping it
// on your profile and deleting it. Publishing a photo or a video too. No Compose here: the JVM test runs it;
// TGStoriesViews.kt draws it in both designs. As native/ios/App/TGStories.swift.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import org.json.JSONArray
import org.json.JSONObject

/** The reactions the viewer offers (stories.js STORY_REACTIONS). */
val TG_STORY_REACTIONS = listOf("❤️", "👍", "🔥", "😂", "😮", "😢", "👏", "🎉")

/** How long a photo stays before the next story, in milliseconds (STORY_PHOTO_SECONDS). */
const val TG_STORY_PHOTO_MILLIS = 6000L

/** Who sees a new story (composeStory's «Audience»), as `publish_story` takes it. */
val TG_STORY_AUDIENCES = listOf("contacts" to "Contacts only", "close" to "Close friends", "everyone" to "Everyone")

/** A reaction on one of your stories and how many left it. */
data class TGStoryCount(val emoji: String, val count: Int)

/** One story (story_actions.story_row). */
data class TGStory(
    val id: Long,
    val video: Boolean,
    val caption: String,
    val date: Double,
    val reaction: String?,
    val pinned: Boolean,
    val noforwards: Boolean,
    val edited: Boolean,
    /** Your own stories: how many saw it and the reactions it got, the most first. */
    val views: Int?,
    val reactions: List<TGStoryCount>,
    val live: Boolean = false,
) {
    companion object {
        fun from(item: JSONObject?): TGStory? {
            if (item == null || item.opt("id") !is Number) return null
            val reactions = item.optJSONArray("reactions")
            return TGStory(
                id = item.optLong("id"),
                video = item.optString("kind") == "video",
                live = item.optString("kind") == "live",
                caption = if (item.isNull("caption")) "" else item.optString("caption"),
                date = item.optDouble("date", 0.0),
                reaction = if (item.isNull("reaction")) null else item.optString("reaction").ifEmpty { null },
                pinned = item.optBoolean("pinned"),
                noforwards = item.optBoolean("noforwards"),
                edited = item.optBoolean("edited"),
                views = (item.opt("views") as? Number)?.toInt(),
                reactions = (0 until (reactions?.length() ?: 0)).mapNotNull { index ->
                    val row = reactions?.optJSONObject(index) ?: return@mapNotNull null
                    val emoji = row.optString("emoji").ifEmpty { return@mapNotNull null }
                    TGStoryCount(emoji, row.optInt("count"))
                },
            )
        }
    }
}

/** The stories of one person or channel (story_actions.list_stories). */
data class TGStoryGroup(
    val peer: Long,
    val name: String,
    val own: Boolean,
    val kind: String,
    val username: String,
    val unread: Boolean,
    /** The newest story already seen. */
    val readMax: Long,
    val hidden: Boolean,
    val stories: List<TGStory>,
    /** 5.1: whether the list placed it under «New» when it loaded. Watching a story flips [unread] at once, and
     *  the rows used to jump to «Seen» under the finger (and split the list into «New / Seen / New / Seen»);
     *  the heading stays until the list is asked for again. */
    val listedNew: Boolean = unread,
) {
    /** How many are new: never on your own. */
    val unseen: Int get() = if (own) 0 else stories.count { it.id > readMax }
    val live: Boolean get() = stories.any { it.live }
    val newest: Double get() = stories.maxOfOrNull { it.date } ?: 0.0
    /** The reaction you left on one of them, shown by the name. */
    val reacted: String? get() = stories.firstOrNull { it.reaction != null }?.reaction
    /** The story the viewer starts at: the first one not seen yet, as Telegram does. */
    val start: Int get() = if (own) 0 else stories.indexOfFirst { it.id > readMax }.coerceAtLeast(0)

    companion object {
        fun from(item: JSONObject?): TGStoryGroup? {
            if (item == null || item.opt("peer") !is Number) return null
            val peer = item.optLong("peer")
            val stories = item.optJSONArray("stories")
            return TGStoryGroup(
                peer = peer,
                name = item.optString("name").ifEmpty { peer.toString() },
                own = item.optBoolean("own"),
                kind = item.optString("kind").ifEmpty { "user" },
                username = if (item.isNull("username")) "" else item.optString("username"),
                unread = item.optBoolean("unread"),
                readMax = item.optLong("read_max"),
                hidden = item.optBoolean("hidden"),
                stories = (0 until (stories?.length() ?: 0)).mapNotNull { TGStory.from(stories?.optJSONObject(it)) },
            )
        }

        fun list(value: Any?): List<TGStoryGroup> {
            val rows = value as? JSONArray ?: return emptyList()
            // 5.1: one row per person: the same one twice made Clásico's list crash on its key.
            return (0 until rows.length()).mapNotNull { from(rows.optJSONObject(it)) }.distinctBy { it.peer }
        }
    }
}

/** Someone who saw one of your stories (story_actions.viewers). */
data class TGStorySeer(val id: Long, val name: String, val date: Double, val reaction: String?)

/** A heading of the list ("own" carries none) and the places of its groups. */
data class TGStorySection(val key: String, val items: List<Int>)

/** Where the viewer is: which group and which of its stories. */
data class TGStoryPosition(val group: Int, val story: Int)

/** The person the viewer is turning away from, while the cube turns: their face stays until it has gone round.
 *  [forward]: on to the next person (the cube turns left) or back to the previous one. */
data class TGStoryLeaving(val peer: Long, val story: Int, val forward: Boolean, val serial: Int)

/** A sheet over the list or over the viewer. */
sealed interface TGStorySheet {
    data object Creator : TGStorySheet
    /** «Clásico»: a group's «⋯» (storyGroupActions) and the viewer's «⋯» (storyActions). */
    data class GroupMenu(val peer: Long) : TGStorySheet
    data object StoryMenu : TGStorySheet
    /** «Viewers» of one of your stories. */
    data class Seers(val views: Int, val reactions: Int, val forwards: Int, val rows: List<TGStorySeer>) : TGStorySheet
    /** «Report»: Telegram's reasons, then maybe a comment. */
    data class ReportReasons(val peer: Long, val id: Long, val title: String, val reasons: List<TGReportReason>) : TGStorySheet
    data class ReportComment(val peer: Long, val id: Long, val option: String, val optional: Boolean) : TGStorySheet
    /** «Publish story»: the file staged in the core, its caption and audience. */
    data class Publish(val key: String, val name: String) : TGStorySheet
}

/** «Historias»: the list, the viewer's place and what it shows over them. */
class TGStories(private val store: TGStore) {
    data class State(
        /** null while the core answers. */
        val groups: List<TGStoryGroup>? = null,
        /** The hidden stories are shown instead. */
        val hidden: Boolean = false,
        val problem: String? = null,
        val sheet: TGStorySheet? = null,
        val question: TGSettingsSheet.Confirm? = null,
        /** The viewer is up, at [position]. */
        val viewing: Boolean = false,
        val position: TGStoryPosition = TGStoryPosition(0, 0),
        /** While the cube turns to another person, the one it leaves (the view turns at once with reduced motion). */
        val leaving: TGStoryLeaving? = null,
        /** The system's picker for «Publish story», and the core staging the file. */
        val uploading: Boolean = false,
        val joiningLive: Boolean = false,
        /** 5.1: the viewer was asked to close (past the last story, «Share», «Hide stories»): it fades out and then
         *  calls [dismissed], instead of vanishing in one frame. */
        val closing: Boolean = false,
    ) {
        val currentGroup: TGStoryGroup? get() = groups?.getOrNull(position.group)
        val currentStory: TGStory? get() = currentGroup?.stories?.getOrNull(position.story)

        /** The groups by heading: yours, then «New» and «Seen» (or «Hidden stories»). */
        val sections: List<TGStorySection>
            get() {
                val result = LinkedHashMap<String, MutableList<Int>>()
                groups.orEmpty().forEachIndexed { index, group ->
                    val key = when {
                        group.own -> "own"
                        hidden -> "hidden"
                        group.listedNew -> "new"
                        else -> "seen"
                    }
                    result.getOrPut(key) { mutableListOf() } += index
                }
                return result.map { (key, items) -> TGStorySection(key, items) }
            }

        fun group(peer: Long): TGStoryGroup? = groups?.firstOrNull { it.peer == peer }
    }

    private val mutable = MutableStateFlow(State())
    val state: StateFlow<State> = mutable.asStateFlow()
    private val api get() = store.client.api
    private val account = store.state.value.account
    /** 5.0.1: whose stories these are, for the memory of photos. */
    internal val owner: String get() = account ?: ""
    private val t: (String) -> String = store::t
    /** Each list asked for: an answer for an older one is dropped. */
    private var feed = 0
    /** Stories marked seen in this screen, so each is marked once. */
    private val seen = mutableSetOf<String>()
    private var turns = 0
    private var reacting = false

    private fun current(): Boolean = store.state.value.let { it.account == account && !it.locked }

    private suspend fun <T> call(work: suspend () -> T): Result<T>? {
        if (!current()) return null
        return try {
            val result = work()
            if (current()) Result.success(result) else null
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current()) {
                store.showToast(tgFailure(store, error))
                store.play(TGHaptic.ERROR)
            }
            null
        }
    }

    // ---- the list

    /** Asks for the stories again, the hidden ones or not (the list stays while the same kind is asked for). */
    suspend fun refresh(hidden: Boolean? = null) {
        if (account == null || !current()) return
        val wanted = hidden ?: mutable.value.hidden
        val asked = ++feed
        mutable.update {
            it.copy(groups = if (wanted != it.hidden || it.problem != null) null else it.groups, hidden = wanted, problem = null)
        }
        try {
            val value = api.stories(account = account, hidden = wanted)
            if (!current() || feed != asked) return
            // 5.1: read apart from the main thread, as the contacts are.
            val groups = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) { TGStoryGroup.list(value) }
            if (!current() || feed != asked) return
            mutable.update { now -> now.copy(groups = groups).following(now) }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (!current() || feed != asked) return
            mutable.update { now -> now.copy(problem = tgFailure(store, error), groups = null).following(now) }
        }
    }

    /** 5.1: a new list under the viewer (deleting your last story asks for one while the viewer fades out): the
     *  viewer stays on the same person and story. It kept the old place, so another person's story came up under it
     *  and could be marked seen. When that person is no longer listed it shows nothing and fades out. */
    private fun State.following(before: State): State {
        if (!before.viewing) return this
        val peer = before.currentGroup?.peer
        val index = groups?.indexOfFirst { it.peer == peer } ?: -1
        val group = groups?.getOrNull(index)
        if (peer == null || group == null) return copy(position = TGStoryPosition(-1, 0), leaving = null, closing = true)
        val story = group.stories.indexOfFirst { it.id == before.currentStory?.id }
            .takeIf { it >= 0 } ?: before.position.story.coerceIn(0, (group.stories.size - 1).coerceAtLeast(0))
        return copy(position = TGStoryPosition(index, story), leaving = null)
    }

    fun heading(key: String): String? = when (key) {
        "new" -> t("New")
        "seen" -> t("Seen")
        "hidden" -> t("Hidden stories")
        else -> null
    }

    fun name(group: TGStoryGroup): String = if (group.own) t("Your stories") else group.name

    /** «2 new · 3 stories · 5 min ago». */
    fun subtitle(group: TGStoryGroup, now: Double = System.currentTimeMillis() / 1000.0): String {
        val count = group.stories.size
        val parts = mutableListOf(if (count == 1) t("1 story") else t("{count} stories").replace("{count}", count.toString()),
            ago(group.newest, now))
        if (group.unseen > 0) parts.add(0, if (group.unseen == 1) t("1 new") else t("{count} new").replace("{count}", group.unseen.toString()))
        return parts.filter { it.isNotEmpty() }.joinToString(" · ")
    }

    /** «just now», «5 min ago», «3 h ago» (storyAgo). */
    fun ago(stamp: Double, now: Double = System.currentTimeMillis() / 1000.0): String {
        if (stamp <= 0) return ""
        val minutes = ((now - stamp) / 60).toInt().coerceAtLeast(0)
        return when {
            minutes < 1 -> t("just now")
            minutes < 60 -> t("{count} min ago").replace("{count}", minutes.toString())
            else -> t("{count} h ago").replace("{count}", (minutes / 60).toString())
        }
    }

    /** The chat a group's «Open chat» goes to. */
    fun chat(group: TGStoryGroup): TGChat =
        store.chats.state.value.chat(group.peer) ?: TGChat(id = group.peer, name = group.name, kind = group.kind)

    /** Recheck a header tap on release. The clock may have advanced since the finger went down.
     * Resolve only the author here. A profile must never open the conversation or acknowledge messages. */
    internal fun author(peer: Long, id: Long): TGChat? {
        val state = mutable.value
        val group = state.currentGroup ?: return null
        if (account == null || !current() || !state.viewing || state.closing || state.leaving != null ||
            group.own || peer == 0L || group.peer != peer || state.currentStory?.id != id) return null
        return chat(group).takeUnless { it.isSelf }
    }

    /** A list photo: the chat's own when the list knows it, else whatever /avatar has. */
    fun avatar(group: TGStoryGroup): TGChat = chat(group).let {
        // A self chat uses the Saved Messages bookmark. Stories show the author's photo instead.
        if (it.photo == null || it.isSelf) it.copy(photo = it.photo.orEmpty(), isSelf = false) else it
    }

    /** Someone in «Viewers», as a chat for their photo. */
    fun seer(row: TGStorySeer): TGChat = store.chats.state.value.chat(row.id) ?: TGChat(id = row.id, name = row.name, photo = "")

    fun show(sheet: TGStorySheet?) = mutable.update { it.copy(sheet = sheet) }

    fun answered() = mutable.update { it.copy(question = null) }

    /** «Hide stories» (with a question first) or «Show stories» of someone. */
    fun toggleHidden(peer: Long) {
        val group = mutable.value.group(peer) ?: return
        val run: suspend () -> Unit = run@{
            val result = call { api.storyHide(account = account, peer = peer, hidden = !group.hidden) as? JSONObject }
                ?.getOrNull() ?: return@run
            store.showToast(t(if (result.optBoolean("hidden")) "Stories hidden." else "Stories shown again."))
            store.play(TGHaptic.SUCCESS)
            refresh()
        }
        if (group.hidden) store.launch(run)
        else mutable.update {
            it.copy(question = TGSettingsSheet.Confirm(
                t("Hide stories from {name}? You can see them again under Hidden stories.").replace("{name}", group.name), false, run))
        }
    }

    // ---- the viewer

    /** A validated album or archive item can be outside today's feed. Keep the regular list untouched. */
    internal fun openStory(chat: TGChat, story: TGStory, own: Boolean) {
        if (!current()) return
        val group = TGStoryGroup(chat.id, chat.name, own, chat.kind, "", false, story.id, false, listOf(story))
        mutable.value = State(groups = listOf(group), viewing = true)
    }

    /** Opens the viewer at someone's first story not seen yet. */
    fun open(peer: Long) {
        val groups = mutable.value.groups ?: return
        val index = groups.indexOfFirst { it.peer == peer }
        if (index < 0 || groups[index].stories.isEmpty()) return
        mutable.update { it.copy(viewing = true, closing = false, leaving = null, position = TGStoryPosition(index, groups[index].start)) }
    }

    /** Closes the viewer: while it is up it fades out first (it calls [dismissed]); locked, at once. */
    fun close() = mutable.update {
        if (it.viewing && current()) it.copy(closing = true) else it.copy(viewing = false, closing = false, leaving = null)
    }

    /** The viewer has faded out. */
    fun dismissed() = mutable.update { it.copy(viewing = false, closing = false, leaving = null) }

    /** The next or previous story: past the last one of someone, the next person's (or the viewer closes). */
    fun move(step: Int) {
        val state = mutable.value
        val groups = state.groups ?: return close()
        val at = state.position
        val group = groups.getOrNull(at.group) ?: return close()
        val story = at.story + step
        when {
            story >= group.stories.size ->
                if (at.group + 1 < groups.size) go(TGStoryPosition(at.group + 1, 0), forward = true) else close()
            story < 0 -> if (at.group > 0) go(TGStoryPosition(at.group - 1, (groups[at.group - 1].stories.size - 1).coerceAtLeast(0)), forward = false)
            else -> mutable.update { it.copy(position = at.copy(story = story)) }
        }
    }

    /** A swipe to the side: the next person (at their first story not seen) or the previous one. */
    fun moveGroup(step: Int) {
        val state = mutable.value
        val groups = state.groups ?: return
        // 5.1: nobody showing (the person went from the list while the viewer fades out): no one to turn to.
        if (state.currentGroup == null) return
        val index = state.position.group + step
        if (index >= groups.size) return close()
        if (index < 0 || groups[index].stories.isEmpty()) return
        go(TGStoryPosition(index, if (step > 0) groups[index].start else 0), forward = step > 0)
    }

    /** Another person: the cube turns from the one showing. */
    private fun go(next: TGStoryPosition, forward: Boolean) = mutable.update { state ->
        val leaving = state.currentGroup?.let { TGStoryLeaving(it.peer, state.position.story, forward, ++turns) }
        state.copy(position = next, leaving = leaving)
    }

    /** The cube has gone round: the face it left goes. */
    fun turned(serial: Int) = mutable.update { if (it.leaving?.serial == serial) it.copy(leaving = null) else it }

    /** Only the viewer button calls this. The stream is re-resolved by the core, never by URL.
     * A late reply cannot replace another call, join a different account or reopen a dismissed viewer. */
    internal suspend fun watchLive(peer: Long, id: Long): Boolean {
        val owner = account ?: return false
        val revision = store.state.value.revision
        fun showing(): Boolean = current() && store.state.value.let { it.revision == revision && it.stage == TGStage.READY } &&
            mutable.value.let { s -> s.viewing && !s.closing && s.leaving == null && s.currentGroup?.peer == peer &&
                s.currentStory?.let { it.id == id && it.live } == true }
        if (!showing() || mutable.value.joiningLive) return false
        val calls = store.calls
        val before = calls.state.value
        if (!calls.featureOn || !before.groupAvailable || before.call != null || before.group != null) {
            store.showToast(t("Calls are unavailable on this device."))
            return false
        }
        mutable.update { it.copy(joiningLive = true) }
        try {
            val client = store.client.forAccount(owner).api
            val result = client.storyLive(owner, "watch", JSONObject().put("peer", peer).put("id", id)) as? JSONObject
            val record = result?.optJSONObject("group")
            val joined = TGCall.from(record) ?: error(t("Error"))
            val now = calls.state.value
            if (!showing() || !calls.featureOn || !joined.viewOnly || joined.video || joined.screen ||
                now.call != null || now.group?.let { it.token != joined.token } == true) {
                val ended = runCatching { client.groupCallAction("leave", token = joined.token) }
                if (current() && calls.state.value.group?.token == joined.token) {
                    if (ended.isSuccess) calls.receiveGroup(ended.getOrNull()) else calls.refresh()
                }
                if (showing()) store.showToast(t("Calls are unavailable on this device."))
                return false
            }
            if (now.group?.active != true) calls.receiveGroup(record)
            calls.minimise(false)
            close()
            return true
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (showing()) store.showToast(tgFailure(store, error))
            return false
        } finally {
            mutable.update { it.copy(joiningLive = false) }
        }
    }

    /** The address of a story's photo or video; [view] keeps one download per showing. */
    fun url(group: TGStoryGroup, story: TGStory, view: String): String {
        if (story.live) return ""
        // 5.1: a photo fetched ahead used another `view` than its showing, so the showing never shared that download
        // and fetched it again. A photo keeps the first address asked for in this list; a video one per showing.
        val shared = if (story.video) view else synchronized(photoViews) { photoViews.getOrPut("${group.peer}/${story.id}") { view } }
        return store.client.resource("/story",
            mapOf("account" to (account ?: ""), "peer" to group.peer.toString(), "id" to story.id.toString(), "view" to shared))
    }
    private val photoViews = HashMap<String, String>()

    /** The story showing was seen (the photo loaded or the video started): told to Telegram once, as the web does;
     *  the list counts it as seen only on someone else's. */
    fun read(peer: Long, id: Long) {
        val key = "$peer/$id"
        if (account == null || !current() || mutable.value.group(peer)?.stories?.any { it.id == id && it.live } == true ||
            !seen.add(key)) return
        mutable.update { state ->
            state.copy(groups = state.groups?.map { group ->
                if (group.peer != peer || group.own || id <= group.readMax) group
                else group.copy(readMax = id, unread = group.stories.any { it.id > id })
            })
        }
        store.launch { call { api.storyRead(account = account, peer = peer, id = id) } }
    }

    private fun change(peer: Long, id: Long, update: (TGStory) -> TGStory) = mutable.update { state ->
        state.copy(groups = state.groups?.map { group ->
            if (group.peer != peer) group else group.copy(stories = group.stories.map { if (it.id == id) update(it) else it })
        })
    }

    /** A reaction on the story showing, or none (the same one again takes it away). */
    suspend fun react(emoji: String) {
        val state = mutable.value
        val group = state.currentGroup ?: return
        val story = state.currentStory ?: return
        // 5.1: one at a time. A quick second tap read the reaction before the first answer and sent the same one again.
        if (reacting || story.live) return
        val chosen = if (story.reaction == emoji) null else emoji
        reacting = true
        val answer = try {
            call { api.storyReact(account = account, peer = group.peer, id = story.id, emoji = chosen ?: JSONObject.NULL) as? JSONObject }
                ?.getOrNull()
        } finally {
            reacting = false
        }
        val result = answer ?: return
        change(group.peer, story.id) { it.copy(reaction = if (result.isNull("reaction")) null else result.optString("reaction").ifEmpty { null }) }
        store.showToast(t(if (chosen == null) "Reaction removed." else "Reaction sent."))
        store.play(TGHaptic.SUCCESS)
    }

    /** «Reply privately…»: true once sent. */
    suspend fun reply(text: String): Boolean {
        val message = text.trim()
        val state = mutable.value
        val group = state.currentGroup ?: return false
        val story = state.currentStory ?: return false
        if (message.isEmpty() || story.live) return false
        call { api.storyReply(account = account, peer = group.peer, id = story.id, text = message) } ?: return false
        store.showToast(t("Reply sent."))
        store.play(TGHaptic.SUCCESS)
        return true
    }

    /** «Share»: the viewer closes and the chats to send it to come up. */
    fun share() {
        val state = mutable.value
        val group = state.currentGroup ?: return
        val story = state.currentStory?.takeIf { !it.noforwards } ?: return
        close()
        store.sharing.show(TGShareRequest.Story(group.peer, story.id))
    }

    fun canCopyLink(group: TGStoryGroup): Boolean = group.own || group.username.isNotEmpty()

    /** The story's public link, for «Copy link». */
    suspend fun link(): String? {
        val state = mutable.value
        val group = state.currentGroup ?: return null
        val story = state.currentStory ?: return null
        return call { api.storyLink(account = account, peer = group.peer, id = story.id) as? JSONObject }?.getOrNull()
            ?.optString("link")?.ifEmpty { null }
    }

    /** «Viewers» of one of your stories. */
    suspend fun showSeers() {
        val story = mutable.value.currentStory ?: return
        val result = call { api.storyViewers(account = account, id = story.id) as? JSONObject }?.getOrNull() ?: return
        val rows = result.optJSONArray("rows")
        val seers = (0 until (rows?.length() ?: 0)).mapNotNull { index ->
            val row = rows?.optJSONObject(index) ?: return@mapNotNull null
            if (row.opt("peer") !is Number) return@mapNotNull null
            TGStorySeer(row.optLong("peer"), row.optString("name"), row.optDouble("date", 0.0),
                if (row.isNull("reaction")) null else row.optString("reaction").ifEmpty { null })
        }
        show(TGStorySheet.Seers(result.optInt("views"), result.optInt("reactions"), result.optInt("forwards"), seers))
    }

    fun seersLine(sheet: TGStorySheet.Seers): String = t("{views} views · {reactions} reactions · {forwards} shares")
        .replace("{views}", sheet.views.toString()).replace("{reactions}", sheet.reactions.toString())
        .replace("{forwards}", sheet.forwards.toString())

    /** Under one of your stories: how many saw it and its first reactions. */
    fun stats(story: TGStory): String {
        val views = story.views ?: return ""
        return t("{count} views").replace("{count}", views.toString()) +
            story.reactions.take(4).joinToString("") { "  ${it.emoji} ${it.count}" }
    }

    /** «Keep on profile» or «Remove from profile». */
    suspend fun togglePinned() {
        val state = mutable.value
        val group = state.currentGroup ?: return
        val story = state.currentStory ?: return
        val result = call { api.storyPin(account = account, id = story.id, pinned = !story.pinned) as? JSONObject }?.getOrNull() ?: return
        val pinned = if (result.has("pinned")) result.optBoolean("pinned") else !story.pinned
        change(group.peer, story.id) { it.copy(pinned = pinned) }
        store.showToast(t(if (pinned) "Kept on your profile." else "Removed from your profile."))
    }

    /** «Delete story», asked first. */
    fun askDelete() {
        val state = mutable.value
        val group = state.currentGroup ?: return
        val story = state.currentStory ?: return
        mutable.update {
            it.copy(question = TGSettingsSheet.Confirm(t("Delete this story for everyone?"), true) {
                if (call { api.storyDelete(account = account, id = story.id) } != null) {
                    store.showToast(t("Story deleted."))
                    var empty = false
                    mutable.update { now ->
                        val groups = now.groups?.map { item ->
                            if (item.peer != group.peer) item
                            else item.copy(stories = item.stories.filter { it.id != story.id }).also { left -> empty = left.stories.isEmpty() }
                        }
                        val position = if (now.position.group < (groups?.size ?: 0) && groups?.get(now.position.group)?.peer == group.peer) {
                            now.position.copy(story = now.position.story.coerceAtMost((groups[now.position.group].stories.size - 1).coerceAtLeast(0)))
                        } else now.position
                        now.copy(groups = groups, position = position)
                    }
                    if (empty || !mutable.value.viewing) {
                        close()
                        refresh()
                    }
                }
            })
        }
    }

    /** «Report»: Telegram answers with reasons to choose, a comment to write or that it was sent. */
    suspend fun report(peer: Long, id: Long, option: String = "", message: String = ""): Boolean {
        val result = call { api.storyReport(account = account, peer = peer, id = id, option = option, message = message) as? JSONObject }
            ?.getOrNull() ?: return false
        when (result.optString("status")) {
            "done" -> {
                store.showToast(t("Report sent. Thank you."))
                store.play(TGHaptic.SUCCESS)
                return true
            }
            "choose" -> {
                val options = result.optJSONArray("options")
                show(TGStorySheet.ReportReasons(peer, id, result.optString("title"), (0 until (options?.length() ?: 0)).mapNotNull { index ->
                    options?.optJSONObject(index)?.let { TGReportReason(it.optString("text"), it.optString("option")) }
                }))
            }
            else -> show(TGStorySheet.ReportComment(peer, id, result.optString("option").ifEmpty { option }, result.optBoolean("optional")))
        }
        return false
    }

    // ---- publishing

    fun create() {
        if (current() && !mutable.value.uploading && "stories" !in store.state.value.featuresOff)
            show(TGStorySheet.Creator)
    }

    /** «Publish story»: a photo or a video from the system's picker, staged by the core; then the caption and the audience. */
    suspend fun pick(camera: Boolean = false) {
        if (mutable.value.uploading) return
        mutable.update { it.copy(uploading = true) }
        val files = try {
            call { TGAttachment.list(api.pickFiles(kind = if (camera) "camera" else "gallery")) }?.getOrNull()
        } finally {
            mutable.update { it.copy(uploading = false) }
        }
        val file = files?.firstOrNull() ?: return
        val extra = files.drop(1).map { it.key }
        if (extra.isNotEmpty()) runCatching { api.discardFiles(keys = JSONArray(extra)) }
        if (!current()) return discard(file.key)
        show(TGStorySheet.Publish(file.key, file.name))
    }

    /** «Publish story»: true once Telegram took it. */
    suspend fun publish(key: String, caption: String, audience: String, options: JSONObject? = null,
                        last: Boolean = true): Boolean {
        val accepted = call {
            if (options == null) api.publishStory(account = account, key = key, caption = caption, audience = audience)
            else api.publishStory(account = account, key = key, caption = caption, audience = audience, options = options)
        }?.getOrNull()
        if (accepted != true) return false
        if (!last) return true
        store.showToast(t("Story published."))
        store.play(TGHaptic.SUCCESS)
        store.launch { refresh() }
        return true
    }

    /** A staged file that will not be published. */
    fun discard(key: String) = store.launch { runCatching { api.discardFiles(keys = JSONArray(listOf(key))) } }
}

/** One Telegram story per clip. Keep the final clip long enough to decode, even at 60.01 s. */
internal fun tgStoryParts(duration: Long): List<LongRange> {
    if (duration <= 0L) return listOf(0L..0L)
    val result = mutableListOf<LongRange>()
    var at = 0L
    while (at < duration) {
        val end = when {
            duration - at <= 60_000L -> duration
            duration - at < 61_000L -> duration - 1_000L
            else -> at + 60_000L
        }
        result += at until end
        at = end
    }
    return result
}

internal data class TGStoryTarget(val id: Long, val name: String, val count: Int)
internal data class TGStoryPolicy(val target: Long, val record: JSONObject) {
    val allowed = record.optBoolean("allowed")
    val slots = record.optInt("remaining", -1)
    // An external encoder can keep running after the creator leaves. It can be
    // controlled without permission to publish a new story or a remaining slot.
    val activeRelay = (record.opt("active_rtmp") as? String)?.takeIf { it.isNotBlank() }
    val relayPeer = (record.opt("active_rtmp_peer") as? Number)?.toLong()
    val limit = record.optInt("caption_limit", 200).coerceAtLeast(0)
    val periods: List<Int> = record.optJSONArray("periods")?.let { values ->
        (0 until values.length()).map { values.optInt(it) }.filter { it > 0 }.distinct()
    }.orEmpty().ifEmpty { listOf(86400) }

    fun rows(key: String) = record.optJSONArray(key)?.let { rows ->
        (0 until rows.length()).mapNotNull { rows.optJSONObject(it) }
    }.orEmpty()

    val targets = rows("targets").map {
        TGStoryTarget(it.optLong("peer"), it.optString("name"), it.optInt("count"))
    }
    fun accepts(count: Int) = allowed && count > 0 && (slots < 0 || count <= slots)
}

internal data class TGStoryMarker(
    val type: String, val label: String, val data: JSONObject, val x: Float = 50f, val y: Float = 48f,
    val width: Float = if (type == "reaction") 14f else 42f, val height: Float = 8f,
    val rotation: Float = 0f,
) {
    fun json() = JSONObject(data.toString()).put("type", type).put("x", x.toDouble()).put("y", y.toDouble())
        .put("w", width.toDouble()).put("h", height.toDouble()).put("rotation", rotation.toDouble())

    fun moved(dx: Float, dy: Float) = copy(x = (x + dx).coerceIn(width / 2f, 100f - width / 2f),
        y = (y + dy).coerceIn(height / 2f, 100f - height / 2f))
}

/** The review and the split uploader use the same immutable privacy snapshot. */
internal data class TGStoryPlan(
    val peer: Long = 0, val audience: String = "contacts", val include: Set<Long> = emptySet(),
    val exclude: Set<Long> = emptySet(), val caption: String = "", val period: Int = 86400,
    val pinned: Boolean = false, val screenshots: Boolean = true, val muted: Boolean = false,
    val cover: Long = 0L, val albums: Set<Long> = emptySet(), val music: JSONObject? = null,
    val areas: List<TGStoryMarker> = emptyList(), val entities: List<TGDraftFormat> = emptyList(),
    val comments: Boolean = true, val stars: Int = 0,
) {
    val validAudience: Boolean get() = peer != 0L || audience != "selected" || include.isNotEmpty()
    val audienceKey: String get() = if (peer == 0L) audience else "everyone"

    fun target(id: Long) = if (id == peer) this else copy(peer = id, albums = emptySet(), areas = emptyList(),
        period = 86400, entities = emptyList())

    fun privacy() = JSONObject().put("peer", peer).put("pinned", pinned).put("noforwards", !screenshots).apply {
        if (entities.isNotEmpty()) put("entities", JSONArray(entities.map { span ->
            // Stories take native Telegram offsets in UTF-16, unlike the text composer's code-point API.
            JSONObject().put("type", span.style).put("offset", span.start).put("length", span.end - span.start).apply {
                if (span.style == "link") put("url", span.argument)
            }
        }))
        if (peer == 0L) {
            if (audience == "selected") put("include", JSONArray(include.toList()))
            if (audience in listOf("everyone", "contacts")) put("exclude", JSONArray(exclude.toList()))
        }
    }

    fun media(range: LongRange, video: Boolean) = privacy().put("period", period).apply {
            if (albums.isNotEmpty()) put("albums", JSONArray(albums.toList()))
            if (areas.isNotEmpty()) put("areas", JSONArray(areas.map { it.json() }))
            if (music != null) put("music", music)
            if (video) {
                put("muted", muted)
                if (cover in range && cover > 0) put("cover", (cover - range.first) / 1000.0)
            }
        }

    fun stream(external: Boolean) = privacy().put("caption", caption).put("audience", audienceKey)
        .put("rtmp", external).put("video", !external).put("messages_enabled", comments)
        .put("stars", if (comments) stars else 0)
}
