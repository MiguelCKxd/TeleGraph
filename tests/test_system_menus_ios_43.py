"""Choice menus in Moderno: 4.3 built them as Apple dialogs; 5.0 opens them as Moderno's own sheet from the
bottom again, as before 4.3. No app, device or live account."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


def source(name):
    return (APP / (name + '.swift')).read_text(encoding='utf-8')


def declaration(name, signature, end='\n}'):
    code = source(name)
    start = code.index(signature)
    return code[start:code.index(end, start) + len(end)]


class SystemMenusIOS43(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift')
    def test_real_choice_builders_keep_work_notes_roles_and_form_routes(self):
        # Execute the Swift choice builders with a recorder in place of the network.
        swift = '\n'.join((
            'import Foundation',
            declaration('TGSettingsViews', 'public struct TGSettingItem {'),
            declaration('TGModern', 'struct TGSystemChoices {'),
            declaration('TGWallpapers', 'public enum TGWallpaperAction:'),
            declaration('TGCalls', 'enum TGCallSheet:'),
            declaration('TGChatListView', 'private let tgChatBatchOptions = [', '\n]'),
            '''
struct TGChat { let id: Int; let name: String }
struct TGCallPerson { let id: Int; let name: String }
struct TGGroupCallInfo {}
struct TGConferenceInfo {}
struct TGCallContact {}
struct Scope { let sync: String }
enum TGWallpaperSheet {
    case menu(TGChat), restore(TGChat), gallery, editor, themes
}
@MainActor final class Harness {
    var wallpaperCommands: [TGWallpaperAction] = []
    var restored: [String] = []
    var applied: [String] = []
    var store: Harness { self }
    var wallpapers: Harness { self }
    var calls: Harness { self }
    var look: Harness { self }
    let choices = ["100": Scope(sync: "cloud")]
    func t(_ key: String) -> String { key }
    func actions(_ chat: TGChat) -> [TGWallpaperAction] { TGWallpaperAction.allCases }
    func choose(_ chat: TGChat, _ action: TGWallpaperAction) async { wallpaperCommands.append(action) }
    func apply(_ chat: TGChat, source: String, sync: String) async { restored.append(source + ":" + sync) }
    func profile(_ chat: TGChat) {}
    func groupTitle(_ chat: TGChat, _ info: TGGroupCallInfo) -> String { chat.name }
    func groupNote(_ info: TGGroupCallInfo) -> String { "Today at 16:00" }
    func groupChoices(_ chat: TGChat, _ info: TGGroupCallInfo) -> [TGSettingItem] {
        [TGSettingItem(text: "start", chosen: true) { self.applied.append("start") },
         TGSettingItem(text: "Cancelar", danger: true) { self.applied.append("cancel") }]
    }
    func personChoices(_ person: TGCallPerson, profile: @escaping (TGChat) -> Void) -> [TGSettingItem] { [] }
    func conferenceTitle(_ info: TGConferenceInfo) -> String { "Conference" }
    func conferenceNote(_ info: TGConferenceInfo) -> String { "3 people" }
    func conferenceChoices(peer: Int64, message: Int64, _ info: TGConferenceInfo) -> [TGSettingItem] {
        [TGSettingItem(text: "Join") { self.applied.append(String(peer) + "/" + String(message)) }]
    }
''',
            declaration('TGWallpaperViews', 'private func choices(_ sheet: TGWallpaperSheet)', '\n    }'),
            declaration('TGCallsViews', 'private func choices(_ sheet: TGCallSheet)', '\n    }'),
            r'''
    func run() async {
        let chat = TGChat(id: 100, name: "Group")
        let menu = choices(.menu(chat))!
        precondition(menu.title == chat.name && menu.items.map(\.text) == TGWallpaperAction.allCases.map(\.rawValue))
        for item in menu.items { await item.work() }
        precondition(wallpaperCommands == TGWallpaperAction.allCases)
        let reset = choices(.restore(chat))!
        for item in reset.items { await item.work() }
        precondition(restored == ["reset:", "reset:cloud"])
        precondition(choices(.gallery) == nil && choices(.editor) == nil && choices(.themes) == nil)
        let group = choices(.group(chat, TGGroupCallInfo()))!
        precondition(group.title == chat.name && group.note == "Today at 16:00")
        precondition(group.items[0].chosen && group.items[1].danger)
        precondition(group.dismissLabel(cancel: "Cancelar", close: "Close") == "Close")
        for item in group.items { await item.work() }
        let conference = choices(.conference(peer: 10, message: 22, TGConferenceInfo()))!
        precondition(conference.title == "Conference" && conference.note == "3 people")
        precondition(conference.dismissLabel(cancel: "Cancelar", close: "Close") == "Cancelar")
        await conference.items[0].work()
        precondition(applied == ["start", "cancel", "10/22"])
        let person = TGCallPerson(id: 7, name: "")
        precondition(choices(.person(person))?.title == "7")
        precondition(choices(.volume(person)) == nil && choices(.invite([])) == nil)
        precondition(tgChatBatchOptions.map { $0.0 } == ["archive", "mute", "read", "pin"])
        precondition(tgChatBatchOptions.allSatisfy { $0.1 != $0.2 && $0.3 != $0.4 })
    }
}
@main struct Run { @MainActor static func main() async { await Harness().run() } }
'''))
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'menus'
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', '-', '-o', exe],
                           input=swift, text=True, check=True)
            subprocess.run([exe], check=True)

    def test_caption_menu_is_the_editors_own(self):
        marks = declaration('TGPhotoEditor', '    func marks(_ size:', '\n    }')
        self.assertIn('if objectMenu, panel == .draw, let chosen, chosen.caption != nil', marks)
        self.assertNotIn('systemMenus', marks)
        for action in ('remove: { removeObject(chosen) }', 'edit: { editObject(chosen) }',
                       'duplicate: { add(chosen.duplicate()) }'):
            self.assertEqual(marks.count(action), 1)
        self.assertIn('TGPhotoObjectMenu(store:', marks)
        self.assertNotIn('TGPhotoTextMenu', source('TGPhotoEditor'))

    def test_choices_open_as_moderns_own_sheet(self):
        presenter = declaration('TGModern', '    func tgChoiceSheet<')
        self.assertIn('sheet(item: item, onDismiss: onDismiss, content: content)', presenter)
        self.assertNotIn('confirmationDialog', presenter)
        self.assertNotIn('systemMenus', source('TGTheme'))
        for view in ('TGCallsViews', 'TGCommunityViews', 'TGStoriesViews', 'TGWallpaperViews'):
            self.assertIn('.tgChoiceSheet(store,', source(view))

    def test_chat_actions_keep_selection_validation(self):
        code = source('TGChatListView')
        self.assertNotIn('systemMenus', code)
        self.assertNotIn('TGModernFolderAssignment', code)
        self.assertEqual(code.count('ForEach(tgChatBatchOptions,'), 1)
        # 5.1: one sheet for both designs, in the layer both homes share (TGHomeListLayer).
        self.assertIn('TGChatActionSheet(store: store, chats: chats, request: request, modern: modern)', code)
        self.assertIn('.modifier(TGHomeListLayer(store: store, chats: chats, modern: true, removed: router.closeBeside)', source('TGModern'))

    def test_selection_forms_and_contact_actions_keep_their_values(self):
        community = source('TGCommunityViews')
        for expected in ('chosen: option.chosen', 'community.set(field, option.value)', 'danger: action.danger',
                         'community.askLink(data, nil)', 'case .text, .permissions, .invite, .admin, .restrict:',
                         'TGCommunityChip('):
            self.assertIn(expected, community)
        folder = source('TGFolderEditor')
        self.assertNotIn('Picker(t("Folder icon")', folder)
        self.assertIn('Button { choosingIcon = true }', folder)
        self.assertNotIn('systemMenus', community + folder + source('TGWallpaperViews'))
        contacts = declaration('TGContacts', 'struct TGModernContactsScreen:')
        self.assertNotIn('systemMenus', contacts)
        for expected in ('contacts.newGroup()', 'contacts.selectAll()', 'contacts.clearSelection()'):
            self.assertIn(expected, contacts)
