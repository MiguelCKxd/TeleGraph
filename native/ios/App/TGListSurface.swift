// 5.2: isolate scrolling updates to the list's top edge. In particular, dragging past the last
// pinned chat must not rebuild the chat list or the animated emoji next to each name.
import SwiftUI

@available(iOS 17.0, *)
@MainActor
final class TGPinCoverage: ObservableObject {
    let start = TGPinStart()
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

/// UIKit can keep an inactive tab and all its coordinates. Geometry alone
/// won't fire again when returning to the same position in that tab.
@MainActor
private final class TGPinSample {
    let id = UUID()
    var last: CGFloat?
}

@available(iOS 17.0, *)
struct TGPinMarker: View {
    nonisolated static let space = "tgListSurface"
    let edge: TGPinCoverage
    @State private var sample = TGPinSample()

    var body: some View {
        Color.clear
            .onGeometryChange(for: CGFloat.self) { proxy in
                // The normal case (some pinned row below the top) needs no callbacks while scrolling.
                min(260, proxy.frame(in: .named(Self.space)).maxY.rounded())
            } action: { sample.last = $0; edge.row(sample.id, bottom: $0) }
            .onAppear { edge.row(sample.id, bottom: sample.last) }
            .onDisappear { edge.row(sample.id, bottom: nil) }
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

@available(iOS 17.0, *)
extension TGTheme {
    var chatHeaderShade: LinearGradient {
        LinearGradient(colors: [bar.opacity(0.94), bar.opacity(0.72), bar.opacity(0)],
                       startPoint: .top, endPoint: .bottom)
    }
}

/// A mask on a SwiftUI group flattens the material before the moving rows
/// are available to the blur. Apply a native mask to the effect itself.
/// The effect is always opaque. Only its mask is graduated.
@available(iOS 17.0, *)
private struct TGHeaderBlur: UIViewRepresentable {
    final class Mask: UIView {
        override class var layerClass: AnyClass { CAGradientLayer.self }
    }

    final class Backdrop: UIView {
        let surface = UIVisualEffectView(effect: UIBlurEffect(style: .systemThinMaterial))
        let ramp = Mask()

        override init(frame: CGRect) {
            super.init(frame: frame)
            isUserInteractionEnabled = false
            isAccessibilityElement = false
            if let layer = ramp.layer as? CAGradientLayer {
                layer.colors = [1.0, 1, 0.94, 0.56, 0].map { UIColor.black.withAlphaComponent($0).cgColor }
                layer.locations = [0, 0.5, 0.74, 0.88, 1]
            }
            addSubview(surface)
        }
        required init?(coder: NSCoder) { nil }

        override func layoutSubviews() {
            super.layoutSubviews()
            guard surface.frame != bounds else { return }
            surface.frame = bounds
            ramp.frame = surface.bounds
            surface.mask = ramp
        }
    }

    func makeUIView(context: Context) -> Backdrop { Backdrop() }
    func updateUIView(_ uiView: Backdrop, context: Context) {}
}

@available(iOS 17.0, *)
private struct TGHeaderFade<Tint: View>: View {
    let blur: Bool
    @ViewBuilder let tint: () -> Tint
    @Environment(\.accessibilityReduceTransparency) private var reduced

    var body: some View {
        ZStack {
            if blur && !reduced { TGHeaderBlur() }
            tint().mask(LinearGradient(stops: [
                .init(color: .black, location: 0),
                .init(color: .black.opacity(0.98), location: 0.32),
                .init(color: .black.opacity(0.83), location: 0.58),
                .init(color: .black.opacity(0.34), location: 0.8),
                .init(color: .black.opacity(0.08), location: 0.92),
                .init(color: .clear, location: 1)
            ], startPoint: .top, endPoint: .bottom))
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

/// Draw behind the navigation buttons, above the wallpaper. No new insets or hit targets.
@available(iOS 17.0, *)
struct TGChatTopFade: View {
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceTransparency) private var reduced

    var body: some View {
        GeometryReader { proxy in
            let bar = TGListBarBounds(proxy)
            TGHeaderFade(blur: theme.presentation.telegramBlur) {
                theme.bar.opacity(reduced ? 1 : theme.presentation.telegramBlur ? 0.64 : 0.92)
            }
            .frame(height: bar.height + 16)
            .offset(y: -bar.offset)
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

@available(iOS 17.0, *)
struct TGListFade: View {
    @ObservedObject var edge: TGPinCoverage
    let pins: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceTransparency) private var reduced

    var body: some View {
        TGHeaderFade(blur: theme.presentation.telegramBlur) {
            if theme.presentation.topGradient || reduced {
                TGListSurface(edge: edge, base: theme.background, pins: pins)
                    .opacity(reduced ? 1 : theme.presentation.telegramBlur ? 0.72 : 0.92)
            } else if pins {
                theme.pinnedFill.opacity(0.7 * edge.fraction)
            }
        }
    }
}

/// The list can start below the navigation bar or extend behind it. The
/// backing colour and the translucent edge must cover the same coordinates.
@available(iOS 17.0, *)
private struct TGListBarBounds {
    let offset: CGFloat
    let height: CGFloat

    init(_ proxy: GeometryProxy) {
        offset = max(0, proxy.frame(in: .global).minY)
        height = max(offset, proxy.safeAreaInsets.top)
    }
}

/// Keep the resting search row and the area behind the toolbar on the same
/// background. Rows still scroll above this layer, under the existing fade.
@available(iOS 17.0, *)
struct TGListBarUnderlay: View {
    @ObservedObject var edge: TGPinCoverage
    @Environment(\.tgTheme) private var theme

    var body: some View {
        GeometryReader { proxy in
            let bar = TGListBarBounds(proxy)
            theme.pinnedFill
                .opacity(edge.fraction)
                .frame(height: bar.height)
                .offset(y: -bar.offset)
        }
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
            let bar = TGListBarBounds(proxy)
            let fade = theme.presentation.topGradient || theme.presentation.telegramBlur || theme.glassBars
            ZStack(alignment: .top) {
                if fade {
                    // Mask the tint together with the blur. A second solid pin layer
                    // here used to cut off the rows exactly at the navigation bar.
                    TGListFade(edge: edge, pins: pins).frame(height: bar.height + 16)
                } else {
                    TGListSurface(edge: edge, base: theme.glassBars ? .clear : theme.bar, pins: pins)
                        .frame(height: bar.height)
                }
            }
            .offset(y: -bar.offset)
            .onChange(of: CGPoint(x: bar.offset, y: bar.height), initial: true) { _, layout in
                edge.header(layout.y, offset: layout.x)
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

/// Avoid stacking UIKit’s dark scroll-edge wash under the custom material.
/// Keep the same view identity while scrolling and when toggling preferences.
@available(iOS 17.0, *)
extension View {
    @ViewBuilder func tgCustomEdge(_ active: Bool) -> some View {
        if #available(iOS 26.0, *) { scrollEdgeEffectHidden(active, for: .top) }
        else { self }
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
            .tgCustomEdge(theme.presentation.topGradient || theme.presentation.telegramBlur)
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

/// Only the layer behind the list follows the first row. Extending *under* the
/// scroll view keeps the refresh control on top and the pinned colour continuous
/// during a pull, including the moving search row and the transparent folder pill.
@available(iOS 17.0, *)
@MainActor
final class TGPinStart: ObservableObject {
    @Published private(set) var height: CGFloat = 0
    private var current: UUID?

    func mark(_ id: UUID, _ top: CGFloat?) {
        guard top != nil || current == id else { return }
        current = top == nil ? nil : id
        if height != (top ?? 0) { height = top ?? 0 }
    }
}

@available(iOS 17.0, *)
struct TGPinStartMarker: View {
    let edge: TGPinStart
    @State private var sample = TGPinSample()

    var body: some View {
        Color.clear
            .onGeometryChange(for: CGFloat.self) { proxy in
                max(0, proxy.frame(in: .named(TGPinMarker.space)).minY.rounded(.up))
            } action: { sample.last = $0; edge.mark(sample.id, $0) }
            .onAppear { if let last = sample.last { edge.mark(sample.id, last) } }
            .onDisappear { edge.mark(sample.id, nil) }
            .allowsHitTesting(false)
            .accessibilityHidden(true)
    }
}

@available(iOS 17.0, *)
struct TGPinUnderlay: View {
    @ObservedObject var edge: TGPinStart
    @Environment(\.tgTheme) private var theme

    var body: some View {
        theme.pinnedFill.frame(height: edge.height)
            .allowsHitTesting(false)
            .accessibilityHidden(true)
    }
}

/// The resting search bar is part of the list. Only an active query is docked
/// above the results, so scrolling a long list cannot dismiss the text editor.
@available(iOS 17.0, *)
struct TGListSearchRow: View {
    let prompt: String
    let query: String
    let open: () -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        Button(action: open) {
            HStack(spacing: 6) {
                Image(systemName: "magnifyingglass")
                Text(query.isEmpty ? prompt : query).lineLimit(1)
            }
            .font(theme.font(.body))
            .foregroundStyle(query.isEmpty ? Color(uiColor: .secondaryLabel) : theme.text)
            .frame(maxWidth: .infinity, minHeight: 44)
            .background(Color(uiColor: .tertiarySystemFill), in: Capsule())
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .padding(.horizontal, 16)
        .padding(.vertical, 4)
        .listRowInsets(EdgeInsets())
        .listRowSeparator(.hidden)
        .listRowBackground(Color.clear)
        .accessibilityLabel(prompt)
        .accessibilityValue(query)
    }
}

@available(iOS 17.0, *)
struct TGListSearchField: UIViewRepresentable {
    let prompt: String
    @Binding var query: String
    let submit: () -> Void
    let cancel: () -> Void

    final class Coordinator: NSObject, UISearchBarDelegate {
        var owner: TGListSearchField
        init(_ owner: TGListSearchField) { self.owner = owner }
        func searchBar(_ searchBar: UISearchBar, textDidChange text: String) { owner.query = text }
        func searchBarCancelButtonClicked(_ searchBar: UISearchBar) { owner.cancel() }
        func searchBarSearchButtonClicked(_ searchBar: UISearchBar) {
            owner.submit()
            searchBar.resignFirstResponder()
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    func makeUIView(context: Context) -> UISearchBar {
        let bar = UISearchBar()
        bar.searchBarStyle = .minimal
        bar.showsCancelButton = true
        bar.delegate = context.coordinator
        bar.autocapitalizationType = .none
        bar.autocorrectionType = .no
        DispatchQueue.main.async { [weak bar] in
            guard let bar, bar.window != nil else { return }
            bar.becomeFirstResponder()
        }
        return bar
    }

    func updateUIView(_ bar: UISearchBar, context: Context) {
        context.coordinator.owner = self
        bar.placeholder = prompt
        if bar.text != query, bar.searchTextField.markedTextRange == nil { bar.text = query }
    }
}
