// 5.2: isolate scrolling updates to the list's top edge. In particular, dragging past the last
// pinned chat must not rebuild the chat list or the animated emoji next to each name.
import SwiftUI

@available(iOS 17.0, *)
@MainActor
final class TGPinCoverage: ObservableObject {
    @Published private(set) var fraction: CGFloat = 0
    private var bottoms: [UUID: CGFloat] = [:]
    private var topInset: CGFloat = 0
    private var offset: CGFloat = 0

    func header(_ height: CGFloat, offset: CGFloat) {
        guard height != topInset || self.offset != offset else { return }
        self.offset = offset
        topInset = height
        update()
    }

    func row(_ id: UUID, bottom: CGFloat?) {
        bottoms[id] = bottom
        update()
    }

    private func update() {
        // Telegram-iOS ChatListNode.currentPinnedScrollFraction: blend according to the last
        // visible pinned row's bottom edge as it passes behind the navigation bar.
        let next: CGFloat
        if let end = bottoms.values.max() {
            next = topInset > 0 ? min(1, max(0, (end + offset) / topInset)) : (end > 0 ? 1 : 0)
        } else {
            next = 0
        }
        if fraction != next { fraction = next }
    }
}

@available(iOS 17.0, *)
struct TGPinMarker: View {
    nonisolated static let space = "tgListSurface"
    let edge: TGPinCoverage
    @State private var key = UUID()

    var body: some View {
        Color.clear
            .onGeometryChange(for: CGFloat.self) { proxy in
                // The normal case (some pinned row below the top) needs no callbacks while scrolling.
                min(260, proxy.frame(in: .named(Self.space)).maxY.rounded())
            } action: { edge.row(key, bottom: $0) }
            .onDisappear { edge.row(key, bottom: nil) }
            .allowsHitTesting(false)
            .accessibilityHidden(true)
    }
}

@available(iOS 17.0, *)
struct TGListSurface: View {
    @ObservedObject var edge: TGPinCoverage
    let base: Color
    let pins: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        base.overlay { if pins { theme.pinnedFill.opacity(edge.fraction) } }
            .allowsHitTesting(false)
    }
}

@available(iOS 17.0, *)
struct TGClassicListBar<Content: View>: View {
    @ObservedObject var edge: TGPinCoverage
    let pins: Bool
    @ViewBuilder let content: () -> Content
    @Environment(\.tgTheme) private var theme

    var body: some View {
        var header = theme
        if pins && edge.fraction > 0 { header.presentation.panelColor = theme.pinnedFill }
        return content().environment(\.tgTheme, header)
    }
}

/// A gradual, non-interactive edge for the rows that move under the top of the list.
@available(iOS 17.0, *)
struct TGListFade: View {
    @ObservedObject var edge: TGPinCoverage
    let pins: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceTransparency) private var reduced

    var body: some View {
        ZStack {
            if theme.presentation.telegramBlur && !reduced {
                Rectangle().fill(.ultraThinMaterial)
            }
            if theme.presentation.topGradient || reduced {
                TGListSurface(edge: edge, base: theme.background, pins: pins)
                    .opacity(reduced ? 1 : 0.9)
            } else if pins {
                theme.pinnedFill.opacity(0.7 * edge.fraction)
            }
        }
        .mask(LinearGradient(stops: [.init(color: .black, location: 0),
                                     .init(color: .black.opacity(0.82), location: 0.46),
                                     .init(color: .clear, location: 1)], startPoint: .top, endPoint: .bottom))
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

@available(iOS 17.0, *)
struct TGListTopSurface: View {
    @ObservedObject var edge: TGPinCoverage
    let pins: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        GeometryReader { proxy in
            // List extends behind the bar from iOS 26. Earlier layouts put its origin below the bar.
            let offset = max(0, proxy.frame(in: .global).minY)
            let height = max(offset, proxy.safeAreaInsets.top)
            let fade = theme.presentation.topGradient || theme.presentation.telegramBlur
            ZStack(alignment: .top) {
                if fade {
                    if pins {
                        theme.pinnedFill.opacity(edge.fraction).frame(height: height)
                    }
                    TGListFade(edge: edge, pins: pins).frame(height: height + 8)
                } else {
                    TGListSurface(edge: edge, base: theme.glassBars ? .clear : theme.bar, pins: pins)
                        .frame(height: height)
                }
            }
            .offset(y: -offset)
            .onChange(of: CGPoint(x: offset, y: height), initial: true) { _, layout in
                edge.header(layout.y, offset: layout.x)
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

@available(iOS 17.0, *)
struct TGListNavigationSurface: ViewModifier {
    let theme: TGTheme
    let pins: Bool

    // Keep the List in the same branch when a preference changes. Replacing the list also
    // discards its scroll position, the active search field and the row that owns a menu.
    private var visibility: Visibility {
        if pins || theme.presentation.topGradient || theme.presentation.telegramBlur { return .hidden }
        if #available(iOS 26.0, *), theme.glassBars { return .hidden }
        return .automatic
    }

    func body(content: Content) -> some View {
        content
            .toolbarBackground(theme.glassBars ? AnyShapeStyle(.ultraThinMaterial) : theme.fill(theme.bar), for: .navigationBar)
            .toolbarBackground(visibility, for: .navigationBar)
    }
}

@available(iOS 17.0, *)
struct TGFolderPill: ViewModifier {
    let enabled: Bool

    func body(content: Content) -> some View {
        if #available(iOS 26.0, *), enabled {
            content.clipShape(Capsule())
                .glassEffect(.regular.interactive(), in: Capsule())
                .padding(.horizontal, 16)
                .padding(.vertical, 4)
        } else {
            content
        }
    }
}
