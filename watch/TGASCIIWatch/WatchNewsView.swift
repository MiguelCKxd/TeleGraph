import SwiftUI

private struct NewsPost: Decodable, Hashable {
    let peer: Int64
    let id: Int
    let channel, text, media: String
    var key: String { "\(peer)/\(id)" }
}

private struct NewsSponsor: Decodable {
    let id, title, text, button: String
    let info, additional_info: String?
    let recommended: Bool?
}

private struct NewsAdFrame: PreferenceKey {
    static let defaultValue = CGRect.zero
    static func reduce(value: inout CGRect, nextValue: () -> CGRect) { value = nextValue() }
}

private struct NewsLoad: Hashable {
    let revision: Int
    let active: Bool
}

private struct NewsPage: Decodable {
    let account, status: String
    let rows: [NewsPost]
    let more: Bool
    let ad: NewsSponsor?
}

private struct NewsSource: Decodable {
    let status: String
    let text, media: String?
    let image: Data?
    var picture: UIImage?
    private enum CodingKeys: String, CodingKey { case status, text, media, image }
}

struct WatchNewsView: View {
    let openChat: (ChatItem) -> Void
    @EnvironmentObject private var engine: Engine
    @EnvironmentObject private var phone: Phone
    @Environment(\.openURL) private var openURL
    @Environment(\.scenePhase) private var phase
    @State private var section = "added"
    @State private var step = 0
    @State private var visit = UUID().uuidString
    @State private var revision = 0
    @State private var page: NewsPage?
    @State private var selected: NewsPost?
    @State private var source: NewsSource?
    @State private var loading = true
    @State private var problem: String?
    /// 5.1: the ad already counted as seen in this visit. The frame changes on every scroll step, and each one sent
    /// the view to the phone or the core again.
    @State private var viewedAd: String?
    @State private var left = false
    @State private var settings = false
    @State private var expanded = false
    @State private var initialSettingsFor: String?
    private struct Display: Decodable {
        let account: String
        let section: String?
        let expanded: Bool?
    }

    var body: some View {
        List {
            if selected == nil && page?.ad == nil {
                Button { settings = true } label: {
                    Label(L("Ajustes de Noticias", "News settings"), systemImage: "gearshape")
                }
            }
            if loading {
                ProgressView()
            } else if let problem {
                Text(problem)
                Button(L("Reintentar", "Retry")) { refresh() }
            } else if let selected, let source {
                Text(selected.channel).font(.headline)
                if source.status == "ok" {
                    if let decoded = source.picture {
                        Image(uiImage: decoded).resizable().scaledToFit().accessibilityLabel(L("Miniatura", "Thumbnail"))
                    }
                    Text([source.text, source.media].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: "\n"))
                    Button(L("Abrir canal", "Open channel")) {
                        openChat(ChatItem(id: selected.peer, name: selected.channel, unread: 0, preview: "",
                                          kind: "channel", account: page?.account))
                    }
                } else {
                    Text(L("Publicación no disponible.", "Post unavailable."))
                }
                Button(L("Volver a Noticias", "Back to News")) { self.selected = nil; self.source = nil }
            } else if let page {
                // Starts News again from the newest posts (a new visit, as on opening it).
                Button {
                    reset()
                } label: {
                    Label(L("Actualizar", "Refresh"), systemImage: "arrow.clockwise")
                }
                if let ad = page.ad {
                    VStack(alignment: .leading) {
                        Text(ad.recommended == true ? L("Recomendado", "Recommended") : L("Patrocinado", "Sponsored")).font(.caption2)
                        Text(ad.title).font(.headline)
                    }
                    .background {
                        GeometryReader { geometry in
                            Color.clear.preference(key: NewsAdFrame.self, value: geometry.frame(in: .global))
                        }
                    }
                    .onPreferenceChange(NewsAdFrame.self) { frame in
                        let visible = frame.intersection(WKInterfaceDevice.current().screenBounds)
                        if viewedAd != ad.id, !visible.isNull && frame.height > 0 && visible.height >= frame.height / 2 {
                            viewedAd = ad.id
                            Task { await sponsor(ad, clicked: false) }
                        }
                    }
                    Text(ad.text)
                    if let info = ad.info, !info.isEmpty { Text(info) }
                    if let info = ad.additional_info, !info.isEmpty { Text(info) }
                    Button(ad.button.isEmpty ? L("Abrir", "Open") : ad.button) {
                        Task { await sponsor(ad, clicked: true) }
                    }
                } else {
                    Picker(L("Sección", "Section"), selection: $section) {
                        Text(L("Añadidos", "Added")).tag("added")
                        Text(L("Para ti", "For You")).tag("for_you")
                    }
                    if page.status == "premium_required" {
                        Text(L("Noticias requiere Telegram Premium.", "News requires Telegram Premium."))
                    } else if page.status != "ok" {
                        Text(L("Noticias no está disponible en esta cuenta.", "News is unavailable for this account."))
                    } else if page.rows.isEmpty {
                        Text(L("Sin publicaciones nuevas.", "No new posts."))
                    }
                    ForEach(page.rows, id: \.key) { post in
                        Button {
                            selected = post
                            refresh()
                        } label: {
                            VStack(alignment: .leading) {
                                Text(post.channel).font(.headline).lineLimit(1)
                                Text(post.text.isEmpty ? post.media : post.text).font(.caption).lineLimit(expanded ? nil : 2)
                            }
                        }
                    }
                }
                if page.more {
                    Button(L("Más", "More")) { step += 1; refresh() }
                }
            }
        }
        .privacySensitive()
        .id(step)
        .navigationTitle(L("Noticias", "News"))
        .sheet(isPresented: $settings) {
            WatchNewsOptions(account: page?.account) { newSection, newExpanded in
                expanded = newExpanded
                if section == newSection { reset() } else { section = newSection }
            }
        }
        .onChange(of: engine.accountChanges) { _, _ in settings = false; reset() }
        .task(id: page?.account) {
            // Do not block the first page on an extra server request. A manual selection wins.
            guard let owner = page?.account, page?.status == "ok", owner != initialSettingsFor else { return }
            initialSettingsFor = owner
            let current = revision
            let request: [String: Any] = ["op": "news_options", "account": owner, "summary": true]
            guard let result = try? await engine.request(request, as: Display.self),
                  !Task.isCancelled, result.account == owner, current == revision, !settings else { return }
            if let value = result.expanded { expanded = value }
            if let key = result.section, ["added", "for_you"].contains(key) { section = key }
        }
        // 5.1: a refresh asked for with the wrist down (the iPhone announcing new posts) runs when it is raised;
        // it used to leave the spinner on until News was opened again.
        .task(id: NewsLoad(revision: revision, active: phase == .active)) { if phase == .active && loading { await load() } }
        .onChange(of: section) { _, _ in reset() }
        // 5.1: lowering the wrist (inactive) keeps the page; only coming back from the background starts a new visit.
        .onChange(of: phase) { _, now in
            if now == .background { left = true; endVisit() } else if now == .active, left { left = false; reset() }
        }
        .onChange(of: engine.own) { _, _ in reset() }
        .onChange(of: engine.linked) { _, _ in reset() }
        .onChange(of: phone.newsRevision) { _, _ in if !engine.own { reset() } }
        .onChange(of: phone.reachable) { _, _ in if !engine.own { reset() } }
        .onDisappear { if !settings { reset() } }
    }

    private func refresh() {
        problem = nil
        loading = true
        revision += 1
    }

    private func endVisit() {
        let last = visit
        let account = page?.account
        Task {
            var body: [String: Any] = ["op": "news_close", "visit": last]
            if let account { body["account"] = account }
            _ = try? await engine.request(body, as: [String: Bool].self)
        }
    }

    private func reset() {
        endVisit()
        visit = UUID().uuidString
        viewedAd = nil
        step = 0
        page = nil
        selected = nil
        source = nil
        refresh()
    }

    private func load() async {
        let current = revision
        var body: [String: Any] = ["visit": visit, "step": step, "section": section]
        if let page { body["account"] = page.account }
        do {
            if let selected {
                body["op"] = "news_source"
                body["peer"] = selected.peer
                body["id"] = selected.id
                body["thumbnail"] = Appearance.shared.look.photo_previews != false
                var result = try await engine.request(body, as: NewsSource.self)
                guard current == revision, !Task.isCancelled else { return }
                if let data = result.image { result.picture = UIImage(data: data) }
                source = result
            } else {
                body["op"] = "news"
                let result = try await engine.request(body, as: NewsPage.self)
                guard current == revision, !Task.isCancelled else { return }
                page = result
            }
        } catch {
            guard current == revision, !Task.isCancelled, !PhoneError.isCancellation(error) else { return }
            // 5.1: another account by now: retrying starts News again for it instead of asking for the old one.
            if case PhoneError.accountChanged = error { page = nil; selected = nil; source = nil }
            problem = error.localizedDescription
        }
        loading = false
    }

    private func sponsor(_ ad: NewsSponsor, clicked: Bool) async {
        guard phase == .active, let page, page.ad?.id == ad.id else { return }
        let current = revision
        do {
            let result = try await engine.request(["op": "news_ad", "id": ad.id, "clicked": clicked,
                                                   "visit": visit, "account": page.account], as: [String: String].self)
            if clicked, revision == current, !Task.isCancelled, let text = result["url"], let url = URL(string: text) {
                openURL(url)
            }
        } catch {
            if clicked && revision == current { problem = error.localizedDescription }
        }
    }
}

private struct WatchNewsOptions: View {
    private struct Category: Decodable, Identifiable {
        let id: Int
        let title: String
    }
    private struct Options: Decodable {
        let account: String
        var section: String?
        var include_archived, expanded: Bool?
        var categories: [Category]?
        var selected: [Int]?
    }
    @EnvironmentObject private var engine: Engine
    @Environment(\.scenePhase) private var phase
    let account: String?
    let changed: (String, Bool) -> Void
    @State private var options: Options?
    @State private var busy = false
    @State private var errorText: String?

    var body: some View {
        List {
            if let errorText {
                Text(errorText).font(.caption)
                Button(L("Reintentar", "Retry")) { Task { await update() } }
            }
            if busy { ProgressView() }
            if let data = options {
                Picker(L("Sección", "Section"), selection: Binding(get: { data.section ?? "added" }, set: { select("section", $0) })) {
                    Text(L("Añadidos", "Added")).tag("added")
                    Text(L("Para ti", "For You")).tag("for_you")
                }
                Toggle(L("Incluir canales archivados", "Include archived channels"), isOn: Binding(
                    get: { data.include_archived == true }, set: { select("include_archived", $0) }))
                Toggle(L("Vista ampliada", "Expanded"), isOn: Binding(
                    get: { data.expanded == true }, set: { select("expanded", $0) }))
                if let categories = data.categories, !categories.isEmpty {
                    Section(L("Intereses", "Interests")) {
                        ForEach(categories) { category in
                            let ids = Set(data.selected ?? [])
                            Toggle(category.title, isOn: Binding(get: { ids.contains(category.id) }, set: { on in
                                let updated = on ? ids.union([category.id]) : ids.subtracting([category.id])
                                select("selected", updated.sorted())
                            }))
                        }
                    }
                }
            }
        }
        .disabled(busy)
        .privacySensitive()
        .navigationTitle(L("Ajustes de Noticias", "News settings"))
        .task(id: phase == .active) {
            if phase == .active && options == nil && !busy { await update() }
        }
    }

    private func select(_ key: String, _ value: Any) {
        guard !busy, phase == .active, options != nil else { return }
        Task { await update([key: value]) }
    }

    private func update(_ changes: [String: Any]? = nil) async {
        guard !busy else { return }
        busy = true
        defer { busy = false }
        errorText = nil
        var body: [String: Any] = ["op": "news_options"]
        let owner = options?.account ?? account
        if let owner { body["account"] = owner }
        if let changes { body["changes"] = changes }
        do {
            var answer = try await engine.request(body, as: Options.self)
            guard !Task.isCancelled, owner == nil || owner == answer.account else { return }
            if changes != nil, let old = options {
                answer.section = answer.section ?? old.section
                answer.expanded = answer.expanded ?? old.expanded
                answer.include_archived = answer.include_archived ?? old.include_archived
                answer.selected = answer.selected ?? old.selected
                answer.categories = old.categories
                changed(answer.section ?? "added", answer.expanded == true)
            }
            options = answer
        } catch {
            if !Task.isCancelled && !PhoneError.isCancellation(error) { errorText = error.localizedDescription }
        }
    }
}
