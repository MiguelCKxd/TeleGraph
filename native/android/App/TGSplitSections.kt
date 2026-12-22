package org.tgas.nativeui

/** Shared with the other clients. The empty value follows every section, including new ones.
 * Choosing a subset always keeps Chats and never forces the layout on a narrow device. */
internal class TGSplitSections(csv: String) {
    private val selected = csv.split(',').map(String::trim).toSet()
    val all = csv.isBlank()
    fun allows(section: String) = all || section == "chats" || section in selected

    fun custom(section: String = "", enabled: Boolean = false): String =
        (listOf("chats") + optional.keys.filter { if (section == it) enabled else !all && it in selected }).joinToString(",")

    companion object {
        val optional = linkedMapOf("contacts" to "Contactos", "news" to "Noticias", "calls" to "Calls",
            "stories" to "Stories", "settings" to "Ajustes")
    }
}

/** Only a destination, never a layer, conversation, composer, history or saveable state. Unlisted
 * search results have no list row to look up, so retain their routing metadata while unlocked. */
internal data class TGSplitTarget(
    val chat: TGChat,
    val topic: TGForumTopic? = null,
    val post: Long? = null,
)

internal class TGSplitMemory {
    private var target: TGSplitTarget? = null
    private var scope: Pair<String, Int>? = null
    private var listed = false
    private var preview = false

    fun discard(peer: Long? = null) {
        if (peer != null && target?.chat?.id != peer) return
        target = null
        scope = null
        listed = false
        preview = false
    }

    /** Called on the UI thread *before* removing the right-hand layers. This lets close preserve
     * even unsent keystrokes, and prevents their dispose handlers from closing a new peer. */
    fun park(destination: TGSplitTarget?, chats: TGChatsState, store: TGStore) {
        discard()
        val shell = store.state.value
        if (shell.locked || shell.stage != TGStage.READY || shell.account == null || shell.account != chats.account) return
        val conversation = store.conversation
        val current = conversation.state.value
        if (current.account != null && current.account != shell.account) return
        if (destination != null) {
            val chat = destination.chat
            scope = shell.account to shell.revision
            listed = chats.chat(chat.id) != null
            val row = if (listed) TGChat(id = chat.id, name = "") else chat.copy(
                preview = "", previewEmoji = emptyList(), previewFormats = emptyList(), draft = "", draftEmoji = emptyList())
            target = destination.copy(chat = row, topic = destination.topic?.copy(draft = "", hasDraft = false))
            preview = destination.topic == null && destination.post == null &&
                (current.peer == chat.id && current.preview || conversation.previewNext == chat.id)
        }
        conversation.closeForSection()
    }

    fun validate(chats: TGChatsState, shell: TGState) {
        val held = target ?: return
        if (shell.locked || shell.stage != TGStage.READY || shell.account != chats.account ||
            scope?.first != shell.account || scope?.second != shell.revision ||
            listed && chats.loaded && chats.chat(held.chat.id) == null) discard()
    }

    fun take(chats: TGChatsState, store: TGStore): TGSplitTarget? {
        validate(chats, store.state.value)
        val held = target ?: return null
        val row = chats.chat(held.chat.id) ?: if (listed) return null else held.chat
        if (preview) store.conversation.previewNext = row.id
        discard()
        return held.copy(chat = row)
    }
}
