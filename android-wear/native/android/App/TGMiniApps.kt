// One account-bound launch at a time, kept alive while its WebView is visible.
package org.tgas.nativeui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import kotlinx.coroutines.delay
import org.json.JSONObject

internal val LocalTGMiniApps = staticCompositionLocalOf<TGMiniApps?> { null }

internal class TGMiniRequest(
    val title: String, val peer: Long? = null, val link: String? = null, val message: Long? = null, val key: TGBotKey? = null,
    val main: Boolean = false,
)

internal fun TGTheme.miniColors(): JSONObject {
    fun Color.hex() = "#" + (toArgb() and 0xffffff).toString(16).padStart(6, '0')
    return JSONObject().put("bg_color", background.hex()).put("text_color", text.hex())
        .put("hint_color", muted.hex()).put("link_color", controlStrong.hex())
        .put("button_color", controlStrong.hex()).put("button_text_color", background.hex())
        .put("secondary_bg_color", panel.hex()).put("header_bg_color", bar.hex())
        .put("accent_text_color", controlStrong.hex()).put("section_bg_color", background.hex())
        .put("section_header_text_color", strong.hex()).put("subtitle_text_color", secondary.hex())
        .put("destructive_text_color", danger.hex()).put("section_separator_color", separator.hex())
        .put("bottom_bar_bg_color", bar.hex())
}

internal class TGMiniApps(val store: TGStore, val account: String?, private val revision: Int) {
    private val api = account?.let { store.client.forAccount(it).api }
    private var disposed = false
    var request by mutableStateOf<TGMiniRequest?>(null)
        private set
    var opening by mutableStateOf(false)
        private set
    var page by mutableStateOf<TGMiniPage?>(null)
        private set
    /** 5.1: the launch failed. The request stays, so «Retry» starts it again instead of a toast and nothing. */
    var failed by mutableStateOf(false)
        private set
    /** 5.1: the last answer per chat, shown at once on the next visit instead of appearing late every time. */
    private val menus = mutableMapOf<Long, TGMiniMenu?>()

    fun knownMenu(chat: Long): TGMiniMenu? = menus[chat]

    /** Whether Telegram answered for [chat] (with or without an app), not only a lost request. */
    fun knowsMenu(chat: Long): Boolean = menus.containsKey(chat)

    private fun current(): Boolean {
        val state = store.state.value
        return !disposed && state.stage == TGStage.READY && !state.locked && account != null &&
            state.account == account && state.revision == revision
    }

    fun active(item: TGMiniPage) = page === item && current() && store.miniAppClosed.value != item.session

    suspend fun menu(chat: TGChat): TGMiniMenu? {
        if (chat.kind != "bot" || !current()) return null
        val info = runCatching { api?.miniAppMenu(peer = chat.id, account = account) as? JSONObject }.getOrNull()
            ?: return menus[chat.id]
        if (!current()) return null
        val menu = if (info.has("bot")) TGMiniMenu(info.optString("text"), info.optString("bot").ifBlank { chat.name }) else null
        menus[chat.id] = menu
        return menu
    }

    fun ask(item: TGMiniRequest) {
        if (request == null && current()) {
            failed = false
            request = item
        }
    }

    fun retry(theme: TGTheme) {
        if (request == null || !failed) return
        failed = false
        confirm(theme)
    }

    fun openLink(raw: String, peer: Long? = null): Boolean {
        val link = TGMiniAppPolicy.link(raw) ?: return false
        ask(TGMiniRequest("@${link.bot}", peer = peer, link = link.url))
        return true
    }

    /** The user must confirm before fetching launch credentials or contacting the web host. */
    fun confirm(theme: TGTheme) {
        val item = request ?: return
        val client = api ?: return
        if (!current() || opening || page != null || account == null) return
        if (!tgMiniWebSupported()) {
            store.showToast(store.t("Update Android System WebView to open mini apps."))
            close()
            return
        }
        opening = true
        // Outlive dismissal long enough to close any session created in the meantime.
        store.launch {
            suspend fun launch() = runCatching {
                client.miniAppOpen(account = account, platform = "android", theme = theme.miniColors(),
                    peer = item.peer ?: Unset, link = item.link ?: Unset, id = item.message ?: Unset,
                    row = item.key?.row ?: Unset, column = item.key?.column ?: Unset,
                    signature = item.key?.signature ?: Unset, main = if (item.main) true else Unset) as? JSONObject
            }.getOrNull()
            var result = launch()
            // 5.1: one quiet second try. A dropped connection used to need closing and opening the app again.
            if (result == null && request === item && current()) {
                delay(800L)
                if (request === item && current()) result = launch()
            }
            val session = (result?.opt("session") as? String)?.takeIf { it.isNotBlank() }
            val url = result?.opt("url") as? String
            val bridge = result?.opt("bridge") as? String
            val origin = url?.let(TGMiniAppPolicy::origin)
            val requested = request === item && current()
            if (!requested || result == null || session == null || origin == null || bridge.isNullOrBlank()) {
                if (session != null) end(session)
                if (requested) fail()
                return@launch
            }
            opening = false
            if (session == store.miniAppClosed.value) close()
            else page = TGMiniPage(this, session, url, origin, bridge, result, theme)
        }
    }

    suspend fun prolong(item: TGMiniPage) {
        // A keyboard response consumes the session before its send RPC finishes.
        if (!active(item) || item.sending) return
        val response = runCatching {
            api?.miniAppSession(account = account, session = item.session, action = "prolong") as? JSONObject
        }.getOrNull()
        if (!active(item) || item.sending) return
        // 5.1: a lost answer (a moment without connection) no longer ends a working app: the next one decides.
        if (response != null && !response.optBoolean("active")) close()
    }

    fun send(item: TGMiniPage, data: String) {
        if (!active(item) || !item.simple || item.sending || data.toByteArray().size !in 1..4096) return
        item.sending = true
        store.launch {
            val response = runCatching {
                api?.miniAppSession(account = account, session = item.session, action = "send", data = data) as? JSONObject
            }.getOrNull()
            if (!active(item)) return@launch
            if (response == null) fail() else close()
        }
    }

    private fun end(session: String) {
        store.launch { runCatching { api?.miniAppSession(account = account, session = session, action = "close") } }
    }

    fun fail() {
        if (!current() || request == null) { close(); return }
        val previous = page
        previous?.resetControls()
        page = null
        opening = false
        failed = true
        previous?.let { end(it.session) }
    }

    fun close() {
        val previous = page
        previous?.resetControls()
        page = null
        opening = false
        failed = false
        request = null
        previous?.let { end(it.session) }
    }

    fun dispose() {
        disposed = true
        close()
    }
}

internal data class TGMiniMenu(val text: String, val bot: String)
