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
    private var owner: String?
    private var revision = -1
    struct Key: Equatable {
        let folder: Int64?
        let revision: Int
        let shared: Bool
    }
    private var request = 0
    private var joinedDuringLoad = Set<Int64>()

    func matches(_ store: TGStore, chats: TGChatList) -> Bool {
        !store.locked && owner != nil && owner == store.account && revision == store.revision
            && folder != nil && folder == chats.folder
    }
    /// The last answer per account and folder: going back to a folder shows its section at once, and another
    /// folder's chats never stay on screen while Telegram answers.
    private var known: [String: [TGFolderPeer]] = [:]

    func load(_ store: TGStore, chats: TGChatList) async {
        request &+= 1
        let ticket = request
        joinedDuringLoad.removeAll()
        if owner != store.account || revision != store.revision {
            joining.removeAll()
            known.removeAll()
            owner = store.account
            revision = store.revision
        }
        let shared = chats.folders.first { $0.id == chats.folder && $0.shared }
        folder = shared?.id
        guard !store.locked, let shared, let account = store.account else { if !peers.isEmpty { peers = [] }; return }
        let key = "\(account):\(shared.id)"
        let cached = known[key] ?? []
        if peers != cached { peers = cached }
        guard let value = try? await store.client.folderUnjoined(folder: .number(Double(shared.id)), account: .string(account)),
              !Task.isCancelled, ticket == request, matches(store, chats: chats), value.array != nil else { return }
        var seen = Set<Int64>()
        let fresh = TGFolderPeer.list(value).filter {
            $0.id != 0 && !joinedDuringLoad.contains($0.id) && seen.insert($0.id).inserted
        }
        known[key] = fresh
        if peers != fresh { peers = fresh }
    }

    func join(_ peer: TGFolderPeer, store: TGStore, chats: TGChatList) async {
        guard matches(store, chats: chats), let account = store.account,
              peers.contains(where: { $0.id == peer.id }), joining.insert(peer.id).inserted else { return }
        let visit = revision
        defer { if owner == account, revision == visit { joining.remove(peer.id) } }
        do {
            _ = try await store.client.bound(to: account).join(peer: .number(Double(peer.id)))
            guard !store.locked, store.account == account, store.revision == visit else { return }
            joinedDuringLoad.insert(peer.id)
            peers.removeAll { $0.id == peer.id }
            // 5.1: the cache kept it, so the next load (the list's refresh) showed it with «Join» again until
            // Telegram answered. It goes from every folder of this account kept here.
            for key in known.keys where key.hasPrefix(account + ":") { known[key]?.removeAll { $0.id == peer.id } }
            await chats.refresh()
        } catch {
            // 5.1: nothing for a cancelled request; it said «Error».
            guard !store.locked, store.account == account, store.revision == visit else { return }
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
        if model.matches(store, chats: chats), !model.peers.isEmpty, chats.folders.contains(where: { $0.id == chats.folder && $0.shared }) {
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
        let revision = store.revision
        let join = {
            Task { @MainActor in
                guard store.revision == revision else { return }
                await model.join(peer, store: store, chats: chats)
            }
        }
        return HStack(spacing: 12) {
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
                Button(store.t("Unirse")) { _ = join() }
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
            if !model.joining.contains(peer.id) { _ = join() }
        }
        .listRowBackground(Color.clear)
    }
}
