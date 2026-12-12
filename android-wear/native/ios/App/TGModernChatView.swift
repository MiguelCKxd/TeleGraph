// 4.0 phase 2b: the open chat in «Moderno» on iOS. The same conversation as «Clásico»
// (TGChatView.swift) with the system's look: bubbles with the person's «Bubble corners», who wrote in
// groups, the answered message inside the bubble, ticks as symbols, reactions as chips; the message
// sheet lifts the message with its reactions and actions, a swipe answers it, and the
// composer is a round field with a round «send». As native/android/App/TGModernChatView.kt.
import SwiftUI

@available(iOS 17.0, *)
struct TGModernChatScreen: View {
    @Environment(\.tgWindowWide) private var wideWindows
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let seed: TGChat
    /// Phase 3e: the forum topic shown instead of the chat itself.
    var topic: TGForumTopic?
    /// Phase 3j: the channel post whose comments are shown (`seed` is then the channel).
    var comments: Int64?
    @ObservedObject private var conversation: TGConversation
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @Environment(\.dismiss) private var dismiss
    @State private var pressed: TGMessage?
    @State private var afterMenu: (() -> Void)?
    /// Phase 3j: «Clear history», «Leave» or «Delete chat», asked before it happens.
    @State private var ending: TGEnding?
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
            .modifier(TGChatAudioScope(revision: store.revision, active: mine && viewer == nil))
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
                Text(latest.quote).font(theme.font(.footnote)).foregroundStyle(theme.secondary).lineLimit(2)
            }
            Spacer(minLength: 0)
            if count > 1 { Image(systemName: "list.bullet").font(.footnote).foregroundStyle(theme.secondary) }
        }
        .padding(.horizontal, 14).padding(.vertical, 6)
        .background(theme.fill(theme.bar))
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
            } else if conversation.lines.isEmpty {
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
                                                quickReact: { react(message, conversation.reactionChoices.first) },
                                                react: { react(message, $0) }, view: { view(message) },
                                                jump: { if let id = message.replyTo { Task { await conversation.jump(id) } } })
                                .accessibilityActions {
                                    if !message.service {
                                        ForEach(conversation.reactionChoices, id: \.self) { value in
                                            Button(value) { react(message, value) }
                                        }
                                    }
                                    menu(message)
                                }
                                .simultaneousGesture(LongPressGesture().onEnded { _ in
                                    TGHaptics.tap()
                                    pressed = message
                                })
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
        .toolbar {
            ToolbarItem(placement: .principal) {
                Button { profile = true } label: { title }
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
        .sheet(item: $pressed, onDismiss: {
            let action = afterMenu
            afterMenu = nil
            action?()
        }) { message in
            messageSheet(message)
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
                TGTopicIcon(topic: (mine ? conversation.topic : nil) ?? topic, size: 34)
            } else {
                TGModernChatAvatar(store: store, chat: whole, size: 34)
                    .tgZoomSource(whole.id, in: hero, !theme.reduceMotion)
            }
            VStack(alignment: .leading, spacing: 0) {
                Text(heading).font(theme.font(.subheadline)).accessibilityAddTraits(.isHeader)
                    .fontWeight(TGTheme.weight(theme.presentation.titleWeight))
                    .foregroundStyle(theme.title).tgReadableLines()
                let typing = chats.isTyping(chat.id) && topic == nil && comments == nil
                // In a topic, under its name: the group's; in a post's comments, the channel's.
                let status = comments != nil ? whole.name : topic != nil ? chat.name : typing ? store.t("Typing…")
                    : mine && !conversation.status.isEmpty ? conversation.status : chat.online ? store.t("Online") : nil
                if let status {
                    Text(status).font(theme.font(.caption2)).foregroundStyle(typing ? theme.strong : theme.secondary)
                        .contentTransition(.opacity)
                }
            }
        }
        .accessibilityElement(children: .combine)
    }

    private func react(_ message: TGMessage, _ value: String?) {
        guard let value else { return }
        Task { await conversation.react(message.id, value) }
    }

    /// Keep reactions above the preview even when the actions need to scroll.
    private func messageSheet(_ message: TGMessage) -> some View {
        VStack(spacing: 8) {
            if !message.service {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 4) {
                        ForEach(conversation.reactionChoices, id: \.self) { value in
                            let chosen = message.reactions.contains { $0.value == value && $0.chosen }
                            Button {
                                pressed = nil
                                react(message, value)
                            } label: {
                                Text(value).font(theme.font(.title2)).frame(width: 44, height: 44)
                                    .background(chosen ? theme.selected : Color.clear, in: Circle())
                            }
                            .accessibilityAddTraits(chosen ? .isSelected : [])
                        }
                    }
                }
                .scrollBounceBehavior(.basedOnSize)
                .padding(6).background(theme.fill(theme.background), in: Capsule())
            }
            ScrollView {
                VStack(spacing: 4) {
                    TGModernMessageView(store: store, chat: chat, message: message, replied: conversation.message(message.replyTo))
                        .allowsHitTesting(false).padding(.vertical, 8)
                    menu(message)
                }
            }
        }
        .padding(.horizontal, 16).padding(.top, 24)
        .presentationDetents([.fraction(0.82), .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.fill(theme.panel))
        .preferredColorScheme(theme.dark ? .dark : .light)
        .environment(\.tgTheme, theme)
    }

    /// Wait for dismissal before opening another sheet or focusing the composer.
    private func menuButton<L: View>(role: ButtonRole? = nil, action: @escaping () -> Void,
                                     @ViewBuilder label: () -> L) -> some View {
        Button(role: role) {
            if pressed == nil { action() }
            else { afterMenu = action; pressed = nil }
        } label: {
            label().frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                .padding(.horizontal, 12).contentShape(Rectangle())
        }
        .font(theme.font(.body)).foregroundStyle(role == .destructive ? theme.danger : theme.text)
        .background(theme.fill(theme.background), in: RoundedRectangle(cornerRadius: 12))
    }

    @ViewBuilder
    private func menu(_ message: TGMessage) -> some View {
        let secret = chat.kind == "secret"
        if !secret && message.editable {
            menuButton { conversation.startEditing(message.id) } label: { Label(store.t("Editar"), systemImage: "pencil") }
        }
        if !message.service {
            menuButton { conversation.reply(message.id) } label: { Label(store.t("Responder"), systemImage: "arrowshape.turn.up.left") }
        }
        if !message.body.isEmpty {
            menuButton {
                UIPasteboard.general.string = message.body
                store.toast = store.t("Copiado.")
            } label: { Label(store.t("Copy text"), systemImage: "doc.on.doc") }
            menuButton { conversation.tool = .selectText(message.body) } label: {
                Label(store.t("Select text"), systemImage: "selection.pin.in.out")
            }
        }
        if message.kind == "sticker", let sticker = message.stickerID {
            menuButton { conversation.tool = .pack(id: sticker, custom: false) } label: {
                Label(store.t("View pack"), systemImage: "square.grid.2x2")
            }
        }
        if !secret && !message.service && !message.body.isEmpty && message.poll == nil {
            menuButton { conversation.tool = .languages(message) } label: { Label(store.t("Translation"), systemImage: "translate") }
            menuButton { Task { await conversation.summarize(message) } } label: {
                Label(store.t("Summarize with Telegram AI"), systemImage: "text.redaction")
            }
        }
        if !secret && (message.voice || message.round) {
            menuButton { Task { await conversation.transcribe(message) } } label: {
                Label(store.t("Transcribe audio"), systemImage: "waveform")
            }
        }
        if message.kind != nil && !message.service && message.poll == nil {
            ForEach([("Open", "file", "arrow.up.forward.app"), ("Save", "save", "square.and.arrow.down"),
                     ("Share", "share", "square.and.arrow.up")], id: \.1) { label, action, symbol in
                menuButton { Task { await store.downloads.start(peer: chat.id, message: message, action: action) } } label: {
                    Label(store.t(label), systemImage: symbol)
                }
            }
        }
        if let link = message.link {
            menuButton { store.expectExternal(); UIApplication.shared.open(link) } label: { Label(store.t("Open link"), systemImage: "safari") }
            menuButton {
                UIPasteboard.general.string = link.absoluteString
                store.toast = store.t("Copiado.")
            } label: { Label(store.t("Copy link"), systemImage: "link") }
        }
        if !message.service {
            if chat.forwards([message]) {
                menuButton { store.sharing.showSoon(.messages(peer: chat.id, ids: [message.id])) } label: {
                    Label(store.t("Reenviar"), systemImage: "arrowshape.turn.up.right")
                }
                menuButton { Task { await conversation.saveToSaved([message.id]) } } label: {
                    Label(store.t("Save to Saved Messages"), systemImage: "bookmark")
                }
            }
            if chat.kind != "secret" {
                let pinned = conversation.isPinned(message.id)
                menuButton { Task { await conversation.pin(message.id, unpin: pinned) } } label: {
                    Label(store.t(pinned ? "Desfijar" : "Fijar"), systemImage: pinned ? "pin.slash" : "pin")
                }
            }
            if !secret && !message.out {
                menuButton { Task { await conversation.report(message.id) } } label: {
                    Label(store.t("Denunciar mensaje"), systemImage: "exclamationmark.bubble")
                }
            }
            menuButton { conversation.toggleSelected(message.id) } label: { Label(store.t("Select"), systemImage: "checkmark.circle") }
            if !secret {
                menuButton { Task { await conversation.showReactions(message) } } label: {
                    Label(store.t("Reactions"), systemImage: "face.smiling")
                }
            }
        }
        if chat.deletesForMe {
            menuButton(role: .destructive) { Task { await conversation.delete(message.id, everyone: false) } } label: {
                Label(store.t("Eliminar"), systemImage: "trash")
            }
        }
        if chat.deletesForEveryone(message) {
            menuButton(role: .destructive) { Task { await conversation.delete(message.id, everyone: true) } } label: {
                Label(store.t("Eliminar para todos"), systemImage: "trash.fill")
            }
        }
        // Phase 3g: when it was edited, and when it was read (a menu cannot wait for Telegram: it asks on a tap).
        let edited = conversation.editedLine(message)
        if edited != nil || conversation.knowsReadTime(message, chat: chat) {
            Section {
                if let edited { Text(edited) }
                if conversation.knowsReadTime(message, chat: chat) {
                    menuButton {
                        Task {
                            if let line = await conversation.readLine(message, chat: chat, quiet: false) { store.toast = line }
                        }
                    } label: { Label(store.t("Read time"), systemImage: "checkmark.message") }
                }
            }
        }
    }
}

/// A message: a bubble (or the web's plain line without «Burbujas»), a centred note for services.
@available(iOS 17.0, *)
struct TGModernMessageView: View {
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

    private func senderColor(_ message: TGMessage?) -> Color? {
        guard let color = message?.color else { return nil }
        return Color(hex: TGChat.palette[((color % 7) + 7) % 7].1)
    }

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

    @ViewBuilder private var bubble: some View {
        let filled = theme.bubbles && message.out
        // «Color de burbujas …» with black or white over it, or Moderno's own: mine in the accent.
        let chosen = theme.bubbles ? (message.out ? theme.bubbleOut : theme.bubbleIn) : nil
        let ink = (theme.bubbles ? theme.bubbleInk(out: message.out) : nil) ?? (filled ? theme.background : theme.text)
        let tinted = filled || chosen != nil
        let quiet = tinted ? ink.opacity(0.72) : theme.muted
        // A sticker on its own goes without a bubble, as in the system's chat apps.
        let bare = message.kind == "sticker" && message.body.isEmpty && message.replyTo == nil && message.forwarded == nil
        let fill: Color = bare ? .clear : chosen ?? (filled ? theme.strong : theme.bubbles ? theme.panel : .clear)
        return VStack(alignment: .trailing, spacing: 3) {
          VStack(alignment: .leading, spacing: 3) {
            if !theme.bubbles || (!message.out && chat.kind == "group") {
                Text(message.who(store, chat)).font(theme.font(.subheadline, bold: true))
                    .foregroundStyle(senderColor(message) ?? theme.strong).tgReadableLines()
            }
            if message.forwarded != nil {
                Label(store.t("reenviado"), systemImage: "arrowshape.turn.up.right.fill")
                    .font(theme.font(.footnote)).foregroundStyle(quiet)
            }
            if message.replyTo != nil {
                HStack(spacing: 0) {
                    Rectangle().fill(tinted ? ink : senderColor(replied) ?? theme.strong).frame(width: 3)
                    VStack(alignment: .leading, spacing: 0) {
                        Text(replied?.who(store, chat) ?? "↩").font(theme.font(.footnote, bold: true))
                            .foregroundStyle(tinted ? ink : senderColor(replied) ?? theme.strong).tgReadableLines()
                        if let replied { Text(replied.quote).font(theme.font(.footnote)).foregroundStyle(quiet).tgReadableLines() }
                    }
                    .padding(.horizontal, 8).padding(.vertical, 4)
                }
                .background(ink.opacity(0.08))
                .clipShape(RoundedRectangle(cornerRadius: 6, style: .continuous))
                .onTapGesture { jump?() }
                .accessibilityAddTraits(jump == nil ? [] : .isButton)
                .accessibilityHint(store.t("Go to message"))
            }
            if message.visual {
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
                TGMessageBody(store: store, conversation: store.conversation, message: message, font: theme.font(.body), ink: ink,
                              linkColor: tinted ? ink : theme.strong, quiet: quiet, modern: true)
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
            .font(theme.font(.caption2)).foregroundStyle(quiet)
        }
        .padding(.horizontal, 12).padding(.vertical, 7)
        .background(fill, in: theme.modernBubbleShape)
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
            if !pending.text.isEmpty { Text(pending.text).font(theme.font(.body)).foregroundStyle(ink).tgMessageText(theme) }
            HStack(spacing: 4) {
                if pending.files { Image(systemName: "paperclip") }
                if pending.failed && !pending.error.isEmpty { Text(pending.error).tgReadableLines() }
                Image(systemName: pending.failed ? "exclamationmark.triangle.fill" : "clock")
            }
            .font(theme.font(.caption2))
            .foregroundStyle(pending.failed && !theme.bubbles ? theme.danger : ink.opacity(0.72))
        }
        .padding(.horizontal, 12).padding(.vertical, 7)
        .background(theme.bubbles ? theme.bubbleOut ?? theme.strong : .clear, in: theme.modernBubbleShape)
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
                    Rectangle().fill(theme.strong).frame(width: 2, height: 34)
                    VStack(alignment: .leading, spacing: 0) {
                        Text(conversation.editing != nil ? store.t("Editando mensaje") : target.who(store, chat))
                            .font(theme.font(.footnote, bold: true)).foregroundStyle(theme.strong).tgReadableLines()
                        Text(target.quote).font(theme.font(.footnote)).foregroundStyle(theme.muted).tgReadableLines()
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    Button {
                        if conversation.editing != nil { conversation.cancelEditing() } else { conversation.reply(nil) }
                    } label: { Image(systemName: "xmark").foregroundStyle(theme.muted) }
                    .accessibilityLabel(store.t("Cancelar"))
                }
                .padding(.horizontal, 8)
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
                            .frame(width: 40, height: 44)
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
                Button {
                    if audio { attaching = .voice }
                    else if ready { Task { await conversation.submit() } }
                } label: {
                    Image(systemName: audio ? "mic.fill" : conversation.editing != nil ? "checkmark" : "arrow.up")
                        .font(.system(size: 18, weight: .semibold))
                        .foregroundStyle(theme.background)
                        .frame(width: 44, height: 44)
                        .background(theme.strong, in: Circle())
                }
                .disabled(conversation.uploading > 0)
                .opacity(ready || audio ? 1 : 0.4)
                .animation(theme.spring, value: ready)
                .accessibilityLabel(store.t(audio ? "Voice message" : conversation.editing == nil ? "Enviar" : "Save"))
                // Phase 3f: holding it (app.js sendOptions).
                .contextMenu { if !audio { sendMenu } }
                .accessibilityActions { if !audio { sendMenu } }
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
