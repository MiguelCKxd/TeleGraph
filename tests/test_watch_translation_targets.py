"""Run the watchOS translation planner and request loop against a synthetic engine."""
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest import TestCase, skipUnless

SOURCE = Path(__file__).resolve().parents[1] / 'watch/TGASCIIWatch'


@skipUnless(shutil.which('swiftc'), 'Requires Swift')
class WatchTranslation(TestCase):
    def test_watchos_prompt_target_paging_and_stale_answers(self):
        views = (SOURCE / 'Views.swift').read_text()
        phone = (SOURCE / 'Phone.swift').read_text()
        code = '''import Foundation
enum WatchStrings {
    static let table = ["de": 1, "ca": 2, "zh-Hans": 3, "zh-Hant": 4, "an": 5, "oc-aran": 6, "ja": 7]
}
struct Look: Decodable {
    var translation_mode: String?
    var translation_language: String?
}
func L(_ es: String, _ en: String) -> String { en }
enum PhoneError { static func isCancellation(_ error: Error) -> Bool { false } }
''' + phone[phone.index('struct MessageItem:'):phone.index('struct WatchReadDetails:')] + '''
''' + views[views.index('enum WatchTranslationLanguage'):views.index('private struct TranslationPicker:')] + '''
private final class Fake {
    var owner = "owner"
    var batches = [Int]()
    var chat: Fake { self }
    var account: String? { owner }
    var topic: Int? = nil
    var engine: Fake { self }
    let isSecret = false
    var appearance: Fake { self }
    var look = Look()
    var messages = [MessageItem]()
    var translationScope: TranslationScope {
        TranslationScope(owner: owner, peer: 5, topic: nil, own: false, accountChanges: 0)
    }
    var translationJob: TranslationPlan?
    var translationPrompt: TranslationPlan?
    var translating: Bool { translationJob != nil }
    var translations = [String:String]()
    var problem: String?
    var changeOwner = false
    func request(_ op: String, topic: Int?, parameters: [String:Any]) -> [String:Any] {
        precondition(op == "translate")
        return parameters
    }
    func request(_ args: [String: Any], as type: [String: String].Type) async throws -> [String: String] {
        precondition(args["language"] as? String == "ja")
        precondition(args["chat"] as? Bool == true)
        let ids = args["ids"] as! [Int64]
        precondition(ids.count <= 25 && ids.count > 0)
        batches.append(ids.count)
        if changeOwner { owner = "replacement" }
        return Dictionary(uniqueKeysWithValues: (ids + [999]).map { (String($0), "sample") })
    }
''' + views[views.index('    private func requestTranslation('):views.index('    func loadSecretInfo()')] + '''
    func exercise() async {
        let options = WatchTranslationLanguage.options(Locale(identifier: "es"))
        precondition(Set(options.map { $0.code }) == ["es", "en", "ja", "ca", "zh"])
        precondition(options.allSatisfy { !$0.title.isEmpty })
        look = try! JSONDecoder().decode(Look.self, from: Data("{}".utf8))
        messages = (1...51).map { MessageItem(id: Int64($0), sender: "Test", text: "Hello",
                                                 time: "", out: false, translatable: true) }
        messages.append(MessageItem(id: 55, sender: "Test", text: "locked",
                                    time: "", out: false, translatable: nil, protected: true))
        requestTranslation([messages[0]])
        precondition(translationPrompt?.chatMode == false && translationJob == nil)
        translationPrompt = nil
        for mode in ["ask", "unknown", "fixed"] {
            look = Look(translation_mode: mode, translation_language: mode == "fixed" ? "de" : "ja")
            requestTranslation(messages, chatMode: true)
            precondition(translationPrompt?.source.count == 51 && translationJob == nil)
            translationPrompt = nil
        }
        look = Look(translation_mode: "fixed", translation_language: "ja")
        requestTranslation(messages, chatMode: true)
        await translate(translationJob!)
        precondition(batches == [25, 25, 1] && translations.count == 51)
        precondition(translations["999"] == nil && translations["55"] == nil)
        precondition(translationJob == nil && problem == nil)
        look = Look(translation_mode: "auto", translation_language: "ja")
        batches = []
        translations = [:]
        changeOwner = true
        requestTranslation(messages, chatMode: true)
        await translate(translationJob!)
        precondition(batches == [25] && translations.isEmpty && translationJob == nil)
    }
}
@main struct Main { static func main() async { await Fake().exercise() } }
'''
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'targets.swift'
            path.write_text(code)
            output = path.with_suffix('')
            subprocess.run(['swiftc', '-parse-as-library', str(path), '-o', str(output)], check=True)
            subprocess.run([str(output)], check=True)
