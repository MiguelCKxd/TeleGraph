"""System action/choice menus in Moderno. No app, device or live account."""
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

    def test_caption_second_tap_switches_only_the_menu(self):
        editor = source('TGPhotoEditor')
        marks = declaration('TGPhotoEditor', '    func marks(_ size:', '\n    }')
        self.assertIn('if objectMenu, panel == .draw, let chosen, chosen.caption != nil', marks)
        self.assertIn('if theme.systemMenus', marks)
        self.assertIn('TGPhotoTextMenu(store:', marks)
        self.assertIn('TGPhotoObjectMenu(store:', marks)
        for action in ('remove: { removeObject(chosen) }', 'edit: { editObject(chosen) }',
                       'duplicate: { add(chosen.duplicate()) }'):
            self.assertEqual(marks.count(action), 2)
        self.assertIn('objectMenu = show && item.caption != nil', editor)
        self.assertIn('hold: decal.caption == nil ? nil : edit', source('TGPhotoTools'))
        menu = declaration('TGPhotoEditor', 'private struct TGPhotoTextMenu:')
        for key in ('Delete', 'Editar', 'Duplicate'):
            self.assertIn('UIAction(title: menu.store.t("' + key + '")', menu)
        for fragment in ('attributes: .destructive', 'interaction.presentEditMenu(', 'interaction.dismissMenu()',
                         'interaction.updateVisibleMenuPosition(', 'accessibilityPerformEscape()', 'willDismissMenuFor'):
            self.assertIn(fragment, menu)

    @unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift')
    def test_caption_menu_targets_rotated_text_and_stays_inside_the_canvas(self):
        target = declaration('TGPhotoEditor', '    static func target(in size:', '\n    }')
        swift = '''import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif
enum Anchor {
''' + target + '''
}
let size = CGSize(width: 320, height: 640)
let extent = CGSize(width: 140, height: 48)
let center = CGPoint(x: 0.5, y: 0.5)
let original = Anchor.target(in: size, center: center, extent: extent, angle: 0)
precondition(original == CGRect(x: 80, y: 290, width: 160, height: 60))
let rotated = Anchor.target(in: size, center: center, extent: extent, angle: .pi / 2)
precondition(abs(rotated.width - 60) < 0.001 && abs(rotated.height - 160) < 0.001)
for frame in [size, CGSize(width: 260, height: 260), CGSize(width: 640, height: 250)] {
    let canvas = CGRect(origin: .zero, size: frame)
    for location in [CGPoint.zero, center, CGPoint(x: 1, y: 0), CGPoint(x: 0, y: 1), CGPoint(x: 1, y: 1)] {
        for angle: CGFloat in [0, .pi / 4, -.pi / 2, .pi] {
            let rect = Anchor.target(in: frame, center: location, extent: extent, angle: angle)
            precondition(!rect.isEmpty && canvas.contains(rect))
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'anchor'
            subprocess.run(['swiftc', '-swift-version', '6', '-', '-o', exe], input=swift, text=True, check=True)
            subprocess.run([exe], check=True)

    def test_apple_dialog_and_sheet_are_mutually_exclusive(self):
        presenter = declaration('TGModern', 'private struct TGChoicePresenter<')
        for expected in ('modern && theme.systemMenus', 'dialog == nil ? item : nil', 'item?.id == id',
                         '.confirmationDialog(', 'Text(menu.note)', 'choice.chosen', 'choice.danger ? .destructive',
                         'role: .cancel', 'store.revision == revision', '!store.locked', 'await choice.work()'):
            self.assertIn(expected, presenter)
        self.assertIn('modern && nativeDialogs', source('TGTheme'))
        for view in ('TGCallsViews', 'TGCommunityViews', 'TGStoriesViews', 'TGWallpaperViews'):
            self.assertIn('.tgChoiceSheet(store,', source(view))

    def test_chat_actions_keep_selection_validation_and_folder_refresh(self):
        code = source('TGChatListView')
        actions = declaration('TGChatListView', 'struct TGChatSelectionBar:')
        self.assertEqual(code.count('ForEach(tgChatBatchOptions,'), 2)
        for expected in ('modern && theme.systemMenus', 'Menu {', 'batch(request, option.0, true)',
                         'batch(request, option.0, false)', 'chats.valid(request)', 'presenting: deleting',
                         'batch(request, "delete", true)', 'chats.selection.subtract(request.peers)'):
            self.assertIn(expected, actions)
        folders = declaration('TGChatListView', 'struct TGModernFolderAssignment:')
        for expected in ('await chats.loadMembership(request)', 'await chats.applyFolder(folder, request: request)',
                         'folder.chats.contains', 'No folders yet.', 'Reintentar', 'chats.actionSheet?.id == request.id'):
            self.assertIn(expected, folders)
        self.assertIn('case .television: return nil', source('TGModern'))
        self.assertIn('TGChatActionSheet(store: store, chats: chats, request: request, modern: true)', source('TGModern'))

    def test_selection_forms_and_contact_actions_keep_their_values(self):
        community = source('TGCommunityViews')
        for expected in ('chosen: option.chosen', 'community.set(field, option.value)', 'danger: action.danger',
                         'community.askLink(data, nil)', 'case .text, .permissions, .invite, .admin, .restrict:',
                         'selection: $duration', 'tag(Optional(choice.value))', 'TGCommunityChip('):
            self.assertIn(expected, community)
        folder = source('TGFolderEditor')
        self.assertIn('Picker(t("Folder icon"), selection: $icon)', folder)
        self.assertIn('Button { choosingIcon = true }', folder)
        self.assertIn('Text(tgSyncLabel(store, choice, editor.chat)).tag(choice)', source('TGWallpaperViews'))
        contacts = declaration('TGContacts', 'struct TGModernContactsScreen:')
        for expected in ('if theme.systemMenus', 'if !theme.systemMenus', 'contacts.newGroup()', 'shareSelection(chosen)',
                         'contacts.selectAll()', 'contacts.clearSelection()'):
            self.assertIn(expected, contacts)
