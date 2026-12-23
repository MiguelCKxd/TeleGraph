// 4.0 phase 2b: the open chat in «Moderno» on iOS. The same conversation as «Clásico»
// (TGChatView.swift) with the system's look: bubbles with the person's «Bubble corners», who wrote in
// groups, the answered message inside the bubble, ticks as symbols, reactions as chips; the message
// menu lifts the message with its reactions and actions, a swipe answers it, and the
// composer is a round field with a round «send». As native/android/App/TGModernChatView.kt.
import SwiftUI

/// Forward just the mode, keeping keyboard frame changes local to the composer.
private struct TGCompactPhoneComposer: PreferenceKey {
    static let defaultValue = false
    static func reduce(value: inout Bool, nextValue: () -> Bool) {
        value = value || nextValue()
    }
}

@available(iOS 17.0, *)
struct TGModernChatScreen: View {
    @Environment(\.tgWindowWide) private var wideWindows
    @Environment(\.layoutDirection) private var headingDirection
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
    private var theme: TGTheme {
        themeMemo.theme(baseTheme, wallpapers.look.palette(chat.id, dark: baseTheme.dark),
                        source: wallpapers.look.source(chat.id, dark: baseTheme.dark))
    }
    /// 5.1: the chat's theme made once, not on each of the many times the screen reads it while drawing.
    @State private var themeMemo = TGChatThemeMemo()
    @Environment(\.tgNavigate) private var navigate
    @Environment(\.dismiss) private var dismiss
    /// Phase 3j: «Clear history», «Leave» or «Delete chat», asked before it happens.
    @State private var ending: TGEnding?
    @StateObject private var messageMenu = TGMessageMenuHost()
    @State private var cloud: TGCloudEntry?
    @State private var profile = false
    @Environment(\.tgChatProfileIDs) private var profileIDs
    @Environment(\.tgChatProfileSpace) private var profileSpace
    private var showingProfile: Bool { profile || profileIDs?.contains(seed.id) == true }
    private var splitDetail: Bool { profileIDs != nil && profileSpace == nil }

    /// A local boolean destination on top of a path-bound stack can
    /// repeatedly invalidate UIKit layout before the first profile frame.
    /// Push on the existing stack, keeping the conversation alive.
    private func openProfile() {
        guard profileIDs != nil else { profile = true; return }
        navigate(.profile(whole, fromChat: true))
    }
    @State private var saved = TGSavedMode()
    private var isSaved: Bool { topic == nil && comments == nil && whole.isSelf }
    @State private var viewer: TGViewerRequest?
    @State private var stickerPhoto: TGStickerRequest?
    /// Phase 3c: the question before deleting the chosen messages.
    @State private var deleting = false
    /// 5.1: the keyboard's height kept while the sticker panel stands in for it (TGKeyboardHold).
    @State private var keyboardHold: CGFloat = 0
    @State private var compactComposer = false
    @Namespace private var hero
    /// 5.1 (M23): a chat photo grows into the viewer and the viewer shrinks back into the tile of the page it closes
    /// on (iOS 18 and later; not with Reduce Motion, where the viewer fades as before).
    @Namespace private var media
    @State private var mediaFocus = TGViewerFocus()
    private var mediaZoom: TGViewerZoom? { theme.reduceMotion ? nil : TGViewerZoom(space: media, focus: mediaFocus) }
    /// 4.3 (point 16): where the header's photo is, on screen. It sits in the system's bar, which iOS does not
    /// take as the source of a zoom (the profile grew from the middle of the screen), so the source is a copy
    /// of the photo laid over it in the chat itself. Only that copy reads it (TGModernPhotoSource).
    @State private var photoFrame = TGPhotoFrame()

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
    /// 5.1.1: Telegram's search in this chat is open.
    private var searching: Bool { mine && conversation.finding }
    /// 5.1.1: the chat's width, so the search field and «Cancelar» fill the bar (the bar's middle does not stretch).
    @State private var barWidth: CGFloat = 0
    @State private var expandedPicker = false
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
            .onChange(of: store.locked) { if store.locked { messageMenu.dismiss() } }
            .onChange(of: conversation.peer) { messageMenu.dismiss() }
            .onChange(of: store.revision) { messageMenu.dismiss() }
            // 5.1: the draft is saved as the app leaves (it waited 0.8 s, and a phone call or the Home gesture lost it).
            // 5.1.1: watched apart (`tgOnScenePhase`): read by this screen, it was made again whole each time a Mac
            // window gained or lost the focus.
            .tgOnScenePhase { phase in
                if phase != .active { messageMenu.dismiss(); conversation.flushDraft() } else { conversation.refreshPinnedSoon() }
            }
            .modifier(TGChatAudioScope(store: store, revision: store.revision, active: mine && viewer == nil && stickerPhoto == nil))
            .fullScreenCover(item: $stickerPhoto) { request in
                TGPhotoEditor(store: store, sticker: request).environment(\.tgTheme, theme)
            }
            .fullScreenCover(item: $viewer) { request in
                TGViewer(store: store, request: request, modern: true, jumpInChat: { id in
                    guard mine, conversation.peer == request.peer else { return }
                    await conversation.jump(id)
                }) { tgPresentViewer($viewer, nil, zoom: mediaZoom?.focus) }
                .environment(\.tgTheme, theme)
                .tgViewerZoomTarget(mediaZoom)
            }
            // Above the cover, so the list's tiles and the viewer in the cover both see it.
            .environment(\.tgViewerZoom, mediaZoom)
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
            .modifier(TGDeleteQuestion(store: store, conversation: conversation, modern: true,
                                       peerName: chat.kind == "user" && !whole.isSelf ? whole.name : nil))
    }

    /// The pinned messages under the bar: the latest one; a tap goes to it, or offers them all.
    @ViewBuilder
    private func pinnedBar(_ latest: TGMessage) -> some View {
        let count = conversation.pinned.count
        let label = HStack(spacing: 10) {
            Image(systemName: "pin.fill").font(.footnote).foregroundStyle(theme.accentFill(theme.strong))
            Rectangle().fill(theme.accentFill(theme.strong)).frame(width: 2, height: 30)
            VStack(alignment: .leading, spacing: 0) {
                Text(store.t("Pinned messages") + (count > 1 ? " (\(count))" : ""))
                    .font(theme.font(.footnote, bold: true)).foregroundStyle(theme.accentFill(theme.strong)).lineLimit(1)
                TGInlineLabel(store: store, text: latest.quote(store), emoji: latest.emoji).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).lineLimit(2)
            }
            Spacer(minLength: 0)
            if count > 1 { Image(systemName: "list.bullet").font(.footnote).foregroundStyle(theme.secondaryStyle) }
        }
        .padding(.horizontal, 14).padding(.vertical, 6)
        // 4.0.2: «Modo transparente» and «Translúcido»: an island of glass under the bar, not a band across it.
        .background(theme.glassChat ? AnyShapeStyle(Color.clear) : theme.barFill)
        .tgGlassIsland(theme)
        .contentShape(Rectangle())
        // Phase 4b: like the system's bars it stops growing at the largest standard text size (with the accessibility
        // sizes it took a third of the screen, and turned sideways almost all of it); held, it shows its words large.
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
        .accessibilityShowsLargeContentViewer { Text(store.t("Pinned messages") + ": " + latest.quote(store)) }
        if count > 1 {
            Menu {
                ForEach(conversation.pinned) { message in
                    Button(String(message.quote(store).prefix(60)).isEmpty ? "…" : String(message.quote(store).prefix(60))) {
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
        let ids = theme.menuOrder(.messageSelection).visible
        return VStack(spacing: 10) {
            HStack {
                Text(store.t("Selected") + ": \(chosen.count)").font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.textStyle)
                Spacer()
                if ids.first == "select_all" { Button(store.t("Select all")) { conversation.selectAll() } }
                Button(store.t("Cancelar")) { conversation.clearSelection() }
            }
            .font(theme.font(.subheadline))
            .tgReadableLines()
            .minimumScaleFactor(0.75)
            HStack {
                ForEach(ids.dropFirst(ids.first == "select_all" ? 1 : 0), id: \.self) { id in
                    switch id {
                    case "select_all":
                        selectionTool("checkmark.circle", store.t("Select all")) { conversation.selectAll() }
                    case "copy":
                        selectionTool("doc.on.doc", store.t("Copy text")) {
                            UIPasteboard.general.string = conversation.transcript(chosen, chat: chat)
                            store.toast = store.t("Copiado.")
                            conversation.clearSelection()
                        }
                    case "forward" where forwards:
                        selectionTool("arrowshape.turn.up.right", store.t("Forward message")) {
                            store.sharing.show(.messages(peer: chat.id, ids: chosen.map(\.id)))
                            conversation.clearSelection()
                        }
                    case "save_messages" where forwards:
                        selectionTool("bookmark", store.t("Save to Saved Messages")) {
                            Task { if await conversation.saveToSaved(chosen.map(\.id)) { conversation.clearSelection() } }
                        }
                    case "delete" where chat.deletesForMe || chosen.allSatisfy({ chat.deletesForEveryone($0) }):
                        selectionTool("trash", store.t("Eliminar"), danger: true) { deleting = true }
                    default: EmptyView()
                    }
                }
            }
        }
        .tint(theme.controlStrong)
        .padding(.horizontal, 16).padding(.vertical, 10)
        .background(theme.barFill)
        .transition(.move(edge: .bottom).combined(with: .opacity))
    }

    private func selectionTool(_ symbol: String, _ label: String, danger: Bool = false, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: 19, weight: .medium))
                .foregroundStyle(danger ? AnyShapeStyle(theme.danger) : theme.controlStrongStyle)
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
        var reply: (@MainActor (TGMessage) -> Void)?
        if conversation.canWrite { reply = { (picture: TGMessage) in conversation.reply(picture.id, focusAfter: .milliseconds(450)) } }
        tgPresentViewer($viewer, TGViewerRequest(peer: chat.id, title: heading,
                                                 selected: message, items: { conversation.messages },
                                                 more: { await conversation.older(); return !conversation.reachedStart },
                                                 reply: reply), zoom: mediaZoom?.focus)
    }

    private var screen: some View {
        Group {
            if !mine {
                // 5.1: another chat's messages are still in the conversation: an empty list with the loading row
                // where the list draws it, instead of a spinner over the whole screen.
                TGOpeningList(store: store)
            } else if conversation.rowsEmpty && !conversation.loading && conversation.firstPage == .ready {
                TGGreeting(store: store, chat: chat, conversation: conversation)
            } else {
                let look = TGRowLook(store)
                // 5.1: 2 points inside a run of one author's messages, 8 between runs (TGChatRows.run).
                TGConversationList(conversation: conversation, menuHost: messageMenu, spacing: 2,
                                   padding: EdgeInsets(top: 8, leading: 10, bottom: compactComposer ? 2 : 8, trailing: 10)) { line in
                    switch line {
                    case .message(let message):
                        // 5.1: one structure while choosing or not: only the mark's slot comes and goes, and the
                        // bubble keeps its identity (a sticker no longer restarts, the mark slides in, nothing snaps).
                        // What choosing turns off is turned off by flags, not by another view.
                        let chosen = conversation.selection
                        let selecting = chosen != nil
                        let picked = chosen.map { message.albumIDs.allSatisfy($0.contains) } ?? false
                        let shown = message.albumCarrier
                        let run = conversation.rows.run(message.id, tails: theme.bubbles && theme.presentation.bubbleTails,
                                                        saved: chat.isSelf, unread: conversation.firstUnread)
                        HStack(alignment: .center, spacing: selecting && !message.service ? 8 : 0) {
                            if selecting && !message.service {
                                Image(systemName: picked ? "checkmark.circle.fill" : "circle")
                                    .font(.title3).foregroundStyle(picked ? theme.controlStrong : theme.secondary)
                                    .contentTransition(.symbolEffect(.replace))
                                    .transition(.move(edge: .leading).combined(with: .opacity))
                            }
                            TGModernMessageView(store: store, chat: chat, message: message, replied: conversation.message(message.replyTo),
                                                translation: conversation.translation(shown),
                                                showsOriginal: conversation.originals.contains(shown.id),
                                                quickReact: { if conversation.selection == nil { TGHaptics.tap(); react(message, conversation.doubleTapReaction) } },
                                                react: { react(message, $0) }, view: { view(message) }, viewItem: { view($0) },
                                                picked: message.visualAlbum ? chosen : nil,
                                                pick: { conversation.toggleSelected([$0]) },
                                                jump: { if let id = message.replyTo { conversation.returnTo.append(message.id); Task { await conversation.jump(id) } } },
                                                forward: { conversation.openForwardOrigin(message.id, navigate: navigate) },
                                                look: look, top: run.top, bottom: run.bottom)
                                .equatable()
                                .allowsHitTesting(!selecting || message.visualAlbum)
                                .accessibilityActions {
                                    if !selecting {
                                        TGModernRowActions(message: message, chat: chat, choices: conversation.reactionChoices,
                                                           pinned: conversation.isPinned(message.id), language: store.language,
                                                           canReply: conversation.canReply,
                                                           canQuote: conversation.editing == nil && conversation.attachments.isEmpty
                                                               && conversation.discussion == nil && !conversation.preview,
                                                           menuOrder: theme.presentation.menuCSV["menu_message"],
                                                           react: { react(message, $0) }, actions: { actions(message) })
                                            .equatable()
                                    }
                                }
                                .environment(\.tgMenuLink, selecting ? nil : TGMenuLink(host: messageMenu, message: message, modern: true) {
                                    TGMenuContent(store: store, conversation: conversation, chat: chat,
                                                  message: message, actions: actions(message))
                                })
                                .tgSwipeToReply(!message.service && !selecting && conversation.canReply, rtl: store.rtl) { conversation.reply(message.id) }
                        }
                        .background(picked ? theme.selected.opacity(0.6) : .clear, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                        .padding(.top, run.top ? 6 : 0)
                        .contentShape(Rectangle())
                        // While choosing, a tap chooses; otherwise the row takes no tap of its own (`.subviews`).
                        .gesture(TapGesture().onEnded { conversation.toggleSelected(message.albumIDs) },
                                 including: selecting ? .all : .subviews)
                        .accessibilityAddTraits(selecting ? (picked ? [.isButton, .isSelected] : .isButton) : [])
                        .animation(theme.spring, value: selecting)
                    case .pending(let pending):
                        // 5.1: one's first message on its way starts a run unless one's own came last.
                        let joins = conversation.pending.first?.key != pending.key
                            || conversation.messages.last.map { $0.out && !$0.service } == true
                        let run = theme.bubbles && theme.presentation.bubbleTails ? conversation.rows.pendingRun(pending, saved: chat.isSelf) : nil
                        TGModernPendingView(store: store, conversation: conversation, chat: chat, pending: pending, look: look,
                                            tail: run?.bottom == true)
                            .padding(.top, (run?.top ?? !joins) ? 6 : 0)
                    }
                }
            }
        }
        // 5.1.1: the search's results as a list, over the chat.
        .overlay { if mine, conversation.finding { TGChatFinderResults(store: store, finder: conversation.finder, modern: true) } }
        // Phase 3l: the chat's own background (or the interface's picture).
        .background {
            ZStack {
                theme.backdrop
                TGChatBackdropView(store: store, wallpapers: store.wallpapers, peer: chat.id)
                    .environment(\.tgShareChatArt, theme.presentation.chatTopGradient)
            }.ignoresSafeArea()
        }
        .tgIncomingSurface(store.wallpapers, peer: chat.id)
        .overlayPreferenceValue(TGChatHeaderArt.self) { art in
            if theme.presentation.chatTopGradient { TGChatTopFade(sample: art) }
        }
        // Insert these controls after the backdrop so the blur continues
        // behind them and accounts for their actual heights, even with large type.
        .safeAreaInset(edge: .top, spacing: 0) {
            VStack(spacing: 0) {
                if mine, conversation.preview { TGPreviewStrip(store: store, conversation: conversation, modern: true) }
                if mine, !searching, !expandedPicker, let latest = conversation.pinned.first { pinnedBar(latest) }
            }
        }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            // A post starts with the channel id until comments resolves
            // the discussion group. Never compose into that placeholder.
            Group { if !mine || conversation.awaitingThread {
                TGComposerShell(store: store, modern: true)
            } else {
                if conversation.finding {
                    // 5.1.1: while searching, the search's bar stands for the composer (Telegram's).
                    TGChatFinderBar(store: store, finder: conversation.finder, modern: true)
                        .transition(.move(edge: .bottom).combined(with: .opacity))
                } else if conversation.selection != nil {
                    selectionBar(conversation.selected)
                } else if conversation.canJoin, conversation.topic == nil {
                    TGJoinBar(store: store, conversation: conversation, modern: true)
                } else if let reason = conversation.sendBlocked {
                    TGReadOnlyBar(store: store, chats: store.chats, chat: chat, reason: reason, modern: true)
                } else if conversation.canWrite {
                    TGModernComposer(store: store, chat: chat, conversation: conversation, menu: messageMenu, hold: $keyboardHold, availableWidth: barWidth)
                        .modifier(TGCornerRoom())
                } else {
                    // forums.js: a closed topic, or one that is gone, cannot be written to.
                    Label(store.t(conversation.topicGone ? "This topic is no longer available." : "No puedes enviar mensajes a este tema"),
                          systemImage: "lock")
                        .font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle)
                        .frame(maxWidth: .infinity)
                        .padding(14)
                        .background(theme.translucent ? AnyShapeStyle(.bar) : theme.barStyle)
                }
            } }
            // 5.0.1: only the bar under the messages animates when choosing starts or ends: on the whole screen
            // every bubble was replaced by a fade, which flickered.
            .animation(theme.spring, value: conversation.selection == nil)
            .animation(theme.reduceMotion ? nil : theme.spring, value: conversation.finding)
            .animation(theme.spring, value: conversation.canJoin)
            .animation(theme.spring, value: conversation.sendBlocked)
        }
        .modifier(TGSavedShelf(store: store, mode: saved, peer: isSaved && mine ? whole.id : nil,
                               modern: true, focusRevision: conversation.focusRevision))
        .onPreferenceChange(TGCompactPhoneComposer.self) { compactComposer = $0 }
        .tgKeyboardHeld($keyboardHold)
        .onPreferenceChange(TGStickerExpanded.self) { expandedPicker = $0 }
        .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { barWidth = $0 }
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme, chatGradient: theme.presentation.chatTopGradient)
        .tgNoTopBlur(theme)
        .toolbar {
            ToolbarItem(placement: .principal) {
                if searching {
                    // 5.1.1: while searching, the search field and «Cancelar» fill the header (Telegram's, and the
                    // system's own search bar).
                    HStack(spacing: 12) {
                        TGChatFinderField(store: store, finder: conversation.finder, modern: true)
                        Button(store.t("Cancelar")) {
                            UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
                            conversation.endFinding()
                        }
                        .buttonStyle(.plain)
                        .font(theme.font(.body))
                        .foregroundStyle(theme.controlStrongStyle)
                        .fixedSize()
                    }
                    .frame(width: barWidth > 0 ? max(barWidth - 32, 200) : nil)
                    .transition(.opacity)
                } else if isSaved {
                    HStack(spacing: 6) {
                        Button { openProfile() } label: {
                            TGModernChatAvatar(store: store, chat: whole, size: 34)
                                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: {
                                    if !splitDetail, !showingProfile, photoFrame.rect != $0 { photoFrame.rect = $0 }
                                }
                                .contentShape(Rectangle())
                        }
                        .accessibilityLabel(store.t("Profile"))
                        .accessibilityIdentifier("saved.avatar")
                        Button { saved.display(!saved.chats, store: store) } label: {
                            Text(heading).font(theme.ems(1, px: 15 * theme.barFontScale)).fontWeight(.semibold)
                                .lineLimit(1).minimumScaleFactor(0.75).foregroundStyle(theme.titleStyle)
                                .tgTextAlignment(theme, .header)
                                .frame(minHeight: 34).contentShape(Rectangle())
                        }
                        .accessibilityHint(store.t(saved.chats ? "View as Messages" : "View as Chats"))
                        .accessibilityIdentifier("saved.title")
                        .disabled(!mine)
                    }
                    .buttonStyle(.plain)
                    .frame(idealWidth: titleWidth)
                    .tgGlassPill(theme)
                } else {
                    // 4.0.2: «Modo transparente» and «Translúcido»: the name floats on a pill of glass, as the buttons beside it.
                    Button { openProfile() } label: { title.frame(idealWidth: titleWidth).tgGlassPill(theme) }
                        .buttonStyle(.plain)
                        .accessibilityHint(store.t("Profile"))
                        .transition(.opacity)
                }
            }
            ToolbarItem(placement: .topBarTrailing) {
                if wideWindows, comments == nil, !searching {
                    Button { Task { await store.windows.open(whole) } } label: { Image(systemName: "macwindow.badge.plus") }
                        .accessibilityLabel(store.t("Open chat in new window"))
                }
            }
            // Phase 3k: a secret chat's key and timer (app.js «🔒» in the header).
            ToolbarItem(placement: .topBarTrailing) {
                if whole.kind == "secret" && comments == nil && !searching {
                    Button { Task { await store.secrets.show(whole) } } label: { Image(systemName: "lock.fill") }
                        .foregroundStyle(theme.controlStrongStyle)
                        .accessibilityLabel(store.t("Clave de cifrado y autodestrucción"))
                }
            }
            // Phase 3i: «Buscar en el chat» (app.js conversationMenu).
            // 5.1: this and «⋯» are there from the first frame, usable once the chat is open (they came late and
            // pushed the title aside).
            // 5.1.1: Telegram's search in the chat itself, or the sheet with «Búsqueda clásica en el chat».
            ToolbarItem(placement: .topBarTrailing) {
                if !searching {
                    Button {
                        if isSaved { saved.search() }
                        else { conversation.findInChat(classic: theme.presentation.classicChatSearch) }
                    } label: { Image(systemName: "magnifyingglass") }
                        .foregroundStyle(theme.controlStrongStyle)
                        .disabled(!mine)
                        .accessibilityLabel(store.t("Buscar en el chat"))
                }
            }
            // Phase 3j (app.js conversationMenu): the linked discussion, then clearing, leaving or deleting the chat.
            ToolbarItem(placement: .topBarTrailing) {
                if searching {
                    EmptyView()
                } else if comments == nil {
                    let layout = theme.menuOrder(.conversation)
                    Menu {
                        conversationMenu(layout)
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                    .menuOrder(layout.custom ? .fixed : .automatic)
                    .foregroundStyle(theme.controlStrongStyle)
                    .disabled(!mine || conversation.awaitingThread)
                    .accessibilityLabel(store.t("More options"))
                }
            }
        }
        // 5.1.1: while searching, «Cancelar» stands where the way back was (Telegram's).
        .navigationBarBackButtonHidden(searching)
        .onChange(of: seed.id) { _, peer in watch.follow(peer) }
        .tgCloud(store, $cloud, peer: seed.id, topic: topic?.id)
        .tgConversation(conversation, peer: seed.id, topic: topic, comments: comments, channel: whole.name,
                        covered: showingProfile || viewer != nil || stickerPhoto != nil)
        .overlay(alignment: .topLeading) { photoSource }
        .navigationDestination(isPresented: $profile) {
            TGModernProfileScreen(store: store, chats: chats, seed: whole, fromChat: true).tgZoom(whole.id, in: hero, !theme.reduceMotion)
                .modifier(TGLeavingStopsTouches())
        }
    }

    @ViewBuilder private func conversationMenu(_ layout: TGMenuOrder) -> some View {
        let tools = topic == nil ? store.chatTools(chat, inChat: true) { started in navigate(.chat(started)) } : []
        let entries = TGCloudEntry.tools(for: chat)
        if layout.custom {
            ForEach(layout.visible, id: \.self) { id in
                if let tool = tools.first(where: { $0.menuID == id }) {
                    headerTool(tool)
                } else if id == "clear" || id == "delete" {
                    headerEndings(only: id)
                } else if topic == nil && isSaved && TGMenuSurface.saved.contains(id) {
                    savedCommand(id)
                } else {
                    headerCommand(id, entries: entries)
                }
            }
        } else {
            if topic == nil && isSaved {
                Section {
                    ForEach(TGMenuSurface.saved, id: \.self) { id in savedCommand(id) }
                }
            }
            TGModernChatActions(store: store, chats: chats, chat: chat, topic: topic)
            ForEach(entries) { item in headerEntry(item) }
            headerCommand("scheduled", entries: entries)
            if topic == nil {
                headerCommand("discussion", entries: entries)
                Section { ForEach(tools) { tool in headerTool(tool) } }
                Section { headerEndings(only: nil) }
            }
        }
    }

    @ViewBuilder private func savedCommand(_ id: String) -> some View {
        switch id {
        case "as_messages", "as_chats":
            let value = id == "as_chats"
            Button { saved.display(value, store: store, remember: true) } label: {
                Label(store.t(value ? "View as Chats" : "View as Messages"),
                      systemImage: saved.preferred == value ? "checkmark" : (value ? "bubble.left.and.bubble.right" : "list.bullet"))
            }
            .disabled(saved.saving)
            .accessibilityIdentifier(value ? "saved.asChats" : "saved.asMessages")
        case "search_tags":
            Button { saved.search() } label: { Label(store.t("Search by tags"), systemImage: "tag") }
        case "search":
            Button {
                saved.display(false, store: store)
                conversation.findInChat(classic: theme.presentation.classicChatSearch)
            } label: { Label(store.t("Buscar en el chat"), systemImage: "magnifyingglass") }
        default: EmptyView()
        }
    }

    @ViewBuilder private func headerCommand(_ id: String, entries: [TGCloudEntry]) -> some View {
        switch id {
        case "folder", "tv", "tv_disconnect":
            TGModernChatActions(store: store, chats: chats, chat: chat, topic: topic, only: id)
        case "scheduled" where chat.kind != "secret":
            Button { conversation.showScheduled(chat) } label: { Label(store.t("Scheduled messages"), systemImage: "clock") }
        case "discussion" where topic == nil && chat.hasLink:
            Button {
                Task { if let linked = await chats.linkedDiscussion(chat) { navigate(.chat(linked)) } }
            } label: { Label(store.t("Debate vinculado"), systemImage: "bubble.left.and.bubble.right") }
        default:
            if let item = entries.first(where: { $0.id == id }) { headerEntry(item) }
        }
    }

    private func headerEntry(_ item: TGCloudEntry) -> some View {
        Button { cloud = item } label: { Label(store.panelText(item.title), systemImage: item.icon) }
    }

    @ViewBuilder private func headerTool(_ tool: TGChatTool) -> some View {
        if tool.checked {
            Toggle(isOn: Binding(get: { true }, set: { _ in Task { await tool.work() } })) {
                Label(tool.title(modern: true), systemImage: tool.symbol)
            }
        } else {
            Button { Task { await tool.work() } } label: { Label(tool.title(modern: true), systemImage: tool.symbol) }
        }
    }

    @ViewBuilder private func headerEndings(only: String?) -> some View {
        if topic == nil {
            ForEach(store.endings(chat), id: \.ending.id) { item in
                if only == nil || only == (item.ending.clear ? "clear" : "delete") {
                    Button(role: .destructive) { ending = item.ending } label: {
                        Label(item.label, systemImage: item.ending.clear ? "trash" : "rectangle.portrait.and.arrow.right")
                    }
                }
            }
        }
    }

    /// The zoom's source: the header's photo, drawn again where it is (invisibly), outside the bar.
    @ViewBuilder private var photoSource: some View {
        if topic == nil, !splitDetail, !theme.reduceMotion {
            TGModernPhotoSource(store: store, whole: whole, hero: profileSpace ?? hero, photoFrame: photoFrame)
        }
    }

    // A principal toolbar item normally asks for its intrinsic width.
    // Use spare room only when requested. An ideal (not fixed) width lets
    // UIKit shrink the title first in a narrow pane or after a rotation.
    private var titleWidth: CGFloat? {
        guard barWidth > 0, theme.presentation.placement(.header) != .auto else { return nil }
        let count = comments != nil ? 1 : 2 + (wideWindows ? 1 : 0) + (whole.kind == "secret" ? 1 : 0)
        let reserved = CGFloat(count + 1) * 44 + 64 + (theme.glassChat ? 19 : 0)
        return min(320, max(80, barWidth - reserved))
    }

    /// The header: the chat's photo, its name and what it is doing; a tap opens its profile.
    private var title: some View {
        HStack(spacing: 10) {
            if let topic {
                TGTopicIcon(store: store, topic: (mine ? conversation.topic : nil) ?? topic, size: 34)
            } else {
                TGModernChatAvatar(store: store, chat: whole, size: 34)
                    .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: {
                        if !splitDetail, !showingProfile, photoFrame.rect != $0 { photoFrame.rect = $0 }
                    }
            }
            VStack(alignment: theme.presentation.placement(.header).horizontal(rtl: headingDirection == .rightToLeft), spacing: 0) {
                TGInlineLabel(store: store, text: heading, emoji: whole.nameEmoji, status: topic == nil && comments == nil ? whole.emojiStatus : nil)
                    .font(theme.ems(1, px: 15 * theme.barFontScale)).accessibilityAddTraits(.isHeader)
                    .fontWeight(TGTheme.weight(theme.presentation.titleWeight))
                    .foregroundStyle(theme.titleStyle(overriding: topic == nil && comments == nil && !whole.isSelf
                                     ? whole.peerStyle.nameColor(dark: theme.dark, enabled: theme.presentation.peerColors) : nil)).lineLimit(1)
                let typing = watch.typing && topic == nil && comments == nil
                // In a topic, under its name: the group's; in a post's comments, the channel's.
                // 5.1: until the chat says its status, a blank line holds its place (except in «Saved Messages», which
                // has none): the name came centred and jumped up when the status arrived just after the push.
                let status = comments != nil ? whole.name : topic != nil ? chat.name : typing ? store.t("Typing…")
                    : mine && !conversation.status.isEmpty ? conversation.status : chat.online ? store.t("Online")
                    : whole.isSelf || !(conversation.statusPending || !mine) ? nil : " "
                if let status {
                    Text(status).font(theme.ems(1, px: 11 * theme.barFontScale)).lineLimit(1)
                        .foregroundStyle(typing ? theme.strong : theme.secondary)
                        .contentTransition(.opacity)
                        .animation(theme.spring, value: status)
                }
            }
            .tgTextAlignment(theme, .header)
            .frame(maxHeight: 40)
            .minimumScaleFactor(0.65)
        }
        .accessibilityElement(children: .combine)
    }

    private func react(_ message: TGMessage, _ value: String?) {
        guard let value else { return }
        // 4.3: a reaction to an album goes to the message that carries its reactions.
        Task { await conversation.react(message.albumReactor.id, value) }
    }

    private func actions(_ message: TGMessage) -> [TGMessageAction] {
        TGMenuCommands(store: store, conversation: conversation, chat: chat) { stickerPhoto = $0 }.actions(message)
    }
}

/// Where the header's photo is on screen. The photo reports it on every frame of a push, a pop or a back swipe:
/// kept in the screen's own state, each report drew the whole chat again; only the zoom's source reads it here.
@available(iOS 17.0, *)
@MainActor @Observable
final class TGPhotoFrame {
    var rect: CGRect?
}

/// The zoom's source over the chat: a copy of the header's photo, invisible, where the photo is.
@available(iOS 17.0, *)
private struct TGModernPhotoSource: View {
    let store: TGStore
    let whole: TGChat
    let hero: Namespace.ID
    let photoFrame: TGPhotoFrame

    var body: some View {
        if let photoFrame = photoFrame.rect {
            GeometryReader { proxy in
                let origin = proxy.frame(in: .global).origin
                TGModernChatAvatar(store: store, chat: whole, size: photoFrame.width)
                    .opacity(0.001)
                    .tgZoomSource(whole.id, in: hero, true, circle: photoFrame.width)
                    .offset(x: photoFrame.minX - origin.x, y: photoFrame.minY - origin.y)
            }
            .ignoresSafeArea()
            .allowsHitTesting(false)
            .accessibilityHidden(true)
        }
    }
}

/// VoiceOver's actions on a message: its reactions, then the menu's. Built again only when what they depend on
/// changes: built in the row, every drawing of the chat made each visible message's whole menu.
@available(iOS 17.0, *)
private struct TGModernRowActions: View, Equatable {
    let message: TGMessage
    let chat: TGChat
    let choices: [String]
    let pinned: Bool
    let language: String
    let canReply: Bool
    let canQuote: Bool
    let menuOrder: String?
    let react: (String) -> Void
    let actions: () -> [TGMessageAction]

    nonisolated static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.message == rhs.message && lhs.choices == rhs.choices && lhs.pinned == rhs.pinned && lhs.language == rhs.language && lhs.menuOrder == rhs.menuOrder
            && lhs.chat.id == rhs.chat.id && lhs.chat.kind == rhs.chat.kind && lhs.chat.deleteLocal == rhs.chat.deleteLocal
            && lhs.chat.deleteReceived == rhs.chat.deleteReceived
            && lhs.chat.protected == rhs.chat.protected && lhs.chat.isSelf == rhs.chat.isSelf
            && lhs.canReply == rhs.canReply && lhs.canQuote == rhs.canQuote
    }

    var body: some View {
        if !message.service {
            ForEach(choices, id: \.self) { value in
                Button(value) { react(value) }
            }
        }
        ForEach(actions(), id: \.title) { item in
            Button(item.title, action: item.run)
        }
    }
}

/// A message: a bubble (or the web's plain line without «Burbujas»), a centred note for services.
@available(iOS 17.0, *)
struct TGModernMessageView: View, Equatable {
    @Environment(\.horizontalSizeClass) private var widthClass
    private var photoWidth: CGFloat { widthClass == .regular ? 440 : 300 }
    // Only the interactive bubble is equatable. Menu and accessibility actions
    // stay outside, as their availability depends on the conversation as well.
    nonisolated static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.message == rhs.message && lhs.replied == rhs.replied && lhs.chat.drawsMessagesAs(rhs.chat) && lhs.chat.isSelf == rhs.chat.isSelf
            && lhs.translation == rhs.translation && lhs.showsOriginal == rhs.showsOriginal && lhs.picked == rhs.picked
            && lhs.look == rhs.look && lhs.top == rhs.top && lhs.bottom == rhs.bottom
    }

    /// 5.1: not observed: a toast or the connection redrew every visible message (TGRowLook).
    let store: TGStore
    let chat: TGChat
    let message: TGMessage
    let replied: TGMessage?
    /// Phase 3l: its words' translation while the chat is translated, and «Mostrar original» (the album's text).
    var translation: TGTranslation?
    var showsOriginal = false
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
    /// 5.1.1: opens the chat or channel it was forwarded from («Reenviado de X»).
    var forward: (() -> Void)?
    /// 5.1: what it takes from the store (TGRowLook).
    var look = TGRowLook()
    /// 5.1: first and last of a run of the same author's messages (TGChatRows.run): the name only on the first, and
    /// the corners on the author's side tighter where the bubbles meet, as Telegram joins them.
    var top = true
    var bottom = true
    @Environment(\.tgTheme) private var theme

    /// 5.1: the bubble, its corners on the author's side tightened where it meets the one before or after.
    private var baseShape: UnevenRoundedRectangle {
        let round = theme.bubbleRadius > 0 ? theme.bubbleRadius : 18
        let joined = min(round, theme.bubbles && theme.presentation.bubbleTails ? 4 : 6)
        let mine = message.out && theme.bubbles
        return UnevenRoundedRectangle(topLeadingRadius: !mine && !top ? joined : round,
                                      bottomLeadingRadius: !mine && !bottom ? joined : round,
                                      bottomTrailingRadius: mine && !bottom ? joined : round,
                                      topTrailingRadius: mine && !top ? joined : round, style: .continuous)
    }

    var body: some View {
        if message.service {
            VStack(spacing: 6) {
                Text(message.text).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                    .padding(.horizontal, 10).padding(.vertical, 4)
                    .background(theme.fill(theme.panel), in: Capsule())
                // Phase 3s: a conference invitation (a service message from Telegram) can be joined from here.
                if message.kind == "conference", store.calls.groupAvailable {
                    TGConferenceButton(store: store, peer: chat.id, message: message, modern: true)
                }
            }
            .tgMenuTarget()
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
        let ink = theme.bubbleInk(out: message.out, boxed: theme.bubbles && !message.round) ?? (filled ? theme.background : theme.text)
        let tinted = filled || chosen != nil
        let quiet = tinted ? ink.opacity(0.72) : theme.muted
        // A sticker on its own goes without a bubble, as in the system's chat apps.
        // 5.1: and so do one to three emoji, drawn large (TGBigEmoji).
        let big = theme.presentation.largeEmoji ? message.bigEmoji(store, translated: translation != nil) : nil
        let bare = message.round || message.bareEmoji(big)
            || (message.kind == "sticker" && message.body.isEmpty && message.replyTo == nil && message.forwarded == nil)
        let shape = TGChatBubbleOutline(base: baseShape, out: message.out, rtl: store.rtl,
                                        tail: theme.bubbles && theme.presentation.bubbleTails && bottom && !bare
                                            && message.kind != "sticker" && message.keyboard.isEmpty,
                                        radius: theme.bubbleRadius > 0 ? theme.bubbleRadius : 18)
        let fill: Color = bare ? .clear : chosen ?? (filled ? theme.strong : theme.bubbles ? theme.panel : .clear)
        // 4.3: an album's text and reactions are those of one of its messages (TGMessage.albumCarrier).
        let shown = message.albumCarrier
        let above = (message.captionAbove || shown.captionAbove) && message.poll == nil && big == nil
        let words = TGBubbleSection {
                // Phase 3i: its formatting, links and quotes.
                // Phase 3l: or its translation, while the chat is translated.
                TGMessageBody(store: store, conversation: store.conversation, message: shown, translation: translation,
                              original: showsOriginal, font: theme.messageFont, ink: ink,
                              linkColor: theme.chatLink(out: message.out, fallback: tinted ? ink : theme.strong), quiet: quiet, modern: true, quoteStyle: author,
                              look: look)
        }
        let preview = TGBubbleSection {
            if let page = message.webpage {
                TGLinkPreviewCard(store: store, chat: chat, message: message, page: page, author: author,
                                  modern: true, fallback: tinted ? ink : theme.strong, ink: ink)
            }
        }
        let reactions = message.albumReactor.reactions
        // 5.1: pictures follow the bubble's corners, inset by the bubble's padding (a fixed 10 looked off with
        // rounder or squarer bubbles).
        // 5.1: in a bubble a picture goes almost to its edges (2 points), its corners following the bubble's, as in
        // Telegram; the caption keeps the bubble's padding. A picture with nothing under it carries the time on itself.
        let named = top && (!theme.bubbles || (!message.out && chat.kind == "group"))
        let pictured = theme.bubbles && !bare && !message.round && (message.visualAlbum || message.visual)
        let mediaFirst = !above && pictured && !named && message.viaBot == nil && message.forwarded == nil && message.replyTo == nil
        let mediaOnly = pictured && shown.body.isEmpty && message.webpage == nil && message.keyboard.isEmpty
            && message.comments == nil && reactions.isEmpty && message.poll == nil && !message.fileBox
            && message.albumItems.allSatisfy { !$0.fileBox } && message.kind != "article" && message.kind != "conference"
        let mediaRadius = max(0, (theme.bubbleRadius > 0 ? theme.bubbleRadius : 18) - (pictured ? 2 : 7))
        let onPicture = bare || mediaOnly
        let views = message.viewCount(store)
        let footer = HStack(spacing: 4) {
            // 5.1: a channel post's signature and views before the time, as in Telegram.
            if let author = message.postAuthor { Text(author).lineLimit(1) }
            if let views {
                HStack(spacing: 2) {
                    Image(systemName: "eye")
                    Text(views.shown)
                }
                .accessibilityElement(children: .ignore).accessibilityLabel(views.spoken)
            }
            if message.edited { Text(store.t("editado")) }
            Text(message.clock(store))
            // 4.0.1: one tick sent, two read, as in Clásico and Telegram (it was a tick in a circle).
            // 5.1: in a box as wide as two ticks, against its end: being read no longer moves the time.
            if message.out { TGModernTicks(read: message.read).frame(width: message.read ? 16 : 12, height: 11).modernTickSlot() }
        }
        .font(theme.font(.caption2))
        .foregroundStyle(theme.metadataStyle(out: message.out, ink: theme.messageMetadata(out: message.out) ?? (onPicture ? Color.white : message.out ? theme.chatLink(out: true, fallback: quiet) : quiet)))
        .padding(.horizontal, onPicture ? 6 : 0).padding(.vertical, onPicture ? 2 : 0)
        .background(onPicture ? Color.black.opacity(0.5) : .clear, in: Capsule())
        // 5.1: the time and ticks at the end of the last line when it has room, as Telegram does (a line of their own
        // made every short message twice as tall).
        let inline = !(above && message.webpage == nil) && message.effectID == nil && !bare && big == nil && message.endsInWords(translated: translation != nil)
            // A message written the other way round ends its last line on the other side.
            && (message.albumCarrier.body.tgWritingDirection ?? .leftToRight) == (store.rtl ? .rightToLeft : .leftToRight)
        let said = [message.postAuthor, views.map { "👁 " + $0.shown }, message.edited ? store.t("editado") : nil,
                    message.clock(store)].compactMap { $0 }
        let room = TGTrailingRoom(words: "\u{2003}\u{2002}" + said.joined(separator: " ") + (message.out ? " ✓✓\u{2002}" : "\u{2002}"),
                                  font: theme.font(.caption2))
        return VStack(alignment: .trailing, spacing: 3) {
          VStack(alignment: .leading, spacing: 3) {
            TGBubbleSection {
                if named {
                    if let tag = message.memberTag, chat.kind == "group" {
                        Text(verbatim: tag).font(theme.font(.caption, bold: true)).foregroundStyle(quiet).lineLimit(1)
                    }
                    Text(message.who(store, chat)).font(theme.font(.subheadline, bold: true))
                        .foregroundStyle(author.nameColor(dark: theme.dark, enabled: theme.presentation.peerColors) ?? theme.strong)
                        .tgReadableLines()
                }
                if let bot = message.viaBot {
                    TGInlineBotLabel(store: store, chat: chat, bot: bot)
                        .font(theme.font(.subheadline)).foregroundStyle(quiet).lineLimit(1)
                }
                if message.forwarded != nil {
                    Label(message.forwardLine(store), systemImage: "arrowshape.turn.up.right.fill")
                        .font(theme.font(.footnote)).foregroundStyle(quiet)
                        .tgForwardHeader(store, open: forward)
                }
                if message.replyTo != nil {
                    TGReplyPreview(store: store, chat: chat, original: replied, reply: message,
                                   modern: true, fallback: tinted ? ink : theme.strong, quiet: quiet, jump: jump)
                }
            }
            TGBubbleSection {
                if above {
                    if message.webpage != nil { preview }
                    else if !shown.body.isEmpty { words }
                }
            }
            TGBubbleSection {
                if message.round {
                    TGNoteBubble(store: store, peer: chat.id, message: message)
                    if message.transcriptOpen {
                        TGTranscript(store: store, message: message, ink: theme.text, modern: true)
                            .padding(10)
                            .background(theme.panel.opacity(0.9), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                    }
                } else if message.visualAlbum || message.visual {
                    Group {
                        if message.visualAlbum {
                            TGAlbumGrid(store: store, peer: chat.id, items: message.albumItems, side: photoWidth, radius: mediaRadius,
                                        fill: ink.opacity(0.08), ink: quiet, modern: true, open: { viewItem?($0) },
                                        picked: picked, pick: pick, look: look)
                        } else {
                            TGMediaPreview(store: store, peer: chat.id, message: message,
                                           side: message.kind == "sticker" ? 150 : photoWidth,
                                           shape: AnyShape(RoundedRectangle(cornerRadius: mediaRadius, style: .continuous)),
                                           fill: ink.opacity(0.08), ink: quiet, modern: true, look: look)
                                .onTapGesture { if !message.stickerEffect && (message.viewable || message.stickerID != nil) { view?() } }
                                .accessibilityAddTraits(message.viewable || message.stickerID != nil ? .isButton : [])
                        }
                    }
                    .overlay(alignment: .bottomTrailing) { if mediaOnly { footer.padding(6).allowsHitTesting(false) } }
                    .padding(.horizontal, pictured ? -10 : 0)
                    .padding(.top, mediaFirst ? -5 : 0)
                    .padding(.bottom, mediaOnly ? -5 : 0)
                }
            }
            TGBubbleSection {
                if !message.albumItems.isEmpty && !message.visualAlbum {
                    TGAlbumFiles(items: message.albumItems) { item in
                        if item.fileBox { TGModernFileBox(store: store, peer: chat.id, message: item, ink: ink, quiet: quiet, look: look) }
                    }
                } else if message.fileBox {
                    TGModernFileBox(store: store, peer: chat.id, message: message, ink: ink, quiet: quiet, look: look)
                }
                if let poll = message.poll {
                    TGPollBox(store: store, peer: chat.id, message: message, poll: poll, modern: true, ink: ink, quiet: quiet, look: look)
                } else if let big {
                    TGBigEmoji(store: store, marks: big, out: message.out)
                } else if !shown.body.isEmpty && (!above || message.webpage != nil) {
                    words
                }
                if !above { preview }
            }
            TGBubbleSection {
                if message.effectID != nil { TGEffectReplay(store: store, peer: chat.id, message: message) }
                // Phase 3j: a bot's buttons, and a channel post's comments.
                if !message.keyboard.isEmpty { TGBotKeyboard(store: store, message: message, modern: true, ink: tinted ? ink : nil) }
                if message.kind == "article" { TGArticleButton(store: store, message: message, modern: true, ink: ink) }
                if message.kind == "conference", store.calls.groupAvailable {
                    TGConferenceButton(store: store, peer: chat.id, message: message, modern: true, ink: tinted ? ink : nil)
                }
                if message.comments != nil {
                    TGCommentsButton(store: store, chat: chat, message: message, modern: true, ink: tinted ? ink : nil)
                }
            }
            TGBubbleSection {
                if chat.isSelf, !message.albumReactor.savedTags.isEmpty {
                    Button {
                        store.conversation.tool = .savedTags(message.albumReactor, chat.id)
                    } label: {
                        TGSavedChips(store: store, values: message.albumReactor.savedTags,
                                     titles: store.conversation.savedBook.titles, modern: true)
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint(store.t("Edit tags"))
                } else if !reactions.isEmpty {
                    // 5.1: on as many lines as they need inside the bubble (a single line ran past it and off the screen).
                    TGWrap(spacing: 4, lineSpacing: 4) {
                        ForEach(reactions, id: \.value) { reaction in
                            Button { if !TGReactionChip.endsHold() { react(reaction.value) } } label: {
                                HStack(spacing: 3) {
                                    TGReactionEmoji(store: store, value: reaction.value, font: theme.font(.footnote), side: 17)
                                    // 5.1 (C3-14): chosen shows by the fill alone, in the same weight (bold digits are wider:
                                    // reacting moved a chip to the next line and the bubble grew).
                                    Text("\(reaction.count)").monospacedDigit()
                                }
                                .font(theme.font(.footnote, bold: true))
                                    .foregroundStyle(!reaction.chosen ? ink : tinted ? (chosen ?? theme.strong) : theme.background)
                                    .padding(.horizontal, 8).padding(.vertical, 3)
                                    .background(reaction.chosen ? (tinted ? ink : theme.strong) : ink.opacity(0.1), in: Capsule())
                                    // 4.3: a long press here lists who reacted (TGMessageMenuHost asks).
                                    .background(TGReactionChip(value: reaction.value))
                                    .tgHoverHighlight(Capsule())
                            }
                            .buttonStyle(.plain)
                            .accessibilityAction(named: store.t("Reactions")) {
                                store.conversation.showReactors(message.albumReactor, value: reaction.value)
                            }
                        }
                    }
                    .modifier(TGReactionExposure(message: message.albumReactor))
                }
            }
          }
          .environment(\.tgTrailingRoom, inline ? room : nil)
          .overlay(alignment: .bottomTrailing) { if inline { footer } }
            if !inline && !mediaOnly { footer }
        }
        .frame(maxWidth: pictured && !message.photoFitsAlone ? photoWidth - 20 : nil, alignment: .leading)
        .padding(.horizontal, 12).padding(.vertical, 7)
        .padding(shape.edge, shape.extra)
        .tgChatBubble(theme, out: message.out && !bare, fill: fill, shape: shape)
        .tgProtectBubble(shape, enabled: theme.presentation.chatTopGradient && theme.bubbles && !bare)
        .overlay(alignment: .leading) { if message.out && !theme.bubbles && !bare { Capsule().fill(theme.line).frame(width: 3) } }
        .tgMenuTarget()
        .contentShape(shape)
        .padding(shape.edge, -shape.extra)
        // 5.1: under an iPad's pointer the message lights up, as the system's lists do.
        .tgHoverHighlight()
        .tgDoubleTap(theme.presentation.gestures, perform: quickReact)
        .accessibilityElement(children: message.ownButtons ? .contain : .combine)
        .accessibilityAction(named: store.t("React"), quickReact)
    }
}

/// A message on its way: my bubble, faded, with the clock (or the warning and its error).
@available(iOS 17.0, *)
struct TGModernPendingView: View {
    /// 5.1: not observed (TGRowLook).
    let store: TGStore
    let conversation: TGConversation
    let chat: TGChat
    let pending: TGPending
    var look = TGRowLook()
    var tail = false
    @Environment(\.tgTheme) private var theme

    /// Phase 3g: unless it is going right now, a tap offers to send it again, change it or take it back
    /// (app.js drawOutbox).
    var body: some View {
        // As wide as the message that takes its place (TGModernMessageView): a line wrapped at another width
        // changed the row's height the moment Telegram's copy came.
        TGBubbleWidth(fraction: 0.82, trailing: theme.bubbles) { placed }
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
            .accessibilityLabel([pending.senderName, pending.text, pending.note(store)].filter { !$0.isEmpty }.joined(separator: ", "))
        } else {
            bubble
        }
    }

    /// 5.1: drawn as the message that takes its place: the same header without «Burbujas», its time where the
    /// message's goes and the clock in the ticks' box, the same line at its start, and no fading. The clock alone
    /// (and a faded bubble) changed the footer's width and the bubble's look the moment Telegram's copy came.
    @ViewBuilder private var bubble: some View {
        let shape = TGChatBubbleOutline(base: theme.modernBubbleShape, out: true, rtl: store.rtl,
                                        tail: tail && !pending.media.contains { ["round", "sticker"].contains($0.kind) },
                                        radius: theme.bubbleRadius > 0 ? theme.bubbleRadius : 18)
        let ink = theme.bubbleInk(out: true, boxed: theme.bubbles) ?? (theme.bubbles ? theme.background : theme.text)
        let quiet = theme.bubbles ? ink.opacity(0.72) : theme.muted
        let pictured = !pending.visualMedia.isEmpty && look.media
        VStack(alignment: .trailing, spacing: 3) {
            VStack(alignment: .leading, spacing: 3) {
                if !pending.senderName.isEmpty {
                    Text(verbatim: pending.senderName).font(theme.font(.subheadline, bold: true))
                        .foregroundStyle(ink).tgReadableLines()
                } else if !theme.bubbles {
                    let author = conversation.messages.last(where: { $0.out && !$0.service })
                        .map { store.peerPalette.apply($0.authorStyle(in: chat)) }
                    Text(store.t("Tú")).font(theme.font(.subheadline, bold: true))
                        .foregroundStyle(author?.nameColor(dark: theme.dark, enabled: theme.presentation.peerColors) ?? theme.strong).tgReadableLines()
                }
                if pictured {
                    TGPendingMediaBox(store: store, conversation: conversation, pending: pending, side: 280, radius: 14,
                                      fill: ink.opacity(0.08), modern: true)
                        .padding(.horizontal, -8).padding(.top, pending.text.isEmpty ? -3 : 0)
                }
                if !pending.text.isEmpty {
                    Text(pending.text).font(theme.messageFont).foregroundStyle(theme.messageStyle(out: true, ink: ink)).tgMessageText(theme)
                        .tgTextAlignment(theme, .message, width: nil)
                }
            }
            HStack(spacing: 4) {
                if pending.files && !pictured { Image(systemName: "paperclip") }
                if !pending.settled, pending.progress >= 0, !pictured { Text(verbatim: "\(pending.progress)%").monospacedDigit() }
                if pending.failed && !pending.error.isEmpty { Text(pending.error).tgReadableLines() }
                if let time = pending.time(store) { Text(time) }
                Image(systemName: pending.failed ? "exclamationmark.triangle.fill" : "clock").modernTickSlot()
            }
            .font(theme.font(.caption2))
            .foregroundStyle(pending.failed && !theme.bubbles ? AnyShapeStyle(theme.danger)
                             : theme.metadataStyle(out: true, ink: theme.messageMetadata(out: true) ?? (theme.bubbles ? quiet : theme.chatLink(out: true, fallback: quiet))))
        }
        .padding(.horizontal, 12).padding(.vertical, 7)
        .padding(shape.edge, shape.extra)
        .tgChatBubble(theme, out: true, fill: theme.bubbles ? theme.bubbleOut ?? theme.strong : .clear, shape: shape)
        .tgProtectBubble(shape, enabled: theme.presentation.chatTopGradient && theme.bubbles)
        .padding(shape.edge, -shape.extra)
        .overlay(alignment: .leading) { if !theme.bubbles { Capsule().fill(theme.line).frame(width: 3) } }
    }
}

@available(iOS 17.0, *)
private extension View {
    /// 5.1: the box of Moderno's ticks (two ticks wide, against its end), shared by the clock of a message on its way.
    func modernTickSlot() -> some View { frame(width: 16, alignment: .trailing) }
}

/// A 44 pt hit target centred 48 pt above the lower edge when resting.
/// The bottom padding already supplies 6 pt. Leave room for the home indicator
/// and never pull the row into a keyboard, accessory panel or compact layout.
enum TGComposerRest {
    static func adjustment(safeBottom: CGFloat, resting: Bool) -> CGFloat {
        resting ? min(14, max(0, safeBottom - 20)) : 0
    }
}

/// The composer: what it answers or edits over a round field, and the round «send».
@available(iOS 17.0, *)
struct TGModernComposer: View {
    @ObservedObject var store: TGStore
    let chat: TGChat
    @ObservedObject var conversation: TGConversation
    let menu: TGMessageMenuHost
    /// 5.1: the keyboard's height the screen keeps while the sticker panel stands in for it (TGKeyboardHold).
    @Binding var hold: CGFloat
    var availableWidth: CGFloat = 0
    @State private var keyboardLift: CGFloat = 0
    @State private var stickerHeight: CGFloat?
    @Environment(\.verticalSizeClass) private var stickerVertical
    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(\.tgTheme) private var theme
    @State private var text = ""
    @State private var focused = false

    private var compactKeyboard: Bool {
        stickerVertical == .compact && UIDevice.current.userInterfaceIdiom == .phone
            && !TGMac.running && keyboardLift > 0 && focused && hold == 0 && stickerHeight == nil
    }

    private var restingAdjustment: CGFloat {
        guard UIDevice.current.userInterfaceIdiom == .phone, stickerVertical == .regular,
              theme.glassBars, !TGMac.running, !typeSize.isAccessibilitySize,
              !focused, keyboardLift == 0, hold == 0, stickerHeight == nil,
              !(conversation.botKeysShown && conversation.botKeyboard != nil), conversation.tool == nil else { return 0 }
        let window = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .flatMap(\.windows).first(where: \.isKeyWindow)
        guard let window else { return 0 }
        return TGComposerRest.adjustment(safeBottom: window.safeAreaInsets.bottom,
                                         resting: window.bounds.height > window.bounds.width)
    }

    private func toggleStickers() {
        if stickerHeight != nil {
            stickerHeight = nil
            focused = true
        } else if let size = TGStickerDock.preferredHeight(lift: keyboardLift, compact: stickerVertical == .compact,
                                                           accessible: typeSize.isAccessibilitySize, window: tgWindowHeight()) {
            conversation.botKeysShown = false
            focused = false
            stickerHeight = size
        } else {
            if focused { hold = keyboardLift }
            conversation.tool = .stickers(custom: true, reactTo: nil)
            if !theme.closePicker { focused = false }
        }
    }

    /// Phase 3d: the picker «Adjuntar» raised.
    @State private var attaching: TGAttachKind?
    /// Phase 3f: the sheet the send button's menu raised.
    @State private var sending: TGSendSheet?
    /// Phase 3i: the chosen words (iOS 18) and where the format bar puts the cursor.
    @State private var choice: TGComposerChoice?
    @State private var showWriter = false
    @State private var caret: Int?
    @State private var anonymousSession: UUID?

    private var formatting: TGComposerFormatting {
        TGComposerFormatting(store: store, conversation: conversation) { caret = $0 }
    }

    private var formatBar: some View {
        TGFormatBar(store: store, formatting: formatting, choice: choice,
                    modern: true, focused: focused, hasText: !text.isEmpty)
    }

    var body: some View {
        let target = conversation.replyTarget(store)
        let ready = conversation.canSubmit
        let inset: CGFloat = compactKeyboard ? 0 : 6
        // Keep the text field (and its first responder) alive across rotation.
        // On a short, wide phone the quote fits beside the composer.
        let beside = compactKeyboard && availableWidth >= 620 && !typeSize.isAccessibilitySize
        let composeLayout = beside ? AnyLayout(HStackLayout(spacing: 8))
            : AnyLayout(VStackLayout(spacing: compactKeyboard ? 4 : 6))
        VStack(spacing: compactKeyboard ? 4 : 6) {
            if conversation.composesAttachments { TGModernAttachmentsBar(store: store, conversation: conversation) }
            TGComposerPreview(store: store, conversation: conversation, modern: true).padding(.horizontal, 12)
            TGStickerSuggestions(store: store, conversation: conversation, focused: focused,
                                 text: text, choice: choice, caret: $caret)
            if conversation.editing == nil, conversation.discussion == nil, !conversation.preview {
                TGCloudDraftBar(store: store, chat: chat, conversation: conversation, text: text)
                TGCloudComposer(store: store, chat: chat, text: text)
            }
            if chat.kind == "bot", conversation.editing == nil { TGMiniAppMenu(store: store, chat: chat) }
            if beside, theme.presentation.formatPosition == "above" { formatBar }
            composeLayout {
                if let target {
                    HStack(spacing: 10) {
                        Image(systemName: conversation.editing != nil ? "pencil" : "arrowshape.turn.up.left").foregroundStyle(theme.accentFill(theme.strong))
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
                    .frame(width: beside ? min(220, availableWidth * 0.29) : nil)
                    .tgGlassIsland(theme)
                    // Only this line springs: animating the whole composer fought the keyboard rising with it.
                    .transition(.move(edge: .bottom).combined(with: .opacity).animation(theme.spring))
                }
                if !beside, theme.presentation.formatPosition == "above" { formatBar }
                HStack(alignment: .bottom, spacing: 6) {
                    if conversation.composesAttachments {
                        Menu {
                            ForEach(TGAttachKind.offered(store, chat)) { kind in
                                Button {
                                    // 5.1: at once. A menu is not a presentation, so the sheet can rise as it closes;
                                    // the 350 ms wait made the paperclip feel slow.
                                    attaching = kind
                                } label: { Label(kind.label(store), systemImage: kind.symbol) }
                            }
                        } label: {
                            Image(systemName: "paperclip").font(.system(size: 19, weight: .medium))
                                .foregroundStyle(theme.controlStrongStyle)
                                // 5.1: every control of the bar 44 points wide, so the gaps between them are even.
                                .frame(width: 44, height: 44)
                                // 4.0.2: «Modo transparente» and «Translúcido»: a circle of glass, as the microphone's beside it.
                                .tgGlassCircle(theme)
                        }
                        .disabled(conversation.attachmentRoom == 0)
                        .accessibilityLabel(store.t("Adjuntar"))
                        .modifier(TGAIWriterAccess(store: store, conversation: conversation, chat: chat, modern: true, visible: showWriter))
                    }
                    HStack(alignment: .bottom, spacing: 0) {
                        TGComposerSender(store: store, chat: chat, conversation: conversation, anonymousSession: $anonymousSession)
                        TGComposerField(text: menu.draft($text), choice: $choice, caret: $caret,
                                        prompt: TGPrompt(conversation.composerPrompt(store.t(anonymousSession == conversation.readingSession ? "Send anonymously" : "Escribe un mensaje")), theme),
                                        focus: $focused, formatting: formatting, emoji: conversation.visibleEmoji(in: text),
                                        send: returnSends)
                            .modifier(TGComposerLineLimit())
                            .modifier(TGAIWriterMeasure(visible: $showWriter))
                            .font(theme.font(.body))
                            .foregroundStyle(theme.textStyle)
                            .tint(theme.strong)
                            // 4.3: at least as tall as the buttons beside it and centred in that height, so «Mensaje» and
                            // what is typed sit in the middle of the pill whatever the font and its size (the row aligns
                            // at the bottom, and a shorter field used to sink to the pill's lower edge).
                            .padding(.leading, 16).padding(.vertical, 8)
                            .frame(minHeight: 44)
                            .accessibilityLabel(store.t("Escribe un mensaje"))
                        if chat.isSelf && text.isEmpty && conversation.editing == nil {
                            Button { conversation.showScheduled(chat) } label: {
                                Image(systemName: "clock.arrow.circlepath").font(.system(size: 19))
                                    .frame(width: 36, height: 44).foregroundStyle(theme.muted)
                            }.accessibilityLabel(store.t("Reminders"))
                        }
                        TGReplyKeyboardToggle(store: store, conversation: conversation, modern: true, focused: $focused)
                        // Phase 3h: stickers and custom emoji (app.js stickerPicker, custom emoji first).
                        if conversation.composesAttachments || conversation.editsSent {
                            Button {
                                toggleStickers()
                            } label: {
                                Image(systemName: stickerHeight == nil ? "face.smiling" : "keyboard").font(.system(size: 20)).foregroundStyle(theme.muted)
                                    .frame(width: 44, height: 44)
                            }
                            .accessibilityLabel(store.t("Custom emoji") + " / " + store.t("Stickers"))
                        }
                    }
                    .padding(.trailing, conversation.composesAttachments ? 2 : 16)
                    // 4.0.1: «Modo transparente»: the field is an island of glass over the conversation.
                    .tgIsland(theme, fill: theme.fill(theme.panel), in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                    let audio = conversation.editing == nil && conversation.attachments.isEmpty && text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                    if audio && stickerHeight != nil {
                        TGStickerExpandButton(store: store, height: $stickerHeight, lift: keyboardLift)
                    } else if audio {
                        TGNoteControl(store: store, modern: true, secret: chat.kind == "secret") {
                            attaching = .voice
                        }.disabled(conversation.uploading > 0)
                    } else {
                      TGSlowWait(store: store, conversation: conversation, modern: true) {
                        // 4.3: a tap sends; holding opens the choices as the button's own menu, where it is: the
                        // button is not lifted out of the bar and the keyboard stays up (a context menu took both).
                        Menu { sendMenu } label: {
                            Image(systemName: conversation.editing != nil ? "checkmark" : "arrow.up")
                                .font(.system(size: 18, weight: .semibold))
                                .foregroundStyle(theme.accentInk)
                                .frame(width: 44, height: 44)
                                .background(theme.accentFill(theme.strong), in: Circle())
                        } primaryAction: { if ready { Task { await conversation.submit() } } }
                        // 5.1: ⌘↩ sends from a hardware keyboard (Return adds a line).
                        .background { TGSendKey { if ready { Task { await conversation.submit() } } } }
                        .menuIndicator(.hidden)
                        .menuStyle(.button)
                        .buttonStyle(.plain)
                        .disabled(conversation.uploading > 0)
                        .opacity(ready ? 1 : 0.4)
                        .animation(theme.spring, value: ready)
                        .accessibilityLabel(store.t(conversation.editing == nil ? "Enviar" : "Save"))
                        .accessibilityActions { sendMenu }
                      }
                    }
                }
            }
            if theme.presentation.formatPosition == "below" { formatBar }
            TGReplyKeyboardPanel(store: store, conversation: conversation, modern: true)
        }
        .modifier(TGReplyKeyboardFollow(conversation: conversation, focused: $focused))
        .padding(.horizontal, 8).padding(.vertical, inset)
        .preference(key: TGCompactPhoneComposer.self, value: compactKeyboard)
        .background(theme.glassBars ? AnyShapeStyle(Color.clear) : theme.barFill)
        .modifier(TGComposerText(conversation: conversation, text: $text, focus: $focused))
        .modifier(TGKeyboardDismiss(store: store, focused: $focused, peer: chat.id, modern: true, inlineInset: inset))
        .modifier(TGKeyboardHold(toolOpen: conversation.tool != nil, lift: $keyboardLift, hold: $hold))
        .modifier(TGStickerDock(store: store, conversation: conversation, modern: true,
                                height: $stickerHeight, focused: $focused, lift: keyboardLift))
        // Change the inset consumed by the history together with the whole stack.
        .padding(.bottom, -restingAdjustment)
        .tgAttachPickers(store, conversation, kind: $attaching, modern: true)
        .background { Color.clear.tgSendSheets(store, conversation, chat: chat, modern: true, sheet: $sending) }
    }

    /// «Telegram AI», «Send without sound» and «Schedule message».
    /// 5.1.1: Return on a Mac sends what the send button would (TGComposerField); waiting for slow mode, it does nothing.
    private func returnSends() {
        guard conversation.canSubmit, conversation.editing != nil || conversation.slowLeft() <= 0 else { return }
        Task { await conversation.submit() }
    }

    @ViewBuilder private var sendMenu: some View {
        let choices = conversation.sendChoices(chat)
        ForEach(TGCloudInput.options(chat, conversation)) { option in
            Button { raise(option) } label: { Label(store.panelText(option.label), systemImage: option.icon) }
        }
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
        if conversation.sendsWhenOnline(chat) {
            Button { Task { await conversation.submitWhenOnline() } } label: {
                Label(store.t("Send when online"), systemImage: "person.badge.clock")
            }
        }
    }

    /// 5.1: at once. A menu is not a presentation, so the sheet can rise as it closes; the 350 ms wait felt slow.
    private func raise(_ sheet: TGSendSheet) { sending = sheet }
}

/// A file, song or voice message in the bubble: an icon, its name and size, and a menu to open, save or
/// share it (each fetches it once through the downloads). A tap opens it.
@available(iOS 17.0, *)
struct TGModernFileBox: View {
    /// 5.1: not observed (TGRowLook).
    let store: TGStore
    let peer: Int64
    let message: TGMessage
    let ink: Color
    let quiet: Color
    var look = TGRowLook()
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
private extension View {
    func tgProtectBubble<S: Shape>(_ shape: S, enabled: Bool) -> some View {
        anchorPreference(key: TGChatHeaderArt.self, value: .bounds) { bounds in
            .init(bubbles: enabled ? [.init(bounds: bounds, shape: AnyShape(shape))] : [])
        }
    }
}
