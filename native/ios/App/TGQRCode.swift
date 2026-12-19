// 4.2 point 10: Telegram's QR code screen, for a person (their contact card) or for your own account
// (Settings › Account): the white card with the code, the paper plane in its middle and the @username under it,
// «X» and «Scan QR code» above, and below «Share» («Copy link» / «Share…») and «Save», which saves the picture to
// Photos. Your own code also has Telegram's three looks: a colour, an emoji repeated over it, or a collectible gift.
// The core's QrCards (qr_card.py) gives the code and keeps the look per account.
import SwiftUI

/// The QR code screen asked for: a person's (peer) or this account's (nil).
public struct TGQRRequest: Identifiable {
    public let id = UUID()
    public let peer: Int64?
    public init(peer: Int64?) { self.peer = peer }
}

/// Shows `store.qrCode` over everything, full screen.
@available(iOS 17.0, *)
struct TGQRPresenter: ViewModifier {
    @ObservedObject var store: TGStore
    let modern: Bool
    let openPerson: @MainActor (TGChat) -> Void

    func body(content: Content) -> some View {
        content.fullScreenCover(item: $store.qrCode) { request in
            TGQRScreen(store: store, peer: request.peer, modern: modern, openPerson: openPerson)
                .environment(\.tgTheme, store.theme)
                .modifier(TGMiniAppPresenter(store: store, overQR: true))
        }
    }
}

/// One emoji of the pattern: its text and, for a custom one, its document id.
struct TGQRMark: Equatable {
    var emoji: String
    var id: String?
    var key: String { id ?? emoji }
}

/// The look of your own code, as the core keeps it: a colour, several emoji over a colour, or several gifts.
struct TGQRStyle: Equatable {
    enum Kind: String { case color, emoji, gift }
    /// As many emoji or gifts as the core keeps (qr_card.MAX_PATTERN).
    static let most = 6
    var kind: Kind
    var color = 0
    var emojis: [TGQRMark] = []
    var gifts: [JSONValue] = []

    init(kind: Kind, color: Int = 0, emojis: [TGQRMark] = [], gifts: [JSONValue] = []) {
        self.kind = kind
        self.color = color
        self.emojis = emojis
        self.gifts = gifts
    }

    init?(_ value: JSONValue?) {
        guard let value, let kind = value["kind"]?.string.flatMap(Kind.init(rawValue:)) else { return nil }
        self.kind = kind
        color = value["color"]?.int.map(Int.init) ?? 0
        emojis = (value["emojis"]?.array ?? []).compactMap { item in
            item["emoji"]?.string.map { TGQRMark(emoji: $0, id: item["emoji_id"]?.string) }
        }
        gifts = value["gifts"]?.array ?? []
    }

    var json: JSONValue {
        switch kind {
        case .color: return ["kind": "color", "color": .number(Double(color))]
        case .emoji:
            let list = emojis.map { mark -> JSONValue in ["emoji": .string(mark.emoji), "emoji_id": mark.id.map(JSONValue.string) ?? .null] }
            return ["kind": "emoji", "emojis": .array(list), "color": .number(Double(color))]
        case .gift: return ["kind": "gift", "gifts": .array(gifts)]
        }
    }

    /// What is repeated over the background, in turn: the emoji, or each gift's emoji.
    var marks: [TGQRMark] {
        switch kind {
        case .color: return []
        case .emoji: return emojis
        case .gift:
            return gifts.compactMap { gift in
                (gift["background_emoji_id"]?.string ?? gift["emoji"]?.string).map { TGQRMark(emoji: "🎁", id: $0) }
            }
        }
    }
}

/// One code and everything its screen does.
@available(iOS 17.0, *)
@MainActor
final class TGQRModel: ObservableObject {
    let store: TGStore
    let peer: Int64?
    private let owner: String?
    @Published private(set) var loaded = false
    /// 5.1: why the code could not be loaded. Before, a failure left the spinner turning for good.
    @Published private(set) var failed: String?
    @Published private(set) var link = ""
    @Published private(set) var label = ""
    @Published private(set) var matrix: [[Bool]] = []
    @Published private(set) var mine = false
    @Published private(set) var colors: [[Color]] = []
    @Published var style: TGQRStyle?
    /// The custom emoji of the pattern by id, drawn as pictures so the saved image has them too.
    @Published private(set) var patterns: [String: UIImage] = [:]
    @Published private(set) var gifts: [JSONValue]?
    @Published private(set) var busy = false
    /// 5.1: the style being saved. Quick taps started saves that could arrive out of order, so Telegram kept a
    /// different style from the one on screen; each save now waits for the one before it.
    private var saving: Task<Void, Never>?

    init(store: TGStore, peer: Int64?) {
        self.store = store
        self.peer = peer
        owner = store.account
    }

    private var api: TGClient { store.client }
    private var account: JSONValue { owner.map(JSONValue.string) ?? .null }
    var current: Bool { store.account == owner }

    /// The two colours of the background, from the top.
    var gradient: [Color] {
        switch style?.kind {
        case .color?, .emoji?: if let pair = colors[safe: style?.color ?? 0] { return pair }
        case .gift?:
            // The first gift gives the colours.
            let values = (style?.gifts.first?["colors"]?.array ?? []).compactMap(\.string).map { Color(hex: $0) }
            if values.count >= 2 { return Array(values.prefix(2)) }
            if let one = values.first { return [one, one.opacity(0.6)] }
        default: break
        }
        return [Color(hex: "#3a3a3c"), Color(hex: "#1c1c1e")]
    }

    func load() async {
        failed = nil
        do {
            let value = try await api.qrCode(peer: peer.map { .number(Double($0)) }, account: account)
            guard current else { return }
            link = value["link"]?.string ?? ""
            label = value["label"]?.string ?? ""
            matrix = (value["matrix"]?.array ?? []).map { row in (row.array ?? []).map { $0.bool ?? false } }
            mine = value["mine"]?.bool ?? false
            colors = (value["colors"]?.array ?? []).map { pair in (pair.array ?? []).compactMap(\.string).map { Color(hex: $0) } }
            style = TGQRStyle(value["style"])
            loaded = true
            await loadPattern()
        } catch {
            guard current, !Task.isCancelled, !(error is CancellationError) else { return }
            failed = store.failureText(error) ?? store.t("Error")
            TGHaptics.error()
        }
    }

    func choose(_ next: TGQRStyle?) {
        style = next
        TGHaptics.select()
        Task { await loadPattern() }
        let previous = saving
        saving = Task {
            await previous?.value
            // A newer choice is already on screen: that one is saved after this.
            guard style == next else { return }
            do { _ = try await api.setQrStyle(style: next?.json ?? .null, account: account) }
            // 5.1: a cancelled request (the screen closed) said «Error»: failureText leaves it out on purpose.
            catch { if current, let message = store.failureText(error) { store.toast = message } }
        }
    }

    /// An emoji added to the pattern, or taken out when it is there (the oldest goes past the most).
    func toggle(emoji: TGQRMark) {
        var next = style?.kind == .emoji ? style! : TGQRStyle(kind: .emoji, color: style?.kind == .color ? style!.color : 0)
        if let index = next.emojis.firstIndex(where: { $0.key == emoji.key }) { next.emojis.remove(at: index) }
        else { next.emojis.append(emoji); if next.emojis.count > TGQRStyle.most { next.emojis.removeFirst() } }
        choose(next.emojis.isEmpty ? (next.color == 0 ? nil : TGQRStyle(kind: .color, color: next.color)) : next)
    }

    /// A gift added to the pattern, or taken out when it is there.
    func toggle(gift: JSONValue) {
        var next = style?.kind == .gift ? style! : TGQRStyle(kind: .gift)
        let id = gift["id"]?.string
        if let index = next.gifts.firstIndex(where: { $0["id"]?.string == id }) { next.gifts.remove(at: index) }
        else { next.gifts.append(gift); if next.gifts.count > TGQRStyle.most { next.gifts.removeFirst() } }
        choose(next.gifts.isEmpty ? nil : next)
    }

    func loadGifts() async {
        guard gifts == nil else { return }
        gifts = (try? await api.qrGifts(account: account))?.array ?? []
    }

    private func loadPattern() async {
        guard let owner, current, !store.locked else { return }
        let client = store.client.bound(to: owner)
        for id in (style?.marks ?? []).compactMap(\.id) where patterns[id] == nil {
            let url = client.resource("/sticker", ["id": id])
            guard let image = await TGEmojiArt.source(url) else { continue }
            guard current, !store.locked, !Task.isCancelled else { return }
            patterns[id] = image
        }
    }

    func copyLink() {
        UIPasteboard.general.string = link
        store.toast = store.t("Link copied.")
        TGHaptics.success()
    }

    /// The picture of the code as on screen, saved to Photos ("save_gallery") or handed to the share sheet.
    func export(_ action: String, picture: UIImage?) async {
        guard !busy, let data = picture?.jpegData(compressionQuality: 0.92) else { return }
        busy = true
        defer { busy = false }
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        let file = folder.appendingPathComponent("qr-code.jpg")
        defer { try? FileManager.default.removeItem(at: folder) }
        do {
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            try data.write(to: file)
            let answer = try await store.client.upload(file, name: file.lastPathComponent)
            guard let key = answer["result"]?["key"]?.string else { throw CocoaError(.fileWriteUnknown) }
            let result = try await api.qrExport(key: .string(key), action: .string(action), account: account)
            if action == "save_gallery", result["opened"]?.bool == true {
                store.toast = store.t("Image saved to Photos.")
                TGHaptics.success()
            }
        } catch {
            // 5.1: nothing for a cancelled request (the screen closed): it said «Error» with an error haptic.
            guard let message = store.failureText(error) else { return }
            store.toast = message
            TGHaptics.error()
        }
    }
}

private extension Array {
    subscript(safe index: Int) -> Element? { indices.contains(index) ? self[index] : nil }
}

/// A camera read (Settings' «Scan QR code», the QR screen's, «Add with QR code»): a Telegram login code signs that
/// device in after a question; a person's code opens their card; another link opens outside.
@available(iOS 17.0, *)
@MainActor
func tgScanQR(_ store: TGStore, ask: (TGSettingQuestion) -> Void, open: @escaping @MainActor (TGChat) -> Void) async {
    let result: JSONValue
    do { result = try await store.client.scanQr() } catch {
        // 5.1: nothing for a cancelled request (failureText leaves it out on purpose).
        if let message = store.failureText(error) { store.toast = message }
        return
    }
    guard result.object != nil, let text = result["text"]?.string, !text.isEmpty else { return }
    if result["login"]?.bool == true { tgApproveScanned(store, result, ask: ask); return }
    if let address = TGTextLink.browserURL(text), let url = URL(string: address), store.openMiniApp(url) { return }
    do {
        let found = try await store.client.qrPerson(text: .string(text))
        if let chat = TGChat(found["chat"]) {
            TGHaptics.success()
            open(chat)
        } else if let link = found["link"]?.string, let url = URL(string: link), url.scheme != nil {
            store.expectExternal()
            await UIApplication.shared.open(url)
        } else {
            store.toast = store.t("This QR code does not belong to a Telegram account.")
        }
    } catch {
        guard let message = store.failureText(error) else { return }
        store.toast = message
        TGHaptics.error()
    }
}

/// The background (gradient, a light in the middle and the pattern) with the card over it: what is saved.
@available(iOS 17.0, *)
struct TGQRPoster: View {
    @ObservedObject var model: TGQRModel
    var cardWidth: CGFloat

    var body: some View {
        ZStack {
            TGQRBackdrop(model: model)
            TGQRCard(matrix: model.matrix, label: model.label).frame(width: cardWidth)
        }
    }
}

@available(iOS 17.0, *)
struct TGQRBackdrop: View {
    @ObservedObject var model: TGQRModel
    @State private var animated: [String: UIImage] = [:]

    private var standard: [String: String] {
        var values: [String: String] = [:]
        for mark in model.style?.marks ?? [] where mark.id == nil { values[mark.key] = mark.emoji }
        return values
    }

    var body: some View {
        GeometryReader { geometry in
            ZStack {
                LinearGradient(colors: model.gradient, startPoint: .top, endPoint: .bottom)
                RadialGradient(colors: [.white.opacity(0.12), .clear], center: .center, startRadius: 0,
                               endRadius: max(geometry.size.width, geometry.size.height) * 0.6)
                if model.style?.kind == .emoji || model.style?.kind == .gift {
                    pattern(geometry.size)
                }
            }
        }
        .accessibilityHidden(true)
        .tgEmojiImages(model.store, (model.style?.marks ?? []).compactMap { mark in
            mark.id.map { TGDraftEmoji(id: $0, alt: mark.emoji, at: 0) }
        }, $animated, standard: standard, loadStills: false)
    }

    /// Telegram's scattered pattern: rows of large and small copies, each row shifted.
    private func pattern(_ size: CGSize) -> some View {
        let step: CGFloat = 78
        let rows = Int(size.height / step) + 2
        let columns = Int(size.width / step) + 2
        let sizes: [CGFloat] = [40, 18, 28, 12, 34, 16]
        return ZStack {
            ForEach(0..<rows, id: \.self) { row in
                ForEach(0..<columns, id: \.self) { column in
                    let side = sizes[(row * 2 + column * 3) % sizes.count]
                    mark(side, row + column)
                        .position(x: CGFloat(column) * step + (row.isMultiple(of: 2) ? 0 : step / 2),
                                  y: CGFloat(row) * step + CGFloat((column * 17) % 23))
                }
            }
        }
    }

    /// One copy, taking the emoji or gifts in turn.
    @ViewBuilder
    private func mark(_ side: CGFloat, _ place: Int) -> some View {
        let marks = model.style?.marks ?? []
        if !marks.isEmpty {
            let mark = marks[place % marks.count]
            if let image = animated[mark.key] ?? model.patterns[mark.key] {
                Image(uiImage: image).resizable().scaledToFit().frame(width: side, height: side)
            } else if model.style?.kind == .emoji {
                Text(mark.emoji).font(.system(size: side * 0.8))
            }
        }
    }
}

/// The white card: the code drawn as Telegram's (rounded modules, round finder patterns, the paper plane in the
/// middle) and the label under it.
@available(iOS 17.0, *)
struct TGQRCard: View {
    let matrix: [[Bool]]
    let label: String

    var body: some View {
        VStack(spacing: 14) {
            Canvas { context, size in draw(context, size) }
                .aspectRatio(1, contentMode: .fit)
                .overlay {
                    GeometryReader { geometry in
                        let side = geometry.size.width * 0.2
                        ZStack {
                            Circle().fill(.black)
                            Image(systemName: "paperplane.fill").font(.system(size: side * 0.42, weight: .bold))
                                .foregroundStyle(.white).rotationEffect(.degrees(12)).offset(x: -side * 0.03)
                        }
                        .frame(width: side, height: side)
                        .position(x: geometry.size.width / 2, y: geometry.size.height / 2)
                    }
                }
            Text(label).font(.system(size: 22, weight: .heavy, design: .rounded)).foregroundStyle(.black)
                .lineLimit(1).minimumScaleFactor(0.5)
        }
        .padding(.horizontal, 26).padding(.top, 26).padding(.bottom, 18)
        .background(.white, in: RoundedRectangle(cornerRadius: 36, style: .continuous))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(label)
    }

    private func finder(_ row: Int, _ column: Int, _ count: Int) -> Bool {
        (row < 7 && column < 7) || (row < 7 && column >= count - 7) || (row >= count - 7 && column < 7)
    }

    private func draw(_ context: GraphicsContext, _ size: CGSize) {
        let count = matrix.count
        guard count > 0 else { return }
        let cell = size.width / CGFloat(count)
        let center = CGFloat(count) / 2
        let clear = CGFloat(count) * 0.13
        var path = Path()
        for (row, cells) in matrix.enumerated() {
            for (column, dark) in cells.enumerated() where dark && !finder(row, column, count) {
                // The modules under the paper plane are left out (the code reads them back).
                if hypot(CGFloat(row) + 0.5 - center, CGFloat(column) + 0.5 - center) < clear { continue }
                let rect = CGRect(x: CGFloat(column) * cell, y: CGFloat(row) * cell, width: cell, height: cell).insetBy(dx: cell * 0.06, dy: cell * 0.06)
                path.addRoundedRect(in: rect, cornerSize: CGSize(width: cell * 0.3, height: cell * 0.3))
            }
        }
        context.fill(path, with: .color(.black))
        for (row, column) in [(0, 0), (0, count - 7), (count - 7, 0)] {
            let origin = CGPoint(x: CGFloat(column) * cell, y: CGFloat(row) * cell)
            let outer = CGRect(origin: origin, size: CGSize(width: cell * 7, height: cell * 7)).insetBy(dx: cell / 2, dy: cell / 2)
            context.stroke(Path(roundedRect: outer, cornerRadius: cell * 2), with: .color(.black), lineWidth: cell)
            let inner = CGRect(x: origin.x + cell * 2, y: origin.y + cell * 2, width: cell * 3, height: cell * 3)
            context.fill(Path(roundedRect: inner, cornerRadius: cell), with: .color(.black))
        }
    }
}

/// The screen.
@available(iOS 17.0, *)
struct TGQRScreen: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    /// A person found by «Scan QR code»: the screen closes and their card opens.
    let openPerson: @MainActor (TGChat) -> Void
    @StateObject private var model: TGQRModel
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @State private var panel: Panel?
    @State private var choosingEmoji = false
    @State private var question: TGSettingQuestion?

    enum Panel { case colors, gifts }

    init(store: TGStore, peer: Int64?, modern: Bool, openPerson: @escaping @MainActor (TGChat) -> Void) {
        self.store = store
        self.modern = modern
        self.openPerson = openPerson
        _model = StateObject(wrappedValue: TGQRModel(store: store, peer: peer))
    }

    private func t(_ key: String) -> String { store.t(key) }

    var body: some View {
        GeometryReader { geometry in
            ZStack {
                TGQRBackdrop(model: model).ignoresSafeArea()
                VStack(spacing: 0) {
                    top
                    Spacer(minLength: 12)
                    if model.loaded {
                        TGQRCard(matrix: model.matrix, label: model.label)
                            .frame(width: min(geometry.size.width * 0.75, panel == nil ? 340 : 240))
                            .animation(.snappy, value: panel)
                    } else if let failed = model.failed {
                        // 5.1: a failed load showed the spinner for good; now why, and «Retry».
                        VStack(spacing: 14) {
                            Text(failed).font(.body).foregroundStyle(.white).multilineTextAlignment(.center)
                            Button { Task { await model.load() } } label: {
                                Text(t("Retry")).font(.body.weight(.semibold)).foregroundStyle(.white)
                                    .frame(minWidth: 140, minHeight: 44)
                                    .background(.white.opacity(0.18), in: Capsule())
                            }
                            .buttonStyle(.plain)
                        }
                        .padding(.horizontal, 24)
                    } else {
                        ProgressView().tint(.white)
                    }
                    Spacer(minLength: 12)
                    if let panel { panelView(panel).transition(.move(edge: .bottom).combined(with: .opacity)) }
                    else if model.style?.kind == .emoji { chosenEmoji.transition(.opacity) }
                    bottom
                }
                .padding(.horizontal, 16)
                // 5.1: the app's notices («Image saved to Photos.») show above this full screen from their own window.
            }
            .environment(\.colorScheme, .dark)
        }
        .task { await model.load() }
        .sheet(isPresented: $choosingEmoji) {
            TGStickerSheet(store: store, conversation: store.conversation, custom: true, reactTo: nil, modern: modern,
                           then: { work in choosingEmoji = false; work() }, pickTitle: t("Emoji"),
                           pickEmoji: { id, alt in model.toggle(emoji: TGQRMark(emoji: alt, id: id.isEmpty ? nil : id)) })
        }
        .confirmationDialog(question?.text ?? "", isPresented: Binding(get: { question != nil }, set: { if !$0 { question = nil } }),
                            titleVisibility: .visible) {
            if let question {
                Button(t("Confirm")) { Task { await question.action() } }
                Button(t("Cancelar"), role: .cancel) {}
            }
        }
    }

    private var top: some View {
        HStack {
            Button { dismiss() } label: {
                Image(systemName: "xmark").font(.system(size: 18, weight: .semibold)).foregroundStyle(.white)
                    .frame(width: 44, height: 44).tgGlass(theme, in: Circle())
            }
            .accessibilityLabel(t("Close"))
            Spacer()
            Button {
                Task {
                    await tgScanQR(store, ask: { question = $0 }) { chat in
                        dismiss()
                        openPerson(chat)
                    }
                }
            } label: {
                Text(t("Scan QR code")).font(.system(size: 16, weight: .medium)).foregroundStyle(.white)
                    .padding(.horizontal, 16).frame(height: 44).tgGlass(theme, in: Capsule())
            }
        }
        .padding(.top, 8)
    }

    private var bottom: some View {
        HStack {
            Menu {
                Button { model.copyLink() } label: { Label(t("Copy link"), systemImage: "link") }
                Button { Task { await model.export("share", picture: picture()) } } label: {
                    Label(t("Share…"), systemImage: "square.and.arrow.up")
                }
            } label: {
                Image(systemName: "square.and.arrow.up").font(.system(size: 19, weight: .medium)).foregroundStyle(.white)
                    .frame(width: 50, height: 50).tgGlass(theme, in: Circle())
            }
            .accessibilityLabel(t("Share"))
            Spacer()
            if model.mine {
                HStack(spacing: 4) {
                    looksButton("paintpalette", t("Colors"), on: panel == .colors) { toggle(.colors) }
                    looksButton("face.smiling", t("Emoji"), on: model.style?.kind == .emoji) { panel = nil; choosingEmoji = true }
                    looksButton("gift", t("Gifts"), on: panel == .gifts) { toggle(.gifts) }
                    // Back to the colour alone: the emoji's colour stays; a gift goes back to Telegram's default.
                    if let kind = model.style?.kind, kind != .color {
                        looksButton("xmark", kind == .emoji ? t("Remove emoji") : t("Remove gift"), on: false) {
                            withAnimation(.snappy) { model.choose(plainStyle()) }
                        }
                        .transition(.scale.combined(with: .opacity))
                    }
                }
                .animation(.snappy, value: model.style?.kind)
                .padding(.horizontal, 6).frame(height: 50).tgGlass(theme, in: Capsule())
                Spacer()
            }
            Button { Task { await model.export("save_gallery", picture: picture()) } } label: {
                Image(systemName: "arrow.down").font(.system(size: 19, weight: .medium)).foregroundStyle(.white)
                    .frame(width: 50, height: 50).tgGlass(theme, in: Circle())
            }
            .disabled(model.busy || !model.loaded)
            .accessibilityLabel(t("Save"))
        }
        .padding(.bottom, 8)
    }

    /// The emoji of the pattern: a touch takes one out; «+» adds another (up to TGQRStyle.most).
    private var chosenEmoji: some View {
        HStack(spacing: 6) {
            ForEach(model.style?.emojis ?? [], id: \.key) { mark in
                Button { model.toggle(emoji: mark) } label: {
                    Group {
                        if let id = mark.id { TGStickerImage(store: store, id: id, emoji: mark.emoji, side: 26) }
                        else { TGReactionEmoji(store: store, value: mark.emoji, font: .system(size: 22), side: 26) }
                    }
                    .frame(width: 38, height: 38)
                    .overlay(alignment: .topTrailing) {
                        Image(systemName: "xmark.circle.fill").font(.system(size: 13)).foregroundStyle(.white, .black.opacity(0.55))
                            .offset(x: 4, y: -4)
                    }
                }
                .accessibilityLabel(t("Remove emoji") + " " + mark.emoji)
            }
            if (model.style?.emojis.count ?? 0) < TGQRStyle.most {
                Button { choosingEmoji = true } label: {
                    Image(systemName: "plus").font(.system(size: 17, weight: .semibold)).foregroundStyle(.white)
                        .frame(width: 38, height: 38)
                }
                .accessibilityLabel(t("Add emoji"))
            }
        }
        .padding(.horizontal, 10).frame(height: 50).tgGlass(theme, in: Capsule())
        .padding(.bottom, 10)
        .animation(.snappy, value: model.style?.emojis.map(\.key))
    }

    private func looksButton(_ symbol: String, _ label: String, on: Bool, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: 20, weight: .medium)).foregroundStyle(.white)
                .frame(width: 46, height: 42).background(on ? Color.white.opacity(0.2) : .clear, in: Capsule())
        }
        .accessibilityLabel(label)
        .accessibilityAddTraits(on ? .isSelected : [])
    }

    private func toggle(_ next: Panel) {
        withAnimation(.snappy) { panel = panel == next ? nil : next }
        if next == .gifts { Task { await model.loadGifts() } }
    }

    @ViewBuilder
    private func panelView(_ panel: Panel) -> some View {
        VStack(spacing: 10) {
            switch panel {
            case .colors:
                Text(t("Colors").uppercased()).font(.footnote).foregroundStyle(.white.opacity(0.6))
                ScrollView {
                    LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 10), count: 6), spacing: 10) {
                        ForEach(Array(model.colors.enumerated()), id: \.offset) { index, pair in
                            let chosen = model.style?.kind != .gift && (model.style?.color ?? 0) == index
                            Button { model.choose(colorStyle(index)) } label: {
                                Circle().fill(LinearGradient(colors: pair, startPoint: .top, endPoint: .bottom))
                                    .overlay { if chosen { Circle().strokeBorder(.white, lineWidth: 2.5).padding(-4) } }
                                    .aspectRatio(1, contentMode: .fit)
                            }
                            .accessibilityLabel(t("Color") + " \(index + 1)")
                            .accessibilityAddTraits(chosen ? .isSelected : [])
                        }
                    }
                    .padding(6)
                }
                .frame(maxHeight: 230)
            case .gifts:
                if let gifts = model.gifts, !gifts.isEmpty {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 10) {
                            ForEach(Array(gifts.enumerated()), id: \.offset) { _, gift in giftTile(gift) }
                        }
                        .padding(6)
                    }
                } else if model.gifts == nil {
                    ProgressView().tint(.white).frame(height: 160)
                } else {
                    Image(systemName: "gift").font(.system(size: 44)).foregroundStyle(.white.opacity(0.8)).padding(.top, 8)
                    Text(t("No gifts yet")).font(.headline).foregroundStyle(.white)
                    Text(t("Use any collectible gift you own to design your QR code.")).font(.footnote)
                        .foregroundStyle(.white.opacity(0.65)).multilineTextAlignment(.center)
                    Button(t("Explore gifts")) {
                        store.expectExternal()
                        if let url = URL(string: "https://fragment.com/gifts") { UIApplication.shared.open(url) }
                    }
                    .buttonStyle(.borderedProminent).clipShape(Capsule()).padding(.bottom, 6)
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity)
        .background(.black.opacity(0.35), in: RoundedRectangle(cornerRadius: 26, style: .continuous))
        .padding(.bottom, 10)
    }

    /// Without the emoji or the gift: the colour under the emoji alone, or Telegram's default.
    private func plainStyle() -> TGQRStyle? {
        guard let style = model.style, style.kind == .emoji, style.color != 0 else { return nil }
        return TGQRStyle(kind: .color, color: style.color)
    }

    /// A colour chosen: under the emoji when there is one; Telegram's default for the first colour alone.
    private func colorStyle(_ index: Int) -> TGQRStyle? {
        if var emoji = model.style, emoji.kind == .emoji {
            emoji.color = index
            return emoji
        }
        return index == 0 ? nil : TGQRStyle(kind: .color, color: index)
    }

    private func giftTile(_ gift: JSONValue) -> some View {
        let colors = (gift["colors"]?.array ?? []).compactMap(\.string).map { Color(hex: $0) }
        let chosen = model.style?.kind == .gift && model.style?.gifts.contains { $0["id"]?.string == gift["id"]?.string } == true
        return Button { model.toggle(gift: gift) } label: {
            ZStack {
                RoundedRectangle(cornerRadius: 16, style: .continuous)
                    .fill(LinearGradient(colors: colors.isEmpty ? [.gray, .black] : colors, startPoint: .top, endPoint: .bottom))
                if let emoji = gift["emoji"]?.string { TGStickerImage(store: store, id: emoji, emoji: "🎁", side: 56) }
            }
            .frame(width: 86, height: 96)
            .overlay { if chosen { RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(.white, lineWidth: 2.5) } }
            .overlay(alignment: .topTrailing) {
                if chosen {
                    Image(systemName: "checkmark.circle.fill").font(.system(size: 18)).foregroundStyle(.white, .blue).padding(5)
                }
            }
        }
        .accessibilityLabel(gift["title"]?.string ?? t("Gifts"))
        .accessibilityAddTraits(chosen ? .isSelected : [])
    }

    /// The picture saved or shared: the background and the card, at the phone's size and three times its points.
    private func picture() -> UIImage? {
        let renderer = ImageRenderer(content: TGQRPoster(model: model, cardWidth: 300).frame(width: 390, height: 693)
            .environment(\.colorScheme, .dark))
        renderer.scale = 3
        return renderer.uiImage
    }
}
