// 4.0 phase 3a: the photo and video viewer, as presentGallery() in media_gallery.js: the pictures and videos
// of a chat (or of its shared media) one per page, from the one tapped. Swipe or ‹ › for the others (older
// pages load at the start), pinch or double tap to zoom, a tap hides the bars, drag down to close with the
// screen below showing through; videos play in place. Save and share fetch the file through the downloads.
import AVKit
import Combine
import SwiftUI

/// What the viewer opens: the photos and videos a chat or a shared media list knows, at one of them.
@available(iOS 17.0, *)
struct TGViewerRequest: Identifiable {
    let id = UUID()
    let peer: Int64
    /// Shown while a picture has no sender (the chat's name).
    let title: String
    let selected: TGMessage
    /// Everything known now; only photos, videos and GIFs are kept.
    let items: @MainActor () -> [TGMessage]
    /// Loads the page before the oldest; false when there is nothing more.
    let more: (@MainActor () async -> Bool)?
    /// 4.3: answers the picture shown (one photo of an album, too), from the chat it was opened in.
    var reply: (@MainActor (TGMessage) -> Void)? = nil
}

@available(iOS 17.0, *)
extension TGMessage {
    /// A picture or a video the viewer can show (stickers and round videos stay in the chat).
    var viewable: Bool { visual && ["image", "video", "gif"].contains(kind ?? "") }
}

/// A shared-media page can point to an ordinary chat, a forum topic or a channel discussion.
@available(iOS 17.0, *)
@MainActor
private struct TGGalleryTarget {
    let peer: Int64
    let route: TGRoute
    let id: Int64

    static func resolve(_ request: TGViewerRequest, item: TGMessage, store: TGStore, account: String) async throws -> Self {
        let peer = request.peer
        let chat = store.chats.chat(peer) ?? TGChat(id: peer, name: request.title)
        var topic = item.topicID
        if topic == nil && (store.forums.isForum(chat) || chat.kind.isEmpty ||
                            (chat.kind == "group" && (item.threadRoot != nil || item.forwarded != nil))) {
            if store.connection == "offline" {
                throw TGClientError.core(store.t("Connect to go to the message."))
            }
            let origin = try await store.client.galleryOrigin(peer: .number(Double(peer)), id: .number(Double(item.id)), account: .string(account))
            if let source = origin["source"]?.int, let post = origin["post"]?.int {
                var channel = store.chats.chat(source) ?? TGChat(id: source, name: origin["source_name"]?.string ?? String(source))
                channel.kind = "channel"
                return Self(peer: peer, route: .comments(channel, post), id: item.id)
            }
            topic = origin["topic"]?.int
        }
        let route = topic.map { TGRoute.topic(chat, TGForumTopic(id: $0, title: "")) } ?? .chat(chat)
        return Self(peer: peer, route: route, id: item.id)
    }

    private func ready(_ conversation: TGConversation) -> Bool {
        guard conversation.peer == peer, !conversation.loading else { return false }
        switch route {
        case .topic(let chat, let topic): return conversation.shows(chat.id, topic: topic, comments: nil)
        case .comments(let channel, let post): return conversation.shows(channel.id, topic: nil, comments: post)
        case .chat(let chat): return conversation.shows(chat.id, topic: nil, comments: nil)
        default: return false
        }
    }

    func reveal(using store: TGStore, revision: Int, navigate: (TGRoute) -> Void) async {
        guard store.revision == revision else { return }
        navigate(route)
        let clock = ContinuousClock()
        let deadline = clock.now + .seconds(20)
        let conversation = store.conversation
        while store.revision == revision && clock.now < deadline && !Task.isCancelled {
            if ready(conversation) { await conversation.jump(id); return }
            do { try await Task.sleep(for: .milliseconds(50)) }
            catch { return }
        }
        if store.revision == revision && !Task.isCancelled {
            store.toast = store.t("This message is no longer available in this chat.")
        }
    }
}

/// 5.1: the page a viewer opened from a chat shows, so it grows out of that picture's tile and goes back into the
/// tile of the page it closes on (iOS 18 and later, as Telegram's). The chat keeps one and hands it down with
/// `tgViewerZoom`; the tiles (TGMediaPreview) are the sources, the viewer's cover the destination.
@available(iOS 17.0, *)
@MainActor @Observable
final class TGViewerFocus {
    var current: Int64?
    init() {}
}

/// A chat's zoom into its viewer: where its tiles are found, and the page shown.
@available(iOS 17.0, *)
struct TGViewerZoom {
    let space: Namespace.ID
    let focus: TGViewerFocus
}

@available(iOS 17.0, *)
extension EnvironmentValues {
    @Entry var tgViewerZoom: TGViewerZoom? = nil
}

@available(iOS 17.0, *)
extension View {
    /// On the viewer inside its cover: it zooms out of and back into the page's tile.
    @ViewBuilder
    func tgViewerZoomTarget(_ zoom: TGViewerZoom?) -> some View {
        if #available(iOS 18.0, *), let zoom, let id = zoom.focus.current {
            navigationTransition(.zoom(sourceID: id, in: zoom.space))
        } else {
            self
        }
    }

    /// On a picture in a chat: the tile a viewer zooms out of and back into.
    @ViewBuilder
    func tgViewerZoomSource(_ id: Int64, _ zoom: TGViewerZoom?) -> some View {
        if #available(iOS 18.0, *), let zoom { matchedTransitionSource(id: id, in: zoom.space) } else { self }
    }
}

/// Shows a viewer over everything without the system's slide: the viewer fades in by itself.
/// 5.1: with `zoom` (from iOS 18), it grows out of the tapped picture and goes back into the one shown when it
/// closes, as Telegram's, instead.
@available(iOS 17.0, *)
@MainActor func tgPresentViewer(_ binding: Binding<TGViewerRequest?>, _ request: TGViewerRequest?, zoom: TGViewerFocus? = nil) {
    if #available(iOS 18.0, *), let zoom {
        if let request { zoom.current = request.selected.id }
        binding.wrappedValue = request
        return
    }
    var transaction = Transaction()
    transaction.disablesAnimations = true
    withTransaction(transaction) { binding.wrappedValue = request }
}

@available(iOS 17.0, *)
struct TGViewer: View {
    @ObservedObject var store: TGStore
    @ObservedObject var downloads: TGDownloads
    /// 5.0.1: its status line shows the app's notices.
    @ObservedObject private var notices: TGStoreStatus
    let request: TGViewerRequest
    var modern = false
    let close: () -> Void
    let jumpInChat: ((Int64) async -> Void)?
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @Environment(\.tgViewerZoom) private var zoom
    @Environment(\.layoutDirection) private var direction
    @State private var entries: [TGMessage] = []
    @State private var positions: [Int64: Int] = [:]
    @State private var current: Int64 = 0
    @State private var chrome = true
    /// 4.0.2: the photo open in the editor, to send again edited.
    @State private var editing: TGMessage?
    /// 4.0.2: one's own photo asks first whether the edit replaces it in its message or goes as a new one.
    @State private var asking: TGMessage?
    @State private var replacing = false
    @State private var zoomed = false
    @State private var drag: CGFloat = 0
    @State private var shown = false
    @State private var loading = false
    @State private var exhausted = false
    @State private var saving = false
    @State private var leaving = false
    @State private var openedRevision: Int?
    @State private var resolving: Task<Void, Never>?
    @State private var jumpNotice: String?
    /// One video stream for this viewer (the core keeps reading ahead for it).
    @State private var stream = UUID().uuidString
    /// 5.1: the height of the footer, so a video's own controls sit just above it.
    @State private var footerHeight: CGFloat = 0

    init(store: TGStore, request: TGViewerRequest, modern: Bool = false,
         jumpInChat: ((Int64) async -> Void)? = nil, close: @escaping () -> Void) {
        self.store = store
        downloads = store.downloads
        notices = store.status
        self.request = request
        self.modern = modern
        self.jumpInChat = jumpInChat
        self.close = close
        // 5.1: the pages and the one shown are there from the first frame. They were filled in onAppear, after a
        // first empty pass, and the pages could show their first (oldest) one for a moment.
        let (pages, known) = Self.gather(request, into: [], positions: [:])
        _entries = State(initialValue: pages)
        _positions = State(initialValue: known)
        _current = State(initialValue: request.selected.id)
    }

    private var index: Int? { positions[current] }
    private var item: TGMessage? { index.map { entries[$0] } }
    /// How far the drag down has gone, 0…1: the black fades and the picture shrinks a little.
    private var fall: CGFloat { min(1, abs(drag) / 400) }

    /// 5.1: the system zooms this viewer in and out of the chat's tile: it neither fades in nor out by itself.
    private var zooming: Bool {
        if #available(iOS 18.0, *) { return zoom?.focus.current != nil }
        return false
    }

    var body: some View {
        ZStack {
            Color.black.opacity(shown ? 1 - fall : 0).ignoresSafeArea()
            pages
                .offset(y: drag)
                .scaleEffect(1 - fall * 0.15)
                .opacity(shown ? 1 : 0)
            // 5.0.1: the controls fade when a drag to close starts, instead of vanishing at once.
            // 5.1: only the controls: on the whole viewer it also animated the pages' first step of the drag (they lagged
            // behind the finger) and replaced the spring that brings them back.
            ZStack {
                if chrome && drag == 0 { overlays.transition(.opacity) }
            }
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.15), value: drag == 0)
        }
        // 5.1: with a keyboard (iPad, Mac), Esc closes and the arrows turn the pages; VoiceOver's two-finger scrub
        // closes too. Only the drag or the «×» did.
        .background { keys }
        .accessibilityAction(.escape) { leave() }
        .statusBarHidden(!chrome)
        .preferredColorScheme(.dark)
        .presentationBackground(.clear)
        .onAppear {
            guard openedRevision == nil else { return }
            openedRevision = store.revision
            if zooming { shown = true; return }
            withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { shown = true }
        }
        // 5.1: the drag down is the viewer's own way to close; the system's would pull the zoom at the same time.
        .interactiveDismissDisabled(zooming)
        .onChange(of: current) { _, now in
            // The tile it goes back into is the page's (another photo of the album, an older one).
            if zooming, zoom?.focus.current != now { zoom?.focus.current = now }
            resolving?.cancel()
            resolving = nil
            jumpNotice = nil
            zoomed = false
            prefetch()
        }
        // 5.0.1: the photos on either side are fetched while this one shows, so a swipe lands on a finished picture.
        .task(id: current) {
            guard let index else { return }
            try? await Task.sleep(for: .milliseconds(350))
            for step in [1, -1] where entries.indices.contains(index + step) {
                let item = entries[index + step]
                guard !Task.isCancelled, item.kind != "video", item.kind != "gif" else { continue }
                let full = media(item, thumb: false)
                // 5.1: at the screen's size: three 4096-pixel decodes (about 150 MB) filled the whole cache.
                _ = await TGLargePictures.load(TGViewerPhoto.screenKey(full), full, side: TGViewerPhoto.screenSide)
            }
        }
        .onChange(of: store.revision) { _, revision in
            if let openedRevision, revision != openedRevision { leave() }
        }
        .onDisappear { resolving?.cancel() }
    }

    /// Invisible buttons that only hold the keyboard's shortcuts.
    private var keys: some View {
        ZStack {
            Button("") { leave() }.keyboardShortcut(.escape, modifiers: [])
            Button("") { turn(direction == .rightToLeft ? -1 : 1) }.keyboardShortcut(.rightArrow, modifiers: [])
            Button("") { turn(direction == .rightToLeft ? 1 : -1) }.keyboardShortcut(.leftArrow, modifiers: [])
        }
        .opacity(0)
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }

    private func turn(_ step: Int) {
        guard let index, entries.indices.contains(index + step), !leaving else { return }
        withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { current = entries[index + step].id }
    }

    // MARK: pages

    private var pages: some View {
        TabView(selection: $current) {
            ForEach(entries) { item in
                page(item).tag(item.id)
            }
        }
        .tabViewStyle(.page(indexDisplayMode: .never))
        // 5.1: a drag down to close no longer pages sideways as well when the finger drifts.
        .scrollDisabled(drag != 0)
        .ignoresSafeArea()
        .simultaneousGesture(dismissal, including: zoomed ? .subviews : .all)
    }

    @ViewBuilder
    private func page(_ item: TGMessage) -> some View {
        let thumb = media(item, thumb: true)
        if item.kind == "video" || item.kind == "gif" {
            TGViewerVideo(store: store, url: media(item, thumb: false), poster: store.inlineMedia ? thumb : nil,
                          active: item.id == current, loop: item.kind == "gif", modern: modern,
                          chrome: chrome && drag == 0, inset: footerHeight,
                          external: item.protected ? nil : { Task { await downloads.start(peer: request.peer, message: item, panel: false) } },
                          toggle: toggleChrome, label: pageLabel(item))
        } else {
            TGViewerPhoto(store: store, thumb: thumb, full: media(item, thumb: false), zoomed: item.id == current ? $zoomed : .constant(false),
                          modern: modern, toggle: toggleChrome, label: pageLabel(item))
        }
    }

    /// 5.1: what VoiceOver reads for a page: what it is and its caption (every page was just «Foto»).
    private func pageLabel(_ item: TGMessage) -> String {
        let kind = item.kind == "gif" ? "GIF" : store.t(item.kind == "video" ? "Vídeo" : "Foto")
        return item.body.isEmpty ? kind : kind + ", " + item.body
    }

    /// /media for a page: the display copy (or the original with «media originals»), a video as a stream.
    private func media(_ item: TGMessage, thumb: Bool) -> URL {
        // 5.1: the very preview the chat showed (same address, so the same memory): the page opens on it at once
        // instead of on black with a spinner.
        if thumb { return TGMediaPreview.thumbnail(store, peer: request.peer, message: item) }
        var query = ["peer": String(request.peer), "id": String(item.id), "thumb": thumb ? "1" : "0"]
        // 4.0.2: a photo replaced in its message is another picture, not the one shown under the old address.
        if let edited = item.editedAt { query["v"] = String(Int64(edited)) }
        if !thumb {
            if store.settings["advanced_features"]?["media_originals"]?.bool != true { query["quality"] = "display" }
            if item.kind == "video" || item.kind == "gif" { query["stream"] = stream }
        }
        return store.mediaClient.resource("/media", query)
    }

    private func toggleChrome() {
        withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { chrome.toggle() }
    }

    /// Drag down (or up) to close: past a third of the way, or flicked, it goes; otherwise it springs back.
    private var dismissal: some Gesture {
        // In the screen's space: the pages move with the finger, so their own space would halve it.
        DragGesture(minimumDistance: theme.presentation.gestures.drag(14), coordinateSpace: .global)
            .onChanged { value in
                guard abs(value.translation.height) > abs(value.translation.width) || drag != 0 else { return }
                drag = value.translation.height
            }
            .onEnded { value in
                guard drag != 0 else { return }
                if abs(drag) > theme.presentation.gestures.swipe(140) || abs(value.predictedEndTranslation.height) > theme.presentation.gestures.swipe(420) {
                    leave()
                } else {
                    withAnimation(theme.reduceMotion ? nil : theme.spring) { drag = 0 }
                }
            }
    }

    private func leave(then: (() async -> Void)? = nil) {
        guard !leaving else { return }
        leaving = true
        resolving?.cancel()
        resolving = nil
        if zooming {
            // The zoom takes the page back into its tile from where the finger left it.
            Task {
                close()
                await then?()
            }
            return
        }
        withAnimation(theme.reduceMotion ? nil : .easeIn(duration: 0.18)) {
            shown = false
            if drag != 0 { drag = drag > 0 ? 600 : -600 }
        }
        Task {
            if !theme.reduceMotion { try? await Task.sleep(nanoseconds: 180_000_000) }
            close()
            await then?()
        }
    }

    private func reveal() {
        guard !leaving, resolving == nil, let item, let account = store.account,
              let revision = openedRevision, revision == store.revision else { return }
        if let jumpInChat {
            leave {
                guard store.revision == revision else { return }
                await jumpInChat(item.id)
            }
            return
        }
        jumpNotice = nil
        resolving = Task {
            defer {
                if !Task.isCancelled && current == item.id && store.revision == revision { resolving = nil }
            }
            do {
                let target = try await TGGalleryTarget.resolve(request, item: item, store: store, account: account)
                guard !Task.isCancelled, current == item.id, store.revision == revision else { return }
                leave { await target.reveal(using: store, revision: revision, navigate: navigate) }
            } catch {
                guard !(error is CancellationError), !Task.isCancelled, current == item.id, store.revision == revision else { return }
                jumpNotice = store.failureText(error, or: "Media unavailable.") ?? jumpNotice
            }
        }
    }

    // MARK: entries

    /// Everything the source knows, oldest first; what is already here stays.
    private func collect() {
        (entries, positions) = Self.gather(request, into: entries, positions: positions)
    }

    private static func gather(_ request: TGViewerRequest, into entries: [TGMessage],
                               positions: [Int64: Int]) -> ([TGMessage], [Int64: Int]) {
        let source = request.items()
        var known = positions
        var pages = entries
        func include(_ item: TGMessage) {
            if let index = known[item.id] { pages[index] = item }
            else { known[item.id] = pages.count; pages.append(item) }
        }
        for item in source where item.viewable { include(item) }
        if known[request.selected.id] == nil { include(request.selected) }
        pages.sort { $0.id < $1.id }
        // The toolbar and every thumbnail need a position on each redraw. Index once per page load.
        for index in pages.indices { known[pages[index].id] = index }
        return (pages, known)
    }

    /// At the oldest one, the page before it.
    private func prefetch() {
        guard let more = request.more, !loading, !exhausted, index == 0 else { return }
        loading = true
        Task {
            let found = await more()
            // 5.1: the older pages go in front with the page shown kept, in one update without animation, so the
            // pages and the strip do not slide to another picture.
            let shown = current
            var transaction = Transaction()
            transaction.disablesAnimations = true
            withTransaction(transaction) {
                collect()
                current = shown
            }
            loading = false
            if !found { exhausted = true }
        }
    }

    private func go(_ step: Int) {
        guard let index else { return }
        let target = index + step
        if entries.indices.contains(target) {
            withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.25)) { current = entries[target].id }
        } else if step < 0 {
            prefetch()
        }
    }

    // MARK: bars

    private var overlays: some View {
        VStack(spacing: 0) {
            bar
            Spacer(minLength: 0)
            footer
        }
    }

    private var bar: some View {
        let sub = [item?.time ?? "", entries.count > 1 ? "\((index ?? 0) + 1) / \(entries.count)" : ""]
            .filter { !$0.isEmpty }.joined(separator: " · ")
        let canExport = item.map { !$0.protected && store.chats.chat(request.peer)?.protected != true } ?? false
        // 5.1: no larger than the largest standard text size, as the app's bars (with the accessibility sizes it ran
        // off the screen); the theme is read inside, where the size is already limited.
        return TGStandardSize { theme in
            HStack(spacing: modern ? 14 : 6) {
                control(modern ? "xmark" : "×", store.t("Close"), look: theme) { leave() }
                VStack(alignment: .leading, spacing: 1) {
                    Text(item.map { $0.sender.isEmpty ? request.title : $0.sender } ?? request.title)
                        .font(modern ? theme.font(.headline) : theme.ems(1, bold: true)).lineLimit(1)
                    if !sub.isEmpty {
                        Text(sub).font(modern ? theme.font(.caption) : theme.ems(0.8)).opacity(0.75).lineLimit(1).monospacedDigit()
                    }
                }
                .foregroundStyle(.white)
                .frame(maxWidth: .infinity, alignment: .leading)
                .accessibilityElement(children: .combine)
                if entries.count > 1 || (request.more != nil && !exhausted) {
                    control(modern ? "chevron.left" : "‹", store.t("Previous page"), look: theme) { go(-1) }
                        .disabled((index ?? 0) == 0 && (request.more == nil || exhausted))
                    control(modern ? "chevron.right" : "›", store.t("Next page"), look: theme) { go(1) }
                        .disabled((index ?? 0) >= entries.count - 1)
                }
                if canExport, let item, item.isGIF, store.chats.chat(request.peer)?.kind != "secret" {
                    TGCloudLink(store: store, entry: .gif, peer: request.peer, compact: true,
                                arguments: ["message_id": .number(Double(item.id))])
                }
                if let item, canEdit(item) {
                    control(modern ? "pencil" : "✎", store.t("Editar"), look: theme) {
                        if canReplace(item) { asking = item } else { replacing = false; editing = item }
                    }
                    // 5.1: the questions hang from their buttons (on iPad they pointed at the middle of the bar).
                    .confirmationDialog(store.t("Editar"), isPresented: Binding(get: { asking != nil }, set: { if !$0 { asking = nil } }),
                                        titleVisibility: .hidden, presenting: asking) { item in
                        Button(store.t("Replace it in the message")) { replacing = true; editing = item }
                        Button(store.t("Send it as a new photo")) { replacing = false; editing = item }
                    }
                }
                if canExport {
                    control(modern ? "square.and.arrow.down" : "↓", store.t("Save"), look: theme) { saving = true }
                        .confirmationDialog(store.t("Save"), isPresented: $saving) {
                            Button(store.t("Guardar en archivos")) { export("save") }
                            Button(store.t("Guardar en galería")) { export("save_gallery") }
                        }
                    control(modern ? "square.and.arrow.up" : "↗", store.t("Share"), look: theme) { export("share") }
                }
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
            .background(LinearGradient(colors: [.black.opacity(0.7), .black.opacity(0)], startPoint: .top, endPoint: .bottom)
                .ignoresSafeArea(edges: .top))
        }
        .fullScreenCover(item: $editing) { editor($0) }
    }

    /// 4.0.2: a photo of the chat that is open, which may be saved, can be edited and sent again (as Telegram).
    private func canEdit(_ item: TGMessage) -> Bool {
        item.kind == "image" && !item.protected && store.conversation.peer == request.peer
            && store.conversation.attachmentRoom > 0 && !store.locked
    }

    /// One's own photo, outside a secret chat, can also take the edit in its own message (Telegram).
    private func canReplace(_ item: TGMessage) -> Bool {
        item.editable && item.editMedia != nil && store.chats.chat(request.peer)?.kind != "secret"
    }

    /// The edited photo waits over the chat's composer, for a caption and «Send», or replaces the photo in its
    /// own message; the viewer steps aside.
    private func editor(_ item: TGMessage) -> some View {
        var query = ["peer": String(request.peer), "id": String(item.id), "thumb": "0"]
        if let edited = item.editedAt { query["v"] = String(Int64(edited)) }
        let original = store.mediaClient.resource("/media", query)
        let replace = replacing
        return TGPhotoEditor(store: store, source: original) { file in
            guard store.conversation.peer == request.peer, !store.locked else { return false }
            if replace {
                guard await store.conversation.replaceMedia(item, file: file) else { return false }
                leave()
                return true
            }
            guard await store.conversation.attach(file, name: "photo.png") else { return false }
            leave()
            return true
        }
        .environment(\.tgTheme, theme)
    }

    /// A bar button: an icon in a dark circle (Moderno) or «[×]» in white (Clásico).
    private func control(_ symbol: String, _ label: String, look: TGTheme? = nil, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Group {
                if modern {
                    Image(systemName: symbol).font(.system(size: 17, weight: .semibold))
                        .frame(width: 38, height: 38).background(.black.opacity(0.35), in: Circle())
                } else {
                    Text("[" + symbol + "]").font((look ?? theme).ems(1.05, bold: true)).frame(minWidth: 40, minHeight: 40)
                }
            }
            .foregroundStyle(.white)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }

    private var footer: some View {
        VStack(spacing: 8) {
            if let line = jumpNotice ?? status {
                Text(line).font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(.white)
                    .padding(.horizontal, 12).padding(.vertical, 6)
                    .background(.black.opacity(0.55), in: Capsule())
                    .transition(.opacity)
            }
            if let caption = item?.caption, !caption.isEmpty {
                Text(caption).font(modern ? theme.font(.body) : theme.ems(1)).foregroundStyle(.white)
                    .lineLimit(6).frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 14)
            }
            if let item {
                HStack(spacing: 10) {
                    // 4.3: answers this very picture, also when it is one photo of an album.
                    if let reply = request.reply, !item.service {
                        Button {
                            reply(item)
                            leave()
                        } label: {
                            Text(store.t("Responder"))
                                .font(modern ? theme.font(.footnote, bold: true) : theme.ems(0.9, bold: true))
                                .padding(.horizontal, 12).frame(minHeight: 44)
                                .background(.black.opacity(0.55), in: Capsule())
                        }
                        .buttonStyle(.plain)
                        .disabled(leaving)
                    }
                    Button(action: reveal) {
                        Text(resolving == nil ? store.t("Go to message") : store.t("Cargando..."))
                            .font(modern ? theme.font(.footnote, bold: true) : theme.ems(0.9, bold: true))
                            .padding(.horizontal, 12).frame(minHeight: 44)
                            .background(.black.opacity(0.55), in: Capsule())
                    }
                    .buttonStyle(.plain)
                    .disabled(resolving != nil || leaving)
                }
                .foregroundStyle(.white)
            }
            if store.inlineMedia && entries.count > 1 { strip }
        }
        .padding(.bottom, 10)
        .background(LinearGradient(colors: [.black.opacity(0), .black.opacity(0.7)], startPoint: .top, endPoint: .bottom)
            .ignoresSafeArea(edges: .bottom))
        .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { footerHeight = $0 }
    }

    /// What the save or share of this picture is doing, or the last short message.
    private var status: String? {
        if let item, let job = downloads.item(peer: request.peer, message: item.id),
           job.coming || job.state == "opening" || job.state == "pausing" {
            return store.t(job.stateKey) + (job.coming ? " " + (job.percent.map { "\($0)%" } ?? job.amount) : "")
        }
        return notices.toast
    }

    /// The thumbnails (`.gallery-strip`); the current one framed and centred.
    /// 5.1: all of them in the lazy row. A window of 31 around the current one moved with every page past the
    /// 15th, so the strip jumped under the finger.
    private var strip: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                LazyHStack(spacing: 4) {
                    ForEach(entries) { entry in
                        Button { current = entry.id } label: {
                            // 5.0.1: the shared thumbnail memory (31 uncached AsyncImage before).
                            TGCachedImage(url: media(entry, thumb: true), side: 44) { Color.white.opacity(0.12) }
                            .frame(width: 44, height: 44)
                            .clipShape(RoundedRectangle(cornerRadius: modern ? 6 : 0))
                            .overlay {
                                RoundedRectangle(cornerRadius: modern ? 6 : 0)
                                    .stroke(entry.id == current ? Color.white : .clear, lineWidth: 2)
                            }
                            .opacity(entry.id == current ? 1 : 0.6)
                        }
                        .buttonStyle(.plain)
                        .id(entry.id)
                        .accessibilityLabel((entry.kind == "gif" ? "GIF" : store.t(entry.kind == "video" ? "Vídeo" : "Foto"))
                                            + " \((positions[entry.id] ?? 0) + 1)")
                        .accessibilityAddTraits(entry.id == current ? .isSelected : [])
                    }
                }
                .padding(.horizontal, 12)
            }
            .frame(height: 48)
            .onAppear { proxy.scrollTo(current, anchor: .center) }
            .onChange(of: current) { _, id in
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { proxy.scrollTo(id, anchor: .center) }
            }
            // Older pages put in front: the current one stays where it was.
            .onChange(of: entries.count) { proxy.scrollTo(current, anchor: .center) }
        }
    }

    /// Save (to Files or the gallery) or share: the core fetches the file once, then hands it to the system.
    private func export(_ action: String) {
        guard let item else { return }
        TGHaptics.tap()
        Task { await downloads.start(peer: request.peer, message: item, action: action, panel: false) }
    }
}

// MARK: a photo

/// A picture that zooms: pinch, or a double tap where the finger is; dragged around while zoomed.
/// The thumbnail stays under it until the full picture arrives.
@available(iOS 17.0, *)
struct TGViewerPhoto: View {
    @ObservedObject var store: TGStore
    let thumb: URL
    let full: URL
    @Binding var zoomed: Bool
    let modern: Bool
    let toggle: () -> Void
    var label: String?
    @Environment(\.tgTheme) private var theme
    @State private var scale: CGFloat = 1
    /// 5.1: the full-resolution decode, only once the photo is zoomed in.
    @State private var detail: (url: URL, image: UIImage)?
    @State private var base: CGFloat = 1
    @State private var offset: CGSize = .zero
    @State private var start: CGSize = .zero
    @State private var attempt = 0
    @State private var failed = false
    @State private var loaded: (url: URL, image: UIImage)?

    /// 5.0.1: the picture from memory (seen before, or fetched ahead as a neighbour), or decoded off the main thread.
    static func key(_ full: URL) -> String { TGPictureCache.key(full, side: 0) as String }

    /// 5.1: a page is first decoded at the screen's size (sharp at fit), and at 4096 pixels only when zoomed past 1.8×.
    static func screenKey(_ full: URL) -> String { key(full) + "|screen" }

    @MainActor static var screenSide: Int {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        guard let screen = (scenes.first { $0.activationState == .foregroundActive } ?? scenes.first)?.screen else { return 2560 }
        return min(4096, Int((max(screen.bounds.width, screen.bounds.height) * screen.scale).rounded(.up)))
    }

    var body: some View {
        GeometryReader { box in
            ZStack {
                if let shown = (detail?.url == full ? detail?.image : nil) ?? TGLargePictures.cached(Self.key(full))
                    ?? (loaded?.url == full ? loaded?.image : TGLargePictures.cached(Self.screenKey(full))) {
                    Image(uiImage: shown).resizable().scaledToFit().transition(.opacity)
                } else {
                    if store.inlineMedia {
                        // 5.0: the thumbnail the grid or the chat just showed, from memory at once.
                        TGViewerPoster(url: thumb)
                    }
                    if !failed { ProgressView().tint(.white) }
                }
                if failed {
                    VStack(spacing: 10) {
                        Text(store.t("Media unavailable.")).foregroundStyle(.white)
                        Button(store.t("Reintentar")) {
                            failed = false
                            attempt += 1
                        }
                        .buttonStyle(.bordered).tint(.white)
                    }
                    .font(modern ? theme.font(.body) : theme.ems(1))
                }
            }
            .frame(width: box.size.width, height: box.size.height)
            .scaleEffect(scale)
            .offset(offset)
            .contentShape(Rectangle())
            .gesture(magnify(box.size))
            .highPriorityGesture(pan(box.size), including: scale > 1 ? .all : .subviews)
            .tgViewerTaps(theme.presentation.gestures, single: toggle) { point in zoom(at: point, in: box.size) }
        }
        // 5.1: a page that stops being the one shown goes back to fit. It kept its zoom while the viewer believed it
        // was not zoomed, so coming back to it a drag both moved the picture and pulled the viewer down to close.
        .onChange(of: zoomed) { _, now in if !now && scale > 1 { reset() } }
        .task(id: "\(attempt)|\(full.absoluteString)") {
            let key = Self.screenKey(full)
            guard loaded?.url != full else { return }
            // 5.1: kept from memory too. It returned without keeping it, so once the memory let it go the page fell
            // back to the thumbnail with a spinner that never stopped.
            if let known = TGLargePictures.cached(key) {
                loaded = (full, known)
                return
            }
            guard let image = await TGLargePictures.load(key, full, side: Self.screenSide), !Task.isCancelled else {
                if !Task.isCancelled { failed = true }
                return
            }
            withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.15)) { loaded = (full, image) }
        }
        .task(id: scale > 1.8 ? full : nil) {
            guard scale > 1.8, detail?.url != full, loaded?.url == full, Self.screenSide < 4096,
                  let image = await TGLargePictures.load(Self.key(full), full, side: 4096), !Task.isCancelled else { return }
            detail = (full, image)
        }
        .accessibilityElement()
        .accessibilityLabel(label ?? store.t("Foto"))
        .accessibilityAddTraits(.isImage)
        // 5.1: VoiceOver can zoom in and out too.
        .accessibilityZoomAction { action in
            withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) {
                if action.direction == .zoomIn { scale = min(5, scale * 2); base = scale; zoomed = true }
                else { scale = max(1, scale / 2); base = scale; if scale == 1 { offset = .zero; start = .zero; zoomed = false } }
            }
        }
    }

    /// 5.1: anchored where the fingers are (it grew from the middle, so the point pinched slid away).
    private func magnify(_ size: CGSize) -> some Gesture {
        MagnifyGesture()
            .onChanged { value in
                let next = min(5, max(1, base * value.magnification))
                // The pinched point, in the picture's own space, stays under the fingers: shift = (point − centre) × (base − next).
                let point = CGPoint(x: value.startAnchor.x * size.width - size.width / 2,
                                    y: value.startAnchor.y * size.height - size.height / 2)
                scale = next
                offset = clamp(CGSize(width: start.width + point.x * (base - next), height: start.height + point.y * (base - next)), size)
                zoomed = scale > 1
            }
            .onEnded { _ in
                if scale < 1.05 {
                    withAnimation(theme.reduceMotion ? nil : theme.spring) { reset() }
                } else {
                    base = scale
                    start = offset
                }
            }
    }

    /// 5.1: in the screen's space, 1:1 with the finger (the picture's own space moved and scaled with it, so it
    /// followed at a fraction of the finger's speed); let go, it glides on with the flick's speed.
    private func pan(_ size: CGSize) -> some Gesture {
        DragGesture(coordinateSpace: .global)
            .onChanged { value in
                offset = clamp(CGSize(width: start.width + value.translation.width, height: start.height + value.translation.height), size)
            }
            .onEnded { value in
                let glide = clamp(CGSize(width: start.width + value.predictedEndTranslation.width,
                                         height: start.height + value.predictedEndTranslation.height), size)
                withAnimation(theme.reduceMotion ? nil : .spring(response: 0.45, dampingFraction: 1)) { offset = glide }
                start = glide
            }
    }

    /// Twice as close (2.5×) with the tapped point under the finger, or back to fit.
    private func zoom(at point: CGPoint, in size: CGSize) {
        withAnimation(theme.reduceMotion ? nil : .spring(response: 0.3, dampingFraction: 1)) {
            if scale > 1 {
                reset()
            } else {
                scale = 2.5
                base = 2.5
                offset = clamp(CGSize(width: (size.width / 2 - point.x) * 1.5, height: (size.height / 2 - point.y) * 1.5), size)
                start = offset
                zoomed = true
            }
        }
    }

    private func reset() {
        scale = 1
        base = 1
        offset = .zero
        start = .zero
        zoomed = false
    }

    private func clamp(_ value: CGSize, _ size: CGSize) -> CGSize {
        let x = size.width * (scale - 1) / 2, y = size.height * (scale - 1) / 2
        return CGSize(width: min(x, max(-x, value.width)), height: min(y, max(-y, value.height)))
    }
}

// MARK: a video

/// 5.1: a page's preview from the chat's memory of previews, drawn in the first frame; read from the local server
/// otherwise (a picture opened from shared media the chat never showed).
@available(iOS 17.0, *)
struct TGViewerPoster: View {
    let url: URL

    var body: some View {
        if let image = TGMediaPreview.remembered(url) {
            Image(uiImage: image).resizable().scaledToFit()
        } else {
            TGCachedImage(url: url, side: 160, fit: true) { Color.clear }
        }
    }
}

/// A video that plays while it is the page shown; a GIF loops without sound. When it cannot play:
/// «Media unavailable.», retry, and open it in the system's player.
/// 5.1: its own controls (play and pause, the position and a scrubber) come and go with the viewer's bars, on the
/// same tap. With the system's player a tap toggled both, out of step, and its controls sat under the viewer's.
@available(iOS 17.0, *)
struct TGViewerVideo: View {
    @ObservedObject var store: TGStore
    let url: URL
    let poster: URL?
    let active: Bool
    let loop: Bool
    let modern: Bool
    /// The viewer's bars are shown: the scrubber shows with them.
    let chrome: Bool
    /// The room the viewer's footer takes at the bottom.
    let inset: CGFloat
    let external: (() -> Void)?
    let toggle: () -> Void
    var label: String?
    @Environment(\.tgTheme) private var theme
    @Environment(\.scenePhase) private var scenePhase
    @State private var resumeWhenActive = false
    @State private var player: AVPlayer?
    @State private var broken = false
    /// 5.1: the video has really started (its first frames are on screen).
    @State private var playing = false
    /// The player is running (not paused, not at its end).
    @State private var running = false
    @State private var elapsed: Double = 0
    @State private var length: Double = 0
    /// Where the scrubber is while a finger holds it.
    @State private var scrub: Double?
    @State private var runningBeforeScrub = false
    /// This page holds the app's sound (an audible video, not a GIF).
    @State private var claimed = false

    var body: some View {
        ZStack {
            Color.clear
            if let player, let item = player.currentItem, !broken {
                TGNoteSurface(player: player, gravity: .resizeAspect)
                    .allowsHitTesting(false)
                    .onReceive(player.publisher(for: \.timeControlStatus).receive(on: RunLoop.main)) { status in
                        guard self.player === player else { return }
                        if status == .playing { playing = true }
                        running = status != .paused
                    }
                    .onReceive(item.publisher(for: \.status).removeDuplicates().receive(on: RunLoop.main)) { status in
                        guard status == .failed, self.player?.currentItem === item else { return }
                        stop(); broken = true
                    }
                    .onReceive(NotificationCenter.default.publisher(for: .AVPlayerItemFailedToPlayToEndTime, object: item)
                        .receive(on: RunLoop.main)) { _ in
                        guard self.player?.currentItem === item else { return }
                        stop(); broken = true
                    }
                    .onReceive(NotificationCenter.default.publisher(for: .AVPlayerItemDidPlayToEndTime, object: item)
                        .receive(on: RunLoop.main)) { _ in
                        guard self.player?.currentItem === item else { return }
                        if active, loop, scenePhase == .active {
                            player.seek(to: .zero)
                            player.play()
                        } else {
                            elapsed = length
                        }
                    }
            }
            // 5.1: the poster (from the memory of thumbnails, as the photo pages) stays over the player until the video
            // really plays. Creating the player took it away at once, and the page was black until the stream buffered.
            if let poster, !playing || broken {
                TGViewerPoster(url: poster)
                    .allowsHitTesting(false)
                    .accessibilityHidden(true)
            }
            if !playing && !broken && active {
                ProgressView().tint(.white).allowsHitTesting(false)
            }
        }
        .ignoresSafeArea()
        .overlay {
            if broken {
                VStack(spacing: 10) {
                    Text(store.t("Media unavailable.")).foregroundStyle(.white)
                    HStack {
                        Button(store.t("Reintentar")) { stop(); begin() }
                        if let external { Button(store.t("Open in system player"), action: external) }
                    }
                    .buttonStyle(.bordered).tint(.white)
                }
                .font(modern ? theme.font(.body) : theme.ems(1))
                .padding()
                .background(.black.opacity(0.5), in: RoundedRectangle(cornerRadius: 12))
            } else if !loop, player != nil, playing {
                controls
            }
        }
        .contentShape(Rectangle())
        .onTapGesture(perform: toggle)
        .onChange(of: active, initial: true) { _, now in now ? begin() : stop() }
        // 5.1: back on screen while still the page shown (a cover over it closed): it plays again.
        .onAppear { if active { begin() } }
        .onDisappear { stop() }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active, active, resumeWhenActive {
                resumeWhenActive = false
                player?.play()
            } else if phase != .active, let player, player.rate > 0 {
                resumeWhenActive = true
                player.pause()
            }
        }
        .task(id: player.map(ObjectIdentifier.init)) { await follow() }
        .accessibilityLabel(label ?? store.t("Vídeo"))
    }

    // MARK: controls

    private var controls: some View {
        VStack(spacing: 0) {
            Spacer(minLength: 0)
            if chrome || !running {
                Button(action: playOrPause) {
                    Image(systemName: running ? "pause.fill" : "play.fill")
                        .font(.system(size: 26, weight: .semibold)).foregroundStyle(.white)
                        .frame(width: 64, height: 64)
                        .background(.black.opacity(0.45), in: Circle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t(running ? "Pause" : "Play"))
                .transition(.opacity)
            }
            Spacer(minLength: 0)
            if chrome, length > 0 {
                HStack(spacing: 10) {
                    Text(TGMediaPreview.clock(Int((scrub ?? elapsed).rounded(.down))))
                    Slider(value: Binding(get: { min(length, scrub ?? elapsed) }, set: { value in
                        scrub = value
                        player?.seek(to: CMTime(seconds: value, preferredTimescale: 600),
                                     toleranceBefore: CMTime(value: 1, timescale: 10), toleranceAfter: CMTime(value: 1, timescale: 10))
                    }), in: 0...max(length, 0.1)) { editing in
                        guard let player else { return }
                        if editing {
                            runningBeforeScrub = running
                            player.pause()
                        } else {
                            let target = scrub ?? elapsed
                            elapsed = target
                            player.seek(to: CMTime(seconds: target, preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: .zero)
                            scrub = nil
                            if runningBeforeScrub { player.play() }
                        }
                    }
                    .tint(.white)
                    .accessibilityLabel(store.t("Vídeo"))
                    .accessibilityValue(TGMediaPreview.clock(Int(elapsed)) + " / " + TGMediaPreview.clock(Int(length)))
                    Text("-" + TGMediaPreview.clock(Int((length - (scrub ?? elapsed)).rounded(.up))))
                }
                .font((modern ? Font.caption : theme.ems(0.8)).monospacedDigit())
                .foregroundStyle(.white)
                .padding(.horizontal, 16)
                .padding(.bottom, inset + 6)
                .transition(.opacity)
            }
        }
        .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.2), value: chrome)
    }

    private func playOrPause() {
        guard let player else { return }
        if running {
            player.pause()
        } else {
            if length > 0 && elapsed >= length - 0.05 { player.seek(to: .zero); elapsed = 0 }
            player.play()
        }
    }

    /// The position, four times a second while the page has a player (only written when it changes).
    private func follow() async {
        while !Task.isCancelled, let player {
            if let item = player.currentItem {
                let total = item.duration.seconds
                if total.isFinite, total > 0, total != length { length = total }
                let now = player.currentTime().seconds
                if scrub == nil, now.isFinite, abs(now - elapsed) > 0.2 { elapsed = max(0, now) }
            }
            do { try await Task.sleep(for: .milliseconds(running ? 250 : 600)) } catch { return }
        }
    }

    private func begin() {
        guard active, player == nil else { return }
        broken = false
        // 5.1: a GIF is a silent loop and mixes with the user's music; a video takes the sound while it is shown.
        if loop {
            TGAudioRoute.silent()
        } else if !claimed {
            TGAudioRoute.claim(.moviePlayback)
            claimed = true
        }
        let player = AVPlayer(url: url)
        player.isMuted = loop  // GIFs are silent loops
        self.player = player
        resumeWhenActive = scenePhase != .active
        if !resumeWhenActive { player.play() }
    }

    private func stop() {
        player?.pause()
        player?.replaceCurrentItem(with: nil)
        player = nil
        playing = false
        running = false
        elapsed = 0
        length = 0
        scrub = nil
        resumeWhenActive = false
        if claimed {
            claimed = false
            TGAudioRoute.release()
        }
    }
}
