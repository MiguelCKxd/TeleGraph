"""Run Swift's live chat filter with fake delayed automatic translation replies."""
from pathlib import Path
import tempfile
import shutil
import subprocess
import unittest

APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


def snippet(file, start, end):
    source = (APP / (file + '.swift')).read_text(encoding='utf-8')
    return source[source.index(start):source.index(end, source.index(start))]


class TranslationScope(unittest.TestCase):
    def test_scope_applies_to_the_open_conversation_only(self):
        chat = (APP / 'TGConversation.swift').read_text(encoding='utf-8')
        self.assertIn(r'store.$theme.map(\.presentation.translation.scope).removeDuplicates()', chat)
        manual = snippet('TGConversation', 'public func translate(_ message:', '// MARK: phase 3l:')
        self.assertNotIn('translationScope', manual)
        self.assertNotIn('translationScope', (APP / 'TGNews.swift').read_text(encoding='utf-8'))
        self.assertNotIn('setChatTranslation', snippet(
            'TGConversation', 'private func changeTranslationScope', 'public func translateChat('))

    @unittest.skipUnless(shutil.which('swiftc'), 'Swift required')
    def test_cached_responses_edits_paging_comments_and_cancelled_requests(self):
        code = 'import Foundation\n' + snippet('../TGClient', 'public enum JSONValue:', 'public enum TGClientError')
        code += snippet('TGSettings', 'public struct TGSettingOption:', '/// This choice belongs')
        code += snippet('TGMessageTools', 'struct TGTranslationTarget:', '/// A sheet raised')
        code += r'''
public struct TGFormat: Hashable, Sendable {
    static func list(_ value: JSONValue?) -> [TGFormat] { [] }
}
public struct TGMessage {
    let id: Int64
    var out: Bool
    var body = "words"
    var service = false
}
''' + snippet('TGConversation', 'public struct TGTranslation:', 'public enum TGChatLine:') + '''
@MainActor final class Harness {
    struct Discussion { var root: Int64 }
    var peer: Int64? = 27, topic: Int64?, discussion: Discussion?
    var awaitingThread = false, account = "test", place = 7
    var translatingTo: String?
    var translated: [Int64: TGTranslation] = [:]
    var originals: Set<Int64> = []
    var translating: Task<Void, Never>?
    var translationScope = TGTranslationTarget.Scope.all
    var messages = [TGMessage(id:1,out:false), TGMessage(id:2,out:true),
                    TGMessage(id:3,out:true,body:"  "), TGMessage(id:4,out:false,service:true)]
    var toast: String?
    var store: Harness { self }
    var api: Harness { self }
    var calls: [[Int64]] = []
    var roots: [Int64?] = []
    var intercept: (() -> Void)?
    func current(_ p: Int64, _ owner: String, place: Int) -> Bool {
        p == peer && account == owner && place == self.place
    }
    func failureText(_ error: Error) -> String? { "failure" }
    static func number(_ n: Int64) -> JSONValue { .number(Double(n)) }
    func message(_ id: Int64) -> TGMessage? { messages.first { $0.id == id } }
    func translate(peer: JSONValue, ids: JSONValue, language: JSONValue, chat: JSONValue,
                   threadRoot: JSONValue?) async throws -> JSONValue {
        precondition(chat.bool == true && language.string == "en")
        let requested = ids.array!.compactMap { $0.int }
        calls.append(requested)
        roots.append(threadRoot?.int)
        intercept?()
        await Task.yield()
        let value: JSONValue = ["text":.string("translated-" + String(calls.count))]
        return .object(Dictionary(uniqueKeysWithValues: requested.map { (String($0), value) }))
    }
''' + snippet('TGConversation', '    public func translation(_ message:', '    /// «Traducción automática (Premium)»: the chat') + snippet(
            'TGConversation', '    public func toggleOriginal(', '    /// «Summarize with Telegram AI»') + r'''
    func run() async {
        changeTranslationScope(.sent)
        precondition(translating == nil && translatingTo == nil && calls.isEmpty)
        let page: JSONValue = ["translate":"en", "translated":["1":["text":"in"],"2":["text":"out"],"4":["text":"service"]]]
        adoptTranslation(page, fresh:true)
        precondition(translated.count == 1 && translation(messages[1])?.text == "out")
        toggleOriginal(1)
        toggleOriginal(2)
        precondition(originals == [2])
        discussion = Discussion(root:77)
        changeTranslationScope(.received)
        precondition(translated.isEmpty && originals.isEmpty)
        // Simulate the transport delivering the old batch after two preference changes.
        intercept = {
            self.intercept = nil
            self.changeTranslationScope(.sent)
            self.changeTranslationScope(.received)
        }
        await translating?.value
        precondition(translated.isEmpty)
        await translating?.value
        precondition(calls == [[1],[1]] && roots == [77,77] && translation(messages[0])?.text == "translated-2")
        adoptTranslation(page)
        precondition(translated.count == 1 && translated[2] == nil)
        changeTranslationScope(.all)
        await translating?.value
        precondition(calls.last == [2])
        let edited = TGMessage(id:2,out:true,body:"updated")
        retranslate([edited])
        messages[1] = edited
        precondition(translation(edited) == nil)
        translating?.cancel()
        translating = nil
        for n in 5...130 { messages.append(TGMessage(id:Int64(n),out:n % 2 == 0)) }
        changeTranslationScope(.sent)
        await translating?.value
        await translating?.value
        precondition(calls.suffix(2).map(\.count) == [60,4])
        precondition(calls.suffix(2).flatMap { $0 }.allSatisfy { $0 % 2 == 0 })
        adoptTranslation(["translate":.null], fresh:true)
        changeTranslationScope(.received)
        precondition(translated.isEmpty && translating == nil && translatingTo == nil)
    }
}
@main struct Tests { @MainActor static func main() async { await Harness().run() } }
'''
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'Scope.swift'
            binary = Path(work) / 'scope'
            source.write_text(code, encoding='utf-8')
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', source, '-o', binary],
                           check=True, timeout=90)
            subprocess.run([binary], check=True, timeout=15)
