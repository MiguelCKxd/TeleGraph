// 4.0 phase 2b: the open chat in «Moderno» on iOS. The same conversation as «Clásico»
// (TGChatView.swift) with the system's look: bubbles with the person's «Bubble corners», who wrote in
// groups, the answered message inside the bubble, ticks as symbols, reactions as chips; the system
// menu lifts the message with its reactions and actions, a swipe answers it, and the
// composer is a round field with a round «send». As native/android/App/TGModernChatView.kt.
import SwiftUI

@available(iOS 17.0, *)
struct TGModernChatScreen: View {
    @Environment(\.tgWindowWide) private var wideWindows
    @Environment(\.scenePhase) private var scenePhase
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let seed: TGChat
    /// Phase 3e: the forum topic shown instead of the chat itself.
    var topic: TGForumTopic?
    /// Phase 3j: the channel post whose comments are shown (`seed` is then the channel).
    var comments: Int64?
    @ObservedObject private var conversation: TGConversation
    @ObservedObject private var wallpapers: TGWallpapers
    @Environment(\.tgTheme) private var baseTheme
    private var theme: TGTheme { baseTheme.conversation(wallpapers.look.palette(chat.id, dark: baseTheme.dark)) }
    @Environment(\.tgNavigate) private var navigate
    @Environment(\.dismiss) private var dismiss
    /// Phase 3j: «Clear history», «Leave» or «Delete chat», asked before it happens.
    @State private var ending: TGEnding?
    @StateObject private var messageMenu = TGMessageMenuHost()
    @State private var profile = false
    @State private var viewer: TGViewerRequest?
    /// Phase 3c: the question before deleting the chosen messages.
    @State private var deleting = false
    @Namespace private var hero

    init(store: TGStore, chats: TGChatList, seed: TGChat, topic: TGForumTopic? = nil, comments: Int64? = nil) {
        self.store = store
        self.chats = chats
        self.seed = seed
        self.topic = topic
        self.comments = comments
        conversation = store.conversation
        wallpapers = store.wallpapers
    }

    /// The chat as the list knows it (the channel, for a post's comments).
    private var whole: TGChat { chats.chat(seed.id) ?? seed }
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
            .onDisappear { messageMenu.dismiss() }
            .onChange(of: scenePhase) { _, phase in if phase != .active { messageMenu.dismiss() } }
            .modifier(TGChatAudioScope(store: store, revision: store.revision, active: mine && viewer == nil))
            .fullScreenCover(item: $viewer) { request in
                TGViewer(store: store, request: request, modern: true, jumpInChat: { id in
                    guard mine, conversation.peer == request.peer else { return }
                    await conversation.jump(id)
                }) { tgPresentViewer($viewer, nil) }
                .environment(\.tgTheme, theme)
            }
            .background { Color.clear.tgArticleReader(store, conversation, peer: chat.id, modern: true) }
            .background { Color.clear.tgMessageTools(store, conversation, modern: true) }
            .confirmationDialog(store.t("Selected") + ": \(conversation.selection?.count ?? 0)", isPresented: $deleting,
                                titleVisibility: .visible) {
                if chat.deletesForMe {
                    Button(store.t("Delete for me"), role: .destructive) { Task { await conversation.deleteSelected(everyone: false) } }
                }
                if conversation.selected.allSatisfy({ chat.deletesForEveryone($0) }) {
                    Button(store.t("Delete for everyone"), role: .destructive) { Task { await conversation.deleteSelected(everyone: true) } }
                }
                Button(store.t("Cancelar"), role: .cancel) {}
            }
            .tgEndingQuestion(store, $ending, modern: true) { done in if !done.clear { dismiss() } }
    }

    /// The pinned messages under the bar: the latest one; a tap goes to it, or offers them all.
    @ViewBuilder
    private func pinnedBar(_ latest: TGMessage) -> some View {
        let count = conversation.pinned.count
        let label = HStack(spacing: 10) {
            Image(systemName: "pin.fill").font(.footnote).foregroundStyle(theme.strong)
            Rectangle().fill(theme.strong).frame(width: 2, height: 30)
            VStack(alignment: .leading, spacing: 0) {
                Text(store.t("Pinned messages") + (count > 1 ? " (\(count))" : ""))
                    .font(theme.font(.footnote, bold: true)).foregroundStyle(theme.strong).lineLimit(1)
                TGInlineLabel(store: store, text: latest.quote, emoji: latest.emoji).font(theme.font(.footnote)).foregroundStyle(theme.secondary).lineLimit(2)
            }
            Spacer(minLength: 0)
            if count > 1 { Image(systemName: "list.bullet").font(.footnote).foregroundStyle(theme.secondary) }
        }
        .padding(.horizontal, 14).padding(.vertical, 6)
        // 4.0.2: «Modo transparente» and «Translúcido»: an island of glass under the bar, not a band across it.
        .background(theme.glassChat ? AnyShapeStyle(Color.clear) : theme.fill(theme.bar))
        .tgGlassIsland(theme)
        .contentShape(Rectangle())
        // Phase 4b: like the system's bars it stops growing at the largest standard text size (with the accessibility
        // sizes it took a third of the screen, and turned sideways almost all of it); held, it shows its words large.
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
        .accessibilityShowsLargeContentViewer { Text(store.t("Pinned messages") + ": " + latest.quote) }
        if count > 1 {
            Menu {
                ForEach(conversation.pinned) { message in
                    Button(String(message.quote.prefix(60)).isEmpty ? "…" : String(message.quote.prefix(60))) {
                        Task { await conversation.jump(message.id) }
                    }
                }
            } label: { label }
            .buttonStyle(.plain)
        } else {
            Button { Task { await conversation.jump(latest.id) } } label: { label }
                .buttonStyle(.plain)
                .accessibilityHint(store.t("Go to message"))
        }
    }

    /// While choosing: how many, select all and cancel; then copy, forward, save and delete.
    private func selectionBar(_ chosen: [TGMessage]) -> some View {
        let forwards = chat.forwards(chosen)
        return VStack(spacing: 10) {
            HStack {
                Text(store.t("Selected") + ": \(chosen.count)").font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.text)
                Spacer()
                Button(store.t("Select all")) { conversation.selectAll() }
                Button(store.t("Cancelar")) { conversation.clearSelection() }
            }
            .font(theme.font(.subheadline))
            .tgReadableLines()
            .minimumScaleFactor(0.75)
            HStack {
                selectionTool("doc.on.doc", store.t("Copy text")) {
                    UIPasteboard.general.string = conversation.transcript(chosen, chat: chat)
                    store.toast = store.t("Copiado.")
                    conversation.clearSelection()
                }
                if forwards {
                    selectionTool("arrowshape.turn.up.right", store.t("Forward message")) {
                        store.sharing.show(.messages(peer: chat.id, ids: chosen.map(\.id)))
                        conversation.clearSelection()
                    }
                    selectionTool("bookmark", store.t("Save to Saved Messages")) {
                        Task { if await conversation.saveToSaved(chosen.map(\.id)) { conversation.clearSelection() } }
                    }
                }
                if chat.deletesForMe || chosen.allSatisfy({ chat.deletesForEveryone($0) }) {
                    selectionTool("trash", store.t("Eliminar"), danger: true) { deleting = true }
                }
            }
        }
        .tint(theme.controlStrong)
        .padding(.horizontal, 16).padding(.vertical, 10)
        .background(theme.fill(theme.bar))
        .transition(.move(edge: .bottom).combined(with: .opacity))
    }

    private func selectionTool(_ symbol: String, _ label: String, danger: Bool = false, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: 19, weight: .medium))
                .foregroundStyle(danger ? theme.danger : theme.controlStrong)
                .frame(maxWidth: .infinity, minHeight: 40)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }

    /// The chat's photos and videos in the viewer, from `message`; older pages load at the start.
    /// Phase 3h: a sticker opens its whole pack instead (app.js mediaNode).
    private func view(_ message: TGMessage) {
        if message.kind == "sticker", let sticker = message.stickerID {
            conversation.tool = .pack(id: sticker, custom: false)
            return
        }
        let conversation = conversation
        tgPresentViewer($viewer, TGViewerRequest(peer: chat.id, title: heading,
                                                 selected: message, items: { conversation.messages },
                                                 more: { await conversation.older(); return !conversation.reachedStart }))
    }

    private var screen: some View {
        Group {
            if !mine || (conversation.loading && conversation.messages.isEmpty) {
                ProgressView().tint(theme.muted).frame(maxWidth: .infinity, maxHeight: .infinity)
            } else if conversation.rows.isEmpty {
                Text(store.t("No hay mensajes en este chat.")).font(theme.font(.subheadline)).foregroundStyle(theme.secondary)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                TGConversationList(conversation: conversation, spacing: 4,
                                   padding: EdgeInsets(top: 8, leading: 10, bottom: 8, trailing: 10)) { line in
                    switch line {
                    case .message(let message):
                        if let chosen = conversation.selection {
                            // While choosing: a mark before each message, and a tap chooses it.
                            let picked = chosen.contains(message.id)
                            HStack(alignment: .center, spacing: 8) {
                                if !message.service {
                                    Image(systemName: picked ? "checkmark.circle.fill" : "circle")
                                        .font(.title3).foregroundStyle(picked ? theme.controlStrong : theme.secondary)
                                        .transition(.scale.combined(with: .opacity))
                                }
                                TGModernMessageView(store: store, chat: chat, message: message,
                                                    replied: conversation.message(message.replyTo))
                                    .allowsHitTesting(false)
                            }
                            .background(picked ? theme.selected.opacity(0.6) : .clear, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                            .contentShape(Rectangle())
                            .onTapGesture { conversation.toggleSelected(message.id) }
                            .accessibilityAddTraits(picked ? [.isButton, .isSelected] : .isButton)
                        } else {
                            TGModernMessageView(store: store, chat: chat, message: message, replied: conversation.message(message.replyTo),
                                                quickReact: { react(message, conversation.doubleTapReaction) },
                                                react: { react(message, $0) }, view: { view(message) },
                                                jump: { if let id = message.replyTo { Task { await conversation.jump(id) } } })
                                .equatable()
                                .accessibilityActions {
                                    if !message.service {
                                        ForEach(conversation.reactionChoices, id: \.self) { value in
                                            Button(value) { react(message, value) }
                                        }
                                    }
                                    ForEach(actions(message), id: \.title) { item in
                                        Button(item.title, action: item.run)
                                    }
                                }
                                .background {
                                    TGMenuSource(host: messageMenu) {
                                        TGMenuContent(store: store, conversation: conversation, chat: chat, message: message,
                                                      actions: actions(message))
                                    }
                                }
                                .tgSwipeToReply(!message.service, rtl: store.rtl) { conversation.reply(message.id) }
                        }
                    case .pending(let pending):
                        TGModernPendingView(store: store, conversation: conversation, pending: pending)
                    }
                }
                .overlay(alignment: .bottomTrailing) {
                    // After going to an old message: back to the newest ones.
                    if conversation.detached {
                        Button { Task { await conversation.latest() } } label: {
                            Image(systemName: "chevron.down").font(.system(size: 16, weight: .semibold))
                                .foregroundStyle(theme.controlStrong)
                                .frame(width: 42, height: 42)
                                .background(theme.fill(theme.panel), in: Circle())
                                .overlay(Circle().stroke(theme.line, lineWidth: 0.5))
                        }
                        .padding(12)
                        .transition(.scale.combined(with: .opacity))
                        .accessibilityLabel(store.t("Bajar"))
                    }
                }
            }
        }
        .safeAreaInset(edge: .top, spacing: 0) {
            if mine, let latest = conversation.pinned.first { pinnedBar(latest) }
        }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            if mine {
                if conversation.selection != nil {
                    selectionBar(conversation.selected)
                } else if conversation.canWrite {
                    TGModernComposer(store: store, chat: chat, conversation: conversation)
                } else {
                    // forums.js: a closed topic, or one that is gone, cannot be written to.
                    Label(store.t(conversation.topicGone ? "This topic is no longer available." : "No puedes enviar mensajes a este tema"),
                          systemImage: "lock")
                        .font(theme.font(.subheadline)).foregroundStyle(theme.secondary)
                        .frame(maxWidth: .infinity)
                        .padding(14)
                        .background(theme.translucent ? AnyShapeStyle(.bar) : AnyShapeStyle(theme.bar))
                }
            }
        }
        .animation(theme.spring, value: conversation.selection == nil)
        .animation(theme.spring, value: conversation.detached)
        // Phase 3l: the chat's own background (or the interface's picture).
        .background { ZStack { theme.background; TGChatBackdropView(store: store, wallpapers: store.wallpapers, peer: chat.id) }.ignoresSafeArea() }
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme)
        .tgNoTopBlur(theme)
        .toolbar {
            ToolbarItem(placement: .principal) {
                // 4.0.2: «Modo transparente» and «Translúcido»: the name floats on a pill of glass, as the buttons beside it.
                Button { profile = true } label: { title.tgGlassPill(theme) }
                    .buttonStyle(.plain)
                    .accessibilityHint(store.t("Profile"))
            }
            ToolbarItem(placement: .topBarTrailing) {
                if wideWindows, comments == nil {
                    Button { Task { await store.windows.open(whole) } } label: { Image(systemName: "macwindow.badge.plus") }
                        .accessibilityLabel(store.t("Open chat in new window"))
                }
            }
            // Phase 3k: a secret chat's key and timer (app.js «🔒» in the header).
            ToolbarItem(placement: .topBarTrailing) {
                if whole.kind == "secret" && comments == nil {
                    Button { Task { await store.secrets.show(whole) } } label: { Image(systemName: "lock.fill") }
                        .foregroundStyle(theme.controlStrong)
                        .accessibilityLabel(store.t("Clave de cifrado y autodestrucción"))
                }
            }
            // Phase 3i: «Buscar en el chat» (app.js conversationMenu).
            ToolbarItem(placement: .topBarTrailing) {
                if mine {
                    Button { conversation.tool = .search("") } label: { Image(systemName: "magnifyingglass") }
                        .foregroundStyle(theme.controlStrong)
                        .accessibilityLabel(store.t("Buscar en el chat"))
                }
            }
            // Phase 3j (app.js conversationMenu): the linked discussion, then clearing, leaving or deleting the chat.
            ToolbarItem(placement: .topBarTrailing) {
                if mine && topic != nil && comments == nil {
                    Menu { TGModernChatActions(store: store, chats: chats, chat: chat, topic: topic) } label: {
                        Image(systemName: "ellipsis.circle")
                    }.accessibilityLabel(store.t("More options"))
                } else if mine && topic == nil && comments == nil {
                    Menu {
                        TGModernChatActions(store: store, chats: chats, chat: chat)
                        if chat.hasLink {
                            Button {
                                Task { if let linked = await chats.linkedDiscussion(chat) { navigate(.chat(linked)) } }
                            } label: { Label(store.t("Debate vinculado"), systemImage: "bubble.left.and.bubble.right") }
                        }
                        // Phase 3k (app.js chatTools): a secret chat with this person, its key, or exporting it.
                        ForEach(store.chatTools(chat, inChat: true) { started in navigate(.chat(started)) }) { tool in
                            if tool.checked {
                                // Phase 3l: one that is on (the chat's translation) carries the system's tick.
                                Toggle(isOn: Binding(get: { true }, set: { _ in Task { await tool.work() } })) {
                                    Label(tool.title(modern: true), systemImage: tool.symbol)
                                }
                            } else {
                                Button { Task { await tool.work() } } label: { Label(tool.title(modern: true), systemImage: tool.symbol) }
                            }
                        }
                        ForEach(store.endings(chat), id: \.ending.id) { item in
                            Button(role: .destructive) { ending = item.ending } label: {
                                Label(item.label, systemImage: item.ending.clear ? "trash" : "rectangle.portrait.and.arrow.right")
                            }
                        }
                    } label: { Image(systemName: "ellipsis.circle") }
                        .foregroundStyle(theme.controlStrong)
                        .accessibilityLabel(store.t("More options"))
                }
            }
        }
        .tgConversation(conversation, peer: seed.id, topic: topic, comments: comments, channel: whole.name,
                        covered: profile || viewer != nil)
        .navigationDestination(isPresented: $profile) {
            TGModernProfileScreen(store: store, chats: chats, seed: whole, fromChat: true).tgZoom(whole.id, in: hero, !theme.reduceMotion)
        }
    }

    /// The header: the chat's photo, its name and what it is doing; a tap opens its profile.
    private var title: some View {
        HStack(spacing: 10) {
            if let topic {
                TGTopicIcon(store: store, topic: (mine ? conversation.topic : nil) ?? topic, size: 34)
            } else {
                TGModernChatAvatar(store: store, chat: whole, size: 34)
                    .tgZoomSource(whole.id, in: hero, !theme.reduceMotion)
            }
            VStack(alignment: .leading, spacing: 0) {
                TGInlineLabel(store: store, text: heading, emoji: whole.nameEmoji, status: topic == nil && comments == nil ? whole.emojiStatus : nil)
                    .font(theme.ems(1, px: 15 * theme.barFontScale)).accessibilityAddTraits(.isHeader)
                    .fontWeight(TGTheme.weight(theme.presentation.titleWeight))
                    .foregroundStyle(topic == nil && comments == nil && !whole.isSelf
                                     ? whole.peerStyle.nameColor(dark: theme.dark) ?? theme.title : theme.title).lineLimit(1)
                let typing = chats.isTyping(chat.id) && topic == nil && comments == nil
                // In a topic, under its name: the group's; in a post's comments, the channel's.
                let status = comments != nil ? whole.name : topic != nil ? chat.name : typing ? store.t("Typing…")
                    : mine && !conversation.status.isEmpty ? conversation.status : chat.online ? store.t("Online") : nil
                if let status {
                    Text(status).font(theme.ems(1, px: 11 * theme.barFontScale)).lineLimit(1)
                        .foregroundStyle(typing ? theme.strong : theme.secondary)
                        .contentTransition(.opacity)
                }
            }
            .frame(maxHeight: 40)
            .minimumScaleFactor(0.65)
        }
        .accessibilityElement(children: .combine)
    }

    private func react(_ message: TGMessage, _ value: String?) {
        guard let value else { return }
        Task { await conversation.react(message.id, value) }
    }

    private func actions(_ message: TGMessage) -> [TGMessageAction] {
        var items: [TGMessageAction] = []
        func add(_ key: String, _ symbol: String, destructive: Bool = false, separate: Bool = false,
                 _ work: @escaping @MainActor () -> Void) {
            items.append(TGMessageAction(title: store.t(key), symbol: symbol, destructive: destructive,
                                         separate: separate, run: work))
        }
        let secret = chat.kind == "secret"
        if !message.service {
            add("Responder", "arrowshape.turn.up.left") { conversation.reply(message.id) }
        }
        if !message.body.isEmpty {
            add("Copy text", "doc.on.doc") {
                UIPasteboard.general.string = message.body
                store.toast = store.t("Copiado.")
            }
            add("Select text", "selection.pin.in.out") { conversation.tool = .selectText(message.body) }
        }
        if message.kind == "sticker", let sticker = message.stickerID {
            add("View pack", "square.grid.2x2") { conversation.tool = .pack(id: sticker, custom: false) }
        }
        if !secret && !message.service && !message.body.isEmpty && message.poll == nil {
            add("Translation", "translate") { conversation.tool = .languages(message) }
            add("Summarize with Telegram AI", "text.redaction") { Task { await conversation.summarize(message) } }
        }
        if !secret && (message.voice || message.round) {
            add("Transcribe audio", "waveform") { Task { await conversation.transcribe(message) } }
        }
        if !secret && message.editable {
            add("Editar", "pencil") { conversation.startEditing(message.id) }
        }
        if message.kind != nil && !message.service && message.poll == nil {
            for (label, action, symbol) in [("Open", "file", "arrow.up.forward.app"), ("Save", "save", "square.and.arrow.down"),
                     ("Share", "share", "square.and.arrow.up")] {
                add(label, symbol) { Task { await store.downloads.start(peer: chat.id, message: message, action: action) } }
            }
        }
        if let link = message.link {
            add("Open link", "safari") { store.expectExternal(); UIApplication.shared.open(link) }
            add("Copy link", "link") {
                UIPasteboard.general.string = link.absoluteString
                store.toast = store.t("Copiado.")
            }
        }
        if !message.service {
            if chat.forwards([message]) {
                add("Reenviar", "arrowshape.turn.up.right") { store.sharing.showSoon(.messages(peer: chat.id, ids: [message.id])) }
                add("Save to Saved Messages", "bookmark") { Task { await conversation.saveToSaved([message.id]) } }
            }
            if chat.kind != "secret" {
                let pinned = conversation.isPinned(message.id)
                add(pinned ? "Desfijar" : "Fijar", pinned ? "pin.slash" : "pin") { Task { await conversation.pin(message.id, unpin: pinned) } }
            }
            if !secret && !message.out {
                add("Denunciar mensaje", "exclamationmark.bubble") { Task { await conversation.report(message.id) } }
            }
            if !secret {
                add("Reactions", "face.smiling") { Task { await conversation.showReactions(message) } }
            }
        }
        if chat.deletesForMe {
            add("Eliminar", "trash", destructive: true) { Task { await conversation.delete(message.id, everyone: false) } }
        }
        if chat.deletesForEveryone(message) {
            add("Eliminar para todos", "trash.fill", destructive: true) { Task { await conversation.delete(message.id, everyone: true) } }
        }
        if !message.service {
            add("Select", "checkmark.circle", separate: true) { conversation.toggleSelected(message.id) }
        }
        return items
    }
}

/// A message: a bubble (or the web's plain line without «Burbujas»), a centred note for services.
@available(iOS 17.0, *)
struct TGModernMessageView: View, Equatable {
    // Only the interactive bubble is equatable. Menu and accessibility actions
    // stay outside, as their availability depends on the conversation as well.
    nonisolated static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.message == rhs.message && lhs.replied == rhs.replied && lhs.chat == rhs.chat
    }

    @ObservedObject var store: TGStore
    let chat: TGChat
    let message: TGMessage
    let replied: TGMessage?
    var quickReact: () -> Void = {}
    var react: (String) -> Void = { _ in }
    /// Opens the photo or video in the viewer.
    var view: (() -> Void)?
    /// Goes to the message this one answers.
    var jump: (() -> Void)?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if message.service {
            VStack(spacing: 6) {
                Text(message.text).font(theme.font(.footnote)).foregroundStyle(theme.secondary)
                    .padding(.horizontal, 10).padding(.vertical, 4)
                    .background(theme.fill(theme.panel), in: Capsule())
                // Phase 3s: a conference invitation (a service message from Telegram) can be joined from here.
                if message.kind == "conference", store.calls.groupAvailable {
                    TGConferenceButton(store: store, peer: chat.id, message: message, modern: true)
                }
            }
            .frame(maxWidth: .infinity).padding(.vertical, 4)
        } else {
            TGBubbleWidth(fraction: 0.82, trailing: message.out && theme.bubbles) { bubble }
        }
    }

    private var bubble: some View {
        let author = store.peerPalette.apply(message.authorStyle(in: chat))
        let filled = theme.bubbles && message.out && !message.round
        // «Color de burbujas …» with black or white over it, or Moderno's own: mine in the accent.
        let chosen = theme.bubbles && !message.round ? (message.out ? theme.bubbleOut : theme.bubbleIn) : nil
        let ink = (theme.bubbles && !message.round ? theme.bubbleInk(out: message.out) : nil) ?? (filled ? theme.background : theme.text)
        let tinted = filled || chosen != nil
        let quiet = tinted ? ink.opacity(0.72) : theme.muted
        // A sticker on its own goes without a bubble, as in the system's chat apps.
        let bare = message.round || (message.kind == "sticker" && message.body.isEmpty && message.replyTo == nil && message.forwarded == nil)
        let fill: Color = bare ? .clear : chosen ?? (filled ? theme.strong : theme.bubbles ? theme.panel : .clear)
        return VStack(alignment: .trailing, spacing: 3) {
          VStack(alignment: .leading, spacing: 3) {
            if !theme.bubbles || (!message.out && chat.kind == "group") {
                Text(message.who(store, chat)).font(theme.font(.subheadline, bold: true))
                    .foregroundStyle(author.nameColor(dark: theme.dark) ?? theme.strong).tgReadableLines()
            }
            if message.forwarded != nil {
                Label(store.t("reenviado"), systemImage: "arrowshape.turn.up.right.fill")
                    .font(theme.font(.footnote)).foregroundStyle(quiet)
            }
            if message.replyTo != nil {
                TGReplyPreview(store: store, chat: chat, original: replied, reply: message,
                               modern: true, fallback: tinted ? ink : theme.strong, quiet: quiet, jump: jump)
            }
            if message.round {
                TGNoteBubble(store: store, peer: chat.id, message: message)
            } else if message.visual {
                TGMediaPreview(store: store, peer: chat.id, message: message,
                               side: message.kind == "sticker" ? 150 : 280,
                               shape: AnyShape(RoundedRectangle(cornerRadius: 10, style: .continuous)),
                               fill: ink.opacity(0.08), ink: quiet, modern: true)
                    .onTapGesture { if message.viewable || message.stickerID != nil { view?() } }
                    .accessibilityAddTraits(message.viewable || message.stickerID != nil ? .isButton : [])
            }
            if message.fileBox {
                TGModernFileBox(store: store, peer: chat.id, message: message, ink: ink, quiet: quiet)
            }
            if let poll = message.poll {
                TGPollBox(store: store, peer: chat.id, message: message, poll: poll, modern: true, ink: ink, quiet: quiet)
            } else if !message.body.isEmpty {
                // Phase 3i: its formatting, links and quotes.
                // Phase 3l: or its translation, while the chat is translated.
                TGMessageBody(store: store, conversation: store.conversation, message: message, font: theme.messageFont, ink: ink,
                              linkColor: theme.chatLink(out: message.out, fallback: tinted ? ink : theme.strong), quiet: quiet, modern: true, quoteStyle: author)
            }
            if let page = message.webpage {
                TGLinkPreviewCard(store: store, chat: chat, message: message, page: page, author: author,
                                  modern: true, fallback: tinted ? ink : theme.strong, ink: ink)
            }
            // Phase 3j: a bot's buttons, and a channel post's comments.
            if !message.keyboard.isEmpty { TGBotKeyboard(store: store, message: message, modern: true, ink: tinted ? ink : nil) }
            if message.kind == "article" { TGArticleButton(store: store, message: message, modern: true, ink: ink) }
            if message.kind == "conference", store.calls.groupAvailable {
                TGConferenceButton(store: store, peer: chat.id, message: message, modern: true, ink: tinted ? ink : nil)
            }
            if message.comments != nil {
                TGCommentsButton(store: store, chat: chat, message: message, modern: true, ink: tinted ? ink : nil)
            }
            if !message.reactions.isEmpty {
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 4) {
                        ForEach(message.reactions, id: \.value) { reaction in
                            Button { react(reaction.value) } label: {
                                HStack(spacing: 3) {
                                    TGReactionEmoji(store: store, value: reaction.value, font: theme.font(.footnote), side: 17)
                                    Text("\(reaction.count)")
                                }
                                .font(theme.font(.footnote, bold: reaction.chosen))
                                    .foregroundStyle(!reaction.chosen ? ink : tinted ? (chosen ?? theme.strong) : theme.background)
                                    .padding(.horizontal, 8).padding(.vertical, 3)
                                    .background(reaction.chosen ? (tinted ? ink : theme.strong) : ink.opacity(0.1), in: Capsule())
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
            }
          }
            HStack(spacing: 4) {
                if message.edited { Text(store.t("editado")) }
                Text(message.time)
                // 4.0.1: one tick sent, two read, as in Clásico and Telegram (it was a tick in a circle).
                if message.out { TGModernTicks(read: message.read).frame(width: message.read ? 16 : 12, height: 11) }
            }
            .font(theme.font(.caption2))
            .foregroundStyle(bare ? Color.white : message.out ? theme.chatLink(out: true, fallback: quiet) : quiet)
            .padding(.horizontal, bare ? 6 : 0).padding(.vertical, bare ? 2 : 0)
            .background(bare ? Color.black.opacity(0.5) : .clear, in: Capsule())
        }
        .padding(.horizontal, 12).padding(.vertical, 7)
        .tgChatBubble(theme, out: message.out && !bare, fill: fill, shape: theme.modernBubbleShape)
        .overlay(alignment: .leading) { if message.out && !theme.bubbles && !bare { Capsule().fill(theme.line).frame(width: 3) } }
        .contentShape(theme.modernBubbleShape)
        .onTapGesture(count: 2, perform: quickReact)
        .accessibilityElement(children: message.ownButtons ? .contain : .combine)
        .accessibilityAction(named: store.t("React"), quickReact)
    }
}

/// A message on its way: my bubble, faded, with the clock (or the warning and its error).
@available(iOS 17.0, *)
struct TGModernPendingView: View {
    @ObservedObject var store: TGStore
    let conversation: TGConversation
    let pending: TGPending
    @Environment(\.tgTheme) private var theme

    /// Phase 3g: unless it is going right now, a tap offers to send it again, change it or take it back
    /// (app.js drawOutbox).
    var body: some View {
        placed.frame(maxWidth: 330, alignment: .trailing)
            .frame(maxWidth: .infinity, alignment: theme.bubbles ? .trailing : .leading)
    }

    @ViewBuilder private var placed: some View {
        if pending.settled {
            Menu {
                Section(pending.note(store)) {
                    if pending.failed {
                        Button { Task { await conversation.retryPending(pending.key) } } label: {
                            Label(store.t("Reintentar"), systemImage: "arrow.clockwise")
                        }
                    }
                    if !pending.files {
                        Button { conversation.tool = .editPending(pending) } label: { Label(store.t("Editar"), systemImage: "pencil") }
                    }
                    Button(role: .destructive) { Task { await conversation.removePending(pending.key) } } label: {
                        Label(store.t("Eliminar"), systemImage: "trash")
                    }
                }
            } label: { bubble.multilineTextAlignment(.leading) }
            .buttonStyle(.plain)
            .accessibilityLabel(pending.text + ", " + pending.note(store))
        } else {
            bubble
        }
    }

    @ViewBuilder private var bubble: some View {
        let ink = theme.bubbles ? theme.bubbleInk(out: true) ?? theme.background : theme.text
        VStack(alignment: .trailing, spacing: 3) {
            if !pending.text.isEmpty { Text(pending.text).font(theme.messageFont).foregroundStyle(ink).tgMessageText(theme) }
            HStack(spacing: 4) {
                if pending.files { Image(systemName: "paperclip") }
                if pending.failed && !pending.error.isEmpty { Text(pending.error).tgReadableLines() }
                Image(systemName: pending.failed ? "exclamationmark.triangle.fill" : "clock")
            }
            .font(theme.font(.caption2))
            .foregroundStyle(pending.failed && !theme.bubbles ? theme.danger : ink.opacity(0.72))
        }
        .padding(.horizontal, 12).padding(.vertical, 7)
        .tgChatBubble(theme, out: true, fill: theme.bubbles ? theme.bubbleOut ?? theme.strong : .clear, shape: theme.modernBubbleShape)
        .opacity(pending.failed ? 1 : 0.75)
    }
}

/// The composer: what it answers or edits over a round field, and the round «send».
@available(iOS 17.0, *)
struct TGModernComposer: View {
    @ObservedObject var store: TGStore
    let chat: TGChat
    @ObservedObject var conversation: TGConversation
    @Environment(\.tgTheme) private var theme
    @State private var text = ""
    @State private var focused = false
    /// Phase 3d: the picker «Adjuntar» raised.
    @State private var attaching: TGAttachKind?
    /// Phase 3f: the sheet the send button's menu raised.
    @State private var sending: TGSendSheet?
    /// Phase 3i: the chosen words (iOS 18) and where the format bar puts the cursor.
    @State private var choice: TGComposerChoice?
    @State private var caret: Int?

    var body: some View {
        let target = conversation.message(conversation.editing ?? conversation.replyTo)
        let ready = conversation.canSubmit
        VStack(spacing: 6) {
            if conversation.editing == nil { TGModernAttachmentsBar(store: store, conversation: conversation) }
            TGComposerPreview(store: store, conversation: conversation, modern: true).padding(.horizontal, 12)
            if let target {
                HStack(spacing: 10) {
                    Image(systemName: conversation.editing != nil ? "pencil" : "arrowshape.turn.up.left").foregroundStyle(theme.strong)
                    TGReplyTarget(store: store, chat: chat, target: target, editing: conversation.editing != nil, modern: true)
                    // 4.0.2: a finger-sized target (the bare 17-point icon was easy to miss, and the touch fell on the
                    // message under it).
                    Button {
                        if conversation.editing != nil { conversation.cancelEditing() } else { conversation.reply(nil) }
                    } label: {
                        Image(systemName: "xmark").font(.system(size: 15, weight: .semibold)).foregroundStyle(theme.muted)
                            .frame(width: 44, height: 44).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(store.t("Cancelar"))
                }
                .padding(.leading, 8)
                .tgGlassIsland(theme)
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }
            HStack(alignment: .bottom, spacing: 6) {
                if conversation.editing == nil {
                    Menu {
                        ForEach(TGAttachKind.offered(store, chat)) { kind in
                            Button {
                                // Once the menu has closed: two presentations cannot rise at once.
                                Task {
                                    try? await Task.sleep(nanoseconds: 350_000_000)
                                    attaching = kind
                                }
                            } label: { Label(kind.label(store), systemImage: kind.symbol) }
                        }
                    } label: {
                        Image(systemName: "paperclip").font(.system(size: 19, weight: .medium))
                            .foregroundStyle(theme.controlStrong)
                            .frame(width: theme.glassChat ? 44 : 40, height: 44)
                            // 4.0.2: «Modo transparente» and «Translúcido»: a circle of glass, as the microphone's beside it.
                            .tgGlassCircle(theme)
                    }
                    .disabled(conversation.attachmentRoom == 0)
                    .accessibilityLabel(store.t("Adjuntar"))
                }
                HStack(alignment: .bottom, spacing: 0) {
                    TGComposerField(text: $text, choice: $choice, caret: $caret, prompt: TGPrompt(store.t("Escribe un mensaje"), theme),
                                    focus: $focused, store: store, emoji: conversation.visibleEmoji(in: text))
                        .lineLimit(1...6)
                        .font(theme.font(.body))
                        .foregroundStyle(theme.text)
                        .tint(theme.strong)
                        .padding(.leading, 16).padding(.vertical, 11)
                        .accessibilityLabel(store.t("Escribe un mensaje"))
                    // Phase 3h: stickers and custom emoji (app.js stickerPicker, custom emoji first).
                    if conversation.editing == nil {
                        Button {
                            if !theme.closePicker { focused = false }
                            conversation.tool = .stickers(custom: true, reactTo: nil)
                        } label: {
                            Image(systemName: "face.smiling").font(.system(size: 20)).foregroundStyle(theme.muted)
                                .frame(width: 42, height: 44)
                        }
                        .accessibilityLabel(store.t("Custom emoji") + " / " + store.t("Stickers"))
                    }
                }
                .padding(.trailing, conversation.editing == nil ? 2 : 16)
                // 4.0.1: «Modo transparente»: the field is an island of glass over the conversation.
                .tgIsland(theme, fill: theme.fill(theme.panel), in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                let audio = conversation.editing == nil && conversation.attachments.isEmpty && text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                if audio {
                    TGNoteControl(store: store, modern: true, secret: chat.kind == "secret") {
                        attaching = .voice
                    }.disabled(conversation.uploading > 0)
                } else {
                    Button { if ready { Task { await conversation.submit() } } } label: {
                        Image(systemName: conversation.editing != nil ? "checkmark" : "arrow.up")
                            .font(.system(size: 18, weight: .semibold))
                            .foregroundStyle(theme.background)
                            .frame(width: 44, height: 44)
                            .background(theme.strong, in: Circle())
                    }
                    .disabled(conversation.uploading > 0)
                    .opacity(ready ? 1 : 0.4)
                    .animation(theme.spring, value: ready)
                    .accessibilityLabel(store.t(conversation.editing == nil ? "Enviar" : "Save"))
                    .contextMenu { sendMenu }
                    .accessibilityActions { sendMenu }
                }
            }
            // Phase 3i: the format bar, under the field (the system's menu goes over the chosen words).
            TGFormatBar(store: store, conversation: conversation, choice: choice, modern: true, focused: focused) { caret = $0 }
        }
        .padding(.horizontal, 8).padding(.vertical, 6)
        .background(theme.glassBars ? AnyShapeStyle(Color.clear) : theme.fill(theme.bar))
        .animation(theme.spring, value: target?.id)
        .modifier(TGComposerText(conversation: conversation, text: $text, focus: $focused))
        .tgAttachPickers(store, conversation, kind: $attaching, modern: true)
        .background { Color.clear.tgSendSheets(store, conversation, chat: chat, modern: true, sheet: $sending) }
    }

    /// «Send without sound», «Schedule message» and «Scheduled messages».
    @ViewBuilder private var sendMenu: some View {
        let choices = conversation.sendChoices(chat)
        if choices.contains(.ai) {
            Button { raise(.ai) } label: { Label(store.t("Telegram AI"), systemImage: "sparkles") }
        }
        if choices.contains(.options) {
            Button { Task { await conversation.submit(silent: true) } } label: {
                Label(store.t("Send without sound"), systemImage: "bell.slash")
            }
        }
        if choices.contains(.schedule) {
            Button { raise(.schedule) } label: { Label(store.t("Schedule message"), systemImage: "calendar.badge.clock") }
        }
        if choices.contains(.scheduled) {
            Button { raise(.scheduled) } label: { Label(store.t("Scheduled messages"), systemImage: "clock") }
        }
    }

    /// Once the menu has closed: two presentations cannot rise at once.
    private func raise(_ sheet: TGSendSheet) {
        Task {
            try? await Task.sleep(nanoseconds: 350_000_000)
            sending = sheet
        }
    }
}

/// A file, song or voice message in the bubble: an icon, its name and size, and a menu to open, save or
/// share it (each fetches it once through the downloads). A tap opens it.
@available(iOS 17.0, *)
struct TGModernFileBox: View {
    @ObservedObject var store: TGStore
    let peer: Int64
    let message: TGMessage
    let ink: Color
    let quiet: Color
    @Environment(\.tgTheme) private var theme

    var body: some View {
        HStack(spacing: 10) {
            if message.kind == "audio" {
                VStack(alignment: .leading, spacing: 4) {
                    Text(message.fileLabel(store)).font(theme.font(.subheadline)).foregroundStyle(ink).tgReadableLines(2)
                    TGChatAudioControls(store: store, peer: peer, message: message, ink: ink, modern: true)
                }
            } else {
                openFile
            }
            Menu {
                Button { fetch("file") } label: { Label(store.t("Open"), systemImage: "arrow.up.forward.app") }
                Button { fetch("save") } label: { Label(store.t("Save"), systemImage: "square.and.arrow.down") }
                Button { fetch("share") } label: { Label(store.t("Share"), systemImage: "square.and.arrow.up") }
            } label: {
                Image(systemName: "ellipsis.circle").font(.title3).foregroundStyle(quiet).frame(width: 32, height: 40)
            }
            .accessibilityLabel(store.t("Más"))
        }
        .padding(.vertical, 2)
    }

    private var openFile: some View {
        Button { fetch("file") } label: {
            HStack(spacing: 10) {
                Image(systemName: "doc.fill")
                    .font(.system(size: 18, weight: .semibold)).foregroundStyle(ink)
                    .frame(width: 40, height: 40).background(ink.opacity(0.12), in: Circle())
                Text(message.fileLabel(store)).font(theme.font(.subheadline)).foregroundStyle(ink).tgReadableLines(2)
                    .multilineTextAlignment(.leading)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityHint(store.t("Open"))
    }

    private func fetch(_ action: String) {
        TGHaptics.tap()
        Task { await store.downloads.start(peer: peer, message: message, action: action) }
    }
}

@available(iOS 17.0, *)
private struct TGMessageAction {
    let title: String
    let symbol: String
    let destructive: Bool
    let separate: Bool
    let run: @MainActor () -> Void
}

@available(iOS 17.0, *)
@MainActor private struct TGMenuContent {
    let store: TGStore
    let conversation: TGConversation
    let chat: TGChat
    let message: TGMessage
    let actions: [TGMessageAction]

    func menu(read: String?) -> UIMenu {
        var entries: [UIMenuElement] = []
        let dates = [read, conversation.editedLine(message).map { "✎   " + $0 }].compactMap { $0 }
        var commands: [UIMenuElement] = []
        var selection: [UIMenuElement] = []
        for item in actions {
            let action = UIAction(title: item.title, image: UIImage(systemName: item.symbol),
                                  attributes: item.destructive ? .destructive : []) { _ in item.run() }
            if item.separate { selection.append(action) }
            else { commands.append(action) }
        }
        entries.append(UIMenu(title: dates.joined(separator: "\n"), options: .displayInline, children: commands))
        if !selection.isEmpty { entries.append(UIMenu(options: .displayInline, children: selection)) }
        return UIMenu(children: entries)
    }
}

/// Keep the lifted message and the live reaction controls separate from the
/// native action menu. Pass touches outside the preview back to UIKit.
@available(iOS 17.0, *)
private final class TGReactionWindow: UIWindow {
    var bar = CGRect.zero
    override func point(inside point: CGPoint, with event: UIEvent?) -> Bool {
        bar.contains(point)
    }
}

@available(iOS 17.0, *)
private final class TGMessageMenuHost: NSObject, ObservableObject, UIContextMenuInteractionDelegate {
    private lazy var interaction = UIContextMenuInteraction(delegate: self)
    private let anchors = NSHashTable<TGMenuSource.Anchor>.weakObjects()
    private var receipts: Task<Void, Never>?
    private var panel: TGReactionWindow?
    private var target: UIView?
    private var backdrop: UIVisualEffectView?
    private var active: TGMenuContent?
    private var pending: (() -> Void)?

    func attach(_ anchor: TGMenuSource.Anchor, scroll: UIScrollView) {
        anchors.add(anchor)
        if interaction.view !== scroll {
            interaction.view?.removeInteraction(interaction)
            scroll.addInteraction(interaction)
        }
    }

    private func finish(_ work: @escaping () -> Void) {
        pending = work
        interaction.dismissMenu()
    }

    func dismiss() {
        guard panel != nil else { return }
        pending = nil
        interaction.dismissMenu()
        close()
    }

    private func close(animator: UIContextMenuInteractionAnimating? = nil) {
        let overlay = panel, blur = backdrop, anchor = target
        let animate = active?.store.theme.reduceMotion == false
        active = nil
        backdrop = nil
        receipts?.cancel()
        receipts = nil
        panel = nil
        target = nil
        let remove = {
            overlay?.isHidden = true
            blur?.removeFromSuperview()
            anchor?.removeFromSuperview()
        }
        if animate, let animator {
            animator.addAnimations { overlay?.alpha = 0; blur?.effect = nil }
            animator.addCompletion { remove() }
        } else { remove() }
    }

    func contextMenuInteraction(_ interaction: UIContextMenuInteraction, willEndFor configuration: UIContextMenuConfiguration,
                                animator: UIContextMenuInteractionAnimating?) {
        let work = pending
        pending = nil
        close(animator: animator)
        if let animator, let work { animator.addCompletion(work) } else { work?() }
    }

    func contextMenuInteraction(_ interaction: UIContextMenuInteraction,
                                configuration: UIContextMenuConfiguration,
                                highlightPreviewForItemWithIdentifier identifier: NSCopying) -> UITargetedPreview? {
        guard let target else { return nil }
        return UITargetedPreview(view: target)
    }

    func contextMenuInteraction(_ interaction: UIContextMenuInteraction,
                                configurationForMenuAtLocation location: CGPoint) -> UIContextMenuConfiguration? {
        guard let view = interaction.view, let source = anchors.allObjects.first(where: {
            $0.window != nil && $0.isDescendant(of: view) && $0.bounds.contains($0.convert(location, from: view))
        }), let window = source.window, let scene = window.windowScene, let content = source.content?() else { return nil }
        let message = content.message, store = content.store, conversation = content.conversation
        let overlay = TGReactionWindow(windowScene: scene)
        active = content
        overlay.windowLevel = .normal + 1
        let parent = UIViewController()
        parent.view.backgroundColor = .clear
        overlay.rootViewController = parent
        panel = overlay
        let root = parent.view!
        let bounds = window.bounds.inset(by: window.safeAreaInsets).insetBy(dx: 14, dy: 8)
        let width = max(1, min(bounds.width, 370))
        let x = min(max(source.convert(source.bounds, to: window).midX - width / 2, bounds.minX), bounds.maxX - width)
        // Leave the native menu room below even for media and long quotes.
        let maxMessage = min(174, max(48, bounds.height * 0.3 - 61))
        let body = VStack(alignment: message.out ? .trailing : .leading, spacing: 10) {
            if !message.service {
                TGQuickReactions(store: store, conversation: conversation, message: message, modern: true,
                                  expand: content.chat.kind != "secret", choose: { [weak self] value in
                    self?.finish { Task { await conversation.react(message.id, value) } }
                }, more: { [weak self] in
                    self?.finish { Task { await conversation.showReactions(message) } }
                })
                .overlay(alignment: message.out ? .bottomTrailing : .bottomLeading) {
                    Circle().fill(.regularMaterial).frame(width: 13, height: 13)
                        .offset(x: (message.out ? -1 : 1) * width * 0.34, y: 6)
                        .allowsHitTesting(false)
                }
            }
            TGModernMessageView(store: store, chat: content.chat, message: message,
                                replied: conversation.message(message.replyTo))
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxHeight: maxMessage, alignment: .top).clipped()
                .background(store.theme.bubbles ? .clear : store.theme.panel, in: RoundedRectangle(cornerRadius: 16))
                .allowsHitTesting(false)
        }
        .frame(width: width).environment(\.tgTheme, store.theme)
        let controller = UIHostingController(rootView: body)
        controller.safeAreaRegions = []
        controller.view.backgroundColor = .clear
        let height = controller.sizeThatFits(in: CGSize(width: width, height: .greatestFiniteMagnitude)).height
        controller.view.frame = CGRect(x: x, y: bounds.minY, width: width, height: height)
        parent.addChild(controller)
        root.addSubview(controller.view)
        controller.didMove(toParent: parent)
        overlay.bar = message.service ? .zero : CGRect(x: x, y: bounds.minY, width: width, height: 52)
        let anchor = UIView(frame: CGRect(x: message.out ? x + width - 250 : x,
                                          y: bounds.minY + height + 6, width: 250, height: 2))
        anchor.isUserInteractionEnabled = false
        window.addSubview(anchor)
        target = anchor
        return UIContextMenuConfiguration(previewProvider: nil, actionProvider: { _ in content.menu(read: nil) })
    }

    func contextMenuInteraction(_ interaction: UIContextMenuInteraction, willDisplayMenuFor configuration: UIContextMenuConfiguration,
                                animator: UIContextMenuInteractionAnimating?) {
        guard let content = active, let window = target?.window else { return }
        let effect = UIBlurEffect(style: .systemThinMaterialDark)
        let blur = UIVisualEffectView()
        blur.frame = window.bounds
        blur.isUserInteractionEnabled = false
        if let target { window.insertSubview(blur, belowSubview: target) }
        backdrop = blur
        if let animator, !content.store.theme.reduceMotion, let overlay = panel {
            overlay.alpha = 0
            animator.addAnimations { overlay.alpha = 1; blur.effect = effect }
        } else { blur.effect = effect }
        panel?.isHidden = false
        receipts = Task {
            if let value = await content.conversation.readLine(content.message, chat: content.chat), !Task.isCancelled {
                interaction.updateVisibleMenu { _ in content.menu(read: value) }
            }
        }
    }
}

@available(iOS 17.0, *)
private struct TGMenuSource: UIViewRepresentable {
    let host: TGMessageMenuHost
    let content: () -> TGMenuContent
    final class Anchor: UIView {
        weak var host: TGMessageMenuHost?
        var content: (() -> TGMenuContent)?
        override func didMoveToWindow() {
            super.didMoveToWindow()
            guard window != nil else { return }
            var parent = superview
            while let view = parent {
                if let scroll = view as? UIScrollView {
                    host?.attach(self, scroll: scroll)
                    break
                }
                parent = view.superview
            }
        }
    }

    func makeUIView(context: Context) -> Anchor {
        let view = Anchor()
        view.host = host
        view.isUserInteractionEnabled = false
        return view
    }

    func updateUIView(_ uiView: Anchor, context: Context) { uiView.content = content }
}
