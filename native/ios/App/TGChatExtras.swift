// 4.0 phase 3j: a bot's buttons under its messages (app.js keyboardNode and pressButton), a channel post's
// «💬 Comments» (openComments) and the question before clearing, leaving or deleting a chat (leaveItems),
// in «Clásico» and «Moderno». TGConversation.swift and TGChats.swift do the work. As
// native/android/App/TGChatExtras.kt.
import SwiftUI

// MARK: a bot's buttons

/// `.keyboard`: a bot's buttons under its message, row by row; the ones this app cannot do stay greyed.
@available(iOS 17.0, *)
struct TGBotKeyboard: View {
    @ObservedObject var store: TGStore
    let message: TGMessage
    let modern: Bool
    var ink: Color?
    var windowChat: TGChat?
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @Environment(\.openURL) private var openURL
    @State private var busy = false

    var body: some View {
        let gap: CGFloat = modern ? 4 : theme.emLength(0.2)
        VStack(spacing: gap) {
            ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
                // The keys of a row as tall as the tallest (a long one takes two lines).
                HStack(spacing: gap) {
                    ForEach(row) { key in
                        button(key).frame(maxWidth: .infinity, maxHeight: .infinity)
                    }
                }
                .fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(.top, gap)
    }

    private var rows: [[TGBotKey]] {
        // A separate chat window does not own the main conversation's callbacks.
        guard windowChat != nil else { return message.keyboard }
        return message.keyboard.map { $0.filter(\.miniAppButton) }.filter { !$0.isEmpty }
    }

    @ViewBuilder
    private func button(_ key: TGBotKey) -> some View {
        let supported = key.supported || key.miniAppButton
        if modern {
            let tint = ink ?? theme.strong
            Button { press(key) } label: {
                Text(key.text).font(theme.font(.subheadline, bold: true)).foregroundStyle(tint)
                    .multilineTextAlignment(.center).lineLimit(2)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.vertical, 6)
                    .frame(maxWidth: .infinity, minHeight: 36, maxHeight: .infinity)
                    .padding(.horizontal, 8)
                    .background(tint.opacity(0.12), in: RoundedRectangle(cornerRadius: 8, style: .continuous))
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .opacity(supported ? 1 : 0.45)
            .disabled(!supported || busy)
        } else {
            // 5.1: two lines, centred, as in Moderno and Telegram (one line cut a key's words after a few letters).
            TGButton(key.text, lines: 2) { press(key) }
                .opacity(supported ? 1 : 0.45)
                .disabled(!supported || busy)
        }
    }

    private func press(_ key: TGBotKey) {
        guard !busy, windowChat != nil || store.conversation.selection == nil else { return }
        if key.miniAppButton {
            guard let peer = windowChat?.id ?? store.conversation.peer else { return }
            let origin = windowChat?.name ?? store.chats.chat(peer)?.name ?? key.text
            store.presentMiniApp(name: message.sender.isEmpty ? origin : message.sender, peer: peer,
                                 message: message.id, key: key)
            return
        }
        guard windowChat == nil else { return }
        busy = true
        Task {
            let answer = await store.conversation.pressButton(message, key)
            busy = false
            guard let answer else { return }
            if let notice = answer.notice {
                if answer.alert {
                    store.conversation.tool = .result(title: message.sender.isEmpty ? key.text : message.sender, text: store.t(notice))
                } else {
                    store.toast = store.t(notice)
                }
            }
            if let copy = answer.copy {
                UIPasteboard.general.string = copy
                store.toast = store.t("Copiado.")
            }
            if let link = answer.url, let url = URL(string: link), ["http", "https", "tg"].contains(url.scheme?.lowercased() ?? "") {
                if !store.openMiniApp(url, peer: store.conversation.peer) { openURL(url) }
            }
            if let id = answer.profile { navigate(.profile(TGChat(id: id, name: ""))) }
        }
    }
}

// MARK: a channel post's comments

/// «💬 3 Comments» or «💬 Leave a comment» under a channel post (app.js: the comments-button); a tap opens them.
@available(iOS 17.0, *)
struct TGCommentsButton: View {
    @ObservedObject var store: TGStore
    let chat: TGChat
    let message: TGMessage
    let modern: Bool
    var ink: Color?
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate

    var body: some View {
        // Not inside the comments themselves: the post's copy there leads nowhere else.
        if let count = message.comments, store.conversation.discussion == nil {
            // 5.1: one comment in the singular («1 Comments» before).
            let label = count > 1 ? "\(count) " + store.t("Comments")
                : count == 1 ? "1 " + store.t("Comentario") : store.t("Leave a comment")
            Button {
                guard store.conversation.selection == nil else { return }
                navigate(.comments(chat, message.id))
            } label: {
                if modern {
                    Label(label, systemImage: "bubble.left").font(theme.font(.subheadline, bold: true))
                        .foregroundStyle(ink ?? theme.strong)
                        .padding(.vertical, 2)
                } else {
                    Text("💬 " + label).font(theme.ems(0.9)).foregroundStyle(ink ?? theme.control)
                        .padding(.vertical, theme.emLength(0.2))
                }
            }
            .buttonStyle(.plain)
        }
    }
}

// MARK: clear, leave or delete a chat

/// What a chat's menu asked for: «Clear history» (`clear`), or «Leave» / «Delete chat».
struct TGEnding: Identifiable, Hashable {
    let chat: TGChat
    let clear: Bool
    var id: String { "\(chat.id)-\(clear)" }
}

@available(iOS 17.0, *)
extension TGStore {
    /// The menu's choices that end a chat (app.js leaveItems): «Clear history», then «Leave», «Delete chat»
    /// or «Cerrar chat secreto».
    func endings(_ chat: TGChat) -> [(label: String, ending: TGEnding)] {
        [(label: t("Clear history"), ending: TGEnding(chat: chat, clear: true)),
         (label: t(chats.leaveLabel(chat)), ending: TGEnding(chat: chat, clear: false))]
    }

    /// The choice's own words: «Clear history», «Leave», «Delete chat» or «Cerrar chat secreto».
    func label(_ ending: TGEnding) -> String {
        t(ending.clear ? "Clear history" : chats.leaveLabel(ending.chat))
    }

    /// «Clear history?» or «Leave: name?» / «Delete chat: name?».
    func question(_ ending: TGEnding) -> String {
        ending.clear ? label(ending) + "?" : label(ending) + ": " + ending.chat.name + "?"
    }

    /// It happens: true when it went through.
    func end(_ ending: TGEnding) async -> Bool {
        let done = ending.clear ? await chats.clearHistory(ending.chat) : await chats.leave(ending.chat)
        if done { TGHaptics.success() }
        return done
    }
}

@available(iOS 17.0, *)
extension View {
    /// The question before `ending` happens: a sheet «+-- Clear history? --+» in «Clásico», the system's alert
    /// in «Moderno»; `done` follows when it went through (the chat's screen closes after leaving).
    func tgEndingQuestion(_ store: TGStore, _ ending: Binding<TGEnding?>, modern: Bool,
                          done: @escaping (TGEnding) -> Void = { _ in }) -> some View {
        modifier(TGEndingQuestion(store: store, ending: ending, modern: modern, done: done))
    }
}

@available(iOS 17.0, *)
private struct TGEndingQuestion: ViewModifier {
    @ObservedObject var store: TGStore
    @Binding var ending: TGEnding?
    let modern: Bool
    let done: (TGEnding) -> Void

    private func act(_ chosen: TGEnding) {
        ending = nil
        Task { if await store.end(chosen) { done(chosen) } }
    }

    func body(content: Content) -> some View {
        if modern {
            content.alert(ending.map { store.question($0) } ?? "", isPresented: Binding(get: { ending != nil }, set: { if !$0 { ending = nil } }),
                          presenting: ending) { chosen in
                Button(store.label(chosen), role: .destructive) { act(chosen) }
                Button(store.t("Cancelar"), role: .cancel) {}
            }
        } else {
            content.sheet(item: $ending) { chosen in
                TGSheet(title: store.question(chosen)) {
                    TGSheetItem(store.label(chosen), danger: true) { act(chosen) }
                    TGSheetItem(store.t("Cancelar")) { ending = nil }
                }
            }
        }
    }
}

/// 5.0.1: a group or channel opened without being in it (from a link, search or a folder): «Join» stands where the
/// composer goes, as in Telegram. Telegram's answer decides what follows (joined, request sent, queued offline).
@available(iOS 17.0, *)
struct TGJoinBar: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    private func join() { Task { await conversation.join() } }

    var body: some View {
        Group {
            if modern {
                Button(action: join) {
                    ZStack {
                        Text(store.t("Unirse")).font(theme.font(.headline, bold: true)).opacity(conversation.joining ? 0 : 1)
                        if conversation.joining { ProgressView().tint(theme.background) }
                    }
                    .frame(maxWidth: .infinity, minHeight: 44)
                }
                .buttonStyle(.borderedProminent).buttonBorderShape(.capsule).tint(theme.strong)
                .padding(.horizontal, 12).padding(.vertical, 8)
            } else {
                TGButton(store.t("Unirse"), primary: true, action: join)
                    .frame(maxWidth: .infinity)
                    .padding(theme.emLength(0.6))
                    .background(theme.barStyle)
                    .tgSeparator(theme, style: "solid", color: theme.line)
            }
        }
        .disabled(conversation.joining)
        .accessibilityHint(store.t("Unirse al grupo o canal"))
        .transition(.opacity)
    }
}

// MARK: «Reenviado de X»

@available(iOS 17.0, *)
extension View {
    /// 5.1.1: a forwarded message's header opens where it came from (TGConversation.openForwardOrigin), as in
    /// Telegram. VoiceOver reads it as a button that opens the original message.
    func tgForwardHeader(_ store: TGStore, open: (() -> Void)?) -> some View {
        contentShape(Rectangle())
            .onTapGesture { open?() }
            .accessibilityElement(children: .combine)
            .accessibilityAddTraits(open == nil ? [] : .isButton)
            .accessibilityHint(open == nil ? "" : store.t("Open the original message"))
    }
}
