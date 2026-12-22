import SwiftUI
import AVFoundation
import Combine

@available(iOS 17.0, *)
struct TGGreeting: View {
    let store: TGStore
    let chat: TGChat
    @ObservedObject var conversation: TGConversation
    @Environment(\.tgTheme) private var theme
    @State private var intro: JSONValue?
    @State private var sending = false

    private var eligible: Bool {
        conversation.historyReady && conversation.canWrite && conversation.rowsEmpty
            && conversation.threadRoot == nil && !conversation.preview && conversation.peer == chat.id
            && !chat.isSelf && chat.id > 0 && chat.kind == "user" && !store.locked
    }

    var body: some View {
        GeometryReader { geo in
            ScrollView {
                VStack(spacing: 10) {
                    if eligible, let intro {
                        let title = intro["title"]?.string ?? ""
                        let info = intro["description"]?.string ?? ""
                        let business = intro["business"]?.bool == true
                        if !title.isEmpty || !business {
                            Text(title.isEmpty ? store.t("No messages yet") : title).font(theme.font(.headline, bold: true))
                        }
                        if !info.isEmpty || (!business && intro["sticker"]?["id"]?.string != nil) {
                            Text(info.isEmpty ? store.t("Send a message or tap the sticker") : info)
                                .font(theme.font(.subheadline))
                        }
                        if let id = intro["sticker"]?["id"]?.string {
                            Button {
                                guard eligible, !sending else { return }
                                sending = true
                                Task {
                                    defer { sending = false }
                                    if eligible { _ = await conversation.sendSticker(id) }
                                }
                            } label: {
                                TGStickerImage(store: store, id: id, emoji: intro["sticker"]?["emoji"]?.string ?? "👋",
                                               side: min(156, max(80, geo.size.height * 0.45)))
                            }.disabled(sending).buttonStyle(.plain).accessibilityLabel(store.t("Send sticker"))
                        }
                    } else {
                        Text(store.t("No hay mensajes en este chat.")).font(theme.font(.subheadline))
                    }
                }
                .multilineTextAlignment(.center).foregroundStyle(theme.textStyle).padding(16)
                .background(theme.panel.opacity(0.9), in: RoundedRectangle(cornerRadius: theme.modern ? 20 : theme.buttonRadius))
                .frame(maxWidth: 310).padding(8)
                .frame(maxWidth: .infinity, minHeight: geo.size.height)
            }.scrollBounceBehavior(.basedOnSize)
        }
        .task(id: "\(chat.id)/\(store.revision)/\(eligible)") {
            intro = nil
            guard eligible, let account = store.account else { return }
            let value = try? await store.client.bound(to: account).greeting(account: .string(account), peer: .number(Double(chat.id)))
            guard !Task.isCancelled, store.account == account, eligible, value?.object != nil else { return }
            intro = value
        }
    }
}

@available(iOS 17.0, *)
struct TGProfileHighlights: View {
    @ObservedObject var model: TGProfileModel
    let profile: TGProfile
    var body: some View {
        if profile.botHasMainApp && !profile.secret {
            TGOpenBotApp(store: model.store, peer: model.peer, name: profile.name)
        }
        if let song = profile.savedMusic, song["id"]?.string != nil {
            Button { model.editor = .tab("profile_music") } label: {
                Label(song.songTitle(model.store), systemImage: "play.circle.fill")
                    .lineLimit(2).frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
            }
        }
        if profile.isSelf {
            TGAddProfileMusic(store: model.store) { await model.load() }
        }
        if profile.isSelf && profile.premium {
            Button(model.store.t("Business introduction"), systemImage: "hand.wave") { model.editor = .introduction }
                .frame(minHeight: 44)
            Button(model.store.t("Business hours"), systemImage: "clock") { model.editor = .businessHours }
                .frame(minHeight: 44).accessibilityIdentifier("business.hours")
            Button(model.store.t("Business location"), systemImage: "mappin.and.ellipse") { model.editor = .businessLocation }
                .frame(minHeight: 44).accessibilityIdentifier("business.location")
        }
    }
}

@available(iOS 17.0, *)
struct TGBusinessIntro: View {
    @ObservedObject var model: TGProfileModel
    @StateObject private var picker: TGStickerPicker
    @State private var title: String
    @State private var info: String
    @State private var sticker: String?
    @State private var busy = false
    @State private var failure: String?
    private var store: TGStore { model.store }

    init(model: TGProfileModel) {
        self.model = model
        let intro = model.profile?.businessIntro
        _title = State(initialValue: intro?["title"]?.string ?? "")
        _info = State(initialValue: intro?["description"]?.string ?? "")
        _sticker = State(initialValue: intro?["sticker"]?.string)
        _picker = StateObject(wrappedValue: TGStickerPicker(store: model.store, custom: false))
    }

    var body: some View {
        Form {
            Section {
                TextField(store.t("Title"), text: $title)
                    .onChange(of: title) { if title.count > 32 { title = String(title.prefix(32)) } }
                TextField(store.t("Description"), text: $info, axis: .vertical)
                    .onChange(of: info) { if info.count > 70 { info = String(info.prefix(70)) } }
                if let sticker {
                    TGStickerImage(store: store, id: sticker, emoji: "👋", side: 124, api: model.api)
                    Button(store.t("Remove"), role: .destructive) { self.sticker = nil }
                }
                if let failure { Text(failure).foregroundStyle(.red) }
                Button(store.t("Guardar")) { save() }
                Button(store.t("Reset"), role: .destructive) { title = ""; info = ""; sticker = nil; save() }
            }
            Section(store.t("Stickers")) {
                Menu {
                    ForEach(picker.choices.indices, id: \.self) { i in
                        Button(picker.choices[i].label(store)) { Task { await picker.choose(i) } }
                    }
                } label: { Label(store.t("Stickers"), systemImage: "face.smiling") }
                if !picker.status.isEmpty { Text(picker.status) }
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 68))]) {
                    ForEach(picker.documents, id: \.self) { doc in
                        if let id = doc.docID {
                            Button { sticker = id } label: {
                                TGStickerImage(store: store, id: id, emoji: doc.emoji, side: 64, api: model.api)
                            }.buttonStyle(.plain)
                        }
                    }
                }
            }
        }.disabled(busy).task { await picker.start() }.onDisappear { picker.stop() }
    }

    private func save() {
        guard model.current, let account = model.account, !busy else { return }
        busy = true
        Task {
            defer { busy = false }
            do {
                _ = try await model.api.businessIntro(account: .string(account), title: .string(title),
                                                       description: .string(info), sticker: sticker.map(JSONValue.string))
                guard model.current else { return }
                model.editor = nil
                await model.load()
            } catch { failure = store.failureText(error) }
        }
    }
}

private extension JSONValue {
    @available(iOS 17.0, *)
    @MainActor func songTitle(_ store: TGStore) -> String {
        let parts = [self["performer"]?.string, self["title"]?.string].compactMap { $0 }.filter { !$0.isEmpty }
        return parts.isEmpty ? store.t("Music") : parts.joined(separator: " – ")
    }
}

@available(iOS 17.0, *)
struct TGAddProfileMusic: View {
    @ObservedObject var store: TGStore
    let changed: @MainActor () async -> Void
    @State private var choosing = false

    var body: some View {
        Button { choosing = true } label: {
            Label(store.t("Add music"), systemImage: "music.note.list").frame(minHeight: 44)
        }
        .sheet(isPresented: $choosing) {
            if let account = store.account {
                TGProfileSongPicker(store: store, account: account, revision: store.revision, changed: changed)
            }
        }
        .onChange(of: store.revision) { choosing = false }
        .onChange(of: store.locked) { if store.locked { choosing = false } }
    }
}

@available(iOS 17.0, *)
private struct TGProfileSongPicker: View {
    @ObservedObject var store: TGStore
    let account: String
    let revision: Int
    let changed: @MainActor () async -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var query = ""
    @State private var request = UUID()
    @State private var rows: [JSONValue] = []
    @State private var failure: String?
    @State private var reading = true
    @State private var saving = false
    private var current: Bool { store.account == account && !store.locked && store.revision == revision }

    var body: some View {
        NavigationStack {
            List {
                if reading || saving { ProgressView() }
                if let failure {
                    Text(failure).foregroundStyle(.red)
                    Button(store.t("Reintentar")) { request = UUID() }.disabled(saving)
                } else if rows.isEmpty && !reading { Text(store.t("No results.")) }
                ForEach(rows.indices, id: \.self) { i in
                    let row = rows[i]
                    Button { add(row) } label: {
                        HStack {
                            Text(row.songTitle(store)).lineLimit(2).foregroundStyle(.primary)
                            Spacer()
                            Label(store.t("Add to profile"), systemImage: "plus.circle").labelStyle(.iconOnly)
                        }.frame(minHeight: 44)
                    }.disabled(saving || reading)
                }
            }
            .navigationTitle(store.t("Add music"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) {
                Button(store.t("Cerrar")) { dismiss() }.disabled(saving)
            } }
            .searchable(text: $query, prompt: store.t("Search music in your chats"))
            .onSubmit(of: .search) { if !saving { request = UUID() } }
            .onChange(of: query) { if query.isEmpty && !saving { request = UUID() } }
        }
        .interactiveDismissDisabled(saving)
        .task(id: request) {
            guard current else { return }
            reading = true
            failure = nil
            rows = []
            defer { if !Task.isCancelled { reading = false } }
            do {
                let songs = try await store.client.bound(to: account).call("profile_music_search",
                    ["account": .string(account), "query": .string(String(query.prefix(160)))])
                guard !Task.isCancelled, current else { return }
                rows = songs.array ?? []
            } catch { if !Task.isCancelled && current { failure = store.failureText(error) } }
        }
    }

    private func add(_ row: JSONValue) {
        guard current, !saving, let message = row["message"]?.int, let peer = row["peer"],
              let expected = row["id"] else { return }
        saving = true
        failure = nil
        Task {
            defer { saving = false }
            do {
                _ = try await store.client.bound(to: account).call("profile_music_save",
                    ["account": .string(account), "id": .string(String(message)), "peer": peer, "expected": expected])
                guard current else { return }
                dismiss()
                store.toast = store.t("Saved.")
                await changed()
            } catch { if current { failure = store.failureText(error) } }
        }
    }
}

@available(iOS 17.0, *)
struct TGProfileMusic: View {
    @ObservedObject var model: TGProfileModel
    let classic: Bool
    @ObservedObject private var store: TGStore
    @State private var rows: [JSONValue] = []
    @State private var index = 0
    @State private var next: JSONValue? = 0
    @State private var saved: Set<String>?
    @State private var player = AVPlayer()
    @State private var generation = UUID()
    @State private var playing = false
    @State private var elapsed = 0.0
    @State private var loop = false
    @State private var random = false
    @State private var reading = false
    @State private var saving = false
    @State private var failure: String?
    @Environment(\.tgTheme) private var theme

    init(model: TGProfileModel, classic: Bool) {
        self.model = model
        self.classic = classic
        self.store = model.store
    }

    var body: some View {
        Group {
            if classic { contents.padding(12) }
            else { ScrollView { contents.padding() } }
        }
        .task {
            guard model.current, let account = model.account else { return }
            if rows.isEmpty { await load() }
            guard model.current, !Task.isCancelled, model.profile?.isSelf != true else { return }
            let ids = try? await model.api.profileMusicIds(account: .string(account))
            if model.current && !Task.isCancelled { saved = Set(ids?.array?.compactMap(\.string) ?? []) }
        }
        .task(id: playing) {
            while playing && !Task.isCancelled {
                try? await Task.sleep(for: .milliseconds(350))
                guard !Task.isCancelled, model.current else { return }
                if player.currentItem?.status == .failed {
                    failure = store.t("Media unavailable.")
                    stop()
                } else if player.currentTime().seconds.isFinite {
                    elapsed = player.currentTime().seconds
                }
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVPlayerItem.didPlayToEndTimeNotification)) { event in
            guard playing, let item = event.object as? AVPlayerItem, item === player.currentItem, model.current else { return }
            if loop { play(index) } else { advance(1) }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification).receive(on: RunLoop.main)) { note in
            if let raw = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
               AVAudioSession.InterruptionType(rawValue: raw) == .began { pause() }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.routeChangeNotification).receive(on: RunLoop.main)) { note in
            if let raw = note.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt,
               AVAudioSession.RouteChangeReason(rawValue: raw) == .oldDeviceUnavailable { pause() }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVPlayerItem.failedToPlayToEndTimeNotification).receive(on: RunLoop.main)) { event in
            guard let item = event.object as? AVPlayerItem, item === player.currentItem else { return }
            failure = store.t("Media unavailable.")
            stop()
        }
        .onChange(of: model.current) { if !model.current { stop() } }
        .onDisappear { stop() }
    }

    private var contents: some View {
        VStack(spacing: 14) {
            if model.profile?.isSelf == true {
                TGAddProfileMusic(store: store) { await refresh() }.disabled(reading || saving)
            }
            if rows.indices.contains(index) { controls(rows[index]) }
            if let failure { Text(failure).foregroundStyle(theme.danger) }
            if rows.isEmpty && !reading && next == nil { Text(store.t("No results.")) }
            ForEach(rows.indices, id: \.self) { i in
                let row = rows[i]
                if let id = row["id"]?.string {
                    HStack {
                        Button { play(i) } label: {
                            Label(row.songTitle(store), systemImage: i == index && playing ? "waveform" : "music.note")
                                .lineLimit(2).frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                        }.buttonStyle(.plain)
                        Text(time(Double(row["duration"]?.int ?? 0))).font(.caption.monospacedDigit())
                        if let remove = action(id) {
                            Button { change(id, remove) } label: {
                                Image(systemName: remove ? "minus.circle" : "plus.circle").frame(width: 44, height: 44)
                            }.accessibilityLabel(store.t(remove ? "Remove from profile" : "Add to profile")).disabled(saving || reading)
                        }
                    }
                    Divider()
                }
            }
            if reading { ProgressView() }
            else if next != nil { Button(store.t(failure == nil ? "More" : "Reintentar")) { Task { await load() } } }
        }
    }

    private func controls(_ song: JSONValue) -> some View {
        let length = max(1, Double(song["duration"]?.int ?? 0))
        return VStack(spacing: 8) {
            Image(systemName: "music.note").font(.system(size: 60)).frame(width: 120, height: 120)
                .background(theme.controlStrong.opacity(0.12), in: RoundedRectangle(cornerRadius: 18))
            Text(song.songTitle(store)).font(.headline).multilineTextAlignment(.center)
            Slider(value: Binding(get: { min(length, max(0, elapsed)) }, set: {
                elapsed = $0
                player.seek(to: CMTime(seconds: $0, preferredTimescale: 600))
            }), in: 0...length).disabled(player.currentItem == nil).accessibilityLabel(store.t("Music"))
            HStack { Text(time(elapsed)); Spacer(); Text("−" + time(max(0, length - elapsed))) }.font(.caption.monospacedDigit())
            HStack(spacing: 0) {
                Button { random.toggle() } label: { Image(systemName: "shuffle").opacity(random ? 1 : 0.45) }
                    .accessibilityLabel(store.t("Shuffle"))
                Button { advance(-1) } label: { Image(systemName: "backward.end.fill") }
                    .accessibilityLabel(store.t("Previous"))
                Button {
                    if playing { pause() }
                    else if player.currentItem != nil { resume() }
                    else { play(index) }
                } label: { Image(systemName: playing ? "pause.fill" : "play.fill").font(.title) }
                    .accessibilityLabel(store.t(playing ? "Pause" : "Play"))
                Button { advance(1) } label: { Image(systemName: "forward.end.fill") }
                    .accessibilityLabel(store.t("Next"))
                Button { loop.toggle() } label: { Image(systemName: "repeat.1").opacity(loop ? 1 : 0.45) }
                    .accessibilityLabel(store.t("Repeat"))
            }.buttonStyle(.borderless).controlSize(.large).font(.title3).frame(minHeight: 48)
            if let id = song["id"]?.string, let remove = action(id) {
                Button(store.t(remove ? "Remove from profile" : "Add to profile")) {
                    change(id, remove)
                }.disabled(saving || reading)
            }
        }
    }

    private func time(_ seconds: Double) -> String { String(format: "%d:%02d", Int(seconds) / 60, Int(seconds) % 60) }

    private func action(_ id: String) -> Bool? {
        model.profile?.isSelf == true ? true : saved?.contains(id)
    }

    private func resume() {
        guard model.current, player.currentItem != nil else { return }
        if !playing { TGAudioRoute.claim(.default) }
        player.play()
        playing = true
    }

    private func pause() {
        generation = UUID()
        player.pause()
        if playing { TGAudioRoute.release() }
        playing = false
    }

    private func stop() {
        pause()
        player.replaceCurrentItem(with: nil)
        elapsed = 0
    }

    private func play(_ position: Int) {
        guard model.current, let account = model.account, rows.indices.contains(position),
              let id = rows[position]["id"]?.string else { return }
        failure = nil
        index = position
        elapsed = 0
        let url = model.api.resource("/profile-music", ["id": id, "account": account])
        generation = UUID()
        player.replaceCurrentItem(with: AVPlayerItem(url: url))
        resume()
    }

    private func advance(_ direction: Int) {
        if random && rows.count > 1 {
            play((index + Int.random(in: 1..<rows.count)) % rows.count)
        } else if rows.indices.contains(index + direction) { play(index + direction) }
        else if direction == 1 && next != nil {
            guard !reading else { return }
            let previous = generation
            Task {
                await load()
                guard previous == generation, model.current else { return }
                if rows.indices.contains(index + 1) { play(index + 1) }
                else { stop() }
            }
        } else { stop() }
    }

    private func load() async {
        guard !reading, model.current, let cursor = next else { return }
        reading = true
        failure = nil
        defer { reading = false }
        do {
            let result = try await model.api.profileTab(peer: model.number, kind: "profile_music", offset: cursor)
            guard model.current, !Task.isCancelled else { return }
            rows += result["items"]?.array ?? []
            next = result["next"] == cursor || result["next"] == .null ? nil : result["next"]
        } catch { failure = store.failureText(error) }
    }

    private func refresh() async {
        stop()
        rows = []
        index = 0
        next = 0
        await load()
        await model.load()
    }

    private func change(_ id: String, _ remove: Bool) {
        guard model.current, let account = model.account, !saving else { return }
        saving = true
        Task {
            defer { saving = false }
            do {
                _ = try await model.api.profileMusicSave(account: .string(account), id: .string(id), remove: .bool(remove))
                guard model.current else { return }
                if remove { saved?.remove(id) } else { saved?.insert(id) }
                if model.profile?.isSelf == true { await refresh() }
            } catch { failure = store.failureText(error) }
        }
    }
}
