// One account-bound launch at a time, kept alive while its WebView is visible.
package org.tgas.nativeui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import org.json.JSONObject

internal val LocalTGMiniApps = staticCompositionLocalOf<TGMiniApps?> { null }

internal class TGMiniRequest(
    val title: String, val peer: Long? = null, val link: String? = null, val message: Long? = null, val key: TGBotKey? = null,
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

    private fun current(): Boolean {
        val state = store.state.value
        return !disposed && state.stage == TGStage.READY && !state.locked && account != null &&
            state.account == account && state.revision == revision
    }

    fun active(item: TGMiniPage) = page === item && current() && store.miniAppClosed.value != item.session

    suspend fun menu(chat: TGChat): TGMiniMenu? {
        if (chat.kind != "bot" || !current()) return null
        val info = runCatching { api?.miniAppMenu(peer = chat.id, account = account) as? JSONObject }.getOrNull()
            ?: return null
        if (!current() || !info.has("bot")) return null
        return TGMiniMenu(info.optString("text"), info.optString("bot").ifBlank { chat.name })
    }

    fun ask(item: TGMiniRequest) {
        if (request == null && current()) request = item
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
            val result = runCatching {
                client.miniAppOpen(account = account, platform = "android", theme = theme.miniColors(),
                    peer = item.peer ?: Unset, link = item.link ?: Unset, id = item.message ?: Unset,
                    row = item.key?.row ?: Unset, column = item.key?.column ?: Unset,
                    signature = item.key?.signature ?: Unset) as? JSONObject
            }.getOrNull()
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
        if (response == null) fail() else if (!response.optBoolean("active")) close()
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
        if (current()) store.showToast(store.t("Mini app unavailable."))
        close()
    }

    fun close() {
        val previous = page
        page = null
        opening = false
        request = null
        previous?.let { end(it.session) }
    }

    fun dispose() {
        disposed = true
        close()
    }
}

internal data class TGMiniMenu(val text: String, val bot: String)
