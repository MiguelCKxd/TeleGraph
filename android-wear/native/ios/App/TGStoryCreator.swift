import SwiftUI
import AVKit
@preconcurrency import AVFoundation
import UniformTypeIdentifiers

/// The privacy form is shared by a new story and the live camera. Its permissions belong
/// to the account AND to the selected posting identity, which can change while a read is in flight.
@available(iOS 17.0, *)
@MainActor
final class TGStoryPostOptions: ObservableObject {
    struct Target: Identifiable {
        let id: Int64
        let name: String
    }

    let store: TGStore
    let account: String
    let revision: Int
    let isLive: Bool
    @Published var peer: Int64 = 0 {
        didSet {
            guard peer != oldValue else { return }
            details = nil
            error = nil
            audience = peer == 0 ? "contacts" : "everyone"
            period = 86_400
            pinned = false
            selectedAlbums = []
        }
    }
    @Published var caption = ""
    @Published var audience = "contacts"
    @Published var include = Set<Int64>()
    @Published var exclude = Set<Int64>()
    @Published var allowScreenshots = true
    @Published var period: Int64 = 86_400
    @Published var pinned = false
    @Published var selectedAlbums = Set<Int64>()
    @Published private(set) var details: JSONValue?
    @Published private(set) var targets: [Target] = []
    @Published private(set) var error: String?
    private var request: UUID?

    init(store: TGStore, live: Bool = false) {
        self.store = store
        self.account = store.account ?? ""
        self.revision = store.revision
        self.isLive = live
    }

    var current: Bool { !account.isEmpty && store.account == account && !store.locked && store.revision == revision }
    var loaded: Bool { details != nil }
    var live: Bool { details?["live"]?.bool == true }
    var rtmp: Bool { details?["rtmp"]?.bool == true }
    /// An existing external stream survives the form and can belong to a channel
    /// even when the initial options request was for the user's own profile.
    var activeRTMP: String? {
        guard isLive, current, let token = details?["active_rtmp"]?.string,
              !token.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
        return token
    }

    var liveOwner: String? {
        let owner = activeRTMP != nil ? details?["active_rtmp_peer"]?.int : peer
        guard let owner else { return nil }
        if owner == 0 { return store.t("Personal account") }
        return targets.first { $0.id == owner }?.name ?? String(owner)
    }
    var captionLimit: Int { Int(details?["caption_limit"]?.int ?? 0) }
    var periods: [Int64] { details?["periods"]?.array?.compactMap(\.int) ?? [] }
    var albums: [Target] {
        details?["albums"]?.array?.compactMap { item in
            guard let id = item["id"]?.int, let title = item["title"]?.string else { return nil }
            return Target(id: id, name: title)
        } ?? []
    }

    var ready: Bool {
        guard current, loaded, error == nil, caption.unicodeScalars.count <= captionLimit,
              audience != "selected" || !include.isEmpty else { return false }
        if isLive {
            return activeRTMP == nil && (live || rtmp) && details?["allowed"]?.bool != false &&
                details?["remaining"]?.int != 0
        }
        return details?["allowed"]?.bool == true && periods.contains(period)
    }
    var options: [String: JSONValue] {
        var result: [String: JSONValue] = ["peer": .number(Double(peer)), "noforwards": .bool(!allowScreenshots)]
        if peer == 0 {
            if audience == "selected" {
                result["include"] = .array(include.sorted().map { .number(Double($0)) })
            } else if audience != "close" {
                result["exclude"] = .array(exclude.sorted().map { .number(Double($0)) })
            }
        }
        if !isLive {
            result["period"] = .number(Double(period))
            result["pinned"] = .bool(pinned)
            if !selectedAlbums.isEmpty { result["albums"] = .array(selectedAlbums.sorted().map { .number(Double($0)) }) }
        }
        return result
    }

    func load() async {
        guard current else { return }
        let ticket = UUID(), target = peer
        request = ticket
        error = nil
        do {
            let value = try await store.client.bound(to: account).storyOptions(account: .string(account), peer: .number(Double(target)))
            guard !Task.isCancelled, current, peer == target, request == ticket else { return }
            let choices = value["targets"]?.array?.compactMap { row -> Target? in
                guard let id = row["peer"]?.int else { return nil }
                return Target(id: id, name: row["name"]?.string ?? store.t("Personal account"))
            } ?? []
            targets = choices
            details = value
            // Stopping an existing stream never consumes another posting slot.
            if activeRTMP != nil { return }
            if !periods.contains(period), let first = periods.first { period = first }
            let unavailable = isLive ? (!live && !rtmp || value["allowed"]?.bool == false || value["remaining"]?.int == 0)
                : value["allowed"]?.bool != true
            if !choices.contains(where: { $0.id == peer }) || unavailable {
                let reason = value["error"]?.string ?? ""
                error = reason.isEmpty ? store.t("Story unavailable.") : store.t(reason)
            }
        } catch {
            guard !Task.isCancelled, current, peer == target, request == ticket else { return }
            self.error = store.failureText(error) ?? store.t("Story unavailable.")
        }
    }
}

@available(iOS 17.0, *)
struct TGStoryAudience: View {
    @ObservedObject var post: TGStoryPostOptions
    private var store: TGStore { post.store }

    var body: some View {
        Section(store.t(post.isLive ? "Start live story as" : "Who can see your story?")) {
            if !post.targets.isEmpty {
                Picker(store.t("Post as"), selection: $post.peer) {
                    ForEach(post.targets) { target in Text(target.name).tag(target.id) }
                }
            }
            if let error = post.error {
                Text(error).foregroundStyle(.red)
                Button(store.t("Retry")) { Task { await post.load() } }
            } else if !post.loaded { ProgressView() }
        }
        .task(id: post.peer) { if !post.loaded { await post.load() } }

        if post.loaded {
            if post.isLive {
                Section {
                    TextField(store.t("Caption"), text: $post.caption, axis: .vertical)
                        .lineLimit(1...4)
                } footer: { TGStoryCaptionCount(post: post) }
            }
            if post.peer == 0 {
                Section(store.t("Audience")) {
                    Picker(store.t("Audience"), selection: $post.audience) {
                        ForEach(tgStoryAudiences, id: \.0) { item in Text(store.t(item.1)).tag(item.0) }
                        Text(store.t("Selected contacts")).tag("selected")
                    }
                    .pickerStyle(.inline)
                    .labelsHidden()
                    if post.audience == "selected" {
                        people("Selected contacts", $post.include)
                    } else if post.audience != "close" {
                        people("Exclude people", $post.exclude)
                    }
                }
            }
            Section {
                Toggle(store.t("Allow screenshots"), isOn: $post.allowScreenshots)
                if !post.isLive {
                    Toggle(store.t("Post to my profile"), isOn: $post.pinned)
                    Picker(store.t("Story duration"), selection: $post.period) {
                        ForEach(post.periods, id: \.self) { duration in
                            Text(Duration.seconds(duration).formatted(.units(allowed: [.hours]))).tag(duration)
                        }
                    }
                }
            }
            if !post.isLive {
                if !post.albums.isEmpty {
                    Section(store.t("Story albums")) {
                        ForEach(post.albums) { album in
                            Toggle(album.name, isOn: Binding(get: { post.selectedAlbums.contains(album.id) }, set: { on in
                                if on { post.selectedAlbums.insert(album.id) } else { post.selectedAlbums.remove(album.id) }
                            }))
                        }
                    }
                }
                Section(store.t("Story limits")) {
                    count("Available stories", "remaining")
                    count("Active story limit", "active_limit")
                    count("Weekly limit", "weekly")
                    count("Monthly limit", "monthly")
                }
            }
        }
    }

    private func people(_ label: String, _ selected: Binding<Set<Int64>>) -> some View {
        NavigationLink {
            TGStoryPeople(post: post, selected: selected, title: store.t(label))
        } label: {
            LabeledContent(store.t(label), value: selected.wrappedValue.count.formatted())
        }
    }

    @ViewBuilder private func count(_ label: String, _ key: String) -> some View {
        if let n = post.details?[key]?.int, n >= 0 { LabeledContent(store.t(label), value: n.formatted()) }
    }
}

@available(iOS 17.0, *)
private struct TGStoryCaptionCount: View {
    @ObservedObject var post: TGStoryPostOptions
    var body: some View {
        Text("\(post.caption.unicodeScalars.count)/\(post.captionLimit)")
            .foregroundStyle(post.caption.unicodeScalars.count > post.captionLimit ? Color.red : Color.secondary)
            .monospacedDigit()
    }
}

@available(iOS 17.0, *)
private struct TGStoryPeople: View {
    let post: TGStoryPostOptions
    @Binding var selected: Set<Int64>
    let title: String
    @State private var contacts: [TGContact]?
    @State private var query = ""
    @State private var failed = false
    @State private var request = UUID()

    var body: some View {
        List {
            if failed {
                Button(post.store.t("Retry")) { request = UUID() }
            } else if let contacts {
                ForEach(contacts.filter { $0.matches(query) }) { row in
                    let checked = selected.contains(row.id)
                    Button {
                        if checked { selected.remove(row.id) } else { selected.insert(row.id) }
                    } label: {
                        HStack {
                            TGModernChatAvatar(store: post.store, chat: row.chat, size: 38)
                            TGInlineLabel(store: post.store, text: row.name, emoji: row.nameEmoji)
                                .foregroundStyle(.primary)
                            Spacer()
                            Image(systemName: checked ? "checkmark.circle.fill" : "circle")
                        }
                        .contentShape(Rectangle())
                    }
                    .accessibilityAddTraits(checked ? .isSelected : [])
                    .disabled(!checked && selected.count >= 200)
                }
            } else { ProgressView() }
        }
        .navigationTitle(title)
        .searchable(text: $query, prompt: post.store.t("Search"))
        .task(id: request) {
            guard post.current else { return }
            failed = false
            let rows = try? await post.store.client.bound(to: post.account).contacts().array
            guard post.current, !Task.isCancelled else { return }
            contacts = rows?.compactMap { TGContact($0) }
            failed = contacts == nil
        }
    }
}

/// A private temporary copy from the camera, Photos or Files. Never unlink the user's original.
final class TGStorySource: Identifiable, Sendable {
    let file: URL
    init(file: URL) { self.file = file }
    deinit {
        let directory = file.deletingLastPathComponent()
        guard directory.lastPathComponent.hasPrefix("tg-story-") || directory.lastPathComponent.hasPrefix("tg-attach-"),
              directory.deletingLastPathComponent().standardizedFileURL == FileManager.default.temporaryDirectory.standardizedFileURL
        else { return }
        try? FileManager.default.removeItem(at: directory)
    }
}

/// Keep source timing and orientation. Only the segment being posted needs a rendered file.
enum TGStoryMovie {
    static func partCount(start: Double, end: Double) -> Int {
        guard start.isFinite, end.isFinite, start >= 0, end > start, end - start < 1e9 else { return 0 }
        return Int(ceil((end - start) / 60))
    }

    static func render(_ source: URL, start: Double, end: Double, muted: Bool, to output: URL) async throws {
        let asset = AVURLAsset(url: source)
        let film = AVMutableComposition()
        guard let track = try await asset.loadTracks(withMediaType: .video).first,
              let video = film.addMutableTrack(withMediaType: .video, preferredTrackID: kCMPersistentTrackID_Invalid)
        else { throw CocoaError(.fileReadCorruptFile) }
        let available = try await track.load(.timeRange)
        let first = CMTime(seconds: start, preferredTimescale: 60_000)
        let last = CMTime(seconds: min(start + 60, end), preferredTimescale: 60_000)
        let range = available.intersection(CMTimeRange(start: first, end: last))
        guard range.isValid && !range.isEmpty else { throw CocoaError(.fileReadCorruptFile) }
        try video.insertTimeRange(range, of: track, at: .zero)
        video.preferredTransform = try await track.load(.preferredTransform)
        if !muted, let sound = try await asset.loadTracks(withMediaType: .audio).first,
           let audio = film.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid) {
            let soundRange = range.intersection(try await sound.load(.timeRange))
            if soundRange.isValid && !soundRange.isEmpty {
                try audio.insertTimeRange(soundRange, of: sound, at: soundRange.start - range.start)
            }
        }
        guard let exporter = AVAssetExportSession(asset: film, presetName: AVAssetExportPresetHighestQuality) else {
            throw CocoaError(.fileWriteUnknown)
        }
        exporter.shouldOptimizeForNetworkUse = true
        try Task.checkCancellation()
        if #available(iOS 18.0, macOS 15.0, *) {
            try await exporter.export(to: output, as: .mp4)
        } else {
            exporter.outputFileType = .mp4
            exporter.outputURL = output
            await exporter.export()
            guard exporter.status == .completed else { throw exporter.error ?? CocoaError(.fileWriteUnknown) }
        }
    }
}

private struct TGStoryArea: Identifiable {
    enum Kind: String, Identifiable, CaseIterable {
        case link, reaction, location, weather
        var id: String { rawValue }
        var label: String {
            switch self {
            case .link: "Add link"
            case .reaction: "Add reaction"
            case .location: "Add location"
            case .weather: "Add weather"
            }
        }
        var icon: String {
            switch self {
            case .link: "link"
            case .reaction: "face.smiling"
            case .location: "mappin.and.ellipse"
            case .weather: "cloud.sun"
            }
        }
    }

    let id = UUID()
    let kind: Kind
    var x = 50.0
    var y = 50.0
    var link = ""
    var emoji = "❤️"
    var latitude = ""
    var longitude = ""
    var temperature = ""
    var weather = "☀️"
    var width: Double { kind == .reaction ? 16 : 40 }
    var height: Double { kind == .reaction ? 9 : 6 }

    static func decimal(_ s: String) -> Double? {
        Double(s.trimmingCharacters(in: .whitespacesAndNewlines).replacingOccurrences(of: ",", with: "."))
    }

    var text: String {
        switch kind {
        case .link: URL(string: link)?.host ?? link
        case .reaction: emoji
        case .location: latitude + ", " + longitude
        case .weather: weather + " " + temperature + " °C"
        }
    }

    var value: JSONValue? {
        var row: [String: JSONValue] = ["type": .string(kind.rawValue), "x": .number(x), "y": .number(y),
                                        "w": .number(width), "h": .number(height), "rotation": 0]
        switch kind {
        case .link:
            guard link.count <= 2048, !link.contains(where: \.isWhitespace), let url = URL(string: link),
                  let scheme = url.scheme?.lowercased(), ["https", "http"].contains(scheme),
                  url.host != nil, url.user == nil, url.password == nil else { return nil }
            row["url"] = .string(link)
        case .reaction:
            row["emoji"] = .string(emoji)
        case .location:
            guard let lat = Self.decimal(latitude), let lon = Self.decimal(longitude),
                  (-90...90).contains(lat), (-180...180).contains(lon) else { return nil }
            row["lat"] = .number(lat)
            row["lon"] = .number(lon)
        case .weather:
            guard let degrees = Self.decimal(temperature), (-150...150).contains(degrees) else { return nil }
            row["temperature"] = .number(degrees)
            row["emoji"] = .string(weather)
            row["color"] = 0xffffff
        }
        return .object(row)
    }
}

@available(iOS 17.0, *)
private struct TGStoryAreaForm: View {
    let store: TGStore
    let apply: (TGStoryArea) -> Void
    let remove: (() -> Void)?
    @State private var area: TGStoryArea
    @Environment(\.dismiss) private var dismiss

    init(store: TGStore, area: TGStoryArea, remove: (() -> Void)?, apply: @escaping (TGStoryArea) -> Void) {
        self.store = store
        _area = State(initialValue: area)
        self.remove = remove
        self.apply = apply
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    switch area.kind {
                    case .link:
                        TextField(store.t("Story link"), text: $area.link).keyboardType(.URL)
                            .textInputAutocapitalization(.never).autocorrectionDisabled()
                    case .reaction:
                        Picker(store.t("Add reaction"), selection: $area.emoji) {
                            ForEach(tgStoryReactions, id: \.self) { emoji in Text(emoji).tag(emoji) }
                        }.pickerStyle(.wheel)
                    case .location:
                        TextField(store.t("Latitude"), text: $area.latitude).keyboardType(.numbersAndPunctuation)
                        TextField(store.t("Longitude"), text: $area.longitude).keyboardType(.numbersAndPunctuation)
                    case .weather:
                        TextField(store.t("Temperature (°C)"), text: $area.temperature).keyboardType(.numbersAndPunctuation)
                        Picker(store.t("Add weather"), selection: $area.weather) {
                            ForEach(["☀️","🌤️","☁️","🌧️","⛈️","🌨️","🌙"], id: \.self) { Text($0).tag($0) }
                        }.pickerStyle(.segmented)
                    }
                } footer: { Text(store.t("Move on the preview")) }
                if let remove {
                    Button(store.t("Delete"), role: .destructive) { remove(); dismiss() }
                }
            }
            .navigationTitle(store.t(area.kind.label))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Done")) { apply(area); dismiss() }.disabled(area.value == nil)
                }
            }
        }
        .presentationDetents([.medium, .large])
    }
}

private struct TGStorySong: Identifiable {
    let id: String
    let title: String
    let value: JSONValue

    init?(_ row: JSONValue) {
        guard let message = row["message"]?.int, let peer = row["peer"], let expected = row["id"]?.string else { return nil }
        id = expected + "/" + String(message)
        title = [row["performer"]?.string, row["title"]?.string].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " – ")
        value = ["peer": peer, "id": .number(Double(message)), "expected": .string(expected)]
    }
}

@available(iOS 17.0, *)
private struct TGStorySongPicker: View {
    let post: TGStoryPostOptions
    @Binding var song: TGStorySong?
    @Environment(\.dismiss) private var dismiss
    @State private var query = ""
    @State private var rows: [TGStorySong]?
    @State private var error: String?

    var body: some View {
        NavigationStack {
            List {
                if song != nil { Button(post.store.t("Remove"), role: .destructive) { song = nil; dismiss() } }
                if let error { Text(error) }
                else if let rows {
                    if rows.isEmpty { Text(post.store.t("No results.")) }
                    ForEach(rows) { row in
                        Button { song = row; dismiss() } label: {
                            Label(row.title.isEmpty ? post.store.t("Music") : row.title, systemImage: "music.note")
                        }
                    }
                } else { ProgressView() }
            }
            .navigationTitle(post.store.t("Add music"))
            .searchable(text: $query, prompt: post.store.t("Search music in your chats"))
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(post.store.t("Cancelar")) { dismiss() } }
            }
            .task(id: query) {
                guard post.current else { return }
                rows = nil
                error = nil
                do {
                    try await Task.sleep(for: .milliseconds(300))
                    let result = try await post.store.client.bound(to: post.account)
                        .profileMusicSearch(account: .string(post.account), query: .string(String(query.prefix(160))))
                    guard !Task.isCancelled, post.current else { return }
                    rows = result.array?.compactMap(TGStorySong.init) ?? []
                } catch {
                    if !Task.isCancelled, post.current { self.error = post.store.failureText(error) }
                }
            }
        }
    }
}

@available(iOS 17.0, *)
private struct TGStoryAreaBadge: View {
    @Binding var area: TGStoryArea
    let size: CGSize
    let edit: () -> Void
    @State private var initial: CGPoint?

    var body: some View {
        let w = size.width * area.width / 100, h = size.height * area.height / 100
        Button(action: edit) {
            Group {
                if area.kind == .reaction {
                    Text(area.emoji).font(.system(size: h * 0.6))
                } else {
                    Label(area.text, systemImage: area.kind.icon).font(.subheadline.bold()).lineLimit(1)
                        .minimumScaleFactor(0.7).padding(.horizontal, 6)
                }
            }
            .foregroundStyle(.black)
            .frame(width: w, height: h)
            .background(.white, in: Capsule())
        }
        .buttonStyle(.plain)
        .highPriorityGesture(DragGesture(minimumDistance: 4, coordinateSpace: .global).onChanged { movement in
            let start = initial ?? CGPoint(x: area.x, y: area.y)
            if initial == nil { initial = start }
            area.x = min(100 - area.width / 2, max(area.width / 2, start.x + movement.translation.width * 100 / max(1, size.width)))
            area.y = min(100 - area.height / 2, max(area.height / 2, start.y + movement.translation.height * 100 / max(1, size.height)))
        }.onEnded { _ in initial = nil })
        .position(x: size.width * area.x / 100, y: size.height * area.y / 100)
    }
}

/// The camera is dismissed before this cover appears. Nothing is staged while editing, switching
/// accounts, trimming, choosing recipients or opening the preview.
@available(iOS 17.0, *)
struct TGStoryCreator: View {
    @ObservedObject var store: TGStore
    let stories: TGStories
    let source: TGStorySource
    let stage: (URL) async -> String?
    @StateObject private var post: TGStoryPostOptions
    @Environment(\.dismiss) private var dismiss
    @State private var edited: TGStorySource?
    @State private var photo: UIImage?
    @State private var player: AVPlayer?
    @State private var duration = 0.0
    @State private var start = 0.0
    @State private var end = 0.0
    @State private var cover = 0.0
    @State private var muted = false
    @State private var trim = false
    @State private var photoEditor = false
    @State private var songPicker = false
    @State private var song: TGStorySong?
    @State private var areas: [TGStoryArea] = []
    @State private var editing: TGStoryArea?
    @State private var format = ""
    @State private var privacy = false
    @State private var failed = false
    @State private var discard = false
    @State private var sending = false
    @State private var sent = 0
    @State private var error: String?
    @State private var review = false
    @State private var publishTask: Task<Void, Never>?
    @FocusState private var typing: Bool

    init(store: TGStore, stories: TGStories, source: TGStorySource, stage: @escaping (URL) async -> String?) {
        self.store = store
        self.stories = stories
        self.source = source
        self.stage = stage
        _post = StateObject(wrappedValue: TGStoryPostOptions(store: store))
    }

    private var file: URL { (edited ?? source).file }
    private var video: Bool { player != nil }
    private var parts: Int { video ? TGStoryMovie.partCount(start: start, end: end) : 1 }
    private var available: Bool {
        guard let remaining = post.details?["remaining"]?.int, remaining >= 0 else { return true }
        return remaining >= parts - sent
    }
    private var valid: Bool {
        post.ready && available && parts > sent && !review &&
            (post.details?["links"]?.bool == true || !areas.contains { $0.kind == .link }) &&
            (post.details?["entities"]?.bool == true || format.isEmpty) &&
            (post.details?["reactions"]?.int ?? 0) >= areas.filter { $0.kind == .reaction }.count
    }

    var body: some View {
        NavigationStack {
            editor
                .navigationDestination(isPresented: $privacy) { publishForm }
        }
        .task {
            await loadMedia()
            if !Task.isCancelled { await post.load() }
        }
        .interactiveDismissDisabled()
        .onDisappear { player?.pause() }
        .onChange(of: store.revision) { publishTask?.cancel() }
        .onChange(of: store.locked) { if store.locked { publishTask?.cancel() } }
        .confirmationDialog(store.t("Discard this story?"), isPresented: $discard, titleVisibility: .visible) {
            Button(store.t("Discard draft"), role: .destructive) { dismiss() }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
    }

    private var editor: some View {
        VStack(spacing: 10) {
            ZStack {
                Text(store.t("Preview story")).font(.headline)
                HStack {
                    Button { discard = true } label: { Image(systemName: "xmark").frame(width: 44, height: 44) }
                        .accessibilityLabel(store.t("Cancelar"))
                    Spacer()
                    if typing {
                        Button(store.t("Done")) { typing = false }
                    } else {
                        Button(store.t("Next")) {
                            player?.pause()
                            privacy = true
                        }.fontWeight(.semibold).disabled(photo == nil && !video)
                    }
                }
            }.padding(.trailing)
            GeometryReader { proxy in
                let h = min(proxy.size.height, proxy.size.width * 16 / 9)
                let size = CGSize(width: h * 9 / 16, height: h)
                preview(size).frame(width: size.width, height: size.height)
                    .clipShape(RoundedRectangle(cornerRadius: 18))
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            if !typing { tools }
            HStack(alignment: .bottom, spacing: 10) {
                TextField(store.t("Add a caption"), text: $post.caption, axis: .vertical)
                    .focused($typing).lineLimit(1...4).padding(.horizontal, 16).padding(.vertical, 11)
                    .background(.white.opacity(0.14), in: RoundedRectangle(cornerRadius: 21))
                if post.details?["entities"]?.bool == true {
                    Menu {
                        Picker(store.t("Caption formatting"), selection: $format) {
                            Text(store.t("None")).tag("")
                            Text(store.t("Bold")).tag("bold")
                            Text(store.t("Italic")).tag("italic")
                            Text(store.t("Underline")).tag("underline")
                            Text(store.t("Strikethrough")).tag("strike")
                            Text(store.t("Spoiler")).tag("spoiler")
                        }
                    } label: { Image(systemName: "textformat").frame(width: 42, height: 42) }
                    .accessibilityLabel(store.t("Caption formatting"))
                }
            }.padding(.horizontal)
            if !post.caption.isEmpty && post.loaded { TGStoryCaptionCount(post: post) }
        }
        .foregroundStyle(.white)
        .background(Color.black.ignoresSafeArea())
        .toolbar(.hidden, for: .navigationBar)
        .preferredColorScheme(.dark)
        .fullScreenCover(isPresented: $photoEditor) {
            TGPhotoEditor(store: store, source: file) { result in
                guard post.current, let copy = try? tgTemporaryCopy(of: result) else { return false }
                let candidate = TGStorySource(file: copy)
                guard let image = await Self.image(copy), post.current else { return false }
                edited = candidate
                photo = image
                return true
            }
        }
        .sheet(isPresented: $trim) { timeline }
        .sheet(isPresented: $songPicker) { TGStorySongPicker(post: post, song: $song) }
        .sheet(item: $editing) { area in
            TGStoryAreaForm(store: store, area: area, remove: areas.contains(where: { $0.id == area.id })
                            ? { areas.removeAll { $0.id == area.id } } : nil) { value in
                if let index = areas.firstIndex(where: { $0.id == value.id }) { areas[index] = value }
                else { areas.append(value) }
            }
        }
    }

    private func preview(_ size: CGSize) -> some View {
        ZStack {
            Color.white.opacity(0.09)
            if let player { VideoPlayer(player: player) }
            else if let photo { Image(uiImage: photo).resizable().scaledToFit() }
            else if failed {
                Text(store.t("Only photos and videos can be used in a story."))
                    .multilineTextAlignment(.center).padding()
            } else { ProgressView() }
            ForEach($areas) { $area in
                TGStoryAreaBadge(area: $area, size: size) { editing = area }
            }
            if let song {
                VStack {
                    Label(song.title, systemImage: "music.note").font(.caption.bold()).lineLimit(1)
                        .padding(8).background(.black.opacity(0.68), in: Capsule())
                    Spacer()
                }.padding(12).allowsHitTesting(false)
            }
        }
    }

    private var tools: some View {
        HStack(spacing: 12) {
            if photo != nil {
                tool("slider.horizontal.3", "Editar") { photoEditor = true }
            }
            if let player {
                tool("timeline.selection", "Trim video") { player.pause(); trim = true }
                tool(muted ? "speaker.slash.fill" : "speaker.wave.2", "Mute video") {
                    muted.toggle()
                    player.isMuted = muted
                }.accessibilityAddTraits(muted ? .isSelected : [])
            }
            Menu {
                ForEach(TGStoryArea.Kind.allCases) { kind in
                    Button { editing = TGStoryArea(kind: kind) } label: { Label(store.t(kind.label), systemImage: kind.icon) }
                        .disabled(!canAdd(kind))
                }
            } label: { Image(systemName: "plus.square.on.square").frame(width: 44, height: 44) }
            .accessibilityLabel(store.t("Story elements"))
            tool(song == nil ? "music.note" : "music.note.list", "Add music") { songPicker = true }
        }
        .font(.title3)
    }

    private func canAdd(_ kind: TGStoryArea.Kind) -> Bool {
        guard areas.count < 32 else { return false }
        switch kind {
        case .link: return post.details?["links"]?.bool == true
        case .reaction: return areas.filter { $0.kind == .reaction }.count < (post.details?["reactions"]?.int ?? 0)
        default: return true
        }
    }

    private func tool(_ symbol: String, _ key: String, _ action: @escaping () -> Void) -> some View {
        Button(action: action) { Image(systemName: symbol).frame(width: 44, height: 44) }
            .accessibilityLabel(store.t(key))
    }

    private var timeline: some View {
        NavigationStack {
            Form {
                if let player { VideoPlayer(player: player).frame(height: 190) }
                if duration > 0.2 {
                    slider("Start time", $start, 0...max(0.01, end - 0.1))
                    slider("End time", $end, min(duration - 0.01, start + 0.1)...duration)
                    slider("Video cover", $cover, start...min(end, start + 60))
                }
                if parts > 1 { Text(String(format: store.t("Split into %d stories"), parts)) }
            }
            .navigationTitle(store.t("Trim video"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button(store.t("Done")) { trim = false } } }
        }
        .onDisappear { player?.pause(); seek(start) }
    }

    private func slider(_ label: String, _ value: Binding<Double>, _ range: ClosedRange<Double>) -> some View {
        VStack {
            LabeledContent(store.t(label), value: Duration.seconds(value.wrappedValue).formatted(.time(pattern: .minuteSecond(padMinuteToLength: 1))))
            Slider(value: value, in: range).accessibilityLabel(store.t(label))
                .onChange(of: value.wrappedValue) { _, time in
                    cover = max(start, min(end, start + 60, cover))
                    player?.currentItem?.forwardPlaybackEndTime = CMTime(seconds: end, preferredTimescale: 600)
                    player?.pause()
                    seek(time)
                }
        }
    }

    private func seek(_ seconds: Double) {
        player?.seek(to: CMTime(seconds: seconds, preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: .zero)
    }

    private var publishForm: some View {
        Form {
            if sending || sent > 0 || error != nil || review {
                Section {
                    if sending { ProgressView(store.t(video ? "Preparing video" : "Cargando...")) }
                    if sent > 0 { LabeledContent(store.t("Published parts"), value: "\(sent)/\(parts)") }
                    if let error { Text(error).foregroundStyle(.red) }
                    if review { Text(store.t("Review the published parts before trying again.")) }
                    if !sending && (sent > 0 || review) {
                        Button(store.t("Cerrar")) { dismiss() }
                    }
                }
            }
            if video && parts > 1 {
                Section {
                    Text(String(format: store.t("Split into %d stories"), parts))
                    if !available {
                        Text(store.t("There are not enough available stories for this video.")).foregroundStyle(.red)
                    }
                }
            }
            TGStoryAudience(post: post).disabled(sending || sent > 0 || review)
        }
        .navigationTitle(store.t("Stories"))
        .navigationBarTitleDisplayMode(.inline)
        .navigationBarBackButtonHidden(sending || sent > 0 || review)
        .toolbar(.visible, for: .navigationBar)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button(store.t("Publish story"), action: submit).disabled(sending || !valid)
            }
        }
    }

    private nonisolated static func image(_ file: URL) async -> UIImage? {
        await Task.detached(priority: .userInitiated) {
            guard let data = try? Data(contentsOf: file, options: .mappedIfSafe) else { return nil as UIImage? }
            return TGPhotoRender.decode(data, limit: 1920)
        }.value
    }

    private func loadMedia() async {
        if UTType(filenameExtension: file.pathExtension)?.conforms(to: .movie) == true {
            let asset = AVURLAsset(url: file)
            guard let seconds = try? await asset.load(.duration).seconds, seconds.isFinite, seconds > 0,
                  let tracks = try? await asset.loadTracks(withMediaType: .video), !tracks.isEmpty else { failed = true; return }
            guard !Task.isCancelled, post.current else { return }
            duration = seconds
            end = seconds
            player = AVPlayer(playerItem: AVPlayerItem(asset: asset))
        } else {
            photo = await Self.image(file)
            failed = photo == nil
        }
    }

    private var payload: [String: JSONValue] {
        var result = post.options
        if let song { result["music"] = song.value }
        if !areas.isEmpty { result["areas"] = .array(areas.compactMap(\.value)) }
        if !format.isEmpty && !post.caption.isEmpty {
            result["entities"] = [["type": .string(format), "offset": 0, "length": .number(Double(post.caption.utf16.count))]]
        }
        if video { result["muted"] = .bool(muted) }
        return result
    }

    private func submit() {
        guard !sending, valid else { return }
        sending = true
        error = nil
        publishTask = Task {
            defer { sending = false; publishTask = nil }
            await post.load()
            guard post.current, !Task.isCancelled, valid else { return }
            let options = payload
            let count = parts
            do {
                while sent < count {
                    try Task.checkCancellation()
                    guard post.current else { return }
                    let from = start + 60 * Double(sent), to = min(end, from + 60)
                    let temp = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
                        .appendingPathExtension(video ? "mp4" : "jpg")
                    defer { try? FileManager.default.removeItem(at: temp) }
                    let part: URL
                    var fields = options
                    if video {
                        try await TGStoryMovie.render(file, start: from, end: to, muted: muted, to: temp)
                        part = temp
                        if sent == 0 { fields["cover"] = .number(min(max(0, cover - from), max(0, to - from - 0.1))) }
                    } else if ["jpg", "jpeg", "png"].contains(file.pathExtension.lowercased()) {
                        part = file
                    } else if let photo {
                        try await Task.detached(priority: .userInitiated) {
                            guard let data = photo.jpegData(compressionQuality: 0.94) else { throw CocoaError(.fileWriteUnknown) }
                            try data.write(to: temp, options: .atomic)
                        }.value
                        part = temp
                    } else { throw CocoaError(.fileReadCorruptFile) }
                    guard post.current, !Task.isCancelled else { return }
                    guard let key = await stage(part) else {
                        error = store.toast ?? store.t("Error")
                        return
                    }
                    guard await stories.publish(key: key, caption: post.caption, audience: post.audience, options: fields) else {
                        // A lost response could hide a successful send. Do not retry an ambiguous part.
                        review = true
                        error = store.toast ?? store.t("Error")
                        return
                    }
                    sent += 1
                }
                guard post.current else { return }
                store.toast = store.t("Story published.")
                TGHaptics.success()
                Task { await stories.refresh() }
                dismiss()
            } catch {
                if !Task.isCancelled, post.current { self.error = store.t(video ? "Video processing failed." : "Error") }
            }
        }
    }
}
