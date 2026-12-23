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
        self.assertIn('.task(id: store.revision)', source)
        self.assertIn('guard theme.presentation.newsPeerColors else', source)
        self.assertEqual(source.count('newsChannelStyle(news, post, theme)'), 2)
        self.assertIn('if !post.protected {', source)
        self.assertIn('.updating($pinching)', source)
        self.assertIn('.allowsHitTesting(!pinching)', source)
        self.assertIn('guard canOpen else { return }', source)
        self.assertIn('guard canOpen, let request = news.viewer(post)', source)
        preview = section(source, 'private struct TGNewsPeek:', 'private struct TGNewsUndo:')
        self.assertIn('await news.preview(post)', preview)
        self.assertNotIn('conversation', preview)

    def test_format_transition_keeps_the_same_post_contents(self):
        source = (IOS / 'App/TGNewsViews.swift').read_text()
        feed = section(source, 'private struct TGNewsFeed:', 'private struct TGNewsAdWatch:')
        self.assertIn('guard !theme.reduceMotion else { return nil }', feed)
        self.assertIn('.onChange(of: compact, initial: true)', feed)
        self.assertIn('reading.remember(section: news.section, page: page)', feed)
        self.assertIn('reading.restore(news, motion: formatMotion)', feed)
        self.assertIn('page.items == anchor.page.items', source)
        self.assertIn('setExpanded(true, at: value.startLocation.y)', feed)
        self.assertIn('setExpanded(false, at: value.startLocation.y)', feed)
        self.assertNotIn('.id(compact)', feed)
        row = section(source, 'private struct TGNewsPostRow:', 'private struct TGNewsExcerpt:')
        self.assertIn('AnyLayout(HStackLayout', row)
        self.assertIn('AnyLayout(VStackLayout', row)
        self.assertEqual(row.count('TGChatAvatar('), 1)
        self.assertEqual(row.count('Text(name)'), 1)
        self.assertEqual(row.count('TGNewsImage('), 1)
        self.assertIn('Text(compact ? snippet : text)', row)
        self.assertIn('.lineLimit(compact ? 3 : nil)', row)
        self.assertIn('if compact || complete || text.isEmpty', row)
        excerpt = section(source, 'private struct TGNewsExcerpt:', 'private struct TGNewsExcerptLayout:')
        self.assertIn('.lineLimit(10)', excerpt)
        self.assertIn('.lineLimit(11)', excerpt)
        self.assertIn('ViewThatFits(in: .vertical)', excerpt)
        self.assertNotIn('if !compact, !post.original', row)
        self.assertIn('if !post.original.isEmpty, post.original != post.text', row)
        self.assertLess(row.index('Button(action: open) { Color.clear'), row.index('original.toggle()'))

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swift'), 'Requires Swift')
    def test_format_anchor_selects_and_retains_a_visible_post(self):
        source = (IOS / 'App/TGNewsViews.swift').read_text()
        program = 'import CoreGraphics\n' + section(source, 'private enum TGNewsAnchor {', '\n}\n') + '''
}
func row(_ top: CGFloat, _ height: CGFloat) -> CGRect {
    CGRect(x: 0, y: top, width: 390, height: height)
}
let rows = [row(-200, 80), row(-90, 100), row(10, 112), row(122, 91), row(223, 431), row(654, 203)]
func selected(_ y: CGFloat?) -> Int? {
    rows.indices.compactMap { i in
        TGNewsAnchor.distance(rows[i], height: 600, pinch: y).map { (i, $0) }
    }.min { $0.1 < $1.1 }?.0
}
precondition(selected(nil) == 2)  // Ignore the ten remaining points of the previous post.
precondition(selected(5) == 1 && selected(145) == 3 && selected(599) == 4)
precondition(selected(220) == 4)  // A pinch in a gap picks the closer row.
precondition(TGNewsAnchor.distance(rows[5], height: 600, pinch: 590) == nil)
func offset(_ top: CGFloat, _ after: CGRect, _ content: CGFloat = 3400) -> CGFloat {
    TGNewsAnchor.offset(top: top, row: after, viewport: 600, content: content)
}
precondition(offset(122, row(1502, 543)) == 1380)  // Expanded item stays 122 points below the top.
precondition(offset(122, row(456, 91)) == 334)
precondition(offset(-15, row(400, 100)) == 415)
precondition(offset(-280, row(400, 100)) == 400)  // A fully clipped compact post reappears.
precondition(offset(50, row(30, 200)) == 0)
precondition(offset(40, row(3300, 100)) == 2800)
precondition(offset(10, row(130, 100), 410) == 0)
'''
        subprocess.run(['swift', '-'], input=program, text=True, check=True)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift')
    def test_account_paging_feedback_and_settings(self):
        client = (IOS / 'TGClient.swift').read_text()
        api = (IOS / 'Generated/TGAPI.swift').read_text()
        feed = (IOS / 'App/TGNews.swift').read_text()
        styles = section((IOS / 'App/TGChats.swift').read_text(), 'public struct TGPeerStyle:', '/// Palettes received')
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
    var revision = 0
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
    var slowKept = false
    var keptReads = 0
    var settingsReads = 0
    var suspendFirst = false
    var firstParked = false
    var returnFirst = false
    var cancelNext = false
    var moveToOther = false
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
        case "news_kept":
            keptReads += 1
            if slowKept { try await Task.sleep(for: .seconds(5)) }
            return ["rows": [["peer": -999, "id": 2]]]
        case "news_settings":
            settingsReads += 1
            if moveToOther {
                while !firstParked { await Task.yield() }
                return ["section": "for_you"]
            }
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
            if cancelNext { cancelNext = false; throw CancellationError() }
            if suspendFirst && pages.count == 1 {
                firstParked = true
                while !returnFirst { await Task.yield() }
                return ["status": "ok", "rows": [first]]
            }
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
''' + styles + section(feed, 'public struct TGNewsPost:', '    var viewable:') + section(
            feed, '    var photo:', '    func share(') + section(feed, '    func readAll()', '    func openLink(') + r'''
}
@main struct Check {
    @MainActor static func main() async {
        UserDefaults.standard.set("added", forKey: "tg.newsSection")
        let tinted = TGNewsPost(["peer": -101, "id": 9, "color": 3, "peer_style": ["color": 8, "dark": ["#fe3634"]]])!
        precondition(tinted.color == 3 && tinted.peerStyle.color == 8 && tinted.peerStyle.dark == ["#fe3634"])
        // A slow cache and a visit during warm-up must leave one page in flight
        // with a spinner. A session transition can immediately replace that request.
        let interrupted = TGStore()
        let feed = TGNews.feed(interrupted)
        interrupted.client.slowKept = true
        interrupted.client.suspendFirst = true
        let warm = Task { await TGNews.warm(interrupted) }
        for _ in 0..<200 where !interrupted.client.firstParked || interrupted.client.keptReads == 0 {
            try? await Task.sleep(for: .milliseconds(5))
        }
        precondition(interrupted.client.firstParked && interrupted.client.keptReads == 1 && feed.page.loading)
        await feed.appear()
        await feed.start()
        await feed.refresh()
        precondition(interrupted.client.pages.count == 1)
        precondition(interrupted.client.settingsReads == 1)
        interrupted.revision += 1
        await feed.appear()
        precondition(interrupted.client.pages.count == 2 && feed.page.items.count == 4)
        interrupted.client.returnFirst = true
        await warm.value
        precondition(!feed.page.loading && feed.page.items.count == 4)
        // The new section can load while the old one is still waiting for the server.
        let switched = TGStore()
        let start = TGNews.feed(switched)
        switched.client.suspendFirst = true
        switched.client.moveToOther = true
        let visit = Task { await start.start() }
        for _ in 0..<200 where switched.client.pages.count < 2 { try? await Task.sleep(for: .milliseconds(5)) }
        precondition(start.section == "for_you" && start.page.items.count == 4)
        switched.client.returnFirst = true
        await visit.value
        precondition(switched.client.pages.count == 2 && start.page.items.count == 4)
        // The transport can be cancelled independently from the Swift task.
        switched.client.cancelNext = true
        await start.refresh()
        precondition(switched.client.pages.count == 4 && !start.page.loading && start.page.items.count == 4)
        UserDefaults.standard.set("added", forKey: "tg.newsSection")
        let store = TGStore(), api = store.client
        let news = TGNews.feed(store)
        await news.start()
        await news.start()
        precondition(api.settingsReads == 1 && api.pages.count == 1)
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
        precondition((news.pages["for_you"].map { $0.kept && !$0.tried } ?? true) && news.options.language == "es")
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
            subprocess.run([exe], check=True, timeout=20)
