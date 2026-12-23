// Telegram News. Both designs share a feed, gesture handling, settings and account-scoped actions.
import SwiftUI

@available(iOS 17.0, *)
struct TGNewsScreen: View {
    @ObservedObject var store: TGStore
    let modern: Bool

    var body: some View {
        // Another account has other news: the model starts again.
        TGNewsFeed(store: store, modern: modern).id(store.account ?? "")
    }
}

@available(iOS 17.0, *)
private struct TGNewsFeed: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    @StateObject private var news: TGNews
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    /// 4.0.1: a bottom tab's root has no «<».
    @Environment(\.tgTabRoot) private var tabRoot
    @Environment(\.tgNavigate) private var navigate
    /// The posts' sponsor details opened («Información del patrocinador»).
    @State private var details = Set<String>()
    /// 4.0.2: the photo or video opened from a post.
    @State private var viewer: TGViewerRequest?

    init(store: TGStore, modern: Bool) {
        self.store = store
        self.modern = modern
        let feed = TGNews.feed(store)
        _news = StateObject(wrappedValue: feed)
        // 5.1: it started empty, so a screen made again (a tab switch) ran a search for "" before the real query was
        // put back, dropping the results of the search on screen. It starts from the feed's own query now.
        _search = State(initialValue: feed.query)
    }

    @State private var search = ""
    @FocusState private var focused: Bool
    @Environment(\.layoutDirection) private var direction
    @GestureState private var pinching = false
    @State private var lastPinch: ContinuousClock.Instant?
    @State private var reading = TGNewsReadingPosition()
    @State private var displayedCompact: Bool?

    // TGNews saves asynchronously. Bind the animation to the actual change, including a failed save's rollback.
    private var formatMotion: TGNewsFormatMotion? {
        guard !theme.reduceMotion else { return nil }
        return TGNewsFormatMotion(duration: theme.motion == "fast" ? 0.22 : theme.motion == "gentle" ? 0.48 : 0.32)
    }

    private func setExpanded(_ expanded: Bool, at y: CGFloat? = nil) {
        guard expanded != news.options.expanded, !news.saving else { return }
        reading.pinch = y
        news.setExpanded(expanded)
    }

    private var canOpen: Bool {
        !pinching && (lastPinch.map { $0.duration(to: .now) > .milliseconds(220) } ?? true)
    }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        // 5.0: opened while the core still loads (the kept chat list is already on screen), it starts once ready.
        .task(id: store.revision) {
            search = news.query
            guard store.stage == .ready, store.account != nil, !store.locked else { return }
            await news.start()
        }
        .task(id: search) {
            if !search.isEmpty {
                do { try await Task.sleep(for: .milliseconds(350)) } catch { return }
            }
            await news.search(search)
        }
        .onReceive(NotificationCenter.default.publisher(for: .tgNewsCommand)) { note in
            guard let command = note.object as? String else { return }
            Task {
                if command == "refresh" { await news.refresh() }
                else if command == "settings" { store.openNewsSettings() }
                else { await news.choose(command) }
            }
        }
        .tgSettingQuestion(store, modern: modern, question: $news.question)
        .sheet(isPresented: $news.showSettings, onDismiss: { Task { await news.appear() } }) {
            TGNewsSettingsScreen(store: store, news: news, modern: modern)
                .environment(\.tgTheme, theme)
        }
        .fullScreenCover(item: $viewer) { request in
            TGViewer(store: store, request: request, modern: modern) { tgPresentViewer($viewer, nil) }
                .environment(\.tgTheme, theme)
        }
    }

    private func open(_ post: TGNewsPost, channel: Bool = false) {
        guard canOpen else { return }
        let chat = news.chat(post)
        news.report(channel ? "open_channel" : "open_post", post)
        navigate(.chat(chat))
        if !channel { Task { await store.conversation.jumpWhenOpen(chat.id, post.id) } }
    }

    private func view(_ post: TGNewsPost) {
        guard canOpen, let request = news.viewer(post) else { return }
        news.report("open_media", post)
        tgPresentViewer($viewer, request)
    }

    private var compact: Bool { !news.options.expanded }

    private var controls: some View {
        Menu {
            Button(store.t("Reload feed"), systemImage: "arrow.clockwise") { Task { await news.refresh() } }
            Button(store.t("Mark all as read"), systemImage: "envelope.open") { news.readAll() }
            Divider()
            Picker(store.t("Noticias"), selection: Binding(get: { news.options.expanded }, set: { setExpanded($0) })) {
                Label(store.t("Compact"), systemImage: "arrow.down.backward.and.arrow.up.forward").tag(false)
                Label(store.t("Expanded"), systemImage: "arrow.up.forward.and.arrow.down.backward").tag(true)
            }
            .pickerStyle(.inline)
            .disabled(news.saving)
            Divider()
            Button(store.t("News settings"), systemImage: "gearshape") { store.openNewsSettings() }
        } label: {
            Group {
                if modern {
                    Image(systemName: compact ? "arrow.up.forward.and.arrow.down.backward" : "arrow.down.backward.and.arrow.up.forward")
                } else {
                    Text(compact ? "[↗]" : "[↙]").font(theme.ems(1))
                }
            }
            .frame(minWidth: 36, minHeight: 40)
            .contentShape(Rectangle())
        } primaryAction: {
            setExpanded(compact)
        }
        .accessibilityLabel(store.t(compact ? "Expanded" : "Compact"))
        .accessibilityIdentifier("news.layout")
    }

    private var tabs: some View {
        Picker(store.t("Noticias"), selection: Binding(get: { news.section }, set: { key in
            Task { await news.choose(key) }
        })) {
            ForEach(TGNews.sections, id: \.0) { key, label in Text(store.t(label)).tag(key) }
        }
        .pickerStyle(.segmented)
        .fixedSize(horizontal: false, vertical: true)
    }

    private var modernBody: some View {
        feed
            .background(theme.backdrop.ignoresSafeArea())
            .navigationTitle(store.t("Noticias"))
            .navigationBarTitleDisplayMode(.inline)
            .tgBarBackground(theme)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button(store.t("News settings"), systemImage: "gearshape") { store.openNewsSettings() }
                        .labelStyle(.iconOnly)
                        .accessibilityIdentifier("news.settings")
                }
                ToolbarItem(placement: .principal) { tabs.frame(maxWidth: 248) }
                ToolbarItem(placement: .topBarTrailing) { controls }
            }
    }

    private var classicBody: some View {
        ZStack {
            theme.backdrop.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                TGBar {
                    if !tabRoot { TGSymbolButton("<", label: store.t("Volver")) { dismiss() } }
                    TGSymbolButton("⚙", label: store.t("News settings")) { store.openNewsSettings() }
                    TGBarTitle(store.t("Noticias"))
                    controls
                }
                HStack(spacing: theme.emLength(0.2)) {
                    ForEach(TGNews.sections, id: \.0) { key, label in
                        let selected = news.section == key
                        Button { Task { await news.choose(key) } } label: {
                            Text(store.t(label)).font(theme.ems(1, bold: selected))
                                .foregroundStyle(selected ? theme.strong : theme.muted)
                                .padding(.horizontal, theme.emLength(0.6))
                                .padding(.vertical, theme.emLength(0.25))
                                .overlay(theme.buttonShape.stroke(selected ? theme.text : .clear, lineWidth: 1))
                                .frame(minHeight: 44)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(selected ? .isSelected : [])
                    }
                }
                .frame(maxWidth: .infinity)
                .tgSeparator(theme, style: "solid", color: theme.line)
                feed
            }
        }
        .toolbar(.hidden, for: .navigationBar)
    }

    private var searchBox: some View {
        let centered = modern && !focused && search.isEmpty
        let prompt = centered ? Text("\(Image(systemName: "magnifyingglass"))  \(store.t("Buscar"))") : Text(store.t("Buscar"))
        return HStack(spacing: 7) {
            if modern && !centered { Image(systemName: "magnifyingglass").foregroundStyle(theme.secondaryStyle) }
            TextField(store.t("Buscar"), text: $search, prompt: prompt.foregroundStyle(theme.muted))
                .font(modern ? theme.font(.body) : theme.ems(1))
                .foregroundStyle(theme.textStyle)
                .multilineTextAlignment(centered ? .center : .leading)
                .focused($focused)
                .submitLabel(.search)
                .autocorrectionDisabled()
                .textInputAutocapitalization(.never)
            if !search.isEmpty {
                Button { search = ""; focused = false } label: {
                    Image(systemName: "xmark.circle.fill").foregroundStyle(theme.muted).frame(minWidth: 32, minHeight: 40)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t("Cerrar"))
            }
        }
        .padding(.horizontal, 12)
        .frame(minHeight: 40)
        .background(theme.fill(theme.panel), in: modern ? AnyShape(Capsule()) : AnyShape(theme.buttonShape))
    }

    private var feed: some View {
        let page = news.page
        let anchor = page.interestAnchor
        return List {
            searchBox
                .listRowInsets(EdgeInsets(top: 5, leading: 14, bottom: 6, trailing: 14))
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
            ForEach(page.items) { item in
                if anchor == item.id { interests }
                switch item {
                case .post(let post): row(post)
                case .ad(let ad):
                    Group {
                        if modern { modernAd(ad).padding(.horizontal, 12).padding(.vertical, 6) }
                        else { classicAd(ad) }
                    }
                    .modifier(TGNewsAdWatch { news.adShown(ad) })
                    .listRowInsets(EdgeInsets())
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
                }
            }
            if page.interestsAt != nil && anchor == nil { interests }
            Group {
                if modern { modernFooter } else { classicFooter }
            }
            .listRowBackground(Color.clear)
            .listRowSeparator(.hidden)
        }
        .onChange(of: compact, initial: true) { previous, current in
            if previous != current { reading.remember(section: news.section, page: page) }
            withAnimation(previous == current ? nil : formatMotion?.animation) { displayedCompact = current }
        }
        .task(id: displayedCompact) { await reading.restore(news, motion: formatMotion) }
        .id(news.section)
        .scrollDismissesKeyboard(.immediately)
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .coordinateSpace(.named(TGNewsAdWatch.space))
        .refreshable { await news.refresh() }
        // Keep the row under both fingers until they lift. Otherwise the newly compacted
        // row can receive the second finger's release as a tap on its channel or video.
        .simultaneousGesture(MagnifyGesture(minimumScaleDelta: 0.04)
            .updating($pinching) { _, active, _ in active = true }
            .onEnded { value in
                lastPinch = .now
                if value.magnification > 1.15 { setExpanded(true, at: value.startLocation.y) }
                else if value.magnification < 0.86 { setExpanded(false, at: value.startLocation.y) }
            })
    }

    private var interests: some View {
        TGNewsInterests(news: news, modern: modern)
            .listRowBackground(Color.clear)
            .listRowSeparator(.hidden)
            .task { if news.options.interests.isEmpty { await news.settings(details: true) } }
    }

    @ViewBuilder private func row(_ post: TGNewsPost) -> some View {
        if news.pending?.key == post.key {
            TGNewsUndo(news: news, post: post, modern: modern)
                .listRowBackground(Color.clear)
                .listRowSeparator(.hidden)
        } else {
            TGNewsPostRow(news: news, post: post, modern: modern, compact: displayedCompact ?? compact,
                          open: { open(post) }, channel: { open(post, channel: true) }, view: { view(post) })
                .background(TGNewsPostMarker(reading: reading))
                .allowsHitTesting(!pinching)
                .listRowBackground(Color.clear)
                .listRowSeparator(.hidden)
                .listRowInsets(EdgeInsets())
                .swipeActions(edge: direction == .rightToLeft ? .trailing : .leading) {
                    Button { news.report("more", post) } label: {
                        Label(store.t("More like this"), systemImage: "hand.thumbsup.fill")
                    }
                    .tint(.green)
                }
                .swipeActions(edge: direction == .rightToLeft ? .leading : .trailing) {
                    Button { news.less(post) } label: {
                        Label(store.t("Less like this"), systemImage: "hand.thumbsdown.fill")
                    }
                    .tint(.red)
                }
                .contextMenu {
                    postMenu(post)
                } preview: {
                    TGNewsPeek(news: news, post: post, modern: modern)
                        .environment(\.tgTheme, theme)
                }
                .menuOrder(theme.presentation.menuCSV["menu_news"] == nil && theme.presentation.menuCSV["menu_top_news"] == nil ? .automatic : .fixed)
        }
    }

    @ViewBuilder private func postMenu(_ post: TGNewsPost) -> some View {
        var available: Set<String> {
            var ids: Set<String> = ["more", "less", "open"]
            if !post.protected { ids.insert("share") }
            if news.canShowOnTV(post) { ids.insert("tv") }
            return ids
        }
        let visible = theme.menuOrder(.news).visible.filter(available.contains)
        let top = theme.featuredActions(.news).shown(in: visible)
        if !top.isEmpty {
            ControlGroup {
                ForEach(top, id: \.self) { id in newsAction(id, post) }
            }
        }
        ForEach(visible.filter { !top.contains($0) }, id: \.self) { id in newsAction(id, post) }
    }

    @ViewBuilder private func newsAction(_ id: String, _ post: TGNewsPost) -> some View {
        switch id {
        case "more": Button(store.t("More like this"), systemImage: "hand.thumbsup") { news.report("more", post) }
        case "less": Button(store.t("Less like this"), systemImage: "hand.thumbsdown") { news.less(post) }
        case "share": Button(store.t("Share"), systemImage: "square.and.arrow.up") { news.share(post) }
        case "tv": Button(store.t("Mostrar en Apple TV"), systemImage: "appletv") { news.showOnTV(post) }
        case "open": Button(store.t("Abrir publicación"), systemImage: "arrow.up.forward.app") { open(post) }
        default: EmptyView()
        }
    }

    private func classicAd(_ ad: TGNewsAd) -> some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.35)) {
            Text(store.t(ad.recommended ? "Recomendado" : "Patrocinado")).font(theme.ems(0.8)).foregroundStyle(theme.muted)
            if !ad.title.isEmpty { Text(ad.title).font(theme.ems(1, bold: true)).foregroundStyle(theme.accentFill(theme.strong)) }
            if !ad.text.isEmpty {
                Text(ad.text).font(theme.ems(1)).foregroundStyle(theme.textStyle).fixedSize(horizontal: false, vertical: true)
            }
            if !ad.info.isEmpty {
                let shown = details.contains(ad.id)
                Button { toggle(ad) } label: {
                    Text((shown ? "v " : "> ") + store.t("Información del patrocinador")).font(theme.ems(0.9)).foregroundStyle(theme.muted)
                        .frame(minHeight: 36, alignment: .leading).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(shown ? .isSelected : [])
                if shown {
                    ForEach(ad.info, id: \.self) { line in
                        Text(line).font(theme.ems(0.9)).foregroundStyle(theme.textStyle).fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            if ad.url != nil { TGButton(news.buttonTitle(ad), primary: true) { news.openAd(ad) } }
        }
        .padding(.horizontal, theme.emLength(0.8))
        .padding(.vertical, theme.emLength(0.6))
        .frame(maxWidth: .infinity, alignment: .leading)
        .overlay(alignment: .leading) { Rectangle().fill(theme.line).frame(width: 2) }
        .tgSeparator(theme, style: "dashed", color: theme.line)
    }

    @ViewBuilder private var classicFooter: some View {
        let page = news.page
        VStack(spacing: theme.emLength(0.5)) {
            if !page.status.isEmpty { TGEmpty(text: page.status, busy: page.loading) }
            if let detail = page.detail, !detail.isEmpty {
                Text(detail).font(theme.ems(0.85)).foregroundStyle(theme.muted).multilineTextAlignment(.center)
            }
            if let action = page.action {
                TGButton(store.t(action)) { Task { await news.load(news.section) } }
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, theme.emLength(0.8))
        .padding(.horizontal, theme.emLength(0.8))
    }

    private func toggle(_ ad: TGNewsAd) {
        if details.contains(ad.id) { details.remove(ad.id) } else { details.insert(ad.id) }
    }

    private func modernAd(_ ad: TGNewsAd) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(store.t(ad.recommended ? "Recomendado" : "Patrocinado")).font(theme.font(.caption, bold: true))
                .foregroundStyle(theme.controlStrongStyle)
            if !ad.title.isEmpty { Text(ad.title).accessibilityAddTraits(.isHeader).font(theme.font(.headline)).foregroundStyle(theme.accentFill(theme.strong)) }
            if !ad.text.isEmpty {
                Text(ad.text).font(theme.font(.body)).foregroundStyle(theme.textStyle).fixedSize(horizontal: false, vertical: true)
            }
            if !ad.info.isEmpty {
                DisclosureGroup(isExpanded: Binding(get: { details.contains(ad.id) }, set: { _ in toggle(ad) })) {
                    VStack(alignment: .leading, spacing: 4) {
                        ForEach(ad.info, id: \.self) { line in
                            Text(line).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.top, 4)
                } label: {
                    Text(store.t("Información del patrocinador")).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                }
                .tint(theme.secondary)
            }
            if ad.url != nil {
                Button(news.buttonTitle(ad)) { news.openAd(ad) }.buttonStyle(TGModernPrimaryButtonStyle()).padding(.top, 2)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.panel, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
    }

    @ViewBuilder private var modernFooter: some View {
        let page = news.page
        VStack(spacing: 10) {
            if page.loading {
                HStack(spacing: 10) {
                    ProgressView().tint(theme.secondary)
                    Text(page.status).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
                }
            } else if !page.status.isEmpty {
                Text(page.status).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle).multilineTextAlignment(.center)
            }
            if let detail = page.detail, !detail.isEmpty {
                Text(detail).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).multilineTextAlignment(.center)
            }
            if let action = page.action {
                Button(store.t(action)) { Task { await news.load(news.section) } }.buttonStyle(.bordered).tint(theme.controlStrong)
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 12)
    }

}

/// Calls `shown` once the view is wholly inside the feed's scroll view (named `space`).
@available(iOS 17.0, *)
private struct TGNewsAdWatch: ViewModifier {
    nonisolated static let space = "tg-news-feed"
    let shown: () -> Void

    func body(content: Content) -> some View {
        content.onGeometryChange(for: Bool.self) { proxy in
            // Both in the view's own space: the feed's frame around it, and itself.
            let own = proxy.frame(in: .local)
            guard let feed = proxy.bounds(of: .named(Self.space)), own.height > 0, own.width > 0 else { return false }
            return feed.minY <= own.minY + 0.5 && feed.maxY >= own.maxY - 0.5
        } action: { whole in
            if whole { shown() }
        }
    }
}

@available(iOS 17.0, *)
private struct TGNewsFormatMotion {
    let duration: Double
    var animation: Animation { .timingCurve(0.2, 0.8, 0.2, 1, duration: duration) }

    @MainActor func move(_ changes: @escaping () -> Void) {
        if #available(iOS 18.0, *) {
            UIView.animate(animation, changes: changes)
        } else {
            let animator = UIViewPropertyAnimator(duration: duration, controlPoint1: CGPoint(x: 0.2, y: 0.8),
                                                 controlPoint2: CGPoint(x: 0.2, y: 1))
            animator.addAnimations(changes)
            animator.startAnimation()
        }
    }
}

/// A pinch selects the post between the fingers. The toolbar selects the first readable post, skipping a sliver
/// left by the preceding one. Positions are relative to the unobstructed part of the list.
private enum TGNewsAnchor {
    static func distance(_ row: CGRect, height: CGFloat, pinch: CGFloat?) -> CGFloat? {
        let visible = min(height, row.maxY) - max(0, row.minY)
        guard visible > 0 else { return nil }
        if let pinch { return max(0, row.minY - pinch, pinch - row.maxY) }
        return visible >= min(44, row.height / 2) ? max(0, row.minY) : height + max(0, row.minY)
    }

    static func offset(top: CGFloat, row: CGRect, viewport: CGFloat, content: CGFloat) -> CGFloat {
        // If a tall post shrinks past the top edge, bring its heading back into view.
        let target = top + row.height < min(44, row.height / 2) ? 0 : top
        return max(0, min(content - viewport, row.minY - target))
    }
}

/// List keeps swipe actions and cell reuse. Its scrollTo(anchor:) aligns a fraction of the *new* height,
/// which loses the reading position when a square thumbnail becomes a full post. Query the actual cells
/// only on a format change. There are no frame observers or state writes on ordinary scrolls.
@available(iOS 17.0, *)
@MainActor private final class TGNewsReadingPosition {
    let markers = NSHashTable<UIView>.weakObjects()
    var pinch: CGFloat?
    private weak var list: UICollectionView?
    private var anchor: (path: IndexPath, top: CGFloat, section: String, page: TGNewsPage)?

    func remember(section: String, page: TGNewsPage) {
        defer { pinch = nil }
        anchor = nil
        var nearest = CGFloat.infinity
        for marker in markers.allObjects where marker.window != nil {
            var parent = marker.superview
            var cell: UICollectionViewCell?
            while let view = parent, !(view is UICollectionView) {
                if let row = view as? UICollectionViewCell { cell = row }
                parent = view.superview
            }
            guard let scroll = parent as? UICollectionView, let cell, let path = scroll.indexPath(for: cell) else { continue }
            let inset = scroll.adjustedContentInset
            let row = cell.frame.offsetBy(dx: 0, dy: -scroll.contentOffset.y - inset.top)
            guard let distance = TGNewsAnchor.distance(row, height: scroll.bounds.height - inset.top - inset.bottom,
                                                       pinch: pinch.map { $0 - inset.top }), distance < nearest else { continue }
            nearest = distance
            list = scroll
            anchor = (path, row.minY, section, page)
        }
    }

    func restore(_ news: TGNews, motion: TGNewsFormatMotion?) async {
        guard let anchor else { return }
        self.anchor = nil
        await Task.yield()
        // A refresh, a new search or a tab change may have replaced the item at this index path.
        guard !Task.isCancelled, let list, list.window != nil, !list.isDragging, news.section == anchor.section else { return }
        let page = news.page
        guard page.items == anchor.page.items, page.interestsAt == anchor.page.interestsAt else { return }
        list.layoutIfNeeded()
        guard anchor.path.section < list.numberOfSections,
              anchor.path.item < list.numberOfItems(inSection: anchor.path.section),
              let row = list.layoutAttributesForItem(at: anchor.path)?.frame else { return }
        let inset = list.adjustedContentInset
        let y = TGNewsAnchor.offset(top: anchor.top, row: row,
                                    viewport: list.bounds.height - inset.top - inset.bottom,
                                    content: list.contentSize.height) - inset.top
        guard abs(y - list.contentOffset.y) > 0.5 else { return }
        let move = { list.contentOffset.y = y }
        if let motion { motion.move(move) } else { UIView.performWithoutAnimation(move) }
    }
}

@available(iOS 17.0, *)
private struct TGNewsPostMarker: UIViewRepresentable {
    let reading: TGNewsReadingPosition

    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.isUserInteractionEnabled = false
        reading.markers.add(view)
        return view
    }

    func updateUIView(_ uiView: UIView, context: Context) {}
}

// MARK: Posts

@available(iOS 17.0, *)
@MainActor
private func newsChannelStyle(_ news: TGNews, _ post: TGNewsPost, _ theme: TGTheme) -> AnyShapeStyle {
    guard theme.presentation.newsPeerColors else { return theme.accentFill(theme.strong) }
    let chat = news.chat(post)
    let palette = news.store.peerPalette
    let tint = palette.apply(chat.peerStyle).nameColor(dark: theme.dark)
        ?? palette.apply(post.peerStyle).nameColor(dark: theme.dark)
        ?? TGPeerStyle(color: chat.color ?? post.color ?? chat.paletteIndex).nameColor(dark: theme.dark)
    return tint.map(AnyShapeStyle.init) ?? theme.accentFill(theme.strong)
}

@available(iOS 17.0, *)
private struct TGNewsPostRow: View {
    let news: TGNews
    let post: TGNewsPost
    let modern: Bool
    let compact: Bool
    let open: () -> Void
    let channel: () -> Void
    let view: () -> Void
    @Environment(\.tgTheme) private var theme
    @State private var complete = false
    @State private var original = false

    private var name: String { post.channel.isEmpty ? news.t("Channel") : post.channel }
    private var text: String { original && !post.original.isEmpty ? post.original : post.text }
    private var thumbnail: Bool { news.showsThumbnail(post) }
    private var bodyFont: Font { modern ? theme.font(.body) : theme.ems(1) }
    private var caption: Font { modern ? theme.font(.caption) : theme.ems(0.82) }
    private var snippet: String {
        if !text.isEmpty { return text }
        if let key = post.mediaLabel { return news.t(key) }
        return post.linkTitle
    }

    // Keep the same buttons, text and cached picture in both layouts. Only their placement changes.
    private var column: CGFloat { compact ? 0 : 47 }

    var body: some View {
        let layout = compact ? AnyLayout(HStackLayout(spacing: 10)) : AnyLayout(VStackLayout(alignment: .leading, spacing: 7))
        layout {
            VStack(alignment: .leading, spacing: compact ? 3 : 7) {
                ZStack(alignment: .topLeading) {
                    Button(action: channel) { avatar }.accessibilityLabel(name)
                    VStack(alignment: .leading, spacing: compact ? 3 : 7) {
                        heading.padding(.leading, compact ? 22 : column)
                        if compact || !text.isEmpty {
                            VStack(alignment: .leading, spacing: 7) {
                                if post.protected { message }
                                else { message.textSelection(.enabled) }
                            }
                            .padding(.leading, column)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .compositingGroup()
                .allowsHitTesting(!compact)
                .accessibilityHidden(compact)
                .overlay {
                    if compact {
                        Button(action: open) { Color.clear.contentShape(Rectangle()) }
                            .accessibilityLabel(Text([name, TGChatTime.short(post.date), snippet].joined(separator: ", ")))
                    }
                }
                // The compact Open button covers only the excerpt, never the translation switch.
                if !post.original.isEmpty, post.original != post.text {
                    Button { original.toggle() } label: {
                        Text(news.t(original ? "Show translation" : "Show original"))
                            .font(caption).foregroundStyle(theme.controlStrongStyle)
                            .fixedSize(horizontal: false, vertical: true)
                            .multilineTextAlignment(.leading)
                            .frame(minHeight: 32, alignment: .leading)
                            .contentShape(Rectangle())
                    }
                    .padding(.leading, column)
                }
            }
            if thumbnail { picture.padding(.leading, column) }
            if !compact { actions.padding(.leading, column) }
        }
        .buttonStyle(.plain)
        .padding(.horizontal, modern ? 15 : theme.emLength(0.8))
        .padding(.vertical, modern ? 8 : theme.emLength(0.6))
        .frame(maxWidth: .infinity, alignment: .leading)
        // Interpolating individual glyphs across line breaks makes words cross one another.
        // Move the text block and reveal its lines within the changing row instead.
        .contentTransition(.identity)
        .clipped()
        .tgSeparator(theme, style: modern ? "solid" : "dashed", color: theme.line)
    }

    private var avatar: some View {
        var chat = news.chat(post)
        if chat.photo == nil { chat.photo = "" }
        // A single cache key also keeps the channel's photo in place while it grows.
        let side: CGFloat = compact ? 17 : 38
        return TGChatAvatar(store: news.store, chat: chat, size: 38)
            .scaleEffect(side / 38)
            .frame(width: side, height: side)
    }

    private var heading: some View {
        Button(action: channel) {
            HStack(spacing: compact ? 5 : 6) {
                Text(name).font(modern ? theme.font(.subheadline, bold: true) : theme.ems(compact ? 0.9 : 1, bold: true))
                    .foregroundStyle(newsChannelStyle(news, post, theme)).lineLimit(compact ? 1 : 2).multilineTextAlignment(.leading)
                if post.unread { Circle().fill(theme.controlStrong).frame(width: 6, height: 6) }
                if compact {
                    Text(TGChatTime.short(post.date))
                } else {
                    Spacer(minLength: 0)
                    if post.views > 0 {
                        Label(post.views.formatted(.number.notation(.compactName)), systemImage: "eye")
                    }
                    Text(TGChatTime.short(post.date))
                    Image(systemName: "chevron.forward")
                }
            }
            .font(caption).foregroundStyle(compact ? theme.muted : theme.secondary).lineLimit(1)
            .contentShape(Rectangle())
        }
    }

    private var actions: some View {
        VStack(alignment: .leading, spacing: 7) {
            if !thumbnail, let key = post.mediaLabel, post.url == nil {
                Label(news.t(key), systemImage: post.video ? "video" : post.photo ? "photo" : "doc")
                    .font(caption).foregroundStyle(theme.secondaryStyle)
            }
            if let url = post.url { link(url) }
            HStack(spacing: 12) {
                Button(action: open) { Label(news.t("Abrir publicación"), systemImage: "arrow.up.forward.app") }
                Spacer(minLength: 0)
                if news.canShowOnTV(post) {
                    Button { news.showOnTV(post) } label: { Label(news.t("Mostrar en Apple TV"), systemImage: "appletv") }
                        .labelStyle(.iconOnly)
                }
            }
            .font(modern ? theme.font(.footnote) : theme.ems(0.9))
            .foregroundStyle(theme.controlStrongStyle)
            .frame(minHeight: 32)
            .accessibilityValue(news.date(post))
        }
    }

    @ViewBuilder private var message: some View {
        if compact || complete || text.isEmpty {
            Text(compact ? snippet : text).font(bodyFont).foregroundStyle(theme.textStyle).lineLimit(compact ? 3 : nil)
                .fixedSize(horizontal: false, vertical: true)
                .tgTextAlignment(theme, .news)
        } else {
            TGNewsExcerpt(text: text, font: bodyFont, label: news.t("Show more")) { complete = true }
        }
    }

    private var picture: some View {
        Button(action: view) {
            TGNewsImage(news: news, post: post, compact: compact, modern: modern)
        }
        .accessibilityLabel(news.t(post.mediaLabel ?? "Foto"))
    }

    private func link(_ url: URL) -> some View {
        Button { news.openLink(url) } label: {
            VStack(alignment: .leading, spacing: 4) {
                Text(url.host ?? url.absoluteString).font(caption).foregroundStyle(theme.controlStrongStyle).lineLimit(1)
                if !post.linkTitle.isEmpty {
                    Text(post.linkTitle).font(bodyFont.bold()).foregroundStyle(theme.textStyle).lineLimit(2)
                }
                if !post.linkDescription.isEmpty {
                    Text(post.linkDescription).font(modern ? theme.font(.subheadline) : theme.ems(0.9))
                        .foregroundStyle(theme.secondaryStyle).lineLimit(4)
                }
            }
            .padding(10).frame(maxWidth: .infinity, alignment: .leading)
            .background(theme.controlStrong.opacity(0.10))
            .overlay(alignment: .leading) { Rectangle().fill(theme.controlStrong).frame(width: 3) }
            .clipShape(RoundedRectangle(cornerRadius: modern ? 9 : 0))
            .multilineTextAlignment(.leading)
        }
    }
}

/// A compact row opens the post directly. Only expanded posts need a truncation probe.
/// 5.1: whether the text is cut was measured after the row was drawn, so «Show more» came a layout pass late and
/// rows grew after appearing (when scrolling back too). The measurement is now part of the row's own layout
/// (TGNewsExcerptLayout): the row has its final height in the first pass.
@available(iOS 17.0, *)
private struct TGNewsExcerpt: View {
    let text: String
    let font: Font
    let label: String
    let expand: () -> Void
    @Environment(\.tgTheme) private var theme
    var body: some View {
        TGNewsExcerptLayout(spacing: 7) {
            Text(text).font(font).foregroundStyle(theme.textStyle)
                .lineLimit(10)
                .fixedSize(horizontal: false, vertical: true)
                .tgTextAlignment(theme, .news)
            // The zero-height slot must contain no button, including for VoiceOver.
            // A plain SwiftUI button can overflow a zero-height proposal despite clipping.
            ViewThatFits(in: .vertical) {
                Button(action: expand) {
                    Text(label).font(font).foregroundStyle(theme.controlStrongStyle)
                        .multilineTextAlignment(.leading)
                        .frame(minHeight: 32, alignment: .leading)
                        .contentShape(Rectangle())
                }
                .fixedSize(horizontal: false, vertical: true)
                Color.clear.frame(height: 0).allowsHitTesting(false).accessibilityHidden(true)
            }
            // 5.0.1: one line more than shown is enough to know whether it is cut; the whole post
            // (up to 4096 characters) was laid out a second time for every expanded row.
            Text(text).font(font).lineLimit(11).fixedSize(horizontal: false, vertical: true)
                .hidden().accessibilityHidden(true)
        }
    }
}

/// The text, «Show more» under it only when the text is cut (its probe, one line longer, is taller), and the
/// hidden probe: decided while laying out, so the row never changes height after it shows.
@available(iOS 17.0, *)
private struct TGNewsExcerptLayout: Layout {
    let spacing: CGFloat

    /// The text's size and, when it is cut, the button's height.
    private func measure(_ width: CGFloat?, _ subviews: Subviews) -> (text: CGSize, button: CGFloat?) {
        let proposal = ProposedViewSize(width: width, height: nil)
        let text = subviews[0].sizeThatFits(proposal)
        guard subviews.count > 2, subviews[2].sizeThatFits(proposal).height > text.height + 1 else {
            return (text, nil)
        }
        return (text, subviews[1].sizeThatFits(proposal).height)
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard subviews.count >= 2 else { return .zero }
        let width = proposal.width.flatMap { $0.isFinite ? max(0, $0) : nil }
        let size = measure(width, subviews)
        return CGSize(width: width ?? size.text.width, height: size.text.height + (size.button.map { spacing + $0 } ?? 0))
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard subviews.count >= 2 else { return }
        let size = measure(bounds.width, subviews)
        subviews[0].place(at: bounds.origin, proposal: ProposedViewSize(width: bounds.width, height: size.text.height))
        if let button = size.button {
            subviews[1].place(at: CGPoint(x: bounds.minX, y: bounds.minY + size.text.height + spacing),
                              proposal: ProposedViewSize(width: bounds.width, height: button))
        } else {
            // Select the empty alternative, without a hidden action.
            subviews[1].place(at: CGPoint(x: bounds.minX, y: bounds.maxY), proposal: ProposedViewSize(width: bounds.width, height: 0))
        }
        if subviews.count > 2 {
            subviews[2].place(at: bounds.origin, proposal: ProposedViewSize(width: bounds.width, height: nil))
        }
    }
}

/// 5.0: the posts' blurred previews, decoded once instead of on every redraw of their row.
@MainActor private enum TGNewsPreviews {
    private static let decoded: NSCache<NSData, UIImage> = {
        let cache = NSCache<NSData, UIImage>()
        cache.countLimit = 200
        cache.totalCostLimit = 8 * 1024 * 1024
        return cache
    }()

    static func image(_ post: TGNewsPost) -> UIImage? {
        guard let data = post.preview else { return nil }
        // Peer/message IDs survive a media edit. Never reuse the previous
        // image or its aspect ratio when the preview bytes have changed.
        let key = data as NSData
        if let image = decoded.object(forKey: key) { return image }
        guard let image = UIImage(data: data) else { return nil }
        let cost = image.cgImage.map { $0.height * $0.bytesPerRow } ?? data.count
        decoded.setObject(image, forKey: key, cost: cost + data.count)
        return image
    }
}

@available(iOS 17.0, *)
private struct TGNewsImage: View {
    let news: TGNews
    let post: TGNewsPost
    let compact: Bool
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    private var duration: String {
        let n = post.duration
        return n >= 3600 ? String(format: "%d:%02d:%02d", n / 3600, n / 60 % 60, n % 60)
            : String(format: "%d:%02d", n / 60, n % 60)
    }

    @ViewBuilder private func placeholder(_ preview: UIImage?) -> some View {
        if let preview {
            Image(uiImage: preview).resizable().scaledToFill().blur(radius: 6)
        } else {
            theme.panel.frame(idealWidth: 320, idealHeight: 180)
        }
    }

    var body: some View {
        let shape = modern ? AnyShape(RoundedRectangle(cornerRadius: 10, style: .continuous)) : AnyShape(theme.buttonShape)
        let preview = TGNewsPreviews.image(post)
        // 5.0.1: the app's picture cache instead of AsyncImage, which kept nothing: pictures blinked when scrolling
        // back and all came again after the local server moved (its port and token are not part of the key).
        Group {
            if let url = news.thumbnail(post) {
                TGCachedImage(url: url, side: compact ? 80 : 400,
                              fade: theme.reduceMotion ? nil : .easeOut(duration: 0.18)) { placeholder(preview) }
            } else {
                placeholder(preview)
            }
        }
        // Use the preview's ratio from the first frame. Scaling to fill in both formats keeps the same image alive
        // while its box grows.
        // 5.1: without a preview the box took the placeholder's 320×180 and then the picture's own ratio when it
        // came, so the row jumped. The core sends no size for the post's media, so a stable 16:9 box is kept (the
        // picture fills it) and the row has its final height from the first pass.
        .aspectRatio(compact ? 1 : preview.map { $0.size.width / max($0.size.height, 1) } ?? 16 / 9, contentMode: .fit)
        .frame(maxWidth: compact ? 80 : .infinity, maxHeight: compact ? 80 : 340)
        .frame(width: compact ? 80 : nil, height: compact ? 80 : nil)
        .background(theme.panel)
        .overlay(alignment: compact ? .bottomTrailing : .bottomLeading) {
            if post.video {
                HStack(spacing: 3) {
                    Image(systemName: "play.fill")
                    if post.duration > 0 { Text(duration) }
                }
                .font(.caption2.weight(.semibold)).foregroundStyle(.white)
                .monospacedDigit().lineLimit(1).minimumScaleFactor(0.7)
                .padding(.vertical, 3).padding(.horizontal, 6)
                .background(.black.opacity(0.60), in: Capsule()).padding(5)
            }
        }
        .clipShape(shape)
        .compositingGroup()
        .contentShape(shape)
    }
}

/// Only News data is read here. Opening a chat or jumping to a post would change its read state.
@available(iOS 17.0, *)
private struct TGNewsPeek: View {
    let news: TGNews
    let post: TGNewsPost
    let modern: Bool
    @State private var recent: [TGNewsPost] = []
    @Environment(\.tgTheme) private var theme

    private var rows: [TGNewsPost] {
        let source = recent.isEmpty ? news.page.items.compactMap { item -> TGNewsPost? in
            guard case .post(let row) = item, row.peer == post.peer else { return nil }
            return row
        }.sorted { $0.id < $1.id } : recent
        return Array(source.filter { $0.id != post.id }.suffix(2) + [post]).sorted { $0.id < $1.id }
    }

    var body: some View {
        VStack(spacing: 10) {
            HStack(spacing: 8) {
                TGChatAvatar(store: news.store, chat: news.chat(post), size: 33)
                Text(post.channel).lineLimit(1).font(modern ? theme.font(.headline) : theme.ems(1, bold: true))
                    .foregroundStyle(newsChannelStyle(news, post, theme))
            }
            ForEach(rows, id: \.key) { row in
                VStack(alignment: .leading, spacing: 6) {
                    if row.key == post.key, news.showsThumbnail(row) {
                        TGNewsImage(news: news, post: row, compact: true, modern: modern)
                    }
                    Text(row.text.isEmpty ? news.t(row.mediaLabel ?? "Channel") : row.text)
                        .lineLimit(row.key == post.key ? 6 : 2)
                        .font(modern ? theme.font(.subheadline) : theme.ems(0.9))
                        .foregroundStyle(theme.textStyle)
                    Text(TGChatTime.clock(row.date)).font(.caption2).foregroundStyle(theme.muted)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                }
                .padding(10).frame(maxWidth: .infinity, alignment: .leading)
                .background(theme.panel, in: RoundedRectangle(cornerRadius: modern ? 13 : 0))
            }
        }
        .padding(12)
        .frame(width: 318)
        .background(theme.backgroundStyle)
        .task(id: post.key) { recent = await news.preview(post) }
    }
}

@available(iOS 17.0, *)
private struct TGNewsUndo: View {
    let news: TGNews
    let post: TGNewsPost
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            HStack {
                Label(news.t("Post hidden. Anything else?"), systemImage: "eye.slash")
                    .foregroundStyle(theme.textStyle)
                Spacer(minLength: 5)
                Button(news.t("Undo")) { news.undo() }.foregroundStyle(theme.controlStrongStyle)
            }
            Button { news.commitHide(channel: true) } label: {
                HStack {
                    TGChatAvatar(store: news.store, chat: news.chat(post), size: 22)
                    Text(news.t("Don't show posts from {channel}").replacingOccurrences(of: "{channel}", with: post.channel))
                }
            }
            Button { news.commitHide() } label: {
                Label(news.t("Don't show posts like this"), systemImage: "hand.thumbsdown")
            }
        }
        .buttonStyle(.borderless)
        .font(modern ? theme.font(.subheadline) : theme.ems(0.9))
        .foregroundStyle(theme.controlStrongStyle)
        .multilineTextAlignment(.leading)
        .padding(14).frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.panel, in: RoundedRectangle(cornerRadius: modern ? 18 : 0))
    }
}

// MARK: News settings

@available(iOS 17.0, *)
private struct TGNewsInterests: View {
    @ObservedObject var news: TGNews
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(spacing: 10) {
            Text(news.t("What interests you?"))
                .font(modern ? theme.font(.headline) : theme.ems(1, bold: true))
                .foregroundStyle(theme.textStyle)
                .accessibilityAddTraits(.isHeader)
            if news.options.interests.isEmpty {
                if let problem = news.problem {
                    Text(problem).foregroundStyle(theme.danger)
                    Button(news.t("Reintentar")) { Task { await news.settings(details: true) } }
                } else {
                    Text(news.t("Sin resultados.")).foregroundStyle(theme.muted)
                }
            } else {
                TGFlow(spacing: 8) {
                    ForEach(news.options.interests) { item in chip(item) }
                }
            }
        }
        .padding(.vertical, 8)
        .frame(maxWidth: .infinity)
    }

    private func chip(_ item: TGNewsChoice) -> some View {
        let on = news.options.selected.contains(item.id)
        return Button {
            news.toggleChoice("selected", item.id)
        } label: {
            HStack(spacing: 4) {
                if !item.emojiID.isEmpty {
                    TGStickerImage(store: news.store, id: item.emojiID, emoji: item.emoji, side: 22)
                } else if !item.emoji.isEmpty {
                    Text(item.emoji)
                }
                Text(item.title).font(modern ? theme.font(.subheadline) : theme.ems(0.9))
                    .foregroundStyle(on ? theme.background : theme.controlStrong)
            }
            .padding(.horizontal, 12).padding(.vertical, 7)
            .background(on ? theme.controlStrong : theme.controlStrong.opacity(0.13),
                        in: modern ? AnyShape(Capsule()) : AnyShape(theme.buttonShape))
        }
        .buttonStyle(.plain)
        .disabled(news.saving)
        .accessibilityAddTraits(on ? .isSelected : [])
    }
}

@available(iOS 17.0, *)
struct TGNewsSettingsScreen: View {
    @ObservedObject var store: TGStore
    @ObservedObject var news: TGNews
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @State private var page: Page = .root
    @State private var search = ""
    @State private var initial = true

    private enum Page: String {
        case root = "News settings"
        case interests = "Interests"
        case language = "Translation"
        case skip = "Do not translate posts in"
        case folders = "Channels from folders"
        case hidden = "Hidden channels"
    }

    private var preferences: TGNewsOptions { news.options }
    private var languages: [(code: String, name: String)] { store.conversation.translationLanguages }
    private var detailFont: Font { modern ? theme.font(.subheadline) : theme.ems(0.88) }
    private var labelFont: Font { modern ? theme.font(.body) : theme.ems(1) }

    var body: some View {
        Group {
            if modern {
                NavigationStack {
                    list
                        .navigationTitle(store.t(page.rawValue))
                        .navigationBarTitleDisplayMode(.inline)
                        .toolbar {
                            ToolbarItem(placement: .cancellationAction) {
                                Button(store.t(page == .root ? "Cerrar" : "Volver")) { back() }
                            }
                        }
                }
            } else {
                VStack(spacing: 0) {
                    TGBar {
                        TGSymbolButton("<", label: store.t("Volver")) { back() }
                        TGBarTitle(store.t(page.rawValue))
                    }
                    list
                }
                .background(theme.backdrop.ignoresSafeArea())
            }
        }
        .task {
            await news.settings(details: true)
            initial = false
        }
        .task(id: page == .hidden ? search : nil) {
            guard page == .hidden else { return }
            if !search.isEmpty {
                do { try await Task.sleep(for: .milliseconds(350)) } catch { return }
            }
            await news.loadHidden(query: search)
        }
        .onChange(of: store.revision) { dismiss() }
    }

    private func back() {
        if page == .root { dismiss() }
        else { page = .root; search = "" }
    }

    private var list: some View {
        List {
            if let error = news.problem, page != .interests {
                Text(error).font(detailFont).foregroundStyle(theme.danger)
                Button(store.t("Reintentar")) {
                    Task {
                        if page == .hidden { await news.loadHidden(query: search) }
                        else { await news.settings(details: true) }
                    }
                }
            }
            if initial { ProgressView(store.t("Cargando...")) }
            switch page {
            case .root: main
            case .interests:
                TGNewsInterests(news: news, modern: modern).listRowBackground(theme.panel)
            case .language, .skip: languageChoices
            case .folders: folderChoices
            case .hidden: hiddenChannels
            }
        }
        .id(page)
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .scrollDismissesKeyboard(.immediately)
        .background(theme.backdrop.ignoresSafeArea())
        // 5.1: the whole list was disabled while saving: everything dimmed on each change and the search field lost
        // the keyboard. Only the controls that change something wait now (`busy`).
        .tint(theme.controlStrong)
    }

    /// A change is being saved, or the settings have not come yet.
    private var busy: Bool { news.saving || initial }

    @ViewBuilder private var main: some View {
        Section(store.t("Para ti")) {
            route(.interests, value: summary(preferences.interests, ids: preferences.selected))
            TGComposeToggle(label: store.t("Translate posts"), isOn: Binding(
                get: { !preferences.language.isEmpty },
                set: { enabled in
                    if !enabled { update("translate_to", .string("")) }
                    else if let language = store.conversation.preferredTranslation {
                        update("translate_to", .string(language))
                    } else {
                        // Only commit once a language is picked. Back keeps the feed off.
                        search = ""
                        page = .language
                    }
                }
            ), modern: modern)
            .disabled(busy)
            if !preferences.language.isEmpty {
                route(.language, value: languages.first { $0.code == preferences.language }?.name ?? preferences.language)
                route(.skip, value: languages.filter { preferences.skipped.contains($0.code) }
                    .map(\.name).joined(separator: ", "))
            }
            route(.hidden)
        }
        .listRowBackground(theme.panel)
        Section(store.t("Añadidos")) {
            TGComposeToggle(label: store.t("Include archived channels"), isOn: Binding(
                get: { preferences.includeArchived },
                set: { update("include_archived", .bool($0)) }
            ), modern: modern)
            .disabled(busy)
            route(.folders, value: preferences.folderIDs.isEmpty ? store.t("All folders") :
                    summary(preferences.folders, ids: preferences.folderIDs))
        }
        .listRowBackground(theme.panel)
    }

    private func summary(_ choices: [TGNewsChoice], ids: Set<Int64>) -> String {
        choices.filter { ids.contains($0.id) }.map(\.title).joined(separator: ", ")
    }

    private func route(_ target: Page, value: String = "") -> some View {
        Button {
            search = ""
            page = target
        } label: {
            HStack(spacing: 10) {
                Text(store.t(target.rawValue)).font(labelFont).foregroundStyle(theme.textStyle).layoutPriority(1)
                Spacer(minLength: 0)
                if !value.isEmpty {
                    Text(value).lineLimit(2).font(detailFont).foregroundStyle(theme.muted)
                        .multilineTextAlignment(.trailing)
                }
                if modern { Image(systemName: "chevron.forward").font(.caption).foregroundStyle(theme.muted) }
                else { Text(">").font(labelFont).foregroundStyle(theme.accentFill(theme.strong)) }
            }
            .multilineTextAlignment(.leading)
            .frame(minHeight: 34)
            .contentShape(Rectangle())
        }
        .disabled(initial)
    }

    private func update(_ key: String, _ value: JSONValue) {
        Task { await news.update(.object([key: value])) }
    }

    private func check(_ label: String, on: Bool, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack {
                Text(label).font(labelFont).foregroundStyle(theme.textStyle)
                Spacer()
                if on {
                    if modern { Image(systemName: "checkmark") }
                    else { Text("[x]").font(labelFont) }
                }
            }
            .frame(minHeight: 34)
            .contentShape(Rectangle())
        }
        .accessibilityAddTraits(on ? .isSelected : [])
        .disabled(busy)
        .listRowBackground(theme.panel)
    }

    private var searchBox: some View {
        HStack(spacing: 8) {
            TextField(store.t("Buscar"), text: $search)
                .textInputAutocapitalization(.never).autocorrectionDisabled()
                .font(labelFont).foregroundStyle(theme.textStyle)
            // 5.1: a search of the hidden channels shows its progress here, over the rows it will replace.
            if page == .hidden, news.loadingHidden, !news.pagingHidden { ProgressView() }
        }
        .listRowBackground(theme.panel)
    }

    @ViewBuilder private var languageChoices: some View {
        searchBox
        ForEach(languages.filter { search.isEmpty || $0.name.localizedCaseInsensitiveContains(search) ||
            $0.code.localizedCaseInsensitiveContains(search) }, id: \.code) { language in
            let code = language.code
            let selected = page == .language ? preferences.language == code : preferences.skipped.contains(code)
            check(language.name, on: selected) {
                if page == .language {
                    update("translate_to", .string(code))
                    back()
                } else {
                    var set = preferences.skipped
                    if !set.insert(code).inserted { set.remove(code) }
                    update("skip_languages", .array(set.sorted().map(JSONValue.string)))
                }
            }
        }
    }

    @ViewBuilder private var folderChoices: some View {
        check(store.t("All folders"), on: preferences.folderIDs.isEmpty) { update("folder_ids", .array([])) }
        ForEach(preferences.folders) { item in
            check(item.title, on: preferences.folderIDs.contains(item.id)) { news.toggleChoice("folder_ids", item.id) }
        }
    }

    @ViewBuilder private var hiddenChannels: some View {
        searchBox
        ForEach(news.hidden) { item in
            HStack {
                TGChatAvatar(store: store, chat: TGChat(id: item.id, name: item.title), size: 36)
                Text(item.title).font(labelFont).foregroundStyle(theme.textStyle)
                Spacer()
                Button(store.t("Show channel")) { Task { await news.unhide(item) } }
                    .buttonStyle(.borderless).font(detailFont)
                    .disabled(busy)
            }
            .listRowBackground(theme.panel)
        }
        if news.loadingHidden {
            if news.pagingHidden { ProgressView() }
        } else if !news.nextHidden.isEmpty {
            Button(store.t("Cargar más")) { Task { await news.loadHidden(query: search, more: true) } }
        } else if news.hidden.isEmpty && news.problem == nil {
            Text(store.t(search.isEmpty ? "No hidden channels" : "Sin resultados.")).foregroundStyle(theme.secondaryStyle)
        }
    }
}
