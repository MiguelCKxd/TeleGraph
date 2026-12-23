import Combine
import SwiftUI

@available(iOS 17.0, *)
struct TGMessageAction {
    let menuID: String?
    let title: String
    let symbol: String
    let destructive: Bool
    let separate: Bool
    let run: @MainActor () -> Void
}

/// Resolve the touched album tile before dismissing. Both designs use the same permission checks.
@available(iOS 17.0, *)
@MainActor struct TGMenuCommands {
    let store: TGStore
    let conversation: TGConversation
    let chat: TGChat
    let sticker: (TGStickerRequest) -> Void

    func actions(_ message: TGMessage) -> [TGMessageAction] {
        let ids = message.albumIDs
        var items: [TGMessageAction] = []
        func add(_ key: String, _ symbol: String, destructive: Bool = false, separate: Bool = false,
                 _ work: @escaping @MainActor () -> Void) {
            let title = store.panelText(key).replacingOccurrences(of: "{count}", with: String(ids.count))
            items.append(TGMessageAction(menuID: TGMenuSurface.messageID(key), title: title, symbol: symbol, destructive: destructive, separate: separate, run: work))
        }
        let secret = chat.kind == "secret"
        // 4.3: an album's text is one of its messages'; deleting or forwarding it takes the whole album.
        let shown = message.albumCarrier, album = ids.count > 1
        // 5.1: only where a reply can be written (it was offered in channels one only reads and before joining).
        if !message.service && conversation.canReply {
            add("Responder", "arrowshape.turn.up.left") { conversation.reply(message.id) }
            // Pressed on one picture of an album: answer that picture alone, as Telegram.
            if album, let picture = TGAlbumTile.pressed, ids.contains(picture) {
                add("Reply to photo", "photo") { conversation.reply(picture) }
            }
        }
        let protected = shown.protected || chat.protected
        let canQuote = !secret && !message.service && conversation.canReply && conversation.editing == nil &&
            conversation.attachments.isEmpty && conversation.discussion == nil && !conversation.preview
        if !shown.body.isEmpty, canQuote {
            add("Quote selection", "text.quote") { conversation.tool = .selectQuote(shown, chat) }
        }
        if !shown.body.isEmpty, !protected {
            add("Copy text", "doc.on.doc") {
                UIPasteboard.general.string = shown.body
                store.toast = store.t("Copiado.")
            }
            add("Select text", "selection.pin.in.out") { conversation.tool = .selectText(shown.body) }
        }
        if !secret && !message.service && !shown.body.isEmpty && message.poll == nil {
            let revision = store.revision, peer = conversation.peer, thread = conversation.threadRoot
            add("Translation", "translate") {
                guard !store.locked, store.revision == revision,
                      conversation.peer == peer, conversation.threadRoot == thread else { return }
                guard let language = conversation.preferredTranslation else {
                    conversation.tool = .languages(shown)
                    return
                }
                Task {
                    guard !store.locked, store.revision == revision,
                          conversation.peer == peer, conversation.threadRoot == thread else { return }
                    await conversation.translate(shown, to: language)
                }
            }
            add("Summarize with Telegram AI", "text.redaction") { Task { await conversation.summarize(shown) } }
        }
        if !secret && (message.voice || message.round) {
            add("Transcribe audio", "waveform") { Task { await conversation.transcribe(message) } }
        }
        let edited = message.albumItems.first { $0.id == TGAlbumTile.pressed } ?? shown
        if !secret, edited.isGIF, !protected {
            add("Saved GIFs", "bookmark") {
                conversation.tool = .panel(.gif, chat.id, ["message_id": .number(Double(edited.id))])
            }
        }
        if chat.kind == "group", let user = edited.senderID, user > 0, !message.service {
            add("Member tags", "person.text.rectangle") {
                conversation.tool = .panel(.tags, chat.id, ["user_id": .number(Double(user))])
            }
        }
        if chat.isSelf, !secret, !edited.service {
            add("Edit tags", "tag") { conversation.tool = .savedTags(edited, chat.id) }
        }
        if !secret && edited.editable {
            add("Editar", "pencil") { conversation.startEditing(edited.id) }
        }
        if !secret, edited.kind == "audio" || edited.voice, !edited.protected,
           chat.forwards([edited]), let owner = store.account {
            let session = store.revision
            add("Save for notifications", "bell.badge") {
                Task {
                    guard store.revision == session, store.account == owner, !store.locked else { return }
                    do {
                        _ = try await store.client.bound(to: owner).toneChange(account: .string(owner), action: .string("save"),
                            peer: .number(Double(chat.id)), messageId: .number(Double(edited.id)))
                        if store.revision == session, store.account == owner { store.toast = store.t("Saved.") }
                    } catch {
                        if store.revision == session, store.account == owner { store.toast = store.failureText(error) }
                    }
                }
            }
        }
        if !secret, edited.kind == "audio", !edited.voice, !edited.protected,
           chat.forwards([edited]), let owner = store.account {
            add("Add to profile", "music.note.list") {
                Task {
                    do {
                        _ = try await store.client.bound(to: owner).call("profile_music_save",
                            ["account": .string(owner), "peer": .number(Double(chat.id)), "id": .string(String(edited.id))])
                        if store.account == owner { store.toast = store.t("Saved.") }
                    } catch {
                        if store.account == owner { store.toast = store.failureText(error) }
                    }
                }
            }
        }
        if !protected, let request = TGStickerRequest(store: store, chat: chat, message: message) {
            add("Create sticker", "sticker") { sticker(request) }
        }
        // An album's pictures are opened, saved and shared one by one, from the viewer.
        if !protected && message.kind != nil && !message.service && message.poll == nil && !album {
            for (label, action, symbol) in [("Open", "file", "arrow.up.forward.app"), ("Save", "save", "square.and.arrow.down"),
                     ("Share", "share", "square.and.arrow.up")] {
                add(label, symbol) { Task { await store.downloads.start(peer: chat.id, message: message, action: action) } }
            }
        }
        if let link = message.link {
            add("Open link", "safari") {
                guard !store.openMiniApp(link, peer: chat.id) else { return }
                store.expectExternal()
                UIApplication.shared.open(link)
            }
            add("Copy link", "link") {
                UIPasteboard.general.string = link.absoluteString
                store.toast = store.t("Copiado.")
            }
        }
        if !message.service {
            if chat.forwards(album ? message.albumItems : [message]) {
                add("Reenviar", "arrowshape.turn.up.right") { store.sharing.showSoon(.messages(peer: chat.id, ids: ids)) }
                add("Save to Saved Messages", "bookmark") { Task { await conversation.saveToSaved(ids) } }
            }
            if chat.kind != "secret" {
                let pinned = conversation.isPinned(message.id)
                add(pinned ? "Desfijar" : "Fijar", pinned ? "pin.slash" : "pin") { Task { await conversation.pin(message.id, unpin: pinned) } }
            }
            if !secret && !message.out {
                add("Denunciar mensaje", "exclamationmark.bubble") { Task { await conversation.report(message.id) } }
            }
            if !secret {
                add("Reactions", "face.smiling") { Task { await conversation.showReactions(message.albumReactor) } }
            }
        }
        // 5.1: each asks before it happens, as deleting chosen messages does (it deleted at once, even for everyone).
        // The menu itself stays as it was (the same entries as Android's).
        if chat.deletesForMe {
            add("Eliminar", "trash", destructive: true) {
                conversation.deleteAsk = TGDeleteAsk(ids: ids, forMe: true, forEveryone: false)
            }
        }
        if chat.deletesForEveryone(message) {
            add("Eliminar para todos", "trash.fill", destructive: true) {
                conversation.deleteAsk = TGDeleteAsk(ids: ids, forMe: false, forEveryone: true)
            }
        }
        if !message.service {
            let photo = TGAlbumTile.pressed.flatMap { ids.contains($0) ? $0 : nil } ?? message.id
            add("Select", "checkmark.circle", separate: true) { conversation.toggleSelected(photo) }
            if album {
                add("Select {count} items", "rectangle.stack.badge.checkmark", separate: true) { conversation.toggleSelected(ids) }
            }
        }
        let documents = message.packDocuments
        if !documents.isEmpty {
            add("View pack", "square.grid.2x2", separate: true) {
                if documents.count == 1, let id = documents.first {
                    conversation.tool = .pack(id: id, custom: message.kind != "sticker")
                } else {
                    conversation.tool = .packs(documents)
                }
            }
        }
        guard store.theme.presentation.menuCSV["menu_message"] != nil else { return items }
        return store.theme.menuOrder(.message).apply(items, id: \.menuID)
    }
}

/// 5.1: a message's «Eliminar», asked before it happens: the ways Telegram allows for it.
struct TGDeleteAsk: Identifiable, Equatable {
    let id = UUID()
    let ids: [Int64]
    let forMe: Bool
    let forEveryone: Bool
}

/// 5.1: the question for a message's «Eliminar» or «Eliminar para todos»: the way chosen, to confirm, and
/// «Cancelar», in Clásico's sheet or Moderno's dialog.
@available(iOS 17.0, *)
struct TGDeleteQuestion: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    /// 5.1 (C3-27): in a private chat, the other person, named under «for everyone».
    var peerName: String?

    /// 5.1 (C3-27): the question says which way and how many («Eliminar» alone named neither).
    private func title(_ ask: TGDeleteAsk) -> String {
        let way = ask.forEveryone && !ask.forMe ? store.t("Delete this message for everyone?")
            : ask.forMe && !ask.forEveryone ? store.t("Delete this message for you?") : store.t("Eliminar")
        return ask.ids.count > 1 ? way + " (\(ask.ids.count))" : way
    }

    private func detail(_ ask: TGDeleteAsk) -> String? {
        guard ask.forEveryone, let peerName, !peerName.isEmpty else { return nil }
        return store.t("Also for {name}").replacingOccurrences(of: "{name}", with: peerName)
    }

    private var asked: Binding<Bool> {
        Binding(get: { conversation.deleteAsk != nil }, set: { if !$0 { conversation.deleteAsk = nil } })
    }

    private func delete(_ ask: TGDeleteAsk, everyone: Bool) {
        conversation.deleteAsk = nil
        Task { await conversation.delete(ask.ids, everyone: everyone) }
    }

    func body(content: Content) -> some View {
        if modern {
            content.confirmationDialog(conversation.deleteAsk.map(title) ?? store.t("Eliminar"), isPresented: asked,
                                       titleVisibility: .visible, presenting: conversation.deleteAsk) { ask in
                if ask.forMe { Button(store.t("Delete for me"), role: .destructive) { delete(ask, everyone: false) } }
                if ask.forEveryone { Button(store.t("Delete for everyone"), role: .destructive) { delete(ask, everyone: true) } }
                Button(store.t("Cancelar"), role: .cancel) { conversation.deleteAsk = nil }
            } message: { ask in
                if let detail = detail(ask) { Text(detail) }
            }
        } else {
            content.sheet(item: Binding(get: { conversation.deleteAsk }, set: { conversation.deleteAsk = $0 })) { ask in
                TGSheet(title: title(ask)) {
                    if let detail = detail(ask) {
                        Text(detail).foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .leading)
                    }
                    if ask.forMe { TGSheetItem(store.t("Delete for me"), danger: true) { delete(ask, everyone: false) } }
                    if ask.forEveryone { TGSheetItem(store.t("Delete for everyone"), danger: true) { delete(ask, everyone: true) } }
                    TGSheetItem(store.t("Cancelar")) { conversation.deleteAsk = nil }
                }
            }
        }
    }
}

/// All rectangles are in the presenting window. A long action list scrolls in the space
/// below the original bubble. Moving the bubble is the last resort, after that viewport shrinks.
struct TGMenuGeometry {
    let bubble: CGRect
    let bar: CGRect
    let menu: CGRect
    let scale: CGFloat

    /// The lifted drawing lives above the keyboard and navigation bar. Clip it
    /// back to the *visible* slice of the source, also when the cell has moved
    /// or reflowed. A recycled, detached or offscreen cell has no landing.
    static func landing(drawing: CGSize, frame: CGRect, viewport: CGRect) -> (crop: CGRect, scale: CGSize)? {
        guard drawing.width > 0, drawing.height > 0, !frame.isEmpty, !viewport.isEmpty,
              frame.minX.isFinite, frame.minY.isFinite, !frame.isInfinite else { return nil }
        let visible = frame.intersection(viewport)
        guard !visible.isEmpty else { return nil }
        let sx = frame.width / drawing.width, sy = frame.height / drawing.height
        guard sx > 0, sy > 0, sx.isFinite, sy.isFinite else { return nil }
        let crop = CGRect(x: (visible.minX - frame.minX) / sx, y: (visible.minY - frame.minY) / sy,
                          width: visible.width / sx, height: visible.height / sy)
        return (crop, CGSize(width: sx, height: sy))
    }

    /// `whole`: the system menu cannot scroll in a short space, so it keeps its full height (the message moves up).
    init(source: CGRect, bounds: CGRect, actions: CGSize, reactions: Bool, right: Bool, whole: Bool = false) {
        let gap = min(8, bounds.height / 12)
        let barHeight = reactions ? min(52, bounds.height / 4) : 0
        let first = bounds.minY + (reactions ? barHeight + gap : 0)
        let last = bounds.maxY - gap
        let room = max(1, last - first)
        let factor = min(1, bounds.width / max(1, source.width))
        let full = source.height * factor
        // The system menu: all its rows if they fit beside a strip of the message (its end), else as many as fit.
        let minimum = whole ? min(actions.height, max(room * 0.5, room - min(full, 64)))
                            : min(actions.height, 126, room * 0.5)
        let preferred = min(minimum * 2, room / 2, actions.height)
        let reserve: CGFloat
        if whole { reserve = minimum }
        else if full > room - minimum { reserve = preferred }
        else if full > room / 2 { reserve = min(preferred, room - full) }
        else { reserve = minimum }
        let width = source.width * factor, height = min(full, room - reserve)
        let top = max(first, min(source.minY, last - reserve - height))
        func x(_ w: CGFloat) -> CGFloat {
            min(max(bounds.minX, right ? source.maxX - w : source.minX), bounds.maxX - w)
        }
        let barWidth = min(356, bounds.width)
        let menuWidth = min(actions.width, bounds.width)
        bubble = CGRect(x: x(width), y: top, width: width, height: height)
        bar = CGRect(x: x(barWidth), y: top - gap - barHeight, width: barWidth, height: barHeight)
        // 5.0: «Clásico»'s own menu stops at a little over half the screen instead of reaching its foot; the rest of
        // its actions scroll inside it (the system menu sizes itself).
        let tallest = whole ? CGFloat.greatestFiniteMagnitude : max(minimum, room * 0.55)
        menu = CGRect(x: x(menuWidth), y: top + height + gap, width: menuWidth,
                      height: min(actions.height, max(0, last - top - height), tallest))
        scale = factor
    }
}

@available(iOS 17.0, *)
private extension TGMessage {
    var packDocuments: [String] {
        if kind == "sticker", let stickerID { return [stickerID] }
        let originals = albumItems.isEmpty ? [self] : albumItems
        var seen = Set<String>()
        return originals.flatMap(\.emoji).map(\.id).filter { seen.insert($0).inserted }
    }
}

@available(iOS 17.0, *)
@MainActor struct TGMenuContent {
    func packLabel() async -> String? {
        guard actions.contains(where: { $0.menuID == "pack" }) else { return nil }
        let documents = message.packDocuments
        guard !documents.isEmpty,
              let packs = try? await conversation.packsInMessage(documents, store: store), !packs.isEmpty else { return nil }
        return packs.count == 1 ? store.t("View pack") + " · " + packs[0].pack.title
            : store.t("View {count} packs").replacingOccurrences(of: "{count}", with: String(packs.count))
    }

    let store: TGStore
    let conversation: TGConversation
    let chat: TGChat
    let message: TGMessage
    let actions: [TGMessageAction]

    // Once the user chooses the order, UIKit must not lift common commands
    // out of their positions or push selection and pack commands to the end.
    var ordered: Bool {
        store.theme.presentation.menuCSV["menu_message"] != nil && store.theme.menuOrder(.message).custom
    }

    // A read receipt or new reaction is harmless. Expiry, deletion or a replacement of any
    // selected photo invalidates both the preview and commands that captured the old content.
    func matches(_ messages: [TGMessage]) -> Bool {
        let originals = message.albumItems.isEmpty ? [message] : message.albumItems
        return originals.allSatisfy { original in
            let i = TGChatRows.lowerBound(messages, original.id)
            guard messages.indices.contains(i) else { return false }
            let current = messages[i]
            // Telegram's edit timestamp is in seconds. Two edits within a second can still
            // select different words, formatting or emoji.
            return current.id == original.id && current.editedAt == original.editedAt &&
                current.protected == original.protected && current.album == original.album &&
                current.text == original.text && current.caption == original.caption &&
                current.formats == original.formats && current.emoji == original.emoji
        }
    }
}

@available(iOS 17.0, *)
@MainActor struct TGMenuLink: Equatable {
    let host: TGMessageMenuHost
    let message: TGMessage
    var id: Int64 { message.id }
    let modern: Bool
    let content: @MainActor () -> TGMenuContent

    /// Keep a stable source across unrelated chat redraws. An edit keeps the ID but changes the
    /// message captured by content. Refresh that closure too, or matches() will reject every
    /// subsequent long press until the row is recreated, including edits to items in an album.
    nonisolated static func == (a: TGMenuLink, b: TGMenuLink) -> Bool {
        a.message == b.message && a.modern == b.modern && a.host === b.host
    }
}

@available(iOS 17.0, *)
private struct TGMenuLinkKey: EnvironmentKey {
    static let defaultValue: TGMenuLink? = nil
}

@available(iOS 17.0, *)
extension EnvironmentValues {
    @Entry var tgMenuPreview = false
    var tgMenuLink: TGMenuLink? {
        get { self[TGMenuLinkKey.self] }
        set { self[TGMenuLinkKey.self] = newValue }
    }
}

@available(iOS 17.0, *)
extension View {
    /// Mark only the painted bubble. Neither the row's blank space nor adjacent tiles are lifted.
    func tgMenuTarget() -> some View { TGMenuTarget(bubble: self) }
}

@available(iOS 17.0, *)
private struct TGMenuTarget<Bubble: View>: View {
    let bubble: Bubble
    @Environment(\.tgMenuLink) private var link
    @Environment(\.tgTheme) private var theme
    @Environment(TGChatAudio.self) private var audio: TGChatAudio?
    @State private var lifted = false

    var body: some View {
        bubble.opacity(lifted ? 0 : 1)
            .background {
                if let link {
                    TGMenuSource(link: link, theme: theme, audio: audio, lifted: $lifted) { AnyView(bubble) }
                }
            }
    }
}

@available(iOS 17.0, *)
private struct TGMenuSource: UIViewRepresentable {
    let link: TGMenuLink
    let theme: TGTheme
    let audio: TGChatAudio?
    @Binding var lifted: Bool
    let preview: @MainActor () -> AnyView

    final class Anchor: UIView {
        var source: TGMenuSource?
        weak var scroll: UIScrollView?
        override func didMoveToWindow() {
            super.didMoveToWindow()
            guard window != nil else { return }
            var parent = superview
            while let view = parent {
                if let list = view as? UIScrollView {
                    scroll = list
                    source?.link.host.attach(self, scroll: list)
                    break
                }
                parent = view.superview
            }
        }
    }

    func makeUIView(context: Context) -> Anchor {
        let view = Anchor()
        view.source = self
        view.isUserInteractionEnabled = false
        return view
    }

    func updateUIView(_ uiView: Anchor, context: Context) { uiView.source = self }
}

@available(iOS 17.0, *)
private struct TGMenuRows: View {
    let content: TGMenuContent
    let modern: Bool
    let finish: (@escaping @MainActor () -> Void) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var read: String?
    @State private var packLabel: String?

    var body: some View {
        let conversation = content.conversation, message = content.message
        let receipt = conversation.knowsReadTime(message, chat: content.chat)
        let edited = conversation.editedLine(message)
        VStack(alignment: .leading, spacing: 0) {
            if receipt || edited != nil {
                VStack(alignment: .leading, spacing: 2) {
                    if receipt {
                        Label(read ?? (content.store.t("Read time") + " …"), systemImage: "checkmark.message")
                            .task(id: message.id) {
                                let date = await conversation.readLine(message, chat: content.chat)
                                read = date.map { String($0.drop(while: { $0 == "✓" || $0 == " " })) }
                                    ?? (content.store.t("Read time") + " —")
                            }
                    }
                    if let edited { Label(edited, systemImage: "pencil") }
                }
                .font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle)
                .lineLimit(1).minimumScaleFactor(0.75)
                .padding(.horizontal, 14).padding(.vertical, 9)
                Divider()
            }
            customActions.task(id: message.id) { packLabel = await content.packLabel() }
        }
        .padding(.vertical, 4)
    }

    @ViewBuilder private var customActions: some View {
        let featured = content.store.theme.presentation.menuCSV["menu_top_message"] != nil ? content.quick : []
        if !featured.isEmpty {
            HStack(spacing: 0) {
                ForEach(featured, id: \.self) { index in
                    let item = content.actions[index]
                    Button { finish(item.run) } label: {
                        VStack(spacing: 4) {
                            Image(systemName: item.symbol)
                            if featured.count < 4 {
                                Text(item.title).font(.caption).lineLimit(2).minimumScaleFactor(0.75)
                            }
                        }
                        .frame(maxWidth: .infinity, minHeight: 48)
                        .padding(.vertical, 4)
                        .contentShape(Rectangle())
                        .foregroundStyle(item.destructive ? theme.danger : theme.text)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(item.title)
                }
            }
            if featured.count < content.actions.count { Divider() }
        }
        ForEach(Array(content.actions.enumerated()), id: \.offset) { index, item in
            if !featured.contains(index) {
                regularItem(item, index: index)
            }
        }
    }

    @ViewBuilder private func regularItem(_ item: TGMessageAction, index: Int) -> some View {
        Group {
            if item.separate && index > 0 && (!content.actions[index - 1].separate || item.symbol == "square.grid.2x2") {
                Rectangle().fill(theme.line.opacity(0.45)).frame(height: 5)
            }
            Button { finish(item.run) } label: {
                HStack(spacing: 12) {
                    if modern { Image(systemName: item.symbol).frame(width: 23) }
                    else { Text(">") }
                    Text(item.symbol == "square.grid.2x2" ? packLabel ?? item.title : item.title).fixedSize(horizontal: false, vertical: true)
                        .tgTextAlignment(theme, .menu)
                }
                .font(modern ? theme.font(.body) : theme.ems(1))
                .foregroundStyle(item.destructive ? theme.danger : theme.text)
                .padding(.horizontal, 14).padding(.vertical, 6)
                .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading).contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        }
    }
}

/// One presentation in the chat's own window. Native rows and custom rows share
/// the same preview, interactive reactions, receipt and dismiss animation.
@available(iOS 17.0, *)
private final class TGMenuOverlay: UIView {
    let blur = UIVisualEffectView()
    let shade = UIControl()
    let actions = UIScrollView()
    var controllers: [UIViewController] = []
    var cancel: (() -> Void)?
    var removed: (() -> Void)?

    override func layoutSubviews() {
        super.layoutSubviews()
        // The layout is anchored to the original viewport. A rotation or split resize invalidates it.
        if bounds.size != shade.frame.size { removed?() }
    }

    override func accessibilityPerformEscape() -> Bool { cancel?(); return true }

    func host<V: View>(_ root: V, source: TGMenuSource, rtl: Bool) -> UIView {
        let controller = UIHostingController(rootView: root.environment(\.tgTheme, source.theme)
            // The overlay is not in the SwiftUI scene tree. Its owner dismisses it on inactivity.
            .environment(\.scenePhase, .active)
            .environment(\.layoutDirection, rtl ? .rightToLeft : .leftToRight)
            .environment(\.colorScheme, source.theme.dark ? .dark : .light))
        controller.safeAreaRegions = []
        controller.view.backgroundColor = .clear
        controllers.append(controller)
        return controller.view
    }
}

@available(iOS 17.0, *)
@MainActor final class TGMessageMenuHost: NSObject, ObservableObject, UIContextMenuInteractionDelegate {
    /// Classic installs the overlay directly on the source window.
    /// Esc should not search another scene or walk every message view.
    static func closeMenu(in window: UIWindow?) -> Bool {
        guard let panel = window?.subviews.last(where: { $0 is TGMenuOverlay && !$0.isHidden }) else { return false }
        return panel.accessibilityPerformEscape()
    }

    private let anchors = NSHashTable<TGMenuSource.Anchor>.weakObjects()
    /// 4.3: Moderno opens the system's own menu, as in 4.2 (point 3 of 4.0.2); Clásico keeps its own panel.
    private lazy var interaction = UIContextMenuInteraction(delegate: self)
    private var native: TGNativeMenu?
    private var overlay: TGMenuOverlay?
    private var lifted: Binding<Bool>?
    private var current: (() -> Bool)?
    private var closing = false
    private var still = false
    private var animate: ((Bool) -> Void)?

    fileprivate func attach(_ anchor: TGMenuSource.Anchor, scroll: UIScrollView) {
        anchors.add(anchor)
        guard anchor.source?.link.modern == true, interaction.view !== scroll else { return }
        if interaction.view != nil { dismiss() }
        interaction.view?.removeInteraction(interaction)
        scroll.addInteraction(interaction)
    }

    /// Reuse the menu's existing bubble rectangles only when a page arrives. Preserve the
    /// fractional position of a fully visible message without measuring every row per frame.
    func readingAnchor(_ visible: Set<Int64>) -> (id: Int64, point: UnitPoint)? {
        var best: (id: Int64, point: UnitPoint)?
        for anchor in anchors.allObjects {
            guard anchor.window != nil, let id = anchor.source?.link.id, visible.contains(id),
                  let scroll = anchor.scroll, anchor.isDescendant(of: scroll) else { continue }
            let viewport = scroll.bounds.inset(by: scroll.adjustedContentInset)
            let frame = anchor.convert(anchor.bounds, to: scroll)
            guard frame.height > 0, viewport.height > frame.height,
                  frame.minY >= viewport.minY, frame.maxY <= viewport.maxY else { continue }
            // scrollTo aligns the same relative point of the row and the viewport.
            let fraction = (frame.minY - viewport.minY) / (viewport.height - frame.height)
            if let best, abs(best.point.y - 0.6) <= abs(fraction - 0.6) { continue }
            best = (id, UnitPoint(x: 0.5, y: fraction))
        }
        return best
    }

    /// Reuse the live message rectangles. Even a photo taller than the viewport
    /// has a well-defined point at the centre of the reader's screen.
    func readingPoint(width: CGFloat, focus: Int) -> TGConversation.ReadingPoint? {
        var best: TGConversation.ReadingPoint?
        for anchor in anchors.allObjects {
            guard anchor.window != nil, let id = anchor.source?.link.id,
                  let scroll = anchor.scroll, anchor.isDescendant(of: scroll) else { continue }
            let viewport = scroll.bounds.inset(by: scroll.adjustedContentInset)
            let frame = anchor.convert(anchor.bounds, to: scroll)
            guard let candidate = TGConversation.ReadingPoint.capture(id, frame: frame, viewport: viewport,
                                                                        width: width, focus: focus) else { continue }
            if let best, abs(best.screen - 0.5) <= abs(candidate.screen - 0.5) { continue }
            best = candidate
        }
        return best
    }

    /// The lazy stack may still be estimating rows. Return false until this
    /// message exists at its new size, so the caller can bring it into view.
    func alignReadingPoint(_ point: TGConversation.ReadingPoint) -> Bool {
        guard let anchor = anchors.allObjects.first(where: { $0.window != nil && $0.source?.link.id == point.id }),
              let scroll = anchor.scroll, anchor.isDescendant(of: scroll),
              !scroll.isDragging, !scroll.isTracking else { return false }
        let inset = scroll.adjustedContentInset
        let viewport = scroll.bounds.inset(by: inset)
        let frame = anchor.convert(anchor.bounds, to: scroll)
        guard frame.height > 0, viewport.height > 0 else { return false }
        var offset = scroll.contentOffset
        offset.y = point.offset(frame: frame, viewport: viewport, current: offset.y, minimum: -inset.top,
                                maximum: scroll.contentSize.height + inset.bottom - scroll.bounds.height)
        if abs(scroll.contentOffset.y - offset.y) > 0.5 { scroll.setContentOffset(offset, animated: false) }
        return true
    }

    private func anchor(at location: CGPoint, in view: UIView) -> TGMenuSource.Anchor? {
        anchors.allObjects.first {
            $0.window != nil && $0.isDescendant(of: view) && $0.bounds.contains($0.convert(location, from: view))
        }
    }

    /// Classic's media, album cells and accessibility actions already handle the hold.
    func open(_ id: Int64) {
        guard let anchor = anchors.allObjects.first(where: { $0.window != nil && $0.source?.link.id == id })
        else { return }
        present(anchor)
    }

    /// Shared by both menu styles. Never fly to a stale frame if the original
    /// row disappears or moves to another scene during the interaction.
    private static func position(_ bubble: UIScrollView, mask: UIView, drawing: CGRect, layout: TGMenuGeometry,
                                 overflow: CGFloat, anchor: TGMenuSource.Anchor?, message: Int64,
                                 window: UIWindow, expanded: Bool) -> CGRect {
        var target = layout.bubble
        var transform = CGAffineTransform(scaleX: layout.scale, y: layout.scale)
        var crop = drawing
        var visible = expanded
        if !expanded, let anchor, anchor.window === window, anchor.source?.link.id == message {
            var viewport = window.bounds.inset(by: window.safeAreaInsets)
            if let list = anchor.scroll, anchor.isDescendant(of: list) {
                viewport = viewport.intersection(list.convert(list.bounds.inset(by: list.adjustedContentInset), to: window))
            }
            let keyboard = window.keyboardLayoutGuide.layoutFrame
            if !viewport.isEmpty, keyboard.intersects(viewport), keyboard.maxY >= viewport.maxY - 1 {
                viewport.size.height = max(0, keyboard.minY - viewport.minY)
            }
            let frame = anchor.convert(anchor.bounds, to: window)
            if let landing = TGMenuGeometry.landing(drawing: drawing.size, frame: frame, viewport: viewport) {
                target = frame
                transform = CGAffineTransform(scaleX: landing.scale.width, y: landing.scale.height)
                crop = landing.crop
                visible = true
            }
        }
        // Without a destination, fade the current slice in place. Restoring
        // the full drawing here would briefly uncover a long message.
        guard visible else { bubble.alpha = 0; return target }
        bubble.center = CGPoint(x: target.midX, y: target.midY)
        bubble.bounds = expanded ? CGRect(x: 0, y: overflow, width: drawing.width,
                                          height: layout.bubble.height / layout.scale) : drawing
        bubble.transform = transform
        bubble.alpha = 1
        mask.frame = crop
        return target
    }

    @objc private func closePreview() { finish() }
    @objc private func closeNativePreview() { dismiss() }

    /// Keep a focused keyboard in place without accepting keystrokes behind the menu.
    func draft(_ text: Binding<String>) -> Binding<String> {
        Binding(get: { text.wrappedValue }, set: { [weak self] value in
            if self?.overlay == nil && self?.native == nil { text.wrappedValue = value }
        })
    }

    func dismiss() {
        if let native {
            native.pending = nil
            interaction.dismissMenu()
            closeNative()
        }
        lifted?.wrappedValue = false
        lifted = nil
        animate = nil
        current = nil
        overlay?.removeFromSuperview()
        overlay = nil
        closing = false
    }

    private func finish(_ work: @escaping @MainActor () -> Void = {}) {
        guard let panel = overlay, !closing else { return }
        closing = true
        panel.actions.isScrollEnabled = false
        let complete: @MainActor () -> Void = { [weak self, weak panel] in
            guard let self, let panel, self.overlay === panel else { return }
            let valid = self.current?() == true
            self.dismiss()
            if valid { work() }
        }
        UIView.animate(withDuration: still ? 0 : 0.21, delay: 0,
                       options: [.beginFromCurrentState, .curveEaseInOut]) { self.animate?(false) }
        completion: { _ in complete() }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.75) { complete() }
    }

    private func present(_ anchor: TGMenuSource.Anchor) {
        guard overlay == nil, native == nil, let source = anchor.source, let window = anchor.window else { return }
        let content = source.link.content()
        TGAlbumTile.pressed = nil
        let store = content.store, conversation = content.conversation, message = content.message
        let modern = source.link.modern, theme = source.theme
        let origin = anchor.convert(anchor.bounds, to: window)
        var safe = window.bounds.inset(by: window.safeAreaInsets)
        var visible = origin
        if let list = anchor.scroll {
            let frame = list.convert(list.bounds, to: window)
            visible = origin.intersection(frame)
            // In a split layout the neighbouring column must not become the menu's anchor.
            safe = safe.intersection(CGRect(x: frame.minX, y: safe.minY, width: frame.width, height: safe.height))
        }
        let keyboard = window.keyboardLayoutGuide.layoutFrame
        if !keyboard.isEmpty, keyboard.intersects(safe) {
            let available = keyboard.minY - safe.minY
            if available >= 152 { safe.size.height = available }
            else { window.endEditing(true) }
        }
        let account = conversation.account, peer = conversation.peer, thread = conversation.threadRoot
        guard !store.locked, !visible.isEmpty, !safe.isNull, safe.width > 40, safe.height > 60,
              content.matches(conversation.messages), !content.actions.isEmpty || !message.service else { return }
        current = {
            !store.locked && conversation.account == account && conversation.peer == peer &&
                conversation.threadRoot == thread && content.matches(conversation.messages)
        }
        safe = safe.insetBy(dx: 6, dy: 8)
        let panel = TGMenuOverlay(frame: window.bounds)
        panel.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        overlay = panel
        panel.accessibilityViewIsModal = true
        panel.cancel = { [weak self] in self?.finish() }
        panel.removed = { [weak self] in self?.dismiss() }
        panel.blur.frame = panel.bounds
        panel.addSubview(panel.blur)
        panel.shade.frame = panel.bounds
        panel.shade.backgroundColor = .black.withAlphaComponent(0.1)
        panel.shade.addAction(UIAction { [weak self] _ in self?.finish() }, for: .touchUpInside)
        panel.addSubview(panel.shade)

        let rows = TGMenuRows(content: content, modern: modern) { [weak self] work in self?.finish(work) }
        let observed = rows
            .onReceive(conversation.$messages) { [weak self] messages in
                if !content.matches(messages) { self?.dismiss() }
            }
            .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillChangeFrameNotification)) {
                [weak self, weak window] change in
                guard let window, let end = change.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? CGRect else { return }
                let destination = window.convert(end, from: window.screen.coordinateSpace)
                if destination.minY < safe.maxY && destination.intersects(safe) { self?.dismiss() }
            }
        let column = panel.host(observed, source: source, rtl: store.rtl)
        let width = min(safe.width, max(260, 268 * theme.scale))
        let size = CGSize(width: width, height: ceil(column.sizeThatFits(CGSize(width: width, height: 10000)).height))
        let layout = TGMenuGeometry(source: origin, bounds: safe, actions: size, reactions: !message.service,
                                    right: origin.midX > safe.midX)
        let plain = !theme.bubbles && !message.round && message.kind != "sticker"
        let preview = source.preview().frame(width: origin.width, height: origin.height).clipped()
            .background(plain ? theme.panel : .clear, in: RoundedRectangle(cornerRadius: theme.bubbleRadius))
            .environment(\.tgMenuPreview, true)
            .environment(source.audio ?? TGChatAudio())
        let drawing = panel.host(preview, source: source, rtl: store.rtl)
        drawing.isUserInteractionEnabled = false
        drawing.accessibilityElementsHidden = true
        drawing.frame = CGRect(origin: .zero, size: origin.size)
        // Keep long text legible. The end sits next to the actions and a drag reveals the rest.
        let bubble = UIScrollView()
        let visibleHeight = layout.bubble.height / layout.scale
        let overflow = max(0, origin.height - visibleHeight)
        bubble.contentInsetAdjustmentBehavior = .never
        bubble.contentSize = origin.size
        bubble.bounds = drawing.frame
        bubble.isUserInteractionEnabled = overflow > 0.5
        bubble.addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(closePreview)))
        bubble.addSubview(drawing)
        panel.addSubview(bubble)
        let mask = UIView()
        mask.backgroundColor = .black
        bubble.mask = mask
        let actions = panel.actions
        actions.bounds.size = layout.menu.size
        actions.layer.cornerRadius = modern ? 16 : theme.menuRadius
        actions.layer.cornerCurve = .continuous
        actions.backgroundColor = UIColor(theme.panel).withAlphaComponent(0.97)
        actions.contentInsetAdjustmentBehavior = .never
        actions.contentSize = size
        column.frame = CGRect(origin: .zero, size: size)
        actions.addSubview(column)
        panel.addSubview(actions)
        let bar = panel.host(TGQuickReactions(store: store, conversation: conversation, message: message.albumReactor,
            modern: modern, expand: content.chat.kind != "secret", choose: { [weak self] value in
                self?.finish { Task { await conversation.react(message.albumReactor.id, value) } }
            }, more: { [weak self] in
                self?.finish { Task { await conversation.showReactions(message.albumReactor) } }
            }), source: source, rtl: store.rtl)
        bar.bounds.size = layout.bar.size
        if !message.service { panel.addSubview(bar) }
        still = theme.reduceMotion || UIAccessibility.isReduceMotionEnabled
        let effect = UIBlurEffect(style: theme.dark ? .systemUltraThinMaterialDark : .systemUltraThinMaterialLight)
        // Transform from the same two edges in both directions. The original remains hidden
        // until the reverse animation has completed, even when a command was chosen.
        animate = { [weak panel, weak anchor] expanded in
            guard let panel else { return }
            panel.blur.effect = expanded ? effect : nil
            panel.shade.alpha = expanded ? 1 : 0
            let home = Self.position(bubble, mask: mask, drawing: drawing.frame, layout: layout,
                                     overflow: overflow, anchor: anchor, message: message.id,
                                     window: window, expanded: expanded)
            for (view, rect, edge) in [(bar, layout.bar, home.minY), (actions, layout.menu, home.maxY)] {
                view.center = expanded ? CGPoint(x: rect.midX, y: rect.midY) : CGPoint(x: home.midX, y: edge)
                view.transform = expanded ? .identity : CGAffineTransform(scaleX: 0.04, y: 0.04)
                view.alpha = expanded ? 1 : 0
            }
        }
        lifted = source.$lifted
        source.lifted = true
        window.addSubview(panel)
        UIView.performWithoutAnimation {
            animate?(false)
            panel.layoutIfNeeded()
        }
        UIView.animate(withDuration: still ? 0 : 0.26, delay: 0, options: [.allowUserInteraction, .curveEaseOut]) {
            self.animate?(true)
        } completion: { [weak panel] finished in
            if finished { panel?.actions.flashScrollIndicators() }
        }
        UIAccessibility.post(notification: .screenChanged, argument: column)
    }
}

// MARK: - 4.3: Moderno's system menu

@available(iOS 17.0, *)
extension TGMenuContent {
    /// The system's own menu, as in 4.2: the read and edit times as its title, the commands, then the selection.
    /// `perform` runs a command only if its message is still the one the menu was opened on.
    func menu(read: String?, perform: @escaping (@escaping @MainActor () -> Void) -> Void, packLabel: String? = nil) -> UIMenu {
        let dates = [read, conversation.editedLine(message).map { "✎ " + $0 }].compactMap { $0 }
        let highlighted = quick
        let row = Set(highlighted)
        let manualOrder = ordered
        var quickItems: [Int: UIMenuElement] = [:]
        var commands: [UIMenuElement] = [], selection: [UIMenuElement] = []
        var packs: [UIMenuElement] = []
        for (index, item) in actions.enumerated() {
            let label = item.symbol == "square.grid.2x2" ? packLabel ?? item.title : item.title
            let action = UIAction(title: label, image: UIImage(systemName: item.symbol),
                                  attributes: item.destructive ? .destructive : []) { _ in perform(item.run) }
            if row.contains(index) { quickItems[index] = action }
            else if manualOrder { commands.append(action) }
            else if item.symbol == "square.grid.2x2" { packs.append(action) }
            else if item.separate { selection.append(action) } else { commands.append(action) }
        }
        var entries: [UIMenuElement] = []
        let top = highlighted.compactMap { quickItems[$0] }
        if top.isEmpty {
            entries.append(UIMenu(title: dates.joined(separator: "\n"), options: .displayInline, children: commands))
        } else {
            // 4.3 (point 28): the most used commands side by side, so the list under them is shorter.
            let first = UIMenu(title: dates.joined(separator: "\n"), options: .displayInline, children: top)
            if top.count == 4 { first.preferredElementSize = .small }
            else { first.preferredElementSize = .medium }
            entries.append(first)
            if !commands.isEmpty { entries.append(UIMenu(options: .displayInline, children: commands)) }
        }
        if !selection.isEmpty { entries.append(UIMenu(options: .displayInline, children: selection)) }
        if !packs.isEmpty { entries.append(UIMenu(options: .displayInline, children: packs)) }
        return UIMenu(children: entries)
    }

    /// The commands of the row at the top (indices into `actions`): reply, copy, forward and edit, in that
    /// order of preference, three at most. Fewer than two stay in the list, as a row of one looks odd.
    var quick: [Int] {
        if store.theme.presentation.menuCSV["menu_top_message"] != nil {
            let featured = store.theme.featuredActions(.message)
            guard featured.enabled else { return [] }
            return featured.items.compactMap { id in actions.firstIndex { $0.menuID == id } }
        }
        let found = TGMenuContent.quickSymbols.compactMap { symbol in
            actions.firstIndex { $0.symbol == symbol && !$0.separate && !$0.destructive }
        }
        return found.count < TGMenuContent.quickMinimum ? [] : Array(found.prefix(TGMenuContent.quickMaximum)).sorted()
    }

    static let quickSymbols = ["arrowshape.turn.up.left", "doc.on.doc", "arrowshape.turn.up.right", "pencil"]
    static let quickMinimum = 2
    static let quickMaximum = 3
}

/// The lifted message and its reactions, in a window over the chat while the system menu is up. Only they take
/// touches; the rest go to the system menu, which closes on a tap outside it.
@available(iOS 17.0, *)
private final class TGMenuWindow: UIWindow {
    var live: [CGRect] = []
    var resized: (() -> Void)?
    var viewport: CGSize?
    override func layoutSubviews() {
        super.layoutSubviews()
        guard let viewport, viewport != bounds.size else { return }
        self.viewport = nil
        resized?()
    }
    override func point(inside point: CGPoint, with event: UIEvent?) -> Bool { live.contains { $0.contains(point) } }
}

/// What one system menu keeps while it is up.
@available(iOS 17.0, *)
@MainActor private final class TGNativeMenu {
    let token = NSUUID()
    let window: TGMenuWindow
    /// The invisible line the system menu hangs from, right under the lifted message.
    let target: UIView
    let blur = UIVisualEffectView()
    let content: TGMenuContent
    let valid: () -> Bool
    let animate: (Bool) -> Void
    let lifted: Binding<Bool>
    var read: String?
    var reads: Task<Void, Never>?
    var packs: Task<Void, Never>?
    var packLabel: String?
    /// 5.0.1: the system menu came up (willDisplayMenuFor). A press released before that never ends.
    var displayed = false
    var ending = false
    var tap: UITapGestureRecognizer?
    var watch: [NSObjectProtocol] = []
    var changes: AnyCancellable?
    /// 5.1: the list under the message, whose pan ends a press that turned into a scroll before the menu came.
    weak var scroll: UIScrollView?
    var pending: (@MainActor () -> Void)?
    var controllers: [UIViewController] = []

    init(window: TGMenuWindow, target: UIView, content: TGMenuContent, valid: @escaping () -> Bool,
         lifted: Binding<Bool>, animate: @escaping (Bool) -> Void) {
        self.window = window
        self.target = target
        self.content = content
        self.valid = valid
        self.lifted = lifted
        self.animate = animate
    }
}

@available(iOS 17.0, *)
extension TGMessageMenuHost: UIGestureRecognizerDelegate {
    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                           shouldRecognizeSimultaneouslyWith otherGestureRecognizer: UIGestureRecognizer) -> Bool {
        gestureRecognizer === native?.tap
    }

    /// A typical system menu row, for room below the message before the menu is drawn (the menu fits itself).
    private static let rowHeight: CGFloat = 42
    /// The system menu's icon column and right margin, around a row's text.
    private static let rowInset: CGFloat = 80
    /// How far below the message the system menu starts, beyond the geometry's own gap.
    private static let menuGap: CGFloat = 13
    /// The tallest the system menu gets, as a share of the window (520 pt of 874 on an iPhone 18 Pro).
    private static let menuShare: CGFloat = 0.595
    private static let menuWidth: CGFloat = 250
    /// The row of side-by-side commands at the top (icon over a short title), and the gap before the next group.
    private static let quickRowHeight: CGFloat = 70
    private static let groupGap: CGFloat = 8

    func contextMenuInteraction(_ interaction: UIContextMenuInteraction,
                                configurationForMenuAtLocation location: CGPoint) -> UIContextMenuConfiguration? {
        // A press that never reached its menu leaves nothing behind: the message comes back before the next one.
        if let stale = native { closeNative(stale) }
        guard overlay == nil, let view = interaction.view,
              let anchor = anchor(at: location, in: view), let link = anchor.source?.link else { return nil }
        // 4.3 (point 10): pressed on a reaction, it lists who reacted to it instead of the menu (as Telegram).
        if let value = TGReactionChip.value(at: location, in: view) {
            let content = link.content()
            TGReactionChip.hold()
            TGHaptics.tap()
            Task { @MainActor in content.conversation.showReactors(content.message.albumReactor, value: value) }
            return nil
        }
        TGAlbumTile.pressed = TGAlbumTile.picture(at: location, in: view)
        defer { TGAlbumTile.pressed = nil }
        guard let menu = lift(anchor) else { return nil }
        native = menu
        // 5.1: a press that turns into a scroll gets neither willDisplayMenuFor nor willEndFor. The copy is only
        // shown once the menu comes (willDisplayMenuFor), and the list's own pan clears what was prepared the
        // moment it begins, so nothing stays frozen over a moving list.
        if let scroll = anchor.scroll {
            menu.scroll = scroll
            scroll.panGestureRecognizer.addTarget(self, action: #selector(listPanned(_:)))
        }
        // 5.0.1: a press let go before the menu appears gets no willEndFor either. Clear it if no menu came.
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [weak self, weak menu] in
            guard let self, let menu, self.native === menu, !menu.displayed else { return }
            self.closeNative(menu)
        }
        let configuration = UIContextMenuConfiguration(identifier: menu.token, previewProvider: nil) { [weak self, weak menu] _ in
            guard let self, let menu, self.native === menu, !menu.ending else { return nil }
            return self.actions(for: menu)
        }
        // UIKit can otherwise reverse the command groups when it opens upward.
        if menu.content.ordered || menu.content.store.theme.presentation.menuCSV["menu_top_message"] != nil {
            configuration.preferredMenuElementOrder = .fixed
        }
        return configuration
    }

    func contextMenuInteraction(_ interaction: UIContextMenuInteraction, configuration: UIContextMenuConfiguration,
                                highlightPreviewForItemWithIdentifier identifier: NSCopying) -> UITargetedPreview? {
        guard let menu = native, configuration.identifier as? NSUUID == menu.token else { return nil }
        return Self.invisible(menu.target)
    }

    func contextMenuInteraction(_ interaction: UIContextMenuInteraction, configuration: UIContextMenuConfiguration,
                                dismissalPreviewForItemWithIdentifier identifier: NSCopying) -> UITargetedPreview? {
        guard let menu = native, configuration.identifier as? NSUUID == menu.token else { return nil }
        return Self.invisible(menu.target)
    }

    func contextMenuInteraction(_ interaction: UIContextMenuInteraction, willDisplayMenuFor configuration: UIContextMenuConfiguration,
                                animator: UIContextMenuInteractionAnimating?) {
        guard let menu = native, configuration.identifier as? NSUUID == menu.token else { return }
        guard !menu.displayed, !menu.ending else { return }
        menu.displayed = true
        menu.blur.isUserInteractionEnabled = true
        // UIKit can consume the outside tap and drop willEndFor during an interrupted
        // presentation. Observe the tap without stealing it from the system menu.
        let tap = UITapGestureRecognizer(target: self, action: #selector(checkAfterTap(_:)))
        tap.cancelsTouchesInView = false
        tap.delaysTouchesEnded = false
        tap.delegate = self
        menu.tap = tap
        menu.target.window?.addGestureRecognizer(tap)
        let effect = UIBlurEffect(style: menu.content.store.theme.dark ? .systemUltraThinMaterialDark : .systemUltraThinMaterialLight)
        // 5.1: the copy appears exactly over the message and the message hides in the same turn, only now that the
        // menu is really coming (a press that became a scroll never gets here).
        menu.window.isHidden = false
        menu.lifted.wrappedValue = true
        if let animator, !still {
            animator.addAnimations { menu.animate(true); menu.blur.effect = effect }
        } else {
            menu.animate(true)
            menu.blur.effect = effect
        }
        let content = menu.content
        if !content.message.packDocuments.isEmpty {
            menu.packs = Task { [weak self, weak menu] in
                guard let label = await content.packLabel(), !Task.isCancelled,
                      let self, let menu, self.native === menu, !menu.ending, menu.valid() else { return }
                menu.packLabel = label
                self.refresh(menu)
            }
        }
        guard content.conversation.knowsReadTime(content.message, chat: content.chat) else { return }
        menu.reads = Task { [weak self, weak menu] in
            let line = await content.conversation.readLine(content.message, chat: content.chat)
            guard !Task.isCancelled, let self, let menu, self.native === menu, !menu.ending, menu.valid() else { return }
            menu.read = line ?? (content.store.t("Read time") + " —")
            self.refresh(menu)
        }
    }

    func contextMenuInteraction(_ interaction: UIContextMenuInteraction, willEndFor configuration: UIContextMenuConfiguration,
                                animator: UIContextMenuInteractionAnimating?) {
        guard let menu = native, configuration.identifier as? NSUUID == menu.token else { return }
        guard !menu.ending else { return }
        menu.ending = true
        menu.packs?.cancel()
        menu.reads?.cancel()
        let finish: @MainActor () -> Void = { [weak self, weak menu] in
            if let menu { self?.finishNative(menu) }
        }
        if let animator, !still {
            animator.addAnimations { menu.animate(false); menu.blur.effect = nil }
            animator.addCompletion(finish)
            self.ensureFinish(menu)
        } else {
            // Even without an animator UIKit can deliver UIAction after this
            // callback. Keep the menu alive until that event has completed.
            DispatchQueue.main.async { finish() }
        }
    }

    private func actions(for menu: TGNativeMenu) -> UIMenu {
        menu.content.menu(read: menu.read, perform: { [weak self, weak menu] work in
            // UIAction can arrive on either side of willEndFor. UIKit already
            // dismisses it. Wait for the lifted bubble to return before opening
            // a keyboard, sheet or another screen, just as for reactions.
            guard let self, let menu, self.native === menu, menu.pending == nil, menu.valid() else { return }
            menu.pending = work
            self.ensureFinish(menu)
        }, packLabel: menu.packLabel)
    }

    private func refresh(_ menu: TGNativeMenu) {
        interaction.updateVisibleMenu { [weak self, weak menu] current in
            guard let self, let menu, self.native === menu, !menu.ending else { return current }
            return self.actions(for: menu)
        }
    }

    @objc private func checkAfterTap(_ tap: UITapGestureRecognizer) {
        guard let menu = native, menu.tap === tap, !menu.ending else { return }
        // This menu has only immediate commands (all groups are displayInline).
        // Scrolling is not a tap and reactions live in a separate window. Let
        // UIKit run the command or dismiss on the outside tap first. If it loses
        // willEndFor, even menuAppearance may still report .rich indefinitely.
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) { [weak self, weak menu] in
            guard let self, let menu, self.native === menu, !menu.ending else { return }
            self.interaction.dismissMenu()
            self.finishNative(menu)
        }
    }

    private func finishNative(_ menu: TGNativeMenu) {
        guard native === menu else { return }
        let work = menu.pending
        menu.pending = nil
        closeNative(menu)
        if let work, menu.valid() { work() }
    }

    /// The interaction may have already ended when the reaction arrives.
    private func choose(_ work: @escaping @MainActor () -> Void) {
        guard let menu = native, menu.pending == nil, !menu.ending else { return }
        menu.pending = work
        interaction.dismissMenu()
        ensureFinish(menu)
    }

    // UIKit may omit willEndFor or interrupt the completion during a resize.
    private func ensureFinish(_ menu: TGNativeMenu) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.75) { [weak self, weak menu] in
            if let menu { self?.finishNative(menu) }
        }
    }

    /// 5.1: the list began to scroll under a press whose menu has not come: the press is over.
    @objc fileprivate func listPanned(_ pan: UIPanGestureRecognizer) {
        guard pan.state == .began, let menu = native, !menu.displayed else { return }
        closeNative(menu)
    }

    fileprivate func closeNative(_ menu: TGNativeMenu? = nil) {
        guard let menu = menu ?? native, native === menu else { return }
        native = nil
        if let tap = menu.tap { tap.view?.removeGestureRecognizer(tap) }
        menu.scroll?.panGestureRecognizer.removeTarget(self, action: #selector(listPanned(_:)))
        menu.reads?.cancel()
        menu.packs?.cancel()
        menu.watch.forEach(NotificationCenter.default.removeObserver)
        menu.changes = nil
        menu.blur.removeFromSuperview()
        menu.target.removeFromSuperview()
        menu.window.isHidden = true
        menu.window.rootViewController = nil
        menu.lifted.wrappedValue = false
    }

    private static func invisible(_ view: UIView) -> UITargetedPreview {
        let parameters = UIPreviewParameters()
        parameters.backgroundColor = .clear
        parameters.shadowPath = UIBezierPath()
        return UITargetedPreview(view: view, parameters: parameters)
    }

    /// Lift the bubble where it is (point 25), the reactions above it, and leave the system menu room below.
    private func lift(_ anchor: TGMenuSource.Anchor) -> TGNativeMenu? {
        guard let source = anchor.source, let window = anchor.window, let scene = window.windowScene else { return nil }
        let content = source.link.content()
        let store = content.store, conversation = content.conversation, message = content.message, theme = source.theme
        let origin = anchor.convert(anchor.bounds, to: window)
        var safe = window.bounds.inset(by: window.safeAreaInsets)
        var visible = origin
        if let list = anchor.scroll {
            let frame = list.convert(list.bounds, to: window)
            visible = origin.intersection(frame)
            safe = safe.intersection(CGRect(x: frame.minX, y: safe.minY, width: frame.width, height: safe.height))
        }
        let keyboard = window.keyboardLayoutGuide.layoutFrame
        if !keyboard.isEmpty, keyboard.intersects(safe) {
            let available = keyboard.minY - safe.minY
            if available >= 152 { safe.size.height = available } else { window.endEditing(true) }
        }
        let account = conversation.account, peer = conversation.peer, thread = conversation.threadRoot
        guard !store.locked, !visible.isEmpty, !safe.isNull, safe.width > 40, safe.height > 60,
              content.matches(conversation.messages), !content.actions.isEmpty || !message.service else { return nil }
        let valid = {
            !store.locked && conversation.account == account && conversation.peer == peer &&
                conversation.threadRoot == thread && content.matches(conversation.messages)
        }
        safe = safe.insetBy(dx: 6, dy: 8)
        // The menu's height before it is drawn, measured as the system lays it out: rows that wrap to two lines,
        // the gap between groups and the dates in its title.
        let receipt = conversation.knowsReadTime(message, chat: content.chat)
        let edited = conversation.editedLine(message).map { "✎ " + $0 }
        let title = [receipt ? store.t("Read time") + " 00:00 · 00 000 0000 (00)" : nil, edited].compactMap { $0 }
        let body = UIFont.preferredFont(forTextStyle: .body), small = UIFont.preferredFont(forTextStyle: .footnote)
        func height(_ text: String, _ font: UIFont, inset: CGFloat) -> CGFloat {
            ceil((text as NSString).boundingRect(with: CGSize(width: Self.menuWidth - inset, height: .greatestFiniteMagnitude),
                                                 options: [.usesLineFragmentOrigin, .usesFontLeading],
                                                 attributes: [.font: font], context: nil).height)
        }
        // Measured on the system menu (iOS 26): a row is its text plus 20 pt (42 pt for one line), the dates add
        // 20 pt above them, the list ends 4 pt from the edge and the menu starts 21 pt below the message.
        let row = UIFontMetrics.default.scaledValue(for: Self.rowHeight)
        let quick = Set(content.quick)
        let rows = content.actions.enumerated().reduce(CGFloat.zero) { total, entry in
            quick.contains(entry.offset) ? total : total + max(row, height(entry.element.title, body, inset: Self.rowInset) + 20)
        } + (quick.isEmpty ? 0 : UIFontMetrics.default.scaledValue(for: Self.quickRowHeight) + Self.groupGap)
        let heading = title.isEmpty ? 0 : height(title.joined(separator: "\n"), small, inset: 32) + 20
        // The system never draws the menu taller than ~60 % of the window: longer ones scroll inside it.
        let estimate = CGSize(width: Self.menuWidth,
                              height: min(rows + heading + 4, window.bounds.height * Self.menuShare) + Self.menuGap)
        let layout = TGMenuGeometry(source: origin, bounds: safe, actions: estimate, reactions: !message.service,
                                    right: origin.midX > safe.midX, whole: true)
        let overlay = TGMenuWindow(windowScene: scene)
        overlay.windowLevel = window.windowLevel + 1
        overlay.isHidden = true
        let parent = UIViewController()
        parent.view.backgroundColor = .clear
        overlay.rootViewController = parent
        let root = parent.view!
        var controllers: [UIViewController] = []
        func host<V: View>(_ view: V) -> UIView {
            let controller = UIHostingController(rootView: view.environment(\.tgTheme, theme)
                .environment(\.scenePhase, .active)
                .environment(\.layoutDirection, store.rtl ? .rightToLeft : .leftToRight)
                .environment(\.colorScheme, theme.dark ? .dark : .light))
            controller.safeAreaRegions = []
            controller.view.backgroundColor = .clear
            parent.addChild(controller)
            controller.didMove(toParent: parent)
            controllers.append(controller)
            return controller.view
        }
        let plain = !theme.bubbles && !message.round && message.kind != "sticker"
        let drawing = host(source.preview().frame(width: origin.width, height: origin.height).clipped()
            .background(plain ? theme.panel : .clear, in: RoundedRectangle(cornerRadius: theme.bubbleRadius))
            .environment(\.tgMenuPreview, true)
            .environment(source.audio ?? TGChatAudio()))
        drawing.isUserInteractionEnabled = false
        drawing.accessibilityElementsHidden = true
        drawing.frame = CGRect(origin: .zero, size: origin.size)
        // A long message keeps its end beside the menu; a drag reveals the rest.
        let bubble = UIScrollView()
        let visibleHeight = layout.bubble.height / layout.scale
        let overflow = max(0, origin.height - visibleHeight)
        bubble.contentInsetAdjustmentBehavior = .never
        bubble.contentSize = origin.size
        bubble.bounds = drawing.frame
        bubble.showsVerticalScrollIndicator = overflow > 0.5
        bubble.addSubview(drawing)
        root.addSubview(bubble)
        let mask = UIView()
        mask.backgroundColor = .black
        bubble.mask = mask
        let bar = host(TGQuickReactions(store: store, conversation: conversation, message: message.albumReactor,
            modern: true, expand: content.chat.kind != "secret", choose: { [weak self] value in
                self?.choose { Task { await conversation.react(message.albumReactor.id, value) } }
            }, more: { [weak self] in
                self?.choose { Task { await conversation.showReactions(message.albumReactor) } }
            }))
        bar.bounds.size = layout.bar.size
        if !message.service { root.addSubview(bar) }
        overlay.live = (message.service ? [] : [layout.bar]) + (overflow > 0.5 ? [layout.bubble] : [])
        // The system menu hangs from this line, on the bubble's side, right under the lifted message.
        let width = min(Self.menuWidth, layout.menu.width)
        let target = UIView(frame: CGRect(x: layout.menu.maxX > origin.midX && origin.midX > safe.midX
                                              ? layout.menu.maxX - width : layout.menu.minX,
                                          y: layout.bubble.maxY + 2, width: width, height: 2))
        target.isUserInteractionEnabled = false
        target.backgroundColor = .clear
        window.addSubview(target)
        still = theme.reduceMotion || UIAccessibility.isReduceMotionEnabled
        let animate: (Bool) -> Void = { [weak anchor] expanded in
            let home = Self.position(bubble, mask: mask, drawing: drawing.frame, layout: layout,
                                     overflow: overflow, anchor: anchor, message: message.id,
                                     window: window, expanded: expanded)
            bar.center = expanded ? CGPoint(x: layout.bar.midX, y: layout.bar.midY) : CGPoint(x: home.midX, y: home.minY)
            bar.transform = expanded ? .identity : CGAffineTransform(scaleX: 0.04, y: 0.04)
            bar.alpha = expanded ? 1 : 0
        }
        UIView.performWithoutAnimation { animate(false) }
        // 5.1: the copy waits, hidden, exactly over the message; willDisplayMenuFor shows it and hides the message in
        // the same turn, so the message never blinks out and a press that becomes a scroll leaves nothing behind.
        let menu = TGNativeMenu(window: overlay, target: target, content: content, valid: valid,
                                lifted: source.$lifted, animate: animate)
        menu.controllers = controllers
        overlay.viewport = window.bounds.size
        overlay.resized = { [weak self, weak menu] in
            DispatchQueue.main.async {
                guard let self, let menu, self.native === menu else { return }
                self.dismiss()
            }
        }
        // The blur sits under the system menu, in the chat's window; the lifted copy is drawn above both.
        window.insertSubview(menu.blur, belowSubview: target)
        menu.blur.frame = window.bounds
        // The system owns its own outside tap. If its presentation disappears before
        // willEndFor, the underlying dimmer can dismiss the remaining preview independently.
        menu.blur.isUserInteractionEnabled = false
        menu.blur.addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(closeNativePreview)))
        bubble.addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(closeNativePreview)))
        menu.watch.append(NotificationCenter.default.addObserver(
            forName: UIScene.didEnterBackgroundNotification, object: scene, queue: .main) { [weak self, weak menu] _ in
                MainActor.assumeIsolated {
                    if let self, let menu, self.native === menu { self.dismiss() }
                }
            })
        menu.read = receipt ? store.t("Read time") + " …" : nil
        menu.changes = conversation.$messages.dropFirst().sink { [weak self, weak menu] messages in
            guard let self, let menu, self.native === menu, !content.matches(messages) else { return }
            self.dismiss()
        }
        menu.watch.append(NotificationCenter.default.addObserver(
            forName: UIResponder.keyboardWillChangeFrameNotification, object: nil, queue: .main) { [weak self, weak menu, weak window] change in
            // Only a keyboard coming up over the menu closes it.
            let end = change.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? CGRect
            MainActor.assumeIsolated {
                guard let self, let menu, self.native === menu, let window, let end else { return }
                let destination = window.convert(end, from: window.screen.coordinateSpace)
                if destination.minY < safe.maxY && destination.intersects(safe) { self.dismiss() }
            }
        })
        return menu
    }
}


// MARK: Right click

@available(iOS 17.0, *)
extension View {
    /// 5.0: on a Mac a right click opens what holding opens: «Clásico»'s own menus, which have no system context
    /// menu to answer it. Elsewhere nothing changes.
    func tgSecondaryClick(_ action: @escaping () -> Void) -> some View {
        modifier(TGSecondaryClickTarget(action: action))
    }
}

@available(iOS 17.0, *)
private struct TGSecondaryClickTarget: ViewModifier {
    let action: () -> Void

    func body(content: Content) -> some View {
        if TGSecondaryClicks.enabled {
            content.background(TGClickAnchor(action: action).allowsHitTesting(false))
        } else {
            content
        }
    }
}

/// A passive anchor follows its row for free. Measure only on an actual secondary click,
/// in the window where it happened. Scrolling no longer writes a global frame per visible row.
@available(iOS 17.0, *)
private struct TGClickAnchor: UIViewRepresentable {
    let action: () -> Void

    final class Anchor: UIView {
        var action: (() -> Void)?
        override func didMoveToWindow() {
            super.didMoveToWindow()
            if let window { TGSecondaryClicks.shared.register(self, in: window) }
            else { TGSecondaryClicks.shared.remove(self) }
        }
        func area(at point: CGPoint, in owner: UIWindow) -> CGFloat? {
            guard window === owner, !bounds.isEmpty,
                  bounds.contains(convert(point, from: owner)) else { return nil }
            var ancestor: UIView? = self
            while let view = ancestor {
                if view.isHidden || view.alpha < 0.01 { return nil }
                if view.clipsToBounds && !view.bounds.contains(view.convert(point, from: owner)) { return nil }
                ancestor = view.superview
            }
            return bounds.width * bounds.height
        }
    }
    func makeUIView(context: Context) -> Anchor {
        let view = Anchor()
        view.isUserInteractionEnabled = false
        return view
    }
    func updateUIView(_ view: Anchor, context: Context) { view.action = action }
    static func dismantleUIView(_ view: Anchor, coordinator: ()) {
        view.action = nil
        TGSecondaryClicks.shared.remove(view)
    }
}

@available(iOS 17.0, *)
@MainActor
final class TGSecondaryClicks: NSObject, UIContextMenuInteractionDelegate {
    static var enabled: Bool { TGMac.running }
    static let shared = TGSecondaryClicks()
    private let targets = NSHashTable<TGClickAnchor.Anchor>.weakObjects()
    private let windows = NSHashTable<UIWindow>.weakObjects()

    fileprivate func register(_ view: TGClickAnchor.Anchor, in window: UIWindow) {
        targets.add(view)
        guard !windows.contains(window) else { return }
        windows.add(window)
        window.addInteraction(UIContextMenuInteraction(delegate: self))
    }
    fileprivate func remove(_ view: TGClickAnchor.Anchor) { targets.remove(view) }

    nonisolated func contextMenuInteraction(_ interaction: UIContextMenuInteraction,
                                            configurationForMenuAtLocation location: CGPoint) -> UIContextMenuConfiguration? {
        MainActor.assumeIsolated {
            guard let window = interaction.view as? UIWindow else { return }
            var smallest = CGFloat.infinity
            var selected: TGClickAnchor.Anchor?
            for view in targets.allObjects {
                guard let area = view.area(at: location, in: window), area < smallest else { continue }
                smallest = area
                selected = view
            }
            if let selected {
                DispatchQueue.main.async { [weak selected, weak window] in
                    guard let window, let selected, selected.area(at: location, in: window) != nil else { return }
                    selected.action?()
                }
            }
        }
        return nil
    }
}
