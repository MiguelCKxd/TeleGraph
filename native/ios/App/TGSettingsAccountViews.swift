// 4.0 phase 3o: the sheets of «Cuenta» and «Telegram Premium» (TGSettingsAccount.swift), in «Clásico» and
// «Moderno»: the app lock's forms, Telegram's colours and «Nombres de chats para Siri». As
// native/android/App/TGSettingsAccountViews.kt.
import SwiftUI
import UIKit

/// One of Telegram's colours: up to three in diagonal bands (the web's linear-gradient), or ∅ for the default.
@available(iOS 17.0, *)
struct TGSwatch: View {
    let colors: [String]
    var side: CGFloat = 28
    var chosen = false
    /// Clásico draws its colours as squares, like the colour rows of Appearance.
    var round = true
    @Environment(\.tgTheme) private var theme

    var body: some View {
        Group {
            if colors.isEmpty {
                Text("∅").font(.system(size: side * 0.55)).foregroundStyle(theme.muted)
                    .frame(width: side, height: side)
            } else {
                LinearGradient(stops: colors.enumerated().flatMap { index, colour -> [Gradient.Stop] in
                    // Hard edges between bands, as Telegram draws a name of two or three colours.
                    let start = CGFloat(index) / CGFloat(colors.count), end = CGFloat(index + 1) / CGFloat(colors.count)
                    return [.init(color: Color(hex: colour), location: start), .init(color: Color(hex: colour), location: end)]
                }, startPoint: .topLeading, endPoint: .bottomTrailing)
                .frame(width: side, height: side)
            }
        }
        .clipShape(round ? AnyShape(Circle()) : AnyShape(Rectangle()))
        .overlay((round ? AnyShape(Circle()) : AnyShape(Rectangle())).stroke(chosen ? theme.strong : theme.line, lineWidth: chosen ? 3 : 1))
    }
}

/// Turning the app lock on, changing its password or turning it off (enableLock, changeLock, disableLock).
@available(iOS 17.0, *)
struct TGSettingPinForm: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let form: TGPinForm
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var typed: [String]

    init(store: TGStore, settings: TGSettings, form: TGPinForm, modern: Bool) {
        self.store = store
        self.settings = settings
        self.form = form
        self.modern = modern
        _typed = State(initialValue: Array(repeating: "", count: form.fields.count))
    }

    var body: some View {
        TGComposeForm(store: store, title: form.title, action: form.action, modern: modern,
                      ready: typed.count >= form.fields.count && !typed.contains(where: \.isEmpty),
                      submit: { await settings.pin(form, typed) }, close: settings.dismiss) {
            ForEach(Array(form.fields.enumerated()), id: \.offset) { index, field in
                // 5.0.1: a quick second submit can bring a step with more fields into the same sheet.
                TGComposeField(label: field.label, text: Binding(
                    get: { typed.indices.contains(index) ? typed[index] : "" },
                    set: { value in
                        if typed.count < form.fields.count { typed += Array(repeating: "", count: form.fields.count - typed.count) }
                        if typed.indices.contains(index) { typed[index] = value }
                    }), modern: modern, prompt: field.hint.isEmpty ? nil : field.hint,
                               secure: true)
            }
            if !form.note.isEmpty {
                Text(form.note).font(modern ? theme.font(.footnote) : theme.ems(0.82)).foregroundStyle(modern ? theme.secondary : theme.muted)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

/// «Name color» or «Profile color»: the default, then Telegram's choices; one closes the sheet and is saved.
@available(iOS 17.0, *)
struct TGSettingPaletteSheet: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let palette: TGPalette
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    private var swatches: some View {
        TGFlow(spacing: 10) {
            swatch([], nil, store.t("Default"))
            ForEach(palette.options) { option in swatch(option.colors, option.id, option.colors.joined(separator: " ")) }
        }
    }

    private func swatch(_ colors: [String], _ id: Int?, _ label: String) -> some View {
        let chosen = palette.current == id
        return Button { [weak settings, field = palette.field] in
            settings?.then { [weak settings] in await settings?.setColor(field, id) }
        } label: {
            TGSwatch(colors: colors, side: 38, chosen: chosen, round: modern).frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
        .accessibilityAddTraits(chosen ? .isSelected : [])
    }

    var body: some View {
        if modern {
            TGModernToolSheet(store: store, title: palette.title, close: store.t("Cancelar"), onClose: settings.dismiss) { swatches }
        } else {
            TGSheet(title: palette.title) {
                swatches.padding(.horizontal, theme.emLength(0.6)).padding(.bottom, theme.emLength(0.4))
                TGSheetItem(store.t("Cancelar"), action: settings.dismiss)
            }
        }
    }
}

/// Search only changes the rows on screen. Bulk selection always includes hidden matches.
@available(iOS 17.0, *)
struct TGNamedSelectionRows<Item: Identifiable>: View {
    let store: TGStore
    let items: [Item]
    let name: KeyPath<Item, String>
    @Binding var chosen: Set<Item.ID>
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var query = ""

    private var shown: [Item] {
        let wanted = query.trimmingCharacters(in: .whitespacesAndNewlines)
        if wanted.isEmpty { return items }
        return items.filter { $0[keyPath: name].range(of: wanted, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
    }

    private func binding(_ id: Item.ID) -> Binding<Bool> {
        Binding(get: { chosen.contains(id) }, set: { on in if on { chosen.insert(id) } else { chosen.remove(id) } })
    }

    @ViewBuilder private var commands: some View {
        if modern {
            Button(store.t("Select all")) { chosen = Set(items.map(\.id)) }.foregroundStyle(theme.controlStrongStyle)
            Button(store.t("Desmarcar todos")) { chosen.removeAll() }.foregroundStyle(theme.controlStrongStyle)
        } else {
            TGButton(store.t("Select all")) { chosen = Set(items.map(\.id)) }
            TGButton(store.t("Desmarcar todos")) { chosen.removeAll() }
        }
    }

    var body: some View {
        let visible = shown
        TGComposeField(label: store.t("Buscar"), text: $query, modern: modern)
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
        ViewThatFits(in: .horizontal) {
            HStack(spacing: modern ? 16 : theme.emLength(0.3)) { commands }.fixedSize(horizontal: true, vertical: false)
            VStack(alignment: .leading, spacing: 10) { commands }
        }
        .disabled(items.isEmpty)
        if visible.isEmpty {
            Text(store.t("Sin resultados.")).font(modern ? theme.font(.body) : theme.ems(0.9)).foregroundStyle(theme.muted)
        } else {
            LazyVStack(alignment: .leading, spacing: modern ? 14 : theme.emLength(0.6)) {
                ForEach(visible) { item in
                    TGComposeToggle(label: item[keyPath: name], isOn: binding(item.id), modern: modern)
                }
            }
        }
    }
}

/// «Nombres de chats para Siri» (chooseSiriChats): the account's chats to tick, with a search, all or none and «Guardar».
@available(iOS 17.0, *)
struct TGSettingSiriSheet: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let chats: [TGSiriChat]
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var chosen: Set<Int64>

    init(store: TGStore, settings: TGSettings, chats: [TGSiriChat], modern: Bool) {
        self.store = store
        self.settings = settings
        self.chats = chats
        self.modern = modern
        _chosen = State(initialValue: Set(chats.filter(\.selected).map(\.id)))
    }

    var body: some View {
        TGComposeForm(store: store, title: store.t("Nombres de chats para Siri"), action: store.t("Guardar"), modern: modern, ready: true,
                      submit: { await settings.saveSiri(chosen) }, close: settings.dismiss) {
            Text(store.t("Siri podrá usar los nombres de los chats que selecciones en esta cuenta."))
                .font(modern ? theme.font(.footnote) : theme.ems(0.9)).foregroundStyle(modern ? theme.secondary : theme.text)
                .fixedSize(horizontal: false, vertical: true)
            TGNamedSelectionRows(store: store, items: chats, name: \.name, chosen: $chosen, modern: modern)
        }
    }
}
