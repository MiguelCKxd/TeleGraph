// 4.0 phase 3r: «Noticias» drawn in both designs (news.js view): «Añadidos» and «Para ti» as tabs, the posts
// one under another with their channel, date, text and picture, and «Cargar más» at the end. TeleGraph's bar,
// framed tabs and dashed rows in «Clásico»; the system's bar, a segmented control and cards in «Moderno», which
// also refreshes with a pull. The model is TGNews.swift; as native/android/App/TGNewsViews.kt.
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
        _news = StateObject(wrappedValue: TGNews.feed(store))
    }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .task { await news.appear() }
        // 4.0.2: what the held «News» tab asks for.
        .onReceive(NotificationCenter.default.publisher(for: .tgNewsCommand)) { note in
            guard let command = note.object as? String else { return }
            Task { if command == "refresh" { await news.refresh() } else { await news.choose(command) } }
        }
        .tgSettingQuestion(store, modern: modern, question: $news.question)
        .fullScreenCover(item: $viewer) { request in
            TGViewer(store: store, request: request, modern: modern) { tgPresentViewer($viewer, nil) }
                .environment(\.tgTheme, theme)
        }
    }

    private func open(_ post: TGNewsPost) {
        let chat = news.chat(post)
        navigate(.chat(chat))
        Task { await store.conversation.jumpWhenOpen(chat.id, post.id) }
    }

    /// A sponsored post wholly inside the feed's frame counts as seen (news.js inspectAds).
    private func watch(_ ad: TGNewsAd) -> some ViewModifier {
        TGNewsAdWatch { news.adShown(ad) }
    }

    // MARK: «Clásico»

    private var classicBody: some View {
        ZStack {
            theme.background.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                TGBar {
                    if !tabRoot { TGSymbolButton("<", label: store.t("Volver")) { dismiss() } }
                    TGBarTitle(store.t("Noticias"))
                    TGSymbolButton("↻", label: store.t("Actualizar")) { Task { await news.refresh() } }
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
                    Spacer(minLength: 0)
                }
                .padding(.horizontal, theme.emLength(0.5))
                .tgSeparator(theme, style: "solid", color: theme.line)
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 0) {
                        ForEach(news.page.items) { item in
                            switch item {
                            case .post(let post): classicPost(post)
                            case .ad(let ad): classicAd(ad).modifier(watch(ad))
                            }
                        }
                        classicFooter
                    }
                    .padding(.bottom, theme.emLength(2))
                }
                .coordinateSpace(.named(TGNewsAdWatch.space))
                .id(news.section)
            }
        }
        .toolbar(.hidden, for: .navigationBar)
    }

    private func classicPost(_ post: TGNewsPost) -> some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.35)) {
            HStack(alignment: .firstTextBaseline, spacing: theme.emLength(0.5)) {
                Text(post.channel.isEmpty ? store.t("Channel") : post.channel).font(theme.ems(1, bold: true))
                    .foregroundStyle(theme.strong).lineLimit(1)
                Spacer(minLength: 0)
                Text(news.date(post)).font(theme.ems(0.8)).foregroundStyle(theme.muted).lineLimit(1)
            }
            if !post.text.isEmpty {
                Text(post.text).font(theme.ems(1)).foregroundStyle(theme.text).fixedSize(horizontal: false, vertical: true)
                    .textSelection(.enabled)
            }
            media(post)
            TGFlow(spacing: theme.emLength(0.4)) {
                TGButton(store.t("Abrir publicación")) { open(post) }
                if news.canShowOnTV(post) { TGButton(store.t("Mostrar en Apple TV")) { news.showOnTV(post) } }
            }
        }
        .padding(.horizontal, theme.emLength(0.8))
        .padding(.vertical, theme.emLength(0.6))
        .frame(maxWidth: .infinity, alignment: .leading)
        .tgSeparator(theme, style: "dashed", color: theme.line)
    }

    private func classicAd(_ ad: TGNewsAd) -> some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.35)) {
            Text(store.t(ad.recommended ? "Recomendado" : "Patrocinado")).font(theme.ems(0.8)).foregroundStyle(theme.muted)
            if !ad.title.isEmpty { Text(ad.title).font(theme.ems(1, bold: true)).foregroundStyle(theme.strong) }
            if !ad.text.isEmpty {
                Text(ad.text).font(theme.ems(1)).foregroundStyle(theme.text).fixedSize(horizontal: false, vertical: true)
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
                        Text(line).font(theme.ems(0.9)).foregroundStyle(theme.text).fixedSize(horizontal: false, vertical: true)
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

    /// The picture (or what is attached, in words) of a post.
    @ViewBuilder private func media(_ post: TGNewsPost) -> some View {
        if let url = news.thumbnail(post) {
            let shape = modern ? AnyShape(RoundedRectangle(cornerRadius: 10, style: .continuous)) : AnyShape(theme.buttonShape)
            AsyncImage(url: url) { phase in
                switch phase {
                case .success(let image): image.resizable().scaledToFit()
                case .failure: label(post)
                default:
                    // 4.1: Telegram's blurred preview while the picture loads, instead of an empty box.
                    if let data = post.preview, let preview = UIImage(data: data) {
                        Image(uiImage: preview).resizable().scaledToFit().blur(radius: 6)
                    } else {
                        (modern ? theme.panel : theme.line.opacity(0.4)).frame(height: 180)
                    }
                }
            }
            .frame(maxWidth: .infinity, maxHeight: 320, alignment: .leading)
            .clipShape(shape)
            .overlay {
                if post.video {
                    Image(systemName: "play.fill").font(.title2).foregroundStyle(.white)
                        .frame(width: 48, height: 48).background(.black.opacity(0.45), in: Circle())
                }
            }
            .accessibilityLabel(store.t(post.mediaLabel ?? "Foto"))
            // 4.0.2: a tap opens it in the viewer, as in the chat.
            .contentShape(shape)
            .onTapGesture { if let request = news.viewer(post) { tgPresentViewer($viewer, request) } }
            .accessibilityAddTraits(.isButton)
        } else if post.mediaLabel != nil {
            label(post)
        }
    }

    @ViewBuilder private func label(_ post: TGNewsPost) -> some View {
        if let text = post.mediaLabel {
            if modern {
                Label(store.t(text), systemImage: post.photo ? "photo" : post.video ? "video" : post.media.hasPrefix("audio/") ? "waveform" : "doc")
                    .font(theme.font(.subheadline)).foregroundStyle(theme.secondary)
            } else {
                Text("[" + store.t(text) + "]").font(theme.ems(0.9)).foregroundStyle(theme.muted)
            }
        }
    }

    // MARK: «Moderno»

    private var modernBody: some View {
        ScrollView {
            LazyVStack(spacing: 14) {
                Picker(store.t("Noticias"), selection: Binding(get: { news.section }, set: { key in Task { await news.choose(key) } })) {
                    ForEach(TGNews.sections, id: \.0) { key, label in Text(store.t(label)).tag(key) }
                }
                .pickerStyle(.segmented)
                .padding(.bottom, 2)
                ForEach(news.page.items) { item in
                    switch item {
                    case .post(let post): modernPost(post)
                    case .ad(let ad): modernAd(ad).modifier(watch(ad))
                    }
                }
                modernFooter
            }
            .padding(.horizontal, 16)
            .padding(.top, 8)
            .padding(.bottom, 32)
        }
        .coordinateSpace(.named(TGNewsAdWatch.space))
        .refreshable { await news.refresh() }
        .background(theme.background.ignoresSafeArea())
        .navigationTitle(store.t("Noticias"))
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button { Task { await news.refresh() } } label: {
                    Image(systemName: "arrow.clockwise").accessibilityLabel(store.t("Actualizar"))
                }
                .disabled(news.page.loading)
            }
        }
    }

    private func modernPost(_ post: TGNewsPost) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 10) {
                TGChatAvatar(store: store, chat: avatar(post), size: 36)
                VStack(alignment: .leading, spacing: 1) {
                    Text(post.channel.isEmpty ? store.t("Channel") : post.channel).font(theme.font(.subheadline, bold: true))
                        .foregroundStyle(theme.strong).lineLimit(1)
                    Text(news.date(post)).font(theme.font(.caption)).foregroundStyle(theme.secondary).lineLimit(1)
                }
                Spacer(minLength: 0)
            }
            if !post.text.isEmpty {
                Text(post.text).font(theme.font(.body)).foregroundStyle(theme.text).fixedSize(horizontal: false, vertical: true)
                    .textSelection(.enabled)
            }
            media(post)
            HStack(spacing: 10) {
                Button { open(post) } label: { Label(store.t("Abrir publicación"), systemImage: "arrow.up.forward.app") }
                    .buttonStyle(.bordered).tint(theme.controlStrong)
                if news.canShowOnTV(post) {
                    Button { news.showOnTV(post) } label: { Label(store.t("Mostrar en Apple TV"), systemImage: "appletv") }
                        .buttonStyle(.bordered).tint(theme.controlStrong).labelStyle(.iconOnly)
                }
                Spacer(minLength: 0)
            }
            .font(theme.font(.subheadline))
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.panel, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
    }

    private func modernAd(_ ad: TGNewsAd) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(store.t(ad.recommended ? "Recomendado" : "Patrocinado")).font(theme.font(.caption, bold: true))
                .foregroundStyle(theme.controlStrong)
            if !ad.title.isEmpty { Text(ad.title).accessibilityAddTraits(.isHeader).font(theme.font(.headline)).foregroundStyle(theme.strong) }
            if !ad.text.isEmpty {
                Text(ad.text).font(theme.font(.body)).foregroundStyle(theme.text).fixedSize(horizontal: false, vertical: true)
            }
            if !ad.info.isEmpty {
                DisclosureGroup(isExpanded: Binding(get: { details.contains(ad.id) }, set: { _ in toggle(ad) })) {
                    VStack(alignment: .leading, spacing: 4) {
                        ForEach(ad.info, id: \.self) { line in
                            Text(line).font(theme.font(.footnote)).foregroundStyle(theme.secondary).fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.top, 4)
                } label: {
                    Text(store.t("Información del patrocinador")).font(theme.font(.footnote)).foregroundStyle(theme.secondary)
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
                    Text(page.status).font(theme.font(.body)).foregroundStyle(theme.secondary)
                }
            } else if !page.status.isEmpty {
                Text(page.status).font(theme.font(.body)).foregroundStyle(theme.secondary).multilineTextAlignment(.center)
            }
            if let detail = page.detail, !detail.isEmpty {
                Text(detail).font(theme.font(.footnote)).foregroundStyle(theme.secondary).multilineTextAlignment(.center)
            }
            if let action = page.action {
                Button(store.t(action)) { Task { await news.load(news.section) } }.buttonStyle(.bordered).tint(theme.controlStrong)
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 12)
    }

    /// A post's channel photo: the list's when it knows the channel, else whatever /avatar has.
    private func avatar(_ post: TGNewsPost) -> TGChat {
        var chat = news.chat(post)
        if chat.photo == nil { chat.photo = "" }
        return chat
    }
}

/// Calls `shown` once the view is wholly inside the feed's scroll view (named `space`).
@available(iOS 17.0, *)
private struct TGNewsAdWatch: ViewModifier {
    static let space = "tg-news-feed"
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
