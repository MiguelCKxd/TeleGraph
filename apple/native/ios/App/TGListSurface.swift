// 5.2: isolate scrolling updates to the list's top edge. In particular, dragging past the last
// pinned chat must not rebuild the chat list or the animated emoji next to each name.
import SwiftUI

@available(iOS 17.0, *)
@MainActor
final class TGPinCoverage: ObservableObject {
    let start = TGPinStart()
    let search = TGSearchPlacement()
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
        if pins && edge.fraction > 0 {
            // A second material here would tint only the classic title bar.
            header.translucent = false
            header.presentation.panelColor = theme.pinnedFill
        }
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

/// Telegram-iOS 4334a025, ChatListNavigationBar and EdgeEffect. Use the same
/// measured opacity profile for both layers, ending the blur before the tint.
@available(iOS 17.0, *)
private enum TGTopEdge {
    static let curve: [(CGFloat, CGFloat)] = [
        (0, 1), (0.108, 0.9815), (0.1533, 0.963), (0.2091, 0.9352),
        (0.2822, 0.8704), (0.3763, 0.7361), (0.5122, 0.4583),
        (0.6272, 0.2361), (0.6969, 0.1389), (0.7282, 0.1065),
        (0.7909, 0.0556), (1, 0)
    ]

    static func profile(height: CGFloat, length: CGFloat) -> [(CGFloat, CGFloat)] {
        guard length > 0 else { return [(0, 1), (1, 1)] }
        let fraction = min(1, length / max(1, height))
        return curve.map { (1 - (1 - $0.0) * fraction, $0.1) }
    }

    static func tintMask(height: CGFloat, length: CGFloat) -> LinearGradient {
        let stops = profile(height: height, length: length).map {
            Gradient.Stop(color: .black.opacity(Double($0.1)), location: $0.0)
        }
        return LinearGradient(stops: stops, startPoint: .top, endPoint: .bottom)
    }

    static func blurHeight(_ height: CGFloat, length: CGFloat) -> CGFloat {
        length == 0 ? height : min(height, max(length, height - 14))
    }
}

/// A live backdrop, never a screenshot of a conversation. Core Animation's
/// variable blur is non-public. If unavailable, keep UIKit's public material.
@available(iOS 17.0, *)
private struct TGHeaderBlur: UIViewRepresentable {
    let length: CGFloat
    let radius: CGFloat

    final class Backdrop: UIView {
        private var backdrop: CALayer?
        private var filter: NSObject?
        private let source = UIImageView()
        private var fallback: UIVisualEffectView?
        private var previousSize = CGSize.zero
        private var length: CGFloat = -1
        private var radius: CGFloat = -1

        override init(frame: CGRect) {
            super.init(frame: frame)
            isUserInteractionEnabled = false
            isAccessibilityElement = false
            let factory = NSSelectorFromString("filterWithName:")
            guard let backdropClass = NSClassFromString("CABackdropLayer") as? CALayer.Type,
                  let filters = NSClassFromString("CAFilter") as? NSObject.Type,
                  filters.responds(to: factory),
                  let effect = filters.perform(factory, with: "variableBlur")?.takeUnretainedValue() as? NSObject
            else { useMaterial(); return }
            let surface = backdropClass.init()
            if surface.responds(to: NSSelectorFromString("setScale:")) {
                surface.setValue(0.5, forKey: "scale")
            }
            effect.setValue(true, forKey: "inputNormalizeEdges")
            if #available(iOS 26.0, *) {
                source.layer.name = "mask_source"
                effect.setValue("mask_source", forKey: "inputSourceSublayerName")
                surface.addSublayer(source.layer)
            }
            backdrop = surface
            filter = effect
            layer.addSublayer(surface)
        }
        required init?(coder: NSCoder) { nil }

        private func useMaterial() {
            source.layer.removeFromSuperlayer()
            backdrop?.removeFromSuperlayer()
            backdrop = nil
            filter = nil
            let material = UIVisualEffectView(effect: UIBlurEffect(style: .systemThinMaterial))
            fallback = material
            addSubview(material)
        }

        func configure(length: CGFloat, radius: CGFloat) {
            guard self.length != length || self.radius != radius else { return }
            self.length = length
            self.radius = radius
            previousSize = .zero
            setNeedsLayout()
        }

        override func layoutSubviews() {
            super.layoutSubviews()
            guard bounds.height > 0, bounds.width > 0, bounds.size != previousSize, length >= 0 else { return }
            previousSize = bounds.size
            CATransaction.begin()
            CATransaction.setDisableActions(true)
            defer { CATransaction.commit() }
            // Only a one-point strip is needed. A resize (including rotation)
            // replaces the mask. Pin colours and ordinary scrolling never do.
            let profile = TGTopEdge.profile(height: bounds.height, length: length)
            let colors = profile.map { UIColor.black.withAlphaComponent($0.1).cgColor }
            let format = UIGraphicsImageRendererFormat()
            format.scale = 1
            let size = CGSize(width: 1, height: ceil(bounds.height))
            let mask = UIGraphicsImageRenderer(size: size, format: format).image { renderer in
                guard let gradient = CGGradient(colorsSpace: CGColorSpaceCreateDeviceRGB(),
                        colors: colors as CFArray, locations: profile.map { $0.0 }) else { return }
                renderer.cgContext.drawLinearGradient(gradient, start: .zero,
                    end: CGPoint(x: 0, y: size.height), options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
            }
            if let backdrop, let filter {
                backdrop.frame = bounds
                filter.setValue(radius, forKey: "inputRadius")
                if #available(iOS 26.0, *) {
                    source.image = mask
                    source.frame = bounds
                } else {
                    filter.setValue(mask.cgImage, forKey: "inputMaskImage")
                }
                backdrop.filters = [filter]
            } else if let fallback {
                fallback.frame = bounds
                fallback.mask = nil
                let ramp = UIImageView(image: mask)
                ramp.frame = fallback.bounds
                fallback.mask = ramp
            }
        }
    }

    func makeUIView(context: Context) -> Backdrop { Backdrop() }
    func updateUIView(_ uiView: Backdrop, context: Context) {
        uiView.configure(length: length, radius: radius)
    }
}

/// The conversation preference is independent of every list preference.
@available(iOS 17.0, *)
struct TGChatTopFade: View {
    let art: TGChatHeaderArt.Sample?
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceTransparency) private var reduced

    var body: some View {
        GeometryReader { proxy in
            let bar = TGListBarBounds(proxy)
            // ChatControllerNode and WallpaperEdgeEffectNodeImpl use a
            // different falloff from the list, tied to the wallpaper itself.
            let height = max(100, bar.height + 34)
            let y = bar.height + 34 - height - bar.offset
            let alpha: Double = art == nil ? 0.85 : art?.pattern == true ? 0.75 : 0.7
            ZStack(alignment: .top) {
                theme.background
                    .overlay(alignment: .topLeading) {
                        if let art {
                            let rect = proxy[art.bounds]
                            TGHeaderArtLayer(sample: art, size: rect.size)
                                .offset(x: rect.minX, y: rect.minY - y)
                        }
                    }
                    .clipped()
                    .compositingGroup()
                    .opacity(reduced ? 1 : alpha)
                    .mask(TGTopEdge.tintMask(height: height, length: 80))
                if !reduced {
                    TGHeaderBlur(length: 80, radius: 1)
                        .frame(height: max(80, height - 24))
                }
            }
            .frame(height: height)
            .offset(y: y)
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

@available(iOS 17.0, *)
struct TGListFade: View {
    let edge: TGPinCoverage
    let pins: Bool
    var continuous = false
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceTransparency) private var reduced

    var body: some View {
        GeometryReader { proxy in
            let height = proxy.size.height
            let length = continuous ? 0 : min(54, max(0, height))
            let blur = theme.presentation.telegramBlur && !reduced
            ZStack(alignment: .top) {
                if blur {
                    TGHeaderBlur(length: max(0, length - 4), radius: 1)
                        .frame(height: TGTopEdge.blurHeight(height, length: length))
                }
                TGListSurface(edge: edge, base: theme.background, pins: pins)
                    .compositingGroup()
                    .opacity(reduced ? 1 : 0.85)
                    .mask(TGTopEdge.tintMask(height: height, length: length))
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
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
        // The global origin and the safe area can describe the same 116 pt
        // on iPhone. Adding them would cover search and the folder tabs.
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
    let edge: TGPinCoverage
    let pins: Bool
    let folders: Bool
    let search: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        GeometryReader { proxy in
            let bar = TGListBarBounds(proxy)
            let expanded = bar.height + (folders ? 48 : 0) + (search ? 52 : 0)
            let origin = max(0, bar.offset - proxy.safeAreaInsets.top)
            ZStack(alignment: .top) {
                if theme.presentation.telegramBlur {
                    // Mask the tint together with the blur. A second solid pin layer
                    // here used to cut off the rows exactly at the navigation bar.
                    TGListFade(edge: edge, pins: pins, continuous: folders)
                        .frame(height: bar.height + (folders ? 0 : search ? 8 : 14))
                } else {
                    TGListSurface(edge: edge, base: theme.glassBars ? .clear : theme.bar, pins: pins)
                        .frame(height: bar.height)
                }
            }
            .offset(y: -bar.offset)
            .onChange(of: bar.height, initial: true) { _, top in edge.search.update(top) }
            .onChange(of: CGPoint(x: origin, y: expanded), initial: true) { _, layout in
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
        if pins || theme.presentation.telegramBlur { return .hidden }
        if #available(iOS 26.0, *), theme.glassBars { return .hidden }
        return .automatic
    }

    func body(content: Content) -> some View {
        content
            .toolbarBackground(theme.glassBars ? AnyShapeStyle(.ultraThinMaterial) : theme.fill(theme.bar), for: .navigationBar)
            .toolbarBackground(visibility, for: .navigationBar)
            .tgCustomEdge(pins || theme.presentation.telegramBlur)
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

@available(iOS 17.0, *)
@MainActor
final class TGSearchPlacement: ObservableObject {
    @Published private(set) var top: CGFloat = 0
    func update(_ y: CGFloat) {
        if top != y { top = y }
    }
}

/// The resting search bar is part of the list. Only an active query is docked
/// above the results, so scrolling a long list cannot dismiss the text editor.
@available(iOS 17.0, *)
struct TGListSearchRow: View {
    @ObservedObject var placement: TGSearchPlacement
    let prompt: String
    let query: String
    let open: () -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let top = placement.top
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
        .visualEffect { view, geometry in
            let visible = (geometry.frame(in: .global).maxY - top) / max(1, geometry.size.height)
            return view.opacity(Double(min(1, max(0, visible))))
        }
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
