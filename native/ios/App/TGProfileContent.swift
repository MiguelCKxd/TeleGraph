import SwiftUI
import AVFoundation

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
                .multilineTextAlignment(.center).foregroundStyle(theme.text).padding(16)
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
        if profile.isSelf && profile.premium {
            Button(model.store.t("Business introduction"), systemImage: "hand.wave") { model.editor = .introduction }
                .frame(minHeight: 44)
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
struct TGProfileMusic: View {
    @ObservedObject var model: TGProfileModel
    let classic: Bool
    @ObservedObject private var store: TGStore
    @State private var rows: [JSONValue] = []
    @State private var index = 0
    @State private var next: JSONValue? = 0
    @State private var saved: Set<String>?
    @State private var player = AVPlayer()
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
            if let ids = try? await model.api.profileMusicIds(account: .string(account)), model.current {
                saved = Set(ids.array?.compactMap(\.string) ?? [])
            }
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
            guard let item = event.object as? AVPlayerItem, item === player.currentItem, model.current else { return }
            if loop { play(index) } else { advance(1) }
        }
        .onChange(of: model.current) { if !model.current { stop() } }
        .onDisappear { stop() }
    }

    private var contents: some View {
        VStack(spacing: 14) {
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
                        if let saved {
                            let remove = saved.contains(id)
                            Button { change(id, remove) } label: {
                                Image(systemName: remove ? "minus.circle" : "plus.circle").frame(width: 44, height: 44)
                            }.accessibilityLabel(store.t(remove ? "Remove from profile" : "Add to profile")).disabled(saving)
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
                    if playing { player.pause(); playing = false }
                    else if player.currentItem != nil { player.play(); playing = true }
                    else { play(index) }
                } label: { Image(systemName: playing ? "pause.fill" : "play.fill").font(.title) }
                    .accessibilityLabel(store.t(playing ? "Pause" : "Play"))
                Button { advance(1) } label: { Image(systemName: "forward.end.fill") }
                    .accessibilityLabel(store.t("Next"))
                Button { loop.toggle() } label: { Image(systemName: "repeat.1").opacity(loop ? 1 : 0.45) }
                    .accessibilityLabel(store.t("Repeat"))
            }.buttonStyle(.borderless).controlSize(.large).font(.title3).frame(minHeight: 48)
        }
    }

    private func time(_ seconds: Double) -> String { String(format: "%d:%02d", Int(seconds) / 60, Int(seconds) % 60) }

    private func stop() {
        player.pause()
        player.replaceCurrentItem(with: nil)
        playing = false
        elapsed = 0
    }

    private func play(_ position: Int) {
        guard model.current, let account = model.account, rows.indices.contains(position),
              let id = rows[position]["id"]?.string else { return }
        failure = nil
        index = position
        elapsed = 0
        let url = model.api.resource("/profile-music", ["id": id, "account": account])
        player.replaceCurrentItem(with: AVPlayerItem(url: url))
        player.play()
        playing = true
    }

    private func advance(_ direction: Int) {
        if random && rows.count > 1 {
            play((index + Int.random(in: 1..<rows.count)) % rows.count)
        } else if rows.indices.contains(index + direction) { play(index + direction) }
        else if direction == 1 && next != nil {
            let previous = index
            Task {
                await load()
                if previous == index && rows.indices.contains(index + 1) { play(index + 1) }
                else if previous == index { stop() }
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

    private func change(_ id: String, _ remove: Bool) {
        guard model.current, let account = model.account, !saving else { return }
        saving = true
        Task {
            defer { saving = false }
            do {
                _ = try await model.api.profileMusicSave(account: .string(account), id: .string(id), remove: .bool(remove))
                guard model.current else { return }
                if remove { saved?.remove(id) } else { saved?.insert(id) }
                if model.profile?.isSelf == true {
                    stop()
                    rows = []
                    index = 0
                    next = 0
                    await load()
                    await model.load()
                }
            } catch { failure = store.failureText(error) }
        }
    }
}
