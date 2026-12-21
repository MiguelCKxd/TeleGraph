import SwiftUI
import AVFoundation
import UniformTypeIdentifiers

/// Telegram measures business times in minutes of a local week starting Monday.
/// A late Sunday shift may end on the following Monday. Preserve those endpoints
/// and split longer runs only for display. The server coalesces touching ranges.
struct TGBusinessInterval: Identifiable, Hashable, Sendable {
    let id = UUID()
    let day: Int
    var start: Int
    var end: Int
    var nextDay: Bool { end >= 1440 }
    var valid: Bool { (0..<1440).contains(start) && start < end && end <= 2880 }
    var encoded: JSONValue { [.number(Double(day * 1440 + start)), .number(Double(day * 1440 + end))] }

    static func decode(_ ranges: JSONValue?) -> [Self] {
        var result: [Self] = []
        for row in ranges?.array ?? [] {
            guard let from = row[0]?.int, let to = row[1]?.int, from >= 0, from <= 10080, to > from, to <= 11520 else { continue }
            var lower = Int(from)
            while lower < Int(to) {
                let day = lower / 1440
                let base = day * 1440
                let upper = Int(to) - lower > 1440 ? base + 1440 : Int(to)
                result.append(Self(day: day % 7, start: lower - base, end: upper - base))
                lower = upper
            }
        }
        return result
    }
}

/// Python validates the trimmed address in Unicode code points. A family
/// emoji or combined accent may contain more than one such point.
enum TGBusinessAddress {
    static func tooLong(_ trimmed: String) -> Bool { trimmed.unicodeScalars.count > 96 }
}

private struct TGBusinessZone: Identifiable {
    let id: String
    let label: String
    init?(_ value: JSONValue) {
        guard let id = value["id"]?.string, !id.isEmpty else { return nil }
        self.id = id
        let offset = max(-86400, min(86400, Int(value["offset"]?.int ?? 0)))
        let zone = String(format: "UTC%@%02d:%02d", offset < 0 ? "−" : "+", abs(offset) / 3600, abs(offset) / 60 % 60)
        label = (value["name"]?.string ?? id) + " · " + zone
    }
}

@available(iOS 17.0, *)
struct TGBusinessEditor: View {
    @ObservedObject var model: TGProfileModel
    let location: Bool
    @State private var zones: [TGBusinessZone] = []
    @State private var zone = ""
    @State private var intervals: [TGBusinessInterval] = []
    @State private var address = ""
    @State private var coordinates = false
    @State private var latitude = ""
    @State private var longitude = ""
    @State private var loaded = false
    @State private var editingExisting = false
    @State private var removing = false
    @State private var busy = false
    @State private var allowed = false
    @State private var issue: String?
    @State private var reload = 0

    private var store: TGStore { model.store }
    private var prompt: String { store.t(location ? "Remove business location" : "Remove business hours") }
    private var cleanAddress: String { address.trimmingCharacters(in: .whitespacesAndNewlines) }
    private func number(_ string: String) -> Double? {
        Double(string.trimmingCharacters(in: .whitespacesAndNewlines).replacingOccurrences(of: ",", with: "."))
    }
    private var coordinatesValid: Bool {
        guard coordinates else { return true }
        guard let lat = number(latitude), let lon = number(longitude) else { return false }
        return (-90...90).contains(lat) && (-180...180).contains(lon)
    }
    private var canSave: Bool {
        if location { return !cleanAddress.isEmpty && !TGBusinessAddress.tooLong(cleanAddress) && coordinatesValid }
        return !zone.isEmpty && !intervals.isEmpty && intervals.allSatisfy(\.valid)
    }
    private var days: [String] {
        var calendar = Calendar(identifier: .gregorian)
        calendar.locale = TGJoined.locale(store.language)
        let labels = calendar.standaloneWeekdaySymbols
        return (0...6).map { labels[($0 + 1) % 7] }
    }

    var body: some View {
        Form {
            if let issue {
                Section {
                    Text(issue).foregroundStyle(.secondary)
                    if !loaded { Button(store.t("Retry")) { reload &+= 1 } }
                }
            }
            if loaded {
                if allowed {
                    if location { locationFields } else { hoursFields }
                    if editingExisting {
                        Button(prompt, role: .destructive) { removing = true }
                    }
                } else {
                    Text(store.t("Telegram Business is unavailable for this account."))
                }
            } else if issue == nil {
                ProgressView().frame(maxWidth: .infinity)
            }
        }
        .disabled(busy)
        .toolbar {
            if allowed {
                ToolbarItem(placement: .confirmationAction) {
                    if busy { ProgressView() } else {
                        Button(store.t("Guardar")) { save(clear: false) }
                            .disabled(!canSave)
                            .accessibilityIdentifier("business.save")
                    }
                }
            }
        }
        .confirmationDialog(prompt, isPresented: $removing, titleVisibility: .visible) {
            Button(store.t("Eliminar"), role: .destructive) { save(clear: true) }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .interactiveDismissDisabled(busy)
        .task(id: reload) { await load() }
    }

    @ViewBuilder private var locationFields: some View {
        Section {
            let hint = store.t("Address (up to 96 characters)")
            TextField(hint, text: $address, axis: .vertical)
                .lineLimit(1...4).accessibilityIdentifier("business.address")
            if TGBusinessAddress.tooLong(cleanAddress) {
                Label(hint, systemImage: "exclamationmark.triangle")
                    .font(.footnote).foregroundStyle(.secondary)
                    .accessibilityIdentifier("business.address.limit")
            }
            Toggle(store.t("Include coordinates"), isOn: $coordinates)
            if coordinates {
                TextField(store.t("Latitude"), text: $latitude).keyboardType(.numbersAndPunctuation)
                TextField(store.t("Longitude"), text: $longitude).keyboardType(.numbersAndPunctuation)
                if !coordinatesValid { Text(store.t("Enter valid coordinates.")).foregroundStyle(.secondary) }
            }
        }
    }

    @ViewBuilder private var hoursFields: some View {
        Section {
            Picker(store.t("Time zone"), selection: $zone) {
                if !zones.contains(where: { $0.id == zone }) { Text(zone).tag(zone) }
                ForEach(zones) { item in Text(item.label).tag(item.id) }
            }
            .pickerStyle(.navigationLink)
            if !intervals.allSatisfy(\.valid) {
                Text(store.t("Check the opening and closing times.")).foregroundStyle(.secondary)
            }
        }
        let labels = days
        ForEach(0..<7, id: \.self) { day in
            Section(labels[day]) {
                ForEach($intervals) { $interval in
                    if interval.day == day {
                        let key = interval.id
                        TGBusinessTimeRow(store: store, interval: $interval) {
                            intervals.removeAll { $0.id == key }
                        }
                    }
                }
                Button { intervals.append(TGBusinessInterval(day: day, start: 540, end: 1020)) } label: {
                    Label(store.t("Add interval"), systemImage: "plus.circle")
                }
                .accessibilityIdentifier("business.add.\(day)")
                if !intervals.contains(where: { $0.day == day }) {
                    Button(store.t("Open 24 hours")) {
                        intervals.append(TGBusinessInterval(day: day, start: 0, end: 1440))
                    }
                }
            }
        }
    }

    private func load() async {
        guard let account = model.account, model.current else { return }
        issue = nil
        do {
            let response = try await model.api.businessInfo(account: .string(account))
            guard model.current, !Task.isCancelled else { return }
            allowed = response["allowed"]?.bool == true
            var seen = Set<String>()
            zones = (response["zones"]?.array ?? []).compactMap(TGBusinessZone.init).filter { seen.insert($0.id).inserted }
            zone = response["timezone"]?.string ?? ""
            if zone.isEmpty {
                zone = zones.first { $0.id == TimeZone.current.identifier }?.id ?? zones.first?.id ?? TimeZone.current.identifier
            }
            intervals = TGBusinessInterval.decode(response["hours"])
            address = response["address"]?.string ?? ""
            if let lat = response["lat"]?.double, let lon = response["lon"]?.double {
                coordinates = true
                latitude = String(lat)
                longitude = String(lon)
            }
            editingExisting = location ? !address.isEmpty : !intervals.isEmpty
            loaded = true
        } catch { if model.current { issue = store.failureText(error) } }
    }

    private func save(clear: Bool) {
        guard !busy, model.current, allowed, clear || canSave, let account = model.account else { return }
        busy = true
        issue = nil
        Task {
            defer { busy = false }
            do {
                if location {
                    let lat = !clear && coordinates ? number(latitude).map(JSONValue.number) : nil
                    let lon = !clear && coordinates ? number(longitude).map(JSONValue.number) : nil
                    _ = try await model.api.businessLocation(account: .string(account), address: .string(clear ? "" : cleanAddress),
                                                            lat: lat, lon: lon)
                } else {
                    let sorted = intervals.sorted { ($0.day, $0.start) < ($1.day, $1.start) }
                    _ = try await model.api.businessHours(account: .string(account), timezone: .string(zone),
                                                         hours: .array(clear ? [] : sorted.map(\.encoded)))
                }
                guard model.current else { return }
                model.editor = nil
                store.toast = store.t("Saved.")
                await model.load()
            } catch { if model.current { issue = store.failureText(error) } }
        }
    }
}

@available(iOS 17.0, *)
private struct TGBusinessTimeRow: View {
    let store: TGStore
    @Binding var interval: TGBusinessInterval
    let remove: () -> Void

    /// A neutral 24-hour day prevents device DST and the selected business
    /// timezone from changing wall-clock hours during editing.
    private func time(_ start: Bool) -> Binding<Date> {
        Binding {
            Date(timeIntervalSinceReferenceDate: Double((start ? interval.start : interval.end) % 1440) * 60)
        } set: { date in
            let minutes = ((Int(date.timeIntervalSinceReferenceDate) / 60) % 1440 + 1440) % 1440
            if start { interval.start = minutes }
            else { interval.end = minutes + (interval.nextDay ? 1440 : 0) }
        }
    }

    var body: some View {
        VStack {
            DatePicker(store.t("Opening time"), selection: time(true), displayedComponents: .hourAndMinute)
            DatePicker(store.t("Closing time"), selection: time(false), displayedComponents: .hourAndMinute)
            HStack {
                Toggle(store.t("Next day"), isOn: Binding(get: { interval.nextDay }, set: {
                    interval.end = interval.end % 1440 + ($0 ? 1440 : 0)
                }))
                Button(role: .destructive, action: remove) {
                    Image(systemName: "minus.circle").frame(width: 44, height: 44)
                }
                .accessibilityLabel(store.t("Eliminar"))
                .buttonStyle(.borderless)
            }
        }
        .environment(\.timeZone, TimeZone(secondsFromGMT: 0) ?? .gmt)
    }
}

/// The same tone catalogue is used for chats, stories, exceptions and reactions.
/// Selecting a sound changes the form draft only. The form commits on Save.
@available(iOS 17.0, *)
struct TGToneButton: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    let current: String?
    @Binding var selection: String
    @Binding var tones: [TGRingtone]?
    @State private var opened = false

    var body: some View {
        Button { opened = true } label: {
            Label(store.t("Telegram sounds"), systemImage: "bell.and.waves.left.and.right")
                .font(modern ? .body : .body.monospaced())
                .frame(minHeight: 44)
                .contentShape(Rectangle())
        }
        .onChange(of: tones) { _, items in
            if selection.hasPrefix("ringtone:"), let items, !items.contains(where: { $0.id == selection }) {
                selection = ""
            }
        }
        .sheet(isPresented: $opened) {
            TGToneLibrary(store: store, modern: modern, close: { opened = false },
                          selected: selection.isEmpty ? current : selection,
                          choose: { selection = $0 == current ? "" : $0 },
                          updated: { tones = $0 })
        }
    }
}

@available(iOS 17.0, *)
struct TGToneLibrary: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    let close: () -> Void
    var selected: String?
    var choose: ((String) -> Void)?
    var updated: (([TGRingtone]) -> Void)?
    @State private var items: [TGRingtone] = []
    @State private var maximumSize = 0
    @State private var maximumDuration = 0
    @State private var maximumCount = 0
    @State private var loaded = false
    @State private var busy = false
    @State private var importing = false
    @State private var deleting: TGRingtone?
    @State private var playing: String?
    @State private var issue: String?
    @State private var reload = 0
    @State private var session: Int?

    private var full: Bool { maximumCount > 0 && items.count >= maximumCount }
    private var current: Bool { store.revision == session && !store.locked && !Task.isCancelled }

    var body: some View {
        NavigationStack {
            List {
                if let issue {
                    Section {
                        Text(issue).foregroundStyle(.secondary)
                        if !loaded { Button(store.t("Retry")) { reload &+= 1 } }
                    }
                }
                if loaded {
                    Section {
                        Button { playing = nil; importing = true } label: {
                            Label(store.t("Add sound"), systemImage: "plus.circle")
                        }
                        .disabled(full || maximumSize <= 0)
                        .accessibilityIdentifier("tone.add")
                    } footer: {
                        Text(store.t("Your system may use its own sound for some notifications."))
                        if full { Text(store.t("Sound limit reached.")) }
                        if maximumSize > 0 {
                            Text(store.t("Maximum size") + " · " +
                                ByteCountFormatter.string(fromByteCount: Int64(maximumSize), countStyle: .file))
                        }
                        if maximumDuration > 0 {
                            Text(store.t("Maximum duration") + " · \(maximumDuration) s")
                        }
                    }
                    ForEach(items, id: \.id) { tone in
                        toneRow(tone)
                    }
                }
            }
            .font(modern ? .body : .body.monospaced())
            .disabled(busy)
            .overlay { if busy { ProgressView() } }
            .navigationTitle(store.t("Telegram sounds"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Close"), action: close).disabled(busy)
                }
            }
            .confirmationDialog(store.t("Remove this sound from your account?"),
                                isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }),
                                titleVisibility: .visible, presenting: deleting) { tone in
                Button(store.t("Remove"), role: .destructive) { change(remove: tone.id) }
                Button(store.t("Cancelar"), role: .cancel) {}
            } message: { tone in Text(tone.title) }
            .fileImporter(isPresented: $importing, allowedContentTypes: ["mp3", "m4a", "wav", "ogg", "oga", "opus"].compactMap {
                UTType(filenameExtension: $0)
            }) { result in
                switch result {
                case .success(let url): change(upload: url)
                case .failure(let error): issue = store.failureText(error)
                }
            }
        }
        .interactiveDismissDisabled(busy)
        .onChange(of: store.revision) { _, _ in playing = nil; close() }
        .onDisappear { playing = nil }
        .task(id: reload) {
            session = store.revision
            busy = true
            issue = nil
            defer { busy = false }
            do { try await load() } catch { if current { issue = store.failureText(error) } }
        }
        .task(id: playing) {
            if let id = playing { await preview(id) }
        }
    }

    private func toneRow(_ tone: TGRingtone) -> some View {
        let active = playing == tone.id
        return HStack {
            Button {
                if let choose { playing = nil; choose(tone.id); close() }
                else { playing = active ? nil : tone.id }
            } label: {
                HStack {
                    Text(tone.title).foregroundStyle(.primary)
                    Spacer()
                    if selected == tone.id { Image(systemName: "checkmark") }
                }
                .contentShape(Rectangle())
            }
            .accessibilityIdentifier("tone.select.\(tone.id)")
            .accessibilityAddTraits(selected == tone.id ? .isSelected : [])
            Button { playing = active ? nil : tone.id } label: {
                Image(systemName: active ? "stop.fill" : "play.fill").frame(width: 44, height: 44)
            }
            .accessibilityLabel(store.t(active ? "Stop playback" : "Play sound"))
            .accessibilityIdentifier("tone.play.\(tone.id)")
        }
        .buttonStyle(.borderless)
        .swipeActions { removeButton(tone) }
        .contextMenu { removeButton(tone) }
    }

    private func removeButton(_ tone: TGRingtone) -> some View {
        Button(role: .destructive) {
            playing = nil
            deleting = tone
        } label: {
            Label(store.t("Remove"), systemImage: "trash")
        }
    }

    private func load() async throws {
        guard current, let account = store.account else { return }
        let value = try await store.client.bound(to: account).toneLibrary(account: .string(account))
        guard current, store.account == account else { return }
        maximumSize = Int(value["max_size"]?.int ?? 0)
        maximumDuration = Int(value["max_duration"]?.int ?? 0)
        maximumCount = Int(value["max_count"]?.int ?? 0)
        var seen = Set<String>()
        items = (value["items"]?.array ?? []).compactMap { item in
            guard let id = item["id"]?.string, id.hasPrefix("ringtone:"), seen.insert(id).inserted else { return nil }
            return TGRingtone(id: id, title: item["title"]?.string ?? store.t("Sound"))
        }
        loaded = true
        updated?(items)
    }

    private func preview(_ tone: String) async {
        guard current, let account = store.account else { return }
        defer { if !Task.isCancelled, playing == tone { playing = nil } }
        do {
            issue = nil
            let result = try await store.client.bound(to: account).tonePreview(account: .string(account), tone: .string(tone))
            guard current, store.account == account, playing == tone else { return }
            guard let data = Data(base64Encoded: result["base64"]?.string ?? "") else { throw CocoaError(.fileReadCorruptFile) }
            let player = try AVAudioPlayer(data: data)
            TGAudioRoute.claim(.default)
            defer { player.stop(); TGAudioRoute.release() }
            guard player.play() else { throw CocoaError(.fileReadCorruptFile) }
            while player.isPlaying && playing == tone && current {
                try await Task.sleep(for: .milliseconds(100))
            }
        } catch { if current, playing == tone { issue = store.failureText(error) } }
    }

    private func change(remove tone: String? = nil, upload url: URL? = nil) {
        guard !busy, current, let account = store.account else { return }
        busy = true
        playing = nil
        issue = nil
        Task {
            defer { busy = false }
            let api = store.client.bound(to: account)
            do {
                guard current, store.account == account else { return }
                if let tone {
                    try await api.toneChange(account: .string(account), action: .string("remove"), tone: .string(tone))
                    items.removeAll { $0.id == tone }
                    if current { updated?(items) }
                } else if let url {
                    let limit = maximumSize
                    let encoded = try await Task.detached(priority: .userInitiated) {
                        try TGToneFile.read(url, limit: limit)
                    }.value
                    guard current, store.account == account else { return }
                    guard let encoded else { issue = store.t("Choose a shorter or smaller audio file."); return }
                    try await api.toneChange(account: .string(account), action: .string("upload"),
                                             filename: .string(url.lastPathComponent), data: .string(encoded))
                }
                try await load()
            } catch { if current { issue = store.failureText(error) } }
        }
    }
}

/// A security-scoped document may still be remote. Never read an entire song
/// into memory just to decide whether it fits the account's ringtone limit.
enum TGToneFile {
    static func read(_ url: URL, limit: Int) throws -> String? {
        guard limit > 0, limit < Int.max else { return nil }
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        let file = try FileHandle(forReadingFrom: url)
        defer { try? file.close() }
        guard let data = try file.read(upToCount: limit + 1), !data.isEmpty, data.count <= limit else { return nil }
        return data.base64EncodedString()
    }
}

/// The local notification bridge calls these class methods from its worker.
/// Only an opaque SHA-256(account + ":" + tone) hex key crosses the bridge.
/// A nil filename leaves notification delivery on the system's normal path.
@objc(TGNotificationTone)
public final class TGNotificationTone: NSObject {
    private static let writes = NSLock()

    private static var directory: URL? {
        FileManager.default.urls(for: .libraryDirectory, in: .userDomainMask).first?
            .appendingPathComponent("Sounds", isDirectory: true)
    }

    @objc(filename:)
    public static func filename(_ key: String) -> String? {
        guard let directory, let url = destination(key, in: directory),
              let info = try? url.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey]),
              info.isRegularFile == true, info.isSymbolicLink != true, (info.fileSize ?? 0) > 0 else { return nil }
        return url.lastPathComponent
    }

    @objc(install:data:)
    public static func install(_ key: String, data: Data) -> String? {
        guard !Thread.isMainThread, let directory else { return nil }
        writes.lock()
        defer { writes.unlock() }
        return try? convert(key, data: data, in: directory)
    }

    @objc(remove:)
    public static func remove(_ key: String) {
        guard let directory, let url = destination(key, in: directory) else { return }
        writes.lock()
        defer { writes.unlock() }
        try? FileManager.default.removeItem(at: url)
    }

    private static func destination(_ key: String, in directory: URL) -> URL? {
        guard key.utf8.count == 64, key.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }) else { return nil }
        return directory.appendingPathComponent("tg-\(key).caf")
    }

    /// Convert in a private temporary directory. Installation is atomic so that
    /// simultaneous deliveries cannot race against a half-written audio file.
    static func convert(_ key: String, data: Data, in directory: URL) throws -> String? {
        guard let output = destination(key, in: directory), (12...2_000_000).contains(data.count) else { return nil }
        let manager = FileManager.default
        let folder = manager.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try manager.createDirectory(at: folder, withIntermediateDirectories: false)
        defer { try? manager.removeItem(at: folder) }
        let type: String
        if data.starts(with: "caff".utf8) { type = "caf" } // including Opus remuxed by the mobile core
        else if data.starts(with: "RIFF".utf8) { type = "wav" }
        else if data.starts(with: "OggS".utf8) { type = "ogg" }
        else if data.dropFirst(4).starts(with: "ftyp".utf8) { type = "m4a" }
        else { type = "mp3" }
        let input = folder.appendingPathComponent("source." + type)
        let staging = folder.appendingPathComponent("tone.caf")
        try data.write(to: input)
        guard try render(input, to: staging) else { return nil }
        try manager.createDirectory(at: directory, withIntermediateDirectories: true)
        try Data(contentsOf: staging, options: .mappedIfSafe).write(to: output, options: .atomic)
        var file = output
        var flags = URLResourceValues()
        flags.isExcludedFromBackup = true
        try? file.setResourceValues(flags)
        return output.lastPathComponent
    }

    private static func render(_ input: URL, to staging: URL) throws -> Bool {
        let source = try AVAudioFile(forReading: input, commonFormat: .pcmFormatFloat32, interleaved: false)
        let format = source.processingFormat
        guard (1...2).contains(format.channelCount), (8000...96000).contains(format.sampleRate),
              source.length > 0, Double(source.length) < format.sampleRate * 30,
              let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 8192) else { return false }
        let output = try AVAudioFile(forWriting: staging, settings: [
            AVFormatIDKey: kAudioFormatLinearPCM,
            AVNumberOfChannelsKey: format.channelCount,
            AVSampleRateKey: format.sampleRate,
            AVLinearPCMBitDepthKey: 16,
            AVLinearPCMIsFloatKey: false,
            AVLinearPCMIsBigEndianKey: false,
            AVLinearPCMIsNonInterleaved: false
        ], commonFormat: .pcmFormatFloat32, interleaved: false)
        var frames: Int64 = 0
        let total = source.length
        while frames < total {
            let count = AVAudioFrameCount(min(total - frames, Int64(buffer.frameCapacity)))
            try source.read(into: buffer, frameCount: count)
            if buffer.frameLength == 0 { break }
            frames += Int64(buffer.frameLength)
            guard Double(frames) < format.sampleRate * 30 else { return false }
            try output.write(from: buffer)
        }
        return frames > 0
    }
}
