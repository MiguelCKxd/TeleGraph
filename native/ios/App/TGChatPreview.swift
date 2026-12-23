// 5.3.2 · The context menu owns its own copy of the tail, never the active TGConversation.
import SwiftUI

// An old row may outlive a settings update. Invalidate only the preview
// when permission changes, without observing the whole store in every row.
private struct TGListPreviewOwner: EnvironmentKey {
    static let defaultValue: String? = nil
}

extension EnvironmentValues {
    var tgListPreviewOwner: String? {
        get { self[TGListPreviewOwner.self] }
        set { self[TGListPreviewOwner.self] = newValue }
    }
}

@available(iOS 17.0, *)
struct TGChatPreviewLine: View {
    @Environment(\.tgListPreviewOwner) private var previewOwner
    let store: TGStore
    let chat: TGChat
    let prefix: Text
    var glyphSize: CGFloat?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let side = max(12, min(30, (glyphSize ?? theme.em) * 1.14))
        HStack(spacing: 3) {
            if chat.previewThumb, let id = chat.previewID, !chat.protected, chat.kind != "secret",
               let owner = previewOwner, owner == store.account, !store.locked {
                let url = store.client.bound(to: owner).resource("/media",
                            ["peer": String(chat.id), "id": String(id), "thumb": "1", "v": chat.previewRevision])
                TGCachedImage(url: url, side: 52) { Color.clear }
                    .frame(width: side, height: side)
                    .clipShape(RoundedRectangle(cornerRadius: chat.previewKind == "round" ? side/2 : 3))
                    .overlay {
                        if chat.previewKind == "video" || chat.previewKind == "animation" {
                            Image(systemName: "play.fill").font(.system(size: side * 0.46))
                                .foregroundStyle(.white).shadow(radius: 1)
                        }
                    }
                    .accessibilityHidden(true)
            }
            TGInlineLabel(store: store, text: chat.preview, emoji: chat.previewEmoji,
                          prefix: prefix, glyphSize: glyphSize, formats: chat.previewFormats)
        }
    }
}

@available(iOS 17.0, *)
struct TGReadOnlyChatPeek: View {
    @ObservedObject var store: TGStore
    @ObservedObject private var wallpapers: TGWallpapers
    @State private var loadingFirst = true
    @State private var partialIDs: Set<Int64> = []
    @State private var loadNotice: String?

    init(store: TGStore, chat: TGChat, classic: Bool = false, viewport: CGSize? = nil) {
        self.store = store
        self.wallpapers = store.wallpapers
        self.chat = chat
        self.classic = classic
        self.viewport = viewport
    }

    let chat: TGChat
    var classic = false
    var viewport: CGSize?
    @State private var nextBefore: Int64 = 0
    @State private var requestedBefore: Int64?
    @State private var loadingFailed = false
    @State private var unavailable = false
    @State private var nearStart = false
    @State private var readingBack = false
    @State private var initialAttempt = 0
    @Namespace private var transcriptSpace
    // A list preview lives outside the conversation's playback scope. Even non-interactive
    // audio rows read this environment object during layout, including lazily loaded pages.
    @State private var previewAudio = TGChatAudio()
    @State private var themeMemo = TGChatThemeMemo()
    // Build the album index once per accepted page. A scroll, live list event,
    // menu transition or progress change can all invalidate the preview body.
    @State private var rows = TGChatRows(messages: [], pending: [])
    private var messages: [TGMessage] { rows.messages }
    @State private var pinned: TGMessage?
    @State private var pinText = ""
    @State private var subtitle = ""
    @State private var account: String?
    @Environment(\.horizontalSizeClass) private var widthClass

    private var theme: TGTheme {
        themeMemo.theme(store.theme, store.wallpapers.look.palette(chat.id, dark: store.theme.dark),
                        source: store.wallpapers.look.source(chat.id, dark: store.theme.dark))
    }
    private var visible: Bool {
        !store.locked && account != nil && account == store.account
    }
    // The preview is sized from this scene, not the physical display. Leave space below it
    // for the original system menu. On an iPad the narrow column need not fill the display.
    private var bounds: CGSize {
        let windows = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap(\.windows)
        let size = (windows.first(where: \.isKeyWindow) ?? windows.first)?.bounds.size ?? CGSize(width: 390, height: 844)
        let width = min(max(1, size.width - 18), widthClass == .regular ? 438 : 402)
        let height = max(100, min(width * 1.21, size.height * (size.width > size.height ? 0.62 : 0.54)))
        return CGSize(width: width, height: height)
    }
    var body: some View {
        let size = viewport ?? bounds
        let space = transcriptSpace
        ZStack(alignment: .bottom) {
            theme.backdrop
            if visible {
                TGChatBackdropView(store: store, wallpapers: wallpapers, peer: chat.id)
            }
        }
        .frame(width: classic ? nil : size.width, height: classic ? min(226, size.height) : size.height, alignment: .bottom)
        .overlay(alignment: .bottom) {
            if visible {
                ScrollView(.vertical, showsIndicators: false) {
                    VStack(spacing: 0) {
                        if !unavailable && !chat.protected && (nextBefore > 0 || loadingFailed) {
                            pageControl
                        }
                        if let notice = loadNotice, !unavailable {
                            Text(verbatim: notice)
                                .font(.footnote).multilineTextAlignment(.center).lineLimit(3)
                                .padding(8).background(.regularMaterial, in: RoundedRectangle(cornerRadius: 12))
                        }
                        transcript.environment(previewAudio).allowsHitTesting(false)
                    }
                    .padding(.top, classic ? 4 : (pinned == nil ? 58 : 112))
                    .onGeometryChange(for: Bool.self) { proxy in
                        proxy.frame(in: .named(space)).minY > -96
                    } action: { atStart in
                        if #unavailable(iOS 18.0) { startChanged(atStart) }
                    }
                }
                .coordinateSpace(name: space)
                .defaultScrollAnchor(.bottom)
                .scrollBounceBehavior(.basedOnSize)
                .modifier(TGPeekScrollTracking(changed: startChanged, dragged: dragStarted))
                .simultaneousGesture(DragGesture(minimumDistance: 8).onChanged { drag in
                    if drag.translation.height > 4 { dragStarted() }
                })
                .accessibilityIdentifier("TGPeekTranscript")
                .task(id: requestedBefore) {
                    if let before = requestedBefore { await loadOlder(before) }
                }
            }
        }
        .clipped()
        .overlay {
            if loadingFirst && messages.isEmpty && !chat.protected && chat.kind != "secret" {
                TGDelayedLoading {
                    ProgressView().padding(12).background(.regularMaterial, in: Circle())
                }
            }
        }
        .overlay(alignment: .top) {
            if visible && !classic { header.allowsHitTesting(false) }
        }
        .tgIncomingSurface(wallpapers, peer: chat.id, visible: visible, extend: false)
        .clipShape(RoundedRectangle(cornerRadius: classic ? 12 : 26, style: .continuous))
        .environment(\.tgTheme, theme)
        .environment(\.tgMenuPreview, true)
        .environment(\.colorScheme, theme.dark ? .dark : .light)
        .task(id: initialAttempt) { await load() }
        .onChange(of: store.connection) { _, state in
            guard state == "online", visible, !unavailable, loadingFailed, !loadingFirst,
                  requestedBefore == nil else { return }
            if nextBefore == 0 { initialAttempt += 1 } else { requestOlder() }
        }
        .onChange(of: chat.protected) { _, protected in if protected { discard() } }
    }

    private var header: some View {
        VStack(spacing: 8) {
            VStack(spacing: 0) {
                HStack(spacing: 4) {
                    TGInlineLabel(store: store, text: chat.isSelf ? store.t("Saved Messages") : chat.name,
                                  emoji: chat.nameEmoji, status: chat.emojiStatus)
                        .font(theme.ems(1, px: 16 * theme.barFontScale)).fontWeight(.semibold)
                        .foregroundStyle(.primary).lineLimit(1)
                    if chat.muted {
                        Image(systemName: "speaker.slash.fill").font(.caption2).foregroundStyle(.primary.opacity(0.82))
                    }
                }
                if !chat.isSelf && !subtitle.isEmpty {
                    Text(verbatim: subtitle).font(theme.ems(1, px: 12 * theme.barFontScale))
                        .foregroundStyle(.primary.opacity(0.82)).lineLimit(1)
                }
            }
            .padding(.horizontal, 16)
            .frame(minHeight: 44)
            .tgGlass(theme, in: Capsule())
            .background((theme.dark ? Color.black : Color.white).opacity(0.46), in: Capsule())
            if let pinned {
                HStack(spacing: 9) {
                    Rectangle().fill(theme.accentFill(theme.strong)).frame(width: 2, height: 30)
                    if pinned.visual && store.inlineMedia {
                        TGMediaPreview(store: store, peer: chat.id, message: pinned, side: 34,
                                       shape: AnyShape(RoundedRectangle(cornerRadius: 5)),
                                       fill: theme.panel, ink: theme.text, modern: true, tile: CGSize(width: 34, height: 34))
                            .frame(width: 34, height: 34)
                    }
                    VStack(alignment: .leading, spacing: 0) {
                        Text(store.t("Pinned messages")).font(theme.font(.footnote, bold: true))
                            .foregroundStyle(.primary)
                        TGInlineLabel(store: store, text: pinText, emoji: pinned.emoji)
                            .font(theme.font(.footnote)).foregroundStyle(.primary.opacity(0.88))
                    }
                    .lineLimit(1)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    Image(systemName: "pin.fill").font(.footnote).foregroundStyle(.primary.opacity(0.82))
                }
                .padding(.horizontal, 14).padding(.vertical, 6)
                .tgGlass(theme, in: Capsule())
                .background((theme.dark ? Color.black : Color.white).opacity(0.46), in: Capsule())
                .padding(.horizontal, 10)
            }
        }
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
        .padding(.top, 8).padding(.horizontal, 3)
    }

    private var pageControl: some View {
        Button {
            if nextBefore == 0 { initialAttempt += 1 } else { requestOlder() }
        } label: {
            Group {
                if requestedBefore != nil || loadingFirst { ProgressView() }
                else if loadingFailed { Text(store.t("Reintentar")) }
                else { Image(systemName: "chevron.up") }
            }
            .padding(.horizontal, 12).frame(minWidth: 44, minHeight: 44)
            .background(.regularMaterial, in: Capsule())
        }
        .buttonStyle(.plain)
        .disabled(requestedBefore != nil || loadingFirst)
        .accessibilityLabel(store.t(loadingFailed ? "Reintentar" : "Mensajes anteriores"))
    }

    private func startChanged(_ value: Bool) {
        nearStart = value
        if value && readingBack && !loadingFailed { requestOlder() }
    }

    private func dragStarted() {
        if !readingBack { readingBack = true }
        if nearStart && !loadingFailed { requestOlder() }
    }

    private func requestOlder() {
        guard visible, !unavailable, !chat.protected, nextBefore > 0, requestedBefore == nil else { return }
        requestedBefore = nextBefore
    }

    private func discard() {
        unavailable = true
        partialIDs = []
        loadingFirst = false
        loadNotice = nil
        nextBefore = 0
        requestedBefore = nil
        pinned = nil
        pinText = ""
        rows = TGChatRows(messages: [], pending: [])
    }

    @MainActor private func loadOlder(_ before: Int64) async {
        guard visible, let owner = account, !unavailable, !chat.protected, chat.kind != "secret" else { return }
        let client = store.client.bound(to: owner)
        let result: JSONValue
        do {
            result = try await client.telegramPanel(account: .string(owner), page: "chat_preview",
                peer: .number(Double(chat.id)), args: ["before": .number(Double(before))])
        } catch {
            guard !Task.isCancelled, visible, requestedBefore == before, !unavailable else { return }
            requestedBefore = nil
            loadingFailed = true
            loadNotice = store.t("No se pudo completar esta acción. Vuelve a intentarlo.")
            return
        }
        guard !Task.isCancelled, store.account == owner, !store.locked,
              requestedBefore == before, !unavailable else { return }
        defer { requestedBefore = nil }
        guard result["unavailable"]?.bool != true else { discard(); return }
        loadNotice = nil
        loadingFailed = result["partial"]?.bool == true
        let cursor = result["next_before"]?.int ?? 0
        nextBefore = loadingFailed ? before : (cursor > 0 && cursor < before ? cursor : 0)
        // A sparse local page is provisional. Replace it, including any removed or edited rows,
        // with the authoritative result from the SAME cursor before allowing another page.
        var page = messages
        if !partialIDs.isEmpty { page.removeAll { partialIDs.contains($0.id) } }
        var known = Set(page.map(\.id))
        let earlier = TGMessage.list(result["messages"]).filter { $0.id < before && known.insert($0.id).inserted }
        partialIDs = loadingFailed ? Set(earlier.map(\.id)) : []
        // The bottom anchor keeps the same messages under the finger when a page is prepended.
        // Never chain requests through filtered pages without another explicit gesture.
        if !earlier.isEmpty || page.count != messages.count {
            page.insert(contentsOf: earlier, at: 0)
            rows = TGChatRows(messages: page, pending: [])
        }
        readingBack = false
    }

    private var transcript: some View {
        // Old lazy row closures may still run while a new page is landing.
        // Capture the same immutable index for the collection and its content.
        let rows = self.rows
        return VStack(spacing: 4) {
            if messages.isEmpty {
                if !loadingFirst && !loadingFailed && !unavailable && nextBefore == 0 &&
                   !chat.protected && chat.kind != "secret" {
                    Text(store.t("No hay mensajes en este chat.")).font(.footnote)
                        .padding(8).background(.regularMaterial, in: Capsule())
                }
            } else {
                // Materialize the visible tail so that photo heights are known at first layout.
                // Keep older rows lazy, including when scrolling back through long conversations.
                if rows.count > 12 {
                    LazyVStack(spacing: 4) {
                        ForEach(rows.dropLast(12)) { row in messageRow(row, in: rows) }
                    }
                }
                ForEach(rows.suffix(12)) { row in messageRow(row, in: rows) }
            }
        }
        // Give the last tail clearance from the modern preview's 26 pt rounded corner.
        .padding(.horizontal, 8)
        .padding(.bottom, !classic && theme.bubbles && theme.presentation.bubbleTails ? 16 : 8)
        .frame(maxWidth: .infinity)
    }

    @ViewBuilder private func messageRow(_ row: TGChatRows.Row, in rows: TGChatRows) -> some View {
        if case .message(let message) = rows.line(row) {
            if let day = rows.dayStart(row, fromStart: nextBefore == 0 && (!classic || rows.messages.count < 12)) {
                TGHistoryEdge(text: TGClock.day(day, store), busy: false)
            }
            let run = rows.run(message.id, tails: theme.bubbles && theme.presentation.bubbleTails, saved: chat.isSelf)
            let reply = message.replyTo.flatMap { id -> TGMessage? in
                let i = TGChatRows.lowerBound(rows.messages, id)
                return i < rows.messages.count && rows.messages[i].id == id ? rows.messages[i] : nil
            }
            TGModernMessageView(store: store, chat: chat, message: message, replied: reply,
                                look: TGRowLook(store), top: run.top, bottom: run.bottom)
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(Text(verbatim: message.formats.contains { $0.style == "spoiler" }
                    ? store.t("Spoiler") : message.sender + " " + message.quote(store)))
        }
    }

    private func adoptPin(_ value: JSONValue?) {
        guard let pin = TGMessage.list(value).first, !pin.protected else { return }
        pinText = value?.array?.first?["preview_text"]?.string ?? pin.quote(store)
        pinned = pin
    }

    @MainActor private func load() async {
        guard let owner = store.account, !store.locked, account == nil || account == owner else {
            discard(); return
        }
        account = owner
        guard !chat.protected, chat.kind != "secret", !unavailable else { discard(); return }
        loadingFirst = true
        loadNotice = nil
        readingBack = false
        nextBefore = 0
        partialIDs = []
        subtitle = chat.online ? store.t("Online") : ""
        let client = store.client.bound(to: owner)
        let result: JSONValue
        do {
            result = try await client.telegramPanel(account: .string(owner), page: "chat_preview",
                peer: .number(Double(chat.id)), args: classic ? [:] : ["header": .bool(true)])
        } catch {
            guard !Task.isCancelled, visible, !unavailable else { return }
            loadingFirst = false
            loadingFailed = true
            loadNotice = store.t("No se pudo completar esta acción. Vuelve a intentarlo.")
            // Keep a provisional page visible when a retry fails. Protection,
            // account changes and unavailable answers still invalidate it.
            return
        }
        guard !Task.isCancelled, store.account == owner, !store.locked else { return }
        guard !unavailable, result["unavailable"]?.bool != true else { discard(); return }
        loadingFirst = false
        loadingFailed = result["partial"]?.bool == true
        pinned = nil
        let messages = TGMessage.list(result["messages"])
        rows = TGChatRows(messages: messages, pending: [])
        nextBefore = result["next_before"]?.int ?? 0
        guard !classic else { return }
        if let status = result["status"]?.string, !status.isEmpty { subtitle = status }
        adoptPin(result["pinned"])
        // Delay the one-row pinned lookup until the preview has actually stayed open.
        guard pinned == nil, !messages.isEmpty, result["check_pin"]?.bool == true else { return }
        try? await Task.sleep(for: .milliseconds(260))
        guard !Task.isCancelled, store.account == owner, !store.locked, !unavailable else { return }
        let detail = try? await client.telegramPanel(account: .string(owner), page: "chat_preview_pin",
                                                     peer: .number(Double(chat.id)), args: [:])
        guard !Task.isCancelled, store.account == owner, !store.locked else { return }
        if !unavailable { adoptPin(detail?["pinned"]) }
    }
}

/// Register only visible rows. Resolve the frame at the long press, without publishing scroll positions.
@available(iOS 17.0, *)
struct TGPeekAnchor: UIViewRepresentable {
    let presentation: TGPeekPresentation
    let peer: Int64
    final class Marker: UIView { var peer: Int64 = 0 }
    func makeUIView(context: Context) -> Marker {
        let marker = Marker()
        marker.isUserInteractionEnabled = false
        marker.accessibilityElementsHidden = true
        presentation.rows.add(marker)
        return marker
    }
    func updateUIView(_ marker: Marker, context: Context) { marker.peer = peer }
}

// The list owns the presentation. Its lifetime must not depend on a recycled row.
// Commands execute only after UIKit has finished dismissing this controller. This also
// lets an action present its own confirmation, sheet or navigation destination.
@available(iOS 17.0, *)
@MainActor final class TGPeekPresentation: ObservableObject {
    struct Request: Identifiable {
        let id = UUID()
        let chat: TGChat
        let account: String
        let revision: Int
        let source: CGRect?
    }
    fileprivate let rows = NSHashTable<TGPeekAnchor.Marker>.weakObjects()
    @Published private(set) var closing = false
    @Published var lifted: Int64?
    private(set) var destination: CGRect?
    @Published var request: Request?
    private var active: Request?
    private var pending: (() -> Void)?
    var blocking: Bool { active != nil }

    func show(_ chat: TGChat, in store: TGStore) {
        guard !blocking, let owner = store.account, !store.locked else { return }
        let source = frame(for: chat.id)
        destination = nil
        let target = Request(chat: chat, account: owner, revision: store.revision, source: source)
        closing = false
        active = target
        TGHaptics.tap()
        present(target)
    }

    private func frame(for peer: Int64) -> CGRect? {
        // During a list diff both the disappearing and incoming marker can
        // still belong to a window. Prefer the visible, most complete row.
        var best: CGRect?
        var bestArea: CGFloat = 0
        for row in rows.allObjects where row.peer == peer {
            guard let window = row.window, !row.bounds.isEmpty else { continue }
            let frame = row.convert(row.bounds, to: window)
            var visible = frame.intersection(window.bounds)
            var parent = row.superview
            while let view = parent, !visible.isEmpty {
                if view.clipsToBounds { visible = visible.intersection(view.convert(view.bounds, to: window)) }
                parent = view.superview
            }
            guard !visible.isEmpty else { continue }
            let area = visible.width * visible.height
            if area > bestArea { bestArea = area; best = frame }
        }
        return best
    }

    private func present(_ item: Request?) {
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) { request = item }
    }

    func close(then action: (() -> Void)? = nil) {
        guard let request, !closing else { return }
        pending = action
        // Rotation, filtering and live reordering can move or recycle the original row.
        destination = frame(for: request.chat.id)
        if request.source == nil || destination == nil || UIAccessibility.isReduceMotionEnabled { present(nil) }
        else { closing = true }
    }

    // The animation may already have cleared request while UIKit is still
    // dismissing the cover. The command belongs to active until onDismiss.
    func cancel(_ id: UUID? = nil) {
        guard let active, id == nil || id == active.id else { return }
        pending = nil
        finishClosing(active.id)
    }

    func finishClosing(_ id: UUID) {
        guard request?.id == id else { return }
        present(nil)
    }

    func finished(_ store: TGStore, chats: TGChatList) {
        let command = pending
        pending = nil
        let target = active
        active = nil
        lifted = nil
        closing = false
        guard let target, !store.locked, store.account == target.account, store.revision == target.revision,
              chats.chat(target.chat.id) != nil else { return }
        command?()
    }
}

@available(iOS 17.0, *)
private struct TGPeekActionKey: EnvironmentKey {
    static let defaultValue: TGPeekPresentation? = nil
}

@available(iOS 17.0, *)
private extension EnvironmentValues {
    var tgPeekActions: TGPeekPresentation? {
        get { self[TGPeekActionKey.self] }
        set { self[TGPeekActionKey.self] = newValue }
    }
}

/// A normal SwiftUI Button everywhere, including accessibility actions and nested menus.
/// Only the overlay defers its command until the preview has disappeared.
@available(iOS 17.0, *)
struct TGPeekButton<Content: View>: View {
    @Environment(\.tgPeekActions) private var presentation
    private let role: ButtonRole?
    private let action: () -> Void
    private let label: Content

    init(role: ButtonRole? = nil, action: @escaping () -> Void, @ViewBuilder label: () -> Content) {
        self.role = role
        self.action = action
        self.label = label()
    }
    var body: some View {
        Button(role: role) {
            if let presentation { presentation.close(then: action) } else { action() }
        } label: { label }
    }
}

@available(iOS 17.0, *)
private struct TGPeekMenuLabel: LabelStyle {
    let theme: TGTheme
    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 12) {
            configuration.icon.foregroundStyle(.tint).frame(width: 24)
            configuration.title.fixedSize(horizontal: false, vertical: true)
                .tgTextAlignment(theme, .menu)
        }
        .padding(.horizontal, 18)
        .padding(.vertical, 9)
        .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
        .contentShape(Rectangle())
    }
}

@available(iOS 17.0, *)
private struct TGPeekRowStyle: ButtonStyle {
    @Environment(\.tgTheme) private var theme
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .foregroundStyle(configuration.role == .destructive ? Color.red : Color.primary)
            .tint(configuration.role == .destructive ? Color.red : theme.strong)
            .background(Color.primary.opacity(configuration.isPressed ? 0.13 : 0))
            .contentShape(Rectangle())
    }
}

@available(iOS 17.0, *)
struct TGChatPeekOverlay<Actions: View>: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    @ObservedObject var presentation: TGPeekPresentation
    let target: TGPeekPresentation.Request
    @ViewBuilder let actions: (TGChat) -> Actions
    @Environment(\.scenePhase) private var phase
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.dynamicTypeSize) private var type
    @State private var appeared = false
    @State private var returning = false

    private var current: TGChat? {
        guard !store.locked, store.account == target.account, store.revision == target.revision,
              phase != .background else { return nil }
        return chats.chat(target.chat.id)
    }

    var body: some View {
        GeometryReader { proxy in
            ZStack {
                Color.black.opacity(appeared && !returning ? 0.36 : 0)
                    .animation(.easeOut(duration: 0.17), value: returning)
                    .ignoresSafeArea().contentShape(Rectangle())
                    .onTapGesture { presentation.close() }
                    .accessibilityLabel(store.t("Cerrar"))
                    .accessibilityAddTraits(.isButton)
                    .accessibilityAction { presentation.close() }
                if let chat = current {
                    panels(chat, proxy.frame(in: .global))
                        .opacity(appeared || reduceMotion || target.source != nil ? 1 : 0)
                }
            }
            .frame(width: proxy.size.width, height: proxy.size.height)
        }
        .environment(\.tgTheme, store.theme)
        .tint(store.theme.strong)
        .preferredColorScheme(store.theme.dark ? .dark : .light)
        .presentationBackground(.clear)
        .accessibilityAction(.escape) { presentation.close() }
        .onChange(of: current == nil, initial: true) { _, expired in
            if expired { presentation.cancel(target.id) }
        }
        .allowsHitTesting(!presentation.closing)
        .onChange(of: presentation.closing) { _, closing in
            guard closing else { return }
            guard current != nil else { presentation.cancel(target.id); return }
            if reduceMotion || store.theme.reduceMotion { presentation.finishClosing(target.id); return }
            withAnimation(.spring(duration: 0.33, bounce: 0.2), completionCriteria: .logicallyComplete) {
                returning = true
            } completion: {
                presentation.finishClosing(target.id)
            }
        }
        .onAppear {
            if target.source != nil, current != nil { presentation.lifted = target.chat.id }
            withAnimation(reduceMotion || store.theme.reduceMotion ? nil : .spring(duration: 0.36, bounce: 0.2)) { appeared = true }
        }
        .background {
            Button(store.t("Cerrar")) { presentation.close() }
                .keyboardShortcut(.cancelAction).frame(width: 0, height: 0).hidden()
        }
    }

    @ViewBuilder private func panels(_ chat: TGChat, _ frame: CGRect) -> some View {
        let size = frame.size
        // Work in this scene's safe rectangle, including a split window or a rotated phone.
        // On short screens the two independently scrollable regions sit side by side.
        let width = max(1, size.width - 32)
        let height = max(1, size.height - 26)
        let across = height < 510 && width >= 514
        let gap: CGFloat = across ? 14 : 16
        let menuWidth = min(width, type.isAccessibilitySize ? 310 : 250, across ? width * 0.43 : width)
        let cardWidth = max(1, min(440, across ? width - menuWidth - gap : width))
        let cardHeight = max(1, min(across ? height : height * 0.59, cardWidth * 1.21))
        let menuHeight = max(1, min(across ? height : height - cardHeight - gap, 394))
        let layout = across ? AnyLayout(HStackLayout(alignment: .top, spacing: gap))
                            : AnyLayout(VStackLayout(alignment: .leading, spacing: gap))
        let source = (returning ? presentation.destination : target.source) ?? frame
        let start = CGPoint(x: frame.midX - (across ? (menuWidth + gap) / 2 : 0),
                            y: frame.midY - (across ? 0 : (menuHeight + gap) / 2))
        let compact = target.source != nil && (!appeared || returning) && !store.theme.reduceMotion && !reduceMotion
        let childWidth = compact ? source.width : cardWidth
        let childHeight = compact ? max(44, source.height) : cardHeight
        layout {
            ZStack(alignment: .top) {
                TGReadOnlyChatPeek(store: store, chat: chat, viewport: CGSize(width: cardWidth, height: cardHeight))
                    .animation(.easeOut(duration: returning ? 0.16 : 0.11)) { content in
                        content.opacity(compact ? 0 : 1)
                    }
                if target.source != nil && !reduceMotion && !store.theme.reduceMotion {
                    TGModernChatRow(store: store, looks: store.rowLooks, chat: chat, typing: chats.isTyping(chat.id),
                                    doing: chats.activity(chat.id, store.t), tags: store.theme.folderTags ? chats.tags(chat.id) : [],
                                    ring: store.theme.background)
                        .environment(\.tgTheme, store.theme.listRowTheme)
                        .frame(width: source.width, height: source.height)
                        .accessibilityHidden(true).allowsHitTesting(false)
                        .animation(.easeInOut(duration: 0.17)) { content in
                            content.opacity(compact ? 1 : 0)
                        }
                }
            }
            .frame(width: childWidth, height: childHeight, alignment: .top)
            .background(store.theme.background)
            .clipShape(RoundedRectangle(cornerRadius: compact ? 0 : 26, style: .continuous))
            .shadow(color: .black.opacity(compact ? 0 : 0.24), radius: 16, y: 6)
            .frame(width: cardWidth, height: cardHeight)
            .offset(x: compact ? source.midX - start.x : 0, y: compact ? source.midY - start.y : 0)
            .zIndex(1)
            ScrollView(.vertical, showsIndicators: false) {
                VStack(alignment: .leading, spacing: 0) { actions(chat) }
                    .buttonStyle(TGPeekRowStyle())
                    .labelStyle(TGPeekMenuLabel(theme: store.theme))
                    .font(.body)
                    .padding(.vertical, 8)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .environment(\.tgPeekActions, presentation)
            .frame(width: menuWidth, height: menuHeight)
            .clipShape(RoundedRectangle(cornerRadius: 28, style: .continuous))
            .tgGlass(store.theme, in: RoundedRectangle(cornerRadius: 28, style: .continuous))
            .accessibilityIdentifier("TGPeekActions")
            .scaleEffect(compact ? 0.93 : 1, anchor: .topLeading)
            .offset(y: compact ? 22 : 0)
            .opacity(compact ? 0 : 1)
            .animation(.easeOut(duration: returning ? 0.15 : 0.20), value: compact)
        }
    }
}

// A trackpad or secondary mouse click should use the same presentation as the touch gesture.
@available(iOS 18.0, *)
private struct TGPeekSecondaryClick: UIGestureRecognizerRepresentable {
    let perform: () -> Void
    // buttonMaskRequired applies to mouse buttons only. Direct touches also
    // matched it, opening a second preview when a short hold ended.
    final class Coordinator: NSObject, UIGestureRecognizerDelegate {
        func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer, shouldReceive event: UIEvent) -> Bool {
            event.buttonMask.contains(.secondary)
        }
    }
    func makeCoordinator(converter: CoordinateSpaceConverter) -> Coordinator { Coordinator() }
    func makeUIGestureRecognizer(context: Context) -> UITapGestureRecognizer {
        let recognizer = UITapGestureRecognizer()
        recognizer.delegate = context.coordinator
        recognizer.buttonMaskRequired = .secondary
        return recognizer
    }
    func handleUIGestureRecognizerAction(_ recognizer: UITapGestureRecognizer, context: Context) {
        if recognizer.state == .ended { perform() }
    }
}

// A List row with reorder and swipe actions already has UIKit recognizers. A SwiftUI
// long-press attached after those actions loses to them, even on an entirely still hold.
@available(iOS 18.0, *)
private final class TGPeekTouch: UILongPressGestureRecognizer {
    var feedback: ((Bool) -> Void)?
    private var start: CGPoint?
    private func lift() {
        guard start != nil else { return }
        start = nil
        feedback?(false)
    }
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) {
        super.touchesBegan(touches, with: event)
        guard start == nil, touches.count == 1, let touch = touches.first, state == .possible else { lift(); return }
        start = touch.location(in: nil)
        feedback?(true)
    }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent) {
        super.touchesMoved(touches, with: event)
        guard let start, let point = touches.first?.location(in: nil) else { return }
        if hypot(start.x - point.x, start.y - point.y) > allowableMovement { lift() }
    }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent) {
        lift()
        super.touchesEnded(touches, with: event)
    }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent) {
        lift()
        super.touchesCancelled(touches, with: event)
    }
    override func reset() {
        lift()
        super.reset()
    }
}

@available(iOS 18.0, *)
private struct TGPeekHold: UIGestureRecognizerRepresentable {
    var feedback: ((Bool) -> Void)? = nil
    let duration: Double
    let perform: () -> Void
    final class Coordinator: NSObject, UIGestureRecognizerDelegate {
        func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                               shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool { true }
    }
    func makeCoordinator(converter: CoordinateSpaceConverter) -> Coordinator { Coordinator() }
    func makeUIGestureRecognizer(context: Context) -> UILongPressGestureRecognizer {
        let hold = feedback == nil ? UILongPressGestureRecognizer() : TGPeekTouch()
        (hold as? TGPeekTouch)?.feedback = feedback
        hold.minimumPressDuration = duration
        hold.allowableMovement = 12
        hold.delegate = context.coordinator
        return hold
    }
    func updateUIGestureRecognizer(_ hold: UILongPressGestureRecognizer, context: Context) {
        (hold as? TGPeekTouch)?.feedback = feedback
        if hold.minimumPressDuration != duration { hold.minimumPressDuration = duration }
    }
    func handleUIGestureRecognizerAction(_ hold: UILongPressGestureRecognizer, context: Context) {
        if hold.state == .began { perform() }
    }
}

/// Lift the row without moving its hit target or the anchor used by the peek transition.
@available(iOS 17.0, *)
struct TGPeekPressEffect: ViewModifier {
    let pressing: Bool
    let glass: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private var wash: some View {
        let shape = RoundedRectangle(cornerRadius: 19, style: .continuous)
        return Group {
            if #available(iOS 26.0, *), glass {
                shape.fill(.clear).glassEffect(.clear.tint(.white.opacity(0.12)), in: shape)
            } else {
                shape.fill(theme.selected)
            }
        }
        .padding(.horizontal, -10)
        .padding(.vertical, -1)
        .allowsHitTesting(false)
    }

    func body(content: Content) -> some View {
        let still = theme.reduceMotion || reduceMotion
        let duration = theme.presentation.gestures.hold(0.41)
        let animation: Animation = pressing ? .easeOut(duration: duration) : .spring(duration: 0.26, bounce: 0.08)
        content
            .background { if pressing { wash.transition(.opacity) } }
            .scaleEffect(pressing && !still ? 0.98 : 1)
            .animation(still ? nil : animation, value: pressing)
    }
}

@available(iOS 17.0, *)
struct TGPeekGesture: ViewModifier {
    @Environment(\.tgTheme) private var theme
    var feedback = false
    var glass = false
    let show: () -> Void
    @State private var pressing = false

    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            if feedback {
                content
                    .modifier(TGPeekPressEffect(pressing: pressing, glass: glass))
                    .gesture(TGPeekHold(feedback: { pressing = $0 },
                                        duration: theme.presentation.gestures.hold(0.41), perform: show))
                    .gesture(TGPeekSecondaryClick(perform: show))
                    .onDisappear { pressing = false }
            } else {
                content.gesture(TGPeekHold(duration: theme.presentation.gestures.hold(0.41), perform: show)).gesture(TGPeekSecondaryClick(perform: show))
            }
        } else {
            content.highPriorityGesture(
                LongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.41), maximumDistance: 12).onEnded { _ in show() }
            )
        }
    }
}

@available(iOS 17.0, *)
private struct TGPeekScrollTracking: ViewModifier {
    let changed: (Bool) -> Void
    let dragged: () -> Void
    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            content
                .onScrollGeometryChange(for: Bool.self) { geometry in
                    geometry.visibleRect.minY <= max(96, geometry.visibleRect.height * 0.6)
                } action: { _, value in changed(value) }
                .onScrollPhaseChange { _, phase in if phase == .interacting { dragged() } }
        } else {
            content
        }
    }
}
