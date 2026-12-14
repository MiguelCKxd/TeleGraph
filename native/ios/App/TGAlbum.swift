import SwiftUI

/// 4.3 (point 9): an album as Telegram draws it. Two pictures side by side; from three on, the first
/// across the top and the rest below in rows of three or two. Each one opens the viewer on itself.
@available(iOS 17.0, *)
struct TGAlbumGrid: View {
    @ObservedObject var store: TGStore
    let peer: Int64
    let items: [TGMessage]
    /// The album's width (a single photo's longest side).
    let side: CGFloat
    var radius: CGFloat = 0
    var border: Color?
    let fill: Color
    let ink: Color
    var modern = false
    let open: (TGMessage) -> Void
    /// «Clásico»: a picture's long press opens the message's menu (its tap would keep the row's from starting).
    var hold: (() -> Void)?
    /// While choosing messages: the chosen ones; each picture then shows its own circle and a tap
    /// chooses that picture alone (the album's circle, beside it, chooses them all).
    var picked: Set<Int64>?
    var pick: ((Int64) -> Void)?

    static let gap: CGFloat = 2
    /// The first picture's height, as a share of the width: between a wide strip and a square.
    static let topHeight: ClosedRange<CGFloat> = 0.5...0.95

    /// Which pictures go in each row.
    static func rows(_ count: Int) -> [Range<Int>] {
        guard count > 2 else { return [0..<count] }
        var rows = [0..<1]
        var start = 1
        var left = count - 1
        while left > 0 {
            let size = left == 2 || left == 4 ? 2 : min(3, left)
            rows.append(start..<start + size)
            start += size
            left -= size
        }
        return rows
    }

    private func size(_ row: Range<Int>) -> CGSize {
        let width = (side - Self.gap * CGFloat(row.count - 1)) / CGFloat(row.count)
        if row.count == 1, let first = items.first, first.width > 0, first.height > 0 {
            let height = side * CGFloat(first.height) / CGFloat(first.width)
            return CGSize(width: width, height: min(side * Self.topHeight.upperBound, max(side * Self.topHeight.lowerBound, height)))
        }
        return CGSize(width: width, height: row.count == 2 ? width * 0.85 : width)
    }

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: radius, style: .continuous)
        VStack(spacing: Self.gap) {
            ForEach(Self.rows(items.count), id: \.lowerBound) { row in
                let tile = size(row)
                HStack(spacing: Self.gap) {
                    ForEach(row, id: \.self) { index in
                        picture(items[index], index: index, tile: tile)
                    }
                }
            }
        }
        .frame(width: side, alignment: .leading)
        .clipShape(shape)
        .overlay { if let border { shape.stroke(border, lineWidth: 1) } }
    }

    @ViewBuilder
    private func picture(_ item: TGMessage, index: Int, tile: CGSize) -> some View {
        let preview = TGMediaPreview(store: store, peer: peer, message: item, side: side, fill: fill, ink: ink,
                                     modern: modern, tile: tile)
            .contentShape(Rectangle())
            .accessibilityLabel(store.t(item.mediaLabel ?? "Foto") + " \(index + 1)/\(items.count)")
            .accessibilityAddTraits(item.viewable ? .isButton : [])
        let marked = preview.background(TGAlbumTile(id: item.id))
        if let picked, let pick {
            let chosen = picked.contains(item.id)
            marked
                .overlay(alignment: .topTrailing) { TGPickCircle(chosen: chosen, ink: ink).padding(6) }
                .onTapGesture { pick(item.id) }
                .accessibilityAddTraits(chosen ? [.isButton, .isSelected] : .isButton)
        } else if let hold {
            marked.tgTapHold(tap: { if item.viewable { open(item) } }, hold: {
                TGAlbumTile.pressed = item.id
                hold()
            })
        } else {
            marked.onTapGesture { if item.viewable { open(item) } }
        }
    }
}

/// The round mark of something chosen while choosing messages (Telegram's check circle).
@available(iOS 17.0, *)
struct TGPickCircle: View {
    let chosen: Bool
    let ink: Color

    var body: some View {
        ZStack {
            Circle().fill(chosen ? Color.accentColor : .black.opacity(0.25))
            Circle().stroke(.white, lineWidth: 1.5)
            if chosen { Image(systemName: "checkmark").font(.system(size: 11, weight: .bold)).foregroundStyle(.white) }
        }
        .frame(width: 22, height: 22)
        .accessibilityHidden(true)
    }
}

/// Marks where an album's picture is, so the message menu knows which one was pressed
/// («Reply to photo»). The press itself goes on as before; this view takes no touches.
@available(iOS 17.0, *)
struct TGAlbumTile: UIViewRepresentable {
    let id: Int64

    /// The picture of an album the last menu was opened from; nil when it was opened elsewhere.
    @MainActor static var pressed: Int64?
    private static let tiles = NSHashTable<Marker>.weakObjects()

    final class Marker: UIView {
        var id: Int64 = 0
    }

    /// The picture under `location` (in `view`), if the press was on one.
    @MainActor static func picture(at location: CGPoint, in view: UIView) -> Int64? {
        tiles.allObjects.first {
            $0.window != nil && $0.isDescendant(of: view) && $0.bounds.contains($0.convert(location, from: view))
        }?.id
    }

    func makeUIView(context: Context) -> Marker {
        let marker = Marker()
        marker.isUserInteractionEnabled = false
        marker.id = id
        Self.tiles.add(marker)
        return marker
    }

    func updateUIView(_ uiView: Marker, context: Context) { uiView.id = id }
}

/// An album of files (documents or songs sent together): one under the other, in the same message.
@available(iOS 17.0, *)
struct TGAlbumFiles<File: View>: View {
    let items: [TGMessage]
    @ViewBuilder let file: (TGMessage) -> File

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            ForEach(items) { item in file(item) }
        }
    }
}

/// 4.3: a small button that puts the keyboard away. The iPhone's keyboard has no key for it (the iPad's
/// does), so while it is up a small circle floats just over the end of the writing bar: it takes no room
/// from the bar, and it goes when the keyboard does.
@available(iOS 17.0, *)
struct TGKeyboardDismiss: ViewModifier {
    @ObservedObject var store: TGStore
    @Binding var focused: Bool
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.horizontalSizeClass) private var width

    static let side: CGFloat = 30

    func body(content: Content) -> some View {
        content.overlay(alignment: .topTrailing) {
            // Only the button fades: an animation over the whole bar fought the keyboard moving it.
            ZStack {
                // The iPad's keyboard has its own key.
                if focused && width != .regular {
                    Button {
                        focused = false
                    } label: {
                        Image(systemName: "keyboard.chevron.compact.down")
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundStyle(modern ? theme.controlStrong : theme.text)
                            .frame(width: Self.side, height: Self.side)
                            .background {
                                if modern {
                                    Circle().fill(.regularMaterial)
                                } else {
                                    theme.buttonShape.fill(theme.fill(theme.panel))
                                    theme.buttonShape.stroke(theme.line, lineWidth: 1)
                                }
                            }
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .padding(.trailing, modern ? 14 : theme.emLength(0.4))
                    .offset(y: -(Self.side + 6))
                    .transition(.opacity)
                    .accessibilityLabel(store.t("Hide keyboard"))
                }
            }
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.18), value: focused)
        }
    }
}
