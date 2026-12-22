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
                           input="import Foundation\n" + fragment + code, check=True, text=True)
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
        src = read("TGFolderPaging")
        for tag in ("UIGlassEffect(style: .clear)", "config.store.account == owner", "config.store.revision == revision",
                    "config.chats.folderTabIDs == ids", "!config.store.locked", "UIAccessibility.isVoiceOverRunning",
                    "previewRows(in:", "UIApplication.willResignActiveNotification"):
            self.assertIn(tag, src)
        self.assertNotIn(".api.", src)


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
