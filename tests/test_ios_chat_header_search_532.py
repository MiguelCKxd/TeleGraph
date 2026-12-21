"""Exercise the native Settings search without the app, a device or an account."""
from pathlib import Path
import shutil
import subprocess
import unittest


APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


class ChatHeaderSearch(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swift'), 'Swift required')
    def test_header_aliases_show_the_live_switch_and_keep_list_results_separate(self):
        source = (APP / 'TGSettings.swift').read_text()

        def part(start, end):
            return source[source.index(start):source.index(end, source.index(start))]

        self.assertEqual(source.count('toggle("chat_top_gradient",'), 1)
        self.assertEqual(source.count('toggle("telegram_blur",'), 1)
        self.assertNotIn('toggle("top_gradient",', source)
        program = 'import Foundation\n'
        program += part('public enum TGSettingsTab:', '/// «Política de privacidad»')
        program += part('public struct TGSettingOption:', '/// A line of «Comprobar notificaciones»')
        program += part('func tgSettingWords(', '/// What a value of the appearance file')
        program += r'''
struct Search {
    let query = ""
    var saved = ["telegram_blur": false, "top_gradient": true, "chat_top_gradient": true]
    func t(_ key: String) -> String {
        switch key {
        case "Chat header gradient": "Dégradé du bandeau"
        case "Top gradient": "Dégradé supérieur"
        case "Telegram blur": "Flou Telegram"
        default: key
        }
    }
    func sections(_ tab: TGSettingsTab, searching: Bool) -> [TGSettingSection] {
        guard tab == .appearance else { return [] }
        func toggle(_ key: String, _ label: String) -> TGSettingRow {
            .toggle(key: "p:" + key, label: label, on: saved[key] == true)
        }
        return [
            TGSettingSection(title: "Colores", rows: [
                .toggle(key: "p:other", label: "Degradado de burbujas", on: false)
            ]),
            TGSettingSection(title: "Navegación", rows: [
                toggle("header_stories", "Historias en la cabecera de la lista de chats")
            ]),
            TGSettingSection(title: "Lista de chats", rows: [
'''
        program += part('toggle("archive_row",', 'toggle("pinned_background",')
        program += r'''
            ]),
            TGSettingSection(title: "Mensajes y burbujas", rows: [
'''
        program += part('toggle("chat_top_gradient",', 'choose("bubble_alignment",')
        program += r'''
            ]),
            TGSettingSection(title: "Stickers", rows: [
                .toggle(key: "n:keep_picker", label: "Picker", on: false)
            ])
        ]
    }
'''
        program += part('private func searchAliases(', '// MARK: what a row does')
        program += r'''
}
var search = Search()
@MainActor func keys(_ query: String) -> [String] {
    search.matches(query).flatMap { $0.section.rows.map(\.key) }
}
let chat = "p:chat_top_gradient"
for query in ["DIFUMINADO", "desenfoque", "cabecera", "blur", "degradado",
              "Chat header gradient", "difuminado de la cabecera del chat",
              "difuminado dentro de un chat", "desenfoque conversacion", "degrade du bandeau"] {
    let results = keys(query)
    precondition(results.first == chat && results.filter { $0 == chat }.count == 1, query)
}
let list = "p:telegram_blur"
for query in ["desenfoque lista", "chat list header gradient", "cabecera de la lista de chats",
              "Difuminado de la cabecera de la lista de chats", "Degradado superior",
              "Telegram blur", "Top gradient", "degrade superieur", "flou telegram"] {
    precondition(keys(query) == [list], query)
}
precondition(keys("historias en la cabecera de la lista de chats") == ["p:header_stories"])
precondition(keys("difuminado de la cabecera del chat") == [chat])
precondition(keys("chat header gradient") == [chat])
precondition(keys("degradado de burbujas") == ["p:other"])
precondition(keys("close picker sticker") == ["n:keep_picker"])
precondition(keys("menú").isEmpty)
precondition(keys("difum").contains(chat))
precondition(keys("  ").isEmpty)

for enabled in [true, false] {
    search.saved["telegram_blur"] = enabled
    let rows = search.sections(.appearance, searching: false).flatMap(\.rows)
    precondition(!rows.contains { $0.key == "p:top_gradient" })
    precondition(rows.contains(.toggle(key: list, label: "Difuminado de la cabecera de la lista de chats", on: enabled)))
    precondition(rows.contains(.toggle(key: chat, label: "Difuminado de la cabecera del chat", on: true)))
    precondition(keys("degradado superior") == [list])
    precondition(keys("degradado").first == chat)
}
'''
        subprocess.run(['swift', '-swift-version', '6', '-'], input=program, text=True, check=True)
