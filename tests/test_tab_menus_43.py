"""Checks for the two reference videos of the tab bar and held-tab menus."""
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native/ios/App'
ANDROID = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


def part(source, first, end):
    return source[source.index(first):source.index(end, source.index(first))]


class TabMenus43(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_android_folder_counts(self):
        chats = (ANDROID / 'TGChats.kt').read_text('utf-8')
        self.assertIn('tgFolderBadges(state)', (ANDROID / 'TGTabs.kt').read_text('utf-8'))
        program = '''
data class TGFolder(val id: Long, val chats: Set<Long>)
data class TGChat(val id: Long, val hasUnread: Boolean, val muted: Boolean, val mentions: Int = 0)
data class TGChatsState(val folders: List<TGFolder>, val chats: List<TGChat>, val archived: List<TGChat>?)
''' + part(chats, 'internal data class TGFolderBadge(', '/** A Telegram folder:') + '''
fun main() {
    val all = listOf(TGChat(1, true, false), TGChat(2, false, false), TGChat(3, true, true), TGChat(4, true, false))
    val folders = listOf(TGFolder(1, setOf(1L, 2L, 3L)), TGFolder(2, setOf(1L, 4L)), TGFolder(3, setOf(3L)),
        TGFolder(4, emptySet()), TGFolder(5, setOf(5L)))
    val state = TGChatsState(folders, all, null)
    val counts = tgFolderBadges(state)
    check(counts[1L] == TGFolderBadge(2, true))
    check(counts[2L] == TGFolderBadge(2, true))
    check(counts[3L] == TGFolderBadge(1, false))
    check(counts[4L] == TGFolderBadge(0, false))
    check(counts[5L] == TGFolderBadge(0, false))
    val archived = listOf(TGChat(5, false, true, 1), TGChat(1, true, false))
    val updated = tgFolderBadges(state.copy(archived = archived))
    check(updated[1L] == counts[1L] && updated[5L] == TGFolderBadge(1, true))
    check(tgFolderBadges(state.copy(chats = emptyList())).values.all { it == TGFolderBadge(0, false) })
}
'''
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Tabs.kt'
            runner.write_text(program, encoding='utf-8')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'TabsKt'], check=True)

    @unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift')
    def test_ios_folder_count(self):
        chats = (IOS / 'TGChatListView.swift').read_text('utf-8')
        program = '''
struct TGChat {
    let id: Int64
    let hasUnread: Bool
    let muted: Bool
}
struct TGFolder {
    let chats: Set<Int64>
''' + part(chats, '    func unreadChats(in list:', '    /// The SwiftUI colour') + '''
}
let all = [TGChat(id: 1, hasUnread: true, muted: false), TGChat(id: 2, hasUnread: false, muted: false),
           TGChat(id: 3, hasUnread: true, muted: true), TGChat(id: 4, hasUnread: true, muted: false)]
precondition(TGFolder(chats: [1, 2, 3]).unreadChats(in: all) == (2, true))
precondition(TGFolder(chats: [1, 4]).unreadChats(in: all) == (2, true))
precondition(TGFolder(chats: [3]).unreadChats(in: all) == (1, false))
precondition(TGFolder(chats: []).unreadChats(in: all) == (0, false))
precondition(TGFolder(chats: [1]).unreadChats(in: []) == (0, false))
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'tabs'
            subprocess.run(['swiftc', '-swift-version', '6', '-', '-o', exe], input=program, text=True, check=True)
            subprocess.run([exe], check=True)

    def test_the_bar_is_the_one_of_4_2_with_the_new_menu_actions(self):
        swift = (IOS / 'TGWide.swift').read_text('utf-8')
        android = (ANDROID / 'TGTabs.kt').read_text('utf-8')
        for text in (swift, android):
            for fragment in ('"Edit folders"', 'TGFoldersScreen(', '"Añadir cuenta"', '"Show hidden tabs"', '"Hide tab"',
                             '"Actualizar"', '"Todos los chats"'):
                self.assertIn(fragment, text)
        # 4.3: the custom bar is 4.2's again: plain tabs with the drop, no menu button on each tab.
        bar = part(swift, 'struct TGTabBar: View {', 'struct TGSidesClip: Shape')
        for gone in ('primaryAction', 'Menu {', 'tabButton'):
            self.assertNotIn(gone, bar)
        # 5.0: a tab held down in Clásico opens Clásico's own sheet with the same actions.
        # 5.1: the chosen action runs once the sheet has gone.
        self.assertIn('.sheet(item: $held, onDismiss:', bar)
        self.assertIn('.highPriorityGesture(slide(width))', bar)
        self.assertIn('.simultaneousGesture(hold(width))', bar)
        self.assertIn('TGTabBar(store: store, tabs: tabs, chosen: router.tab, unread: unread, modern: modern,', swift)
        # The menus held down stay on the system's bar (Moderno on iOS 26), as in 4.2.
        # 5.2.1: Search and More are system items. Only regular, visible tabs have a held menu.
        self.assertIn('TGTabBarMenus(count: min(TGTab.systemRoom, tabs.count + (systemSearch ? 1 : 0))', swift)
        self.assertIn('let visible = overflow ? TGTab.systemRoom - 1 - (systemSearch ? 1 : 0) : tabs.count', swift)
        self.assertIn('index < visible && tabs.indices.contains(index) ? tabMenu(tabs[index]) : nil', swift)
        self.assertIn('TabView(selection: Binding<TGSystemTab>(get:', swift)
        self.assertIn('Tab(value: TGSystemTab.search, role: .search)', swift)
        self.assertIn('NotificationCenter.default.post(name: .tgNewsCommand, object: key)', swift)
        self.assertIn('tgNewsCommands.tryEmit(key)', android)
        for file in ('TGChatList.kt', 'TGModernChatList.kt'):
            view = (ANDROID / file).read_text('utf-8')
            self.assertIn('TGSyncFolderPager(store, chats.folder, ids, pager)', view)
            # 5.3.2 calculates all badges once, including eligible archived rows.
            self.assertIn('remember(chats.folders, chats.chats, chats.archived) { tgFolderBadges(chats) }', view)
            self.assertIn('folder?.let { badges[it.id] }?.let { TGFolderCount(it, modern = ', view)
        self.assertIn('snapshotFlow { pager.settledPage to pager.isScrollInProgress }', (ANDROID / 'TGChatList.kt').read_text('utf-8'))
        for file in ('TGChatListView.swift', 'TGModern.swift'):
            # 5.1: counted once per change of the list (TGChatList.unread(in:)), not at every redraw.
            self.assertIn('TGFolderCount(unread: chats.unread(in: folder)', (IOS / file).read_text('utf-8'))

    def test_any_tab_can_be_hidden_and_brought_back(self):
        swift = (IOS / 'TGWide.swift').read_text('utf-8')
        android = (ANDROID / 'TGTabs.kt').read_text('utf-8')
        self.assertIn('.filter { !store.hiddenTabs.contains($0.rawValue) }', swift)
        self.assertIn('.filter { it.name !in TGHiddenTabs.names }', android)
        # A single tab left has no bar; the list's menu brings the others back.
        self.assertIn('return tabs.count > 1 && !barHidden && !keyboard', swift)
        self.assertIn('router.atRoot && barWanted', swift)
        self.assertIn('if (tabs.size == 1 && Chats !in tabs) emptyList() else tabs', android)
        # Hiding the open tab moves to another one still on the bar, never to a hidden Chats.
        self.assertIn('router.choose(tabs.first { $0 != tab } ?? .chats)', swift)
        self.assertIn('TGTab.shown(store, theme).firstOrNull { it != tab } ?: TGTab.Chats', android)
        self.assertIn('TGTabAction(t("Chats"), TGTab.chats.symbol)', swift)
        self.assertIn('item(t("Chats")) {', android)
        for text, prefix in ((swift, 'TGTabAction'), (android, 'item')):
            self.assertLess(text.index(prefix + '(t("Show hidden tabs")'), text.index(prefix + '(t("Hide tab")'))
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            view = (ANDROID / name).read_text('utf-8')
            self.assertIn('tabs.isNotEmpty() && atRoot', view)
            self.assertIn('"Show hidden tabs"', view)
        for name in ('TGChatListView.swift', 'TGModern.swift'):
            self.assertIn('"Show hidden tabs"', (IOS / name).read_text('utf-8'))
