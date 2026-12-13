// 4.1: edit both Premium styles locally. Only the Apply button writes to Telegram.
import SwiftUI

private enum StyleField: String, CaseIterable {
    case profile = "profile_color", name = "name_color"

    var details: String { self == .profile ? "profile_style" : "name_style" }
    var colors: String { self == .profile ? "profile_colors" : "name_colors" }
    var iconsTitle: String { self == .profile ? "Add icons to profile" : "Add icons to replies" }
    var resetTitle: String { self == .profile ? "Reset profile color" : "Reset name color" }
}

private struct StyleSwatch: Identifiable {
    let id: Int
    let colors: [String]

    init?(_ data: JSONValue) {
        guard let number = data["id"]?.double, let id = Int(exactly: number), (0...Int(Int32.max)).contains(id) else { return nil }
        self.id = id
        colors = Self.hex(data)
    }

    static func hex(_ data: JSONValue) -> [String] {
        data["colors"]?.array?.prefix(3).compactMap(\.string).filter {
            $0.count == 7 && $0.first == "#" && $0.dropFirst().allSatisfy(\.isHexDigit)
        } ?? []
    }
}

// Document and collectible IDs stay decimal strings. They can exceed JSONValue.number's precision.
private struct StyleChoice: Equatable {
    var color: Int?
    var icon: String?
    var gift: String?

    init(color: Int? = nil, icon: String? = nil, gift: String? = nil) {
        self.color = color
        self.icon = icon
        self.gift = gift
    }

    init(_ data: JSONValue) {
        let gift = data["collectible"]?.string
        self.init(color: gift == nil ? data["color"]?.double.flatMap(Int.init(exactly:)) : nil,
                  icon: gift == nil ? data["background_emoji_id"]?.string : nil, gift: gift)
    }
}

private struct StyleGift: Identifiable {
    let id: String
    let label: String
    let emoji: String?
    let icon: String?
    let colors: [String]

    init?(_ data: JSONValue) {
        guard let id = data["id"]?.string, !id.isEmpty else { return nil }
        self.id = id
        label = (data["title"]?.string ?? "") + (data["num"]?.int.map { " #\($0)" } ?? "")
        emoji = data["emoji"]?.string
        icon = data["background_emoji_id"]?.string
        colors = StyleSwatch.hex(data)
    }
}

private struct StyleIcon: Identifiable {
    let id: String
    let alt: String

    init?(_ data: JSONValue) {
        guard let id = data["id"]?.string, (Int64(id) ?? 0) > 0 else { return nil }
        self.id = id
        alt = data["emoji"]?.string ?? ""
    }
}

private enum StyleSheet: String, Identifiable {
    case icons, gifts
    var id: String { rawValue }
}

@available(iOS 17.0, *)
struct TGProfileStyleScreen: View {
    @ObservedObject private var store: TGStore
    private let modern: Bool
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @State private var owner: String?
    @State private var revision: Int
    @State private var field: StyleField
    @State private var original: [StyleField: StyleChoice] = [:]
    @State private var draft: [StyleField: StyleChoice] = [:]
    @State private var details: JSONValue?
    @State private var premium: JSONValue?
    @State private var palettes: [StyleField: [StyleSwatch]] = [:]
    @State private var avatar: UIImage?
    @State private var gifts: [StyleGift]?
    @State private var icons: [StyleIcon]?
    @State private var sheet: StyleSheet?
    @State private var failure: String?
    @State private var giftFailure: String?
    @State private var iconFailure: String?
    @State private var saving = false
    @State private var saveError: String?
    @State private var loadID = 0
    @State private var giftsID = 0
    @State private var iconsID = 0

    init(store: TGStore, modern: Bool, field: String) {
        self.store = store
        self.modern = modern
        _owner = State(initialValue: store.account)
        _revision = State(initialValue: store.revision)
        _field = State(initialValue: StyleField(rawValue: field) ?? .profile)
    }

    private var current: Bool { owner != nil && owner == store.account && store.revision == revision && !store.locked }
    private var choice: StyleChoice { draft[field] ?? StyleChoice() }
    private var gift: StyleGift? { gifts?.first { $0.id == choice.gift } }
    private var swatches: [StyleSwatch] { palettes[field] ?? [] }
    private var status: TGEmojiStatus? {
        guard let value = premium?["emoji_status"], let id = value["id"] else { return nil }
        return TGEmojiStatus(["status": id, "until": value["until"] ?? .null], event: true)
    }
    private var name: String {
        let full = ["first", "last"].compactMap { details?[$0]?.string }.joined(separator: " ")
            .trimmingCharacters(in: .whitespacesAndNewlines)
        return full.isEmpty ? store.accounts.first { $0.key == owner }?.label ?? "" : full
    }

    private func preview(_ option: StyleChoice, colors: [String]) -> TGPeerStyle {
        let style = field == .profile
            ? TGPeerStyle(profileColor: option.color, profileIcon: option.icon, profileLight: colors)
            : TGPeerStyle(color: option.color, icon: option.icon, light: (option.color ?? 7) < 7 ? [] : colors)
        return store.peerPalette.apply(style)
    }

    private var style: TGPeerStyle {
        if let id = choice.gift {
            if let gift { return preview(StyleChoice(icon: gift.icon), colors: gift.colors) }
            // An active collectible can still be displayed if it is outside the returned gift page.
            if let saved = details?[field.details], saved["collectible"]?.string == id {
                return preview(StyleChoice(icon: saved["background_emoji_id"]?.string), colors: StyleSwatch.hex(saved))
            }
        }
        let colors = swatches.first { $0.id == choice.color }?.colors ?? []
        return preview(choice, colors: colors)
    }

    private var icon: String? { field == .profile ? style.profileIcon : style.icon }
    private var panel: Color { modern ? Color(uiColor: .secondarySystemGroupedBackground) : theme.panel }
    private var background: Color { modern ? Color(uiColor: .systemGroupedBackground) : theme.background }
    private var ink: Color { modern ? .primary : theme.text }
    private var secondary: Color { modern ? .secondary : theme.secondary }
    private var accent: Color { modern ? .blue : theme.controlStrong }
    private var shape: RoundedRectangle { RoundedRectangle(cornerRadius: modern ? 24 : theme.menuRadius, style: .continuous) }

    var body: some View {
        VStack(spacing: 0) {
            header
            if !current {
                Color.clear.onAppear { dismiss() }
            } else if let failure {
                Spacer()
                problem(failure) { loadID += 1 }
                Spacer()
            } else if details == nil {
                ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                ScrollView {
                    VStack(alignment: .leading, spacing: 0) {
                        VStack(spacing: 0) {
                            if field == .profile { profilePreview } else { namePreview }
                            palette
                            Divider().padding(.horizontal, 16)
                            iconsRow
                        }
                        .background(panel, in: shape).clipShape(shape)
                        explanation
                        if choice != StyleChoice() {
                            Button { draft[field] = StyleChoice() } label: {
                                Text(store.t(field.resetTitle)).foregroundStyle(accent)
                                    .frame(maxWidth: .infinity, minHeight: 50, alignment: .leading)
                                    .padding(.horizontal, 16).background(panel, in: shape).contentShape(Rectangle())
                            }
                            .padding(.top, 24)
                        }
                        giftSection.padding(.top, 28)
                    }
                    .frame(maxWidth: 520).padding(.horizontal, 16).padding(.bottom, 12)
                    .frame(maxWidth: .infinity)
                }
                .id(field)
                .safeAreaInset(edge: .bottom, spacing: 0) { applyButton }
            }
        }
        .font(modern ? .subheadline : theme.font(.subheadline))
        .foregroundStyle(ink).buttonStyle(.plain)
        .disabled(saving).interactiveDismissDisabled(saving)
        .background(background.ignoresSafeArea())
        .toolbar(.hidden, for: .navigationBar)
        .preferredColorScheme(theme.dark ? .dark : .light)
        .task(id: loadID) { await load() }
        .task(id: giftsID) { await loadGifts() }
        .task { if current { avatar = await tgAccountAvatarImage(store, side: 104) } }
        .sheet(item: $sheet) { picker($0) }
        .alert(store.t("Error"), isPresented: Binding(get: { saveError != nil }, set: { if !$0 { saveError = nil } })) {
            Button(store.t("Cerrar"), role: .cancel) {}
        } message: { Text(saveError ?? "") }
        .onChange(of: current) { _, active in if !active { sheet = nil; dismiss() } }
    }

    private var header: some View {
        ZStack(alignment: .leading) {
            Picker(store.t("Profile"), selection: $field) {
                Text(store.t("Profile")).tag(StyleField.profile)
                Text(store.t("Name")).tag(StyleField.name)
            }
            .pickerStyle(.segmented).controlSize(.large).frame(maxWidth: 186)
            .padding(4).background(panel, in: Capsule())
            .frame(maxWidth: .infinity).padding(.horizontal, 48)
            Button { dismiss() } label: {
                Image(systemName: "chevron.backward").font(.body.weight(.medium))
                    .frame(width: 44, height: 44).background(panel, in: Circle())
            }
            .accessibilityLabel(store.t("Volver"))
        }
        .padding(.horizontal, 16).padding(.top, 4).padding(.bottom, 14)
    }

    private var profilePreview: some View {
        let colors = style.profileColors(dark: theme.dark, fallback: [])
        let foreground = colors.isEmpty ? ink : TGPeerStyle.ink(on: colors)
        return VStack(spacing: 5) {
            Group {
                if let avatar { Image(uiImage: avatar).resizable() }
                else { Circle().fill(foreground.opacity(0.12)).overlay { ProgressView() } }
            }
            .frame(width: 102, height: 102)
            .background {
                RadialGradient(colors: [.white.opacity(0.18), .clear], center: .center, startRadius: 28, endRadius: 104)
                    .frame(width: 210, height: 210)
                TGPeerPattern(store: store, icon: style.profileIcon, color: foreground, profile: true)
                    .frame(width: 408, height: 245)
            }
            .padding(.bottom, 5)
            TGInlineLabel(store: store, text: name, status: status, account: owner)
                .font(modern ? .title2.bold() : theme.font(.title2, bold: true))
            Text(store.t("Online").localizedLowercase).font(modern ? .body : theme.font(.body)).opacity(0.8)
        }
        .multilineTextAlignment(.center).foregroundStyle(foreground)
        .padding(.horizontal, 14).padding(.top, 48).padding(.bottom, 30)
        .frame(maxWidth: .infinity)
        .background {
            if colors.isEmpty { background }
            else { LinearGradient(colors: colors, startPoint: .topLeading, endPoint: .bottomTrailing) }
        }.clipped()
    }

    private var namePreview: some View {
        let colors = style.nameColors(dark: theme.dark)
        let tint = colors.first ?? accent
        return VStack(alignment: .leading, spacing: 4) {
            Text(name).font(.footnote.weight(.semibold)).foregroundStyle(tint)
            previewBlock(title: name, text: store.t("Reply to your message"), colors: colors, tint: tint)
            Text(store.t("Your name and replies to your messages will be shown in the selected color."))
                .fixedSize(horizontal: false, vertical: true)
            previewBlock(title: "Telegram", text: store.t("Previews of links you send will also use this color."),
                         colors: colors, tint: tint, link: true)
            Text(Date.now, style: .time).font(.caption2).foregroundStyle(secondary)
                .frame(maxWidth: .infinity, alignment: .trailing)
        }
        .padding(.horizontal, 10).padding(.vertical, 6)
        .frame(maxWidth: 290)
        .background {
            panel
            LinearGradient(colors: [tint.opacity(0.10), Color.clear], startPoint: .topLeading, endPoint: .bottomTrailing)
        }
        .clipShape(RoundedRectangle(cornerRadius: modern ? 16 : theme.bubbleRadius))
        .padding(.horizontal, 24).padding(.vertical, 8)
        .frame(maxWidth: .infinity)
        .background {
            background
            Canvas { context, size in
                let marks = ["paperplane", "star", "heart", "moon.stars", "gift", "sparkles", "cloud", "sun.max"]
                context.opacity = theme.dark ? 0.22 : 0.16
                for row in 0...Int(size.height / 34) {
                    for col in 0...Int(size.width / 34) {
                        let x = CGFloat(col) * 34 + (row.isMultiple(of: 2) ? 4 : 20)
                        let y = CGFloat(row) * 34 + 10
                        let mark = marks[(row * 3 + col) % marks.count]
                        let symbol = context.resolve(Image(systemName: mark))
                        var layer = context
                        layer.translateBy(x: x, y: y)
                        layer.rotate(by: .degrees(col.isMultiple(of: 2) ? 22 : -22))
                        layer.draw(symbol, in: CGRect(x: -10, y: -10, width: 20, height: 20))
                    }
                }
            }.foregroundStyle(tint).accessibilityHidden(true)
        }.clipped()
    }

    private func previewBlock(title: String, text: String, colors: [Color], tint: Color, link: Bool = false) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(title).foregroundStyle(tint).fontWeight(.semibold)
            if link { Text(store.t("Link preview")).fontWeight(.semibold) }
            Text(text)
        }
        .font(modern ? .caption : theme.font(.caption))
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.vertical, 3).padding(.leading, 9).padding(.trailing, 4)
        .background(tint.opacity(0.12))
        .background { TGPeerPattern(store: store, icon: style.icon, color: tint) }
        .overlay(alignment: .leading) { TGPeerStripe(colors: colors.isEmpty ? [tint] : colors) }
        .clipShape(RoundedRectangle(cornerRadius: 5))
    }

    private var palette: some View {
        let options = swatches
        return Group {
            if options.isEmpty {
                problem(store.t("No colors available.")) { loadID += 1 }
            } else {
                let columns = Array(repeating: GridItem(.flexible(minimum: 0), spacing: 0), count: field == .profile ? 8 : 7)
                LazyVGrid(columns: columns, spacing: 0) {
                    ForEach(options) { option in
                        let selected = choice.color == option.id
                        let sample = preview(StyleChoice(color: option.id), colors: option.colors)
                        let colors = field == .profile ? sample.profileColors(dark: theme.dark) : sample.nameColors(dark: theme.dark)
                        Button {
                            draft[field] = StyleChoice(color: option.id, icon: choice.icon)
                            TGHaptics.tap()
                        } label: {
                            StyleDot(colors: colors, selected: selected, border: panel)
                                .frame(maxWidth: 32, maxHeight: 32).aspectRatio(1, contentMode: .fit)
                                .frame(maxWidth: .infinity, minHeight: 44).contentShape(Rectangle())
                        }
                        .accessibilityLabel(store.t(field == .profile ? "Profile color" : "Name color") + " \(option.id + 1)")
                        .accessibilityAddTraits(selected ? .isSelected : [])
                        .accessibilityIdentifier("style-color-\(option.id)")
                    }
                }
                .padding(.horizontal, 4).padding(.vertical, 7)
            }
        }
    }

    private var iconsRow: some View {
        Button { sheet = .icons } label: {
            HStack {
                Text(store.t(field.iconsTitle))
                Spacer()
                if let icon { art(icon, side: 24).shadow(color: .black.opacity(theme.dark ? 0 : 0.55), radius: 1) }
                Image(systemName: "chevron.forward").foregroundStyle(secondary)
            }
            .padding(.horizontal, 16).frame(minHeight: 50).contentShape(Rectangle())
        }.accessibilityIdentifier("style-icons")
    }

    private var explanation: some View {
        Group {
            if field == .profile {
                Button { field = .name } label: {
                    (Text(store.t("You can change your name color and customize replies to your messages."))
                        + Text(" ") + Text(store.t("Change")).foregroundColor(accent)
                        + Text(Image(systemName: "chevron.forward")).foregroundColor(accent))
                        .multilineTextAlignment(.leading)
                }
            } else {
                Text(store.t("This color will be used for your name, links you send and replies to your messages."))
            }
        }.font(modern ? .footnote : theme.font(.footnote)).foregroundStyle(secondary)
            .padding(.horizontal, 16).padding(.top, 8)
    }

    private var giftSection: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(store.t("Use a gift")).textCase(.uppercase).font(.caption2).foregroundStyle(secondary)
                .padding(.horizontal, 16).accessibilityAddTraits(.isHeader)
            VStack(spacing: 10) {
                if let giftFailure {
                    problem(giftFailure) { giftsID += 1 }
                } else if let gifts {
                    if gifts.isEmpty {
                        Text(store.t("No gifts with a style yet.")).foregroundStyle(secondary).padding(.horizontal)
                    } else {
                        ScrollView(.horizontal, showsIndicators: false) {
                            LazyHStack(spacing: 3) {
                                Button(store.t("My gifts")) { sheet = .gifts }
                                    .padding(.horizontal, 12).padding(.vertical, 6)
                                    .background(secondary.opacity(0.18), in: Capsule())
                                    .frame(minHeight: 44)
                                ForEach(gifts) { item in giftButton(item, compact: true) }
                            }.padding(.horizontal, 12)
                        }
                        if let gift {
                            if let image = gift.emoji { art(image, side: 84) }
                            Text(gift.label).fontWeight(.medium)
                        } else {
                            Button { sheet = .gifts } label: { Text("🎨").font(.system(size: 66)) }
                                .accessibilityLabel(store.t("My gifts"))
                        }
                    }
                } else { ProgressView() }
            }
            .frame(maxWidth: .infinity).padding(.vertical, 12)
            .background(panel, in: shape)
        }
    }

    private func giftButton(_ item: StyleGift, compact: Bool) -> some View {
        let selected = choice.gift == item.id
        return Button {
            draft[field] = StyleChoice(gift: item.id)
            sheet = nil
        } label: {
            HStack(spacing: 5) {
                if let emoji = item.emoji { art(emoji, side: compact ? 20 : 42) }
                Text(item.label)
                if !compact {
                    Spacer()
                    if !item.colors.isEmpty {
                        StyleDot(colors: item.colors.map(Color.init(hex:)), selected: selected, border: panel)
                            .frame(width: 30, height: 30)
                    }
                }
                if selected { Image(systemName: "checkmark.circle.fill").foregroundStyle(accent) }
            }
            .padding(.horizontal, 10).frame(minHeight: 44)
            .background(selected ? accent.opacity(0.16) : Color.clear, in: Capsule())
            .contentShape(Rectangle())
        }
        .accessibilityAddTraits(selected ? .isSelected : [])
        .accessibilityIdentifier((compact ? "style-chip-" : "style-gift-") + item.id)
    }

    private func picker(_ page: StyleSheet) -> some View {
        NavigationStack {
            ScrollView {
                if page == .gifts {
                    LazyVStack {
                        ForEach(gifts ?? []) { item in giftButton(item, compact: false) }
                    }.padding()
                } else {
                    VStack(spacing: 10) {
                        if icon != nil {
                            Button(store.t("Remove icon")) {
                                draft[field] = StyleChoice(color: choice.color)
                                sheet = nil
                            }.frame(minHeight: 44).accessibilityIdentifier("style-remove-icon")
                        }
                        if let iconFailure {
                            problem(iconFailure) { iconsID += 1 }
                        } else if let icons {
                            if icons.isEmpty { Text(store.t("No icons available.")) }
                            LazyVGrid(columns: [GridItem(.adaptive(minimum: 46), spacing: 5)], spacing: 5) {
                                ForEach(icons) { item in
                                    let selected = choice.icon == item.id
                                    Button {
                                        draft[field] = StyleChoice(color: choice.color, icon: item.id)
                                        sheet = nil
                                    } label: {
                                        art(item.id, side: 34, alt: item.alt)
                                            .frame(maxWidth: .infinity, minHeight: 48)
                                            .background(selected ? accent.opacity(0.25) : .clear, in: RoundedRectangle(cornerRadius: 10))
                                            .contentShape(Rectangle())
                                    }
                                    .accessibilityLabel(item.alt.isEmpty ? store.t(field.iconsTitle) : item.alt)
                                    .accessibilityIdentifier("style-icon-\(item.id)")
                                    .accessibilityAddTraits(selected ? .isSelected : [])
                                }
                            }
                        } else { ProgressView() }
                    }.padding().task(id: iconsID) { await loadIcons() }
                }
            }
            .navigationTitle(store.t(page == .icons ? field.iconsTitle : "My gifts"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(store.t("Cerrar")) { sheet = nil } } }
        }
        .tint(accent).presentationDetents([.medium, .large]).presentationDragIndicator(.visible)
    }

    private func art(_ id: String, side: CGFloat, alt: String = "") -> some View {
        StyleArt(url: store.client.bound(to: owner ?? "").resource("/sticker", ["id": id]), side: side, alt: alt)
            .id(id).accessibilityHidden(true)
    }

    private func problem(_ text: String, retry: @escaping () -> Void) -> some View {
        VStack(spacing: 8) {
            Text(text).multilineTextAlignment(.center)
            Button(store.t("Reintentar"), action: retry).foregroundStyle(accent).frame(minHeight: 44)
        }.padding().frame(maxWidth: .infinity)
    }

    private var applyButton: some View {
        Button {
            guard !saving else { return }
            saving = true
            Task { await apply() }
        } label: {
            Group {
                if saving { ProgressView().tint(.white) }
                else { Text(store.t("Apply style")).font(modern ? .headline : theme.font(.body, bold: true)) }
            }
            .frame(maxWidth: .infinity, minHeight: 50)
            .foregroundStyle(modern ? .white : TGPeerStyle.ink(on: [accent]))
            .background(accent, in: RoundedRectangle(cornerRadius: modern ? 26 : theme.buttonRadius))
        }
        .accessibilityIdentifier("style-apply")
        .frame(maxWidth: 480).padding(.horizontal, 34).padding(.vertical, 9)
        .frame(maxWidth: .infinity)
        .background(LinearGradient(colors: [background.opacity(0), background, background], startPoint: .top, endPoint: .bottom)
            .ignoresSafeArea(edges: .bottom))
    }

    private func load() async {
        guard current, let owner else { return }
        failure = nil
        let client = store.client.bound(to: owner)
        do {
            async let account = client.accountDetails(account: .string(owner))
            async let settings = client.premiumSettings()
            let (user, options) = try await (account, settings)
            guard current, !Task.isCancelled else { return }
            if details == nil {
                for tab in StyleField.allCases {
                    let saved = StyleChoice(user[tab.details] ?? .null)
                    original[tab] = saved
                    draft[tab] = saved
                }
                details = user
            }
            for tab in StyleField.allCases {
                let rows = options[tab.colors]?.array?.compactMap(StyleSwatch.init) ?? []
                palettes[tab] = rows.sorted { $0.colors.count < $1.colors.count }
            }
            premium = options
        } catch { failure = store.failureText(error) }
    }

    private func loadGifts() async {
        guard current, let owner else { return }
        giftFailure = nil
        do {
            let data = try await store.client.bound(to: owner).styleGifts(account: .string(owner))
            guard current, !Task.isCancelled else { return }
            gifts = data.array?.compactMap(StyleGift.init) ?? []
        } catch { giftFailure = store.failureText(error) }
    }

    private func loadIcons() async {
        guard current, let owner, icons == nil else { return }
        iconFailure = nil
        do {
            let data = try await store.client.bound(to: owner).styleIcons(account: .string(owner))
            guard current, !Task.isCancelled else { return }
            icons = data.array?.compactMap(StyleIcon.init) ?? []
        } catch { iconFailure = store.failureText(error) }
    }

    private func apply() async {
        defer { saving = false }
        guard current, let owner else { return }
        let client = store.client.bound(to: owner)
        for tab in StyleField.allCases {
            guard let changed = draft[tab], original[tab] != changed else { continue }
            guard current, !Task.isCancelled else { return }
            do {
                try await client.setStyle(field: .string(tab.rawValue),
                                          color: changed.color.map { .number(Double($0)) },
                                          backgroundEmoji: changed.icon.map(JSONValue.string),
                                          collectible: changed.gift.map(JSONValue.string), account: .string(owner))
                // If Telegram rejects the next tab, retry only its unsaved change.
                original[tab] = changed
            } catch {
                guard current else { return }
                field = tab
                saveError = store.failureText(error)
                return
            }
        }
        if current { dismiss() }
    }
}

@available(iOS 17.0, *)
private struct StyleArt: View {
    let url: URL
    let side: CGFloat
    let alt: String
    @State private var image: UIImage?

    var body: some View {
        Group {
            if let image { Image(uiImage: image).resizable().scaledToFit() }
            else { Text(alt).font(.system(size: side * 0.8)) }
        }
        .frame(width: side, height: side)
        .task(id: url) { image = await TGEmojiArt.image(url, side: side) }
    }
}

// Telegram's diagonally divided swatches have a central diamond for the third color.
@available(iOS 17.0, *)
private struct StyleDot: View {
    let colors: [Color]
    let selected: Bool
    let border: Color

    var body: some View {
        Canvas { context, size in
            let rect = CGRect(origin: .zero, size: size)
            let first = colors.first ?? .secondary
            context.fill(Path(ellipseIn: rect), with: .color(first))
            if colors.count > 1 {
                var triangle = Path()
                triangle.move(to: CGPoint(x: size.width, y: 0))
                triangle.addLine(to: CGPoint(x: 0, y: size.height))
                triangle.addLine(to: CGPoint(x: size.width, y: size.height))
                triangle.closeSubpath()
                context.fill(triangle, with: .color(colors[1]))
            }
            if colors.count > 2 {
                let diamond = rect.insetBy(dx: size.width * 0.27, dy: size.height * 0.27)
                context.translateBy(x: rect.midX, y: rect.midY)
                context.rotate(by: .degrees(45))
                context.translateBy(x: -rect.midX, y: -rect.midY)
                context.fill(Path(roundedRect: diamond, cornerRadius: 3), with: .color(colors[2]))
            }
        }
        .clipShape(Circle())
        .overlay { if selected { Circle().strokeBorder(border, lineWidth: 2).padding(2) } }
    }
}
