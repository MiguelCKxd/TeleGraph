"""Exercise the actual iOS picker model against a synthetic directory, without a Telegram session."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


IOS = Path(__file__).resolve().parents[1] / 'native/ios'


@unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift and Combine')
class StickerKeyboard(unittest.TestCase):
    def test_sections_search_reactions_and_account_boundaries(self):
        client = (IOS / 'TGClient.swift').read_text()
        picker = (IOS / 'App/TGStickers.swift').read_text()
        source = 'import Combine\n' + client[:client.index('public enum TGClientError')]
        source += picker[picker.index('extension TGStickerDoc {'):picker.index('/// A custom emoji in the composer')]
        source += picker[picker.index('/// What the picker'):picker.index('/// A sticker\'s or custom emoji\'s picture')]
        source += r"""
enum TGReaction {
    static func isCustom(_ id: String) -> Bool { Int64(id) != nil }
}
enum TGClientError: Error { case core(String) }
@MainActor public final class TGStore {
    let client = TGClient()
    var account: String? = "A"
    var locked = false
    func t(_ value: String) -> String { value }
}
@MainActor final class TGClient {
    var calls: [String] = []
    var directory: JSONValue {
        var items = (0..<200).map { index in
            JSONValue.object(["id": .string(String(index)), "count": 100, "cover": .string("pack_\(index)_22"),
                              "short_name": "demo", "hash": "9223372036854775807"])
        }
        items.append(items[1])
        return .array(items)
    }
    func bound(to id: String) -> Self {
        precondition(id == "A")
        return self
    }
    func stickerPacks(custom: JSONValue?) async throws -> JSONValue { directory }
    func stickerDocuments(pack: JSONValue?) async throws -> JSONValue {
        let name = pack?.string ?? "recent"
        calls.append(name)
        try await Task.sleep(for: .milliseconds(5))
        if name == "recent_emoji" {
            return [["emoji":"👍", "standard":true], ["emoji":"❌", "standard":true], ["id":"9000", "emoji":"🐕"]]
        }
        return [["id":"8000","emoji":"🐯"], ["id":"8000","emoji":"🐯"]]
    }
    func stickerSearch(query: JSONValue, custom: JSONValue, offset: JSONValue?) async throws -> JSONValue {
        ["packs": [directory[17]!], "documents": [["id":"9999", "emoji":"⭐️"]]]
    }
    func call(_ method: String, _ params: [String: JSONValue]) async throws -> JSONValue {
        precondition(method == "sticker_manage")
        precondition(params["action"] == "clear_recent" && params["account"] == "A" && params["custom"] == false)
        calls.append("clear_recent")
        return ["ok":true]
    }
}
@main struct Test {
    @MainActor static func main() async throws {
        let store = TGStore()
        let picker = TGStickerPicker(store: store, custom: false, continuous: true)
        await picker.start()
        precondition(picker.choices.count == 202 && store.client.calls.isEmpty)
        let first = picker.choices[2]
        guard case .pack(let pack) = first else { fatalError() }
        precondition(picker.cover(pack) == "pack_0_22" && pack.shortName == "demo")
        precondition(pack.hashKey == "9223372036854775807")
        async let a = picker.section(first)
        async let b = picker.section(first)
        let (one, other) = await (a,b)
        precondition(one?.count == 1 && one == other && one?.first?.docID == "8000")
        _ = await picker.section(first)
        precondition(store.client.calls == ["0"])
        try await picker.clearRecent()
        _ = await picker.section(first)
        precondition(store.client.calls == ["0", "clear_recent", "0"])
        picker.search("stale")
        await picker.show(custom: true)
        try await Task.sleep(for: .milliseconds(400))
        precondition(picker.query.isEmpty && picker.choices.first == .recentEmoji && picker.choices.count == 201)
        picker.search("⭐️")
        try await Task.sleep(for: .milliseconds(400))
        precondition(picker.choices.count == 2 && picker.choices.first == .results)
        precondition(picker.documents.first?.docID == "9999")
        await picker.show(custom: false, gifs: true)
        precondition(picker.gifs && picker.choices.isEmpty && store.client.calls.last == "gifs")
        let react = TGStickerPicker(store: store, custom: true, reactions: [.init(reaction:"👍")], continuous:true)
        await react.start()
        let filtered = await react.section(.recentEmoji)
        precondition(filtered?.map(\.emoji) == ["👍","🐕"])
        let before = store.client.calls
        store.account = "B"
        try await picker.clearRecent()
        let stale = await react.section(first)
        precondition(stale == nil && before == store.client.calls)
        store.account = "A"
        let legacy = TGStickerPicker(store: store, custom: false)
        await legacy.start()
        precondition(legacy.documents.first?.docID == "8000")
    }
}
"""
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'keyboard'
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', '-', '-o', exe],
                           input=source, text=True, check=True)
            subprocess.run([exe], check=True)
