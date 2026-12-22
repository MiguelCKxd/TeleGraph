package org.tgas.nativeui

/** Stable keys are shared across designs. These labels describe possible actions, never permissions. */
internal enum class TGActionMenu(val field: String, val title: String) {
    Chat("menu_chat", "Chats"),
    Message("menu_message", "Mensajes"),
    Chats("menu_chats", "Chat list header"),
    Conversation("menu_conversation", "Chat header"),
    ChatSelection("menu_chat_selection", "Selected chats"),
    MessageSelection("menu_message_selection", "Selected messages"),
    ContactSelection("menu_contact_selection", "Selected contacts"),
    News("menu_news", "Noticias");

    /** Match each design's original order until the user actually chooses another. */
    fun catalog(modern: Boolean): List<TGMenuEntry> {
        val actions = when (this) {
            Chat -> (if (modern) "select folder open_chat preview scheduled" else "select preview scheduled folder") +
                " read pin mute archive move_up move_down $tools clear delete"
            Message -> (if (modern) "" else "tone saved_tags edit ") +
                "reply reply_photo gif tags copy select_text quote profile_music pack translate summarize transcribe " +
                (if (modern) "tone saved_tags edit " else "") +
                "sticker open save share open_link copy_link forward save_messages pin report " +
                (if (modern) "react delete delete_everyone select select_album" else "select select_album react delete delete_everyone")
            Chats -> "new_chat contacts new_group new_channel archive show_archive show_tabs windows news calls stories downloads saved reconnect settings designs"
            Conversation -> "as_messages as_chats " + (if (modern) "search" else "search_tags search profile pin") +
                " scheduled discussion tools forum_view tags invites moderation protect calendar identity shortcuts admin stats $tools translate clear delete"
            ChatSelection -> "select_all deselect_all archive unarchive mute unmute read unread pin unpin folder delete"
            ContactSelection -> if (modern) "select_all new_group share" else "select_all share new_group profile"
            News -> "more less share"
            MessageSelection -> "select_all copy forward save_messages delete" + if (modern) "" else " delete_everyone"
        }
        return actions.split(' ').map { id ->
            val label = when {
                id == "share" && this == ContactSelection -> "Share contact"
                id == "share" && this == News -> "Compartir"
                id == "new_group" && this == ContactSelection -> "Nuevo grupo con seleccionados"
                id == "profile" && this == ContactSelection -> "Contact card"
                id == "read" && this == Chat -> "Marcar como leído o no leído"
                id == "archive" && this == Chat -> "Archivar o desarchivar"
                id == "archive" && this == Chats -> "Archivados"
                id == "pin" && this == Conversation -> "Pinned messages"
                id == "tags" && this == Conversation -> "Member tags"
                id == "translate" && this == Conversation -> "Automatic translation (Premium)"
                id == "delete" && (this == Chat || this == Conversation || this == ChatSelection) -> "Delete chat"
                id == "delete" && this == MessageSelection && !modern -> "Delete for me"
                id == "delete_everyone" && this == MessageSelection -> "Delete for everyone"
                id == "forward" && this == MessageSelection -> "Forward message"
                else -> labels.getValue(id)
            }
            TGMenuEntry(if (id == "open_chat") "open" else id, label)
        }
    }

    companion object {
        private const val tools = "call video conference group_call notifications start_secret secret_key export new_window wallpaper"
        private val labels = mapOf(
            "more" to "More like this", "less" to "Less like this",
            "select" to "Select", "folder" to "Add to folder", "open_chat" to "Abrir chat", "preview" to "Preview",
            "scheduled" to "Scheduled messages", "read" to "Marcar como leido", "pin" to "Fijar", "mute" to "Silenciar",
            "archive" to "Archivar", "move_up" to "Move pin up", "move_down" to "Move pin down",
            "call" to "Call", "video" to "Video call", "conference" to "Conference call", "group_call" to "Group call",
            "notifications" to "Notifications", "start_secret" to "Iniciar chat secreto", "secret_key" to "Clave de cifrado y autodestrucción",
            "export" to "Exportar chat", "new_window" to "Open chat in new window", "wallpaper" to "Chat background",
            "clear" to "Clear history", "delete" to "Eliminar", "delete_everyone" to "Eliminar para todos",
            "tone" to "Save for notifications", "saved_tags" to "Edit tags", "edit" to "Editar", "reply" to "Responder",
            "reply_photo" to "Reply to photo", "gif" to "Saved GIFs", "tags" to "Member tags", "copy" to "Copy text",
            "select_text" to "Select text", "quote" to "Quote selection", "profile_music" to "Add to profile", "pack" to "View pack",
            "translate" to "Translation", "summarize" to "Summarize with Telegram AI", "transcribe" to "Transcribe audio",
            "sticker" to "Create sticker", "open" to "Open", "save" to "Save", "share" to "Share", "open_link" to "Open link",
            "copy_link" to "Copy link", "forward" to "Reenviar", "save_messages" to "Save to Saved Messages",
            "report" to "Denunciar mensaje", "select_album" to "Select {count} items", "react" to "Reactions",
            "new_chat" to "Nuevo chat", "contacts" to "Contactos", "new_group" to "Nuevo grupo", "new_channel" to "New channel",
            "show_archive" to "Show archived chats", "show_tabs" to "Show hidden tabs", "windows" to "Windows",
            "news" to "Noticias", "calls" to "Calls", "stories" to "Stories", "downloads" to "Descargas", "saved" to "Saved Messages",
            "reconnect" to "Reconnect", "settings" to "Ajustes", "designs" to "Diseños",
            "as_messages" to "View as Messages", "as_chats" to "View as Chats", "search_tags" to "Search Saved Messages",
            "search" to "Buscar en el chat", "profile" to "Profile", "discussion" to "Debate vinculado", "tools" to "Telegram tools",
            "forum_view" to "Forum view", "invites" to "Invite links", "moderation" to "Moderation", "protect" to "Restrict saving content",
            "calendar" to "Media calendar", "identity" to "Send as", "shortcuts" to "Quick replies", "admin" to "Requests and recent actions",
            "stats" to "Statistics", "select_all" to "Select all", "deselect_all" to "Desmarcar todos", "unarchive" to "Desarchivar",
            "unmute" to "Activar sonido", "unread" to "Marcar como no leido", "unpin" to "Desfijar",
        )
    }
}

internal data class TGMenuEntry(val id: String, val label: String, val hidden: Boolean = false) {
    val required get() = id == "settings"
    val danger get() = id == "clear" || id == "delete" || id == "delete_everyone" || id == "report"
}

/** A saved list can refer to another design or a newer client. Keep these slots on edits, but never
 * construct an action from a preference. Only order the callbacks the current screen already supplied. */
internal class TGMenuOrder(csv: String) {
    private val slots = if (csv.isBlank()) emptyList() else csv.split(',').filter(token::matches).distinctBy { it.removePrefix("-") }
    private val position = slots.mapIndexed { index, key -> key.removePrefix("-") to index }.toMap()
    val customized get() = position.isNotEmpty()
    fun hidden(id: String) = id != "settings" && position[id]?.let { slots[it].startsWith('-') } == true

    fun draft(entries: List<TGMenuEntry>) = entries.map { it.copy(hidden = hidden(it.id)) }
        .sortedBy { position[it.id] ?: Int.MAX_VALUE }

    fun save(entries: List<TGMenuEntry>, reset: Boolean): String {
        val known = entries.map { it.id }.toSet()
        val pending = entries.map { (if (it.hidden && !it.required) "-" else "") + it.id }.iterator()
        return buildList<String> {
            for (key in slots) {
                if (key.removePrefix("-") !in known) add(key)
                else if (!reset && pending.hasNext()) add(pending.next())
            }
            if (!reset) addAll(pending.asSequence())
        }.joinToString(",")
    }

    fun <T> arrange(items: List<Pair<String, T>>): List<T> {
        if (position.isEmpty()) return items.map { it.second }
        return items.filterNot { hidden(it.first) }.sortedBy { position[it.first] ?: Int.MAX_VALUE }.map { it.second }
    }

    companion object {
        private val token = Regex("-?[a-z][a-z_0-9]{0,47}")
        val default by lazy { TGMenuOrder("") }
    }
}
