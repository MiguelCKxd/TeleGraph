"""iOS News. Run the account model and its generated calls against a local Swift transport."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

IOS = Path(__file__).resolve().parents[1] / 'native/ios'


def section(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]


class NewsIOS(unittest.TestCase):
    def test_shared_previews_settings_and_protected_posts(self):
        source = (IOS / 'App/TGNewsViews.swift').read_text()
        self.assertIn('TGNewsSettingsScreen(store: store, news: news, modern: modern)', source)
        self.assertIn('TGNewsSettingsScreen(store: store, news: TGNews.feed(store), modern: modern)',
                      (IOS / 'App/TGSettingsViews.swift').read_text())
        self.assertIn('if post.protected { message }', source)
        self.assertIn('if !post.protected {', source)
        self.assertIn('.updating($pinching)', source)
        self.assertIn('.allowsHitTesting(!pinching)', source)
        self.assertIn('guard canOpen else { return }', source)
        self.assertIn('guard canOpen, let request = news.viewer(post)', source)
        preview = section(source, 'private struct TGNewsPeek:', 'private struct TGNewsUndo:')
        self.assertIn('await news.preview(post)', preview)
        self.assertNotIn('conversation', preview)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift')
    def test_account_paging_feedback_and_settings(self):
        client = (IOS / 'TGClient.swift').read_text()
        api = (IOS / 'Generated/TGAPI.swift').read_text()
        feed = (IOS / 'App/TGNews.swift').read_text()
        calls = ''.join(section(api, '    func news' + method + '(', '\n    }') + '\n    }\n'
                        for method in ('Action', 'Hidden', 'Kept', 'Page', 'Preview', 'Settings', 'Update'))
        program = '''
import Combine
import Foundation
''' + section(client, 'public enum JSONValue:', 'public enum TGClientError') + '''
struct TGSettingQuestion {}
enum TGHaptics { static func select() {} }
enum TGStage { case loading, ready }
@MainActor final class TGStore {
    let client = TGClient()
    var account: String? = "A"
    var stage = TGStage.ready
    var locked = false
    var toast: String?
    func t(_ key: String) -> String { key }
    func failureText(_ error: Error, or fallback: String = "Error") -> String? { fallback }
}
@MainActor final class TGClient {
    var boundOwner: String?
    var pages: [[String: JSONValue]] = []
    var actions: [String] = []
    var changes: [JSONValue] = []
    var fail = false
    var onSettings: (() -> Void)?
    var duringSave: (() async -> Void)?
    let first: JSONValue = ["peer": -101, "id": 6, "unread": true, "text": "First"]
    let second: JSONValue = ["peer": -101, "id": 7, "url": "https://a@b", "protected": true,
                             "preview_safe": true, "can_share": true]
    let third: JSONValue = ["peer": -102, "id": 6, "text": "Other"]
    func bound(to owner: String) -> TGClient { boundOwner = owner; return self }
    func call(_ method: String, _ params: [String: JSONValue]) async throws -> JSONValue {
        precondition(params["account"] == "A" && boundOwner == "A")
        switch method {
        case "news_kept": return ["rows": [["peer": -999, "id": 2]]]
        case "news_settings":
            onSettings?()
            return ["section": "added", "expanded": true, "translate_to": "es", "skip_languages": ["en"],
                    "categories": [["id": 9, "title": "Travel"]], "selected": [9], "folder_ids": [2],
                    "folders": [["id": 2, "title": "Work"]]]
        case "news_update":
            let change = params["changes"]!
            changes.append(change)
            if let callback = duringSave { duringSave = nil; await callback() }
            if fail { throw URLError(.notConnectedToInternet) }
            return change
        case "news_page":
            pages.append(params)
            if params["query"] == "find" { return ["status": "ok", "rows": [third]] }
            return ["status": "ok", "rows": [first, second, first, third], "interests_at": 1,
                    "sponsored": [["id": "p"]], "ad_policy": ["first_after_posts": 1]]
        case "news_action":
            actions.append(params["action"]!.string!)
            return true
        case "news_preview":
            precondition(params["peer"] == -101 && params["id"] == 6)
            return ["rows": [first, third, second]]
        case "news_hidden":
            if params["offset"] == "" { return ["channels": [["peer": -101]], "next": "1"] }
            return ["channels": [["peer": -101], ["peer": -102]], "next": "1"]
        default: fatalError(method)
        }
    }
''' + calls + '''
}
''' + section(feed, 'public struct TGNewsPost:', '    var viewable:') + section(
            feed, '    var photo:', '    func share(') + section(feed, '    func readAll()', '    func openLink(') + r'''
}
@main struct Check {
    @MainActor static func main() async {
        let store = TGStore(), api = store.client
        let news = TGNews.feed(store)
        await news.start()
        precondition(news.page.items.map(\.id) == ["-101/6", "adp", "-101/7", "-102/6"])
        precondition(news.page.interestAnchor == nil && news.options.selected == [9])
        await news.search("oth")
        precondition(news.page.items.map(\.id) == ["-102/6"] && api.pages.count == 1)
        await news.search("")
        api.duringSave = { await news.choose("added") }
        await news.choose("for_you")
        precondition(news.section == "added" && api.changes == [["section": "for_you"], ["section": "added"]])
        api.fail = true
        await news.choose("for_you")
        precondition(news.section == "for_you" && !news.saving)
        await news.refresh()
        precondition(api.pages.last?["refresh"] == true && news.page.interestAnchor == "-101/7")
        await news.update(["expanded": false])
        precondition(news.options.expanded && news.section == "for_you")
        api.fail = false
        await news.update(["expanded": false])
        precondition(!news.options.expanded && news.options.folders.first?.id == 2 && news.options.selected == [9])
        await news.search(" find ")
        precondition(news.page.items.map(\.id) == ["-102/6"] && api.pages.last?["query"] == "find")
        await news.search("")
        precondition(news.page.items.count == 4 && news.pages["search"] == nil)
        let post = TGNewsPost(api.first)!
        let recent = await news.preview(post)
        precondition(recent.map(\.id) == [6, 7] && recent.last?.url == nil && recent.last?.protected == true)
        precondition(recent.last?.canShare == false && recent.last?.previewSafe == false)
        news.less(post)
        news.undo()
        precondition(news.pending == nil && api.actions.isEmpty && news.page.items.count == 4)
        news.less(post)
        news.commitHide(channel: true)
        for _ in 0..<20 where api.actions.isEmpty { await Task.yield() }
        precondition(news.page.items.map(\.id) == ["adp", "-102/6"] && api.actions == ["hide_channel"])
        await news.choose("added")
        precondition(news.page.items.map(\.id) == ["adp", "-102/6"])
        await news.choose("for_you")
        await news.loadHidden(query: "")
        await news.loadHidden(query: "", more: true)
        precondition(news.hidden.map(\.id) == [-101, -102] && news.nextHidden.isEmpty)
        await news.unhide(news.hidden[0])
        precondition(news.hidden.map(\.id) == [-102] && api.actions.last == "show_channel")
        precondition(news.page.items.count == 4)
        news.readAll()
        for _ in 0..<20 where api.actions.last != "read_all" { await Task.yield() }
        guard case .post(let row) = news.page.items[0] else { fatalError() }
        precondition(!row.unread)
        await news.update(["selected": []])
        precondition(news.options.selected.isEmpty && news.options.interests.map(\.id) == [9])
        news.receiveSettings(["section": "added", "expanded": true, "skip_languages": ["de", "es"]])
        precondition(news.options.expanded && news.options.skipped == ["de", "es"] && news.section == "added")
        precondition(news.pages["for_you"] == nil && news.options.language == "es")
        news.receiveSettings(["section": "for_you", "expanded": false, "include_archived": false])
        precondition(!news.options.includeArchived && news.options.folderIDs == [2] && news.section == "for_you")
        store.openNewsSettings()
        precondition(news.showSettings)
        api.onSettings = { store.account = "B" }
        await news.settings(details: true)
        let other = TGNews.feed(store)
        precondition(!news.options.expanded && !other.showSettings && other.page.items.isEmpty)
        let count = api.changes.count
        await news.choose("added")
        precondition(api.changes.count == count && news.section == "for_you")
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'news'
            subprocess.run(['swiftc', '-swift-version', '6', '-parse-as-library', '-', '-o', exe],
                           input=program, text=True, check=True)
            subprocess.run([exe], check=True)
