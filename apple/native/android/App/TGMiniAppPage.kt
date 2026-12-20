package org.tgas.nativeui

import android.os.SystemClock
import android.view.HapticFeedbackConstants
import android.webkit.WebView
import androidx.compose.ui.graphics.Color
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import org.json.JSONObject

/** All callbacks belong to one WebView and one server-side session. */
internal class TGMiniPage(
    val apps: TGMiniApps, val session: String, val url: String, origin: String, bridge: String,
    result: JSONObject, private var theme: TGTheme,
) {
    /** 5.1: where the app really is. A bot address that redirects at launch (to `www.`, to its own domain) lands
     *  on another origin, and the bridge, the listener and the page events must follow it there. */
    var origin = origin
        private set
    var bridge = bridge
        private set
    /** Until the first page finishes, a redirect is where the app lands, not a link to leave by. */
    var firstLoad = true
        private set
    var script: androidx.webkit.ScriptHandler? = null
    val title = result.optString("title").ifBlank { result.optString("bot") }
    val simple = result.optBoolean("simple")
    var sending by mutableStateOf(false)
    var loading by mutableStateOf(true)
    var expanded by mutableStateOf(result.optBoolean("fullsize") || result.optBoolean("fullscreen"))
    var fullscreen by mutableStateOf(result.optBoolean("fullscreen"))
        private set
    private var headerHeight = 0
    private var statusHeight = 0
    var back by mutableStateOf(false)
    var settings by mutableStateOf(false)
    val document = TGMiniDocument<androidx.webkit.JavaScriptReplyProxy>()
    var main by mutableStateOf<TGMiniButton?>(null)
    var secondary by mutableStateOf<TGMiniButton?>(null)
    var confirmClose by mutableStateOf(false)
    var nextLink by mutableStateOf<String?>(null)
    var popup by mutableStateOf<JSONObject?>(null)
    var header by mutableStateOf<Color?>(null)
    var background by mutableStateOf<Color?>(null)
    var bottom by mutableStateOf<Color?>(null)
    var view: WebView? = null
    private var needsConfirmation = false
    private var lastTouch = 0L
    private var lastHaptic = 0L
    private val foreground get() = view?.hasWindowFocus() == true

    fun touched() { lastTouch = SystemClock.elapsedRealtime() }

    fun pressed(name: String) {
        touched()
        emit(name)
    }

    fun pressAction(name: String, button: TGMiniButton) {
        val active = if (name == "main_button_pressed") main else secondary
        if (active !== button || !button.enabled || sending || !apps.active(this)) return
        val proxy = document.current ?: return
        touched()
        // A queued click must never reach the next document, even on the same origin.
        proxy.postMessage(name)
    }

    fun requestClose() {
        if (needsConfirmation) confirmClose = true else apps.close()
    }

    fun goBack() {
        if (back) pressed("back_button_pressed") else requestClose()
    }

    fun offerLink(raw: String, gesture: Boolean = false) {
        if (!foreground || !apps.active(this) || nextLink != null || popup != null || confirmClose) return
        if (!gesture && (lastTouch == 0L || SystemClock.elapsedRealtime() - lastTouch > 1_000L)) return
        if (raw.length <= 4096 && !raw.contains("tgWebAppData", ignoreCase = true) && TGMiniAppPolicy.origin(raw) != null) {
            lastTouch = 0L
            nextLink = raw
        }
    }

    fun dismissPopup(button: String?) {
        popup = null
        if (button != null) touched()
        emit("popup_closed", JSONObject().apply { if (button != null) put("button_id", button) })
    }

    private fun color(data: JSONObject): Color? {
        val hex = data.optString("color")
        if (hex.matches(Regex("#[0-9a-fA-F]{6}"))) return TGTheme.hex(hex)
        return when (data.optString("color_key")) {
            "bg_color" -> theme.background
            "secondary_bg_color" -> theme.panel
            else -> null
        }
    }

    private fun vibrate(data: JSONObject) {
        val now = SystemClock.elapsedRealtime()
        if (!theme.haptics || !foreground || now - lastHaptic < 80) return
        lastHaptic = now
        when (data.optString("notification_type")) {
            "success" -> apps.store.play(TGHaptic.SUCCESS)
            "error" -> apps.store.play(TGHaptic.ERROR)
            else -> view?.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
        }
    }

    fun updateTheme(value: TGTheme) {
        theme = value
        sendTheme()
    }

    fun emit(name: String, data: JSONObject = JSONObject()) {
        val web = view ?: return
        if (apps.active(this)) web.evaluateJavascript(TGMiniEvent.script(origin, name, data), null)
    }

    private fun sendTheme() = emit("theme_changed", JSONObject().put("theme_params", theme.miniColors()))

    fun viewport() {
        val web = view ?: return
        val density = web.resources.displayMetrics.density
        emit("viewport_changed", JSONObject().put("height", web.height / density).put("width", web.width / density)
            .put("is_expanded", expanded).put("is_state_stable", true))
    }

    // In fullscreen the WebView runs underneath the status bar and the floating host controls.
    // The other edges are consumed by the container (including the IME and the navigation bar).
    fun insets(status: Int, header: Int) {
        if (status == statusHeight && header == headerHeight) return
        statusHeight = status
        headerHeight = header
        sendInsets()
    }

    private fun sendInsets() {
        safeArea("safe_area_changed")
        safeArea("content_safe_area_changed")
    }

    private fun safeArea(event: String) {
        val top = if (!fullscreen) 0 else if (event == "safe_area_changed") statusHeight else headerHeight
        emit(event, JSONObject().put("top", top).put("bottom", 0).put("left", 0).put("right", 0))
    }

    fun fullscreen(enable: Boolean) {
        if (enable && fullscreen) {
            emit("fullscreen_failed", JSONObject().put("error", "ALREADY_FULLSCREEN"))
            return
        }
        if (enable) expanded = true
        fullscreen = enable
        sendFullscreen()
        sendInsets()
        viewport()
    }

    private fun sendFullscreen() =
        emit("fullscreen_changed", JSONObject().put("is_fullscreen", fullscreen).put("blur_enabled", false))

    /** Follow a redirect of the first load: same session and page, new origin. */
    fun land(destination: String) {
        if (destination == origin) return
        resetControls()
        // The core writes the origin as a JSON string (json.dumps leaves «/» as it is).
        bridge = bridge.replace("\"" + origin + "\"", "\"" + destination + "\"")
        origin = destination
    }

    fun reload() {
        val web = view ?: return
        if (!apps.active(this)) return
        resetControls()
        web.reload()
    }

    fun ready() {
        firstLoad = false
        loading = false
        sendTheme()
        viewport()
        if (fullscreen) sendFullscreen()
        sendInsets()
    }

    fun resetControls() {
        document.reset()
        loading = true
        back = false
        settings = false
        main = null
        secondary = null
        needsConfirmation = false
        confirmClose = false
        nextLink = null
        lastTouch = 0L
        popup = null
        header = null
        background = null
        bottom = null
    }

    fun receive(event: TGMiniEvent) {
        if (!apps.active(this) || sending) return
        val data = event.data
        when (event.name) {
            "web_app_ready" -> ready()
            "web_app_request_theme" -> sendTheme()
            "web_app_request_viewport" -> viewport()
            "web_app_request_safe_area" -> safeArea("safe_area_changed")
            "web_app_request_content_safe_area" -> safeArea("content_safe_area_changed")
            "web_app_expand" -> { expanded = true; viewport() }
            "web_app_request_fullscreen" -> fullscreen(true)
            "web_app_exit_fullscreen" -> fullscreen(false)
            "web_app_setup_main_button" -> main = TGMiniButton.from(data)
            "web_app_setup_secondary_button" -> secondary = TGMiniButton.from(data)
            "web_app_setup_back_button" -> back = data.optBoolean("is_visible")
            "web_app_setup_settings_button" -> settings = data.optBoolean("is_visible")
            "web_app_setup_closing_behavior" -> needsConfirmation = data.optBoolean("need_confirmation")
            "web_app_set_header_color" -> header = color(data)
            "web_app_set_background_color" -> background = color(data)
            "web_app_set_bottom_bar_color" -> bottom = color(data)
            "web_app_open_popup" -> {
                val message = data.opt("message") as? String ?: return
                val buttons = data.optJSONArray("buttons") ?: return
                if (foreground && !confirmClose && popup == null && nextLink == null &&
                    message.length in 1..256 && buttons.length() in 1..3 &&
                    (0 until buttons.length()).all { buttons.optJSONObject(it) != null }) popup = data
            }
            "web_app_trigger_haptic_feedback" -> vibrate(data)
            "web_app_close" -> apps.close()
            "web_app_open_link" -> offerLink(data.optString("url"))
            "web_app_open_tg_link" -> {
                val path = data.optString("path_full")
                if (path.startsWith('/') && !path.startsWith("//")) offerLink("https://t.me$path")
            }
            "web_app_data_send" -> if (foreground) (data.opt("data") as? String)?.let { apps.send(this, it) }
            // Mini apps never inherit the host's Android permissions.
            "web_app_request_phone" -> emit("phone_requested", JSONObject().put("status", "cancelled"))
            "web_app_request_write_access" -> emit("write_access_requested", JSONObject().put("status", "cancelled"))
            "web_app_request_location" -> emit("location_requested", JSONObject().put("available", false))
            "web_app_open_invoice" -> emit("invoice_closed", JSONObject()
                .put("slug", data.optString("slug")).put("status", "cancelled"))
            "web_app_read_text_from_clipboard" -> emit("clipboard_text_received", JSONObject()
                .put("req_id", data.optString("req_id")).put("data", JSONObject.NULL))
        }
    }
}
