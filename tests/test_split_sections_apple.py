"""Section changes exercise the real native home router without launching or signing an app."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


def source(name):
    return (APP / (name + ".swift")).read_text()


def section(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


class SplitSectionsApple(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Swift 6 with SwiftUI")
    def test_tab_changes_and_return_addresses(self):
        wide = source("TGWide")
        program = r"""
import SwiftUI

struct TGChat: Hashable {
    let id: Int64
    let name: String
    var isSelf = false
    var kind = ""
    var forum = false
    var forumAsMessages = false
    var protected = false
}
struct TGForumTopic: Hashable {
    let id: Int64
    var draft = "not a return address"
}
@MainActor final class Conversation {
    var peer: Int64?
    var previewNext: Int64?
    var preview = false
    var closed: [Int64] = []
    func close() {
        if let peer { closed.append(peer) }
        self.peer = nil
        preview = false
    }
}
@MainActor final class ChatList {
    var rows = [TGChat(id: 10, name: "First"), TGChat(id: 11, name: "Another")]
    func chat(_ peer: Int64) -> TGChat? { rows.first { $0.id == peer } }
}
@MainActor final class TGStore {
    enum Stage { case ready, unknown }
    var stage = Stage.ready
    var locked = false
    var revision = 1
    var account: String? = "A"
    let conversation = Conversation()
    let chats = ChatList()
}
""" + section(source("TGChatListView"), 'enum TGRoute:', '/// A chat, or the list') + \
            section(source("TGSecretExport"), 'extension TGRoute {', '@available(iOS 17.0, *)') + \
            section(source("TGKeyboardBoundary"), '@MainActor final class TGComposerFocus', '/// A split navigation') + \
            section(wide, 'enum TGTab:', '    /// Explicit order') + '}\n' + \
            section(wide, 'struct TGListRequest:', '/// During a split change') + r"""
@main struct Check {
    @MainActor static func main() async {
        var choice = TGSplitSections("")
        precondition(choice.all && choice.csv == "" && TGTab.allCases.allSatisfy(choice.includes))
        choice.all = false
        for tab in TGTab.allCases { choice.set(tab, enabled: false) }
        precondition(choice.csv == "chats")
        precondition(TGSplitSections("contacts,contacts,wrong").csv == "chats,contacts")
        choice.set(.settings, enabled: true)
        precondition(choice.csv == "chats,settings")
        let s = TGStore(), r = TGHomeRouter()
        let first = s.chats.rows[0], second = s.chats.rows[1]
        r.configure(s, sections: "")
        r.tabs = [.contacts, .news, .chats, .calls, .settings]
        r.update(wide: true, coversAll: false)
        r.open(first)
        s.conversation.peer = first.id
        for tab in r.tabs {
            r.choose(tab)
            precondition(r.wide && r.shownChat == 10 && s.conversation.closed.isEmpty)
        }
        r.configure(s, sections: choice.csv)
        r.choose(.chats)
        r.choose(.settings)
        precondition(r.wide && r.shownChat == 10 && s.conversation.closed.isEmpty)
        r.choose(.contacts)
        precondition(!r.wide && r.main.isEmpty && r.path.isEmpty && s.conversation.closed == [10])
        precondition(r.composerFocus.allowsTarget?("10/0") == false)
        r.update(wide: false, coversAll: false)
        r.choose(.calls)
        r.update(wide: true, coversAll: false)
        precondition(!r.wide && r.path.isEmpty && s.conversation.peer == nil)
        r.choose(.chats)
        precondition(r.wide && r.shownChat == 10 && r.composerFocus.allowsTarget?("10/0") == true)
        // No transient restoration on a notification or a manual chat opened from Contacts.
        r.choose(.contacts)
        r.go(.chat(second))
        precondition(!r.wide && r.tab == .contacts && r.shownChat == 11)
        r.back()
        r.choose(.settings)
        precondition(r.wide && r.main.isEmpty)
        r.open(first)
        r.choose(.contacts)
        r.show(.chat(second))
        precondition(r.wide && r.main == [.chat(second)])
        // Changing the policy itself while viewing a section has the same lifecycle.
        r.choose(.settings)
        r.configure(s, sections: "chats")
        precondition(!r.wide && r.path.isEmpty)
        r.configure(s, sections: "")
        precondition(r.wide && r.shownChat == 11)
        r.configure(s, sections: choice.csv)
        // Rotation with an eligible chat transfers it; a section excluding it truly closes.
        s.conversation.peer = 11
        r.update(wide: false, coversAll: false)
        precondition(!r.wide && r.path == [.chat(second)] && s.conversation.peer == 11)
        r.update(wide: true, coversAll: false)
        precondition(r.wide && r.shownChat == 11 && s.conversation.peer == 11)
        s.conversation.preview = true
        r.choose(.calls)
        r.choose(.settings)
        precondition(s.conversation.previewNext == 11 && s.conversation.closed == [10, 11])
        // A pushed Stories screen outside the visible tabs follows the exact same preference.
        r.go(.stories)
        precondition(!r.wide && r.path == [.stories] && s.conversation.previewNext == nil)
        r.back()
        await Task.yield()
        r.update(wide: true, coversAll: false)
        precondition(r.wide && r.shownChat == 11 && s.conversation.previewNext == 11)
        // Topic and comment identity, without restoring stale drafts or profile overlays.
        for route in [TGRoute.topic(first, TGForumTopic(id: 17)), .comments(first, 9)] {
            r.go(route)
            r.go(.profile(first, fromChat: true))
            r.choose(.contacts)
            r.choose(.chats)
            precondition(r.main == [route])
            if case .topic(_, let part) = r.main[0] { precondition(part.draft.isEmpty) }
        }
        // Destructive or security boundaries invalidate any return address.
        for invalidation in 0...6 {
            r.open(first)
            r.choose(.contacts)
            switch invalidation {
            case 0: r.closeBeside(10)
            case 1: r.remove(peer: 10)
            case 2: r.reset()
            case 3: s.revision += 1
            case 4: s.locked = true
            case 5: s.account = "B"
            default: s.chats.rows.removeFirst()
            }
            r.choose(.chats)
            precondition(r.wide && r.main.isEmpty)
            s.locked = false
            s.account = "A"
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Check.swift"
            exe = Path(temp) / "check"
            path.write_text(program)
            subprocess.run(["swiftc", "-swift-version", "6", "-parse-as-library", str(path), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=20)

    def test_close_leaves_no_window_awaiting_a_draft(self):
        chat = source("TGConversation")
        close = section(chat, "public func close() {", "// Decode the new records")
        self.assertLess(close.index("api.close(peer: Self.number(peer), account: owner)"), close.index("await previous?.value"))
        self.assertLess(close.index("await stop.value"), close.index("self?.closing[key] = nil"))
        self.assertIn("loadTask?.cancel()", close)
        self.assertIn("session == composeSession, self.peer == peer, !store.locked", chat)
        wide = source("TGWide")
        self.assertIn("router.detailEpoch == epoch", wide)
        self.assertIn("layout?.allowsTarget?(target) != false", wide)
        self.assertIn(".onChange(of: store.revision) { router.discardSuspended() }", wide)

    def test_editor_is_next_to_view_in_both_designs(self):
        settings = source("TGSettings")
        self.assertIn('a:split_sections', section(settings, 'key: "l:layout"', 'key: "a:reset_panels"'))
        screen = source("TGSettingsViews")
        self.assertIn('settings.set("p:split_sections", .string(value))', screen)
        self.assertIn(".disabled(tab == .chats)", screen)
        self.assertIn('splitSections = value["split_sections"]?.string ?? ""', source("TGTheme"))
