// Modern Settings tab. The account label is the profile name, even when the chooser has a local alias.
import SwiftUI

@available(iOS 17.0, *)
@MainActor
func tgAccountAvatarImage(_ store: TGStore, side: CGFloat = 28) async -> UIImage? {
    guard !store.locked, let key = store.account,
          let account = store.accounts.first(where: { $0.key == key }) else { return nil }
    let revision = store.revision
    var photo: UIImage?
    if let peer = account.userID {
        let url = store.client.resource("/avatar", ["peer": String(peer), "account_key": key])
        if let (data, response) = try? await URLSession.shared.data(from: url),
           (response as? HTTPURLResponse)?.statusCode == 200 {
            photo = UIImage(data: data)
        }
    }
    guard !Task.isCancelled, !store.locked, store.revision == revision, store.account == key,
          let current = store.accounts.first(where: { $0.key == key }), current.userID == account.userID else { return nil }

    let label = current.label.trimmingCharacters(in: .whitespacesAndNewlines)
    let name = label.isEmpty || label == current.userID.map(String.init) || label.first == "+" && !label.contains(where: \.isLetter)
        ? current.alias : label
    let chat = TGChat(id: current.userID ?? 0, name: name)
    let colors = TGChat.palette[chat.paletteIndex]
    let avatar = ZStack {
        if let photo {
            Image(uiImage: photo).resizable().scaledToFill()
        } else {
            LinearGradient(colors: [Color(hex: colors.0), Color(hex: colors.1)], startPoint: .top, endPoint: .bottom)
            Text(verbatim: chat.initials)
                .font(.system(size: side * 0.38, weight: .semibold, design: .rounded))
                .foregroundStyle(.white)
                .lineLimit(1).minimumScaleFactor(0.6)
        }
    }
    .frame(width: side, height: side)
    .clipShape(Circle())

    let renderer = ImageRenderer(content: avatar)
    renderer.scale = UIGraphicsImageRendererFormat.default().scale
    return renderer.uiImage?.withRenderingMode(.alwaysOriginal)
}

@available(iOS 17.0, *)
struct TGAccountMenuRevision: Equatable {
    let owner: String?
    let accounts: [TGAccount]
    let generation: Int
    let visible: Bool
    let mode: String
    let accent: Color
    let gradient: TGLocalGradient?
}

/// UIKit provides a single image slot per menu action. Keep its title, selection state,
/// accessibility and layout native. Only the account artwork is rendered here.
@available(iOS 17.0, *)
struct TGAccountMenuArt {
    let account: TGAccount
    let mode: String
    let photo: UIImage
    var image: UIImage
    var suffix = ""

    @MainActor static func load(_ store: TGStore, account: TGAccount, mode: String) async -> Self? {
        guard let owner = store.account, !store.locked else { return nil }
        let url = store.client.resource("/account-avatar", ["account": account.key, "v": String(store.revision)])
        let source = await TGEmojiArt.source(url)
        guard !Task.isCancelled, store.account == owner, !store.locked,
              store.accounts.contains(account) else { return nil }
        let chat = TGChat(id: account.userID ?? 0, name: account.label)
        let palette = TGChat.palette[chat.paletteIndex]
        let side: CGFloat = 28
        let circle = ZStack {
            if let source {
                Image(uiImage: source).resizable().scaledToFill()
            } else {
                LinearGradient(colors: [Color(hex: palette.0), Color(hex: palette.1)], startPoint: .top, endPoint: .bottom)
                Text(verbatim: chat.initials).font(.system(size: 11, weight: .semibold, design: .rounded))
                    .foregroundStyle(.white).lineLimit(1).minimumScaleFactor(0.6)
            }
        }.frame(width: side, height: side).clipShape(Circle())
        let renderer = ImageRenderer(content: circle)
        renderer.scale = UIGraphicsImageRendererFormat.default().scale
        guard let photo = renderer.uiImage?.withRenderingMode(.alwaysOriginal) else { return nil }
        var result = Self(account: account, mode: mode, photo: photo, image: photo)
        guard mode != "photo", let status = account.emojiStatus,
              (status.until ?? .infinity) > Date().timeIntervalSince1970 else { return result }
        let client = store.client.bound(to: owner)
        if mode == "unicode" {
            let item = try? await client.telegramPanel(account: .string(owner), page: "account_emoji", peer: 0,
                                                       args: ["id": .string(status.id)])
            if let emoji = item?["emoji"]?.string, !emoji.isEmpty { result.suffix = " " + emoji }
        } else if let emoji = await TGEmojiArt.image(client.resource("/sticker", ["id": status.id]), side: 13) {
            let tinted = await TGStatusTint.usesAccent(client, owner: owner, id: status.id)
            let theme = store.theme
            let combined = HStack(spacing: 1) {
                Image(uiImage: photo).resizable().frame(width: 24, height: 24)
                Image(uiImage: emoji).renderingMode(tinted ? .template : .original).resizable()
                    .scaledToFit().frame(width: 13, height: 13).foregroundStyle(theme.accentFill(theme.strong))
            }
            let artwork = ImageRenderer(content: combined)
            artwork.scale = renderer.scale
            result.image = artwork.uiImage?.withRenderingMode(.alwaysOriginal) ?? photo
        }
        return result
    }
}
