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
    var stops: [String: JSONValue]
    var motion: TGGradientMotion
    var hasMotion: Bool { stops.keys.contains(where: motion.enabled) }

    init(_ raw: JSONValue? = nil, stops: JSONValue? = nil, options: JSONValue? = nil) {
        var fields = raw?.object ?? [:]
        let inline = fields.removeValue(forKey: "color_stops")
        self.stops = (stops ?? inline)?.object ?? [:]
        let global = fields.removeValue(forKey: "animate_color_stops")
        let exceptions = fields.removeValue(forKey: "color_motion_exceptions")
        motion = TGGradientMotion(global: (options?["animate_color_stops"] ?? global)?.bool ?? false,
                                  csv: (options?["color_motion_exceptions"] ?? exceptions)?.string ?? "")
        values = fields
    }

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
extension TGCardAppearance {
    func colors(_ name: String) -> [String] {
        let start = text(name)
        guard TGColourStops.valid(start) else { return [] }
        return TGColourStops.gradient(stops["c:contact_" + name]) ?? [start]
    }

    func style(_ name: String, fallback: Color) -> AnyShapeStyle {
        let hex = colors(name)
        return hex.isEmpty ? AnyShapeStyle(fallback) : TGTheme.paint(hex.map(Color.init(hex:)), animated: motion.enabled("c:contact_" + name))
    }

    mutating func setColors(_ colors: [String], for name: String, animated: Bool? = nil) {
        let key = "contact_" + name
        motion.set(colors.count > 1 ? (animated ?? motion.enabled("c:" + key)) : motion.global, for: "c:" + key)
        values[key] = .string(colors.first ?? "")
        stops["c:" + key] = colors.count > 1 ? .array(colors.map(JSONValue.string)) : nil
    }

    /// The profile sheet has its own Save and Cancel. Send only the changed
    /// stops, including explicit clears for gradients removed by a reset.
    func changes(from saved: Self) -> [String: JSONValue] {
        var changes = values.filter { saved.values[$0.key] != $0.value }
        var patch = [String: JSONValue]()
        for key in Set(saved.stops.keys).union(stops.keys) where saved.stops[key] != stops[key] {
            let current = values[String(key.dropFirst(2))]?.string ?? ""
            patch[key] = stops[key] ?? .array(current.isEmpty ? [] : [.string(current)])
        }
        if !patch.isEmpty { changes["color_stops"] = .object(patch) }
        if motion != saved.motion { changes["color_motion_exceptions"] = .string(motion.csv) }
        return changes
    }
}

@available(iOS 17.0, *)
struct TGEditCardAppearance: View {
    @ObservedObject var model: TGProfileModel
    @State private var draft = TGCardAppearance()
    @State private var saved: TGCardAppearance?
    @State private var editing: TGSettingRow?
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
                        Button {
                            editing = .colour(key: "c:contact_" + suffix, label: store.t(label),
                                              value: draft.text(suffix), fallback: suffix)
                        } label: {
                            HStack {
                                Text(store.t(label))
                                Spacer()
                                Circle().fill(draft.style(suffix, fallback: .gray))
                                    .frame(width: 28, height: 28)
                                    .overlay(Circle().stroke(.tertiary))
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityValue(draft.colors(suffix).joined(separator: ", "))
                        Button(store.t("Default")) { draft.setColors([], for: suffix) }
                            .buttonStyle(.borderless).disabled(draft.text(suffix).isEmpty)
                    }
                }
                ordering("section", "Secciones", TGCardAppearance.sections, protected: "settings")
                ordering("action", "Botones", TGCardAppearance.actions, protected: "manage")
                Button(store.t("Restaurar ficha predeterminada")) {
                    var reset = TGCardAppearance(defaults)
                    reset.motion = draft.motion
                    for key in draft.stops.keys where key.hasPrefix("c:") {
                        reset.motion.set(reset.motion.global, for: key)
                    }
                    draft = reset
                }
            } else if failed {
                Button(store.t("Reintentar")) { Task { await load() } }
            } else { ProgressView() }
        }
        .modifier(TGColorStopClock(enabled: draft.hasMotion && !store.theme.reduceMotion))
        .navigationTitle(store.t("Apariencia"))
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button(store.t("Guardar")) { Task { await save() } }.disabled(saved == nil || busy || !validSizes)
            }
        }
        .sheet(item: $editing) { row in
            if case .colour(let key, let label, let start, let name) = row {
                let initial = TGColourStops(key: key, start: start, end: "",
                                            stored: TGColourStops.gradient(draft.stops[key]), fallback: "#808080")
                TGColourEditor(store: store, title: label, initial: initial, animated: draft.motion.enabled(key)) { colors, animated in
                    draft.setColors(colors, for: name, animated: animated)
                    return true
                }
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
              value["values"]?.object != nil else { failed = true; return }
        defaults = value["defaults"]
        draft = TGCardAppearance(value["values"], stops: value["color_stops"], options: value)
        saved = draft
    }

    private func save() async {
        guard !busy, validSizes, let saved, let owner = model.account else { return }
        busy = true
        defer { busy = false }
        let changes = draft.changes(from: saved)
        guard let result = await model.answer({ try await model.api.contactCardAppearance(account: .string(owner), changes: .object(changes)) }),
              let values = result["values"] else { return }
        model.profile?.card = TGCardAppearance(values, stops: result["color_stops"], options: result)
        dismiss()
    }
}
