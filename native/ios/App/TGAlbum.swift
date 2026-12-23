import SwiftUI

/// 4.3 (point 9): an album as Telegram draws it. Two pictures side by side; from three on, the first
/// across the top and the rest below in rows of three or two. Each one opens the viewer on itself.
@available(iOS 17.0, *)
struct TGAlbumGrid: View {
    /// 5.1: not observed (TGRowLook).
    let store: TGStore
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
    var look = TGRowLook()

    nonisolated static let gap: CGFloat = 2
    /// The first picture's height, as a share of the width: between a wide strip and a square.
    nonisolated static let topHeight: ClosedRange<CGFloat> = 0.5...0.95

    /// Which pictures go in each row.
    nonisolated static func rows(_ count: Int) -> [Range<Int>] {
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

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: radius, style: .continuous)
        let shapes = items.map { $0.width > 0 && $0.height > 0 ? CGFloat($0.height) / CGFloat($0.width) : nil }
        TGAlbumLayout(count: items.count, shapes: shapes, side: side) {
            ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
                picture(item, index: index)
            }
        }
        .clipShape(shape)
        .overlay { if let border { shape.stroke(border, lineWidth: 1) } }
    }

    @ViewBuilder
    private func picture(_ item: TGMessage, index: Int) -> some View {
        let preview = TGMediaPreview(store: store, peer: peer, message: item, side: side, fill: fill, ink: ink,
                                     modern: modern, tiled: true, look: look)
            .contentShape(Rectangle())
            .accessibilityLabel(store.t(item.kind == "gif" ? "GIF" : item.mediaLabel ?? "Foto") + " \(index + 1)/\(items.count)")
            .accessibilityAddTraits(item.viewable ? .isButton : [])
        let marked = preview.background(TGAlbumTile(id: item.id))
        if let picked, let pick {
            let chosen = picked.contains(item.id)
            marked
                .overlay(alignment: .topTrailing) { TGPickCircle(chosen: chosen, modern: modern).padding(6) }
                .onTapGesture { pick(item.id) }
                .accessibilityAddTraits(chosen ? [.isButton, .isSelected] : .isButton)
        } else if let hold {
            marked.tgTapHold(tap: { if item.viewable { open(item) } }, hold: {
                TGAlbumTile.pressed = item.id
                hold()
            })
            .tgSecondaryClick {
                // A tile is smaller than the bubble and wins the Mac click.
                TGAlbumTile.pressed = item.id
                defer { TGAlbumTile.pressed = nil }
                hold()
            }
        } else {
            marked.onTapGesture { if item.viewable { open(item) } }
        }
    }
}

/// 5.1: the album's tiles, laid out for the width the bubble offers (`side` at most). With a fixed width the album
/// ran past the bubble and off the screen on narrow phones (22em is about 374 points in «Clásico»).
/// 5.1: the tiles follow the pictures' shapes, as Telegram's mosaic: two portraits make a tall pair, two wide ones
/// go one above the other, and a portrait first picture of three or four takes the left with the rest stacked
/// beside it (everything was cut to the same 0.85 pair or an almost square top, so heads were cropped).
@available(iOS 17.0, *)
private struct TGAlbumLayout: Layout {
    let count: Int
    /// Each picture's height as a share of its width, when known.
    let shapes: [CGFloat?]
    let side: CGFloat

    private var first: CGFloat? { shapes.first ?? nil }

    private func shape(_ index: Int) -> CGFloat { (shapes.indices.contains(index) ? shapes[index] : nil) ?? 1 }

    private func average(_ range: Range<Int>) -> CGFloat {
        range.isEmpty ? 1 : range.map(shape).reduce(0, +) / CGFloat(range.count)
    }

    private func width(_ proposal: ProposedViewSize) -> CGFloat {
        guard let offered = proposal.width, offered.isFinite else { return side }
        return min(side, max(0, offered))
    }

    private func frames(_ width: CGFloat) -> [CGRect] {
        let gap = TGAlbumGrid.gap
        var frames: [CGRect] = []
        if count == 2, shape(0) < 0.8, shape(1) < 0.8 {
            // Two wide pictures: one above the other.
            var top: CGFloat = 0
            for index in 0..<2 {
                let height = width * min(0.8, max(0.4, shape(index)))
                frames.append(CGRect(x: 0, y: top, width: width, height: height))
                top += height + gap
            }
            return frames
        }
        if count == 3 || count == 4, let first, first > 1.1 {
            // A portrait first picture on the left, the others stacked on the right.
            let others = count - 1
            let left = (width - gap) * (count == 3 ? 0.6 : 0.62)
            let right = width - gap - left
            let height = min(left * 1.6, max(left * 1.05, left * first))
            let cell = (height - gap * CGFloat(others - 1)) / CGFloat(others)
            frames.append(CGRect(x: 0, y: 0, width: left, height: height))
            for index in 0..<others {
                frames.append(CGRect(x: left + gap, y: CGFloat(index) * (cell + gap), width: right, height: cell))
            }
            return frames
        }
        var top: CGFloat = 0
        for row in TGAlbumGrid.rows(count) {
            let tile = max(0, (width - gap * CGFloat(row.count - 1)) / CGFloat(row.count))
            let height: CGFloat
            if row.count == 1, let first {
                height = min(width * TGAlbumGrid.topHeight.upperBound, max(width * TGAlbumGrid.topHeight.lowerBound, width * first))
            } else {
                // A pair as tall as its pictures are on average, within a wide strip and a tall pair.
                height = row.count == 2 ? tile * min(1.35, max(0.6, average(row))) : tile
            }
            for column in 0..<row.count {
                frames.append(CGRect(x: CGFloat(column) * (tile + gap), y: top, width: tile, height: height))
            }
            top += height + gap
        }
        return frames
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = width(proposal)
        return CGSize(width: width, height: frames(width).last?.maxY ?? 0)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let frames = frames(bounds.width)
        for (index, view) in subviews.enumerated() where frames.indices.contains(index) {
            let frame = frames[index]
            view.place(at: CGPoint(x: bounds.minX + frame.minX, y: bounds.minY + frame.minY), proposal: ProposedViewSize(frame.size))
        }
    }
}

/// The round mark of something chosen while choosing messages (Telegram's check circle).
@available(iOS 17.0, *)
struct TGPickCircle: View {
    let chosen: Bool
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        ZStack {
            // 5.1: the colour of the row's own selection mark (it was the system's accent colour).
            Circle().fill(chosen ? (modern ? theme.controlStrong : theme.strong) : .black.opacity(0.25))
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

/// iPhone and iPad share the same keyboard dismissal control. In a short landscape chat the button
/// takes a slot at the end of the line, so the pinned bar and the keyboard cannot squeeze the field out.
/// 5.1: it has a band of its own over the bar while the keyboard is up: floating over the chat it covered the
/// «Bajar» button and the last message's time and ticks. The chat's messages and «Bajar» sit above the band.
/// 5.1: also the composer's held voice recording (TGVoiceHold): its strip over the bar's row and its lock.
@available(iOS 17.0, *)
struct TGKeyboardDismiss: ViewModifier {
    @ObservedObject var store: TGStore
    @Binding var focused: Bool
    let peer: Int64
    @Environment(\.tgComposerFocus) private var transfer
    @State private var key = UUID()
    @State private var overlap: CGFloat = 0
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.verticalSizeClass) private var height
    @Environment(\.layoutDirection) private var direction
    @Environment(\.scenePhase) private var scenePhase
    @State private var hold = TGVoiceHold()

    static let side: CGFloat = 30
    var inlineInset: CGFloat = 6

    private var showing: Bool { focused && !TGMac.running && !hold.active }
    private var inline: Bool { height == .compact }

    func body(content: Content) -> some View {
        content
            .environment(hold)
            .overlay { recording }
            // Only the band animates, so the keyboard moving the bar is not fought by an animation of the whole bar.
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.18)) {
                $0.padding(.top, showing && !inline ? Self.side + 8 : 0)
                    .padding(.trailing, showing && inline ? 44 : 0)
            }
            .overlay(alignment: inline ? .bottomTrailing : .topTrailing) {
                ZStack {
                    if showing {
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
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                        .padding(.trailing, inline ? 0 : (modern ? 7 : 0))
                        .padding(.bottom, inline ? inlineInset : 0)
                        .transition(.opacity)
                        .accessibilityLabel(store.t("Hide keyboard"))
                    }
                }
                .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.18), value: showing)
            }
            .onChange(of: scenePhase) { _, phase in if phase == .background { hold.cancel() } }
            .onChange(of: store.locked) { _, locked in if locked { hold.cancel() } }
            .padding(.bottom, focused ? overlap : 0)
            .background {
                if focused && !TGMac.running {
                    TGKeyboardBoundary(extra: $overlap).allowsHitTesting(false)
                }
            }
            .onChange(of: focused) { _, value in
                if value { transfer?.editing = (key, store.revision, peer) }
                else {
                    overlap = 0
                    if transfer?.editing?.0 == key { transfer?.editing = nil }
                }
            }
            .task {
                if transfer?.consume(store.revision, peer) == true, !store.locked {
                    await Task.yield()
                    if !Task.isCancelled { focused = true }
                }
            }
            .onDisappear {
                if transfer?.editing?.0 == key { transfer?.editing = nil }
                hold.cancel()
            }
    }

    /// The strip over the row, from the bar's start to the microphone, and the lock above the microphone.
    @ViewBuilder private var recording: some View {
        GeometryReader { proxy in
            let bar = proxy.frame(in: .global)
            let button = hold.button
            let rtl = direction == .rightToLeft
            let inset: CGFloat = modern ? 8 : theme.emLength(0.4)
            let gap: CGFloat = modern ? 6 : theme.emLength(0.3)
            // In the bar's own space, measured on the screen (the layout is fixed left to right below).
            let from = rtl ? button.maxX - bar.minX + gap : inset
            let to = rtl ? bar.width - inset : button.minX - bar.minX - gap
            ZStack(alignment: .topLeading) {
                if let recorder = hold.recorder, to - from > 80, button.height > 0 {
                    TGVoiceHoldStrip(store: store, hold: hold, recorder: recorder, modern: modern, rtl: rtl)
                        .frame(width: to - from, height: button.height)
                        .offset(x: from, y: button.minY - bar.minY)
                        .transition(.opacity)
                    if !hold.locked {
                        VStack(spacing: 4) {
                            Image(systemName: "lock.fill")
                            Image(systemName: "chevron.up").font(.caption2.bold())
                        }
                        .font(.system(size: 15, weight: .semibold))
                        .foregroundStyle(modern ? theme.controlStrong : theme.text)
                        .frame(width: 40, height: 64)
                        .background {
                            if modern {
                                Capsule().fill(.regularMaterial)
                            } else {
                                Rectangle().fill(theme.fill(theme.panel))
                                Rectangle().stroke(theme.line, lineWidth: 1)
                            }
                        }
                        .offset(x: button.midX - bar.minX - 20,
                                y: button.minY - bar.minY - 76 - min(hold.up, TGNoteSession.lockDistance) * 0.6)
                        .opacity(1 - min(0.5, hold.left / 120))
                        .transition(.opacity)
                        .accessibilityLabel(store.t("Lock recording"))
                    }
                }
            }
            .frame(width: proxy.size.width, height: proxy.size.height, alignment: .topLeading)
            .environment(\.layoutDirection, .leftToRight)
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.18), value: hold.active)
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.18), value: hold.locked)
        }
    }
}
