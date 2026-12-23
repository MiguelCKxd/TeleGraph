// 4.0 phase 3n: what TGSettings.swift draws, in «Clásico» and «Moderno»: «Ajustes» with its search, its tabs and
// its rows, the sheets over it (a list's choices, a text or a number, a colour, the default reaction, checking
// notifications, both histories, a period, «Ir a la descarga» and the questions), and Telegram's notification
// settings over any screen. As native/android/App/TGSettingsViews.kt.
import PhotosUI
import SwiftUI
import Combine
import UIKit

@available(iOS 17.0, *)
extension TGTheme {
    /// The theme's colour the web names (--text, --bg, --strong...): what a colour row shows while it is unset.
    func named(_ name: String) -> Color {
        switch name {
        case "bg": background
        case "strong": strong
        case "panel": panel
        case "selected": selected
        case "muted": muted
        case "line": line
        case "chatSeparator": chatSeparatorColor
        case "missedCall": .red
        case "systemBadge": .red
        case "systemBadgeText": .white
        default: text
        }
    }
}

/// A colour typed as #rrggbb, or nil.
private func tgHex(_ value: String) -> Color? {
    let text = value.trimmingCharacters(in: .whitespaces)
    return text.range(of: "^#[0-9a-fA-F]{6}$", options: .regularExpression) == nil ? nil : Color(hex: text)
}

/// iPad apps on Mac can receive just one "continuous" event, even for a single click.
/// Coalesce drags and finish any outstanding save before starting the next one.
@MainActor
final class TGColourUpdates {
    private let save: (String) async -> Bool
    private var delay: Task<Void, Never>?
    private var pending: String?
    private var saved: String?
    private var writing = false

    init(save: @escaping (String) async -> Bool) { self.save = save }

    func select(_ hex: String, continuous: Bool) {
        delay?.cancel()
        pending = hex
        guard continuous else { flush(); return }
        delay = Task { [weak self] in
            do { try await Task.sleep(nanoseconds: 180_000_000) } catch { return }
            self?.flush()
        }
    }

    func flush() {
        delay?.cancel()
        delay = nil
        guard !writing, let hex = pending else { return }
        pending = nil
        guard saved != hex else { return }
        writing = true
        Task {
            if await save(hex) { saved = hex }
            writing = false
            if delay == nil { flush() }
        }
    }
}

/// The system's colour picker (UIColorPickerViewController) over whatever shows: each colour chosen (a touch
/// that ends, a swatch, the eyedropper, a value typed) goes to `chosen` as #rrggbb.
@MainActor
final class TGColourPicker: NSObject, UIColorPickerViewControllerDelegate, UIAdaptivePresentationControllerDelegate {
    /// The one up, kept while it shows (the picker holds its delegate weakly).
    private static var shown: TGColourPicker?
    private let updates: TGColourUpdates

    private init(chosen: @escaping (String) async -> Bool) {
        updates = TGColourUpdates(save: chosen)
    }

    static func present(title: String, colour: Color, in window: UIWindow?, chosen: @escaping (String) async -> Bool) {
        guard let window, !window.isHidden, var top = window.rootViewController else { return }
        while let next = top.presentedViewController, !next.isBeingDismissed { top = next }
        // 5.1: a double tap does not stack a second picker, and a screen still sliding in or out is not asked to
        // present (UIKit drops that silently and the helper stayed in memory with its closures).
        guard !(top is UIColorPickerViewController), !top.isBeingPresented, !top.isBeingDismissed else { return }
        let helper = TGColourPicker(chosen: chosen)
        let picker = UIColorPickerViewController()
        if TGMac.running {
            // macOS supplies its compact swatch grid even in a full iPad-sized sheet.
            picker.modalPresentationStyle = .popover
            picker.loadViewIfNeeded()
            picker.preferredContentSize = CGSize(width: 274, height: 314)
            if let popover = picker.popoverPresentationController {
                popover.sourceView = top.view
                popover.sourceRect = CGRect(x: top.view.bounds.midX, y: top.view.bounds.midY, width: 1, height: 1)
                popover.permittedArrowDirections = []
            }
        }
        picker.title = title
        picker.supportsAlpha = false
        picker.selectedColor = UIColor(colour)
        picker.delegate = helper
        shown = helper
        top.present(picker, animated: true) {
            if picker.presentingViewController == nil, shown === helper { shown = nil }
        }
        picker.presentationController?.delegate = helper
    }

    func colorPickerViewController(_ viewController: UIColorPickerViewController, didSelect color: UIColor, continuously: Bool) {
        guard Self.shown === self, let value = Self.hex(color) else { return }
        updates.select(value, continuous: continuously)
    }

    static func hex(_ color: UIColor) -> String? {
        var red: CGFloat = 0, green: CGFloat = 0, blue: CGFloat = 0, alpha: CGFloat = 0
        guard color.getRed(&red, green: &green, blue: &blue, alpha: &alpha) else { return nil }
        func part(_ value: CGFloat) -> Int { Int((min(1, max(0, value)) * 255).rounded()) }
        return String(format: "#%02x%02x%02x", part(red), part(green), part(blue))
    }

    func colorPickerViewControllerDidFinish(_ viewController: UIColorPickerViewController) {
        finish()
    }

    func presentationControllerDidDismiss(_ presentationController: UIPresentationController) {
        finish()
    }

    private func finish() {
        updates.flush()
        if Self.shown === self { Self.shown = nil }
    }
}

/// No save while dragging in the system picker. A user can preview the
/// complete gradient, type a precise value, or cancel the whole edit.
@available(iOS 17.0, *)
struct TGColourEditor: View {
    private let store: TGStore
    private let title: String
    private let persist: ([String], Bool) async -> Bool
    @State private var animate: Bool
    @Environment(\.dismiss) private var dismiss
    @State private var origin = TGWindowReference()
    @State private var draft: TGColourStops
    @State private var hex: String
    @State private var edit = UUID()
    @State private var saving = false
    @State private var failed = false
    @FocusState private var typing: Bool

    init(settings: TGSettings, row: TGSettingRow, fallback: Color) {
        let color = TGColourPicker.hex(UIColor(fallback)) ?? "#000000"
        self.init(store: settings.store, title: row.label, initial: settings.colourStops(row, fallback: color),
                  animated: settings.colourMotion(row)) { colors, animated in
            await settings.saveColours(row, colors, animated: animated)
        }
    }

    init(store: TGStore, title: String, initial: TGColourStops, animated: Bool,
         persist: @escaping ([String], Bool) async -> Bool) {
        self.store = store
        self.title = title
        self.persist = persist
        _draft = State(initialValue: initial)
        _animate = State(initialValue: animated)
        _hex = State(initialValue: initial.colors[initial.index])
    }

    private var valid: Bool { TGColourStops.valid(hex) }

    var body: some View {
        NavigationStack {
            Form {
                Section(store.t("Preview")) {
                    RoundedRectangle(cornerRadius: 16)
                        .fill(TGTheme.paint(draft.colors.map(Color.init(hex:)), animated: animate))
                        .modifier(TGColorStopClock(enabled: animate && draft.colors.count > 1 && !store.theme.reduceMotion))
                        .frame(height: 86)
                        .overlay(RoundedRectangle(cornerRadius: 16).stroke(.quaternary))
                        .accessibilityLabel(store.t("Colors"))
                        .accessibilityValue(draft.colors.joined(separator: ", "))
                        .accessibilityIdentifier("TG.colors.preview")
                        .listRowBackground(Color.clear)
                        .listRowInsets(EdgeInsets())
                }
                Section(store.t("Colors")) {
                    HStack(spacing: 6) {
                        ForEach(draft.colors.indices, id: \.self) { position in
                            swatch(position)
                        }
                    }
                    .buttonStyle(.plain)
                    .frame(maxWidth: .infinity)
                    HStack {
                        Button { pick() } label: {
                            Label(store.t("Color"), systemImage: "eyedropper")
                        }
                        .buttonStyle(.borderless)
                        .accessibilityIdentifier("TG.colors.picker")
                        TextField("#RRGGBB", text: $hex)
                            .textInputAutocapitalization(.characters)
                            .autocorrectionDisabled()
                            .font(.body.monospaced())
                            .multilineTextAlignment(.trailing)
                            .keyboardType(.asciiCapable)
                            .foregroundStyle(valid ? Color.primary : .red)
                            .focused($typing)
                            .accessibilityLabel(store.t("Color"))
                            .accessibilityIdentifier("TG.colors.hex")
                            .onChange(of: hex) { _, value in
                                let value = value.trimmingCharacters(in: .whitespacesAndNewlines)
                                let prefixed = value.hasPrefix("#") ? value : "#" + value
                                if hex != prefixed { hex = prefixed }
                                draft.set(prefixed, at: draft.index)
                            }
                    }
                    Button {
                        guard valid else { return }
                        draft.add()
                        select(draft.index)
                        pick()
                    } label: {
                        Label(store.t("Add"), systemImage: "plus.circle")
                    }
                    .disabled(!valid || draft.colors.count >= 4)
                    .accessibilityIdentifier("TG.colors.add")
                    Button(role: .destructive) {
                        draft.remove()
                        select(draft.index)
                    } label: {
                        Label(store.t("Remove"), systemImage: "minus.circle")
                    }
                    .disabled(draft.colors.count == 1)
                    .accessibilityIdentifier("TG.colors.remove")
                    if draft.colors.count > 1 {
                        Toggle(store.t("Animate gradient"), isOn: $animate)
                            .accessibilityIdentifier("TG.colors.animate")
                    }
                }
                Section {
                    Button(store.t("Restablecer")) { save(draft.reset) }
                        .accessibilityIdentifier("TG.colors.reset")
                    if failed {
                        Text(store.t("Error")).foregroundStyle(.red)
                    }
                }
            }
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancel")) { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    if saving { ProgressView() }
                    else {
                        Button(store.t("Save")) { save(draft.colors) }
                            .disabled(!valid)
                            .accessibilityIdentifier("TG.colors.save")
                    }
                }
            }
            .disabled(saving)
        }
        .interactiveDismissDisabled(saving)
        .background { TGWindowAnchor(owner: origin).frame(width: 0, height: 0) }
    }

    private func swatch(_ position: Int) -> some View {
        let selected = position == draft.index
        return Button {
            select(position)
        } label: {
            Circle().fill(Color(hex: draft.colors[position]))
                .overlay(Circle().stroke(.tertiary))
                .padding(4)
                .overlay { if selected { Circle().stroke(Color.accentColor, lineWidth: 2) } }
                .frame(width: 44, height: 44)
                .contentShape(Rectangle())
        }
        .accessibilityLabel(store.t("Color") + " " + String(position + 1))
        .accessibilityValue(draft.colors[position])
        .accessibilityAddTraits(selected ? .isSelected : [])
        .accessibilityIdentifier("TG.colors.stop.\(position)")
    }

    private func select(_ position: Int) {
        typing = false
        edit = UUID()
        draft.select(position)
        hex = draft.colors[position]
    }

    private func pick() {
        typing = false
        let request = UUID()
        edit = request
        let position = draft.index
        TGColourPicker.present(title: title, colour: Color(hex: draft.colors[position]), in: origin.window) { color in
            guard edit == request, !saving else { return false }
            draft.set(color, at: position)
            hex = color
            return true
        }
    }

    private func save(_ colors: [String]) {
        guard !saving else { return }
        typing = false
        saving = true
        failed = false
        Task {
            if await persist(colors, animate) { dismiss() }
            else { failed = true }
            saving = false
        }
    }
}

/// What a section heads while searching: its tab and its own title.
@available(iOS 17.0, *)
@MainActor
private func tgMatchTitle(_ match: TGSettingMatch, _ store: TGStore) -> String {
    let tab = store.t(match.tab.label)
    return [tab, match.section.title == tab ? "" : match.section.title].filter { !$0.isEmpty }.joined(separator: " · ")
}

/// The sections a screen shows: the chosen tab's, or what the search found under their headings.
@available(iOS 17.0, *)
@MainActor
private func tgShown(_ settings: TGSettings, _ store: TGStore) -> [(String, TGSettingSection)] {
    if !settings.query.trimmingCharacters(in: .whitespaces).isEmpty {
        return settings.matches().map { (tgMatchTitle($0, store), settings.live($0.section)) }
    }
    return settings.sections(settings.tab).map { ($0.title, settings.live($0)) }
}

// MARK: «Clásico»

/// «Ajustes» in «Clásico»: «< Ajustes», the search, the tabs and the rows of the chosen one (settingsView).
@available(iOS 17.0, *)
struct TGSettingsScreen: View {
    @ObservedObject var store: TGStore
    let tab: String?
    @StateObject private var settings: TGSettings
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    /// 4.0.1: a bottom tab's root has no «<».
    @Environment(\.tgTabRoot) private var tabRoot
    @Environment(\.tgNavigate) private var navigate
    @FocusState private var focused: Bool

    init(store: TGStore, tab: String?) {
        self.store = store
        self.tab = tab
        _settings = StateObject(wrappedValue: tab == nil ? TGTabModels.shared(store) { TGSettings(store: store) }
                                                         : TGSettings(store: store))
    }

    var body: some View {
        let searching = !settings.query.trimmingCharacters(in: .whitespaces).isEmpty
        let sections = tgShown(settings, store)
        let cloud = tgCloudSettings(settings, store)
        ZStack {
            theme.backdrop.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                TGBar {
                    if !tabRoot { TGSymbolButton("<", label: store.t("Volver")) { dismiss() } }
                    TGBarTitle(store.t("Ajustes"))
                }
                searchBox
                if !searching { tabs }
                ScrollView {
                    LazyVStack(spacing: 0) {
                        if !settings.loaded && settings.loadFailed {
                            VStack(spacing: theme.emLength(0.6)) {
                                TGEmpty(text: store.t("Sin conexion"))
                                TGButton(store.t("Retry"), primary: true) { Task { await settings.load() } }
                            }
                            .frame(minHeight: 120)
                        } else if !settings.loaded || searching && sections.isEmpty && cloud.isEmpty {
                            TGEmpty(text: store.t(settings.loaded ? "Sin resultados." : "Cargando..."), busy: !settings.loaded)
                                .frame(minHeight: 120)
                        } else {
                            if !cloud.isEmpty {
                                VStack(spacing: 0) {
                                    ForEach(cloud) { item in
                                        TGCloudLink(store: store, entry: item).foregroundStyle(theme.controlStrongStyle)
                                    }
                                }
                                .padding(.horizontal, theme.emLength(0.7))
                            }
                            ForEach(sections, id: \.1.id) { item in
                                section(item.0, item.1)
                            }
                        }
                    }
                    .padding(.bottom, theme.emLength(2))
                }
                .scrollDismissesKeyboard(.interactively)
                .id(settings.tab.rawValue + (searching ? "?" : ""))
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .task { await settings.load(TGSettingsTab(rawValue: tab ?? "")) }
        .tgSettingsSheets(store, settings, modern: false) { chat, id in open(chat, id) }
        .onChange(of: settings.route) { _, route in
            guard let route else { return }
            settings.route = nil
            navigate(route)
        }
    }

    private func open(_ chat: TGChat, _ id: Int64) {
        navigate(.chat(chat))
        Task { await store.conversation.jumpWhenOpen(chat.id, id) }
    }

    private var searchBox: some View {
        HStack(spacing: 0) {
            TextField("", text: $settings.query, prompt: TGPrompt(store.t("Buscar en ajustes"), theme))
                .focused($focused)
                .submitLabel(.search)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
            if !settings.query.isEmpty {
                Button { settings.query = "" } label: {
                    Text("×").font(theme.ems(1.2)).foregroundStyle(theme.muted).frame(minWidth: 28, minHeight: 28)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t("Cerrar"))
            }
        }
        .tgField(focused: focused)
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.5))
        .background(theme.barStyle)
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    /// `.tabs`: the chosen one framed in the text colour and bold, the rest quiet.
    private var tabs: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: theme.emLength(0.2)) {
                    ForEach(TGSettingsTab.allCases) { item in
                        let selected = item == settings.tab
                        Button {
                            focused = false
                            settings.select(item)
                        } label: {
                            Text(store.t(item.label)).font(theme.ems(1, bold: selected))
                                .foregroundStyle(selected ? theme.strong : theme.muted)
                                .tgReservingWidth(of: Text(store.t(item.label)).font(theme.ems(1, bold: true)))
                                .padding(.horizontal, theme.emLength(0.6))
                                .padding(.vertical, theme.emLength(0.25))
                                .overlay(theme.buttonShape.stroke(selected ? theme.text : .clear, lineWidth: 1))
                                .frame(minHeight: 44)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(selected ? .isSelected : [])
                        .id(item)
                    }
                }
                .padding(.horizontal, theme.emLength(0.5))
            }
            .onAppear { proxy.scrollTo(settings.tab, anchor: .center) }
            .onChange(of: settings.tab) { _, item in
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { proxy.scrollTo(item, anchor: .center) }
            }
        }
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    private func section(_ title: String, _ section: TGSettingSection) -> some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.45)) {
            if !title.isEmpty {
                Text(title).font(theme.ems(0.95, bold: true)).foregroundStyle(theme.accentFill(theme.strong)).accessibilityAddTraits(.isHeader)
                    .tgTextAlignment(theme, .sheet)
            }
            ForEach(section.rows) { row in
                TGClassicSettingRow(store: store, settings: settings, row: row) { focused = false }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, theme.emLength(0.8))
        .padding(.vertical, theme.emLength(0.6))
        .tgSeparator(theme, style: "dashed", color: theme.line)
    }
}

/// A row of «Clásico» (the web's `.setting`): its label, then its control.
@available(iOS 17.0, *)
private struct TGClassicSettingRow: View {
    @ObservedObject var store: TGStore
    @ObservedObject var settings: TGSettings
    let row: TGSettingRow
    let leave: () -> Void
    @Environment(\.tgTheme) private var theme
    @Environment(\.openURL) private var openURL

    private func tap() {
        leave()
        // «Política de privacidad» is a page of the web, opened by the system.
        if row.key == "a:privacy" { openURL(tgPrivacyURL); return }
        Task { await settings.tap(row) }
    }

    var body: some View {
        if case .number = row {
            controls.accessibilityElement(children: .ignore)
                .accessibilityLabel(row.label)
                .accessibilityValue(row.shown)
                .accessibilityAdjustableAction { direction in
                    switch direction {
                    case .increment: Task { await settings.step(row, 1) }
                    case .decrement: Task { await settings.step(row, -1) }
                    @unknown default: break
                    }
                }
                .accessibilityAction(named: store.t("Editar"), tap)
        } else {
            controls.accessibilityElement(children: .combine)
        }
    }

    @ViewBuilder private var controls: some View {
        switch row {
        case .toggle(let key, let label, let on, let note):
            VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
                line {
                    TGToggle(isOn: Binding(get: { on }, set: { value in
                        leave()
                        Task { await settings.set(key, .bool(value)) }
                    }), label: label)
                }
                if !note.isEmpty { Text(note).font(theme.ems(0.82)).foregroundStyle(theme.muted).fixedSize(horizontal: false, vertical: true) }
            }
            // Phase 5a: as the web's `<label class="setting">`, a tap anywhere on a switch's row flips it.
            .contentShape(Rectangle())
            .onTapGesture { leave(); Task { await settings.set(key, .bool(!on)) } }
        case .choice, .field:
            stacked(row.shown) { TGButton(row.shown.isEmpty ? "…" : row.shown, label: row.label + ": " + row.shown) { tap() } }
        case .number(_, let label, let value, let min, let max, _):
            // The value and both step buttons must stay legible in a narrow iPad window too.
            let stepper = HStack(spacing: theme.emLength(0.2)) {
                TGButton("−", label: label + " −") { leave(); Task { await settings.step(row, -1) } }.disabled(value <= min)
                TGButton(String(value), label: label + ": " + String(value)) { tap() }
                TGButton("+", label: label + " +") { leave(); Task { await settings.step(row, 1) } }.disabled(value >= max)
            }
            ViewThatFits(in: .horizontal) {
                HStack {
                    Text(label).font(theme.ems(0.95)).foregroundStyle(theme.textStyle)
                    Spacer(minLength: theme.emLength(0.4))
                    stepper
                }
                VStack(alignment: .leading) {
                    Text(label).font(theme.ems(0.95)).foregroundStyle(theme.textStyle)
                    stepper.minimumScaleFactor(0.65)
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
        case .colour(let key, let label, let value, let fallback):
            // The reset action is also available without opening the editor.
            VStack(alignment: .leading, spacing: theme.emLength(0.2)) {
                line {
                    Button { tap() } label: {
                        theme.buttonShape.fill(theme.swatch(key, tgHex(value) ?? theme.named(fallback)))
                            .overlay(theme.buttonShape.stroke(theme.line, lineWidth: 1))
                            .frame(width: 28, height: 28)
                            .frame(minWidth: 44, minHeight: 44)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(label)
                }
                if !value.isEmpty {
                    TGButton(store.t("Restablecer"), label: store.t("Restablecer") + ": " + label) {
                        leave()
                        Task { await settings.colour(row, "") }
                    }
                }
            }
        case .button(_, let label, let value, let danger):
            if value.isEmpty {
                TGButton(label, danger: danger) { tap() }
            } else {
                line {
                    Button { tap() } label: {
                        TGReactionEmoji(store: store, value: value, font: theme.ems(1.2), side: 24)
                            .frame(minWidth: 44, minHeight: 44)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(label + ": " + value)
                }
            }
        case .info(_, _, let value):
            stacked(value) { Text(value).font(theme.ems(0.9)).foregroundStyle(theme.muted).multilineTextAlignment(.trailing).layoutPriority(1) }
        case .note(_, let text):
            Text(text).font(theme.ems(0.82)).foregroundStyle(theme.muted).fixedSize(horizontal: false, vertical: true)
        case .link(_, let label, let value):
            line { TGButton(value.isEmpty ? ">" : value + " >", label: label + (value.isEmpty ? "" : ": " + value)) { tap() } }
        case .picture(_, let label, let path, let query):
            TGSettingPicture(store: store, label: label, path: path, query: query)
        case .swatch(_, let label, let colors):
            line {
                if colors.isEmpty {
                    TGButton(store.t("Default"), label: label + ": " + store.t("Default")) { tap() }
                } else {
                    Button { tap() } label: {
                        TGSwatch(colors: colors, round: false).frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(label)
                }
            }
        }
    }

    @Environment(\.dynamicTypeSize) private var typeSize

    private func line<Control: View>(@ViewBuilder _ control: () -> Control) -> some View {
        let layout = (typeSize.isAccessibilitySize || theme.em >= 23) ? AnyLayout(VStackLayout(alignment: .leading)) :
            AnyLayout(HStackLayout(spacing: theme.emLength(0.4)))
        return layout {
            Text(row.label).font(theme.ems(0.95)).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, alignment: .leading)
                .fixedSize(horizontal: false, vertical: true)
            control()
        }
    }

    /// A long value goes under its label instead of squeezing it into a narrow column.
    @ViewBuilder
    private func stacked<Control: View>(_ shown: String, @ViewBuilder _ control: () -> Control) -> some View {
        if row.label.count + shown.count > 36 {
            VStack(alignment: .leading, spacing: theme.emLength(0.2)) {
                Text(row.label).font(theme.ems(0.95)).foregroundStyle(theme.textStyle).fixedSize(horizontal: false, vertical: true)
                control()
            }
        } else {
            line(control)
        }
    }
}

// MARK: «Moderno»

/// «Ajustes» in «Moderno»: the system's bar, a rounded search, tabs with an underline and grouped cards of rows.
@available(iOS 17.0, *)
struct TGModernSettingsScreen: View {
    @ObservedObject var store: TGStore
    let tab: String?
    @StateObject private var settings: TGSettings
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @Namespace private var underline
    @FocusState private var focused: Bool

    init(store: TGStore, tab: String?) {
        self.store = store
        self.tab = tab
        _settings = StateObject(wrappedValue: tab == nil ? TGTabModels.shared(store) { TGSettings(store: store) }
                                                         : TGSettings(store: store))
    }

    var body: some View {
        let searching = !settings.query.trimmingCharacters(in: .whitespaces).isEmpty
        let sections = tgShown(settings, store)
        let cloud = tgCloudSettings(settings, store)
        VStack(spacing: 0) {
            searchBox
            if !searching { tabs }
            if !settings.loaded && settings.loadFailed {
                VStack(spacing: 12) {
                    Text(store.t("Sin conexion")).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
                    Button(store.t("Retry")) { Task { await settings.load() } }
                        .font(theme.font(.body, bold: true)).tint(theme.controlStrong).frame(minHeight: 44)
                }
                .frame(maxWidth: .infinity, minHeight: 120)
                Spacer(minLength: 0)
            } else if !settings.loaded || searching && sections.isEmpty && cloud.isEmpty {
                HStack(spacing: 10) {
                    if !settings.loaded { ProgressView().tint(theme.secondary) }
                    Text(store.t(settings.loaded ? "Sin resultados." : "Cargando...")).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
                }
                .frame(maxWidth: .infinity, minHeight: 120)
                Spacer(minLength: 0)
            } else {
                List {
                    if !cloud.isEmpty {
                        Section {
                            ForEach(cloud) { item in
                                TGCloudLink(store: store, entry: item)
                            }
                        }
                        .listRowBackground(theme.panel)
                    }
                    ForEach(sections, id: \.1.id) { item in
                        Section {
                            ForEach(item.1.rows) { row in
                                TGModernSettingRow(store: store, settings: settings, row: row) {
                                    TGHaptics.tap()
                                    focused = false
                                }
                                .listRowBackground(theme.panel)
                            }
                        } header: {
                            if !item.0.isEmpty {
                                Text(item.0).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).textCase(nil).accessibilityAddTraits(.isHeader)
                                    .tgTextAlignment(theme, .sheet)
                            }
                        }
                    }
                }
                .listStyle(.insetGrouped)
                .scrollContentBackground(.hidden)
                .scrollDismissesKeyboard(.interactively)
                .id(settings.tab.rawValue + (searching ? "?" : ""))
            }
        }
        // 5.1: the chosen background picture shows behind Moderno's settings as behind its other screens.
        .background { ZStack { theme.backdrop; TGBackdrop(store: store) }.ignoresSafeArea() }
        .navigationTitle(store.t("Ajustes"))
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme)
        .task { await settings.load(TGSettingsTab(rawValue: tab ?? "")) }
        .tgSettingsSheets(store, settings, modern: true) { chat, id in
            navigate(.chat(chat))
            Task { await store.conversation.jumpWhenOpen(chat.id, id) }
        }
        .onChange(of: settings.route) { _, route in
            guard let route else { return }
            settings.route = nil
            navigate(route)
        }
    }

    private var searchBox: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass").foregroundStyle(theme.muted)
            TextField("", text: $settings.query, prompt: Text(store.t("Buscar en ajustes")).foregroundStyle(theme.muted))
                .focused($focused)
                .submitLabel(.search)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .font(theme.font(.body))
                .foregroundStyle(theme.textStyle)
            if !settings.query.isEmpty {
                Button { settings.query = "" } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(theme.muted) }
                    .buttonStyle(.plain)
                    .accessibilityLabel(store.t("Cerrar"))
            }
        }
        .padding(.horizontal, 12)
        .frame(minHeight: 40)
        .tgModernField(theme)
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
    }

    private var tabs: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 18) {
                    ForEach(TGSettingsTab.allCases) { item in
                        let on = item == settings.tab
                        Button {
                            guard !on else { return }
                            TGHaptics.tap()
                            focused = false
                            settings.select(item)
                        } label: {
                            VStack(spacing: 5) {
                                Text(store.t(item.label)).font(theme.font(.subheadline, bold: on)).foregroundStyle(on ? theme.titleStyle : theme.secondaryStyle)
                                    .tgReservingWidth(of: Text(store.t(item.label)).font(theme.font(.subheadline, bold: true)))
                                ZStack {
                                    Capsule().fill(.clear).frame(height: 3)
                                    if on { Capsule().fill(theme.accentFill(theme.strong)).frame(height: 3).matchedGeometryEffect(id: "underline", in: underline) }
                                }
                            }
                            .fixedSize()
                            .frame(minHeight: 36)
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(on ? [.isSelected] : [])
                        .id(item)
                    }
                }
                .padding(.horizontal, 16)
                .animation(theme.reduceMotion ? nil : theme.spring, value: settings.tab)
            }
            .onAppear { proxy.scrollTo(settings.tab, anchor: .center) }
            .onChange(of: settings.tab) { _, item in
                withAnimation(theme.reduceMotion ? nil : theme.spring) { proxy.scrollTo(item, anchor: .center) }
            }
        }
        .padding(.top, 2)
        .overlay(alignment: .bottom) { Rectangle().fill(theme.line).frame(height: 0.5) }
    }
}

/// A row of «Moderno»'s cards: a switch, a value with its chevron, a slider, a swatch or an action.
@available(iOS 17.0, *)
private struct TGModernSettingRow: View {
    @ObservedObject var store: TGStore
    @ObservedObject var settings: TGSettings
    let row: TGSettingRow
    let touched: () -> Void
    @Environment(\.tgTheme) private var theme
    @Environment(\.openURL) private var openURL

    @Environment(\.dynamicTypeSize) private var typeSize

    private func tap() {
        touched()
        // «Política de privacidad» is a page of the web, opened by the system.
        if row.key == "a:privacy" { openURL(tgPrivacyURL); return }
        Task { await settings.tap(row) }
    }

    private var chevron: some View {
        Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(theme.muted)
    }

    var body: some View {
        if case .number = row {
            controls.accessibilityElement(children: .ignore)
                .accessibilityLabel(row.label)
                .accessibilityValue(row.shown)
                .accessibilityAdjustableAction { direction in
                    switch direction {
                    case .increment: Task { await settings.step(row, 1) }
                    case .decrement: Task { await settings.step(row, -1) }
                    @unknown default: break
                    }
                }
                .accessibilityAction(named: store.t("Editar"), tap)
        } else {
            controls.accessibilityElement(children: .combine)
        }
    }

    @ViewBuilder private var controls: some View {
        switch row {
        case .toggle(let key, let label, let on, let note):
            Toggle(isOn: Binding(get: { on }, set: { value in
                touched()
                Task { await settings.set(key, .bool(value)) }
            })) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(label).font(theme.font(.body)).foregroundStyle(theme.textStyle)
                    if !note.isEmpty { Text(note).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle) }
                }
            }
            .tint(theme.controlStrong)
        case .choice, .field:
            Button { tap() } label: {
                // “App default” and “System default” start identically in several languages.
                // Keep both choices readable, including the selected translation language.
                let fullChoice = row.key.hasPrefix("p:translation_") || TGGestureSetting.allCases.contains { row.key == "p:" + $0.rawValue }
                let compact = !typeSize.isAccessibilitySize && theme.em < 23 && !(fullChoice && row.shown.count > 18)
                let layout = compact ? AnyLayout(HStackLayout(spacing: 12)) : AnyLayout(VStackLayout(alignment: .leading))
                layout {
                    Text(row.label).font(theme.font(.body)).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, alignment: .leading)
                    // The value keeps to the right, by the chevron, as wide as it is; a long one is cut
                    // (18 letters) rather than squeezing the label.
                    let value = compact && row.shown.count > 18 ? String(row.shown.prefix(17)) + "…" : row.shown
                    Text(value).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle).lineLimit(compact ? 1 : nil).layoutPriority(1)
                        .accessibilityLabel(row.shown)
                    if compact { chevron.accessibilityHidden(true) }
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        case .number:
            TGModernNumberRow(settings: settings, row: row, tap: tap)
        case .colour(let key, let label, let value, let fallback):
            HStack(spacing: 12) {
                Button { tap() } label: {
                    HStack(spacing: 8) {
                        Text(label).font(theme.font(.body)).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, alignment: .leading)
                        Circle().fill(theme.swatch(key, tgHex(value) ?? theme.named(fallback))).overlay(Circle().stroke(theme.line, lineWidth: 1))
                            .frame(width: 26, height: 26)
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(label)
                if !value.isEmpty {
                    Button(store.t("Restablecer")) { touched(); Task { await settings.colour(row, "") } }
                        .font(theme.font(.body)).foregroundStyle(theme.controlStrongStyle).buttonStyle(.plain)
                }
            }
        case .button(_, let label, let value, let danger):
            Button { tap() } label: {
                HStack {
                    Text(label).font(theme.font(.body)).foregroundStyle(danger ? AnyShapeStyle(theme.danger) : theme.controlStrongStyle)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    if !value.isEmpty { TGReactionEmoji(store: store, value: value, font: theme.font(.body), side: 24) }
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        case .info(_, let label, let value):
            // On one line when both fit; otherwise the value goes under its label, neither cut.
            ViewThatFits(in: .horizontal) {
                HStack {
                    Text(label).font(theme.font(.body)).foregroundStyle(theme.textStyle).fixedSize()
                    Spacer(minLength: 12)
                    Text(value).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle).fixedSize()
                }
                VStack(alignment: .leading, spacing: 2) {
                    Text(label).font(theme.font(.body)).foregroundStyle(theme.textStyle)
                    Text(value).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        case .note(_, let text):
            Text(text).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
        case .link(_, let label, let value):
            Button { tap() } label: {
                HStack(spacing: 12) {
                    Text(label).font(theme.font(.body)).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, alignment: .leading)
                    if !value.isEmpty { Text(value).font(theme.font(.body)).foregroundStyle(theme.controlStrongStyle).layoutPriority(1) }
                    chevron
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        case .swatch(_, let label, let colors):
            Button { tap() } label: {
                HStack(spacing: 8) {
                    Text(label).font(theme.font(.body)).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, alignment: .leading)
                        .layoutPriority(1)
                    if colors.isEmpty {
                        Text(store.t("Default")).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
                    } else {
                        TGSwatch(colors: colors, side: 26)
                    }
                    chevron
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(label + (colors.isEmpty ? ": " + store.t("Default") : ""))
        case .picture(_, let label, let path, let query):
            TGSettingPicture(store: store, label: label, path: path, query: query)
        }
    }
}

/// Phase 3p: a picture of the core (the logo being chosen), centred; a mark while it comes or if it cannot.
@available(iOS 17.0, *)
struct TGSettingPicture: View {
    @ObservedObject var store: TGStore
    let label: String
    let path: String
    let query: [String: String]
    @Environment(\.tgTheme) private var theme

    var body: some View {
        AsyncImage(url: store.client.resource(path, query)) { phase in
            if let image = phase.image {
                image.resizable().scaledToFit()
            } else if phase.error != nil {
                Text("—").font(theme.ems(1.4)).foregroundStyle(theme.muted)
            } else {
                ProgressView().tint(theme.muted)
            }
        }
        .frame(width: 180, height: 180)
        .frame(maxWidth: .infinity)
        .accessibilityElement()
        .accessibilityLabel(label)
        .accessibilityAddTraits(.isImage)
    }
}

/// A number of «Moderno»: the slider moves at once and saves where it stops; its value opens the prompt.
@available(iOS 17.0, *)
private struct TGModernNumberRow: View {
    @ObservedObject var settings: TGSettings
    let row: TGSettingRow
    let tap: () -> Void
    @Environment(\.tgTheme) private var theme
    @State private var moving: Double = 0

    var body: some View {
        if case .number(_, let label, let value, let min, let max, _) = row {
            VStack(alignment: .leading, spacing: 4) {
                HStack {
                    Text(label).font(theme.font(.body)).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, alignment: .leading)
                    Button { tap() } label: {
                        Text(String(Int(moving.rounded()))).font(theme.font(.body)).foregroundStyle(theme.controlStrongStyle)
                            .padding(.horizontal, 8).padding(.vertical, 4)
                            .background(theme.controlStrong.opacity(0.1), in: RoundedRectangle(cornerRadius: 8, style: .continuous))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(label + ": " + String(value))
                }
                Slider(value: $moving, in: Double(min)...Double(Swift.max(max, min + 1)), step: 1) { editing in
                    if !editing { Task { await settings.number(row, Int(moving.rounded())) } }
                }
                .tint(theme.controlStrong)
                .accessibilityLabel(label)
            }
            .padding(.vertical, 2)
            .onAppear { moving = Double(value) }
            .onChange(of: value) { _, now in moving = Double(now) }
        }
    }
}

// MARK: the sheets over Settings

extension View {
    /// The sheets of «Ajustes» and its questions; «Ir al mensaje» opens its chat with `open`.
    @available(iOS 17.0, *)
    func tgSettingsSheets(_ store: TGStore, _ settings: TGSettings, modern: Bool,
                          open: @escaping (TGChat, Int64) -> Void) -> some View {
        modifier(TGSettingsSheets(store: store, settings: settings, modern: modern, open: open))
    }
}

@available(iOS 17.0, *)
private struct TGSettingsSheets: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var settings: TGSettings
    let modern: Bool
    let open: (TGChat, Int64) -> Void
    @State private var origin = TGWindowReference()
    @State private var photo: PhotosPickerItem?

    func body(content: Content) -> some View {
        content
            .background { TGWindowAnchor(owner: origin).frame(width: 0, height: 0) }
            .tgChoiceSheet(store, item: $settings.sheet, modern: modern, onDismiss: settings.sheetGone) { sheet in
                TGSettingsSheetView(store: store, settings: settings, modern: modern, sheet: sheet, open: open)
            }
            .tgSettingQuestion(store, modern: modern, question: $settings.question)
            .onReceive(store.wallpapers.$look.map(\.incomingSource).removeDuplicates()) { source in
                settings.followIncomingSource(source)
            }
            .onReceive(store.wallpapers.$look.map(\.adaptiveIncoming).removeDuplicates()) { enabled in
                settings.followIncomingPreference(enabled)
            }
            // Single-colour effects use the system picker directly.
            .onChange(of: settings.colouring) { _, row in
                guard let row, case .colour(_, let label, let value, let fallback) = row else { return }
                settings.colouring = nil
                TGColourPicker.present(title: label, colour: tgHex(value) ?? store.theme.named(fallback),
                                       in: origin.window) { hex in
                    await settings.colour(row, hex)
                }
            }
            // Phase 3p: the interface's picture or the logo's.
            .photosPicker(isPresented: $settings.picking, selection: $photo, matching: .images, preferredItemEncoding: .compatible)
            .onChange(of: photo) { _, chosen in
                guard let chosen else { return }
                photo = nil
                Task {
                    guard let picked = try? await chosen.loadTransferable(type: TGPickedFile.self) else {
                        store.toast = store.t("Error")
                        return
                    }
                    await settings.picked(picked.url)
                    try? FileManager.default.removeItem(at: picked.url.deletingLastPathComponent())
                }
            }
    }
}

/// What one sheet of «Ajustes» shows.
@available(iOS 17.0, *)
private struct TGSettingsSheetView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var settings: TGSettings
    let modern: Bool
    let sheet: TGSettingsSheet
    let open: (TGChat, Int64) -> Void

    var choices: TGSystemChoices? {
        switch sheet {
        case .choose(let row):
            guard case .choice(_, let label, let value, let options, _) = row else { return nil }
            return TGSystemChoices(title: label, items: options.map { option in
                TGSettingItem(text: option.label, chosen: option.value == value) { await settings.choose(row, option) }
            })
        case .download(let row):
            return TGSystemChoices(title: row.title, items: settings.downloadChoices(row).map { choice, label in
                TGSettingItem(text: label) {
                    if let chat = await settings.download(row, choice), let id = row.messageID { open(chat, id) }
                }
            })
        case .actions(_, let title, let items):
            return TGSystemChoices(title: title, items: items)
        default:
            return nil
        }
    }

    var body: some View {
        switch sheet {
        case .choose, .download, .actions:
            if let choices {
                let warning = choices.title == store.t(TGTab.overflowNotice)
                TGSettingChoices(store: store, title: warning ? store.t("Pestañas inferiores") : choices.title,
                                 note: warning ? choices.title : "", modern: modern, items: choices.items,
                                 then: settings.then, cancel: settings.dismiss)
            }
        case .colours(let row):
            if case .colour(_, _, _, let fallback) = row {
                TGColourEditor(settings: settings, row: row, fallback: store.theme.named(fallback))
            }
        case .prompt(let prompt):
            TGSettingPromptForm(store: store, settings: settings, prompt: prompt, modern: modern)
        case .reaction(let standard, let custom, let current):
            TGSettingReactionSheet(store: store, settings: settings, modern: modern, standard: standard, custom: custom, current: current)
        case .status(let lines):
            TGSettingStatusSheet(store: store, settings: settings, modern: modern, lines: lines)
        case .history(let history):
            TGSettingHistorySheet(store: store, settings: settings, modern: modern, history: history)
        case .period(let kind):
            TGSettingPeriodForm(store: store, settings: settings, kind: kind, modern: modern)
        case .pin(let form):
            TGSettingPinForm(store: store, settings: settings, form: form, modern: modern)
        case .palette(let palette):
            TGSettingPaletteSheet(store: store, settings: settings, palette: palette, modern: modern)
        case .siri(let chats):
            TGSettingSiriSheet(store: store, settings: settings, chats: chats, modern: modern)
        case .emojiStatus:
            TGStickerSheet(store: store, conversation: store.conversation, custom: true, reactTo: nil, modern: modern,
                           then: { work in settings.then { work() } }, pick: { id in settings.statusChosen(id) },
                           pickTitle: store.t("Emoji status"))
        case .accountEditor:
            TGAccountEditScreen(store: store, modern: modern, addAccount: { [weak settings] in
                settings?.then { [weak settings] in await settings?.accountAct("a:account_add") }
            })
        case .profileStyle(let field):
            TGProfileStyleScreen(store: store, modern: modern, field: field)
        case .folders:
            TGFoldersScreen(store: store, modern: modern)
        case .homeIcons:
            if settings.current() {
                TGHomeIconScreen(accounts: store.accounts.compactMap { account in
                    guard account.userID != nil else { return nil }
                    return TGHomeAccount(key: account.key, label: account.title)
                }, text: store.t)
            }
        case .listHeader:
            TGListHeaderSheet(store: store, settings: settings, modern: modern)
        case .actionsMenu(let surface):
            TGActionOrderSheet(store: store, settings: settings, modern: modern, surface: surface)
        case .splitSections:
            TGSplitSectionsSheet(store: store, settings: settings, modern: modern)
        case .tabOrder:
            TGTabOrderSheet(store: store, settings: settings, modern: modern)
        case .newsSettings:
            TGNewsSettingsScreen(store: store, news: TGNews.feed(store), modern: modern)
        case .pick(_, let title, let items):
            TGSettingChoices(store: store, title: title, modern: modern, items: items, then: settings.then, cancel: settings.dismiss,
                             search: true)
        case .privacy(let rule):
            TGPrivacyForm(store: store, settings: settings, rule: rule, modern: modern)
        case .autoSaveException(let exception):
            TGAutoSaveExceptionForm(store: store, settings: settings, exception: exception, modern: modern)
        }
    }
}

/// A choice of a sheet: its text, red when it cannot be undone, ticked when chosen, and its work once the sheet has gone.
@available(iOS 17.0, *)
public struct TGSettingItem {
    let text: String
    var danger = false
    var chosen = false
    let work: @MainActor () async -> Void
}

/// A list of choices in a sheet, the chosen one ticked; a choice closes it, then starts its work.
@available(iOS 17.0, *)
struct TGSettingChoices: View {
    @ObservedObject var store: TGStore
    let title: String
    /// A line under the title (a call's participants, when it is scheduled).
    var note = ""
    let modern: Bool
    let items: [TGSettingItem]
    let then: (@escaping @MainActor () async -> Void) -> Void
    let cancel: () -> Void
    /// 4.3 (punto 21): a search field over the choices (a chat to add as an exception).
    var search = false
    @Environment(\.tgTheme) private var theme
    @State private var query = ""

    private var shown: [TGSettingItem] {
        let wanted = query.trimmingCharacters(in: .whitespaces)
        if !search || wanted.isEmpty { return items }
        return items.filter { $0.text.range(of: wanted, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
    }

    var body: some View {
        if modern {
            NavigationStack {
                List {
                    Section {
                        ForEach(Array(shown.enumerated()), id: \.offset) { _, item in
                            Button { then(item.work) } label: {
                                HStack {
                                    Text(item.text).foregroundStyle(item.danger ? theme.danger : theme.text)
                                        .frame(maxWidth: .infinity, alignment: .leading)
                                    if item.chosen { Image(systemName: "checkmark").font(.body.weight(.semibold)).foregroundStyle(theme.controlStrongStyle) }
                                }
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .accessibilityAddTraits(item.chosen ? .isSelected : [])
                        }
                        .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                    } header: {
                        if !note.isEmpty {
                            Text(note).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).textCase(nil).accessibilityAddTraits(.isHeader)
                        }
                    }
                }
                .scrollContentBackground(.hidden)
                .background(theme.fill(theme.background))
                .font(theme.font(.body))
                .navigationTitle(title)
                .navigationBarTitleDisplayMode(.inline)
                .modifier(TGSettingSearch(on: search, query: $query, prompt: store.t("Buscar")))
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar"), action: cancel).foregroundStyle(theme.controlStrongStyle)
                    }
                }
            }
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: title) {
                if !note.isEmpty {
                    Text(note).font(theme.ems(0.9)).foregroundStyle(theme.muted)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, theme.emLength(0.6)).padding(.bottom, theme.emLength(0.3))
                }
                if search {
                    TGComposeField(label: store.t("Buscar"), text: $query, modern: false)
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                        .padding(.horizontal, theme.emLength(0.6))
                }
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.55) {
                    ForEach(Array(shown.enumerated()), id: \.offset) { _, item in
                        TGSheetItem((item.chosen ? "✓ " : "") + item.text, danger: item.danger) { then(item.work) }
                            .accessibilityAddTraits(item.chosen ? .isSelected : [])
                    }
                }
                TGSheetItem(store.t("Cancelar"), action: cancel)
            }
        }
    }
}

/// 4.3 (punto 21): the system's search field on a list, only when it is wanted.
@available(iOS 17.0, *)
private struct TGSettingSearch: ViewModifier {
    let on: Bool
    @Binding var query: String
    let prompt: String

    func body(content: Content) -> some View {
        if on {
            content.searchable(text: $query, placement: .navigationBarDrawer(displayMode: .always), prompt: prompt)
        } else {
            content
        }
    }
}

extension View {
    /// A question before something that cannot be undone (confirmThen): TeleGraph's sheet in «Clásico», the
    /// system's dialog in «Moderno». Its action starts once the question has gone.
    @available(iOS 17.0, *)
    func tgSettingQuestion(_ store: TGStore, modern: Bool, question: Binding<TGSettingQuestion?>) -> some View {
        modifier(TGSettingQuestionModifier(store: store, modern: modern, question: question))
    }
}

@available(iOS 17.0, *)
private struct TGSettingQuestionModifier: ViewModifier {
    @ObservedObject var store: TGStore
    let modern: Bool
    @Binding var question: TGSettingQuestion?
    @State private var confirmed: (@MainActor () async -> Void)?
    @Environment(\.tgTheme) private var theme

    func body(content: Content) -> some View {
        content
            .sheet(item: Binding(get: { modern ? nil : question }, set: { question = $0 }), onDismiss: {
                let action = confirmed
                confirmed = nil
                if let action { Task { await action() } }
            }) { asked in
                // The sheet's title is one line: a long question keeps its first sentence there and the rest underneath.
                let (title, note) = Self.split(asked.text, store.t("Confirm"))
                TGSheet(title: title) {
                    if let note {
                        Text(note).font(theme.ems(0.9)).foregroundStyle(theme.textStyle).fixedSize(horizontal: false, vertical: true)
                            .padding(.horizontal, theme.emLength(0.4)).padding(.bottom, theme.emLength(0.5))
                    }
                    TGSheetItem(store.t("Confirm"), danger: asked.danger) {
                        confirmed = asked.action
                        question = nil
                    }
                    TGSheetItem(store.t("Cancelar")) { question = nil }
                }
            }
            .confirmationDialog(question?.text ?? "", isPresented: Binding(get: { modern && question != nil },
                                                                           set: { if !$0 { question = nil } }),
                                titleVisibility: .visible, presenting: question) { asked in
                Button(store.t("Confirm"), role: asked.danger ? .destructive : nil) { Task { await asked.action() } }
                Button(store.t("Cancelar"), role: .cancel) {}
            }
    }

    static func split(_ text: String, _ confirm: String) -> (String, String?) {
        if text.count <= 40 { return (text, nil) }
        if let range = text.range(of: "(?<=[?.!])\\s+", options: .regularExpression) {
            let head = String(text[..<range.lowerBound])
            if head.count <= 40 { return (head, String(text[range.upperBound...]).trimmingCharacters(in: .whitespaces)) }
        }
        return (confirm, text)
    }
}

/// A text or a number typed in (promptThen): the app's name, the list's title, a size.
@available(iOS 17.0, *)
private struct TGSettingPromptForm: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let prompt: TGSettingPrompt
    let modern: Bool
    @State private var text: String

    init(store: TGStore, settings: TGSettings, prompt: TGSettingPrompt, modern: Bool) {
        self.store = store
        self.settings = settings
        self.prompt = prompt
        self.modern = modern
        _text = State(initialValue: prompt.value)
    }

    var body: some View {
        TGComposeForm(store: store, title: prompt.title, action: store.t("Guardar"), modern: modern, ready: true,
                      submit: { await settings.submit(prompt, text) }, close: settings.dismiss) {
            TGComposeField(label: prompt.title, text: $text, modern: modern,
                           prompt: prompt.numeric ? "\(prompt.min)–\(prompt.max)" : (prompt.placeholder.isEmpty ? nil : prompt.placeholder),
                           keyboard: prompt.numeric ? .numberPad : .default)
                .textInputAutocapitalization(prompt.numeric ? .never : .sentences)
                .onChange(of: text) { _, value in if value.count > prompt.limit { text = String(value.prefix(prompt.limit)) } }
        }
    }
}

/// A sheet of «Moderno» with its title, «Close» or «Cancelar» and maybe a second action.
@available(iOS 17.0, *)
struct TGModernToolSheet<Content: View>: View {
    @ObservedObject var store: TGStore
    let title: String
    let close: String
    let onClose: () -> Void
    var action: String?
    var actionEnabled = true
    var onAction: (() -> Void)?
    @ViewBuilder let content: () -> Content
    @Environment(\.tgTheme) private var theme

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) { content() }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 20)
                    .padding(.vertical, 12)
            }
            .background(theme.fill(theme.background))
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(close, action: onClose).foregroundStyle(theme.controlStrongStyle)
                }
                if let action, let onAction {
                    ToolbarItem(placement: .confirmationAction) {
                        Button(action, action: onAction).bold().foregroundStyle(actionEnabled ? theme.controlStrong : theme.muted)
                            .disabled(!actionEnabled)
                    }
                }
            }
        }
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
        .presentationCornerRadius(theme.modernSheetRadius)
    }
}

/// «Default reaction»: the standard reactions, then the custom emoji used lately.
@available(iOS 17.0, *)
private struct TGSettingReactionSheet: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let modern: Bool
    let standard: [String]
    let custom: [String]
    let current: String
    @Environment(\.tgTheme) private var theme

    private func grid(_ values: [String]) -> some View {
        TGFlow(spacing: 6) {
            ForEach(values, id: \.self) { value in
                let chosen = value == current
                Button { settings.then { await settings.react(value) } } label: {
                    TGReactionEmoji(store: store, value: value, font: .system(size: 26), side: 34)
                        .frame(width: 48, height: 48)
                        .background(chosen ? theme.selected : .clear, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(value)
                .accessibilityAddTraits(chosen ? .isSelected : [])
            }
        }
    }

    @ViewBuilder private var content: some View {
        grid(standard)
        if !custom.isEmpty {
            Text(store.t("Custom emoji")).font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(modern ? theme.secondary : theme.muted)
            grid(custom)
        }
    }

    var body: some View {
        if modern {
            TGModernToolSheet(store: store, title: store.t("Default reaction"), close: store.t("Cancelar"), onClose: settings.dismiss) { content }
        } else {
            TGSheet(title: store.t("Default reaction")) {
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.55) {
                    VStack(alignment: .leading, spacing: 10) { content }.padding(.horizontal, theme.emLength(0.6))
                }
                TGSheetItem(store.t("Cancelar"), action: settings.dismiss)
            }
        }
    }
}

/// «Comprobar notificaciones»: what the registration says, «Actualizar» and «Close».
@available(iOS 17.0, *)
private struct TGSettingStatusSheet: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let modern: Bool
    let lines: [TGStatusLine]?
    @Environment(\.tgTheme) private var theme

    @ViewBuilder private var content: some View {
        if let lines {
            ForEach(Array(lines.enumerated()), id: \.offset) { _, line in
                Text(line.text)
                    .font(line.kind == "muted" ? (modern ? theme.font(.footnote) : theme.ems(0.85)) : (modern ? theme.font(.body) : theme.ems(1)))
                    .foregroundStyle(line.kind == "error" ? theme.danger : line.kind == "muted" ? theme.secondary : theme.text)
                    .fixedSize(horizontal: false, vertical: true)
            }
        } else {
            HStack(spacing: 8) {
                if modern { ProgressView().tint(theme.secondary) } else { TGSpinner(color: theme.muted) }
                Text(store.t("Cargando...")).font(modern ? theme.font(.body) : theme.ems(1)).foregroundStyle(theme.secondaryStyle)
            }
        }
        Text(store.t("Esta comprobación consulta el registro. No envía una notificación de prueba."))
            .font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(theme.secondaryStyle)
            .fixedSize(horizontal: false, vertical: true)
    }

    private func refresh() { Task { await settings.checkNotifications() } }

    var body: some View {
        if modern {
            TGModernToolSheet(store: store, title: store.t("Comprobar notificaciones"), close: store.t("Close"), onClose: settings.dismiss,
                              action: store.t("Actualizar"), actionEnabled: lines != nil, onAction: refresh) { content }
        } else {
            TGSheet(title: store.t("Comprobar notificaciones")) {
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.55) {
                    VStack(alignment: .leading, spacing: 8) { content }.padding(.horizontal, theme.emLength(0.6))
                }
                HStack(spacing: theme.emLength(0.4)) {
                    TGButton(store.t("Actualizar"), action: refresh).disabled(lines == nil)
                    TGButton(store.t("Close"), action: settings.dismiss)
                }
                .frame(maxWidth: .infinity)
                .padding(.top, theme.emLength(0.4))
            }
        }
    }
}

/// The notification or the download history (historySheet): «Select», «Delete selected», «Delete by period…»,
/// each entry with «Delete» (and «Ir a la descarga»), and «Clear history».
@available(iOS 17.0, *)
private struct TGSettingHistorySheet: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let modern: Bool
    let history: TGHistorySheet
    @Environment(\.tgTheme) private var theme

    private var downloads: Bool { history.kind == "downloads" }

    @ViewBuilder
    private func action(_ label: String, danger: Bool = false, enabled: Bool = true, _ work: @escaping () -> Void) -> some View {
        if modern {
            let colour = danger ? theme.danger : theme.controlStrong
            Button(action: work) {
                Text(label).font(theme.font(.subheadline)).foregroundStyle(colour)
                    .padding(.horizontal, 12).padding(.vertical, 7)
                    .background(colour.opacity(0.1), in: Capsule())
            }
            .buttonStyle(.plain)
            .disabled(!enabled)
            .opacity(enabled ? 1 : 0.45)
        } else {
            TGButton(label, danger: danger, action: work).disabled(!enabled)
        }
    }

    @ViewBuilder private var content: some View {
        if history.rows.isEmpty {
            Text(store.t(downloads ? "No hay descargas." : "No hay notificaciones recientes."))
                .font(modern ? theme.font(.body) : theme.ems(1)).foregroundStyle(theme.secondaryStyle)
        } else {
            TGFlow(spacing: 8) {
                action(store.t(history.selecting ? "Cancel" : "Select")) { settings.selecting(!history.selecting) }
                if history.selecting {
                    action(store.t("Delete selected"), danger: true, enabled: !history.chosen.isEmpty) {
                        let chosen = history.rows.compactMap(\.key).filter { history.chosen.contains($0) }
                        Task { await settings.delete(history.kind, chosen) }
                    }
                }
                action(store.t("Delete by period…")) { settings.askPeriod(history.kind) }
                // «Moderno» keeps the sheet's title whole: «Clear history» joins these instead of the bar.
                if modern && !history.selecting { action(store.t("Clear history"), danger: true) { settings.askClear(history.kind) } }
            }
        }
        ForEach(history.rows) { row in entry(row) }
    }

    @ViewBuilder private func picture(_ row: TGHistoryRow) -> some View {
        let shape = RoundedRectangle(cornerRadius: modern ? 8 : 2, style: .continuous)
        let symbol = Image(systemName: row.symbol ?? "doc").font(.system(size: 18)).foregroundStyle(theme.controlStrongStyle)
            .frame(width: 44, height: 44).background(theme.text.opacity(0.08), in: shape)
        if let url = row.thumbnail {
            // 5.1: from the shared picture cache; `AsyncImage` blinked to the symbol each time the row came back.
            TGCachedImage(url: url, side: 44) { symbol }
                .frame(width: 44, height: 44).clipShape(shape)
            .accessibilityHidden(true)
        } else {
            symbol.accessibilityHidden(true)
        }
    }

    private func entry(_ row: TGHistoryRow) -> some View {
        let chosen = row.key.map { history.chosen.contains($0) } ?? false
        return VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .top, spacing: 10) {
                if history.selecting && row.key != nil {
                    Text(chosen ? "[x] " : "[ ] ").font(modern ? theme.font(.body) : theme.ems(1)).foregroundStyle(theme.controlStrongStyle)
                }
                // 4.1: what the entry was, at a glance: the picture, or the kind of file or a bell.
                if row.thumbnail != nil || row.symbol != nil { picture(row) }
                VStack(alignment: .leading, spacing: 2) {
                    Text(row.title).font(modern ? theme.font(.body, bold: true) : theme.ems(1, bold: true)).foregroundStyle(theme.textStyle).lineLimit(2)
                    if !row.content.isEmpty {
                        Text(row.content).font(modern ? theme.font(.subheadline) : theme.ems(0.92)).foregroundStyle(theme.text.opacity(0.85))
                            .lineLimit(3)
                    }
                }
            }
            if !row.line.isEmpty {
                Text(row.line).font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(theme.secondaryStyle)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if !history.selecting {
                HStack(spacing: 8) {
                    if downloads { action(store.t("Ir a la descarga")) { settings.goToDownload(row) } }
                    if let key = row.key { action(store.t("Delete"), danger: true) { Task { await settings.delete(history.kind, [key]) } } }
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(modern ? 12 : theme.emLength(0.4))
        .background(modern ? theme.text.opacity(0.05) : .clear, in: RoundedRectangle(cornerRadius: modern ? 12 : 0, style: .continuous))
        .modifier(TGHistoryLine(classic: !modern))
        .contentShape(Rectangle())
        .onTapGesture { if history.selecting, let key = row.key { settings.choose(key) } }
        .accessibilityAddTraits(history.selecting && chosen ? .isSelected : [])
    }

    var body: some View {
        let title = store.t(downloads ? "Historial de descargas" : "Historial de notificaciones")
        if modern {
            TGModernToolSheet(store: store, title: title, close: store.t("Close"), onClose: settings.dismiss) { content }
        } else {
            TGSheet(title: title) {
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.6) {
                    VStack(alignment: .leading, spacing: theme.emLength(0.4)) { content }.padding(.horizontal, theme.emLength(0.6))
                }
                HStack(spacing: theme.emLength(0.4)) {
                    if !history.rows.isEmpty { TGButton(store.t("Clear history"), danger: true) { settings.askClear(history.kind) } }
                    TGButton(store.t("Close"), action: settings.dismiss)
                }
                .frame(maxWidth: .infinity)
                .padding(.top, theme.emLength(0.4))
            }
        }
    }
}

/// «Clásico»'s entries sit over dashed lines.
@available(iOS 17.0, *)
private struct TGHistoryLine: ViewModifier {
    let classic: Bool
    @Environment(\.tgTheme) private var theme

    func body(content: Content) -> some View {
        if classic { content.tgSeparator(theme, style: "dashed", color: theme.line) } else { content }
    }
}

/// «Delete by period»: the last hour… all time, or two days.
@available(iOS 17.0, *)
private struct TGSettingPeriodForm: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let kind: String
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var period = "hour"
    @State private var from = Date()
    @State private var to = Date()

    private static func day(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.dateFormat = "yyyy-MM-dd"
        return formatter.string(from: date)
    }

    var body: some View {
        let presets = [("hour", "Last hour"), ("day", "Last 24 hours"), ("week", "Last 7 days"), ("month", "Last 4 weeks"),
                       ("all", "All time"), ("range", "Between two dates")].map { TGSettingOption(value: $0.0, label: store.t($0.1)) }
        TGComposeForm(store: store, title: store.t("Delete by period"), action: store.t("Delete"), modern: modern, ready: true, submit: {
            if settings.askDeletePeriod(kind, period, from: Self.day(from), to: Self.day(to)) { return true }
            store.toast = store.t("Invalid date")
            return false
        }, close: settings.dismiss) {
            TGSettingRadio(label: "", options: presets, chosen: $period, modern: modern)
            if period == "range" {
                DatePicker(store.t("From"), selection: $from, displayedComponents: .date)
                    .font(modern ? theme.font(.body) : theme.ems(0.95)).foregroundStyle(theme.textStyle).tint(theme.controlStrong)
                    .environment(\.locale, TGJoined.locale(store.language))
                DatePicker(store.t("To"), selection: $to, displayedComponents: .date)
                    .font(modern ? theme.font(.body) : theme.ems(0.95)).foregroundStyle(theme.textStyle).tint(theme.controlStrong)
                    .environment(\.locale, TGJoined.locale(store.language))
            }
        }
    }
}

/// Choices of a form, one of them chosen: buttons in «Clásico» (the chosen one bold), a ticked list in «Moderno».
@available(iOS 17.0, *)
struct TGSettingRadio: View {
    let label: String
    let options: [TGSettingOption]
    @Binding var chosen: String
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if !label.isEmpty {
                Text(label).font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(modern ? theme.secondary : theme.muted)
            }
            if modern {
                VStack(spacing: 0) {
                    ForEach(Array(options.enumerated()), id: \.offset) { index, option in
                        if index > 0 { Rectangle().fill(theme.line).frame(height: 0.5).padding(.leading, 14) }
                        Button { chosen = option.value } label: {
                            HStack {
                                Text(option.label).font(theme.font(.body)).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, alignment: .leading)
                                if option.value == chosen {
                                    Image(systemName: "checkmark").font(.body.weight(.semibold)).foregroundStyle(theme.controlStrongStyle)
                                }
                            }
                            .padding(.horizontal, 14).padding(.vertical, 12)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(option.value == chosen ? .isSelected : [])
                    }
                }
                .background(theme.text.opacity(0.06), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            } else {
                TGFlow(spacing: theme.emLength(0.3)) {
                    ForEach(Array(options.enumerated()), id: \.offset) { _, option in
                        TGButton(option.label, primary: option.value == chosen) { chosen = option.value }
                            .accessibilityAddTraits(option.value == chosen ? .isSelected : [])
                    }
                }
            }
        }
    }
}

// MARK: Telegram's notification settings, over any screen

extension View {
    /// The sheets of `TGNotifications` (from Settings, a chat's menu or a profile) and its question.
    @available(iOS 17.0, *)
    func tgNotificationSheets(_ store: TGStore, modern: Bool) -> some View {
        modifier(TGNotificationSheets(store: store, notifications: store.notifications, modern: modern))
    }
}

@available(iOS 17.0, *)
private struct TGNotificationSheets: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var notifications: TGNotifications
    let modern: Bool

    func body(content: Content) -> some View {
        content
            .tgChoiceSheet(store, item: $notifications.sheet, modern: modern, onDismiss: notifications.sheetGone) { sheet in
                TGNotificationSheetView(store: store, model: notifications, modern: modern, sheet: sheet)
            }
            .tgSettingQuestion(store, modern: modern, question: $notifications.question)
    }
}

@available(iOS 17.0, *)
private struct TGNotificationSheetView: View {
    @ObservedObject var store: TGStore
    let model: TGNotifications
    let modern: Bool
    let sheet: TGNotifySheet

    var choices: TGSystemChoices? {
        let t = store.t
        switch sheet {
        case .menu:
            return TGSystemChoices(title: t("Telegram settings (synchronized)"), items: [
                TGSettingItem(text: t("Private chats")) { await model.kind("private", title: t("Private chats")) },
                TGSettingItem(text: t("Groups")) { await model.kind("groups", title: t("Groups")) },
                TGSettingItem(text: t("Channels")) { await model.kind("channels", title: t("Channels")) },
                TGSettingItem(text: t("Exceptions")) { await model.exceptions() },
                TGSettingItem(text: t("Reactions")) { await model.reactions() },
                TGSettingItem(text: t("Telegram sounds")) { model.tones() },
                TGSettingItem(text: t("Reset all notifications"), danger: true) { model.askReset() },
            ])
        case .exceptions(let chats):
            // 4.3 (punto 21): «Add exception», the chats (🔕 when muted) and «Delete all exceptions», as in Telegram.
            let items = [TGSettingItem(text: t("Add exception")) { model.addException(chats) }]
                + chats.map { chat in
                    TGSettingItem(text: chat.name + (chat.muted ? " 🔕" : "")) { await model.chat(chat.id, name: chat.name) }
                }
                + (chats.isEmpty ? [] : [TGSettingItem(text: t("Delete all exceptions"), danger: true) { model.askClearExceptions() }])
            return TGSystemChoices(title: t("Exceptions"), items: items)
        default:
            return nil
        }
    }

    var needsSearch: Bool {
        if case .exceptions(let chats) = sheet { return chats.count > 8 }
        return false
    }

    var body: some View {
        let t = store.t
        switch sheet {
        case .menu, .exceptions:
            if let choices {
                TGSettingChoices(store: store, title: choices.title, modern: modern, items: choices.items,
                                 then: model.then, cancel: model.dismiss, search: needsSearch)
            }
        case .tones:
            TGToneLibrary(store: store, modern: modern, close: model.dismiss)
        case .pick(let chats):
            TGSettingChoices(store: store, title: t("Add exception"), modern: modern, items: chats.map { chat in
                TGSettingItem(text: chat.name) { await model.chat(chat.id, name: chat.name) }
            }, then: model.then,
                             cancel: model.dismiss, search: true)
        case .form(let form):
            TGNotifyFormView(store: store, model: model, form: form, modern: modern)
        case .reactions(let form):
            TGReactionNotifyFormView(store: store, model: model, form: form, modern: modern)
        }
    }
}

/// A kind of chat's or one chat's form (notificationForm): «Mute until», four switches and both sounds.
@available(iOS 17.0, *)
private struct TGNotifyFormView: View {
    @ObservedObject var store: TGStore
    let model: TGNotifications
    let form: TGNotifyForm
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var mute = "keep"
    @State private var date = Date().addingTimeInterval(86_400)
    @State private var previews: Bool
    @State private var silent: Bool
    @State private var storiesMuted: Bool
    @State private var hideSender: Bool
    @State private var sound = ""
    @State private var tones: [TGRingtone]?
    @State private var storiesSound = ""

    init(store: TGStore, model: TGNotifications, form: TGNotifyForm, modern: Bool) {
        self.store = store
        self.model = model
        self.form = form
        self.modern = modern
        _previews = State(initialValue: form.current.showPreviews)
        _silent = State(initialValue: form.current.silent)
        _storiesMuted = State(initialValue: form.current.storiesMuted)
        _hideSender = State(initialValue: form.current.storiesHideSender)
    }

    var body: some View {
        let t = store.t
        TGComposeForm(store: store, title: form.title, action: t("Guardar"), modern: modern, ready: true, submit: {
            await model.save(form, flags: ["show_previews": previews, "silent": silent, "stories_muted": storiesMuted,
                                           "stories_hide_sender": hideSender],
                             sound: sound, storiesSound: storiesSound, mute: mute,
                             date: mute == "date" ? Int64(date.timeIntervalSince1970) : nil)
        }, close: model.dismiss) {
            TGSettingRadio(label: t("Mute until"), options: model.muteChoices(form.current), chosen: $mute, modern: modern)
            if mute == "date" {
                DatePicker(t("Date"), selection: $date, in: Date()..., displayedComponents: [.date, .hourAndMinute])
                    .font(modern ? theme.font(.body) : theme.ems(0.95)).foregroundStyle(theme.textStyle).tint(theme.controlStrong)
                    .environment(\.locale, TGJoined.locale(store.language))
            }
            TGComposeToggle(label: t("Preview"), isOn: $previews, modern: modern)
            TGComposeToggle(label: t("Silent"), isOn: $silent, modern: modern)
            TGComposeToggle(label: t("Mute stories"), isOn: $storiesMuted, modern: modern)
            TGComposeToggle(label: t("Hide sender"), isOn: $hideSender, modern: modern)
            TGSettingRadio(label: t("Sound"), options: model.soundChoices(form.current.sound, tones ?? form.ringtones),
                           chosen: $sound, modern: modern)
            TGToneButton(store: store, modern: modern, current: form.current.sound, selection: $sound, tones: $tones)
            TGSettingRadio(label: t("Stories") + " · " + t("Sound"), options: model.soundChoices(form.current.storiesSound, tones ?? form.ringtones),
                           chosen: $storiesSound, modern: modern)
            TGToneButton(store: store, modern: modern, current: form.current.storiesSound, selection: $storiesSound, tones: $tones)
            if case .chat(let peer) = form.target {
                // 4.3 (punto 21): the chat stops being an exception.
                if modern {
                    Button(t("Remove"), role: .destructive) { model.removeException(peer) }.foregroundStyle(theme.danger).padding(.top, 8)
                } else {
                    TGButton(t("Remove"), danger: true) { model.removeException(peer) }
                }
            }
        }
    }
}

/// «Reactions» (reactionNotifications): who for messages, stories and polls, the preview, the sound and «Contact joined Telegram».
@available(iOS 17.0, *)
private struct TGReactionNotifyFormView: View {
    @ObservedObject var store: TGStore
    let model: TGNotifications
    let form: TGNotifyReactions
    let modern: Bool
    @State private var messages: String
    @State private var stories: String
    @State private var polls: String
    @State private var preview: Bool
    @State private var sound = ""
    @State private var tones: [TGRingtone]?
    @State private var contacts: Bool

    init(store: TGStore, model: TGNotifications, form: TGNotifyReactions, modern: Bool) {
        self.store = store
        self.model = model
        self.form = form
        self.modern = modern
        _messages = State(initialValue: form.current.messages)
        _stories = State(initialValue: form.current.stories)
        _polls = State(initialValue: form.current.pollVotes)
        _preview = State(initialValue: form.current.showPreviews)
        _contacts = State(initialValue: form.contacts)
    }

    var body: some View {
        let t = store.t
        let scopes = [("off", "Off"), ("contacts", "Contacts only"), ("all", "Everyone")].map { TGSettingOption(value: $0.0, label: t($0.1)) }
        TGComposeForm(store: store, title: t("Reactions"), action: t("Guardar"), modern: modern, ready: true, submit: {
            await model.saveReactions(form, scopes: ["messages": messages, "stories": stories, "poll_votes": polls], preview: preview,
                                      sound: sound, contacts: contacts)
        }, close: model.dismiss) {
            TGSettingRadio(label: t("Messages"), options: scopes, chosen: $messages, modern: modern)
            TGSettingRadio(label: t("Stories"), options: scopes, chosen: $stories, modern: modern)
            TGSettingRadio(label: t("Polls"), options: scopes, chosen: $polls, modern: modern)
            TGComposeToggle(label: t("Preview"), isOn: $preview, modern: modern)
            TGSettingRadio(label: t("Sound"), options: model.soundChoices(form.current.sound, tones ?? form.ringtones),
                           chosen: $sound, modern: modern)
            TGToneButton(store: store, modern: modern, current: form.current.sound, selection: $sound, tones: $tones)
            TGComposeToggle(label: t("Contact joined Telegram"), isOn: $contacts, modern: modern)
        }
    }
}

/// The selection and the order are saved together. Moving an entry while editing does not move the
/// Settings tab underneath the editor, and temporarily disabled features keep their position.
@available(iOS 17.0, *)
private struct TGTabOrderSheet: View {
    let store: TGStore
    let settings: TGSettings
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @State private var order: [TGTab]
    @State private var hidden: Set<TGTab>
    @State private var saving = false
    @State private var reset = false

    init(store: TGStore, settings: TGSettings, modern: Bool) {
        self.store = store
        self.settings = settings
        self.modern = modern
        let configured = TGTab.configured(store.theme.presentation)
        let omitted = TGTab.allCases.filter { !configured.contains($0) }
        _order = State(initialValue: configured + omitted)
        _hidden = State(initialValue: Set(omitted + store.hiddenTabs.compactMap(TGTab.init(rawValue:))))
    }

    @State private var warning = false

    private var selected: [TGTab] { order.filter { !hidden.contains($0) } }

    private var overflows: Bool {
        guard TGTab.usesSystemBar(store.theme) else { return false }
        let visible = selected.filter { ($0 != .calls || store.calls.historyOn) && ($0 != .stories || store.storiesOn) }
        let count = reset && theme.modern && visible.count > TGTab.systemRoom ? visible.count - 1 : visible.count
        return TGTab.overflows(count, search: store.listOptions.tabSearch)
    }

    private func save(overflow: String? = nil) {
        let value = reset ? "" : selected.map(\.rawValue).joined(separator: ",")
        saving = true
        Task {
            var changes: [String: JSONValue] = ["tab_order": .string(value)]
            if let overflow { changes["tab_overflow"] = .string(overflow) }
            if await settings.saveLook(.object(["presentation_changes": .object(changes)])) {
                store.hiddenTabs = []
                dismiss()
            }
            saving = false
        }
    }

    var body: some View {
        NavigationStack {
            List {
                ForEach(order, id: \.self) { tab in
                    Toggle(isOn: Binding(get: { !hidden.contains(tab) }, set: { visible in
                        reset = false
                        if visible { hidden.remove(tab) } else { hidden.insert(tab) }
                    })) {
                        Label(store.t(tab.label), systemImage: tab.symbol)
                            .font(modern ? theme.font(.body) : theme.ems(1))
                            .foregroundStyle(theme.textStyle)
                    }
                    .disabled(!hidden.contains(tab) && ((tab == .chats && hidden.contains(.settings))
                        || (tab == .settings && hidden.contains(.chats))))
                    .listRowBackground(theme.panel)
                }
                .onMove { from, to in
                    order.move(fromOffsets: from, toOffset: to)
                    reset = false
                }
                Button(store.t("Restablecer")) {
                    var look = theme.presentation
                    look.tabOrder = ""
                    let initial = TGTab.configured(look)
                    hidden = Set(TGTab.allCases).subtracting(initial)
                    order = initial + TGTab.allCases.filter { hidden.contains($0) }
                    reset = true
                }
                .listRowBackground(theme.panel)
            }
            .environment(\.editMode, .constant(.active))
            .scrollContentBackground(.hidden)
            .background(theme.backdrop.ignoresSafeArea())
            .navigationTitle(store.t("Tab order"))
            .navigationBarTitleDisplayMode(.inline)
            .tgBarBackground(theme)
            .disabled(saving)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Listo")) {
                        if overflows { warning = true } else { save() }
                    }
                    .confirmationDialog(store.t(TGTab.overflowNotice), isPresented: $warning, titleVisibility: .visible) {
                        Button(store.t(TGTab.customOption)) { save(overflow: "custom") }
                        Button(store.t(TGTab.moreOption)) { save(overflow: "more") }
                        Button(store.t(TGTab.chooseOption), role: .cancel) {}
                    }
                    .disabled(saving)
                }
            }
        }
        .tint(theme.controlStrong)
        .interactiveDismissDisabled(saving)
    }
}

/// One save for the entire choice, including tabs that are currently absent from the bar.
/// Choosing all leaves the explicit selection intact until the sheet is dismissed.
@available(iOS 17.0, *)
private struct TGSplitSectionsSheet: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @State private var draft: TGSplitSections
    @State private var saving = false
    @State private var failed = false

    init(store: TGStore, settings: TGSettings, modern: Bool) {
        self.store = store
        self.settings = settings
        self.modern = modern
        _draft = State(initialValue: TGSplitSections(settings.look["presentation"]?["split_sections"]?.string
                                                      ?? store.theme.presentation.splitSections))
    }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Picker(store.t("Double view by section"), selection: $draft.all) {
                        Text(store.t("All sections")).tag(true)
                        Text(store.t("Choose sections")).tag(false)
                    }
                    .pickerStyle(.inline)
                    .labelsHidden()
                }
                .listRowBackground(theme.panel)
                if !draft.all {
                    Section {
                        ForEach(TGSplitSections.tabs, id: \.self) { tab in
                            Toggle(isOn: Binding(get: { draft.includes(tab) }, set: { draft.set(tab, enabled: $0) })) {
                                Label(store.t(tab.label), systemImage: tab.symbol)
                            }
                            .disabled(tab == .chats)
                            .accessibilityIdentifier("TG.split." + tab.rawValue)
                        }
                    } header: {
                        Text(store.t("Double view"))
                    } footer: {
                        Text(store.t("Chats always uses double view when it is on."))
                    }
                    .listRowBackground(theme.panel)
                }
                if failed { Text(store.t("Error")).foregroundStyle(theme.danger) }
            }
            .font(modern ? theme.font(.body) : theme.ems(1))
            .scrollContentBackground(.hidden)
            .background(theme.backdrop.ignoresSafeArea())
            .navigationTitle(store.t("Double view by section"))
            .navigationBarTitleDisplayMode(.inline)
            .tgBarBackground(theme)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar"), systemImage: "xmark") { dismiss() }.labelStyle(.iconOnly)
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Guardar"), systemImage: "checkmark") { save() }.labelStyle(.iconOnly)
                }
            }
            .disabled(saving)
        }
        .tint(theme.controlStrong)
        .interactiveDismissDisabled(saving)
    }

    private func save() {
        guard !saving, settings.current() else { return }
        saving = true
        failed = false
        let value = draft.csv, revision = store.revision
        Task {
            defer { saving = false }
            guard settings.current(), store.revision == revision else { return }
            let saved = await settings.set("p:split_sections", .string(value))
            guard settings.current(), store.revision == revision else { return }
            if saved {
                dismiss()
            } else {
                failed = true
            }
        }
    }
}
