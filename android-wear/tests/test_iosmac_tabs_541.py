"""Swift tab lifecycle and keyboard actions, deterministic in-memory scenes only."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

IOS = Path(__file__).resolve().parents[1] / 'native/ios'


def source(name):
    return (IOS / 'App' / (name + '.swift')).read_text()


def block(s, left, right):
    start = s.index(left)
    return s[start:s.index(right, start)]


def program():
    settings, wide, calls = map(source, ('TGSettings', 'TGWide', 'TGCalls'))
    store = source('TGStore')
    screens = source('TGSettingsViews')
    cache = block(wide, 'enum TGTabModels {', '/// 5.1: the text field')
    control = block(store, '        if newLocked || newAccount != account {', '            // 5.1: a folder link')
    control = control[control.index('TGPeerPalette()') + len('TGPeerPalette()'):].lstrip('; ')
    menu = next(line.strip().split('.choosing')[0] for line in wide.splitlines() if 'TGCallHistory(store:' in line)
    keys = block(wide[wide.index('private struct TGHomeKeys:'):], '    private var rows: [TGChat]', '    /// 5.1: Esc')
    load = block(settings, '    func call(_ work: () async throws -> JSONValue)', '    private func refreshLanguages()')
    entry = block(screens, '.task { ', ' }\n        .tgSettingsSheets').split('.task { ')[-1]
    history = block(calls, '    func appear() async { if !tried', '    /// Remove only the confirmed')
    present = block(screens, '    static func present(title: String', '        while let next =').split('\n', 1)[1]
    present = present.replace('var top =', 'let top =').replace('else { return }', 'else { return nil }')
    menus = source('TGMessageMenu')
    if 'static func closeMenu(in window:' in menus:
        close = block(menus, '    static func closeMenu(in window:', '    private let anchors')
        escape = 'closeMenu(in: own)'
    else:
        close = block(wide, '    static func closeMenu()', '\n}\n')
        escape = 'closeMenu()'
    return (block((IOS / 'TGClient.swift').read_text(), 'import Foundation', 'public enum TGClientError:') + '''
@MainActor
''' + cache + '''
enum TGSettingTab { case appearance }
typealias TGSettingsTab = TGSettingTab
extension TGSettingTab { init?(rawValue: String) { self = .appearance } }
enum TGHaptics { static func error() {} }
struct TGChat { let name: String }
enum Route { case archive }
struct Router { var wide = true, side: [Route] = [], path: [Route] = [] }
struct Filter { var active = false }
struct Chats {
    var query = "", archiveQuery = "cat", globalFilter = Filter()
    func rows(archive: Bool, search: String) -> [TGChat] {
        ["dog","cat","cow"].filter { search.isEmpty || $0 == search }.map(TGChat.init)
    }
}
@MainActor final class TGStore {
    var account: String? = "A", revision = 1, locked = false, toast: String?
    var requests = 0, callsCount = 0
    var chats = Chats()
    var client: TGStore { self }
    func failureText(_ err: Error) -> String? { err is CancellationError ? nil : "Error" }
    func attach(newLocked: Bool = false) {
''' + control + '''
    }
    func calls(offset: JSONValue?, missed: JSONValue, account: JSONValue?) async throws -> JSONValue {
        callsCount += 1
        if callsCount == 1 { throw CancellationError() }
        return ["items":[["id":7]]]
    }
    var mode = 0
    func settings() async throws -> JSONValue { requests += 1; return ["flag":true] }
    func appearance(account: JSONValue?) async throws -> JSONValue {
        if mode == 1 { withUnsafeCurrentTask { $0?.cancel() }; throw CancellationError() }
        if mode == 2 { throw URLError(.notConnectedToInternet) }
        if mode == 3 { self.account = "B" }
        return ["accent":"#118866"]
    }
}
@MainActor final class Settings {
    let store = TGStore()
    let account: String? = "A"
    var api: TGStore { store }
    var loaded = false, loadFailed = false, languages: [String] = [], cache = ""
    var tab = TGSettingsTab.appearance, asking = Set<TGSettingsTab>()
    var values: JSONValue = [:], look: JSONValue = [:]
    func current() -> Bool { account == store.account && !store.locked }
    func loadTab(_ tab: TGSettingsTab) async {}
    func refreshLanguages() async {
        if store.mode == 4 { withUnsafeCurrentTask { $0?.cancel() }; return }
        languages = ["es"]
    }
    func refreshCache() async { if !Task.isCancelled { cache = "1" } }
    func appear() async {
        let settings = self, tab: String? = nil
        ''' + entry + '''
    }
''' + load + '''
}
struct TGCallRecord {
    let id: Int64
    init?(_ value: JSONValue) { guard let number = value["id"]?.int else { return nil }; id = number }
}
@MainActor final class TGCallHistory {
    let store: TGStore
    let account: String?
    let revision: Int
    var next: JSONValue?
    var serial = 0, status = "", items: [TGCallRecord] = []
    var missed = false, more = false, tried = false, loading = false, deleting = false
    init(store: TGStore) { self.store = store; account = store.account; revision = store.revision }
    func current() -> Bool { store.account == account && store.revision == revision && !store.locked }
''' + history + '''
}
@MainActor final class Commands {
    var router = Router()
    let store = TGStore()
    func history() -> TGCallHistory { ''' + menu + ''' }
    func match() -> String { rows.map { $0.name }.joined(separator: ",") }
''' + keys + '''
}
@MainActor class UIView {
    var isHidden = false, escaped = false, subviews = [UIView]()
    func accessibilityPerformEscape() -> Bool { escaped = true; return true }
}
final class TGMenuOverlay: UIView {}
final class UIWindow: UIView {
    let isKeyWindow = true, rootViewController: UIView? = UIView()
}
struct UIWindowScene { let windows: [UIWindow] }
@MainActor class UIApplication {
    static let shared = UIApplication()
    var connectedScenes: [Any] = []
}
@MainActor enum Scenes {
    static func presenter(_ window: UIWindow?) -> UIView? {
''' + present + '''
        return top
    }
''' + close + '''
    static func check() {
        let own = UIWindow(), other = UIWindow()
        let a = TGMenuOverlay(), b = TGMenuOverlay()
        other.subviews = [a]
        own.subviews = [b]
        UIApplication.shared.connectedScenes = [UIWindowScene(windows:[other]), UIWindowScene(windows:[own])]
        print("window", presenter(own) === own.rootViewController, ''' + escape + ''', a.escaped, b.escaped)
    }
}
@main struct Run {
    @MainActor static func main() async {
        Scenes.check()
        for mode in 1...4 {
            let item = Settings()
            item.store.mode = mode
            await Task { await item.appear() }.value
            print("pass", mode, item.loaded, item.loadFailed)
            item.store.mode = 0
            if mode != 3 {
                await item.appear()
                await item.appear()
                print("retry", mode, item.look["accent"]?.string == "#118866",
                      item.languages == ["es"], item.cache == "1", item.store.requests)
            }
        }
        let keys = Commands(), second = TGStore()
        let first = keys.history()
        await first.appear()
        await first.appear()
        await first.appear()
        print("calls", first.items.count, keys.store.callsCount)
        second.attach()
        print("same", keys.history() === first)
        let old = keys.history()
        keys.store.revision += 1
        print("rebound", old !== keys.history(), keys.history().current())
        let last = keys.history()
        TGTabModels.forget()
        print("lock", last !== keys.history())
        keys.router.side = [.archive]
        print("archive", keys.match())
        keys.router.side = []
        keys.store.chats.globalFilter.active = true
        print("filtered", keys.match().isEmpty)
    }
}
''')


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires macOS Swift 6")
class MacTabs(unittest.TestCase):
    def test_tab_activation(self):
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'run.swift'
            runner.write_text(program())
            exe = runner.with_suffix('')
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', runner, '-o', exe],
                           check=True, timeout=60)
            lines = subprocess.check_output([exe], text=True, timeout=10).splitlines()
        for result in ('window true true false true', 'pass 1 false false', 'retry 1 true true true 2', 'pass 2 false true',
                       'retry 2 true true true 2', 'pass 3 false false', 'pass 4 true false',
                       'retry 4 true true true 1', 'calls 1 2', 'same true', 'rebound true true',
                       'lock true', 'archive cat', 'filtered true'):
            with self.subTest(result):
                self.assertIn(result, lines)

    def test_owning_scene_and_album(self):
        wide, views, icons = map(source, ('TGWide', 'TGSettingsViews', 'TGHomeIconViews'))
        picker = block(views, '    static func present(title: String', '    func colorPickerViewController')
        self.assertNotIn('connectedScenes', picker)
        self.assertIn('window.rootViewController', picker)
        self.assertEqual((views + icons).count('in: origin.window)'), 3)
        self.assertEqual((views + icons).count('TGWindowAnchor(owner: origin)'), 3)
        self.assertIn('TGMessageMenuHost.closeMenu(in: origin.window)', wide)
        self.assertIn('field.window === window', wide)
        self.assertIn('.id(store.revision)', source('TGCallsViews'))
        for view in ('TGModern', 'TGChatListView'):
            self.assertIn('chats.archiveQuery = text', source(view))
        tile = block(source('TGAlbum'), '        } else if let hold {', '        } else {')
        self.assertIn('.tgSecondaryClick', tile)
        action = tile.split('.tgSecondaryClick', 1)[1]
        self.assertLess(action.index('TGAlbumTile.pressed = item.id'), action.index('hold()'))
        self.assertIn('defer { TGAlbumTile.pressed = nil }', action)


if __name__ == '__main__':
    unittest.main()
