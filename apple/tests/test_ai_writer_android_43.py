"""Android Telegram writer, including the actual draft conversions and apply guard on a desktop JVM."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


def read(name):
    return (APP / f'TG{name}.kt').read_text(encoding='utf-8')


class AIWriterAndroid(unittest.TestCase):
    def test_shortcut_observes_wrapped_lines_without_replacing_emoji_layout(self):
        writer = read('AIWriter')
        self.assertIn('art.layout(layout)', writer)
        self.assertIn('layout.lineCount > 3', writer)
        self.assertIn('art.content', writer)
        self.assertIn('if (chat.kind == "secret") return', writer)
        self.assertIn('multiline && text.isNotBlank()', writer)
        for name, modern in [('ChatView', 'false'), ('ModernChatView', 'true')]:
            view = read(name)
            self.assertIn('writer.observe(tgComposerArt(store, conversation, field))', view)
            shortcut = f'writer.Button(store, chat, field.text, modern = {modern})'
            self.assertIn(shortcut, view)
            self.assertIn('attaching = true', view.split(shortcut)[1])
            self.assertIn('conversation.sendChoices(chat)', view)

    def test_old_sheet_keeps_plain_actions_and_routes_rich_drafts(self):
        sheet = read('ComposeViews').split('private fun TGComposeAISheet(', 1)[1]
        self.assertIn('input.formats.isNotEmpty() || input.emoji.isNotEmpty()', sheet)
        self.assertIn('model.composeAI(input, mode, language)', sheet)
        self.assertIn('TGAIWriterSheet(store, chat, modern, input, options, close)', sheet)
        for mode in ('proofread', 'emojify', 'translate'):
            self.assertIn(f'run("{mode}"', sheet)
            self.assertIn(f'mode == "{mode}"', sheet)

    def test_tone_actions_are_account_bound_and_preview_does_not_send(self):
        source = read('AIWriter')
        for part in ('store.client.forAccount(input.owner).api', 'api.aiTones(input.owner)',
                     'api.aiWrite(account = input.owner', 'api.aiTone(input.owner', 'TGDraftFormat.spans(input.formats',
                     'TGDraftEmoji.spans(input.emoji', 'WriterDraft.read(it.getJSONObject("before"))',
                     'WriterDraft.read(it.getJSONObject("after"))', 'TGStickerSheet(', 'ModalBottomSheet(',
                     'TGPlainDropdown(', 'FilterChip(', 'OutlinedTextField(', 'CenterAlignedTopAppBar(', 'store.t("Use in draft")',
                     'store.conversation.applyAIWriter(', 'store.conversation.composeCurrent(input)'):
            self.assertIn(part, source)
        for action in ('create', 'update', 'save', 'remove', 'delete', 'resolve', 'example',
                       'chat_style', 'set_chat_style', 'applied'):
            self.assertIn(f'"{action}"', source)
        call = source.split('private fun request(', 1)[1].split('private fun stale()', 1)[0]
        before, after = call.split('val response = operation()')
        for block in (before, after):
            self.assertIn('store.conversation.composeInput(chat) != input', block)
        self.assertEqual(source.count('.submit('), 1)
        accept = source.split('fun apply(value:', 1)[1].split('fun select(tone:', 1)[0]
        self.assertIn('if (sendNow) store.launch', accept)
        self.assertIn('store.conversation.submit()', accept)
        self.assertEqual(source.count('sendNow = true'), 1)
        self.assertIn('FilledIconButton({ apply(value, sendNow = true) }', source)
        self.assertIn('Button({ apply(value) }', source)
        self.assertNotIn('.send(', source)
        self.assertNotIn('applyAIWriter(', source.split('fun preview()', 1)[1].split('fun apply(', 1)[0])

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires the Kotlin compiler and org.json')
    def test_unicode_draft_selection_and_stale_apply_guards(self):
        # Run production models, session and composer guards with in-memory Compose cells and service.
        writer, stickers, chat = read('AIWriter'), read('Stickers'), read('Conversation')
        program = '''
package org.tgas.nativeui

import java.util.Locale
import kotlin.reflect.KProperty
import kotlinx.coroutines.*
import org.json.JSONObject
import org.json.JSONArray
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
''' + stickers[stickers.index('data class TGDraftEmoji'):stickers.index('sealed class TGStickerChoice')] + '''
''' + stickers[stickers.index('private fun documentId'):stickers.index('data class TGStickerDoc')] + '''
''' + writer[writer.index('internal data class TGAITone'):writer.index('/** Count the field')] + '''
''' + writer[writer.index('private data class WriterLanguage'):writer.index('@Composable\nprivate fun WriterSession.Languages')] + '''
''' + chat[chat.index('internal data class TGComposeInput'):chat.index('internal data class TGComposeResult')] + '''
enum class TGStage { READY, LOCKED }
data class TGChat(val id: Long, val kind: String = "user")
data class Shell(val account: String = "a", val revision: Int = 1, val locked: Boolean = false, val stage: TGStage = TGStage.READY)
class Cell<T>(var value: T) {
    operator fun getValue(owner: Any?, property: KProperty<*>) = value
    operator fun setValue(owner: Any?, property: KProperty<*>, next: T) { value = next }
}
fun <T> mutableStateOf(value: T) = Cell(value)
fun mutableIntStateOf(value: Int) = Cell(value)
object TGClientError { class Core: Exception() }
typealias TGConversationState = State

class FakeApi {
    val actions = mutableListOf<String>()
    val previewLanguages = mutableListOf<String>()
    var remote = JSONObject().put("enabled", false)
    var failStyleRead = false
    var onApplied: () -> Unit = {}
    var deferredPreview: CompletableDeferred<Unit>? = null
    val client get() = this
    val api get() = this
    fun forAccount(account: String) = apply { check(account == "a") }
    fun aiTones(account: String) = JSONObject().put("tones", JSONArray().put(
        JSONObject().put("key", "default:short").put("title", "Short")))
    fun aiTone(account: String, action: String, tone: String, values: JSONObject = JSONObject()): Any {
        check(account == "a" && values.getLong("peer") == 10L)
        actions.add(action)
        when (action) {
            "chat_style" -> {
                if (failStyleRead) throw TGClientError.Core()
                return remote
            }
            "set_chat_style" -> { remote = values; return remote }
            "applied" -> {
                check(values.getString("text") == "Preview")
                onApplied()
                return JSONObject().put("ok", true)
            }
            else -> error(action)
        }
    }
    suspend fun aiWrite(account: String, text: String, tone: String, proofread: Boolean, emojify: Boolean, language: String,
                formats: JSONArray, custom: JSONArray, prompt: String): Any {
        check(account == "a")
        actions.add("preview")
        previewLanguages.add(language)
        deferredPreview?.let {
            deferredPreview = null
            withContext(NonCancellable) { it.await() }
        }
        return JSONObject().put("text", "Preview").put("draft_formats", JSONArray()).put("custom", JSONArray())
    }
}
class TGStore(val conversation: Conversation) {
    val scope = CoroutineScope(Dispatchers.Unconfined)
    fun launch(work: suspend () -> Unit) { scope.launch { work() } }
    val client = FakeApi()
    val state = MutableStateFlow(Shell())
    fun showToast(message: String) {}
    fun t(key: String) = key
}

data class State(val account: String? = "a", val peer: Long? = 10L, val editing: Long? = null,
    val composerText: String = "original", val composerEmoji: List<TGDraftEmoji> = emptyList(),
    val composerFormats: List<TGDraftFormat> = emptyList(), val composerRevision: Int = 0, val composerFocus: Int = 0,
    val composerCaret: Pair<Int, Int>? = null, val reply: Int = 66, val canWrite: Boolean = true,
    val canSubmit: Boolean = true, val savingEdit: Boolean = false, val scheduledEditing: Long? = null, val attachments: List<String> = emptyList(),
    val threadRoot: Long? = null, val replyTo: Long? = 66L, val preview: Boolean = false,
    val photoQuality: String = "sd", val photoCaptions: Map<String, String> = emptyMap())
class Conversation {
    val mutable = MutableStateFlow(State())
    val store = TGStore(this)
    val state get() = mutable
    val interfaceLanguage = "en"
    var translationTarget: String? = null
    var sends = 0
    fun submit() { sends++ }
    var composeSession = 1L
    var typed: String? = null
    var saves = 0
    fun saveDraftSoon() { saves++ }
''' + chat[chat.index('    private fun settle()'):chat.index('    /** Drafts and sends')] + '''
''' + chat[chat.index('    internal fun composeInput('):chat.index('    internal suspend fun composeAI(')] + '''
''' + chat[chat.index('    internal fun applyAIWriter('):chat.index('    /** The text changed:')] + '''
}
fun main() {
    val id = "9182736455463728192"
    val tone = TGAITone.read(JSONObject().put("key", "id:$id").put("title", "Test")
        .put("emoji_id", id).put("slug", "custom").put("creator", true).put("saved", true))
    check(tone.link == "https://t.me/addstyle/custom" && tone.creator && tone.emoji == id)
    check(ToneForm(" 😀 ", id, " Demo ", false).values().getString("emoji_id") == id)
    check(!TGAIOptions().ready(5))
    check(TGAIOptions(prompt = "😀").ready(1))
    check(!TGAIOptions(prompt = "xyz").ready(2))
    check(!TGAIOptions(tone, "prompt").ready(20))
    check(TGAIOptions(tone, language = "es", proofread = true, emojify = true).ready(5))
    val spans = JSONArray().put(JSONArray(listOf(2, 5, "bold", "")))
    val custom = JSONArray().put(JSONArray(listOf(6, 7, id, "😎")))
    val data = JSONObject().put("text", "😎 uno 😎").put("custom", custom).put("draft_formats", spans)
    val result = WriterDraft.read(data)
    check(result.emoji.single() == TGDraftEmoji(id, "😎", 7))
    check(result.formats.single() == TGDraftFormat(3, 6, "bold", "", "uno"))
    check(TGDraftEmoji.spans(result.emoji, result.text).toString() == custom.toString())
    check(TGDraftFormat.spans(result.formats, result.text).toString() == spans.toString())
    check(runCatching { WriterDraft.read(data.put("text", "too short")) }.isFailure)
    check(runCatching { WriterDraft.read(data.put("text", "  ")) }.isFailure)
    val chat = TGChat(10L)
    val languages = writerLanguages(listOf("en" to "English", "es" to "Español"), Locale.forLanguageTag("es"))
    check(languages.getValue("af").matches("Afrik"))
    check("de" !in languages)
    check(languages.getValue("en").matches("ingl") && languages.getValue("en").matches("English"))
    check(languages.getValue("es").matches("ES") && languages.keys.take(2).toSet() == setOf("en", "es"))

    val style = WriterMode.from(TGAIOptions(tone, emojify = true), "es")
    val translating = style.copy(tab = WriterTab.TRANSLATE)
    check(translating.options == TGAIOptions(language = "es", emojify = true))
    check(translating.select(tone).options == TGAIOptions(tone, language = "es", emojify = true))
    check(translating.copy(tab = WriterTab.PROOFREAD).options == TGAIOptions(proofread = true))
    check(translating.copy(tab = WriterTab.STYLE) == style)
    check(WriterChatStyle.from(TGAIOptions()) == null)
    check(WriterChatStyle.from(TGAIOptions(emojify = true))?.emojify == true)
    check(WriterChatStyle.from(style.copy(usingPrompt = true, instruction = "once").options) == null)
    val setting = checkNotNull(WriterChatStyle.from(style.options))
    check(WriterChatStyle.read(setting.values(-1001234567890L)).restore(listOf(tone)) == style.options)
    check(setting.values(-1001234567890L).getLong("peer") == -1001234567890L)
    check(setting.restore(emptyList()) == null)
    check(setting.copy(tone = "slug:custom").restore(listOf(tone)) == style.options)
    check(WriterChatStyle.from(TGAIOptions(tone.copy(saved = false))) == null)
    check(WriterChatStyle().values(10L).length() == 2)

    // Exercise the real session with a synchronous in-memory service. No requests on typing or opening.
    fun Conversation.editor() = WriterSession(store, chat, checkNotNull(composeInput(chat)), store.scope, TGAIOptions()) {}
    // Asking opens the picker without generating, including the next time after cancellation.
    val asking = Conversation()
    val picker = asking.editor()
    repeat(2) {
        picker.selectTab(WriterTab.TRANSLATE)
        check(picker.page == WriterPage.LANGUAGE && picker.mode.tab == WriterTab.STYLE)
        check(asking.store.client.actions.isEmpty() && asking.saves == 0 && asking.sends == 0)
        picker.back()
    }
    // A resolved app or fixed language is used only when the user explicitly requests translation.
    for (resolved in listOf(asking.interfaceLanguage, "sq")) {
        val target = Conversation().apply { translationTarget = resolved }
        val writer = target.editor()
        check(writer.mode.tab == WriterTab.STYLE && target.store.client.actions.isEmpty())
        writer.selectTab(WriterTab.TRANSLATE)
        check(writer.page == WriterPage.STYLES && writer.mode.tab == WriterTab.TRANSLATE)
        check(writer.options.language == resolved && target.store.client.previewLanguages == listOf(resolved))
        check(target.saves == 0 && target.sends == 0)
    }
    val draft = Conversation()
    val api = draft.store.client
    val editor = draft.editor()
    editor.refresh()
    editor.readStyle()
    check(api.actions == listOf("chat_style") && editor.result == null)
    editor.change(editor.mode.copy(usingPrompt = true, instruction = "try once"))
    editor.toggleStyle(true)
    check(api.actions.size == 1)
    editor.preview()
    val discarded = checkNotNull(editor.result)
    editor.change(editor.mode.copy(instruction = "new words"))
    editor.apply(discarded, true)
    check(editor.result == null && draft.saves == 0 && draft.sends == 0)
    editor.change(editor.mode.select(editor.tones.single()))
    editor.toggleStyle(true)
    check(api.remote.getBoolean("enabled") && api.remote.getString("tone") == "default:short")
    editor.change(editor.mode.copy(tab = WriterTab.PROOFREAD))
    check(api.remote.getBoolean("proofread") && !api.remote.getBoolean("emojify") && api.remote.getString("tone") == "")
    check("applied" !in api.actions && draft.saves == 0 && draft.sends == 0)
    editor.apply(checkNotNull(editor.result))
    check(api.actions.last() == "applied" && draft.saves == 1 && draft.sends == 0)
    val again = draft.editor()
    api.remote = setting.values(chat.id)
    again.readStyle()
    again.refresh()
    check(again.chatStyle?.enabled == true && again.options.tone == null)
    again.toggleStyle(false)
    check(!api.remote.getBoolean("enabled") && api.remote.length() == 2)

    // A style may change on another device or fail to load. In either case the core, not the
    // sheet's snapshot, knows whether an accepted draft should skip the next rewrite.
    for (failed in listOf(false, true)) for (sendNow in listOf(false, true)) {
        val plain = Conversation()
        val service = plain.store.client
        service.failStyleRead = failed
        val sheet = plain.editor()
        sheet.readStyle()
        check(if (failed) sheet.styleError != null else sheet.chatStyle?.enabled == false)
        sheet.change(sheet.mode.copy(tab = WriterTab.PROOFREAD))
        check(service.actions == listOf("chat_style", "preview"))
        sheet.apply(checkNotNull(sheet.result), sendNow)
        check(service.actions == listOf("chat_style", "preview", "applied"))
        check(plain.saves == 1 && plain.sends == if (sendNow) 1 else 0)
    }

    fun Conversation.proof() = editor().also {
        it.readStyle()
        it.change(it.mode.copy(tab = WriterTab.PROOFREAD))
        it.toggleStyle(true)
        check(it.result != null)
    }
    val switching = Conversation()
    val waiting = CompletableDeferred<Unit>()
    switching.store.client.deferredPreview = waiting
    val switched = switching.editor()
    switched.readStyle()
    switched.change(switched.mode.copy(tab = WriterTab.TRANSLATE))
    check(switched.generating && switched.options.language == "es")
    switched.change(switched.mode.copy(tab = WriterTab.STYLE, usingPrompt = true))
    check(!switched.generating && switched.result == null)
    waiting.complete(Unit)
    check(switched.result == null && switched.error == null && switching.saves == 0 && switching.sends == 0)

    val sender = Conversation()
    val sending = sender.proof()
    val preview = checkNotNull(sending.result)
    val unchanged = sender.mutable.value
    for (state in listOf(unchanged.copy(canWrite = false), unchanged.copy(canSubmit = false),
            unchanged.copy(scheduledEditing = 1L), unchanged.copy(preview = true), unchanged.copy(threadRoot = 20L),
            unchanged.copy(replyTo = 44L), unchanged.copy(attachments = listOf("file")))) {
        sender.mutable.value = state
        sending.apply(preview, true)
        check(sender.saves == 0 && sender.sends == 0)
    }
    sender.mutable.value = unchanged
    sending.apply(preview, true)
    sending.apply(preview, true)
    check(sender.saves == 1 && sender.sends == 1 && sender.store.client.actions.count { it == "applied" } == 1)
    val album = Conversation()
    val caption = State(attachments = listOf("one", "two"), photoCaptions = mapOf("two" to "Own"), photoQuality = "hd")
    album.mutable.value = caption
    val illustrated = album.proof()
    for (state in listOf(caption.copy(photoCaptions = emptyMap()), caption.copy(photoQuality = "original"),
            caption.copy(attachments = caption.attachments.reversed()))) {
        check(!illustrated.canSend(state))
    }
    illustrated.apply(checkNotNull(illustrated.result), true)
    check(album.saves == 1 && album.sends == 1 && "applied" !in album.store.client.actions)
    check(album.mutable.value.photoCaptions == caption.photoCaptions)
    val changed = Conversation()
    val late = changed.proof()
    changed.store.client.onApplied = { changed.typed = "typed while awaiting confirmation" }
    late.apply(checkNotNull(late.result), true)
    check(changed.saves == 0 && changed.sends == 0 && changed.mutable.value.composerText == "typed while awaiting confirmation")
    val model = Conversation()
    model.typed = "final key"
    val original = checkNotNull(model.composeInput(chat))
    check(original.text == "final key")
    check(model.composeInput(chat.copy(kind = "secret")) == null)
    fun apply() = model.applyAIWriter(chat, original, result.text, result.emoji, result.formats)
    for (shell in listOf(Shell(account = "b"), Shell(revision = 2), Shell(locked = true), Shell(stage = TGStage.LOCKED))) {
        model.store.state.value = shell
        check(!apply())
    }
    model.store.state.value = Shell()
    model.composeSession = 2L
    check(!apply())
    model.composeSession = 1L
    val current = model.mutable.value
    for (draft in listOf(current.copy(peer = 11L), current.copy(editing = 1L),
            current.copy(composerEmoji = result.emoji), current.copy(composerFormats = result.formats))) {
        model.mutable.value = draft
        check(!apply())
    }
    val editing = Conversation()
    editing.mutable.value = current.copy(editing = 42)
    val captionInput = checkNotNull(editing.composeInput(chat))
    editing.mutable.value = editing.mutable.value.copy(savingEdit = true)
    check(!editing.applyAIWriter(chat, captionInput, result.text, result.emoji, result.formats))
    editing.mutable.value = editing.mutable.value.copy(savingEdit = false)
    check(editing.applyAIWriter(chat, captionInput, result.text, result.emoji, result.formats))
    check(editing.mutable.value.editing == 42L && editing.sends == 0)
    model.mutable.value = current
    model.typed = "newer keystroke"
    check(!apply() && model.mutable.value.composerText == "newer keystroke" && model.saves == 0)
    model.mutable.value = current
    check(apply() && !apply() && model.saves == 1)
    val applied = model.mutable.value
    check(applied.composerEmoji == result.emoji && applied.composerFormats == result.formats)
    check(applied.reply == 66 && applied.composerCaret == (1 to result.text.length) && applied.composerFocus == 1)
}
'''
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'WriterChecks.kt'
            runner.write_text(program, encoding='utf-8')
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, runner, APP / 'TGRichText.kt'],
                           check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.WriterChecksKt'], check=True)
