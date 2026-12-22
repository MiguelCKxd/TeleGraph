// 4.3 (punto 18): a shared folder (a chat folder link) also lists, at its foot, the groups and channels of the
// folder you are not in, with «Join», as Telegram does. Core.api_folder_unjoined answers them.
import SwiftUI

/// The chats of the open shared folder that you have not joined; loaded when the folder tab changes.
@available(iOS 17.0, *)
@MainActor
final class TGFolderUnjoinedModel: ObservableObject {
    @Published private(set) var peers: [TGFolderPeer] = []
    @Published private(set) var joining = Set<Int64>()
    private var folder: Int64?
    /// The last answer per account and folder: going back to a folder shows its section at once, and another
    /// folder's chats never stay on screen while Telegram answers.
    private var known: [String: [TGFolderPeer]] = [:]

    func load(_ store: TGStore, chats: TGChatList) async {
        let shared = chats.folders.first { $0.id == chats.folder && $0.shared }
        folder = shared?.id
        guard let shared, let account = store.account else { if !peers.isEmpty { peers = [] }; return }
        let key = "\(account):\(shared.id)"
        let cached = known[key] ?? []
        if peers != cached { peers = cached }
        let value = try? await store.client.folderUnjoined(folder: .number(Double(shared.id)), account: .string(account))
        // The tab or the account changed while Telegram answered.
        guard folder == shared.id, store.account == account else { return }
        let fresh = TGFolderPeer.list(value)
        known[key] = fresh
        if peers != fresh { peers = fresh }
    }

    func join(_ peer: TGFolderPeer, store: TGStore, chats: TGChatList) async {
        joining.insert(peer.id)
        defer { joining.remove(peer.id) }
        let account = store.account
        do {
            _ = try await store.client.join(peer: .number(Double(peer.id)))
            peers.removeAll { $0.id == peer.id }
            // 5.1: the cache kept it, so the next load (the list's refresh) showed it with «Join» again until
            // Telegram answered. It goes from every folder of this account kept here.
            if let account {
                for key in known.keys where key.hasPrefix(account + ":") { known[key]?.removeAll { $0.id == peer.id } }
            }
            await chats.refresh()
        } catch {
            // 5.1: nothing for a cancelled request; it said «Error».
            if let message = store.failureText(error) { store.toast = message }
        }
    }
}

/// The section under the folder's own chats; nothing when the folder is not shared or you are in all its chats.
@available(iOS 17.0, *)
struct TGFolderUnjoined: View {
    let store: TGStore
    @ObservedObject var chats: TGChatList
    @ObservedObject var model: TGFolderUnjoinedModel
    let modern: Bool
    let open: (TGFolderPeer) -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if !model.peers.isEmpty, chats.folders.contains(where: { $0.id == chats.folder && $0.shared }) {
            Section {
                ForEach(model.peers) { peer in row(peer) }
                // The floating compose button never covers the last «Join» (Clásico leaves its own room).
                if modern {
                    Color.clear.frame(height: 72).listRowBackground(Color.clear).listRowSeparator(.hidden)
                }
            } header: {
                Text(store.t("Chats you haven't joined"))
                    .font(theme.font(.footnote, bold: true))
                    .foregroundStyle(theme.muted)
                    .padding(.horizontal, modern ? 16 : 10)
                    .padding(.vertical, 6)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(modern ? Color.clear : theme.background)
                    .listRowInsets(EdgeInsets())
            }
        }
    }

    private func row(_ peer: TGFolderPeer) -> some View {
        HStack(spacing: 12) {
            TGModernChatAvatar(store: store, chat: peer.chat, size: modern ? 46 : 38)
            VStack(alignment: .leading, spacing: 2) {
                Text(peer.name).font(theme.font(.body, bold: true)).foregroundStyle(theme.textStyle).lineLimit(1)
                Text(store.t(peer.kind == "channel" ? "Channel" : "Group"))
                    .font(theme.font(.subheadline)).foregroundStyle(theme.muted).lineLimit(1)
            }
            Spacer(minLength: 8)
            if model.joining.contains(peer.id) {
                ProgressView().tint(theme.controlStrong)
            } else {
                Button(store.t("Unirse")) { Task { await model.join(peer, store: store, chats: chats) } }
                    .buttonStyle(.borderless)
                    .font(theme.font(.subheadline, bold: true))
                    .foregroundStyle(modern ? theme.background : theme.controlStrong)
                    .padding(.horizontal, 14).padding(.vertical, 6)
                    .background(modern ? AnyShapeStyle(theme.controlStrong) : AnyShapeStyle(Color.clear), in: Capsule())
                    // Clásico keeps its square terminal frame, like the folder tabs.
                    .overlay { if !modern { Rectangle().stroke(theme.controlStrong, lineWidth: 1) } }
                    .accessibilityLabel("\(store.t("Unirse")) \(peer.name)")
            }
        }
        .padding(.vertical, modern ? 4 : 2)
        .contentShape(Rectangle())
        .onTapGesture { open(peer) }
        // 5.1: for VoiceOver the row opens the chat like a tap, and «Unirse» is one of its actions (the row was
        // read as plain text and could not be opened).
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
        .accessibilityAction { open(peer) }
        .accessibilityAction(named: store.t("Unirse")) {
            if !model.joining.contains(peer.id) { Task { await model.join(peer, store: store, chats: chats) } }
        }
        .listRowBackground(Color.clear)
    }
}
