// Telegram message accents and profile backgrounds, shared with the Premium preview.
import SwiftUI

extension TGPeerStyle {
    // IDs 0...6 have no RGB entries in help.getPeerColors. Use the desktop chat's light/dark defaults.
    private static let day = ["#c5424b", "#a46019", "#7654b0", "#387e28", "#208688", "#2979ac", "#b04488"]
    private static let night = ["#e17076", "#eda86c", "#a695e7", "#7bc862", "#6ec9cb", "#65aadd", "#e98abd"]

    func nameColors(dark: Bool) -> [Color] {
        let palette = dark && !self.dark.isEmpty ? self.dark : light
        if !palette.isEmpty { return palette.prefix(3).map(Color.init(hex:)) }
        guard let color, color >= 0 else { return [] }
        return [Color(hex: (dark ? Self.night : Self.day)[color % Self.day.count])]
    }

    func nameColor(dark: Bool, enabled: Bool = true) -> Color? { enabled ? nameColors(dark: dark).first : nil }

    func profileColors(dark: Bool, fallback: [Color] = []) -> [Color] {
        let palette = dark && !profileDark.isEmpty ? profileDark : profileLight
        if !palette.isEmpty { return palette.map(Color.init(hex:)) }
        if !fallback.isEmpty { return fallback }
        guard let profileColor, profileColor >= 0 else { return [] }
        let pair = TGChat.palette[profileColor % TGChat.palette.count]
        return [Color(hex: pair.0), Color(hex: pair.1)]
    }

    static func ink(on colors: [Color]) -> Color {
        guard !colors.isEmpty else { return .white }
        func linear(_ x: CGFloat) -> CGFloat { x <= 0.04045 ? x / 12.92 : pow((x + 0.055) / 1.055, 2.4) }
        let total = colors.reduce(CGFloat.zero) { sum, color in
            var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0
            UIColor(color).getRed(&r, green: &g, blue: &b, alpha: nil)
            return sum + 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
        }
        return total / CGFloat(colors.count) > 0.179 ? .black : .white
    }
}

/// A single solid rail, or a diagonal repeat of the two or three supplied colors.
@available(iOS 17.0, *)
struct TGPeerStripe: View {
    let colors: [Color]

    var body: some View {
        Canvas { context, size in
            guard let first = colors.first, size.width > 0 else { return }
            context.fill(Path(CGRect(origin: .zero, size: size)), with: .color(first))
            let count = min(3, colors.count)
            guard count > 1 else { return }
            let width = size.width, step = width * 2.5
            for index in 0...Int(ceil((size.height + width) / step)) where !index.isMultiple(of: count) {
                let top = CGFloat(index) * step
                var stripe = Path()
                stripe.move(to: CGPoint(x: 0, y: top))
                stripe.addLine(to: CGPoint(x: width, y: top - width))
                stripe.addLine(to: CGPoint(x: width, y: top - width + step))
                stripe.addLine(to: CGPoint(x: 0, y: top + step))
                stripe.closeSubpath()
                context.fill(stripe, with: .color(colors[index % count]))
            }
        }
        .frame(width: 3)
        .clipShape(Capsule())
        .accessibilityHidden(true)
    }
}

/// Render one account-bound custom emoji repeatedly, without a view or request per tile.
@available(iOS 17.0, *)
struct TGPeerPattern: View {
    let store: TGStore
    let icon: String?
    let color: Color
    var profile = false
    @State private var art: (url: URL, image: UIImage)?

    var body: some View {
        let url = icon.flatMap { id -> URL? in
            guard let account = store.account, !store.locked, (Int64(id) ?? 0) > 0 else { return nil }
            return store.client.bound(to: account).resource("/sticker", ["id": id])
        }
        TGStickerFrames(url: store.locked || store.settings["animated_emoji"]?.bool == false ? nil : url) { frame in
            pattern(frame ?? (art?.url == url ? art?.image : nil))
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .task(id: url) {
            guard let url else { art = nil; return }
            guard art?.url != url, let image = await TGEmojiArt.image(url, side: 32), !Task.isCancelled else { return }
            art = (url, image)
        }
    }

    private func pattern(_ image: UIImage?) -> some View {
        Canvas { context, size in
            guard let image else { return }
            var stamp = context.resolve(Image(uiImage: image).renderingMode(.template))
            stamp.shading = .color(color)
            func draw(_ x: CGFloat, _ y: CGFloat, _ side: CGFloat, _ alpha: Double) {
                context.opacity = alpha
                context.draw(stamp, in: CGRect(x: x - side / 2, y: y - side / 2, width: side, height: side))
            }
            if profile {
                let unit = min(size.width / 4, size.height / 2.4)
                for ring in 0..<3 {
                    let count = 9 + ring * 5
                    let radius = unit * (0.68 + CGFloat(ring) * 0.42)
                    for i in 0..<count {
                        let angle = CGFloat(i) * 2 * .pi / CGFloat(count) + CGFloat(ring) * 0.32
                        draw(size.width / 2 + cos(angle) * radius, size.height / 2 + sin(angle) * radius,
                             unit * (0.18 - CGFloat(ring) * 0.025), 0.23 - Double(ring) * 0.065)
                    }
                }
            } else {
                for column in 0..<5 {
                    let x = size.width - 13 - CGFloat(column) * 23
                    guard x > 0 else { break }
                    let offset: CGFloat = column.isMultiple(of: 2) ? 11 : 23
                    for y in stride(from: offset, to: size.height + 5, by: 27) {
                        draw(x, y, 15, 0.21 - Double(column) * 0.04)
                    }
                }
            }
        }
    }
}
