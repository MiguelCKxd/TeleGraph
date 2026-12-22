// 4.3: Telegram's writing tones, including custom emoji and rich drafts. Only the explicit send button submits.
package org.tgas.nativeui

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.ArrowDropDown
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.util.Locale
import org.json.JSONObject

/** The chip's key is opaque. Telegram document IDs must never pass through floating point. */
internal data class TGAITone(
    val key: String, val title: String, val emoji: String, val creator: Boolean, val saved: Boolean,
    val link: String, val author: String, val prompt: String, val displayAuthor: Boolean,
) {
    companion object {
        fun read(tone: JSONObject): TGAITone {
            fun string(name: String) = if (tone.isNull(name)) "" else tone.optString(name)
            val key = tone.getString("key")
            val title = tone.getString("title")
            require(key.isNotBlank() && title.isNotBlank())
            return TGAITone(key, title, string("emoji_id"), tone.optBoolean("creator"), tone.optBoolean("saved"),
                string("link").ifBlank { string("slug").takeIf { it.isNotBlank() }?.let { "https://t.me/addstyle/$it" }.orEmpty() },
                string("author"), string("prompt"), tone.optBoolean("display_author"))
        }
    }
}

internal data class TGAIOptions(
    val tone: TGAITone? = null, val prompt: String? = null, val proofread: Boolean = false,
    val emojify: Boolean = false, val language: String = "",
) {
    fun ready(limit: Int): Boolean = when {
        prompt != null -> tone == null && prompt.validText(limit)
        else -> tone != null || proofread || emojify || language.isNotEmpty()
    }
}

private fun String.validText(limit: Int) = isNotBlank() && codePointCount(0, length) <= limit

private data class ToneForm(
    val title: String = "", val emoji: String = "", val prompt: String = "", val displayAuthor: Boolean = false,
) {
    fun values() = JSONObject().put("title", title.trim()).put("emoji_id", emoji).put("prompt", prompt.trim())
        .put("display_author", displayAuthor)
}

/** The draft API uses code points. Convert once, before either preview or apply. */
private data class WriterDraft(
    val text: String, val emoji: List<TGDraftEmoji>, val formats: List<TGDraftFormat>, val diff: JSONObject? = null,
) {
    companion object {
        fun read(value: JSONObject): WriterDraft {
            val text = value.getString("text")
            require(text.isNotBlank())
            val emoji = TGDraftEmoji.list(value.getJSONArray("custom"), text)
            val formats = TGDraftFormat.list(value.getJSONArray("draft_formats"), text)
            require(emoji.size == value.getJSONArray("custom").length() && emoji.all { text.startsWith(it.alt, it.at) })
            require(formats.size == value.getJSONArray("draft_formats").length())
            return WriterDraft(text, emoji, formats, value.optJSONObject("diff"))
        }
    }
}

private enum class WriterTab(val title: String) { TRANSLATE("Translate"), STYLE("Style"), PROOFREAD("Proofread") }

/** Style and translation have independent tones. Only Emojify is shared, and proofreading is always solo. */
private data class WriterMode(
    val tab: WriterTab, val language: String, val emojify: Boolean = false,
    val style: TGAITone? = null, val translation: TGAITone? = null,
    val usingPrompt: Boolean = false, val instruction: String = "",
) {
    val options: TGAIOptions get() = when (tab) {
        WriterTab.TRANSLATE -> TGAIOptions(translation, language = language, emojify = emojify)
        WriterTab.STYLE -> TGAIOptions(style.takeUnless { usingPrompt }, instruction.takeIf { usingPrompt }, emojify = emojify)
        WriterTab.PROOFREAD -> TGAIOptions(proofread = true)
    }

    fun select(tone: TGAITone?): WriterMode = when (tab) {
        WriterTab.TRANSLATE -> copy(translation = tone)
        else -> copy(tab = WriterTab.STYLE, style = tone, usingPrompt = false)
    }

    companion object {
        fun from(options: TGAIOptions, language: String): WriterMode = when {
            options.proofread -> WriterMode(WriterTab.PROOFREAD, language)
            options.language.isNotBlank() -> WriterMode(WriterTab.TRANSLATE, options.language, options.emojify, translation = options.tone)
            else -> WriterMode(WriterTab.STYLE, language, options.emojify, style = options.tone,
                usingPrompt = options.prompt != null, instruction = options.prompt.orEmpty())
        }
    }
}

/** A missing tone in the catalogue must not make it impossible to turn off a remote setting. */
private data class WriterChatStyle(
    val enabled: Boolean = false, val tone: String = "", val language: String = "",
    val proofread: Boolean = false, val emojify: Boolean = false,
) {
    fun values(peer: Long): JSONObject = JSONObject().put("peer", peer).put("enabled", enabled).also {
        if (enabled) it.put("tone", tone).put("language", language).put("proofread", proofread).put("emojify", emojify)
    }

    fun matches(item: TGAITone) = item.key == tone || (tone.startsWith("slug:") &&
        item.link.isNotEmpty() && item.link.substringAfterLast('/').equals(tone.removePrefix("slug:"), true))

    fun restore(tones: List<TGAITone>): TGAIOptions? {
        if (!enabled) return null
        val selected = if (tone.isEmpty()) null else tones.firstOrNull(::matches) ?: return null
        return TGAIOptions(tone = selected, language = language, proofread = proofread, emojify = emojify)
    }

    companion object {
        fun read(data: JSONObject): WriterChatStyle = if (!data.getBoolean("enabled")) WriterChatStyle() else
            WriterChatStyle(true, data.optString("tone"), data.optString("language"), data.optBoolean("proofread"), data.optBoolean("emojify"))

        fun from(options: TGAIOptions): WriterChatStyle? = when {
            options.prompt != null -> null
            options.tone?.let { !it.saved && !it.key.startsWith("default:") } == true -> null
            options.proofread -> WriterChatStyle(enabled = true, proofread = true)
            options.tone == null && options.language.isBlank() && !options.emojify -> null
            else -> WriterChatStyle(true, options.tone?.key.orEmpty(), options.language, emojify = options.emojify)
        }
    }
}

private enum class WriterPage { STYLES, LANGUAGE, EXAMPLE, FORM, LINK, DELETE }

/** Captured once. A different caption, reply or destination requires fresh confirmation in the composer. */
private class WriterTarget(current: TGConversationState) {
    private val peer = current.peer
    private val thread = current.threadRoot
    private val reply = current.replyTo
    private val files = current.attachments.toList()
    private val captions = current.photoCaptions.toMap()
    private val quality = current.photoQuality

    fun matches(state: TGConversationState) = state.peer == peer && state.threadRoot == thread &&
        state.replyTo == reply && state.attachments == files && state.photoCaptions == captions && state.photoQuality == quality
}

/** A short-lived session owned by one open sheet. Read preferences separately from generation. */
private class WriterSession(
    val store: TGStore, val chat: TGChat, val input: TGComposeInput,
    private val scope: CoroutineScope, initial: TGAIOptions, val close: () -> Unit,
) {
    private val api = store.client.forAccount(input.owner).api
    private val target = WriterTarget(store.conversation.state.value)
    var page by mutableStateOf(WriterPage.STYLES)
    var busy by mutableStateOf(false)
    var error by mutableStateOf<String?>(null)
    var loading by mutableStateOf(false)
    var loadError by mutableStateOf<String?>(null)
    private var catalog: Job? = null
    var tones by mutableStateOf(emptyList<TGAITone>())
    var titleMax by mutableIntStateOf(Int.MAX_VALUE)
    var promptMax by mutableIntStateOf(Int.MAX_VALUE)
    var examples by mutableIntStateOf(1)
    private val defaultTarget = store.conversation.translationTarget
        ?: if (store.conversation.interfaceLanguage == "en") "es" else "en"
    var mode by mutableStateOf(WriterMode.from(initial, defaultTarget))
        private set
    val options: TGAIOptions get() = mode.options
    var chatStyle by mutableStateOf<WriterChatStyle?>(null)
    var savingStyle by mutableStateOf(false)
    var styleError by mutableStateOf<String?>(null)
    private var interacted = initial != TGAIOptions()
    val interactive get() = !busy && !(savingStyle && chatStyle != null)
    var form by mutableStateOf(ToneForm())
    var editing by mutableStateOf<TGAITone?>(null)
    var choosingEmoji by mutableStateOf(false)
    var slug by mutableStateOf("")
    var result by mutableStateOf<WriterDraft?>(null)
    var example by mutableStateOf<Pair<WriterDraft, WriterDraft>?>(null)
    private var number = 0

    fun back() {
        error = null
        if (page == WriterPage.STYLES || busy) close() else page = WriterPage.STYLES
    }

    private fun message(exception: Exception): String {
        if (exception is CancellationException) throw exception
        return (exception as? TGClientError.Core)?.message ?: store.t("No disponible")
    }

    // Reading the catalog must not block proofreading, translation or a retry.
    fun refresh() {
        catalog?.cancel()
        loading = true
        loadError = null
        catalog = scope.launch {
            try {
                if (!store.conversation.composeCurrent(input)) return@launch
                val data = api.aiTones(input.owner) as JSONObject
                if (!store.conversation.composeCurrent(input)) return@launch
                val rows = data.getJSONArray("tones")
                tones = List(rows.length()) { TGAITone.read(rows.getJSONObject(it)) }.distinctBy { it.key }
                titleMax = data.optInt("title_max", Int.MAX_VALUE).coerceAtLeast(1)
                promptMax = data.optInt("prompt_max", Int.MAX_VALUE).coerceAtLeast(1)
                examples = data.optInt("examples", 1).coerceAtLeast(1)
                restoreStyle()
                loading = false
            } catch (e: CancellationException) {
                // 5.1: a catalog replaced by a newer read showed «No disponible» over the one still loading.
                throw e
            } catch (e: Exception) {
                loadError = message(e)
                loading = false
            }
        }
    }

    // These reads are independent. Never overwrite an explicit quick action or a selection made while loading.
    fun readStyle() = syncStyle(null)

    private fun restoreStyle() {
        if (interacted) return
        val restored = chatStyle?.restore(tones) ?: return
        mode = WriterMode.from(restored, defaultTarget)
        interacted = true
    }

    fun toggleStyle(on: Boolean) {
        if (chatStyle == null || busy || savingStyle) return
        val setting = if (on) WriterChatStyle.from(options) ?: return else WriterChatStyle()
        interacted = true
        syncStyle(setting)
    }

    private fun syncStyle(setting: WriterChatStyle?) {
        if (savingStyle) return
        savingStyle = true
        styleError = null
        scope.launch {
            try {
                if (store.conversation.composeInput(chat) != input) return@launch stale()
                val action = if (setting == null) "chat_style" else "set_chat_style"
                val values = setting?.values(chat.id) ?: JSONObject().put("peer", chat.id)
                val response = api.aiTone(input.owner, action, "", values) as JSONObject
                if (store.conversation.composeInput(chat) != input) return@launch stale()
                chatStyle = WriterChatStyle.read(response)
                if (setting == null) restoreStyle()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                styleError = message(e)
            } finally {
                savingStyle = false
            }
        }
    }

    /** Asking is a draft navigation step. Do not generate or update an always-on style until a language is picked. */
    fun selectTab(tab: WriterTab) {
        if (!interactive) return
        if (tab != WriterTab.TRANSLATE) {
            change(mode.copy(tab = tab))
            return
        }
        val target = store.conversation.translationTarget
        if (target == null) {
            interacted = true
            page = WriterPage.LANGUAGE
        } else change(mode.copy(tab = tab, language = target))
    }

    /** Invalidate any result before changing controls. Typing a prompt is never a request. */
    fun change(next: WriterMode, generate: Boolean = true) {
        if (next == mode || !interactive) return
        interacted = true
        cancelPreview()
        mode = next
        result = null
        error = null
        followStyle()
        if (generate && options.prompt == null) preview()
    }

    private fun followStyle() {
        val saved = chatStyle ?: return
        val current = WriterChatStyle.from(options) ?: return
        if (saved.enabled && current != saved && !savingStyle) syncStyle(current)
    }

    // A slow preview must never overwrite a later choice or block the language picker.
    private var generation: Job? = null
    var generating by mutableStateOf(false)
        private set

    private fun cancelPreview() {
        generation?.cancel()
        generation = null
        generating = false
    }

    private fun request(operation: suspend () -> JSONObject, preview: Boolean = false, show: (JSONObject) -> Unit) {
        if (busy) return
        cancelPreview()
        if (preview) generating = true else busy = true
        error = null
        val job = scope.launch {
            try {
                if (store.conversation.composeInput(chat) != input) return@launch stale()
                val response = operation()
                ensureActive()
                if (store.conversation.composeInput(chat) != input) return@launch stale()
                show(response)
            } catch (e: Exception) {
                ensureActive()
                error = message(e)
            } finally {
                if (!preview) busy = false else if (isActive) generating = false
            }
        }
        if (preview) generation = job
    }

    private fun stale() {
        if (store.conversation.composeCurrent(input)) store.showToast(store.t("Draft changed. The result was not applied."))
        close()
    }

    fun preview() {
        val choice = options
        if (busy || generating || !choice.ready(promptMax)) return
        interacted = true
        request({
            api.aiWrite(account = input.owner, text = input.text, tone = choice.tone?.key.orEmpty(),
                proofread = choice.proofread, emojify = choice.emojify, language = choice.language,
                formats = TGDraftFormat.spans(input.formats, input.text), custom = TGDraftEmoji.spans(input.emoji, input.text),
                prompt = choice.prompt.orEmpty().trim()) as JSONObject
        }, preview = true) {
            result = WriterDraft.read(it)
        }
    }

    private var accepted = false

    fun canSend(current: TGConversationState) = target.matches(current) && current.canWrite && current.canSubmit &&
        !current.preview && current.scheduledEditing == null && current.editing == null && input.editing == null

    /** Only the explicit plane button opts into sending. A discarded preview never marks the draft as applied. */
    fun apply(value: WriterDraft, sendNow: Boolean = false) {
        if (busy || generating || savingStyle || accepted || result !== value) return
        val current = store.conversation.state.value
        if (!target.matches(current)) return stale()
        if (sendNow && !canSend(current)) return
        fun accept() {
            val latest = store.conversation.state.value
            if (!target.matches(latest) || (sendNow && !canSend(latest))) return stale()
            if (!store.conversation.applyAIWriter(chat, input, value.text, value.emoji, value.formats)) return stale()
            accepted = true
            close()
            if (sendNow) store.launch {
                // Outlive the sheet but never submit the next draft, a new attachment or a different chat.
                val expected = input.copy(text = value.text, emoji = value.emoji, formats = value.formats)
                if (store.conversation.composeInput(chat) == expected && canSend(store.conversation.state.value)) {
                    store.conversation.submit()
                }
            }
        }
        // A failed or outdated style read is not authoritative. Let the core decide for every accepted
        // text message. Captions go through sendFiles, which never rewrites them.
        if (current.attachments.isNotEmpty()) return accept()
        request({
            api.aiTone(input.owner, "applied", "", JSONObject().put("peer", chat.id).put("text", value.text)) as JSONObject
        }) {
            check(it.optBoolean("ok"))
            accept()
        }
    }

    fun select(tone: TGAITone?) {
        interacted = true
        mode = mode.select(tone)
        followStyle()
        error = null
        result = null
        page = WriterPage.STYLES
    }

    fun openForm(tone: TGAITone?) {
        editing = tone
        form = tone?.let { ToneForm(it.title, it.emoji, it.prompt, it.displayAuthor) } ?: ToneForm()
        page = WriterPage.FORM
    }

    fun saveForm() {
        val action = if (editing == null) "create" else "update"
        val values = form.values()
        request({ api.aiTone(input.owner, action, editing?.key.orEmpty(), values) as JSONObject }) {
            select(TGAITone.read(it.getJSONObject("tone")))
            refresh()
        }
    }

    fun resolve() {
        val address = slug.trim()
        request({ api.aiTone(input.owner, "resolve", address) as JSONObject }) {
            select(TGAITone.read(it.getJSONObject("tone")))
        }
    }

    fun manage(action: String) {
        val tone = options.tone ?: return
        if ((action == "delete" && !tone.creator) || tone.key.startsWith("default:")) return
        request({ api.aiTone(input.owner, action, tone.key) as JSONObject }) {
            check(it.optBoolean("ok") || it.has("tone"))
            val replacement = if (action == "save") tone.copy(saved = true) else null
            mode = mode.copy(
                style = if (mode.style?.key == tone.key) replacement else mode.style,
                translation = if (mode.translation?.key == tone.key) replacement else mode.translation)
            select(replacement)
            tones = tones.filterNot { item -> item.key == tone.key }
            refresh()
        }
    }

    fun showExample(next: Boolean) {
        val tone = options.tone ?: return
        val index = if (next) (number + 1) % examples else 0
        request({ api.aiTone(input.owner, "example", tone.key, JSONObject().put("num", index)) as JSONObject }) {
            example = WriterDraft.read(it.getJSONObject("before")) to WriterDraft.read(it.getJSONObject("after"))
            number = index
            page = WriterPage.EXAMPLE
        }
    }
}

/** Count the field's actual wrapped lines and keep the original emoji layout callback and decoration. */
internal class TGAIWriterAccess {
    private var multiline by mutableStateOf(false)

    fun observe(art: TGComposerArt) = TGComposerArt(art.transformation, art.lines, { layout ->
        art.layout(layout)
        multiline = layout.lineCount > 3
    }, art.content)

    @Composable
    fun Button(store: TGStore, chat: TGChat, text: String, modern: Boolean) {
        if (chat.kind == "secret") return
        var opened by remember { mutableStateOf<TGComposeInput?>(null) }
        if (multiline && text.isNotBlank()) {
            val label = store.t("Telegram AI")
            val open: () -> Unit = { opened = store.conversation.composeInput(chat) }
            if (!modern) TGSymbolButton("✦", label, open)
            else IconButton(open, Modifier.size(46.dp)) {
                val theme = LocalTGTheme.current
                Text("Ai", style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush),
                    modifier = Modifier.clearAndSetSemantics { contentDescription = label })
            }
        }
        opened?.let { TGAIWriterSheet(store, chat, modern, it, TGAIOptions()) { opened = null } }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGAIWriterSheet(
    store: TGStore, chat: TGChat, modern: Boolean, input: TGComposeInput, initial: TGAIOptions, close: () -> Unit,
) {
    val shell by store.state.collectAsState()
    val current by store.conversation.state.collectAsState()
    val valid = shell.revision == input.revision && !shell.locked && store.conversation.composeCurrent(input) &&
        chat.kind != "secret" && current.peer == chat.id && !current.savingEdit && input.text.isNotBlank()
    if (!valid || current.composerText != input.text || current.composerEmoji != input.emoji || current.composerFormats != input.formats) {
        LaunchedEffect(Unit) {
            if (valid) store.showToast(store.t("Draft changed. The result was not applied."))
            close()
        }
        return
    }

    val scope = rememberCoroutineScope()
    val session = remember(input) { WriterSession(store, chat, input, scope, initial, close) }
    LaunchedEffect(session) {
        session.refresh()
        session.readStyle()
        // The existing menu can have already selected proofread, emojify or a translation.
        if (initial.ready(session.promptMax)) session.preview()
    }
    if (session.choosingEmoji) {
        val picker = rememberModalBottomSheetState(skipPartiallyExpanded = true)
        val dismiss = { session.choosingEmoji = false }
        TGStickerSheet(store, picker, modern, TGMessageTool.Stickers(custom = true),
            then = { after -> dismiss(); after() }, run = { work -> store.launch(work) }, gone = dismiss,
            pick = { id -> session.form = session.form.copy(emoji = id) }, pickTitle = store.t("Choose an emoji"))
        return
    }

    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val title = when (session.page) {
        WriterPage.STYLES -> store.t("AI editor")
        WriterPage.LANGUAGE -> store.t("Translate")
        WriterPage.EXAMPLE -> store.t("Example")
        WriterPage.FORM -> if (session.editing == null) store.t("New style") else store.t("Edit tone")
        WriterPage.LINK -> store.t("Tone link")
        WriterPage.DELETE -> store.t("Delete tone")
    }
    val theme = LocalTGTheme.current
    val exit = session.page == WriterPage.STYLES || session.busy
    val languages = remember(shell.language, store.conversation.interfaceLanguage) {
        writerLanguages(store.conversation.translationLanguages, Locale.forLanguageTag(shell.language))
    }
    TGModernMaterial {
        ModalBottomSheet(onDismissRequest = close, sheetState = sheet, containerColor = theme.fill(theme.panel),
            shape = if (modern) theme.modernSheetShape else theme.sheetShape) {
            CenterAlignedTopAppBar(
                title = { Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true)) },
                navigationIcon = {
                    IconButton(onClick = session::back) {
                        if (exit) Icon(Icons.Filled.Close, store.t("Cerrar"))
                        else Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Back"))
                    }
                },
                actions = { if (session.page == WriterPage.STYLES) session.ToneMenu() },
                colors = TopAppBarDefaults.centerAlignedTopAppBarColors(containerColor = theme.fill(theme.panel)),
                windowInsets = WindowInsets(0, 0, 0, 0),
            )
            Column(Modifier.fillMaxWidth().tgSheetCap(0.76f).imePadding()
                .padding(horizontal = if (modern) 16.dp else 12.dp).padding(bottom = 12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (session.page == WriterPage.STYLES) session.Tabs()
                if (session.busy || session.generating) LinearProgressIndicator(Modifier.fillMaxWidth())
                key(session.page) {
                    if (session.page == WriterPage.LANGUAGE) {
                        session.Languages(languages, Modifier.weight(1f, fill = false))
                    } else Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        when (session.page) {
                            WriterPage.STYLES -> session.Styles(languages)
                            WriterPage.EXAMPLE -> session.Example()
                            WriterPage.FORM -> session.EditTone()
                            WriterPage.LINK -> {
                                WriterField(store.t("Enter a tone link"), session.slug) { session.slug = it }
                                Button(session::resolve, Modifier.fillMaxWidth(), enabled = !session.busy && session.slug.isNotBlank()) {
                                    Text(store.t("Open link"))
                                }
                            }
                            WriterPage.DELETE -> {
                                Text(store.t("Delete this tone?"), style = theme.style(TGTextStyle.BODY, bold = true))
                                Text(session.options.tone?.title.orEmpty(), style = theme.style(TGTextStyle.BODY))
                                Button({ session.manage("delete") }, Modifier.fillMaxWidth(), enabled = !session.busy,
                                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)) {
                                    Text(store.t("Delete tone"))
                                }
                            }
                            WriterPage.LANGUAGE -> Unit
                        }
                    }
                }
                session.error?.let { Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger)) }
                if (session.page == WriterPage.STYLES) session.Actions(current)
            }
        }
    }
}

@Composable
private fun WriterField(
    label: String, value: String, max: Int = Int.MAX_VALUE, lines: Int = 1, enabled: Boolean = true, change: (String) -> Unit,
) {
    val length = value.codePointCount(0, value.length)
    OutlinedTextField(value, change, Modifier.fillMaxWidth(), label = { Text(label) }, isError = length > max,
        enabled = enabled, singleLine = lines == 1, minLines = lines, maxLines = lines * 2,
        supportingText = if (max == Int.MAX_VALUE) null else ({ Text("$length / $max") }))
}

@Composable
private fun WriterSession.TextPreview(label: String, value: WriterDraft, copy: Boolean = false) {
    val theme = LocalTGTheme.current
    if (label.isNotBlank()) Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush), modifier = Modifier.weight(1f))
        if (copy) {
            val clipboard = LocalClipboardManager.current
            TextButton(onClick = {
                if (store.conversation.composeCurrent(input)) {
                    clipboard.setText(AnnotatedString(value.text))
                    store.showToast(store.t("Copiado."))
                }
            }) { Text(store.t("Copy")) }
        }
    }
    TGRichText(theme, value.text, value.formats.formats(), theme.style(TGTextStyle.BODY), Modifier.fillMaxWidth(),
        linkColor = theme.controlStrong, store = store, emoji = value.emoji, client = store.client.forAccount(input.owner))
}

@Composable
private fun WriterSession.Preview() {
    val value = result
    val original = WriterDraft(input.text, input.emoji, input.formats)
    val compact = value != null && (mode.tab == WriterTab.STYLE || input.text.length > 240 || input.text.count { it == '\n' } > 5)
    var expanded by remember(mode.tab, compact) { mutableStateOf(false) }
    if (compact) {
        TextButton({ expanded = !expanded }) {
            Text(store.t("Original"))
            Icon(if (expanded) Icons.Filled.KeyboardArrowUp else Icons.Filled.KeyboardArrowDown, null)
        }
    }
    if (!compact || expanded) TextPreview(if (compact) "" else store.t("Original"), original, copy = value == null)
    if (value == null) return
    HorizontalDivider()
    TextPreview(store.t("Result"), value, copy = true)
    // The diff is plain text. Do not reveal spoilers by displaying it without their entities.
    if (input.formats.none { it.style == "spoiler" } && value.formats.none { it.style == "spoiler" }) {
        value.diff?.let { ProofreadingChanges(store, it) }
    }
}

@Composable
private fun WriterSession.Actions(current: TGConversationState) {
    val value = result
    val ready = !busy && !generating && !savingStyle && options.ready(promptMax)
    val canSend = canSend(current)
    val prompt = options.prompt != null
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (value == null) {
            Button(::preview, Modifier.weight(1f).heightIn(min = 48.dp), enabled = ready) {
                Text(store.t("Generate"))
            }
        } else {
            Button({ apply(value) }, Modifier.weight(1f).heightIn(min = 48.dp)
                .semantics { contentDescription = store.t("Use in draft") }, enabled = ready) {
                Text(store.t("Apply"))
            }
        }
        if (prompt || value != null) {
            FilledTonalIconButton(::preview, Modifier.size(48.dp), enabled = ready && value != null) {
                Icon(Icons.Filled.Refresh, store.t("Regenerate"))
            }
        }
        if (value != null && canSend) {
            FilledIconButton({ apply(value, sendNow = true) }, Modifier.size(48.dp), enabled = ready) {
                Icon(Icons.AutoMirrored.Filled.Send, store.t("Send now"))
            }
        }
    }
}

@Composable
private fun ProofreadingChanges(store: TGStore, diff: JSONObject) {
    val theme = LocalTGTheme.current
    val text = diff.optString("text")
    val rows = diff.optJSONArray("changes") ?: return
    if (rows.length() == 0 || text.isBlank()) return
    val removed = SpanStyle(color = theme.danger, textDecoration = TextDecoration.LineThrough)
    val added = SpanStyle(color = theme.controlStrong, textDecoration = TextDecoration.Underline)
    val marked = buildAnnotatedString {
        var offset = 0
        for (i in 0 until rows.length()) {
            val row = rows.optJSONArray(i) ?: continue
            val start = row.optInt(0, -1)
            val end = row.optInt(1, -1)
            if (start < offset || end <= start || end > text.length) continue
            append(text.substring(offset, start))
            val kind = row.optString(2)
            if (kind == "replace") withStyle(removed) { append(row.optString(3)); append(" ") }
            withStyle(if (kind == "delete") removed else added) { append(text.substring(start, end)) }
            offset = end
        }
        append(text.substring(offset))
    }
    Text(store.t("Proofread"), style = theme.style(TGTextStyle.FOOTNOTE, bold = true))
    Text(marked, style = theme.style(TGTextStyle.BODY))
}

@Composable
private fun WriterSession.Example() {
    val (before, after) = example ?: return
    TextPreview(store.t("Original"), before)
    TextPreview(store.t("Result"), after, copy = true)
    if (examples > 1) TextButton({ showExample(true) }, enabled = !busy) { Text(store.t("Another example")) }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun WriterSession.Tabs() {
    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
        WriterTab.entries.forEachIndexed { index, tab ->
            SegmentedButton(mode.tab == tab, { selectTab(tab) },
                SegmentedButtonDefaults.itemShape(index, WriterTab.entries.size), enabled = interactive, icon = {}) {
                Text(store.t(tab.title), style = MaterialTheme.typography.labelLarge)
            }
        }
    }
}

@Composable
private fun WriterSession.Styles(languages: Map<String, WriterLanguage>) {
    val theme = LocalTGTheme.current
    Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = theme.strong.copy(alpha = 0.07f))) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            if (mode.tab != WriterTab.PROOFREAD) {
                if (mode.tab == WriterTab.STYLE) {
                    ToneRow()
                    if (mode.usingPrompt) WriterField(store.t("Enter a prompt"), mode.instruction, promptMax, lines = 2,
                        enabled = interactive) { change(mode.copy(instruction = it), generate = false) }
                } else {
                    TranslationChoices(languages)
                }
                if (loading) LinearProgressIndicator(Modifier.fillMaxWidth())
                loadError?.let {
                    Text(it, color = theme.danger)
                    TextButton(::refresh, enabled = !busy) { Text(store.t("Reintentar")) }
                }
                val author = options.tone?.author
                if (!author.isNullOrEmpty()) Text(author, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                FilterChip(mode.emojify, { change(mode.copy(emojify = !mode.emojify)) },
                    label = { Text(store.t("Emojify")) }, modifier = Modifier.align(Alignment.End), enabled = interactive,
                    leadingIcon = if (mode.emojify) ({ Icon(Icons.Filled.Check, null, Modifier.size(FilterChipDefaults.IconSize)) }) else null)
            }
            Preview()
        }
    }
    Always(languages)
}

@Composable
private fun WriterSession.ToneRow() {
    val row = rememberLazyListState()
    val chosen = options.tone
    val available = if (chosen != null && tones.none { it.key == chosen.key }) tones + chosen else tones
    // Bring a restored selection into view, including styles created or added through a link.
    LaunchedEffect(chosen?.key, available.size) {
        val index = available.indexOfFirst { it.key == chosen?.key }
        if (index >= 0 && row.layoutInfo.visibleItemsInfo.none { it.index == index + 2 }) row.scrollToItem(index + 2)
    }
    LazyRow(Modifier.fillMaxWidth(), state = row, horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically) {
        item {
            FilterChip(mode.usingPrompt, { change(mode.copy(usingPrompt = !mode.usingPrompt)) },
                label = { Text(store.t("Prompt")) }, enabled = interactive,
                leadingIcon = { Icon(Icons.Filled.Edit, null, Modifier.size(FilterChipDefaults.IconSize)) })
        }
        item {
            AssistChip({ openForm(null) }, label = { Text(store.t("Create")) }, enabled = interactive,
                leadingIcon = { Icon(Icons.Filled.Add, null, Modifier.size(AssistChipDefaults.IconSize)) })
        }
        items(available, key = { it.key }) { tone ->
            val selected = chosen?.key == tone.key
            FilterChip(selected, { change(mode.select(tone.takeUnless { selected })) },
                label = { Text(tone.title) }, enabled = interactive, leadingIcon =
                    if (tone.emoji.isBlank()) null else ({
                        TGStickerImage(store, tone.emoji, "✦", 22.dp, client = store.client.forAccount(input.owner))
                    }))
        }
    }
}

@Composable
private fun WriterSession.TranslationChoices(languages: Map<String, WriterLanguage>) {
    var open by remember { mutableStateOf(false) }
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        AssistChip({ page = WriterPage.LANGUAGE }, enabled = interactive, modifier = Modifier.weight(1f),
            label = { Text(languages[mode.language]?.label ?: mode.language) },
            trailingIcon = { Icon(Icons.Filled.ArrowDropDown, store.t("Translate")) })
        Box(Modifier.weight(1f)) {
            AssistChip({ open = true }, enabled = interactive, modifier = Modifier.fillMaxWidth(),
                label = { Text(mode.translation?.title ?: store.t("Neutral")) },
                trailingIcon = { Icon(Icons.Filled.ArrowDropDown, store.t("Style")) })
            TGPlainDropdown(open, { open = false }) {
                item(store.t("Neutral"), checked = mode.translation == null) { change(mode.select(null)) }
                tones.forEach { tone ->
                    item(tone.title, checked = mode.translation?.key == tone.key) { change(mode.select(tone)) }
                }
            }
        }
    }
}

private data class WriterLanguage(val code: String, val label: String, val native: String) {
    fun matches(query: String) = code.equals(query, true) || label.contains(query, true) || native.contains(query, true)
}

/** The usual Telegram choices stay first. Search in either the native or the interface language. */
private fun writerLanguages(preferred: List<Pair<String, String>>, locale: Locale): Map<String, WriterLanguage> {
    val known = preferred.toMap()
    val codes = known.keys + Locale.getISOLanguages().map { Locale.forLanguageTag(it).toLanguageTag() }
    val languages = codes.mapNotNull { code ->
        if (code == "de") return@mapNotNull null
        val language = Locale.forLanguageTag(code)
        val native = known[code] ?: language.getDisplayLanguage(language)
        val label = language.getDisplayLanguage(locale).takeUnless { it.isBlank() || it == code } ?: native
        if (label.isBlank() || label == code) null else WriterLanguage(code, label.replaceFirstChar { it.titlecase(locale) }, native)
    }
    return languages.sortedBy { it.label.lowercase(locale) }.sortedBy { it.code !in known }.associateBy { it.code }
}

@Composable
private fun WriterSession.Languages(languages: Map<String, WriterLanguage>, modifier: Modifier) {
    var query by remember { mutableStateOf("") }
    val filtered = remember(languages, query) { languages.values.filter { it.matches(query.trim()) } }
    Column(modifier.fillMaxWidth()) {
        WriterField(store.t("Search"), query) { query = it }
        if (filtered.isEmpty()) Text(store.t("Sin resultados."), Modifier.padding(12.dp))
        LazyColumn(Modifier.fillMaxWidth(), state = key(query) { rememberLazyListState() }) {
            items(filtered, key = { it.code }) { language ->
                val selected = language.code == mode.language
                ListItem(headlineContent = { Text(language.label) },
                    supportingContent = if (language.native.equals(language.label, true)) null else ({ Text(language.native) }),
                    trailingContent = { RadioButton(selected, null) },
                    modifier = Modifier.selectable(selected, role = Role.RadioButton, enabled = interactive) {
                        page = WriterPage.STYLES
                        change(mode.copy(tab = WriterTab.TRANSLATE, language = language.code))
                    })
            }
        }
    }
}

@Composable
private fun WriterSession.Always(languages: Map<String, WriterLanguage>) {
    val theme = LocalTGTheme.current
    val saved = chatStyle
    val enabled = saved?.enabled == true
    val current = WriterChatStyle.from(options)
    val shown = if (enabled) saved else current
    val allowed = saved != null && !busy && !savingStyle && (enabled || current != null)
    val note = buildList {
        if (shown != null) {
            if (shown.proofread) add(store.t("Proofread"))
            if (shown.language.isNotBlank()) add(languages[shown.language]?.label ?: shown.language)
            if (shown.tone.isNotBlank()) {
                val tone = options.tone?.takeIf(shown::matches) ?: tones.firstOrNull(shown::matches)
                add(tone?.title ?: store.t(if (loading) "Cargando..." else "No disponible"))
            }
            if (shown.emojify) add(store.t("Emojify"))
        }
    }.joinToString(" + ")
    ListItem(headlineContent = { Text(store.t("Always use in this chat")) },
        supportingContent = if (note.isBlank()) null else ({ Text(note) }),
        trailingContent = { Switch(enabled, null, enabled = allowed) },
        modifier = Modifier.toggleable(enabled, enabled = allowed, role = Role.Switch, onValueChange = ::toggleStyle))
    Text(store.t("Every message you send in this chat will be rewritten with these settings."),
        Modifier.padding(horizontal = 12.dp), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
    styleError?.let {
        Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger))
        TextButton(::readStyle, enabled = !savingStyle) { Text(store.t("Reintentar")) }
    }
}

@Composable
private fun WriterSession.ToneMenu() {
    val clipboard = LocalClipboardManager.current
    val tone = options.tone
    var open by remember { mutableStateOf(false) }
    Box {
        IconButton({ open = true }, enabled = interactive) { Icon(Icons.Filled.MoreVert, store.t("More options")) }
        TGPlainDropdown(open, { open = false }) {
            if (tone != null) {
                item(store.t("Example")) { showExample(false) }
                if (tone.link.isNotEmpty()) item(store.t("Copy link")) {
                    if (store.conversation.composeCurrent(input)) {
                        clipboard.setText(AnnotatedString(tone.link))
                        store.showToast(store.t("Copiado."))
                    }
                }
                if (tone.creator) {
                    item(store.t("Edit tone")) { openForm(tone) }
                    item(store.t("Delete tone"), danger = true) { page = WriterPage.DELETE }
                } else if (!tone.key.startsWith("default:")) {
                    if (tone.saved) item(store.t("Remove tone"), danger = true) { manage("remove") }
                    else item(store.t("Save tone")) { manage("save") }
                }
            }
            item(store.t("New style")) { openForm(null) }
            item(store.t("Tone link")) { page = WriterPage.LINK }
        }
    }
}

@Composable
private fun WriterSession.EditTone() {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) {
        OutlinedButton({ choosingEmoji = true }, enabled = !busy) {
            if (form.emoji.isNotBlank()) {
                TGStickerImage(store, form.emoji, "✦", 40.dp, client = store.client.forAccount(input.owner))
            } else Icon(Icons.Filled.Add, null)
            Spacer(Modifier.width(8.dp))
            Text(store.t("Choose an emoji"))
        }
    }
    WriterField(store.t("Style name"), form.title, titleMax, enabled = !busy) { form = form.copy(title = it) }
    WriterField(store.t("Instructions"), form.prompt, promptMax, lines = 3, enabled = !busy) { form = form.copy(prompt = it) }
    ListItem(headlineContent = { Text(store.t("Add a link to my account")) }, trailingContent = {
        Checkbox(form.displayAuthor, null, enabled = !busy)
    }, modifier = Modifier.toggleable(form.displayAuthor, enabled = !busy, role = Role.Checkbox) {
        form = form.copy(displayAuthor = it)
    })
    val ready = form.title.validText(titleMax) && form.prompt.validText(promptMax) && form.emoji.isNotBlank()
    Button(::saveForm, Modifier.fillMaxWidth(), enabled = ready && !busy) {
        Text(if (editing == null) store.t("Create") else store.t("Save"))
    }
}
