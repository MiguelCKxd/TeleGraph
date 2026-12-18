// 4.0 phase 2b: the open chat on iOS. The pieces both designs share (the conversation's list with
// earlier pages, following the newest message, swipe to reply, the composer's text and focus) and
// «Clásico»'s screen, drawn as app.js's chatView: «< Name» bar, the web's messages (`.msg`: who and
// time, «» forwarded», the reply quote, the text, reactions, «edited ✓✓»), the message's menu and
// the composer «… >». «Moderno» draws its own screen with the same pieces (TGModernChatView.swift).
// As native/android/App/TGChatView.kt.
import AVFoundation
import SwiftUI

// MARK: shared by both designs

/// LazyVStack may prepare rows before they are visible. Observe only crossings of the two edges,
/// not each point of a drag, and never install a gesture over the conversation.
private struct TGScrollEdges: Equatable {
    let top: Bool
    let bottom: Bool
}

private struct TGScrollTracking: ViewModifier {
    let edges: (TGScrollEdges) -> Void
    let moving: (Bool) -> Void

    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            content
                .onScrollGeometryChange(for: TGScrollEdges.self) { geometry in
                    TGScrollEdges(top: geometry.visibleRect.minY <= 8,
                                  bottom: geometry.contentSize.height - geometry.visibleRect.maxY <= 16)
                } action: { _, next in edges(next) }
                .onScrollPhaseChange { _, phase in
                    if phase == .interacting { moving(true) }
                    if phase == .idle { moving(false) }
                }
        } else {
            content
        }
    }
}

/// The conversation's lines in a scroll view: oldest at the top, the newest by the composer; the
/// page before when the top comes into view, and down to new messages when it was at the bottom.
@available(iOS 17.0, *)
struct TGConversationList<Row: View>: View {
    @ObservedObject var conversation: TGConversation
    let spacing: CGFloat
    let padding: EdgeInsets
    @ViewBuilder let row: (TGChatLine) -> Row
    @Environment(\.tgTheme) private var theme
    @State private var atBottom = true
    @State private var settled = false
    @State private var lit: Int64?
    @State private var going = false
    @State private var topInView = false
    @State private var moving = false

    // Start at the edge, including while decelerating. Waiting for idle here
    // would cancel the same page each time the next swipe begins. Leaving the
    // edge or jumping elsewhere supersedes the request and its anchor.
    private func earlier() async {
        while !Task.isCancelled, topInView, !going, settled, !conversation.loadingOlder,
              !conversation.reachedStart, let first = conversation.messages.first?.id {
            await conversation.older()
            guard !Task.isCancelled, topInView, !going, conversation.messages.first?.id != first else { return }
            // Only fill another page when the current history still fits
            // entirely on screen. A long chat must not drain at the edge.
            do { try await Task.sleep(for: .milliseconds(200)) } catch { return }
            if !atBottom { return }
        }
    }

    private func jump(_ proxy: ScrollViewProxy) async {
        lit = nil
        guard let id = conversation.focus else {
            going = false
            if settled { proxy.scrollTo("bottom", anchor: .bottom) }
            return
        }
        going = true
        // Allow the newly installed page to lay out. A second request or a drag supersedes this one.
        await Task.yield()
        guard !Task.isCancelled, going else { return }
        let row = conversation.rows.rowID(id)
        withAnimation(theme.reduceMotion ? nil : .easeInOut(duration: 0.25)) { proxy.scrollTo(row, anchor: .center) }
        lit = id
        do { try await Task.sleep(nanoseconds: 1_500_000_000) } catch { return }
        going = false
        if lit == id { withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.4)) { lit = nil } }
    }

    var body: some View {
        let lines = conversation.rows
        let highlighted = lit.map { lines.rowID($0) }
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(spacing: spacing) {
                    if #unavailable(iOS 18.0) {
                        Color.clear.frame(height: 1)
                            .onAppear { topInView = true }
                            .onDisappear { topInView = false }
                    }
                    // 5.0.1.1: the top of what is loaded says what lies above it. While older messages remain, the
                    // loading row is already there as the reader scrolls up (shown only once the request began, it
                    // came a second before the page did); the real top says it is the beginning.
                    if !conversation.messages.isEmpty {
                        if !conversation.reachedStart {
                            TGHistoryEdge(text: conversation.store.t("Loading earlier messages…"), busy: true)
                                .frame(maxWidth: .infinity).padding(.vertical, 6)
                        } else if !conversation.detached {
                            TGHistoryEdge(text: conversation.store.t("Beginning of the conversation"), busy: false)
                                .frame(maxWidth: .infinity).padding(.vertical, 6)
                        }
                    }
                    ForEach(lines) { item in
                        // Give LazyVStack one child per message, including during selection.
                        VStack(spacing: 0) { row(lines.line(item)) }
                            .id(item.id)
                            .background(highlighted == item.id ? theme.selected : .clear)
                    }
                    Color.clear.frame(height: 1).id("bottom")
                        .onAppear { if #unavailable(iOS 18.0) { atBottom = true } }
                        .onDisappear { if #unavailable(iOS 18.0) { atBottom = false } }
                }
                .padding(padding)
            }
            .defaultScrollAnchor(.bottom)
            .modifier(TGScrollBoundary())
            .modifier(TGFloatingNoteLayer(store: conversation.store))
            .overlay(alignment: .top) {
                // 5.0.1.1: the loading row heads the list itself (above). This only covers a chat that has
                // nothing to show yet while its first older page is on its way.
                if conversation.loadingOlder, conversation.messages.isEmpty {
                    TGHistoryEdge(text: conversation.store.t("Loading earlier messages…"), busy: true)
                        .padding(8).allowsHitTesting(false)
                        .transition(.opacity)
                }
            }
            .scrollDismissesKeyboard(.interactively)
            .modifier(TGScrollTracking(edges: { position in
                topInView = position.top
                atBottom = position.bottom
            }, moving: { active in
                moving = active
                if active {
                    settled = true
                    going = false
                }
            }))
            .task {
                // Default anchoring handles the first frame. Correct a genuinely missed end once
                // (a delayed composer on wide iPad), never after a drag or a jump.
                do { try await Task.sleep(nanoseconds: 180_000_000) } catch { return }
                if !settled, !atBottom, !going, conversation.focus == nil {
                    if #available(iOS 18.0, *) { proxy.scrollTo("bottom", anchor: .bottom) }
                }
                settled = true
            }
            // While the chat opens on the messages it showed last time, `older()` waits for the first page.
            .task(id: settled && topInView && !going && !conversation.loading) {
                await earlier()
            }
            .onChange(of: conversation.messages.first?.id) { previous, current in
                // Wait for ForEach to have the new indices. Scrolling inside
                // older() would still resolve the old first message to index 0.
                guard settled, topInView, !going, let previous, let current, current < previous,
                      conversation.message(previous) != nil else { return }
                proxy.scrollTo(conversation.rows.rowID(previous), anchor: .top)
            }
            .onChange(of: lines.last?.id) { previous, _ in
                guard !going, !moving, !conversation.detached else { return }
                // A delivered copy replaces a pending row. Don't animate a second time or pull the
                // reader back if they already scrolled away while the message was in flight.
                let replacing = previous?.hasPrefix("p") == true && conversation.pending.isEmpty
                let mine = !conversation.pending.isEmpty || conversation.messages.last?.out == true
                guard atBottom || (mine && !replacing) else { return }
                let animate = settled && !replacing && !theme.reduceMotion
                withAnimation(animate ? .easeOut(duration: 0.2) : nil) { proxy.scrollTo("bottom", anchor: .bottom) }
            }
            .onChange(of: [theme.em, theme.presentation.messageFontSize]) { _, _ in
                // Reflow on a settings change keeps the newest message in view only for readers at the end.
                if atBottom, !moving, !going, !conversation.detached { proxy.scrollTo("bottom", anchor: .bottom) }
            }
            .onChange(of: conversation.pinned.isEmpty) { _, _ in
                if atBottom, !moving, !going { proxy.scrollTo("bottom", anchor: .bottom) }
            }
            .task(id: conversation.focusRevision) {
                if conversation.focusRevision != 0 { await jump(proxy) }
            }
        }
    }
}

/// Phase 4b: the conversation's scroll view behind a boundary SwiftUI does not see through. With the accessibility
/// text sizes the list guessed the rows it had not drawn so tall that a chat with tall media (a photo, an album)
/// opened some 1500 points past its last row and drew nothing at all, though it said it had reached its end;
/// behind it the same chat opens on its newest messages (iOS 27, text at AX-XL). Neither going to the end again
/// nor stepping first to a row before it helped without it.
@available(iOS 17.0, *)
private struct TGScrollBoundary: ViewModifier {
    func body(content: Content) -> some View { AnyView(content) }
}

/// A message slides towards its start to be answered (as app.js: 60 pt is enough, 90 at most,
/// a tap of the haptic engine when it is enough). Vertical drags stay the scroll view's.
/// Phase 4b: from iOS 18 a SwiftUI drag on the message kept every drag that began on it, so the chat did not
/// scroll from a message nor go back with a swipe towards its end; there a UIKit pan that only begins sideways
/// towards the start answers instead, and the other drags stay the scroll view's and the back swipe's.
@available(iOS 17.0, *)
struct TGSwipeToReply: ViewModifier {
    @Environment(\.tgTheme) private var theme
    let enabled: Bool
    let rtl: Bool
    let reply: () -> Void
    @State private var shift: CGFloat = 0

    private var direction: CGFloat { rtl ? 1 : -1 }

    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            content
                .offset(x: shift * direction)
                .gesture(TGReplyPan(enabled: enabled, direction: direction, changed: follow, ended: finish))
        } else {
            content
                .offset(x: shift * direction)
                .simultaneousGesture(DragGesture(minimumDistance: 14).onChanged { drag in
                    guard enabled, abs(drag.translation.width) > abs(drag.translation.height) * 1.2 || shift > 0 else { return }
                    follow(drag.translation.width)
                }.onEnded { _ in finish(true) })
        }
    }

    private func follow(_ width: CGFloat) {
        let next = min(90, max(0, width * direction))
        guard next != shift else { return }
        if next > 60 && shift <= 60 { TGHaptics.tap() }
        shift = next
    }

    private func finish(_ completed: Bool) {
        guard shift > 0 else { return }
        if completed && enabled && shift > 60 { reply() }
        withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.18)) { shift = 0 }
    }
}

/// The pan of the swipe to answer: it begins only when the finger goes sideways towards the message's start.
@available(iOS 18.0, *)
private struct TGReplyPan: UIGestureRecognizerRepresentable {
    let enabled: Bool
    let direction: CGFloat
    let changed: (CGFloat) -> Void
    let ended: (Bool) -> Void

    func makeCoordinator(converter: CoordinateSpaceConverter) -> Coordinator { Coordinator() }

    func makeUIGestureRecognizer(context: Context) -> UIPanGestureRecognizer {
        let pan = UIPanGestureRecognizer()
        pan.delegate = context.coordinator
        return pan
    }

    func updateUIGestureRecognizer(_ recognizer: UIPanGestureRecognizer, context: Context) {
        context.coordinator.enabled = enabled
        context.coordinator.direction = direction
    }

    func handleUIGestureRecognizerAction(_ recognizer: UIPanGestureRecognizer, context: Context) {
        switch recognizer.state {
        case .began, .changed: changed(recognizer.translation(in: recognizer.view).x)
        case .ended: ended(true)
        case .cancelled, .failed: ended(false)
        default: break
        }
    }

    @MainActor final class Coordinator: NSObject, UIGestureRecognizerDelegate {
        var enabled = true
        var direction: CGFloat = -1

        func gestureRecognizerShouldBegin(_ recognizer: UIGestureRecognizer) -> Bool {
            guard enabled, let pan = recognizer as? UIPanGestureRecognizer else { return false }
            let speed = pan.velocity(in: pan.view)
            return abs(speed.x) > abs(speed.y) * 1.2 && speed.x * direction > 0
        }
    }
}

/// A message as wide as what it holds, up to `fraction` of the row, at its start or its end
/// (app.css: `.bubbles .msg { max-width: 88% }` and align-self).
@available(iOS 17.0, *)
struct TGBubbleWidth: Layout {
    var fraction: CGFloat = 0.88
    var trailing = false

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard let child = subviews.first else { return .zero }
        let width = proposal.width ?? .infinity
        let size = child.sizeThatFits(ProposedViewSize(width: width.isFinite ? width * fraction : nil, height: nil))
        return CGSize(width: width.isFinite ? width : size.width, height: size.height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard let child = subviews.first else { return }
        child.place(at: CGPoint(x: trailing ? bounds.maxX : bounds.minX, y: bounds.minY),
                    anchor: trailing ? .topTrailing : .topLeading,
                    proposal: ProposedViewSize(width: bounds.width * fraction, height: nil))
    }
}

/// 4.3: «👁 Vista previa: no se marca como leído» over a chat opened from the list's «Vista previa»
/// (Web's strip); «Marcar como leído» ends the preview.
@available(iOS 17.0, *)
struct TGPreviewStrip: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var marking = false

    var body: some View {
        HStack(spacing: 10) {
            Text("👁 " + store.t("Preview: not marked as read"))
                .font(modern ? theme.font(.footnote) : theme.ems(0.9))
                .foregroundStyle(modern ? theme.secondary : theme.muted)
                .lineLimit(2)
                .frame(maxWidth: .infinity, alignment: .leading)
            Button(store.t("Mark as read")) {
                guard !marking else { return }
                marking = true
                Task { await conversation.endPreview(); marking = false }
            }
            .font(modern ? theme.font(.footnote, bold: true) : theme.ems(0.9))
            .foregroundStyle(theme.strong)
            .disabled(marking)
        }
        .padding(.horizontal, modern ? 14 : theme.emLength(0.7))
        .padding(.vertical, modern ? 8 : theme.emLength(0.45))
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
        .background(modern && theme.glassChat ? AnyShapeStyle(Color.clear) : AnyShapeStyle(theme.bar))
        .modifier(TGPreviewStripChrome(modern: modern))
    }
}

@available(iOS 17.0, *)
private struct TGPreviewStripChrome: ViewModifier {
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    func body(content: Content) -> some View {
        if modern { content.tgGlassIsland(theme) } else { content.tgSeparator(theme, style: "solid", color: theme.line) }
    }
}

@available(iOS 17.0, *)
extension View {
    func tgSwipeToReply(_ enabled: Bool = true, rtl: Bool, reply: @escaping () -> Void) -> some View {
        modifier(TGSwipeToReply(enabled: enabled, rtl: rtl, reply: reply))
    }

    /// Opens the conversation of `peer` while this screen shows it; closes it when the screen goes
    /// (its text stays as the draft), not while the chat's profile covers it.
    func tgConversation(_ conversation: TGConversation, peer: Int64, topic: TGForumTopic? = nil, covered: Bool = false) -> some View {
        modifier(TGConversationHold(conversation: conversation, target: "\(peer)/\(topic?.id ?? 0)", covered: covered) {
            conversation.open(peer, topic: topic)
        } close: {
            // A post's comments opened over the channel have its id until the core answers: they stay.
            if conversation.peer == peer, conversation.topic?.id == topic?.id, conversation.discussion == nil {
                conversation.close()
            }
        })
    }

    /// Phase 3j: the same for a channel post's comments (`source` is the channel).
    func tgComments(_ conversation: TGConversation, source: Int64, post: Int64, channel: String, covered: Bool = false) -> some View {
        modifier(TGConversationHold(conversation: conversation, target: "\(source)/comments/\(post)", covered: covered) {
            conversation.openComments(source, post: post, channel: channel)
        } close: {
            if conversation.discussion?.source == source, conversation.discussion?.post == post { conversation.close() }
        })
    }

    /// Opens a chat's conversation, a topic's, or a post's comments, as the screen shows.
    @ViewBuilder
    func tgConversation(_ conversation: TGConversation, peer: Int64, topic: TGForumTopic?, comments: Int64?, channel: String,
                        covered: Bool) -> some View {
        if let comments {
            tgComments(conversation, source: peer, post: comments, channel: channel, covered: covered)
        } else {
            tgConversation(conversation, peer: peer, topic: topic, covered: covered)
        }
    }

    /// iOS 18's zoom from the chat's photo in the header into its profile (a push before, or with
    /// «Desactivar todas las animaciones»).
    @ViewBuilder
    func tgZoomSource(_ id: Int64, in space: Namespace.ID, _ enabled: Bool, circle: CGFloat? = nil) -> some View {
        if #available(iOS 18.0, *), enabled {
            if let circle {
                matchedTransitionSource(id: id, in: space) { $0.clipShape(RoundedRectangle(cornerRadius: circle / 2)) }
            }
            else { matchedTransitionSource(id: id, in: space) }
        } else { self }
    }

    @ViewBuilder
    func tgZoom(_ id: Int64, in space: Namespace.ID, _ enabled: Bool) -> some View {
        if #available(iOS 18.0, *), enabled { navigationTransition(.zoom(sourceID: id, in: space)) } else { self }
    }
}

/// The composer's text kept with the conversation: replaced when the conversation says so (opening,
/// editing, after sending), the keyboard up when answering or editing.
@available(iOS 17.0, *)
struct TGComposerText: ViewModifier {
    @ObservedObject var conversation: TGConversation
    @Binding var text: String
    var focus: Binding<Bool>

    func body(content: Content) -> some View {
        content
            .onAppear { text = conversation.composerText }
            .onChange(of: conversation.composerRevision) { _, _ in text = conversation.composerText }
            .onChange(of: text) { _, value in conversation.edited(value) }
            .onChange(of: conversation.replyTo) { _, value in if value != nil { focus.wrappedValue = true } }
            .onChange(of: conversation.editing) { _, value in if value != nil { focus.wrappedValue = true } }
            .onChange(of: conversation.composerFocus) { _, _ in focus.wrappedValue = true }
    }
}

// MARK: «Clásico»

/// The open chat as the web draws it.
@available(iOS 17.0, *)
struct TGChatScreen: View {
    @Environment(\.tgWindowWide) private var wideWindows
    @ObservedObject var store: TGStore
    let chats: TGChatList
    /// 5.0.1: this chat's entry and «typing», not the whole list (see TGChatWatch).
    @StateObject private var watch: TGChatWatch
    let seed: TGChat
    /// Phase 3e: the forum topic shown instead of the chat itself.
    var topic: TGForumTopic?
    /// Phase 3j: the channel post whose comments are shown (`seed` is then the channel).
    var comments: Int64?
    @ObservedObject private var conversation: TGConversation
    @ObservedObject private var wallpapers: TGWallpapers
    @Environment(\.tgTheme) private var baseTheme
    private var theme: TGTheme { baseTheme.conversation(wallpapers.look.palette(chat.id, dark: baseTheme.dark)) }
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgNavigate) private var navigate
    @StateObject private var messageMenu = TGMessageMenuHost()
    @Environment(\.scenePhase) private var scenePhase
    /// Phase 3j: «Clear history», «Leave» or «Delete chat», asked before it happens.
    @State private var ending: TGEnding?
    @State private var profile = false
    @State private var viewer: TGViewerRequest?
    @State private var stickerPhoto: TGStickerRequest?
    /// Phase 3c: the selection's «Actions», the pinned messages' list and the question before deleting several.
    @State private var acting = false
    @State private var pinnedList = false
    @State private var deleting: Bool?
    /// Phase 3i: the header's «⋯» (app.js conversationMenu): «Buscar en el chat», the profile and the pinned messages.
    @State private var chatMenu = false
    /// What a sheet's choice does once the sheet has gone.
    @State private var then: (() -> Void)?
    @Namespace private var hero

    init(store: TGStore, chats: TGChatList, seed: TGChat, topic: TGForumTopic? = nil, comments: Int64? = nil) {
        self.store = store
        self.chats = chats
        _watch = StateObject(wrappedValue: TGChatWatch(chats, peer: seed.id))
        self.seed = seed
        self.topic = topic
        self.comments = comments
        conversation = store.conversation
        wallpapers = store.wallpapers
    }

    /// The chat as the list knows it (the channel, for a post's comments).
    private var whole: TGChat { watch.peer == seed.id ? watch.chat ?? seed : chats.chat(seed.id) ?? seed }
    /// The chat the messages are in: for a post's comments, its discussion group.
    private var chat: TGChat { comments == nil ? whole : conversation.discussionChat(whole) }
    private var mine: Bool { conversation.shows(seed.id, topic: topic, comments: comments) }
    /// The header's name: the topic's (as it is now), «Comments», or the chat's.
    private var heading: String {
        if comments != nil { return store.t("Comments") }
        if let topic { return (mine ? conversation.topic?.title : nil) ?? topic.title }
        return chat.isSelf ? store.t("Saved Messages") : chat.name
    }

    var body: some View {
        screen
            .environment(\.tgTheme, theme)
            .tint(theme.controlStrong)
            .modifier(TGChatAudioScope(store: store, revision: store.revision, active: mine && viewer == nil && stickerPhoto == nil))
            .fullScreenCover(item: $stickerPhoto) { request in
                TGPhotoEditor(store: store, sticker: request).environment(\.tgTheme, theme)
            }
            .fullScreenCover(item: $viewer) { request in
                TGViewer(store: store, request: request, jumpInChat: { id in
                    guard mine, conversation.peer == request.peer else { return }
                    await conversation.jump(id)
                }) { tgPresentViewer($viewer, nil) }
                .environment(\.tgTheme, theme)
            }
            .background { Color.clear.tgArticleReader(store, conversation, peer: chat.id, modern: false) }
            .background { Color.clear.tgMessageTools(store, conversation, modern: false) }
            .sheet(isPresented: $acting, onDismiss: run) { selectionSheet }
            .sheet(isPresented: $chatMenu, onDismiss: run) {
                TGScrollableChatMenu(title: heading) {
                    TGSheetItem(store.t("Buscar en el chat")) { choose { conversation.tool = .search("") } }
                    TGSheetItem(store.t("Profile")) { choose { profile = true } }
                    if !conversation.pinned.isEmpty {
                        TGSheetItem(store.t("Pinned messages")) { choose { pinnedList = true } }
                    }
                    // 4.3: «Scheduled messages» left «Enviar»'s sheet for the chat's own menu.
                    if chat.kind != "secret" {
                        TGSheetItem(store.t("Scheduled messages")) { choose { conversation.showScheduled(chat) } }
                    }
                    if comments == nil {
                        if topic == nil {
                            TGSheetItem(store.t("Add to folder")) {
                                let request = chats.request(.folders, peers: [chat.id])
                                choose { chats.present(request) }
                            }
                            TGSheetItem(store.t("Desconectar Apple TV")) {
                                let request = chats.request(.television(chat, nil), peers: [chat.id])
                                choose { Task { await chats.disconnectTV(request) } }
                            }
                        }
                        if chat.kind != "secret" {
                            TGSheetItem(store.t(topic == nil ? "Mostrar en Apple TV" : "Compartir con Apple TV")) {
                                let request = chats.request(.television(chat, topic), peers: [chat.id])
                                choose { chats.present(request) }
                            }
                        }
                    }
                    // Phase 3j (app.js conversationMenu): the linked discussion, then clearing, leaving or deleting it.
                    if topic == nil && comments == nil {
                        if chat.hasLink {
                            TGSheetItem(store.t("Debate vinculado")) {
                                choose { Task { if let linked = await chats.linkedDiscussion(chat) { navigate(.chat(linked)) } } }
                            }
                        }
                        // Phase 3k (app.js chatTools): a secret chat with this person, its key, or exporting it.
                        ForEach(store.chatTools(chat, inChat: true) { started in navigate(.chat(started)) }) { tool in
                            TGSheetItem(tool.title(modern: false)) { choose { Task { await tool.work() } } }
                        }
                        ForEach(store.endings(chat), id: \.ending.id) { item in
                            TGSheetItem(item.label, danger: true) { choose { ending = item.ending } }
                        }
                    }
                    TGSheetItem(store.t("Cancelar")) { chatMenu = false }
                }
            }
            .tgEndingQuestion(store, $ending, modern: false) { done in if !done.clear { dismiss() } }
            .sheet(isPresented: $pinnedList, onDismiss: run) {
                TGSheet(title: store.t("Pinned messages")) {
                    ScrollView {
                        VStack(spacing: 0) {
                            ForEach(conversation.pinned) { message in
                                TGSheetItem(message.quote, label: TGInlineLabel(store: store, text: message.quote.isEmpty ? "…" : String(message.quote.prefix(90)), emoji: message.emoji)) {
                                    choose { Task { await conversation.jump(message.id) } }
                                }
                            }
                        }
                    }
                    .frame(maxHeight: UIScreen.main.bounds.height * 0.5)
                    TGSheetItem(store.t("Cancelar")) { pinnedList = false }
                }
            }
            .sheet(isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } })) {
                let everyone = deleting ?? false
                TGSheet(title: store.t(everyone ? "Delete this message for everyone?" : "Delete this message for you?")
                        + " (\(conversation.selection?.count ?? 0))") {
                    TGSheetItem(store.t("Confirm"), danger: true) {
                        deleting = nil
                        Task { await conversation.deleteSelected(everyone: everyone) }
                    }
                    TGSheetItem(store.t("Cancelar")) { deleting = nil }
                }
            }
    }

    /// A sheet's choice: the sheet goes, then the choice happens.
    private func choose(_ action: @escaping () -> Void) {
        then = action
        acting = false
        pinnedList = false
        chatMenu = false
    }

    private func run() {
        let action = then
        then = nil
        action?()
    }

    /// «Selected: n»: the tools for the chosen messages (app.js selectionMenu).
    @ViewBuilder private var selectionSheet: some View {
        let chosen = conversation.selected
        TGSheet(title: store.t("Selected") + ": \(chosen.count)") {
            TGSheetItem(store.t("Select all")) { choose { conversation.selectAll() } }
            TGSheetItem(store.t("Copy text")) {
                choose {
                    UIPasteboard.general.string = conversation.transcript(chosen, chat: chat)
                    store.toast = store.t("Copiado.")
                    conversation.clearSelection()
                }
            }
            if chat.forwards(chosen) {
                TGSheetItem(store.t("Forward message")) {
                    choose {
                        store.sharing.show(.messages(peer: chat.id, ids: chosen.map(\.id)))
                        conversation.clearSelection()
                    }
                }
                TGSheetItem(store.t("Save to Saved Messages")) {
                    choose {
                        Task { if await conversation.saveToSaved(chosen.map(\.id)) { conversation.clearSelection() } }
                    }
                }
            }
            if chat.deletesForMe { TGSheetItem(store.t("Delete for me"), danger: true) { choose { deleting = false } } }
            if chosen.allSatisfy({ chat.deletesForEveryone($0) }) {
                TGSheetItem(store.t("Delete for everyone"), danger: true) { choose { deleting = true } }
            }
            TGSheetItem(store.t("Cancelar")) { acting = false }
        }
    }

    /// `.selection-bar`: how many, «Select all», «Actions» and «x».
    private func selectionBar(_ chosen: Set<Int64>) -> some View {
        TGFlow(spacing: theme.emLength(0.3)) {
            Text(store.t("Selected") + ": \(chosen.count)").font(theme.ems(0.9)).foregroundStyle(theme.text)
                .frame(minHeight: theme.emLength(2.2))
            TGButton(store.t("Select all")) { conversation.selectAll() }
            TGButton(store.t("Actions"), primary: true) { acting = true }
            TGSymbolButton("x", label: store.t("Cancelar")) { conversation.clearSelection() }
        }
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.4))
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.bar)
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    /// `.pinned`: «📌 Pinned messages (2): the latest one»; a tap goes to it, or lists them when there are several.
    private func pinnedBar(_ latest: TGMessage) -> some View {
        let count = conversation.pinned.count
        return Button {
            if count > 1 { pinnedList = true } else { Task { await conversation.jump(latest.id) } }
        } label: {
            // Phase 4b: like the system's bars it stops growing at the largest standard text size (with the
            // accessibility sizes it took a third of the screen); held, it shows its words large.
            TGStandardSize { theme in
                TGInlineLabel(store: store, text: String(latest.quote.prefix(120)), emoji: latest.emoji,
                              prefix: Text("📌 " + store.t("Pinned messages") + (count > 1 ? " (\(count))" : "") + ": ").foregroundStyle(theme.muted))
                    .foregroundStyle(theme.text)
                    .font(theme.ems(0.9)).lineLimit(2)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, theme.emLength(0.7))
                    .padding(.vertical, theme.emLength(0.45))
                    .contentShape(Rectangle())
            }
            .accessibilityShowsLargeContentViewer { Text(store.t("Pinned messages") + ": " + latest.quote) }
        }
        .buttonStyle(TGItemPressStyle())
        .background(theme.bar)
        .tgSeparator(theme, style: "solid", color: theme.line)
        .accessibilityHint(store.t("Go to message"))
    }

    /// The chat's photos and videos in the viewer, from `message`; older pages load at the start.
    /// Phase 3h: a sticker opens its whole pack instead (app.js mediaNode).
    private func view(_ message: TGMessage) {
        if message.kind == "sticker", let sticker = message.stickerID {
            conversation.tool = .pack(id: sticker, custom: false)
            return
        }
        let conversation = conversation
        var reply: (@MainActor (TGMessage) -> Void)?
        if conversation.canWrite { reply = { (picture: TGMessage) in conversation.reply(picture.id) } }
        tgPresentViewer($viewer, TGViewerRequest(peer: chat.id, title: heading,
                                                 selected: message, items: { conversation.messages },
                                                 more: { await conversation.older(); return !conversation.reachedStart },
                                                 reply: reply))
    }

    @ViewBuilder private var screen: some View {
        let typing = comments == nil && watch.typing
        // In a topic, under its name: the group's; in a post's comments, the channel's.
        let status = comments != nil ? whole.name : topic != nil ? chat.name : typing ? store.t("Typing…")
            : mine && !conversation.status.isEmpty ? conversation.status : chat.online ? store.t("Online") : nil
        VStack(spacing: 0) {
            TGBar {
                TGSymbolButton("<", label: store.t("Volver")) { dismiss() }
                Button { profile = true } label: {
                    TGBarTitle(text: heading, sub: status, subColor: typing && topic == nil ? theme.strong : nil,
                               label: topic == nil && comments == nil ? TGInlineLabel(store: store, text: heading, emoji: chat.nameEmoji, status: chat.emojiStatus) : nil,
                               titleColor: topic == nil && comments == nil && !chat.isSelf ? chat.peerStyle.nameColor(dark: theme.dark) : nil) {
                        if let topic {
                            TGTopicIcon(store: store, topic: (mine ? conversation.topic : nil) ?? topic, size: theme.emLength(2.1), square: true)
                        } else {
                            TGChatAvatar(store: store, chat: whole, size: theme.emLength(2.1))
                                .tgZoomSource(whole.id, in: hero, !theme.reduceMotion)
                        }
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityHint(store.t("Profile"))
                Spacer(minLength: 0)
                if wideWindows, comments == nil {
                    TGSymbolButton("⧉", label: store.t("Open chat in new window")) { Task { await store.windows.open(whole) } }
                }
                // Phase 3k: a secret chat's key and timer (app.js «🔒» in the header).
                if whole.kind == "secret" && comments == nil {
                    TGSymbolButton("🔒", label: store.t("Clave de cifrado y autodestrucción")) { Task { await store.secrets.show(whole) } }
                }
                if mine { TGSymbolButton("⋯", label: store.t("More options")) { chatMenu = true } }
            }
            if mine, conversation.preview { TGPreviewStrip(store: store, conversation: conversation, modern: false) }
            if mine, let latest = conversation.pinned.first { pinnedBar(latest) }
            if mine, let chosen = conversation.selection { selectionBar(chosen) }
            Group {
                if !mine || (conversation.loading && conversation.messages.isEmpty) {
                    TGEmpty(text: store.t("Cargando..."), busy: true).frame(maxHeight: .infinity)
                } else if conversation.rowsEmpty {
                    TGEmpty(text: store.t("No hay mensajes en este chat.")).frame(maxHeight: .infinity)
                } else {
                    TGConversationList(conversation: conversation, spacing: theme.emLength(0.45),
                                       padding: EdgeInsets(top: 8, leading: 8, bottom: 8, trailing: 8)) { line in
                        switch line {
                        case .message(let message):
                            if let chosen = conversation.selection {
                                // While choosing: «☐ » / «☑ » before each message, and a tap chooses it.
                                let picked = message.albumIDs.allSatisfy(chosen.contains)
                                let shown = message.albumCarrier
                                HStack(alignment: .top, spacing: 0) {
                                    if !message.service {
                                        Text(picked ? "☑ " : "☐ ").font(theme.ems(1.1)).foregroundStyle(picked ? theme.strong : theme.muted)
                                    }
                                    TGChatMessageView(store: store, chat: chat, message: message,
                                                      replied: conversation.message(message.replyTo),
                                                      translation: conversation.translation(shown),
                                                      showsOriginal: conversation.originals.contains(shown.id),
                                                      picked: chosen, pick: { conversation.toggleSelected([$0]) })
                                        .allowsHitTesting(message.visualAlbum)
                                }
                                .background(picked ? theme.selected : .clear)
                                .contentShape(Rectangle())
                                .onTapGesture { conversation.toggleSelected(message.albumIDs) }
                                .accessibilityAddTraits(picked ? [.isButton, .isSelected] : .isButton)
                            } else {
                                let shown = message.albumCarrier
                                TGChatMessageView(store: store, chat: chat, message: message, replied: conversation.message(message.replyTo),
                                                  translation: conversation.translation(shown),
                                                  showsOriginal: conversation.originals.contains(shown.id),
                                                  menu: { messageMenu.open(message.id) },
                                                  quickReact: { react(message, conversation.doubleTapReaction) },
                                                  react: { react(message, $0) }, view: { view(message) }, viewItem: { view($0) },
                                                  jump: { if let id = message.replyTo { Task { await conversation.jump(id) } } })
                                    .equatable()
                                    .environment(\.tgMenuLink, TGMenuLink(host: messageMenu, id: message.id, modern: false) {
                                        let commands = TGMenuCommands(store: store, conversation: conversation, chat: chat) {
                                            stickerPhoto = $0
                                        }
                                        return TGMenuContent(store: store, conversation: conversation, chat: chat,
                                                             message: message, actions: commands.actions(message))
                                    })
                                    .tgSwipeToReply(!message.service, rtl: store.rtl) { conversation.reply(message.id) }
                                    .accessibilityActions {
                                        if !message.service {
                                            Button(store.t("Responder")) { conversation.reply(message.id) }
                                        }
                                    }
                            }
                        case .pending(let pending):
                            TGPendingView(store: store, conversation: conversation, pending: pending)
                        }
                    }
                    .overlay(alignment: .bottomTrailing) {
                        // After going to an old message: back to the newest ones (`.down`).
                        if conversation.detached {
                            TGButton("v", label: store.t("Bajar")) { Task { await conversation.latest() } }
                                .background(theme.bar)
                                .padding(theme.emLength(0.6))
                        }
                    }
                }
            }
            .frame(maxHeight: .infinity)
            if mine {
                if conversation.canJoin, conversation.topic == nil {
                    TGJoinBar(store: store, conversation: conversation, modern: false)
                } else if conversation.canWrite {
                    TGChatComposer(store: store, chat: chat, conversation: conversation, menu: messageMenu)
                } else {
                    // forums.js: a closed topic, or one that is gone, cannot be written to.
                    Text(store.t(conversation.topicGone ? "This topic is no longer available." : "No puedes enviar mensajes a este tema"))
                        .font(theme.ems(0.9)).foregroundStyle(theme.muted)
                        .frame(maxWidth: .infinity)
                        .padding(theme.emLength(0.8))
                        .background(theme.bar)
                        .tgSeparator(theme, style: "solid", color: theme.line)
                }
            }
        }
        // Phase 3l: the chat's own background (or the interface's picture).
        .background { ZStack { theme.background; TGChatBackdropView(store: store, wallpapers: store.wallpapers, peer: chat.id) }.ignoresSafeArea() }
        .toolbar(.hidden, for: .navigationBar)
        .onChange(of: seed.id) { _, peer in watch.follow(peer) }
        .tgConversation(conversation, peer: seed.id, topic: topic, comments: comments, channel: whole.name,
                        covered: profile || viewer != nil || stickerPhoto != nil)
        .navigationDestination(isPresented: $profile) {
            TGProfileScreen(store: store, chats: chats, seed: whole, fromChat: true).tgZoom(whole.id, in: hero, !theme.reduceMotion)
        }
        .onDisappear { messageMenu.dismiss() }
        .onChange(of: store.locked) { if store.locked { messageMenu.dismiss() } }
        .onChange(of: conversation.peer) { messageMenu.dismiss() }
        .onChange(of: store.revision) { messageMenu.dismiss() }
        .onChange(of: scenePhase) { _, phase in if phase != .active { messageMenu.dismiss() } }
    }

    private func react(_ message: TGMessage, _ value: String?) {
        guard let value else { return }
        // 4.3: a reaction to an album goes to the message that carries its reactions.
        Task { await conversation.react(message.albumReactor.id, value) }
    }
}

extension TGChat {
    /// What a message's row reads of its chat: who wrote it, the colours and the kind of chat. Its unread count,
    /// preview, date, draft and status change all the time and redrew every message with them.
    func drawsMessagesAs(_ other: TGChat) -> Bool {
        id == other.id && name == other.name && kind == other.kind && peerStyle == other.peerStyle
    }
}

/// A message (`.msg`), as app.js's messageNode draws it.
@available(iOS 17.0, *)
struct TGChatMessageView: View, Equatable {
    // Used only on interactive rows within the same conversation. Actions use
    // the live conversation and store. Their observed and environment values
    // still invalidate the row directly, even when its messages didn't change.
    nonisolated static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.message == rhs.message && lhs.replied == rhs.replied && lhs.chat.drawsMessagesAs(rhs.chat)
            && lhs.translation == rhs.translation && lhs.showsOriginal == rhs.showsOriginal
    }

    @ObservedObject var store: TGStore
    let chat: TGChat
    let message: TGMessage
    let replied: TGMessage?
    /// Phase 3l: its words' translation while the chat is translated, and «Mostrar original» (the album's text).
    var translation: TGTranslation?
    var showsOriginal = false
    var menu: (() -> Void)?
    var quickReact: () -> Void = {}
    var react: (String) -> Void = { _ in }
    /// Opens the photo or video in the viewer.
    var view: (() -> Void)?
    /// 4.3: opens one picture of an album in the viewer.
    var viewItem: ((TGMessage) -> Void)?
    /// 4.3: while choosing messages, the chosen ones; an album's pictures can then be chosen one by one.
    var picked: Set<Int64>?
    var pick: ((Int64) -> Void)?
    /// Goes to the message this one answers.
    var jump: (() -> Void)?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if message.service {
            VStack(spacing: 0) {
                Text(message.text).font(theme.ems(0.85)).foregroundStyle(theme.muted).multilineTextAlignment(.center)
                // Phase 3s: a conference invitation (a service message from Telegram) can be joined from here.
                if message.kind == "conference", store.calls.groupAvailable {
                    TGConferenceButton(store: store, peer: chat.id, message: message, modern: false)
                }
            }
            .tgMenuTarget()
            .onLongPressGesture { menu?() }
            .tgSecondaryClick { menu?() }
            .frame(maxWidth: .infinity).padding(.vertical, theme.emLength(0.2))
        } else {
            if theme.bubbles {
                TGBubbleWidth(fraction: 0.88, trailing: message.out) { bubble }
            } else {
                bubble.frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private var bubble: some View {
        // The chosen bubble colour's ink for the text, who and time (app.js: --bubble-in-ink, --bubble-out-ink).
        let author = store.peerPalette.apply(message.authorStyle(in: chat))
        let ink = theme.bubbles && !message.round ? theme.bubbleInk(out: message.out) : nil
        let shape = RoundedRectangle(cornerRadius: theme.bubbleRadius, style: .continuous)
        let fill = (message.out ? theme.bubbleOut : theme.bubbleIn) ?? (message.out ? theme.selected : theme.panel)
        // 4.3: an album's text and reactions are those of one of its messages (TGMessage.albumCarrier).
        let shown = message.albumCarrier
        let reactions = message.albumReactor.reactions
        return VStack(alignment: .trailing, spacing: theme.emLength(0.15)) {
          VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
            HStack(spacing: theme.emLength(0.6)) {
                Text(message.who(store, chat)).font(theme.ems(0.82, bold: true))
                    .foregroundStyle(author.nameColor(dark: theme.dark) ?? ink ?? theme.strong).tgReadableLines()
                // With «Burbujas» the time goes to the footer (app.css: .bubbles .header-clock).
                if !theme.bubbles { Text(message.time).font(theme.ems(0.82)).foregroundStyle(ink ?? theme.muted) }
            }
            if message.forwarded != nil {
                Text("» " + store.t("reenviado")).font(theme.ems(0.8)).foregroundStyle(ink ?? theme.muted)
            }
            if message.replyTo != nil {
                TGReplyPreview(store: store, chat: chat, original: replied, reply: message,
                               modern: false, fallback: ink ?? theme.strong, quiet: ink ?? theme.muted, jump: jump)
            }
            if message.round {
                TGNoteBubble(store: store, peer: chat.id, message: message)
                if message.transcriptOpen {
                    TGTranscript(store: store, message: message, ink: ink ?? theme.text, modern: false)
                }
            } else if message.visualAlbum {
                TGAlbumGrid(store: store, peer: chat.id, items: message.albumItems, side: theme.emLength(22),
                            radius: theme.bubbles ? max(0, theme.bubbleRadius - 4) : 0, border: theme.line,
                            fill: theme.panel, ink: ink ?? theme.muted, open: { viewItem?($0) }, hold: menu,
                            picked: picked, pick: pick)
                    .padding(.vertical, theme.emLength(0.3))
            } else if message.visual {
                TGMediaPreview(store: store, peer: chat.id, message: message,
                               side: theme.emLength(message.kind == "sticker" ? 9 : 22),
                               shape: AnyShape(RoundedRectangle(cornerRadius: theme.bubbles ? max(0, theme.bubbleRadius - 4) : 0,
                                                                style: .continuous)),
                               border: theme.line, fill: theme.panel, ink: ink ?? theme.muted)
                    .padding(.vertical, theme.emLength(0.3))
                    // Its tap would keep the row's long press from starting: the picture opens the menu too.
                    .tgTapHold(tap: { if message.viewable || message.stickerID != nil { view?() } }, hold: menu)
                    .accessibilityAddTraits(message.viewable || message.stickerID != nil ? .isButton : [])
            }
            if !message.albumItems.isEmpty && !message.visualAlbum {
                TGAlbumFiles(items: message.albumItems) { item in
                    if item.fileBox { TGFileBox(store: store, peer: chat.id, message: item, ink: ink) }
                }
            } else if message.fileBox {
                TGFileBox(store: store, peer: chat.id, message: message, ink: ink)
            }
            // A poll is drawn instead of its text (app.js: !message.poll).
            if let poll = message.poll {
                TGPollBox(store: store, peer: chat.id, message: message, poll: poll, modern: false, ink: ink,
                          quiet: ink?.opacity(0.75))
            } else if !store.asciiText, shown.emoji.isEmpty, shown.formats.isEmpty, shown.body.tgSingleEmoji, translation == nil {
                TGReactionEmoji(store: store, value: shown.body, font: .largeTitle, side: 48)
                    .frame(width: 48, height: 48)
            } else if !shown.body.isEmpty {
                // Phase 3i: its formatting, links and quotes.
                // Phase 3l: or its translation, while the chat is translated.
                TGMessageBody(store: store, conversation: store.conversation, message: shown, translation: translation,
                              original: showsOriginal, font: theme.messageFont, ink: ink ?? theme.text,
                              linkColor: theme.chatLink(out: message.out, fallback: ink ?? theme.strong), quiet: ink?.opacity(0.75) ?? theme.muted, modern: false, quoteStyle: author)
                    .textSelection(.disabled)
            }
            if let page = message.webpage {
                TGLinkPreviewCard(store: store, chat: chat, message: message, page: page, author: author,
                                  modern: false, fallback: ink ?? theme.strong, ink: ink ?? theme.text)
            }
            // Phase 3j: a bot's buttons, and a channel post's comments.
            if !message.keyboard.isEmpty { TGBotKeyboard(store: store, message: message, modern: false, ink: ink) }
            if message.kind == "article" { TGArticleButton(store: store, message: message, modern: false, ink: ink) }
            if message.kind == "conference", store.calls.groupAvailable {
                TGConferenceButton(store: store, peer: chat.id, message: message, modern: false, ink: ink)
            }
            if message.comments != nil { TGCommentsButton(store: store, chat: chat, message: message, modern: false, ink: ink) }
            if !reactions.isEmpty {
                TGReactionsRow(store: store, reactions: reactions, react: react) { value in
                    store.conversation.showReactors(message.albumReactor, value: value)
                }
            }
          }
          .frame(maxWidth: theme.bubbles ? nil : .infinity, alignment: .leading)
            let said = [message.edited ? store.t("editado") : nil, theme.bubbles ? message.time : nil].compactMap { $0 }
            let footer = said + [message.out ? (message.read ? "✓✓" : "✓") : nil].compactMap { $0 }
            if !footer.isEmpty {
                // Phase 4b: a screen reader does not read the ticks as marks (the menu has the read time).
                Text(footer.joined(separator: " ")).font(theme.ems(0.78))
                    .foregroundStyle(message.out ? theme.chatLink(out: true, fallback: ink ?? theme.muted) : ink ?? theme.muted)
                    .accessibilityLabel(said.joined(separator: " "))
                    .accessibilityHidden(said.isEmpty)
            }
        }
        .padding(.horizontal, theme.emLength(0.45))
        .padding(.vertical, theme.emLength(0.35))
        .frame(maxWidth: theme.bubbles ? nil : .infinity, alignment: .leading)
        .tgChatBubble(theme, out: message.out && !message.round, fill: theme.bubbles && !message.round ? fill : .clear, shape: shape)
        .overlay { if theme.bubbles && !message.round { shape.stroke(theme.line, lineWidth: 1) } }
        .overlay(alignment: .leading) { if message.out && !theme.bubbles && !message.round { Rectangle().fill(theme.line).frame(width: 2) } }
        .tgMenuTarget()
        .contentShape(Rectangle())
        .onTapGesture(count: 2, perform: quickReact)
        .onLongPressGesture(minimumDuration: 0.45) {
            guard let menu else { return }
            TGHaptics.tap()
            TGAlbumTile.pressed = nil  // pressed outside the album's pictures
            menu()
        }
        .tgSecondaryClick {
            TGAlbumTile.pressed = nil
            menu?()
        }
        // A poll's answers, «Read article», a bot's buttons and «Comments» stay buttons of their own.
        .accessibilityElement(children: message.ownButtons ? .contain : .combine)
        .accessibilityActions {
            if let menu { Button(store.t("More options"), action: menu) }
            Button(store.t("React"), action: quickReact)
        }
    }
}

/// The reactions under a message: «👍 2», mine framed; a tap toggles it.
@available(iOS 17.0, *)
struct TGReactionsRow: View {
    @ObservedObject var store: TGStore
    let reactions: [TGReaction]
    let react: (String) -> Void
    /// 4.3 (point 10): a long press on a reaction lists who reacted.
    var hold: ((String) -> Void)?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: theme.emLength(0.3)) {
                ForEach(reactions, id: \.value) { reaction in
                    // A tap toggles it; a long press lists who reacted (a button would also toggle it on release).
                    HStack(spacing: theme.emLength(0.2)) {
                        TGReactionEmoji(store: store, value: reaction.value, font: theme.ems(0.85), side: theme.emLength(1.1))
                        Text("\(reaction.count)")
                    }
                    .font(theme.ems(0.85))
                    .foregroundStyle(reaction.chosen ? theme.strong : theme.text)
                    .padding(.horizontal, theme.emLength(0.35)).padding(.vertical, theme.emLength(0.1))
                    .overlay(theme.buttonShape.stroke(reaction.chosen ? theme.strong : theme.line, lineWidth: 1))
                    .contentShape(Rectangle())
                    .onTapGesture { react(reaction.value) }
                    .onLongPressGesture(minimumDuration: 0.45) {
                        TGHaptics.tap()
                        hold?(reaction.value)
                    }
                    .accessibilityElement(children: .combine)
                    .accessibilityAddTraits(reaction.chosen ? [.isButton, .isSelected] : .isButton)
                    .accessibilityAction { react(reaction.value) }
                    .accessibilityAction(named: store.t("Reactions")) { hold?(reaction.value) }
                }
            }
        }
    }
}

/// A message on its way: «◷ text», or «⚠ text» when it failed; under it its time and «Pendiente de envio» or
/// «No enviado» and why, and, unless it is going right now, «[ Reintentar ]», «[ Editar ]» and «[ Eliminar ]»
/// (app.js drawOutbox).
@available(iOS 17.0, *)
struct TGPendingView: View {
    @ObservedObject var store: TGStore
    let conversation: TGConversation
    let pending: TGPending
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .trailing, spacing: theme.emLength(0.2)) {
            Text((pending.failed ? "⚠ " : "◷ ") + (pending.files ? "📎 " : "") + pending.text).font(theme.messageFont)
                .foregroundStyle(pending.failed ? theme.danger : theme.muted)
            Text(pending.note(store)).font(theme.ems(0.8)).foregroundStyle(pending.failed ? theme.danger : theme.muted)
            if pending.settled {
                HStack(spacing: theme.emLength(0.3)) {
                    if pending.failed {
                        TGButton(store.t("Reintentar")) { Task { await conversation.retryPending(pending.key) } }
                    }
                    if !pending.files { TGButton(store.t("Editar")) { conversation.tool = .editPending(pending) } }
                    TGButton(store.t("Eliminar"), danger: true) { Task { await conversation.removePending(pending.key) } }
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .trailing)
        .padding(.horizontal, theme.emLength(0.45))
    }
}

extension TGPending {
    /// «12:30 · No enviado: why» or «12:30 · Pendiente de envio» (app.js drawOutbox).
    @available(iOS 17.0, *)
    @MainActor
    func note(_ store: TGStore) -> String {
        let clock = created.map { seconds -> String in
            Self.clock(store.language).string(from: Date(timeIntervalSince1970: seconds)) + " · "
        } ?? ""
        return clock + (failed ? store.t("No enviado") + (error.isEmpty ? "" : ": " + error) : store.t("Pendiente de envio"))
    }

    /// One formatter per language: a new one for each row and each drawing was most of the row's cost.
    @MainActor private static var clocks: [String: DateFormatter] = [:]

    @available(iOS 17.0, *)
    @MainActor
    private static func clock(_ language: String) -> DateFormatter {
        if let known = clocks[language] { return known }
        let formatter = DateFormatter()
        formatter.locale = TGJoined.locale(language)
        formatter.dateStyle = .none
        formatter.timeStyle = .short
        clocks[language] = formatter
        return formatter
    }
}

/// Keep the disclosure control visible even on narrow split screens.
@available(iOS 17.0, *)
struct TGQuickReactions: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let message: TGMessage
    let modern: Bool
    let expand: Bool
    let choose: (String) -> Void
    let more: () -> Void
    @State private var allowed: [String]?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        GeometryReader { proxy in
            let count = max(1, Int(proxy.size.width / 38) - (expand ? 1 : 0))
            let values = Array((allowed ?? conversation.reactionChoices).prefix(min(7, count)))
            HStack(spacing: 0) {
                ForEach(values, id: \.self) { value in
                    let chosen = message.reactions.contains { $0.value == value && $0.chosen }
                    Button { choose(value) } label: {
                        TGReactionEmoji(store: store, value: value, font: .system(size: 26), side: 29)
                            .frame(maxWidth: .infinity, minHeight: 44)
                            .background(chosen ? theme.strong.opacity(0.22) : .clear, in: Circle())
                            .contentShape(Rectangle())
                    }
                    .accessibilityAddTraits(chosen ? .isSelected : [])
                }
                if expand {
                    Button(action: more) {
                        Image(systemName: "chevron.down").font(.body.bold())
                            .frame(width: 32, height: 32).background(.primary.opacity(0.13), in: Circle())
                            .frame(maxWidth: .infinity, minHeight: 44).contentShape(Rectangle())
                    }
                    .accessibilityLabel(store.t("Reactions"))
                }
            }
            .buttonStyle(.plain)
        }
        .frame(height: 44)
        .padding(4)
        .task(id: message.id) {
            if expand { allowed = await conversation.quickReactions(message) }
        }
        .modifier(TGReactionsBackground(modern: modern, panel: theme.panel))
    }
}

/// 4.3 (point 29): Moderno's reactions bar is the system's own Liquid Glass from iOS 26 (a material before it);
/// Clásico keeps the theme's panel.
@available(iOS 17.0, *)
private struct TGReactionsBackground: ViewModifier {
    let modern: Bool
    let panel: Color

    func body(content: Content) -> some View {
        if modern, #available(iOS 26.0, *) {
            content.glassEffect(.regular.interactive(), in: Capsule())
        } else {
            content.background(modern ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(panel), in: Capsule())
        }
    }
}

/// The composer (`.composer`): what it answers or edits, then the field and «>».
@available(iOS 17.0, *)
struct TGChatComposer: View {
    @ObservedObject var store: TGStore
    let chat: TGChat
    @ObservedObject var conversation: TGConversation
    let menu: TGMessageMenuHost
    @Environment(\.tgTheme) private var theme
    @State private var text = ""
    @State private var focused = false
    /// Phase 3d: «Adjuntar»'s sheet, what it chose (raised once the sheet has gone) and the picker that is up.
    @State private var attachMenu = false
    @State private var chosen: TGAttachKind?
    @State private var attaching: TGAttachKind?
    /// Phase 3f: holding «>» (app.js sendButton: without sound, for later, the messages for later).
    @State private var sending: TGSendSheet?
    @State private var held = false
    /// Phase 3i: the chosen words (iOS 18) and where the format bar puts the cursor.
    @State private var choice: TGComposerChoice?
    @State private var showWriter = false
    @State private var caret: Int?
    @Environment(\.dynamicTypeSize) private var typeSize

    /// «+» and «☺» (not while editing).
    @ViewBuilder private var tools: some View {
        if conversation.composesAttachments {
            TGSymbolButton("+", label: store.t("Adjuntar")) { attachMenu = true }
                .disabled(conversation.attachmentRoom == 0)
                .modifier(TGAIWriterAccess(store: store, conversation: conversation, chat: chat, modern: false, visible: showWriter))
            // Phase 3h: stickers and custom emoji (app.js stickerPicker, custom emoji first).
            TGSymbolButton("☺", label: store.t("Custom emoji") + " / " + store.t("Stickers")) {
                if !theme.closePicker { focused = false }
                conversation.tool = .stickers(custom: true, reactTo: nil)
            }
        }
    }

    /// The field, up to six lines.
    private var field: some View {
        TGComposerField(text: menu.draft($text), choice: $choice, caret: $caret, prompt: TGPrompt(store.t("Escribe un mensaje"), theme),
                        focus: $focused, store: store, emoji: conversation.visibleEmoji(in: text))
            .lineLimit(1...6)
            .modifier(TGAIWriterMeasure(visible: $showWriter))
            .textInputAutocapitalization(.sentences)
            .autocorrectionDisabled(false)
            .font(theme.ems(1))
            .foregroundStyle(theme.text)
            .tint(theme.text)
            .padding(.horizontal, theme.emLength(0.6))
            .padding(.vertical, theme.emLength(0.45))
            .frame(minHeight: theme.presentation.buttonHeight)
            .background(theme.fill(theme.panel), in: theme.buttonShape)
            .overlay(theme.buttonShape.stroke(focused ? theme.text : theme.line, lineWidth: 1)
                .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.18), value: focused))
            .accessibilityLabel(store.t("Escribe un mensaje"))
    }

    /// «>»: a tap sends, a hold offers the other ways (without sound, for later).
    @ViewBuilder private var send: some View {
        if conversation.editing == nil && conversation.attachments.isEmpty && text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            TGNoteControl(store: store, modern: false, secret: chat.kind == "secret") { attaching = .voice }
                .disabled(conversation.uploading > 0)
        } else {
            submitButton
        }
    }

    private var submitButton: some View {
        TGButton(conversation.editing == nil ? ">" : "✓", primary: true, label: store.t(conversation.editing == nil ? "Enviar" : "Save")) {
            // The hold already opened its choices: letting go does not send as well.
            if held { held = false } else { Task { await conversation.submit() } }
        }
        .opacity(conversation.canSubmit ? 1 : 0.45)
        .simultaneousGesture(LongPressGesture(minimumDuration: 0.55).onEnded { _ in
            guard !conversation.sendChoices(chat).isEmpty else { return }
            held = true
            TGHaptics.tap()
            sending = .options
        })
        .accessibilityActions {
            if !conversation.sendChoices(chat).isEmpty {
                Button(store.t("More options")) { sending = .options }
            }
        }
    }

    var body: some View {
        let target = conversation.message(conversation.editing ?? conversation.replyTo)
        VStack(spacing: theme.emLength(0.3)) {
            if conversation.composesAttachments { TGAttachmentsBar(store: store, conversation: conversation) }
            TGComposerPreview(store: store, conversation: conversation, modern: false)
            if chat.kind == "bot", conversation.editing == nil { TGMiniAppMenu(store: store, chat: chat) }
            if let target {
                HStack {
                    TGReplyTarget(store: store, chat: chat, target: target, editing: conversation.editing != nil, modern: false)
                    TGSymbolButton("×", label: store.t("Cancelar")) {
                        if conversation.editing != nil { conversation.cancelEditing() } else { conversation.reply(nil) }
                    }
                }
                // Only this line fades: animating the whole composer fought the keyboard rising with it.
                .transition(.opacity.animation(theme.spring))
            }
            // Phase 4b: with the accessibility text sizes the field takes the whole width and its buttons go under it,
            // as large as a bar's at most («Es…» and a «[ > ]» in two lines left no room to write).
            if typeSize.isAccessibilitySize {
                VStack(alignment: .leading, spacing: theme.emLength(0.3)) {
                    field
                    HStack(alignment: .bottom, spacing: theme.emLength(0.3)) {
                        tools
                        Spacer(minLength: 0)
                        send
                    }
                    .dynamicTypeSize(...DynamicTypeSize.accessibility1)
                }
            } else {
                HStack(alignment: .bottom, spacing: theme.emLength(0.3)) {
                    tools
                    field
                    send
                }
            }
            // Phase 3i: the format bar, under the field (the system's menu goes over the chosen words).
            TGFormatBar(store: store, conversation: conversation, choice: choice, modern: false, focused: focused) { caret = $0 }
        }
        .padding(theme.emLength(0.4))
        .tgTopLine(theme.line)
        .modifier(TGComposerText(conversation: conversation, text: $text, focus: $focused))
        .modifier(TGKeyboardDismiss(store: store, focused: $focused, modern: false))
        .sheet(isPresented: $attachMenu, onDismiss: {
            // Two presentations cannot rise at once: the picker comes when this sheet has gone.
            attaching = chosen
            chosen = nil
        }) {
            TGSheet(title: store.t("Adjuntar")) {
                ForEach(TGAttachKind.offered(store, chat)) { kind in
                    TGSheetItem(kind.label(store)) {
                        chosen = kind
                        attachMenu = false
                    }
                }
                TGSheetItem(store.t("Cancelar")) { attachMenu = false }
            }
        }
        .tgAttachPickers(store, conversation, kind: $attaching, modern: false)
        .background { Color.clear.tgSendSheets(store, conversation, chat: chat, modern: false, sheet: $sending) }
    }
}

/// A file, song or voice message in the chat (app.js fileNode): its name and size (or the song, or
/// «Voice message · 0:08») and «[Open] [Save] [Share]», which fetch it once through the downloads.
@available(iOS 17.0, *)
struct TGFileBox: View {
    @ObservedObject var store: TGStore
    let peer: Int64
    let message: TGMessage
    var ink: Color?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.3)) {
            if message.kind == "audio" {
                TGChatAudioControls(store: store, peer: peer, message: message, ink: ink ?? theme.text, modern: false)
            }
            Text(message.fileLabel(store)).font(theme.ems(0.9)).foregroundStyle(ink ?? theme.text).lineLimit(2)
            HStack(spacing: theme.emLength(0.3)) {
                TGButton(store.t("Open")) { fetch("file") }
                TGButton(store.t("Save")) { fetch("save") }
                TGButton(store.t("Share")) { fetch("share") }
            }
        }
        .padding(theme.emLength(0.4))
        .overlay(Rectangle().stroke(theme.line, style: StrokeStyle(lineWidth: 1, dash: [4, 3])))
        .padding(.vertical, theme.emLength(0.2))
    }

    private func fetch(_ action: String) {
        TGHaptics.tap()
        Task { await store.downloads.start(peer: peer, message: message, action: action) }
    }
}

@available(iOS 17.0, *)
extension TGMessage {
    /// A file or a song drawn as a box with its actions (not a picture, not a service line).
    var fileBox: Bool { !visual && !service && ["file", "audio"].contains(kind ?? "") }

    /// It carries buttons of its own (a poll's answers, «Read article», a bot's buttons, «Comments»):
    /// for VoiceOver they stay apart from the message.
    var ownButtons: Bool { round || webpage != nil || poll != nil || kind == "article" || kind == "conference" || !keyboard.isEmpty || comments != nil }

    /// What the box says: «Voice message · 0:08», «Performer – Title», or «name · 1,2 MB».
    @MainActor func fileLabel(_ store: TGStore) -> String {
        if voice {
            return store.t("Voice message") + (duration.map { String(format: " · %d:%02d", $0 / 60, $0 % 60) } ?? "")
        }
        if kind == "audio", title != nil || performer != nil {
            return [performer, title].compactMap { $0 }.joined(separator: " – ")
        }
        return (filename ?? store.t("File")) + (size.map { " · " + ByteCountFormatter.string(fromByteCount: $0, countStyle: .file) } ?? "")
    }
}

/// Playback belongs to the conversation so recycling a message row does not stop it.
@available(iOS 17.0, *)
@MainActor @Observable
final class TGChatAudio {
    struct Track: Equatable {
        let peer: Int64
        let message: Int64
    }

    private(set) var track: Track?
    private(set) var generation: UUID?
    private(set) var playing = false
    private(set) var waiting = false
    private(set) var failed = false
    private(set) var elapsed: Double = 0
    private(set) var duration: Double = 0
    private(set) var player: AVPlayer?
    private(set) var round = false
    private(set) var rate: Float = 1

    func nextSpeed() {
        rate = rate == 1 ? 1.5 : rate == 1.5 ? 2 : rate == 2 ? 0.5 : 1
        if playing { player?.rate = rate }
    }

    func toggle(_ track: Track, url: URL, duration: Int?, round: Bool = false) {
        if self.track != track || failed {
            stop()
            self.duration = Double(duration ?? 0)
            self.track = track
            self.round = round
            player = AVPlayer(url: url)
            generation = UUID()
        }
        pauseOrResume()
    }

    func pauseOrResume() {
        guard let player else { return }
        playing.toggle()
        if playing {
            if durationAtEnd { seek(0) }
            waiting = player.currentItem?.status != .readyToPlay
            player.playImmediately(atRate: rate)
        } else {
            waiting = false
            player.pause()
        }
    }

    private var durationAtEnd: Bool { duration > 0 && elapsed >= duration }

    func seek(_ seconds: Double) {
        elapsed = seconds
        player?.seek(to: CMTime(seconds: seconds, preferredTimescale: 1000))
    }

    func observe() async {
        while !Task.isCancelled, let player, let item = player.currentItem {
            if item.status == .failed || player.status == .failed {
                failed = true
                playing = false
                waiting = false
                self.player = nil
                return
            }
            let length = item.duration.seconds
            if length.isFinite && length > 0 { duration = length }
            let time = player.currentTime().seconds
            if time.isFinite { elapsed = min(max(0, time), duration > 0 ? duration : time) }
            if durationAtEnd && player.timeControlStatus == .paused { playing = false }
            waiting = playing && player.timeControlStatus == .waitingToPlayAtSpecifiedRate
            do { try await Task.sleep(for: .milliseconds(200)) }
            catch { return }
        }
    }

    func finish(_ item: AVPlayerItem?) {
        guard let item, player?.currentItem === item else { return }
        playing = false
        waiting = false
        elapsed = duration
    }

    func stop() {
        player?.pause()
        player = nil
        track = nil
        round = false
        rate = 1
        generation = nil
        playing = false
        waiting = false
        failed = false
        elapsed = 0
        duration = 0
    }
}

@available(iOS 17.0, *)
struct TGChatAudioScope: ViewModifier {
    let store: TGStore
    @State private var video = TGNoteSession()
    let revision: Int
    let active: Bool
    @Environment(\.scenePhase) private var scenePhase
    @State private var audio = TGChatAudio()

    func body(content: Content) -> some View {
        content
            .accessibilityHidden(video.active)
            .safeAreaInset(edge: .top, spacing: 0) { TGNotePlaybackBar(store: store, audio: audio) }
            .overlay { if video.active { TGNoteOverlay(store: store, note: video) } }
            .environment(video)
            .onChange(of: video.active) { if video.active { audio.stop() } }
            .onChange(of: scenePhase) { if scenePhase == .background { video.cancel() } }
            .onChange(of: active) { if !active { video.cancel() } }
            .onChange(of: revision) { video.cancel() }
            .onDisappear { video.cancel() }
            .environment(audio)
            .task(id: audio.generation) { await audio.observe() }
            .onReceive(NotificationCenter.default.publisher(for: .AVPlayerItemDidPlayToEndTime).receive(on: RunLoop.main)) {
                audio.finish($0.object as? AVPlayerItem)
            }
            .onChange(of: revision) { audio.stop() }
            .onChange(of: active) { if !active { audio.stop() } }
            .onChange(of: scenePhase) { if scenePhase == .background { audio.stop() } }
            .onDisappear { audio.stop() }
    }
}

/// 4.3: the transcription of a voice or round video message, under its player (Telegram's «→A»).
@available(iOS 17.0, *)
struct TGTranscript: View {
    let store: TGStore
    let message: TGMessage
    let ink: Color
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let text = message.transcript ?? ""
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            if text.isEmpty {
                ProgressView().controlSize(.small).tint(ink)
            } else {
                Text(text + (message.transcriptPending ? " …" : ""))
                    .textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .font(modern ? theme.font(.subheadline) : theme.ems(0.95))
        .foregroundStyle(ink)
        .padding(.top, 2)
        .accessibilityElement(children: .combine)
        .accessibilityLabel(text.isEmpty ? store.t("Cargando...") : text)
        .transition(.opacity)
    }
}

@available(iOS 17.0, *)
struct TGChatAudioControls: View {
    let store: TGStore
    let peer: Int64
    let message: TGMessage
    let ink: Color
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(TGChatAudio.self) private var audio
    @State private var seeking: Double?

    var body: some View {
        let track = TGChatAudio.Track(peer: peer, message: message.id)
        let active = audio.track == track
        let playing = active && audio.playing
        let failed = active && audio.failed
        let duration = active ? audio.duration : Double(message.duration ?? 0)
        let elapsed = active ? (seeking ?? audio.elapsed) : 0
        VStack(alignment: .leading, spacing: 4) {
        HStack(spacing: 6) {
            Button {
                guard let account = store.account else { return }
                let url = store.client.resource("/media", [
                    "peer": String(peer), "id": String(message.id), "thumb": "0",
                    "window_account": account, "play": "caf",
                ])
                audio.toggle(track, url: url, duration: message.duration)
            } label: {
                Image(systemName: playing ? "pause.fill" : "play.fill")
                    .frame(minWidth: 44, minHeight: 44)
                    .background(ink.opacity(0.12), in: modern ? AnyShape(Circle()) : AnyShape(theme.buttonShape))
                    .accessibilityLabel(store.t(playing ? "Pausar" : "Play"))
            }
            .buttonStyle(.plain)
            if active && audio.waiting {
                ProgressView().accessibilityLabel(store.t("Cargando..."))
            } else if active && !failed && duration > 0 {
                Slider(value: Binding(get: { min(elapsed, duration) }, set: { seeking = $0 }),
                       in: 0...duration) { editing in
                    if !editing, let seeking { audio.seek(seeking); self.seeking = nil }
                }
                .tint(ink)
                .accessibilityLabel(store.t("Audio"))
            }
            if failed {
                Text(store.t("Media unavailable."))
            } else {
                Text(Self.time(elapsed) + (duration > 0 ? " / " + Self.time(duration) : ""))
                    .monospacedDigit()
            }
            if message.voice || message.round {
                Spacer(minLength: 0)
                transcribeButton
            }
        }
        .font(modern ? theme.font(.caption) : theme.ems(0.85))
        .foregroundStyle(ink)
        .onChange(of: active) { seeking = nil }
        if message.transcriptOpen {
            TGTranscript(store: store, message: message, ink: ink, modern: modern)
        }
        }
        .animation(.easeOut(duration: 0.2), value: message.transcriptOpen)
    }

    /// 4.3: Telegram's «→A»: the transcription opens under the player, and a second tap closes it.
    private var transcribeButton: some View {
        Button {
            let conversation = store.conversation
            Task { await conversation.transcribe(message) }
        } label: {
            Text("→A")
                .font(.system(size: 13, weight: .bold, design: .rounded))
                .frame(minWidth: 44, minHeight: 32)
                .background(ink.opacity(message.transcriptOpen ? 0.24 : 0.12),
                            in: modern ? AnyShape(Capsule()) : AnyShape(theme.buttonShape))
                .frame(minHeight: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(store.t("Transcribe audio"))
        .accessibilityAddTraits(message.transcriptOpen ? .isSelected : [])
    }

    private static func time(_ seconds: Double) -> String {
        let total = Int(max(0, seconds))
        return String(format: "%d:%02d", total / 60, total % 60)
    }
}

/// 5.0.1: the label at the top of a chat: older messages on their way, or the beginning of the conversation.
@available(iOS 17.0, *)
struct TGHistoryEdge: View {
    let text: String
    let busy: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        HStack(spacing: 8) {
            if busy { TGSpinner(color: theme.muted, size: 0.85) }
            Text(text).font(theme.ems(0.85)).foregroundStyle(theme.muted).lineLimit(2).multilineTextAlignment(.center)
        }
        .padding(.horizontal, 12).padding(.vertical, 6)
        .background {
            if theme.modern { Capsule().fill(theme.bar.opacity(0.92)) }
            else { Rectangle().fill(theme.bar.opacity(0.92)).overlay(Rectangle().stroke(theme.line)) }
        }
        .accessibilityElement(children: .combine)
    }
}
