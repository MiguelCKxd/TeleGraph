"""Telegram's draft editor on iPhone. Real Swift draft conversions with a synthetic transport."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

IOS = Path(__file__).resolve().parents[1] / 'native/ios'


def app(name):
    return (IOS / 'App' / (name + '.swift')).read_text()


def section(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]


class AIWriterIOS(unittest.TestCase):
    def test_attachment_entry_and_short_draft_route(self):
        for name, modern in [('TGChatView', 'false'), ('TGModernChatView', 'true')]:
            source = app(name)
            self.assertIn('TGAIWriterMeasure(visible: $showWriter)', source)
            self.assertIn('chat: chat, modern: ' + modern + ', visible: showWriter)', source)
        writer = app('TGAIWriter')
        self.assertIn('height > threeLines', writer)
        self.assertIn('chat.kind != "secret"', writer)
        self.assertIn('TGAIWriterLink(', app('TGCompose'))
        self.assertIn('conversation.applyComposeAI(input, result: value)', writer)
        self.assertEqual(writer.count('.submit('), 1)
        self.assertIn('if sendNow { await conversation.submit() }', writer)
        self.assertEqual(writer.count('accept(result, sendNow: true)'), 1)
        self.assertEqual(writer.count('accept(result, sendNow: false)'), 1)
        for action in ('.send(', '.edit(', '.sendFiles(', '.insertEmoji('):
            self.assertNotIn(action, writer)

    def test_library_and_confirmed_delete(self):
        writer = app('TGAIWriter')
        for action in ('resolve', 'create', 'update', 'example', 'save', 'remove', 'delete'):
            self.assertIn('"' + action + '"', writer)
        self.assertIn('TGStickerSheet(', writer)
        self.assertIn('pick: { id in draft.emoji = id }', writer)
        self.assertIn('confirmationDialog(store.t("Delete this tone?")', writer)
        self.assertIn('session.api.aiTones(account: .string(session.input.owner))', writer)
        self.assertIn('api.aiTone(account: .string(input.owner)', writer)
        self.assertIn('!Task.isCancelled, current', writer)
        self.assertIn('!input.formats.contains(where: { $0.style == "spoiler" })', writer)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift')
    def test_swift_draft_tones_and_account_guards(self):
        client = (IOS / 'TGClient.swift').read_text()
        api = (IOS / 'Generated/TGAPI.swift').read_text()
        rich = app('TGRichText')
        writer = app('TGAIWriter')
        program = '''
import Foundation
''' + section(client, 'public enum JSONValue:', 'public enum TGClientError') + section(
            rich, 'public struct TGFormat:', '/// Where a tap') + section(
            rich, 'public struct TGDraftFormat:', '// MARK: the views') + section(
            app('TGStickers'), 'public struct TGDraftEmoji:', '/// What the picker') + section(
            app('TGCloudExtras'), 'enum TGCloudInput {', '    @available') + '''
}
@MainActor final class TGClient {
    var received = [String: JSONValue]()
    var calls = [String]()
    var boundOwner: String?
    var onResponse: (() -> Void)?
    func bound(to owner: String) -> TGClient { boundOwner = owner; return self }
    func call(_ method: String, _ params: [String: JSONValue]) async throws -> JSONValue {
        received = params
        calls.append(method)
        onResponse?()
        if method == "ai_tone" { return ["ok":true] }
        return ["text": "😀😀 OK", "custom": [[1, 2, "9007199254740993", "😀"]],
                "draft_formats": [[3, 5, "bold", ""], [3, 5, "link", "https://t.me/telegram"]]]
    }
''' + section(api, '    func aiWrite(', '\n    }') + '\n    }\n' + section(
            api, '    func aiTone(', '\n    }') + '\n    }\n' + section(
            api, '    func composeAi(', '\n    }') + '''
    }
}
struct TGChat {
    var id: Int64 = 42
    var kind = "user"
}
@MainActor final class TGStore {
    let client = TGClient()
    enum Stage { case ready }
    var stage = Stage.ready
    var revision = 1, locked = false, account = "A"
    var toast: String?
    func t(_ key: String) -> String { key }
}
@MainActor final class TGConversation {
    let store = TGStore()
    var api: TGClient { store.client }
    let peer: Int64? = 42, account: String? = "A", interfaceLanguage = "es"
    struct Attachment { let key: String }
    var attachments = [Attachment]()
    var replyTo: Int64?, scheduledEditing: Int64?
    var photoCaptions = [String:String](), photoQuality = "sd"
    var canWrite = true, canSubmit = true, preview = false
    var submitted = 0
    var unsupportedDraft = false, canReply = true, uploading = 0, superseded = 0, saved = 0
    var draftTask: Task<Void,Never>?, replyShown: Int64?
    func supersedeDraft() { superseded += 1 }
    func saveDraftSoon() { saved += 1 }
    func edited(_ text: String) { composerText = text }
    @discardableResult func submit() async -> Bool { submitted += 1; return true }
    var editing: Int64?
    var composeSession = UUID()
    var composerRevision = 0, composerFocus = 0
    var composerText = "😀😀 ok"
    var composerEmoji = [TGDraftEmoji(id: "123", alt: "😀", at: 2)]
    var composerFormats = [TGDraftFormat(start: 5, end: 7, style: "italic", text: "ok")]
    func changed(_ text: String, emoji: [TGDraftEmoji]) { composerText = text; composerEmoji = emoji }
''' + section(app('TGConversation'), '    struct ComposeInput', '    func setPhotoCaption') + '''
}
''' + section(writer, 'struct TGAITone:', '// MARK: entry points') + section(
            writer, '@MainActor\nprivate struct TGAIWriterSession', '@available') + section(
            writer, '/// Snapshot the destination', '@available(iOS 17.0, *)\nprivate struct TGAIWriterLanguagePicker') + section(
            writer, 'private struct TGAIToneDraft:', '@available') + '''
@main struct Check {
    @MainActor static func main() async throws {
        let c = TGConversation(), chat = TGChat()
        precondition(c.composeInput(TGChat(kind: "secret")) == nil)
        precondition(c.composeInput(TGChat(id: 5)) == nil)
        let input = c.composeInput(chat)!
        let tone = TGAITone(["key": "id:9223372036854775807", "title": "Hi", "emoji_id": "9007199254740993",
                             "creator": true, "prompt": "Please", "display_author": true])!
        precondition(!tone.builtIn && tone.creator && tone.displayAuthor)
        precondition(TGAITone(["key": "default:short", "title": "Short"])!.builtIn)
        var draft = TGAIToneDraft(tone)
        precondition(draft.valid(titleMax: 2, promptMax: 6))
        precondition(draft.values["emoji_id"]?.string == "9007199254740993")
        draft.title = " 🇪🇸 "
        precondition(!draft.valid(titleMax: 1, promptMax: 6) && draft.valid(titleMax: 2, promptMax: 6))
        draft.emoji = ""
        precondition(!draft.valid(titleMax: 20, promptMax: 20))
        let settings = TGAIWriterOptions(proofread: true, emojify: true, language: "ca", tone: tone, prompt: "ignored")
        let answer = try await c.rewriteDraft(input, options: settings, client: c.api)!
        precondition(c.api.calls == ["ai_write"] && c.api.boundOwner == "A")
        let sent = c.api.received
        precondition(sent["account"] == "A" && sent["tone"] == .string(tone.id))
        precondition(sent["proofread"] == true && sent["emojify"] == true && sent["language"] == "ca")
        precondition(sent["prompt"] == "" && sent["formats"] == [[3, 5, "italic", ""]])
        precondition(sent["custom"] == [[1, 2, "123", "😀"]])
        precondition(c.composerText == input.text && c.composerRevision == 0)
        precondition(answer.emoji == [TGDraftEmoji(id: "9007199254740993", alt: "😀", at: 2)])
        precondition(answer.formats.map { $0.start } == [5, 5] && answer.draftFormats?.last?.text == "OK")
        precondition(answer.draftFormats?.last?.argument == "https://t.me/telegram")
        c.composerText = "typed elsewhere"
        let staleBefore = try await c.rewriteDraft(input, options: settings, client: c.api)
        precondition(staleBefore == nil && c.api.calls.count == 1)
        c.applyComposeAI(input, result: answer)
        precondition(c.composerText == "typed elsewhere" && c.store.toast != nil)
        c.composerText = input.text
        c.composerFormats = []
        c.applyComposeAI(input, result: answer)
        precondition(c.composerRevision == 0)
        c.composerFormats = input.formats
        c.composerEmoji = []
        c.applyComposeAI(input, result: answer)
        precondition(c.composerRevision == 0)
        c.composerEmoji = input.emoji
        c.store.locked = true
        c.applyComposeAI(input, result: answer)
        precondition(c.composerRevision == 0)
        c.store.locked = false
        c.api.onResponse = { c.composerText = "new draft" }
        let staleDuring = try await c.rewriteDraft(input, options: settings, client: c.api)
        precondition(staleDuring == nil && c.composerText == "new draft")
        c.composerText = input.text
        c.api.onResponse = { c.store.account = "B" }
        let stale = try await c.rewriteDraft(input, options: settings, client: c.api)
        precondition(stale == nil)
        c.applyComposeAI(input, result: answer)
        precondition(c.composerRevision == 0)
        c.api.onResponse = nil
        c.store.account = "A"
        c.store.revision += 1
        c.applyComposeAI(input, result: answer)
        precondition(c.composerRevision == 0)
        let fresh = c.composeInput(chat)!
        _ = try await c.rewriteDraft(fresh, options: .init(prompt: " Try "), client: c.api)
        precondition(c.api.received["tone"] == "" && c.api.received["prompt"] == "Try")
        let rich = try await c.composeAI(fresh, mode: "translate", language: "en")!
        precondition(c.api.calls.last == "ai_write" && c.api.received["language"] == "en")
        c.applyComposeAI(fresh, result: rich)
        precondition(c.composerRevision == 1 && c.composerFocus == 1)
        precondition(c.composerText == answer.text && c.composerFormats == answer.draftFormats)
        precondition(c.composerEmoji == answer.emoji)
        c.composerFormats = []
        _ = try await c.composeAI(c.composeInput(chat)!, mode: "proofread", language: nil)
        precondition(c.api.calls.last == "ai_write")
        precondition(c.api.received["custom"] == [[1, 2, "9007199254740993", "😀"]])
        c.composerEmoji = []
        _ = try await c.composeAI(c.composeInput(chat)!, mode: "proofread", language: nil)
        precondition(c.api.calls.last == "compose_ai")
        let pieces = TGAIChange.pieces(["text": "😀OK!", "changes": [
            [4, 5, "insert", ""], [2, 4, "replace", "ok"], [1, 2, "delete", ""], [9, 10, "delete", ""]]])
        precondition(pieces.map { $0.text } == ["😀", "ok", " ", "OK", "!"])
        precondition(pieces[1].kind == .removed && pieces[3].kind == .added)
        // A tab switch cannot leak a one-off instruction or style into a different request.
        var editor = TGAIWriterSelection(language: "af")
        precondition(!editor.ready && editor.preference == nil)
        editor.emojify = true
        precondition(editor.ready && editor.preference == TGAIChatStyle(enabled: true, emojify: true))
        editor.composingPrompt = true
        precondition(!editor.ready)
        editor.prompt = " Tone once "
        precondition(editor.ready && editor.options.instructions == "Tone once" && editor.preference == nil)
        editor.tone = tone
        precondition(editor.options.tone == tone && editor.options.instructions == "" && editor.options.language.isEmpty)
        editor.tab = .translate
        precondition(editor.options == TGAIWriterOptions(emojify: true, language: "af"))
        editor.tone = tone
        let persistent = editor.preference!
        let wire = persistent.values(peer: -100000003)
        precondition(wire["tone"] == .string(tone.id) && wire["peer"] == -100000003)
        precondition(wire["language"] == "af" && wire["emojify"] == true && wire["prompt"] == nil)
        precondition(TGAIChatStyle.read(wire) == persistent)
        precondition(TGAIChatStyle.read([:]) == nil)
        var restored = TGAIWriterSelection()
        restored.restore(persistent, tones: [tone])
        precondition(restored.tab == .translate && restored.options == editor.options)
        editor.tab = .proofread
        precondition(editor.options == TGAIWriterOptions(proofread: true))
        editor.tab = .style
        precondition(editor.tone == tone && !editor.usesPrompt)
        let off = TGAIChatStyle(enabled: false)
        precondition(off.values(peer: 42) == ["peer":42,"enabled":false])
        restored = TGAIWriterSelection()
        restored.restore(TGAIChatStyle(enabled: true, tone: "id:gone"), tones: [])
        precondition(restored.tab == .style && restored.tone == nil && restored.preference == nil)
        let transient = TGAITone(["key":"id:9", "link":"https://t.me/addstyle/Pirate", "title":"Pirate"])!
        restored.tone = transient
        precondition(restored.ready && restored.preference == nil)
        restored = TGAIWriterSelection()
        restored.restore(TGAIChatStyle(enabled: true, tone: "slug:pirate"), tones: [transient])
        precondition(restored.tone == transient)
        let languages = TGAIWriterLanguage.list([("es", "Español"), ("en", "English"), ("de", "Deutsch")], language: "es")
        precondition(!languages.contains { $0.id == "de" })
        precondition(languages.contains { $0.id == "af" && $0.name.hasPrefix("afri") })
        precondition(Set(languages.map { $0.id }).count == languages.count)

        let d = TGConversation(), active = d.composeInput(chat)!
        let session = TGAIWriterSession(store: d.store, conversation: d, input: active, modern: true)
        let target = TGAIWriterTarget(d)!
        var closed = 0
        d.replyTo = 8
        let changedReply = try await session.accept(answer, target: target, sendNow: true) { closed += 1 }
        precondition(!changedReply && d.api.calls.isEmpty && closed == 0)
        d.replyTo = nil
        d.api.onResponse = { d.attachments.append(.init(key: "new")) }
        let changedFiles = try await session.accept(answer, target: target, sendNow: true) { closed += 1 }
        precondition(!changedFiles && d.submitted == 0 && closed == 0 && d.composerText == active.text)
        d.attachments = []
        d.api.onResponse = { d.composerText = "newer" }
        let changedDraft = try await session.accept(answer, target: target, sendNow: true) { closed += 1 }
        precondition(!changedDraft && d.submitted == 0 && closed == 0 && d.composerText == "newer")
        d.composerText = active.text
        d.api.onResponse = { d.store.account = "B" }
        do {
            _ = try await session.accept(answer, target: target, sendNow: true) { closed += 1 }
            preconditionFailure("An account switch must cancel the acceptance")
        } catch is CancellationError {}
        precondition(d.submitted == 0 && closed == 0 && d.composerText == active.text)
        d.store.account = "A"
        d.api.onResponse = nil
        d.api.calls = []
        let justApplied = try await session.accept(answer, target: target, sendNow: false) { closed += 1 }
        precondition(justApplied && d.api.calls == ["ai_tone"] && d.submitted == 0 && closed == 1)
        precondition(d.api.received["action"] == "applied")
        d.api.calls = []
        precondition(d.composerText == answer.text && d.composerFormats == answer.draftFormats)
        let active2 = d.composeInput(chat)!
        let classic = TGAIWriterSession(store: d.store, conversation: d, input: active2, modern: false)
        let sentNow = try await classic.accept(answer, target: target, sendNow: true) { closed += 1 }
        precondition(sentNow && d.submitted == 1 && closed == 2 && d.api.calls == ["ai_tone"])
        precondition(d.api.received["action"] == "applied" && d.api.received["account"] == "A")
        precondition(d.api.received["values"] == ["peer":42, "text":.string(answer.text)])

        // File captions use sendFiles and must not register the next text-only send as already processed.
        d.api.calls = []
        d.attachments = [.init(key: "a")]
        let withFiles = TGAIWriterTarget(d)!
        d.photoCaptions = ["a":"changed"]
        precondition(!withFiles.canSend(d))
        d.photoCaptions = [:]
        let sentFiles = try await classic.accept(answer, target: withFiles, sendNow: true) { closed += 1 }
        precondition(sentFiles && d.api.calls.isEmpty && d.submitted == 2 && closed == 3)
        d.attachments = []
        d.scheduledEditing = 88
        precondition(!target.canSend(d))
        d.scheduledEditing = nil
        d.canWrite = false
        precondition(!target.canSend(d))

        // A cloud action may clear only the same unchanged draft and only once.
        let tools = TGConversation()
        tools.insertBot("test_bot")
        precondition(tools.composerText == "@test_bot 😀😀 ok" && tools.api.calls.isEmpty)
        let before = tools.composeInput(chat)!
        tools.unsupportedDraft = true
        tools.completePanel(before, reply:nil, response:["sent":true])
        tools.unsupportedDraft = false
        tools.completePanel(before, reply:nil, response:["sent":false])
        tools.replyTo = 14
        tools.completePanel(before, reply:nil, response:["sent":true])
        tools.replyTo = nil
        tools.composerText = "revised"
        tools.completePanel(before, reply:nil, response:["sent":true])
        precondition(tools.saved == 0 && tools.composerText == "revised")
        let current = tools.composeInput(chat)!
        tools.completePanel(current, reply:nil, response:["sent":true])
        tools.completePanel(current, reply:nil, response:["sent":true])
        precondition(tools.saved == 1 && tools.superseded == 1 && tools.composerText == "")
        precondition(tools.composerFormats.isEmpty && tools.composerEmoji.isEmpty)
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'ai_writer'
            subprocess.run(['swiftc', '-swift-version', '6', '-parse-as-library', '-', '-o', exe],
                           input=program, text=True, check=True)
            subprocess.run([exe], check=True)
