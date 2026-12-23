"""Action layouts keep context-sensitive permissions in the original menus."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


def source(name):
    return (APP / (name + ".swift")).read_text()


class AppleActionOrder(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Swift 6")
    def test_mobile_layout_round_trips_permissions_and_compaction(self):
        swift = source("TGActionOrder").split("@available(iOS 17.0, *)", 1)[0] + r"""
for surface in TGMenuSurface.allCases {
    for modern in [false, true] {
        let options = surface.items(modern: modern)
        precondition(Set(options).count == options.count)
        precondition(surface.defaultFeatured.allSatisfy(options.contains))
        let ordinary = TGMenuOrder("", items: options)
        var state = TGMenuOrder.layout(surface, modern: modern, csv: nil)
        precondition(state == ordinary)
        precondition(state.visible == options && !state.custom && state.csv == "")
        precondition(state.apply(["unlisted","server"], id: { $0 }) == ["unlisted","server"])
        state.order.reverse()
        let omitted = options.first!
        state.toggle(omitted)
        let restored = TGMenuOrder.layout(surface, modern: modern, csv: state.csv)
        precondition(restored == TGMenuOrder(state.csv, items: options))
        precondition(TGMenuOrder.layout(surface, modern: modern, csv: "") == ordinary)
        precondition(restored == TGMenuOrder(restored.csv, items: options))
        precondition(restored.visible == Array(options.reversed().dropLast()))
        state.reset()
        precondition(!state.custom && state.csv.isEmpty)
    }
}
var layout = TGMenuOrder("forward,-new_platform,-copy,translate,reply", items: ["reply","copy","forward","translate"])
precondition(layout.csv == "forward,-new_platform,-copy,translate,reply")
precondition(layout.apply(["reply","forward","copy"], id: { $0 }) == ["forward","reply"])
precondition(layout.apply(["reply","unknown","copy"], id: { $0 }) == ["reply","unknown"])
layout.order.swapAt(0, 3)
precondition(layout.csv == "reply,-new_platform,-copy,translate,forward")
layout.reset()
precondition(layout.csv == "-new_platform")
let malformed = TGMenuOrder("x-evil,Name,-1,42invalid,copy,-copy,-reply", items: ["reply","copy"])
precondition(malformed.csv == "copy,-reply")
var recover = TGMenuOrder("-settings,-edit", items: ["edit","settings"])
recover.toggle("settings")
precondition(recover.visible == ["settings"])
var featured = TGFeaturedActions("", surface: .message, modern: true)
precondition(featured.enabled && featured.csv.isEmpty && featured.shown(in:["reply","forward"]) == ["reply","forward"])
featured.toggle("select")
featured.toggle("edit")
precondition(featured.items.count == 4 && featured.csv == "reply,copy,forward,select")
featured.setEnabled(false)
precondition(featured.csv == "!reply,copy,forward,select")
precondition(featured.shown(in:["reply","copy"]).isEmpty)
var restored = TGFeaturedActions(featured.csv, surface: .message, modern: false)
restored.setEnabled(true)
restored.items.swapAt(1,2)
restored.moved()
precondition(restored.shown(in: ["copy","reply","forward"]) == ["reply","forward","copy"])
restored.reset()
precondition(!restored.enabled && restored.csv.isEmpty)
precondition(restored.shown(in: ["reply", "copy"]).isEmpty)
let protected = TGFeaturedActions("share,more,less,open", surface: .news, modern: true)
precondition(protected.shown(in:["open","more","less"]) == ["more","less","open"])
let foreign = TGFeaturedActions("!copy,copy,future", surface: .message, modern: true)
precondition(foreign.csv == "!copy,future" && foreign.items == ["copy"])
var shared = TGFeaturedActions("!earlier,copy,future,reply,edit,select", surface: .message, modern: true)
shared.items.swapAt(0, 3)
shared.moved()
precondition(shared.csv == "!earlier,select,future,reply,edit,copy")
shared.setEnabled(true)
precondition(shared.csv == "earlier,select,future,reply,edit,copy")
let again = TGFeaturedActions(shared.csv, surface: .message, modern: false)
precondition(again.items == ["select", "reply", "edit", "copy"])
shared.reset()
precondition(shared.csv == "earlier,reply,future,copy,forward")

"""
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "Order.swift"
            path.write_text(swift)
            exe = path.with_suffix("")
            subprocess.run(["swiftc", "-swift-version", "6", str(path), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_labels_and_permission_gates(self):
        menu = source("TGMessageMenu")
        model = source("TGActionOrder")
        commands = menu.split("func actions(_ message:", 1)[1].split("return items", 1)[0]
        labels = set(re.findall(r'add\("([^"]+)"', commands))
        labels.update(["Open", "Share", "Save", "Fijar"])
        self.assertEqual(labels, set(re.findall(r'\("[a-z_]+", "([^"]+)"\)', model.split(
            "static let messageLabels = [", 1)[1].split("private static let messageKeys", 1)[0])))
        self.assertIn("!protected", commands)
        self.assertIn("chat.deletesForEveryone(message)", commands)
        self.assertIn("store.theme.menuOrder(.message).apply(items", menu)
        self.assertIn("let top = highlighted.compactMap", menu)
        self.assertIn("if top.count == 4 { first.preferredElementSize = .small }", menu)
        self.assertIn("else { first.preferredElementSize = .medium }", menu)
        self.assertIn("configuration.preferredMenuElementOrder = .fixed", menu)
        self.assertIn("button.preferredMenuElementOrder = .fixed", model)
        self.assertIn("!post.protected", source("TGNewsViews"))
        self.assertIn("news.canShowOnTV(post)", source("TGNewsViews"))
        for name in ("TGChatView", "TGModernChatView"):
            self.assertIn("menuOrder(.conversation)", source(name))
            self.assertIn("menuOrder(.messageSelection)", source(name))
        for name in ("TGChatListView", "TGModern"):
            self.assertIn("menuOrder(.chats)", source(name))
            self.assertIn("menuOrder(.chat)", source(name))
        self.assertIn("menuOrder(.chatSelection)", source("TGChatListView"))
        self.assertIn("menuOrder(.contactSelection)", source("TGContacts"))
        self.assertIn(".onMove", model)
        self.assertIn("settings.current(), store.revision == revision", model)
        self.assertIn("draft.reset(); featured.reset()", model)
        self.assertIn("presentation_changes", model)
        self.assertIn('if saved { dismiss() } else { failed = true }', model)
