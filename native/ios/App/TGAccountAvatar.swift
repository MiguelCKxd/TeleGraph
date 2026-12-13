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
