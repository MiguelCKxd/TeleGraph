"""Translation target choice in the shared iPhone/iPad native screens."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


def source(name):
    return (APP / (name + ".swift")).read_text()


def section(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


class TranslationTargetApple(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Swift 6")
    def test_choice_routes_and_atomic_write(self):
        client = (APP.parent / 'TGClient.swift').read_text()
        settings = source("TGSettings")
        tools = source("TGMessageTools")
        program = (client[:client.index("public enum TGClientError:")] +
                   section(settings, 'public struct TGSettingOption:', '/// This choice belongs') +
                   section(tools, 'struct TGTranslationTarget:', '/// A sheet raised') +
                   'struct TGMessageTool {\n' +
                   section(tools, '    static let languages:', '\n}') + '\n}\n' +
                   r"""
enum TGSettingRow {
    case choice(key: String, label: String, value: String, options: [TGSettingOption], numeric: Bool = false)
    case other
}
struct TGSettingSection { let title: String; let rows: [TGSettingRow] }
enum Sheet { case choose(TGSettingRow), tabOrder }
struct Conversation { var translationLanguages = TGMessageTool.languages }
struct Store { let conversation = Conversation() }
@MainActor final class Harness {
    let store = Store()
    var look: JSONValue = [:]
    var writes = [JSONValue]()
    var sheet: Sheet?
    var unlocked = true
    let languages = [
        TGSettingOption(value: "es-419", label: "ES"),
        TGSettingOption(value: "de", label: "DE"),
        TGSettingOption(value: "ca-valencia", label: "CA"),
        TGSettingOption(value: "fil", label: "Filipino"),
        TGSettingOption(value: "fil_PH", label: "PH"),
        TGSettingOption(value: "nb", label: "Norsk Bokmål"),
    ]
    func current() -> Bool { unlocked }
    func t(_ text: String) -> String { text }
    func show(_ item: Sheet) { sheet = item }
    func saveLook(_ changes: JSONValue) async { writes.append(changes) }
    func set(_ key: String, _ value: JSONValue) async { writes.append(.object([key:value])) }
""" + section(settings, '    private var translation: TGTranslationTarget', '    private func chats()') +
                   section(settings, '    func choose(_ row: TGSettingRow', '    /// A number typed') +
                   r"""
    func run() async {
        let first = translationSettings()
        precondition(first.rows.count == 2)
        guard case let .choice(key, title, scope, scopes, _) = first.rows[1] else { preconditionFailure() }
        precondition(key == "p:translation_scope" && title == "Automatic translation" && scope == "all")
        precondition(scopes.map(\.value) == ["all", "sent", "received"])
        guard case let .choice(_, _, value, choices, _) = first.rows[0] else { preconditionFailure() }
        precondition(value == "ask" && choices.map(\.value) == ["ask","auto","fixed"])
        await choose(first.rows[0], choices[2])
        guard case let .choose(row) = sheet, case let .choice(_, _, current, list, _) = row else { preconditionFailure() }
        precondition(writes.isEmpty && current.isEmpty)
        let codes = list.map(\.value)
        precondition(Set(codes).count == codes.count && !codes.contains("de") && codes.contains("nb"))
        precondition(codes.contains("fil") && !codes.contains("es-419") && !codes.contains("ca-valencia"))
        sheet = nil // Cancel on the language page saves neither field.
        precondition(writes.isEmpty && translation.mode == .ask)
        let filipino = list.first { $0.value == "fil" }!
        await choose(row, filipino)
        let changes: JSONValue = ["translation_mode":"fixed", "translation_language":"fil"]
        precondition(writes == [.object(["presentation_changes":changes])])
        look = .object(["presentation":changes])
        let fixed = translationSettings()
        precondition(fixed.rows.count == 3 && translation.resolve(appLanguage:"fr") == "fil")
        await choose(fixed.rows[1], filipino)
        precondition(writes.count == 1)
        await choose(fixed.rows[0], choices[1])
        precondition(writes.last == ["p:translation_mode":"auto"])
        unlocked = false
        await choose(fixed.rows[0], choices[0])
        precondition(writes.count == 2)
        unlocked = true
        await choose(fixed.rows[2], scopes[1])
        precondition(writes.last == ["p:translation_scope":"sent"])
        precondition(TGTranslationTarget(["translation_scope":"unknown"]).scope == .all)
        for scope in [TGTranslationTarget.Scope.all, .sent, .received] {
            let choice = TGTranslationTarget(["translation_scope":.string(scope.rawValue)])
            precondition(choice.scope.includes(outgoing: true) == (scope != .received))
            precondition(choice.scope.includes(outgoing: false) == (scope != .sent))
        }
    }
}
@main struct Run {
    @MainActor static func main() async {
        precondition(TGTranslationTarget().resolve(appLanguage:"es") == nil)
        for invalid: JSONValue in [["translation_mode":"invalid"], ["translation_mode":"fixed","translation_language":"de"],
                                  ["translation_mode":"fixed","translation_language":"123"], ["translation_mode":"fixed"]] {
            precondition(TGTranslationTarget(invalid).resolve(appLanguage:"en") == nil)
        }
        let auto = TGTranslationTarget(["translation_mode":"auto","translation_language":"pl"])
        for (locale,expected) in [("oc-aran","ca"), ("an","es"), ("ca-valencia","ca"), ("zh-Hans","zh"),
                                  ("es_X_chileno","es"), ("pt-BR","pt"), ("fil","fil"), ("","en")] {
            precondition(auto.resolve(appLanguage:locale) == expected)
        }
        await Harness().run()
    }
}
""")
        with tempfile.TemporaryDirectory() as working:
            folder = Path(working)
            (folder / 'run.swift').write_text(program)
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', 'run.swift', '-o', 'run'],
                           cwd=folder, check=True, timeout=90)
            subprocess.run(['./run'], cwd=folder, check=True, timeout=10)

    def test_explicit_activation_and_cancel_paths(self):
        self.assertIn("conversation.preferredTranslation", source("TGMessageMenu"))
        self.assertIn("conversation.tool = .languages(shown)", source("TGMessageMenu"))
        self.assertIn("!secret && !message.service", source("TGMessageMenu"))
        tools = source("TGSecretExport").split('if inChat, chat.kind != "secret"', 1)[1]
        self.assertLess(tools.index("open.translateChat(nil)"), tools.index("open.preferredTranslation"))
        self.assertIn("open.tool = .chatLanguages", tools)
        self.assertIn('Request(mode: "translate", language: target)', source("TGCompose"))
        ai = section(source("TGAIWriter"), "private var tabSelection:", "private var tabs:")
        self.assertIn("conversation.preferredTranslation", ai)
        self.assertIn("else { sheet = .languages }", ai)
        self.assertIn("return", ai.split("else { sheet = .languages }", 1)[1].split("changed()", 1)[0])
        news = section(source("TGNewsViews"), 'store.t("Translate posts")', 'if !preferences.language.isEmpty')
        self.assertIn('if !enabled { update("translate_to", .string("")) }', news)
        self.assertIn("store.conversation.preferredTranslation", news)
        self.assertIn("page = .language", news)
