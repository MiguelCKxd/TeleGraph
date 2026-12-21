import SwiftUI

struct TGCardAppearance: Hashable, Sendable {
    static let sections = [("info", "Informacion"), ("photos", "Photos"), ("files", "Files"), ("audio", "Audio"),
                           ("voice", "Voice messages"), ("links", "Links"), ("gifs", "GIF"), ("saved", "Saved"),
                           ("polls", "Encuestas"),
                           ("posts", "Publicaciones"), ("gifts", "Regalos"), ("profile_music", "Música del perfil"),
                           ("similar", "Canales similares"), ("settings", "Ajustes")]
    static let actions = [("message", "Abrir chat"), ("call", "Call"), ("video_call", "Video call"),
                          ("notifications", "Notifications"), ("edit_contact", "Edit contact"), ("share", "Share contact"),
                          ("add_username", "Add by username"), ("membership", "Unirse / salir"), ("edit_self", "Editar mi perfil"),
                          ("profile_design", "Diseño del perfil"), ("refresh", "Actualizar"), ("manage", "Ajustes")]
    var values: [String: JSONValue]
    init(_ raw: JSONValue? = nil) { values = raw?.object ?? [:] }

    func text(_ key: String) -> String { values["contact_" + key]?.string ?? "" }
    func number(_ key: String, _ fallback: Int) -> Int { values["contact_" + key]?.int.map(Int.init) ?? fallback }
    var padding: CGFloat { ["compact": 8, "spacious": 24][text("density")] ?? 16 }
    var width: CGFloat { CGFloat(number("card_width", 620)) }
    var avatar: CGFloat { CGFloat(number("avatar_size", 96)) }
    var centered: Bool { text("alignment") == "center" }
    var round: Bool { values["contact_round_avatar"]?.bool != false }
    func order(_ group: String) -> [String] {
        var order = values["contact_" + group + "_order"]?.array?.compactMap(\.string)
            ?? (group == "section" ? Self.sections : Self.actions).map(\.0)
        // Older local snapshots have an explicit order without the new tab.
        if group == "section", !order.contains("saved") {
            order.insert("saved", at: order.firstIndex(of: "gifs").map { $0 + 1 } ?? order.endIndex)
        }
        return order
    }
    func hidden(_ group: String) -> [String] { values["contact_hidden_" + group + "s"]?.array?.compactMap(\.string) ?? [] }
    func visible(_ group: String) -> [String] { order(group).filter { !hidden(group).contains($0) } }
}

@available(iOS 17.0, *)
struct TGEditCardAppearance: View {
    @ObservedObject var model: TGProfileModel
    @State private var draft = TGCardAppearance()
    @State private var saved: [String: JSONValue]?
    @State private var defaults: JSONValue?
    @State private var busy = false
    @State private var failed = false
    @Environment(\.dismiss) private var dismiss
    var store: TGStore { model.store }

    var body: some View {
        Form {
            if saved != nil {
                choice("density", "Densidad", [("compact", "Compacta"), ("comfortable", "Normal"), ("spacious", "Amplia")])
                choice("alignment", "Alineación", [("left", "Al inicio"), ("center", "Centrada")])
                size("card_width", "Ancho de la tarjeta (px)", 320...1200)
                size("avatar_size", "Tamaño del avatar (px)", 48...192)
                size("border_width", "Grosor del borde (px)", 0...8)
                Toggle(store.t("Avatar circular"), isOn: Binding(get: { draft.round }, set: { draft.values["contact_round_avatar"] = .bool($0) }))
                ForEach([("background", "Fondo de cabecera"), ("text", "Texto de cabecera"), ("accent", "Acento del avatar"),
                         ("border_color", "Borde de cabecera")], id: \.0) { suffix, label in
                    HStack {
                        ColorPicker(store.t(label), selection: Binding(get: {
                            Color(hex: draft.text(suffix).isEmpty ? "#808080" : draft.text(suffix))
                        }, set: { color in
                            var red: CGFloat = 0, green: CGFloat = 0, blue: CGFloat = 0, alpha: CGFloat = 0
                            guard UIColor(color).getRed(&red, green: &green, blue: &blue, alpha: &alpha) else { return }
                            let rgb = [red, green, blue].map { Int((min(1, max(0, $0)) * 255).rounded()) }
                            draft.values["contact_" + suffix] = .string(String(format: "#%02x%02x%02x", rgb[0], rgb[1], rgb[2]))
                        }), supportsOpacity: false)
                        Button(store.t("Default")) { draft.values["contact_" + suffix] = .string("") }
                            .buttonStyle(.borderless).disabled(draft.text(suffix).isEmpty)
                    }
                }
                ordering("section", "Secciones", TGCardAppearance.sections, protected: "settings")
                ordering("action", "Botones", TGCardAppearance.actions, protected: "manage")
                Button(store.t("Restaurar ficha predeterminada")) { draft = TGCardAppearance(defaults) }
            } else if failed {
                Button(store.t("Reintentar")) { Task { await load() } }
            } else { ProgressView() }
        }
        .navigationTitle(store.t("Apariencia"))
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button(store.t("Guardar")) { Task { await save() } }.disabled(saved == nil || busy || !validSizes)
            }
        }
        .task { await load() }
    }

    private var validSizes: Bool {
        (320...1200).contains(draft.number("card_width", 620))
            && (48...192).contains(draft.number("avatar_size", 96))
            && (0...8).contains(draft.number("border_width", 0))
    }
    private func size(_ key: String, _ label: String, _ range: ClosedRange<Int>) -> some View {
        let binding = Binding(get: { draft.number(key, range.lowerBound) },
                              set: { draft.values["contact_" + key] = .number(Double($0)) })
        let title = store.t(label)
        return LabeledContent(title) {
            TextField(title, value: binding, format: .number.grouping(.never))
                .keyboardType(.numberPad).multilineTextAlignment(.trailing)
                .frame(minWidth: 42, maxWidth: 72)
            Stepper(title, value: binding, in: range).labelsHidden()
        }
    }

    private func choice(_ key: String, _ label: String, _ items: [(String, String)]) -> some View {
        Picker(store.t(label), selection: Binding(get: { draft.text(key) }, set: { draft.values["contact_" + key] = .string($0) })) {
            ForEach(items, id: \.0) { id, name in Text(store.t(name)).tag(id) }
        }
    }

    private func ordering(_ group: String, _ label: String, _ names: [(String, String)], protected: String) -> some View {
        let titles = Dictionary(uniqueKeysWithValues: names)
        return DisclosureGroup(store.t(label)) {
            ForEach(draft.order(group), id: \.self) { key in
                let order = draft.order(group)
                HStack {
                    Toggle(store.t(titles[key] ?? key), isOn: Binding(get: { !draft.hidden(group).contains(key) }, set: { visible in
                        var hidden = draft.hidden(group).filter { $0 != key }
                        if !visible { hidden.append(key) }
                        draft.values["contact_hidden_" + group + "s"] = .array(hidden.map(JSONValue.string))
                    })).disabled(key == protected)
                    ForEach([-1, 1], id: \.self) { direction in
                        Button {
                            guard let i = order.firstIndex(of: key), order.indices.contains(i + direction) else { return }
                            var next = order
                            next.swapAt(i, i + direction)
                            draft.values["contact_" + group + "_order"] = .array(next.map(JSONValue.string))
                        } label: { Image(systemName: direction < 0 ? "arrow.up" : "arrow.down") }
                        .buttonStyle(.borderless)
                        .accessibilityLabel(store.t(direction < 0 ? "Subir" : "Bajar") + " · " + store.t(titles[key] ?? key))
                        .disabled(direction < 0 ? key == order.first : key == order.last)
                    }
                }
            }
        }
    }

    private func load() async {
        guard let owner = model.account else { return }
        failed = false
        guard let value = await model.answer({ try await model.api.contactCardAppearance(account: .string(owner)) }),
              let original = value["values"]?.object else { failed = true; return }
        saved = original
        defaults = value["defaults"]
        draft = TGCardAppearance(value["values"])
    }

    private func save() async {
        guard !busy, validSizes, let saved, let owner = model.account else { return }
        busy = true
        defer { busy = false }
        let changes = draft.values.filter { saved[$0.key] != $0.value }
        guard let result = await model.answer({ try await model.api.contactCardAppearance(account: .string(owner), changes: .object(changes)) }),
              let values = result["values"] else { return }
        model.profile?.card = TGCardAppearance(values)
        dismiss()
    }
}
