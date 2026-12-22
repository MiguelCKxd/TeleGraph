// Run with swift tests/test_ios_chat_menu_532.swift. Only a temporary defaults suite is used.
import Foundation

let app = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
    .appendingPathComponent("native/ios/App")
let settings = try String(contentsOf: app.appendingPathComponent("TGSettings.swift"), encoding: .utf8)
let modern = try String(contentsOf: app.appendingPathComponent("TGModern.swift"), encoding: .utf8)
func section(_ text: String, _ from: String, _ to: String) -> String {
    let start = text.range(of: from)!.lowerBound
    let end = text[start...].range(of: to)!.lowerBound
    return String(text[start..<end])
}

let menuRow = section(modern, "private func chatMenuRow", "private func row(_ chat:")
precondition(menuRow.contains("if chatListMenu == .system"))
precondition(menuRow.contains("content.contextMenu") && menuRow.contains("TGReadOnlyChatPeek(store: store, chat: chat)"))
precondition(menuRow.contains("TGDeferred { menu(chat, nested: true) }"))
precondition(menuRow.contains("TGPeekGesture(feedback: showPressFeedback, glass: glassFolders) { if !editingList { peek.show(chat, in: store) } }"))
precondition(!menuRow.contains("markRead") && !menuRow.contains("path.append"))
precondition(modern.contains("@AppStorage(TGChatListMenuStyle.preference) private var chatListMenu: TGChatListMenuStyle = .telegraph"))
precondition(modern.contains("TGMenuOpener(token: systemMenu.token)") && modern.contains("Button { peek.show(chat, in: store) }"))
precondition(modern.contains("store.conversation.previewNext = chat.id; path.append(.chat(chat))"))
let save = section(settings, #"case "ios" where name == "chat_list_menu":"#, #"case "s":"#)
precondition(save.contains("style.save()") && !save.contains("await"))

// Use the production preferences, labels, row and search code without constructing the network store.
var program = "import Foundation\n"
program += section(settings, "public enum TGSettingsTab:", "/// «Política de privacidad»")
program += section(settings, "public struct TGSettingOption:", "/// A line of «Comprobar notificaciones»")
program += section(settings, "func tgSettingWords(", "/// What a value of the appearance file")
program += """
struct Fixture {
    let query = ""
    let defaults: UserDefaults
    func t(_ key: String) -> String { key }
    func sections(_ tab: TGSettingsTab, searching: Bool) -> [TGSettingSection] {
        guard tab == .appearance else { return [] }
        return [TGSettingSection(title: "Navegación y controles", rows: [

"""
let navigation = section(settings, "TGSettingSection(title: t(\"Navegación y controles\")", "TGSettingSection(title: t(\"Lista de chats\")")
program += section(navigation, #".choice(key: "ios:chat_list_menu""#, #"choose("list_title_mode""#)
    .replacingOccurrences(of: "TGChatListMenuStyle.selected()", with: "TGChatListMenuStyle.selected(in: defaults)")
program += "])]\n}\n"
program += section(settings, "private func searchAliases(", "// MARK: what a row does")
program += #"""
}
let suite = "tg-test-menu-\(UUID().uuidString)"
let defaults = UserDefaults(suiteName: suite)!
defer { defaults.removePersistentDomain(forName: suite) }
let settings = Fixture(defaults: defaults)
for (value, label) in [(nil as String?, "TeleGraph"), ("system", "Sistema (iOS)"),
                       ("telegraph", "TeleGraph"), ("unknown", "TeleGraph")] {
    if let value, let style = TGChatListMenuStyle(rawValue: value) { style.save(in: defaults) }
    else { defaults.set(value, forKey: TGChatListMenuStyle.preference) }
    let fresh = UserDefaults(suiteName: suite)!
    precondition(TGChatListMenuStyle.selected(in: fresh) == (value == "system" ? .system : .telegraph))
    for query in ["menú contextual", "vista previa", "menú del chat", "sistema", "TeleGraph", "long press", "miniatura"] {
        let rows = settings.matches(query).flatMap(\.section.rows)
        precondition(rows.count == 1 && rows[0].key == "ios:chat_list_menu" && rows[0].shown == label, query)
    }
}
"""#
let child = Process()
child.executableURL = URL(fileURLWithPath: "/usr/bin/swift")
child.arguments = ["-swift-version", "6", "-"]
let input = Pipe()
child.standardInput = input
try child.run()
try input.fileHandleForWriting.write(contentsOf: Data(program.utf8))
try input.fileHandleForWriting.close()
child.waitUntilExit()
precondition(child.terminationStatus == 0)
print("OK – TeleGraph and system menu, defaults, search and read-only routes")
