// 4.0 phase 3i: a message's formatting and links on Android, as app.js formatText and linkify (bold,
// italic, underline, strikethrough, spoiler, monospace, links and quotes; web and mail addresses,
// @usernames and #hashtags in its plain text), and the composer's formatting (applyFormat,
// refreshFormats, draftContents). What they hold, without Compose (TGRichTextViews.kt draws them);
// as native/ios/App/TGRichText.swift.
package org.tgas.nativeui

import org.json.JSONArray
import kotlin.math.abs

/** One piece of a text's formatting: UTF-16 [start, end), its style and its argument (a link's address). */
data class TGFormat(val start: Int, val end: Int, val style: String, val argument: String = "") {
    companion object {
        /** The core's `formats`: [[start, end, style, argument]], in UTF-16 as the web's strings. */
        fun list(value: Any?): List<TGFormat> {
            val rows = value as? JSONArray ?: return emptyList()
            return (0 until rows.length()).mapNotNull { index ->
                val row = rows.optJSONArray(index) ?: return@mapNotNull null
                val start = row.optInt(0, -1)
                val end = row.optInt(1, -1)
                val style = row.optString(2)
                if (start < 0 || end <= start || style.isEmpty()) null
                else TGFormat(start, end, style, if (row.isNull(3)) "" else row.optString(3))
            }
        }
    }
}

/** Where a tap on a text's link goes: a web or mail address, a @username's chat, or a #hashtag's search. */
data class TGTextLink(val kind: Kind, val target: String) {
    enum class Kind { WEB, MAIL, MENTION, HASHTAG }

    companion object {
        /** app.js LINK, with its \w spelled out: JavaScript's is ASCII. */
        private const val W = "A-Za-z0-9_"
        val PATTERN = Regex(
            "\\b(?:https?://|tg://resolve/?\\?|t\\.me/|telegram\\.me/|www\\.)[^\\s<>\"]+[^\\s<>\".,;:!?)\\]'»]" +
                "|\\b[$W.+-]+@[$W-]+(?:\\.[$W-]+)+" +
                "|(?<![$W@])@[A-Za-z][$W]{3,31}\\b" +
                "|(?<![$W#&])#[\\p{L}\\p{N}_]{1,64}",
            RegexOption.IGNORE_CASE,
        )
        private val MAIL = Regex("^[$W.+-]+@[$W-]+(?:\\.[$W-]+)+$", RegexOption.IGNORE_CASE)
        private val SCHEME = Regex("^[a-z][a-z0-9+.-]*:", RegexOption.IGNORE_CASE)

        /** Every alternative in PATTERN requires a mention, hashtag, dotted name or scheme. */
        fun mayContainLink(text: String): Boolean =
            '@' in text || '#' in text || "://" in text || ('.' in text &&
                (text.contains("www.", ignoreCase = true) || text.contains("t.me/", ignoreCase = true) ||
                    text.contains("telegram.me/", ignoreCase = true)))

        /** The links in [text] (app.js linkify) and where each one is (UTF-16). */
        fun find(text: String): List<Pair<IntRange, TGTextLink>> = PATTERN.findAll(text).mapNotNull { match ->
            val value = match.value
            val link = when {
                value.startsWith("@") -> TGTextLink(Kind.MENTION, value.substring(1))
                value.startsWith("#") -> TGTextLink(Kind.HASHTAG, value)
                MAIL.matches(value) -> TGTextLink(Kind.MAIL, "mailto:$value")
                else -> browserUrl(value)?.let { TGTextLink(Kind.WEB, it) }
            } ?: return@mapNotNull null
            match.range to link
        }.toList()

        /** app.js messageBrowserUrl: an http(s) address with a host and no user or password (https:// when it
         *  has no scheme), or null. */
        fun browserUrl(value: String): String? {
            if (value.isEmpty() || value.any { it.isWhitespace() || it.code < 0x20 || it.code == 0x7f }) return null
            val full = if (SCHEME.containsMatchIn(value)) value else "https://$value"
            val scheme = full.substringBefore(':').lowercase()
            // Only recognize Mini App candidates. The app's URI handler validates the full route.
            if (scheme == "tg") {
                if (!full.substringBefore('?').removeSuffix("/").equals("tg://resolve", true)) return null
                val keys = full.substringBefore('#').substringAfter('?', "").split('&').map { it.substringBefore('=') }
                return full.takeIf { "domain" in keys && ("appname" in keys || "startapp" in keys) }
            }
            if (scheme != "http" && scheme != "https") return null
            val rest = full.substring(scheme.length + 1)
            if (!rest.startsWith("//")) return null
            val authority = rest.substring(2).takeWhile { it !in "/?#" }
            if ('@' in authority) return null
            val host = if (authority.startsWith("[")) authority.substringBefore(']') + "]" else authority.substringBefore(':')
            return if (host.isEmpty() || host == "[]") null else full
        }
    }
}

/** A stretch of a text with one formatting (app.js formatText's parts); [link]: where a tap on it goes. */
data class TGTextRun(val start: Int, val end: Int, val styles: Set<String> = emptySet(), val link: TGTextLink? = null, val date: String? = null, val blockCode: Boolean = false) {
    val spoiler: Boolean get() = "spoiler" in styles
}

/** A paragraph of a message: its own text, or a quote (Telegram's quotes are blocks; a [collapsed] one opens
 *  with a tap). */
data class TGTextBlock(val start: Int, val end: Int, val runs: List<TGTextRun>, val quote: Boolean = false, val collapsed: Boolean = false) {
    /** Nothing to draw but the words: the plain text's own view will do. */
    val plain: Boolean get() = !quote && runs.all { it.styles.isEmpty() && it.link == null && it.date == null && !it.blockCode }
}

object TGRichText {
    /** The styles drawn over the words; quotes cut the text into blocks instead. */
    val INLINE = setOf("bold", "italic", "underline", "strike", "spoiler", "code")
    private val QUOTES = setOf("quote", "collapsed_quote")

    /** [text] cut into its paragraphs and runs. No [formats] with «Texto ASCII»; no links when [links] is off
     *  (Settings › Advanced features). */
    fun blocks(text: String, formats: List<TGFormat>, links: Boolean): List<TGTextBlock> {
        val length = text.length
        val spans = formats.map { it.copy(start = it.start.coerceIn(0, length), end = it.end.coerceIn(0, length)) }
            .filter { it.end > it.start }
        val found = if (links) TGTextLink.find(text) else emptyList()
        val blocks = mutableListOf<TGTextBlock>()
        var previousQuote = false
        fun add(from: Int, to: Int, quote: TGFormat?, nextQuote: Boolean) {
            var start = from
            var end = to
            // The line breaks around a quote belong to its block.
            if (quote == null && previousQuote && start < end && text[start] == '\n') start++
            if (nextQuote && start < end && text[end - 1] == '\n') end--
            if (quote != null && start < end && text[end - 1] == '\n') end--
            previousQuote = quote != null
            if (start >= end) return
            blocks += TGTextBlock(start, end, runs(text, start, end, spans, found, links), quote = quote != null,
                collapsed = quote?.style == "collapsed_quote")
        }
        var at = 0
        for (quote in spans.filter { it.style in QUOTES }.sortedBy { it.start }) {
            if (quote.start < at) continue
            add(at, quote.start, null, nextQuote = true)
            add(quote.start, quote.end, quote, nextQuote = false)
            at = quote.end
        }
        add(at, length, null, nextQuote = false)
        return blocks
    }

    private fun runs(text: String, start: Int, end: Int, spans: List<TGFormat>, found: List<Pair<IntRange, TGTextLink>>,
                     links: Boolean): List<TGTextRun> {
        val cuts = sortedSetOf(start, end)
        for (span in spans) if (span.style !in QUOTES) {
            if (span.start in start..end) cuts += span.start
            if (span.end in start..end) cuts += span.end
        }
        for ((range, _) in found) {
            if (spans.any { it.style in setOf("date", "pre") && it.start <= range.last && it.end > range.first }) continue
            if (range.first in start..end) cuts += range.first
            if (range.last + 1 in start..end) cuts += range.last + 1
        }
        val points = cuts.toList()
        return (0 until points.size - 1).map { index ->
            val a = points[index]
            val b = points[index + 1]
            val covering = spans.filter { it.start <= a && it.end >= b }
            val styles = covering.mapTo(mutableSetOf()) { it.style }.filterTo(mutableSetOf()) { it in INLINE }
            // A formatted link takes the words (its address may be gone: then they stay words).
            val formatted = covering.firstOrNull { it.style == "link" }
            val link = when {
                !links -> null
                formatted != null -> TGTextLink.browserUrl(formatted.argument)?.let { TGTextLink(TGTextLink.Kind.WEB, it) }
                else -> found.firstOrNull { (range, _) -> range.first <= a && range.last + 1 >= b }?.second
            }
            val date = covering.firstOrNull { it.style == "date" }?.argument
            val pre = covering.any { it.style == "pre" }
            TGTextRun(a, b, if (pre) styles + "code" else styles, link.takeUnless { pre || date != null }, date, pre)
        }
    }
}

/** Formatting being written (app.js state.formats): UTF-16 [start, end) and the words it covers, so it
 *  follows them as the rest of the text changes (refreshFormats). */
data class TGDraftFormat(val start: Int, val end: Int, val style: String, val argument: String = "", val text: String) {
    companion object {
        /** The composer's styles and their names (app.js FORMAT_BUTTONS), then «Clear formatting». */
        val STYLES = listOf("quote" to "Quote", "spoiler" to "Spoiler", "bold" to "Bold", "italic" to "Italic",
            "code" to "Mono", "link" to "Link", "date" to "Date", "strike" to "Strikethrough",
            "underline" to "Underline", "pre" to "Code", "collapsed_quote" to "Collapsed quote", "clear" to "Clear formatting")
        /** What a link's address may be (app.js applyFormat). */
        val ADDRESS = Regex("^(https?|tg)://\\S+$", RegexOption.IGNORE_CASE)

        /** [style] over [text]'s [start, end): it goes on, or comes off when that very span had it. */
        fun applied(list: List<TGDraftFormat>, text: String, start: Int, end: Int, style: String, argument: String = ""): List<TGDraftFormat> {
            if (start < 0 || end > text.length || start >= end) return list
            val same = list.indexOfFirst { it.start == start && it.end == end && it.style == style }
            if (same >= 0 && list[same].argument != argument) {
                return list.mapIndexed { i, span -> if (i == same) span.copy(argument = argument) else span }
            }
            return if (same >= 0) list.filterIndexed { index, _ -> index != same }
            else list + TGDraftFormat(start, end, style, argument, text.substring(start, end))
        }

        /** «Clear formatting»: all of it with nothing selected, else what touches [start, end). */
        fun cleared(list: List<TGDraftFormat>, start: Int, end: Int): List<TGDraftFormat> =
            if (start >= end) emptyList() else list.filter { it.end <= start || it.start >= end }

        /** After an edit: each span stays on its words, or moves to their nearest copy, or goes. */
        fun follow(list: List<TGDraftFormat>, text: String): List<TGDraftFormat> = list.mapNotNull { span ->
            if (span.text.isEmpty()) return@mapNotNull null
            if (span.end <= text.length && text.regionMatches(span.start, span.text, 0, span.text.length)) return@mapNotNull span
            var best = -1
            var at = text.indexOf(span.text)
            while (at >= 0) {
                if (best < 0 || abs(at - span.start) < abs(best - span.start)) best = at
                at = text.indexOf(span.text, at + 1)
            }
            if (best < 0) null else span.copy(start = best, end = best + span.text.length)
        }

        /** For the core (send, send_files, draft): [[start, end, style, argument]] in code points. */
        fun spans(list: List<TGDraftFormat>, text: String): JSONArray {
            val rows = JSONArray()
            for (span in list) {
                val start = span.start.coerceIn(0, text.length)
                val end = span.end.coerceIn(0, text.length)
                if (start >= end) continue
                rows.put(JSONArray(listOf(text.codePointCount(0, start), text.codePointCount(0, end), span.style, span.argument)))
            }
            return rows
        }

        /** A draft's `formats` (code points) over its [text]. */
        fun list(value: Any?, text: String): List<TGDraftFormat> {
            val rows = value as? JSONArray ?: return emptyList()
            val points = text.codePointCount(0, text.length)
            return (0 until rows.length()).mapNotNull { index ->
                val row = rows.optJSONArray(index) ?: return@mapNotNull null
                val first = row.optInt(0, -1)
                val last = row.optInt(1, -1)
                val style = row.optString(2)
                if (first < 0 || last <= first || last > points || style.isEmpty()) return@mapNotNull null
                val start = text.offsetByCodePoints(0, first)
                val end = text.offsetByCodePoints(0, last)
                TGDraftFormat(start, end, style, if (row.isNull(3)) "" else row.optString(3), text.substring(start, end))
            }
        }
    }
}

/** What the composer's words look like (its own field draws them so). */
fun List<TGDraftFormat>.formats(): List<TGFormat> = map { TGFormat(it.start, it.end, it.style, it.argument) }
