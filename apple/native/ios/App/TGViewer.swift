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

/// Shows a viewer over everything without the system's slide: the viewer fades in by itself.
@available(iOS 17.0, *)
@MainActor func tgPresentViewer(_ binding: Binding<TGViewerRequest?>, _ request: TGViewerRequest?) {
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

    init(store: TGStore, request: TGViewerRequest, modern: Bool = false,
         jumpInChat: ((Int64) async -> Void)? = nil, close: @escaping () -> Void) {
        self.store = store
        downloads = store.downloads
        notices = store.status
        self.request = request
        self.modern = modern
        self.jumpInChat = jumpInChat
        self.close = close
    }

    private var index: Int? { positions[current] }
    private var item: TGMessage? { index.map { entries[$0] } }
    /// How far the drag down has gone, 0…1: the black fades and the picture shrinks a little.
    private var fall: CGFloat { min(1, abs(drag) / 400) }

    var body: some View {
        ZStack {
            Color.black.opacity(shown ? 1 - fall : 0).ignoresSafeArea()
            pages
                .offset(y: drag)
                .scaleEffect(1 - fall * 0.15)
                .opacity(shown ? 1 : 0)
            if chrome && drag == 0 { overlays.transition(.opacity) }
        }
        // 5.0.1: the controls fade when a drag to close starts, instead of vanishing at once.
        .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.15), value: drag == 0)
        .statusBarHidden(!chrome)
        .preferredColorScheme(.dark)
        .presentationBackground(.clear)
        .onAppear {
            guard openedRevision == nil else { return }
            openedRevision = store.revision
            collect()
            current = request.selected.id
            withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { shown = true }
        }
        .onChange(of: current) { _, _ in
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
                _ = await TGLargePictures.load(TGViewerPhoto.key(full), full, side: 4096)
            }
        }
        .onChange(of: store.revision) { _, revision in
            if let openedRevision, revision != openedRevision { leave() }
        }
        .onDisappear { resolving?.cancel() }
    }

    // MARK: pages

    private var pages: some View {
        TabView(selection: $current) {
            ForEach(entries) { item in
                page(item).tag(item.id)
            }
        }
        .tabViewStyle(.page(indexDisplayMode: .never))
        .ignoresSafeArea()
        .simultaneousGesture(dismissal, including: zoomed ? .subviews : .all)
    }

    @ViewBuilder
    private func page(_ item: TGMessage) -> some View {
        let thumb = media(item, thumb: true)
        if item.kind == "video" || item.kind == "gif" {
            TGViewerVideo(store: store, url: media(item, thumb: false), poster: store.inlineMedia ? thumb : nil,
                          active: item.id == current, loop: item.kind == "gif", modern: modern,
                          external: item.protected ? nil : { Task { await downloads.start(peer: request.peer, message: item, panel: false) } },
                          toggle: toggleChrome)
        } else {
            TGViewerPhoto(store: store, thumb: thumb, full: media(item, thumb: false), zoomed: item.id == current ? $zoomed : .constant(false),
                          modern: modern, toggle: toggleChrome)
        }
    }

    /// /media for a page: the display copy (or the original with «media originals»), a video as a stream.
    private func media(_ item: TGMessage, thumb: Bool) -> URL {
        var query = ["peer": String(request.peer), "id": String(item.id), "thumb": thumb ? "1" : "0"]
        // 4.0.2: a photo replaced in its message is another picture, not the one shown under the old address.
        if let edited = item.editedAt { query["v"] = String(Int64(edited)) }
        if !thumb {
            if store.settings["advanced_features"]?["media_originals"]?.bool != true { query["quality"] = "display" }
            if item.kind == "video" || item.kind == "gif" { query["stream"] = stream }
        }
        return store.client.resource("/media", query)
    }

    private func toggleChrome() {
        withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { chrome.toggle() }
    }

    /// Drag down (or up) to close: past a third of the way, or flicked, it goes; otherwise it springs back.
    private var dismissal: some Gesture {
        // In the screen's space: the pages move with the finger, so their own space would halve it.
        DragGesture(minimumDistance: 14, coordinateSpace: .global)
            .onChanged { value in
                guard abs(value.translation.height) > abs(value.translation.width) || drag != 0 else { return }
                drag = value.translation.height
            }
            .onEnded { value in
                guard drag != 0 else { return }
                if abs(drag) > 140 || abs(value.predictedEndTranslation.height) > 420 {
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
        positions = known
        entries = pages
    }

    /// At the oldest one, the page before it.
    private func prefetch() {
        guard let more = request.more, !loading, !exhausted, index == 0 else { return }
        loading = true
        Task {
            let found = await more()
            collect()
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
        let canExport = item.map { !$0.protected } ?? false
        return HStack(spacing: modern ? 14 : 6) {
            control(modern ? "xmark" : "×", store.t("Close")) { leave() }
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
                control(modern ? "chevron.left" : "‹", store.t("Previous page")) { go(-1) }
                    .disabled((index ?? 0) == 0 && (request.more == nil || exhausted))
                control(modern ? "chevron.right" : "›", store.t("Next page")) { go(1) }
                    .disabled((index ?? 0) >= entries.count - 1)
            }
            if let item, canEdit(item) {
                control(modern ? "pencil" : "✎", store.t("Editar")) {
                    if canReplace(item) { asking = item } else { replacing = false; editing = item }
                }
            }
            if canExport {
                control(modern ? "square.and.arrow.down" : "↓", store.t("Save")) { saving = true }
                control(modern ? "square.and.arrow.up" : "↗", store.t("Share")) { export("share") }
            }
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
        .background(LinearGradient(colors: [.black.opacity(0.7), .black.opacity(0)], startPoint: .top, endPoint: .bottom)
            .ignoresSafeArea(edges: .top))
        .fullScreenCover(item: $editing) { editor($0) }
        .confirmationDialog(store.t("Editar"), isPresented: Binding(get: { asking != nil }, set: { if !$0 { asking = nil } }),
                            titleVisibility: .hidden, presenting: asking) { item in
            Button(store.t("Replace it in the message")) { replacing = true; editing = item }
            Button(store.t("Send it as a new photo")) { replacing = false; editing = item }
        }
        .confirmationDialog(store.t("Save"), isPresented: $saving) {
            Button(store.t("Guardar en archivos")) { export("save") }
            Button(store.t("Guardar en galería")) { export("save_gallery") }
        }
    }

    /// 4.0.2: a photo of the chat that is open, which may be saved, can be edited and sent again (as Telegram).
    private func canEdit(_ item: TGMessage) -> Bool {
        item.kind == "image" && !item.protected && store.conversation.peer == request.peer
            && store.conversation.attachmentRoom > 0 && !store.locked
    }

    /// One's own photo, outside a secret chat, can also take the edit in its own message (Telegram).
    private func canReplace(_ item: TGMessage) -> Bool {
        item.out && item.forwarded == nil && !item.service && store.chats.chat(request.peer)?.kind != "secret"
    }

    /// The edited photo waits over the chat's composer, for a caption and «Send», or replaces the photo in its
    /// own message; the viewer steps aside.
    private func editor(_ item: TGMessage) -> some View {
        var query = ["peer": String(request.peer), "id": String(item.id), "thumb": "0"]
        if let edited = item.editedAt { query["v"] = String(Int64(edited)) }
        let original = store.client.resource("/media", query)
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
    private func control(_ symbol: String, _ label: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Group {
                if modern {
                    Image(systemName: symbol).font(.system(size: 17, weight: .semibold))
                        .frame(width: 38, height: 38).background(.black.opacity(0.35), in: Circle())
                } else {
                    Text("[" + symbol + "]").font(theme.ems(1.05, bold: true)).frame(minWidth: 40, minHeight: 40)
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
    }

    /// What the save or share of this picture is doing, or the last short message.
    private var status: String? {
        if let item, let job = downloads.item(peer: request.peer, message: item.id),
           job.coming || job.state == "opening" || job.state == "pausing" {
            return store.t(job.stateKey) + (job.coming ? " " + (job.percent.map { "\($0)%" } ?? job.amount) : "")
        }
        return notices.toast
    }

    /// The thumbnails of the neighbourhood (`.gallery-strip`); the current one framed and centred.
    private var strip: some View {
        let start = max(0, (index ?? 0) - 15)
        let visible = entries[start..<min(entries.count, start + 31)]
        return ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                LazyHStack(spacing: 4) {
                    ForEach(visible) { entry in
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
                        .accessibilityLabel(store.t(entry.kind == "video" ? "Vídeo" : "Foto") + " \((positions[entry.id] ?? 0) + 1)")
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
    @Environment(\.tgTheme) private var theme
    @State private var scale: CGFloat = 1
    @State private var base: CGFloat = 1
    @State private var offset: CGSize = .zero
    @State private var start: CGSize = .zero
    @State private var attempt = 0
    @State private var failed = false
    @State private var loaded: (url: URL, image: UIImage)?

    /// 5.0.1: the picture from memory (seen before, or fetched ahead as a neighbour), or decoded off the main thread.
    static func key(_ full: URL) -> String { TGPictureCache.key(full, side: 0) as String }

    var body: some View {
        GeometryReader { box in
            ZStack {
                if let shown = loaded?.url == full ? loaded?.image : TGLargePictures.cached(Self.key(full)) {
                    Image(uiImage: shown).resizable().scaledToFit().transition(.opacity)
                } else {
                    if store.inlineMedia {
                        // 5.0: the thumbnail the grid or the chat just showed, from memory at once.
                        TGCachedImage(url: thumb, side: 160, fit: true) { Color.clear }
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
            .onTapGesture(count: 2, coordinateSpace: .local) { point in zoom(at: point, in: box.size) }
            .onTapGesture(perform: toggle)
        }
        .task(id: "\(attempt)|\(full.absoluteString)") {
            let key = Self.key(full)
            guard loaded?.url != full, TGLargePictures.cached(key) == nil else { return }
            guard let image = await TGLargePictures.load(key, full, side: 4096), !Task.isCancelled else {
                if !Task.isCancelled { failed = true }
                return
            }
            withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.15)) { loaded = (full, image) }
        }
        .accessibilityElement()
        .accessibilityLabel(store.t("Foto"))
        .accessibilityAddTraits(.isImage)
    }

    private func magnify(_ size: CGSize) -> some Gesture {
        MagnifyGesture()
            .onChanged { value in
                scale = min(5, max(1, base * value.magnification))
                offset = clamp(offset, size)
                zoomed = scale > 1
            }
            .onEnded { _ in
                if scale < 1.05 { reset() } else { base = scale; start = offset }
            }
    }

    private func pan(_ size: CGSize) -> some Gesture {
        DragGesture()
            .onChanged { value in
                offset = clamp(CGSize(width: start.width + value.translation.width, height: start.height + value.translation.height), size)
            }
            .onEnded { _ in start = offset }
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

/// A video that plays while it is the page shown, with the system's controls; a GIF loops. When it
/// cannot play: «Media unavailable.», retry, and open it in the system's player.
@available(iOS 17.0, *)
struct TGViewerVideo: View {
    @ObservedObject var store: TGStore
    let url: URL
    let poster: URL?
    let active: Bool
    let loop: Bool
    let modern: Bool
    let external: (() -> Void)?
    let toggle: () -> Void
    @Environment(\.tgTheme) private var theme
    @Environment(\.scenePhase) private var scenePhase
    @State private var resumeWhenActive = false
    @State private var player: AVPlayer?
    @State private var broken = false

    var body: some View {
        ZStack {
            if let poster, player == nil || broken {
                AsyncImage(url: poster) { phase in phase.image?.resizable().scaledToFit() }
            }
            if let player, let item = player.currentItem, !broken {
                VideoPlayer(player: player)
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
                        guard active, loop, scenePhase == .active, self.player?.currentItem === item else { return }
                        player.seek(to: .zero)
                        player.play()
                    }
            } else if !broken {
                ProgressView().tint(.white)
            }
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
            }
        }
        .ignoresSafeArea()
        .contentShape(Rectangle())
        .onTapGesture(perform: toggle)
        .onChange(of: active, initial: true) { _, now in now ? begin() : stop() }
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
        .accessibilityLabel(store.t("Vídeo"))
    }

    private func begin() {
        guard active, player == nil else { return }
        broken = false
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .moviePlayback)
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
        resumeWhenActive = false
    }
}
