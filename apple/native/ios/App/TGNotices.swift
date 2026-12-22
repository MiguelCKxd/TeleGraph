// 4.0, phase 3w: the notice of a new message while the app is open (app.js EVENTS.message_notice and
// #message-notice): who wrote and what, at the top over every screen. A tap opens the chat, in its
// account; «Reply» answers from the notice (reply_to_notice) when the core offers it. It leaves alone
// after 5.5 s unless a reply is being written (a newer notice then waits behind it), and goes when the
// app locks, the account changes or the core withdraws its reply (notice_revoked).
import SwiftUI
import UIKit

/// One notice as core.py sends it: the account and chat, the title, the text and, in groups, the
/// conversation and the sender (for the photo); `reply` is the token reply_to_notice takes.
struct TGNotice: Identifiable, Equatable {
    let id = UUID()
    let account: String
    let peer: Int64
    let title: String
    let body: String
    let emoji: [TGDraftEmoji]
    let conversation: String
    let sender: Int64?
    let reply: String?

    init?(_ value: JSONValue) {
        guard let account = value["account"]?.string, let peer = value["peer"]?.int else { return nil }
        self.account = account
        self.peer = peer
        title = value["title"]?.string ?? "TeleGraph"
        body = value["body"]?.string ?? ""
        emoji = TGDraftEmoji.placed(value["emojis"], in: body)
        conversation = value["conversation"]?.string ?? ""
        sender = value["sender"]?.int
        reply = value["reply"]?.string.flatMap { $0.isEmpty ? nil : $0 }
    }
}

@available(iOS 17.0, *)
@MainActor
public final class TGNotices: ObservableObject {
    unowned let store: TGStore
    @Published private(set) var current: TGNotice?
    /// 5.1: how tall Moderno's banner stands at the top, so a notice shows right below it (a fixed gap let a banner
    /// of three lines, larger text or the reply field cover it).
    @Published var bannerHeight: CGFloat = 0
    /// «Reply» was pressed: the field takes the place of the text until it is sent or cancelled.
    @Published private(set) var editing = false
    @Published var text = ""
    /// Under the field after a reply that did not go: «Sin conexion» or «No disponible».
    @Published private(set) var status: String?
    @Published private(set) var sending = false
    /// After the first try the text stays as it was: a timeout may follow acceptance, so only the
    /// same text with the same token may go again, and only when the try failed for the connection.
    @Published private(set) var tried = false
    @Published private(set) var canSend = true
    /// The chat a tapped notice asks the main list to open.
    @Published var opening: TGChat?
    private var waiting: TGNotice?

    init(store: TGStore) { self.store = store }

    /// The `message_notice` event. Not in a chat window of its own, nor in the background or locked.
    func receive(_ data: JSONValue) {
        guard !store.locked, store.client.windowAccount == nil, UIApplication.shared.applicationState != .background,
              let notice = TGNotice(data) else { return }
        if editing, current != nil { waiting = notice; return }
        show(notice)
    }

    private func show(_ notice: TGNotice) {
        current = notice
        editing = false
        text = ""
        status = nil
        sending = false
        tried = false
        canSend = true
    }

    /// The `notice_revoked` event: the reply tokens that no longer work.
    func revoked(_ tokens: [String]) {
        if let token = waiting?.reply, tokens.contains(token) { waiting = nil }
        if let token = current?.reply, tokens.contains(token) { dismiss() }
    }

    /// Gone (its time, «Cancelar», a swipe, sent): the notice that waited behind a reply comes next.
    func dismiss() {
        guard current != nil else { return }
        current = nil
        editing = false
        text = ""
        status = nil
        sending = false
        if let next = waiting {
            waiting = nil
            show(next)
        }
    }

    /// Locked, another account or the store stopped: nothing stays.
    func clear() {
        waiting = nil
        current = nil
        editing = false
        text = ""
        status = nil
        sending = false
        opening = nil
    }

    func startReply() {
        guard current?.reply != nil else { return }
        editing = true
    }

    /// A tap: the chat, switching first to the notice's account as the web does.
    func open() async {
        guard let notice = current else { return }
        clear()
        guard !store.locked else { return }
        if store.account != notice.account {
            guard store.accounts.contains(where: { $0.key == notice.account }) else { return }
            do {
                _ = try await store.client.accountSelect(key: .string(notice.account))
            } catch {
                store.toast = store.failureText(error)
                return
            }
            await store.synchronize()
            // The list first empties its screens for the new account (onChange of chats.account).
            try? await Task.sleep(nanoseconds: 300_000_000)
        }
        guard !store.locked, store.stage == .ready, store.account == notice.account else { return }
        opening = store.chats.chat(notice.peer) ?? TGChat(id: notice.peer, name: notice.title)
    }

    func send() async {
        guard let notice = current, let token = notice.reply, canSend, !sending, !store.locked,
              !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        sending = true
        tried = true
        let result: String
        do {
            result = try await store.client.replyToNotice(token: .string(token), text: .string(text)).string ?? ""
        } catch {
            result = "offline"
        }
        guard current?.id == notice.id else { return }
        sending = false
        if result == "sent" {
            TGHaptics.success()
            dismiss()
            return
        }
        TGHaptics.error()
        status = store.t(result == "offline" ? "Sin conexion" : "No disponible")
        canSend = result == "offline"
    }

    /// The sender's photo for a group's message of the account in use, as the web's avatar().
    var avatar: TGChat? {
        guard let notice = current, let sender = notice.sender, notice.account == store.account else { return nil }
        return store.chats.chat(sender) ?? TGChat(id: sender, name: notice.title)
    }
}

/// «Clásico»: the web's box at the top (panel colour inside a line), with «[ Reply ]».
@available(iOS 17.0, *)
struct TGNoticeBanner: View {
    @ObservedObject var store: TGStore
    @ObservedObject var notices: TGNotices
    @Environment(\.tgTheme) private var theme
    @FocusState private var focused: Bool

    var body: some View {
        VStack(spacing: 0) { if let notice = notices.current {
            Group {
                if notices.editing {
                    VStack(alignment: .leading, spacing: theme.emLength(0.5)) {
                        Text(notice.title).font(theme.ems(1, bold: true)).foregroundStyle(theme.accentFill(theme.strong)).tgReadableLines()
                        TextField("", text: $notices.text, prompt: TGPrompt(store.t("Reply"), theme), axis: .vertical)
                            .lineLimit(2...4)
                            .focused($focused)
                            .disabled(notices.tried)
                            .tgField(focused: focused)
                            .accessibilityLabel(store.t("Reply"))
                            .onAppear { focused = true }
                        if let status = notices.status {
                            Text(status).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                        }
                        HStack(spacing: theme.emLength(0.6)) {
                            Spacer()
                            TGButton(store.t("Cancelar")) { withAnimation(theme.spring) { notices.dismiss() } }
                                .disabled(notices.sending)
                            TGButton(store.t("Enviar"), primary: true) { Task { await notices.send() } }
                                .disabled(!notices.canSend || notices.sending
                                          || notices.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                        }
                    }
                } else {
                    HStack(spacing: theme.emLength(0.65)) {
                        Button { Task { await notices.open() } } label: {
                            HStack(spacing: theme.emLength(0.65)) {
                                if let sender = notices.avatar { TGChatAvatar(store: store, chat: sender, size: theme.emLength(2.4)) }
                                VStack(alignment: .leading, spacing: 1) {
                                    Text(notice.title).font(theme.ems(1, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                                    if !notice.conversation.isEmpty {
                                        Text(notice.conversation).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                                    }
                                    TGInlineLabel(store: store, text: notice.body, emoji: notice.emoji, account: notice.account).font(theme.ems(1)).foregroundStyle(theme.textStyle)
                                }
                                .tgReadableLines()
                                .frame(maxWidth: .infinity, alignment: .leading)
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityElement(children: .combine)
                        .accessibilityAction(named: Text(store.t("Cerrar"))) { withAnimation(theme.spring) { notices.dismiss() } }
                        if notice.reply != nil {
                            TGButton(store.t("Reply")) { withAnimation(theme.spring) { notices.startReply() } }
                        }
                    }
                }
            }
            .padding(theme.emLength(0.75))
            .frame(maxWidth: theme.emLength(32))
            .background(theme.panel, in: theme.menuShape)
            .overlay(theme.menuShape.stroke(theme.line, lineWidth: 1))
            .tgPanelEffects(theme, theme.menuShape)
            .padding(.horizontal, theme.emLength(0.6))
            .padding(.top, theme.emLength(0.4))
            .transition(.move(edge: .top).combined(with: .opacity))
            .gesture(TGNoticeSwipe(notices: notices, theme: theme).gesture)
            .task(id: notice.id) { await TGNoticeSwipe.expire(notice, notices, theme) }
            .id(notice.id)
        } }
        .animation(theme.spring, value: notices.current?.id)
    }
}

/// «Moderno»: a system-like banner on the bar material, with a «Reply» button.
@available(iOS 17.0, *)
struct TGModernNoticeBanner: View {
    @ObservedObject var store: TGStore
    @ObservedObject var notices: TGNotices
    @Environment(\.tgTheme) private var theme
    @FocusState private var focused: Bool

    var body: some View {
        VStack(spacing: 0) { if let notice = notices.current {
            let shape = RoundedRectangle(cornerRadius: 24, style: .continuous)
            Group {
                if notices.editing {
                    VStack(alignment: .leading, spacing: 10) {
                        Text(notice.title).font(theme.font(.headline)).foregroundStyle(theme.textStyle).tgReadableLines()
                        TextField(store.t("Reply"), text: $notices.text, axis: .vertical)
                            .lineLimit(2...4)
                            .focused($focused)
                            .disabled(notices.tried)
                            .font(theme.font(.body))
                            .padding(.horizontal, 12).padding(.vertical, 8)
                            .background(theme.fill(theme.panel), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                            .onAppear { focused = true }
                        if let status = notices.status {
                            Text(status).font(theme.font(.footnote)).foregroundStyle(theme.muted)
                        }
                        HStack {
                            Spacer()
                            Button(store.t("Cancelar")) { withAnimation(theme.spring) { notices.dismiss() } }
                                .buttonStyle(.bordered)
                                .disabled(notices.sending)
                            Button(store.t("Enviar")) { Task { await notices.send() } }
                                .buttonStyle(.borderedProminent)
                                .disabled(!notices.canSend || notices.sending
                                          || notices.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                        }
                    }
                } else {
                    HStack(spacing: 12) {
                        Button { Task { await notices.open() } } label: {
                            HStack(spacing: 12) {
                                if let sender = notices.avatar {
                                    TGModernChatAvatar(store: store, chat: sender, size: 40)
                                } else {
                                    Image(systemName: "bubble.left.fill").font(.system(size: 20)).foregroundStyle(theme.accentFill(theme.strong))
                                        .frame(width: 40, height: 40)
                                }
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(notice.title).font(theme.font(.headline)).foregroundStyle(theme.textStyle).tgReadableLines()
                                    if !notice.conversation.isEmpty {
                                        Text(notice.conversation).font(theme.font(.caption)).foregroundStyle(theme.muted).tgReadableLines()
                                    }
                                    TGInlineLabel(store: store, text: notice.body, emoji: notice.emoji, account: notice.account).font(theme.font(.subheadline)).foregroundStyle(theme.textStyle).tgReadableLines(2)
                                }
                                .frame(maxWidth: .infinity, alignment: .leading)
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityElement(children: .combine)
                        .accessibilityAction(named: Text(store.t("Cerrar"))) { withAnimation(theme.spring) { notices.dismiss() } }
                        if notice.reply != nil {
                            Button { withAnimation(theme.spring) { notices.startReply() } } label: {
                                Label(store.t("Reply"), systemImage: "arrowshape.turn.up.left.fill").labelStyle(.iconOnly)
                                    .font(.system(size: 17, weight: .semibold))
                                    .frame(width: 40, height: 40)
                                    .background(theme.fill(theme.panel), in: Circle())
                            }
                            .buttonStyle(.plain)
                            .foregroundStyle(theme.accentFill(theme.strong))
                            .accessibilityLabel(store.t("Reply"))
                        }
                    }
                }
            }
            .padding(14)
            .frame(maxWidth: 520)
            .background(.ultraThinMaterial, in: shape)
            .tgPanelEffects(theme, shape)
            .shadow(color: .black.opacity(0.18), radius: 18, y: 6)
            .padding(.horizontal, 10)
            .padding(.top, 6)
            .background {
                GeometryReader { space in
                    Color.clear.onChange(of: space.size.height, initial: true) { _, height in
                        if notices.bannerHeight != height { notices.bannerHeight = height }
                    }
                }
            }
            .transition(.move(edge: .top).combined(with: .opacity))
            .gesture(TGNoticeSwipe(notices: notices, theme: theme).gesture)
            .task(id: notice.id) { await TGNoticeSwipe.expire(notice, notices, theme) }
            .id(notice.id)
        } }
        .animation(theme.spring, value: notices.current?.id)
    }
}

/// What both banners share: pushed up it leaves; it leaves alone after 5.5 s unless a reply is being written.
@available(iOS 17.0, *)
@MainActor
struct TGNoticeSwipe {
    let notices: TGNotices
    let theme: TGTheme

    var gesture: some Gesture {
        DragGesture(minimumDistance: theme.presentation.gestures.drag(12)).onEnded { drag in
            if !notices.editing, drag.translation.height < -theme.presentation.gestures.swipe(20) { withAnimation(theme.spring) { notices.dismiss() } }
        }
    }

    static func expire(_ notice: TGNotice, _ notices: TGNotices, _ theme: TGTheme) async {
        try? await Task.sleep(nanoseconds: 5_500_000_000)
        guard !Task.isCancelled, notices.current?.id == notice.id, !notices.editing else { return }
        withAnimation(theme.spring) { notices.dismiss() }
    }
}
