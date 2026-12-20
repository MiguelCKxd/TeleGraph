import SwiftUI

@available(iOS 17.0, *)
struct TGStickerSettingsSheet: View {
    @ObservedObject var store: TGStore
    let featured: Bool
    let custom: Bool
    @Environment(\.dismiss) private var dismiss
    @State private var owner: String?

    var body: some View {
        NavigationStack {
            if let owner {
                TGStickerLibraryPage(store: store, owner: owner, custom: custom,
                                     section: featured ? "featured" : "installed")
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button { dismiss() } label: { Label(store.t("Close"), systemImage: "xmark") }
                        }
                    }
            }
        }
        .onAppear { if owner == nil { owner = store.account } }
        .onChange(of: store.account) { _, account in if owner != account { dismiss() } }
        .onChange(of: store.locked) { _, locked in if locked { dismiss() } }
    }
}

private struct TGLibraryPack: Identifiable {
    let pack: TGStickerPack
    var installed: Bool
    let previews: [TGStickerDoc]
    var id: String { pack.id }
    var link: String? {
        guard !pack.shortName.isEmpty, pack.shortName.allSatisfy({ $0.isASCII && ($0.isLetter || $0.isNumber || $0 == "_") }) else { return nil }
        return "https://t.me/" + (pack.emoji ? "addemoji/" : "addstickers/") + pack.shortName
    }

    init?(_ raw: JSONValue) {
        guard let pack = TGStickerPack(raw) else { return nil }
        self.pack = pack
        installed = raw["installed"]?.bool == true
        previews = TGStickerDoc.list(raw["previews"])
    }
}

@available(iOS 17.0, *)
private struct TGStickerLibraryPage: View {
    @ObservedObject var store: TGStore
    let owner: String
    let custom: Bool
    let section: String
    @State private var items: [TGLibraryPack] = []
    @State private var query = ""
    @State private var selected = Set<String>()
    @State private var editing = false
    @State private var next: String?
    @State private var busy = false
    @State private var loading = false
    @State private var request = 0
    @State private var count: Int?
    @State private var archivedCount: Int?
    @State private var featuredCount: Int?
    @State private var emojiCount: Int?
    @State private var destination: String?
    @State private var reaction = ""
    @State private var notice: String?
    @State private var confirm: String?
    @State private var preview: TGLibraryPack?
    @State private var pendingRead: [String] = []

    private var api: TGClient { store.client.bound(to: owner) }
    private var valid: Bool { store.account == owner && !store.locked }
    private var featured: Bool { section == "featured" }
    private var archived: Bool { section == "archived" }
    private var managing: Bool { !featured && (!custom && !archived || editing) }
    private var main: Bool { !custom && section == "installed" }
    private var links: String { items.filter { selected.contains($0.id) }.compactMap(\.link).joined(separator: "\n") }
    private var title: String {
        if featured { return store.t("Featured stickers") }
        if archived { return store.t(custom ? "Archived emojis" : "Archived stickers") }
        return store.t(custom ? "Emojis" : "Stickers and emojis")
    }

    var body: some View {
        Group {
            if featured {
                content.searchable(text: $query, placement: .navigationBarDrawer(displayMode: .always),
                                   prompt: Text(store.t("Search stickers")))
            } else {
                content
            }
        }
        .navigationDestination(item: $destination) { page in
            if page == "reaction" {
                TGStickerQuickReaction(store: store, owner: owner, current: $reaction)
            } else {
                TGStickerLibraryPage(store: store, owner: owner, custom: custom || page == "emoji",
                                     section: page == "emoji" ? "installed" : page)
            }
        }
        .navigationTitle(title).navigationBarTitleDisplayMode(.inline)
        .toolbar {
            if !featured && !main {
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t(editing ? "Done" : "Edit")) {
                        withAnimation { editing.toggle(); selected.removeAll() }
                    }.disabled(busy)
                }
            }
            if managing {
                ToolbarItemGroup(placement: .bottomBar) {
                    Button(store.t("Delete"), role: .destructive) { confirm = "uninstall" }
                        .disabled(selected.isEmpty || busy)
                    Spacer()
                    Button(store.t(archived ? "Add" : "Archive")) { confirm = archived ? "unarchive" : "archive" }
                        .disabled(selected.isEmpty || busy)
                    Spacer()
                    ShareLink(item: links) { Text(store.t("Share")) }.disabled(links.isEmpty)
                }
            }
        }
        .confirmationDialog(title, isPresented: Binding(get: { confirm != nil }, set: { if !$0 { confirm = nil } }),
                            presenting: confirm) { action in
            Button(store.t(action == "uninstall" ? "Delete" : action == "archive" ? "Archive" : "Add"),
                   role: action == "uninstall" ? .destructive : nil) { change(action, ids: Array(selected)) }
            Button(store.t("Cancel"), role: .cancel) {}
        } message: { _ in
            Text(items.filter { selected.contains($0.id) }.map(\.pack.title).joined(separator: "\n"))
        }
        .alert(store.t("Stickers and emojis"), isPresented: Binding(get: { notice != nil }, set: { if !$0 { notice = nil } })) {
            Button(store.t("Done")) { notice = nil }
        } message: { Text(notice ?? "") }
        .sheet(item: $preview) { row in
            TGStickerPackPreview(store: store, owner: owner, row: row) {
                preview = nil
                change("install", ids: [row.id])
            }
        }
        .task(id: query) {
            if featured && !query.isEmpty { try? await Task.sleep(for: .milliseconds(280)) }
            guard !Task.isCancelled else { return }
            await reload()
        }
        .onDisappear {
            let ids = pendingRead
            if !ids.isEmpty && valid {
                pendingRead.removeAll()
                Task {
                    _ = try? await api.stickerManage(action: "read", account: .string(owner),
                                                      ids: .array(ids.map(JSONValue.string)))
                }
            }
        }
    }

    private var content: some View {
        List {
            if !featured && !archived { settings.environment(\.editMode, Binding<EditMode>.constant(.inactive)) }
            Section {
                ForEach(items) { row in
                    if featured {
                        TGFeaturedStickerRow(store: store, owner: owner, row: row, add: { change("install", ids: [row.id]) },
                                             open: { preview = row })
                        .listRowInsets(EdgeInsets(top: 12, leading: 14, bottom: 8, trailing: 14))
                    } else {
                        packRow(row)
                    }
                }
                .onMove { from, to in move(from, to) }
                .moveDisabled(!managing || archived || busy)
                if let next {
                    Button(store.t("More")) { Task { await loadPage(after: next) } }
                        .task(id: next) { await loadPage(after: next) }
                } else if loading {
                    HStack { Spacer(); ProgressView(); Spacer() }
                } else if items.isEmpty {
                    Text(store.t("No results")).foregroundStyle(.secondary)
                }
            } header: {
                if main { Text(store.t("My sticker packs")) }
                if archived, let count { Text("\(count) " + title) }
            } footer: {
                if !archived && !featured {
                    VStack(alignment: .leading, spacing: 10) {
                        Link(store.t("Create your own packs with @stickers"), destination: URL(string: "https://t.me/stickers")!)
                        Text(store.t("Tap a pack to preview it."))
                    }
                }
            }
        }
        .environment(\.editMode, Binding<EditMode>.constant(managing && !archived ? .active : .inactive))
        .listStyle(.insetGrouped)
        .disabled(busy)
        .overlay { if busy { ProgressView().padding().background(.regularMaterial, in: Circle()) } }
        .refreshable { [self] in await self.reload() }
    }

    private func packRow(_ row: TGLibraryPack) -> some View {
        HStack(spacing: 12) {
            if managing {
                Button { toggle(row.id) } label: {
                    Image(systemName: selected.contains(row.id) ? "checkmark.circle.fill" : "circle")
                        .font(.title2).foregroundStyle(selected.contains(row.id) ? Color.accentColor : Color.secondary)
                }.accessibilityLabel(store.t("Select") + " " + row.pack.title).buttonStyle(.borderless)
            }
            Button { preview = row } label: {
                HStack(spacing: 12) {
                    if let id = row.pack.cover {
                        TGStickerImage(store: store, id: id, emoji: "", side: 38, animated: false)
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text(row.pack.title).font(.body.weight(.medium)).lineLimit(1)
                        Text("\(row.pack.count) " + store.t(custom ? "Emojis" : "Stickers"))
                            .font(.subheadline).foregroundStyle(.secondary)
                    }
                    Spacer(minLength: 0)
                }.contentShape(Rectangle())
            }.buttonStyle(.plain)
            if archived && !editing {
                Button(store.t("Add")) { change("install", ids: [row.id]) }
                    .font(.subheadline.bold()).buttonStyle(.borderedProminent).buttonBorderShape(.capsule)
            }
        }
        .contextMenu {
            if let link = row.link { ShareLink(item: link) }
            Button(store.t(archived ? "Add" : "Archive")) {
                selected = [row.id]; confirm = archived ? "unarchive" : "archive"
            }
            Button(store.t("Delete"), role: .destructive) { selected = [row.id]; confirm = "uninstall" }
        }
    }

    private func settingsLabel(_ name: String, symbol: String, color: Color) -> some View {
        Label { Text(store.t(name)) } icon: {
            Image(systemName: symbol).font(.system(size: 16, weight: .semibold)).foregroundStyle(.white)
                .frame(width: 29, height: 29).background(color.gradient, in: RoundedRectangle(cornerRadius: 7))
        }
    }

    private func openPage(_ page: String, @ViewBuilder label: () -> some View) -> some View {
        // List edit mode reserves navigation links for row editing. Keep settings accessible.
        Button { destination = page } label: {
            HStack {
                label()
                Image(systemName: "chevron.right").font(.footnote.weight(.semibold))
                    .foregroundStyle(.tertiary).accessibilityHidden(true)
            }.contentShape(Rectangle())
        }.buttonStyle(.plain)
    }

    @ViewBuilder private var settings: some View {
        Section {
            if main {
                openPage("featured") {
                    settingsLabel("Featured stickers", symbol: "star.fill", color: .orange)
                    Spacer()
                    if let featuredCount, featuredCount > 0 {
                        Text(String(featuredCount)).font(.subheadline.bold()).monospacedDigit()
                            .foregroundStyle(.white).padding(.horizontal, 8).padding(.vertical, 2)
                            .background(Color.blue, in: Capsule())
                    }
                }
                openPage("emoji") {
                    settingsLabel("Emojis", symbol: "face.smiling", color: .green)
                    Spacer()
                    if let emojiCount { Text(String(emojiCount)).foregroundStyle(.secondary) }
                }
                openPage("reaction") {
                    settingsLabel("Quick reaction", symbol: "heart.fill", color: .pink)
                    Spacer()
                    if !reaction.isEmpty { TGReactionEmoji(store: store, value: reaction, font: .title3, side: 24) }
                }
            }
            if custom || (archivedCount ?? 0) > 0 {
                openPage("archived") {
                    Label(store.t(custom ? "Archived emojis" : "Archived stickers"), systemImage: "archivebox.fill")
                    Spacer()
                    if let archivedCount { Text(String(archivedCount)).foregroundStyle(.secondary) }
                }
            }
        }
        Section {
            if custom {
                Toggle(store.t("Suggest animated emojis"), isOn: toggleSetting("suggest_animated_emoji", store.theme.presentation.suggestAnimatedEmoji))
            } else {
                Picker(store.t("Suggest stickers by emoji"), selection: Binding(get: { store.theme.presentation.stickerSuggestions },
                    set: { save("sticker_suggestions", .string($0)) })) {
                    Text(store.t("All")).tag("all")
                    Text(store.t("Installed packs")).tag("installed")
                    Text(store.t("None")).tag("none")
                }.pickerStyle(.menu)
                Toggle(store.t("Large emojis"), isOn: toggleSetting("large_emoji", store.theme.presentation.largeEmoji))
                Toggle(store.t("Dynamic pack order"), isOn: toggleSetting("dynamic_pack_order", store.theme.presentation.dynamicPackOrder))
            }
        } footer: {
            Text(store.t(custom ? "When you type an emoji, you can replace it with an animated one." :
                         "Recently used sticker packs appear above older ones."))
        }
    }

    private func toggleSetting(_ key: String, _ value: Bool) -> Binding<Bool> {
        Binding(get: { value }, set: { save(key, .bool($0)) })
    }

    private func save(_ key: String, _ value: JSONValue) {
        guard valid, !busy else { return }
        busy = true
        Task {
            defer { busy = false }
            do {
                _ = try await api.appearance(values: ["presentation_changes": .object([key: value])], account: .string(owner))
                if valid { await store.refreshLook() }
            } catch { notice = store.failureText(error) }
        }
    }

    private func toggle(_ id: String) {
        if !selected.insert(id).inserted { selected.remove(id) }
    }

    private func move(_ source: IndexSet, _ destination: Int) {
        guard !loading && !busy else { return }
        let previous = items.map(\.id)
        items.move(fromOffsets: source, toOffset: destination)
        if previous != items.map(\.id) { change("reorder", ids: items.map(\.id)) }
    }

    private func change(_ action: String, ids: [String]) {
        guard valid && !busy && !ids.isEmpty else { return }
        busy = true
        Task {
            defer { busy = false }
            do {
                let result = try await api.stickerManage(action: .string(action), account: .string(owner),
                    custom: .bool(custom), ids: .array(ids.map(JSONValue.string)))
                guard valid else { return }
                if result["archived"]?.bool == true { notice = store.t("Older packs were archived.") }
                if featured && action == "install" {
                    for i in items.indices where ids.contains(items[i].id) { items[i].installed = true }
                    return
                }
                selected.removeAll()
            } catch { notice = store.failureText(error) }
            if valid { await reload() }
        }
    }

    private func catalogue(_ name: String, emojis: Bool) async -> JSONValue? {
        try? await api.stickerLibrary(account: .string(owner), section: .string(name), custom: .bool(emojis))
    }

    private func reload() async {
        guard valid else { return }
        async let page: Void = loadPage(after: nil)
        if !featured && !archived {
            async let archive = catalogue("archived", emojis: custom)
            if main {
                async let promoted = catalogue("featured", emojis: false)
                async let emoji = catalogue("installed", emojis: true)
                async let quick = catalogue("settings", emojis: false)
                if let result = await promoted { featuredCount = Int(result["count"]?.int ?? 0) }
                if let result = await emoji { emojiCount = Int(result["count"]?.int ?? 0) }
                if let result = await quick { reaction = result["current"]?.string ?? "" }
            }
            if let result = await archive { archivedCount = Int(result["count"]?.int ?? 0) }
        }
        await page
    }

    private func loadPage(after cursor: String?) async {
        guard valid, !Task.isCancelled else { return }
        if cursor != nil && loading { return }
        request += 1
        let thisRequest = request, term = query
        loading = true
        defer { if thisRequest == request { loading = false } }
        do {
            let result = try await api.stickerLibrary(account: .string(owner), section: .string(section), custom: .bool(custom),
                                                      query: .string(term), offset: cursor.map(JSONValue.string))
            guard thisRequest == request, valid, !Task.isCancelled, term == query else { return }
            let rows = result["packs"]?.array ?? []
            var seen = cursor == nil ? Set<String>() : Set(items.map(\.id))
            let fresh = rows.compactMap(TGLibraryPack.init).filter { seen.insert($0.id).inserted }
            if cursor == nil { items = fresh } else { items += fresh }
            selected.formIntersection(seen)
            count = result["count"]?.int.map(Int.init)
            let more = result["next"]?.string
            next = (more == cursor || fresh.isEmpty) ? nil : more
            if featured && !custom && query.isEmpty {
                pendingRead += rows.compactMap { $0["unread"]?.bool == true ? $0["id"]?.string : nil }
                pendingRead = Array(Set(pendingRead))
            }
        } catch {
            if thisRequest == request && !Task.isCancelled { next = nil; notice = store.failureText(error) }
        }
    }
}

@available(iOS 17.0, *)
private struct TGFeaturedStickerRow: View {
    @ObservedObject var store: TGStore
    let owner: String
    let row: TGLibraryPack
    let add: () -> Void
    let open: () -> Void
    @State private var examples: [TGStickerDoc] = []

    var body: some View {
        VStack(spacing: 10) {
            HStack {
                Button(action: open) {
                    VStack(alignment: .leading) {
                        Text(row.pack.title).font(.headline).lineLimit(1)
                        Text("\(row.pack.count) " + store.t(row.pack.emoji ? "Emojis" : "Stickers"))
                            .font(.subheadline).foregroundStyle(.secondary)
                    }
                }.buttonStyle(.plain)
                Spacer()
                Button(store.t(row.installed ? "Sticker pack added" : "Add"), action: add)
                    .font(.subheadline.bold()).textCase(.uppercase).buttonStyle(.borderedProminent)
                    .buttonBorderShape(.capsule).tint(.blue).disabled(row.installed)
            }
            Button(action: open) {
                GeometryReader { frame in
                    HStack(spacing: 4) {
                        ForEach(TGStickerDoc.unique(examples.isEmpty ? row.previews : examples).prefix(5), id: \.self) { doc in
                            if let id = doc.docID {
                                TGStickerImage(store: store, id: id, emoji: doc.emoji,
                                    side: min(80, max(24, (frame.size.width - 16) / 5)), animated: false)
                            }
                        }
                    }
                }.frame(height: 76)
            }.buttonStyle(.plain)
        }
        .task(id: row.id) {
            guard row.previews.count < min(5, row.pack.count), store.account == owner else { return }
            if let value = try? await store.client.bound(to: owner).stickerDocuments(pack: .string(row.id)),
               !Task.isCancelled, store.account == owner {
                examples = Array(TGStickerDoc.list(value).prefix(5))
            }
        }
    }
}

@available(iOS 17.0, *)
private struct TGStickerPackPreview: View {
    @ObservedObject var store: TGStore
    let owner: String
    let row: TGLibraryPack
    let add: () -> Void
    @State private var docs: [TGStickerDoc] = []
    @State private var notice: String?
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                if let notice { Text(notice) } else if docs.isEmpty { ProgressView() }
                let side: CGFloat = row.pack.emoji ? 42 : 74
                LazyVGrid(columns: [GridItem(.adaptive(minimum: side))]) {
                    ForEach(docs, id: \.self) { doc in
                        if let id = doc.docID {
                            TGStickerImage(store: store, id: id, emoji: doc.emoji, side: side)
                        }
                    }
                }.padding()
            }
            .navigationTitle(row.pack.title).navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(store.t("Close")) { dismiss() } }
                if let link = row.link { ToolbarItem(placement: .primaryAction) { ShareLink(item: link) } }
                if !row.installed { ToolbarItem(placement: .bottomBar) { Button(store.t("Add"), action: add).buttonStyle(.borderedProminent) } }
            }
        }
        .task {
            do {
                let value = try await store.client.bound(to: owner).stickerDocuments(pack: .string(row.id))
                guard !Task.isCancelled && store.account == owner else { return }
                docs = TGStickerDoc.unique(TGStickerDoc.list(value))
                if docs.isEmpty { notice = store.t("Pack unavailable.") }
            } catch { notice = store.failureText(error) }
        }
    }
}

@available(iOS 17.0, *)
private struct TGStickerQuickReaction: View {
    @ObservedObject var store: TGStore
    let owner: String
    @Binding var current: String
    @Environment(\.dismiss) private var dismiss
    @State private var options: [String] = []
    @State private var busy = false
    @State private var notice: String?

    var body: some View {
        ScrollView {
            if let notice { Text(notice) } else if options.isEmpty { ProgressView() }
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 48))]) {
                ForEach(options, id: \.self) { value in
                    Button { save(value) } label: {
                        TGReactionEmoji(store: store, value: value, font: .largeTitle, side: 34, animated: false)
                            .frame(width: 48, height: 48)
                            .background(current == value ? Color.accentColor.opacity(0.25) : Color.clear, in: Circle())
                    }.disabled(busy)
                }
            }.padding()
        }
        .navigationTitle(store.t("Quick reaction"))
        .task {
            do {
                let result = try await store.client.bound(to: owner).defaultReactionChoices()
                var seen = Set<String>()
                options = ["standard", "custom"].flatMap { result[$0]?.array ?? [] }.compactMap(\.string)
                    .filter { seen.insert($0).inserted }
                current = result["current"]?.string ?? current
                if options.isEmpty { notice = store.t("No results") }
            } catch { notice = store.failureText(error) }
        }
    }

    private func save(_ value: String) {
        guard store.account == owner && !busy else { return }
        busy = true
        Task {
            defer { busy = false }
            do {
                let result = try await store.client.bound(to: owner).setDefaultReaction(value: .string(value), account: .string(owner))
                guard store.account == owner else { return }
                current = value
                if result["synced"]?.bool == true { dismiss() }
                else { notice = store.t("Saved.") + " · " + store.t("This device") }
            } catch { notice = store.failureText(error) }
        }
    }
}
