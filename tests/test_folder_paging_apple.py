"""Folder pager bounds, settling, account visibility and Apple interaction contract."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


def read(name):
    return (APP / (name + ".swift")).read_text(encoding="utf-8")


class FolderPagingApple(unittest.TestCase):
    @unittest.skipUnless(shutil.which("swiftc"), "Requires Swift 6")
    def test_pager_rtl_edges_velocity_and_reordering(self):
        src = read("TGFolderPaging")
        fragment = src[src.index("enum TGFolderSwipeMode:"):src.index("/// A horizontal drag wins")]
        code = r"""
typealias Mode = TGFolderSwipeMode
precondition(!Mode.actions.accepts(188, width: 376))
precondition(Mode.folders.accepts(5, width: 402))
precondition(!Mode.folders.accepts(0, width: 0))
for (size, width) in [(100.0, 22.0), (402.0, 67.0), (1024.0, 80.0)] {
    precondition(!Mode.mixed.accepts(width - 1, width: size))
    precondition(Mode.mixed.accepts(width + 1, width: size))
    precondition(!Mode.mixed.accepts(size - width + 1, width: size))
    precondition(Mode.mixed.accepts(size - width - 1, width: size))
}
let order: [Int64] = [8, 0, 3, 5]
precondition(Mode.next(order, current: 0, distance: -15, rtl: false) == 3)
precondition(Mode.next(order, current: 0, distance: 15, rtl: false) == 8)
precondition(Mode.next(order, current: 0, distance: -15, rtl: true) == 8)
precondition(Mode.next(order, current: 3, distance: -15, rtl: true) == 0)
precondition(Mode.next(order, current: 8, distance: 15, rtl: false) == nil)
precondition(Mode.next(order, current: 5, distance: -15, rtl: false) == nil)
precondition(Mode.next(order, current: 9, distance: -15, rtl: true) == nil)
precondition(Mode.next(order, current: 0, distance: 0, rtl: false) == nil)
precondition(Mode.settles(distance: -8, velocity: -50, width: 402, scale: 1))
precondition(!Mode.settles(distance: -271, velocity: 50, width: 402, scale: 1))
precondition(!Mode.settles(distance: 200, velocity: 0, width: 402, scale: 1))
precondition(Mode.settles(distance: 202, velocity: 0, width: 402, scale: 1))
precondition(Mode.settles(distance: -119, velocity: 0, width: 402, scale: 0.5))
precondition(!Mode.settles(distance: -290, velocity: 0, width: 402, scale: 1.8))
precondition(Mode.offset(600, hasPage: true, width: 300) == 300)
let early = Mode.duration(remaining: 300, width: 402, velocity: -800)
precondition(early > Mode.duration(remaining: 50, width: 402, velocity: -800))
precondition(early == Mode.duration(remaining: 300, width: 402, velocity: 800))
precondition(early > 0.12 && early < 0.32)
precondition(Mode.stripOffset(start: 30, center: 420, viewport: 300, content: 700, left: 0, right: 0, progress: 0.5) == 150)
precondition(Mode.stripOffset(start: 30, center: 30, viewport: 300, content: 700, left: 0, right: 0, progress: 1) == 0)
precondition(Mode.stripOffset(start: 30, center: 680, viewport: 300, content: 700, left: 0, right: 0, progress: 1) == 400)
precondition(Mode.stripOffset(start: 30, center: 680, viewport: 300, content: 700, left: 0, right: 0, progress: 0) == 30)
let narrow = CGRect(x: 4, y: 3, width: 78, height: 34)
let wide = CGRect(x: 186, y: 3, width: 158, height: 34)
precondition(Mode.flatIndicator(from: narrow, to: wide, progress: -0.5) == narrow)
precondition(Mode.flatIndicator(from: narrow, to: wide, progress: 1.5) == wide)
for n in 0...32 {
    let fraction = CGFloat(n) / 32
    let frame = Mode.flatIndicator(from: narrow, to: wide, progress: fraction)
    precondition(frame == Mode.flatIndicator(from: wide, to: narrow, progress: 1 - fraction))
    precondition(frame.minY == 3 && frame.height == 34 && (78...158).contains(frame.width))
}
let tabs = ["contacts", "news", "chats", "calls", "settings"]
precondition(Mode.next(tabs, current: "chats", distance: 80, rtl: false) == "news")
precondition(Mode.next(tabs, current: "news", distance: -80, rtl: false) == "chats")
precondition(Mode.next(tabs, current: "settings", distance: -100, rtl: false) == nil)
precondition(Mode.next(tabs, current: "chats", distance: -80, rtl: true) == "news")
precondition(Mode.next(tabs, current: "stories", distance: 80, rtl: false) == nil)
precondition(!Mode.crosses(distance: 4, velocity: 1500, width: 402, scale: 1))
precondition(!Mode.crosses(distance: 30, velocity: -400, width: 402, scale: 1))
precondition(Mode.crosses(distance: -42, velocity: -300, width: 402, scale: 1))
precondition(Mode.crosses(distance: 150, velocity: 0, width: 402, scale: 1))
precondition(!Mode.crosses(distance: 150, velocity: 0, width: 402, scale: 1.8))
let bounce = Mode.offset(110, hasPage: false, width: 300)
precondition(0 < bounce && bounce < 110 && Mode.offset(-110, hasPage: false, width: 300) == -bounce)
"""
        with tempfile.TemporaryDirectory() as working:
            tool = Path(working) / "pager"
            subprocess.run(["swiftc", "-swift-version", "6", "-", "-o", str(tool)],
                           input="import Foundation\n#if canImport(CoreGraphics)\nimport CoreGraphics\n#endif\n" + fragment + code, check=True, text=True)
            subprocess.run([str(tool)], check=True)

    @unittest.skipUnless(shutil.which("swiftc"), "Requires Swift 6")
    def test_adjacent_folder_keeps_the_same_pins_and_unread_order_as_its_real_page(self):
        source = read("TGChats")
        methods = source[source.index("    func previewRows("):source.index("    /// 4.0.1: the chats with something unread")]
        code = r"""
import Foundation
struct TGChat: Equatable {
    let id: Int64
    let name = "Synthetic"
    let hasUnread: Bool
    var pinned: Bool
    var pinFolder: Int64?
}
struct Folder {
    let id: Int64
    let chats: Set<Int64>
    let pins: [Int64]
}
struct List {
    var localPins = false, unread = false
    let query = ""
    let archived: [TGChat]? = nil
    let chats = (1...1500).map { TGChat(id: Int64($0), hasUnread: $0 % 3 == 0, pinned: $0 == 1) }
    let folders = [Folder(id: 1, chats: Set(1...1500), pins: [1497, 12, 8, 24]),
                   Folder(id: 2, chats: Set(5...15), pins: [9, 99]),
                   Folder(id: 3, chats: Set(1...1500), pins: [])]
    func filtersUnread(in id: Int64?) -> Bool { unread }
""" + methods + r"""
    func check(_ folder: Int64?) {
        let rows = computeRows(archive: false, search: "", folder: folder)
        for limit in [0, 1, 2, 15, 30, 2000] {
            precondition(previewRows(in: folder, limit: limit) == Array(rows.prefix(limit)))
        }
    }
}
for pins in [true, false] {
    for unread in [true, false] {
        let list = List(localPins: pins, unread: unread)
        for id: Int64? in [nil, 1, 2, 3, 99] { list.check(id) }
    }
}
"""
        with tempfile.TemporaryDirectory() as working:
            tool = Path(working) / "preview"
            subprocess.run(["swiftc", "-swift-version", "6", "-", "-o", str(tool)],
                           input=code, check=True, text=True)
            subprocess.run([str(tool)], check=True)

    def test_modes_are_opt_in_and_menus_survive(self):
        self.assertIn('chatSwipeMode = string("chat_swipe_mode", "actions")', read("TGTheme"))
        self.assertIn('key: "p:chat_swipe_mode"', read("TGSettings"))
        for name in ("TGModern", "TGChatListView"):
            src = read(name)
            for tag in ("path.isEmpty", "chats.folders.isEmpty", "folderMode != .folders", "TGFolderPaging(",
                        "!chats.reorderingFolders", ".tgFolderTabMenu(", ".tgFolderTabEditor(", "chats.saveFolderOrder()"):
                self.assertIn(tag, src)
        self.assertIn("TGFolderGlass(", read("TGModern"))
        self.assertIn("TGScrollToTop(value: chats.folder, swipe: folderLens)", read("TGModern"))
        self.assertIn("-scroll.adjustedContentInset.top + collapsed", read("TGModern"))
        src = read("TGFolderPaging")
        for tag in ("Host: UISegmentedControl", "config.store.account == owner", "config.store.revision == revision",
                    "config.chats.folderTabIDs == ids", "!config.store.locked", "UIAccessibility.isVoiceOverRunning",
                    "previewRows(in:", "UIApplication.willResignActiveNotification"):
            self.assertIn(tag, src)
        self.assertNotIn(".api.", src)


    def test_native_selection_and_paging_do_not_share_a_lifted_effect(self):
        src = read("TGFolderPaging").split("struct TGFolderGlass:", 1)[1]
        for tag in ("for: .valueChanged", "selectedSegmentTintColor", "pan.threshold = next.threshold",
                    "semanticContentAttribute = next.rtl", "self.setWidth(", "other === strip?.panGestureRecognizer"):
            self.assertIn(tag, src)
        for tag in ("UIGlassEffect(", "UIVisualEffectView(", "insetBy(dx: -", "trackFolder("):
            self.assertNotIn(tag, src)
        follow = src.split("private func follow(", 1)[1].split("private func finish(", 1)[0]
        self.assertIn("selectedSegmentIndex = UISegmentedControl.noSegment", follow)
        self.assertIn("flatIndicator(from: a, to: b, progress: t)", follow)
        self.assertNotIn("config.chats.folder =", follow)
        view = read("TGModern").split("private var nativeFolderControl:", 1)[1].split("private var globalResults:", 1)[0]
        self.assertIn("!folderVoiceOver", view)
        self.assertIn("!theme.reduceMotion", view)
        self.assertIn("!reduceFolderTransparency", view)
        self.assertIn("allowsHitTesting(!nativeFolderControl || !on)", view)
        self.assertIn(".contextMenu { TGFolderTabActions", view)
        self.assertIn("TGFolderTabActions(store: store, chats: chats, id: id)", read("TGFolderEditor"))
        self.assertIn("TGInlineLabel(store:", view)
        self.assertIn("TGFolderCount(unread:", view)

    def test_slide_begins_below_the_padded_glass_track(self):
        src = read("TGModern").split("private var folderTabs: some View", 1)[1]
        self.assertLess(src.index(".modifier(TGFolderPill"), src.index("TGFolderPaging("))
        pager = read("TGFolderPaging")
        self.assertIn("turn.finish(pan", pager)
        self.assertIn("turn.store.account == owner", pager)
        self.assertIn("turn.order == startOrder", pager)
        self.assertIn("router.atRoot", pager)
        self.assertIn("order == router.tabs", pager)
        self.assertIn("TGFolderSwipeMode.next(order", pager)
        self.assertIn("lens?.followPage?", pager)
