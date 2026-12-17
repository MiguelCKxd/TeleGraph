// Android-independent validation for links from chats and other apps, and for WebView requests.
package org.tgas.nativeui

import java.net.URI
import java.net.URLDecoder

internal data class TGMiniLink(val bot: String, val url: String)

internal object TGMiniAppPolicy {
    private val hosts = setOf("t.me", "telegram.me", "www.t.me", "www.telegram.me")
    private val reserved = setOf(
        "addlist", "addtheme", "share", "c", "s", "iv", "bg", "login", "proxy", "socks", "addstickers",
        "addemoji", "joinchat", "giftcode", "boost", "contact", "invoice", "setlanguage", "confirmphone",
        "m", "nft", "a", "k", "msg", "msg_url", "gift", "premium_offer", "settings",
    )
    private val name = Regex("[a-zA-Z][a-zA-Z0-9_]{0,31}")
    private val token = Regex("[a-zA-Z0-9_-]{0,512}")
    private val label = Regex("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
    private val local = setOf("localhost", "local", "lan", "internal", "home", "home.arpa", "localdomain")

    private fun parse(raw: String): URI? {
        if (raw.isEmpty() || raw.length > 65536 || raw.any { it <= ' ' || it == '\\' || it == '\u007f' }) return null
        return runCatching { URI(raw) }.getOrNull()?.takeIf {
            !it.isOpaque && it.rawUserInfo == null && !it.host.isNullOrEmpty()
        }
    }

    /** Normalize only Mini App routes. Do not treat ordinary messages, shared folders or profiles as apps. */
    fun link(raw: String): TGMiniLink? {
        if (raw.length > 4096) return null
        val uri = parse(raw) ?: return null
        if (!uri.host.equals(uri.rawAuthority, true)) return null
        val query = mutableMapOf<String, String>()
        val pairs = uri.rawQuery.orEmpty().split('&')
        if (pairs.size > 40) return null
        for (pair in pairs) {
            val key = runCatching { URLDecoder.decode(pair.substringBefore('='), "UTF-8") }.getOrNull() ?: return null
            if (key !in listOf("domain", "appname", "startapp", "mode")) continue
            val value = runCatching { URLDecoder.decode(pair.substringAfter('=', ""), "UTF-8") }.getOrNull() ?: return null
            if (query.put(key, value) != null) return null
        }
        val bot: String
        val app: String?
        when (uri.scheme?.lowercase()) {
            "http", "https" -> {
                if (uri.host.lowercase() !in hosts) return null
                val path = uri.rawPath.removePrefix("/").removeSuffix("/").split('/')
                if (path.size !in 1..2) return null
                bot = path.first()
                app = path.getOrNull(1)
            }
            "tg" -> {
                if (!uri.host.equals("resolve", true) || uri.rawPath.removeSuffix("/").isNotEmpty()) return null
                bot = query["domain"] ?: return null
                app = query["appname"]
            }
            else -> return null
        }
        if (!name.matches(bot) || bot.lowercase() in reserved || (app != null && !name.matches(app))) return null
        val start = query["startapp"]
        if (start == null && app == null || start != null && !token.matches(start)) return null
        val args = mutableListOf<String>()
        if (start != null) args += "startapp=$start"
        when (val mode = query["mode"]) {
            null, "" -> Unit
            "compact", "fullscreen" -> args += "mode=$mode"
            else -> return null
        }
        return TGMiniLink(bot, "https://t.me/$bot" + app?.let { "/$it" }.orEmpty() +
            if (args.isEmpty()) "" else args.joinToString("&", prefix = "?"))
    }

    /** Canonical origin for the bridge. No IP literals (including Chrome's short/hex forms), local
     * names, userinfo, or non-HTTPS requests. Subresources may use other public HTTPS origins. */
    fun origin(raw: String): String? {
        // 5.0.1: only the scheme and authority decide the origin. The whole address went through java.net.URI,
        // which refuses what browsers accept in a path or query («|», «[ ]», «{ }», «^»: Google Fonts' family=A|B,
        // APIs' filter[x]=): those requests got a 403 and the app broke.
        if (raw.length > 65536) return null
        val start = raw.indexOf("://")
        if (start <= 0) return null
        val end = raw.indexOfAny(charArrayOf('/', '?', '#'), start + 3).let { if (it < 0) raw.length else it }
        val uri = parse(raw.substring(0, end)) ?: return null
        if (!uri.scheme.equals("https", true)) return null
        val host = uri.host.lowercase()
        if (host.length > 253 || '.' !in host || local.any { host == it || host.endsWith(".$it") }) return null
        if (host.split('.').any { !label.matches(it) }) return null
        val last = host.substringAfterLast('.')
        if (last.length < 2 || last.first() !in 'a'..'z') return null
        val port = when (uri.port) {
            -1, 443 -> ""
            in 1..65535 -> ":" + uri.port
            else -> return null
        }
        if (!uri.rawAuthority.equals(host + (if (uri.port == 443) ":443" else port), true)) return null
        return "https://$host$port"
    }
}
