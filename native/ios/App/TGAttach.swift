// 4.0 phase 3d: attaching files and recording a voice message in the native chat on iOS, as app.js's
// attachMenu, chooseFiles, drawAttachments and voiceRecorder. The system's pickers choose (photos and
// videos, the camera, the files), `POST /upload` stages what was chosen, and it waits over the
// composer until the message goes. The core records the voice message (voice_start … send_voice).
// As native/android/App/TGAttach.kt and TGAttachViews.kt.
import AVFoundation
import PhotosUI
import SwiftUI
import UniformTypeIdentifiers

// MARK: choosing files

/// What «Adjuntar» offers (app.js attachMenu): its text and its symbol in «Moderno».
enum TGAttachKind: String, CaseIterable, Identifiable {
    case gallery, camera, voice, audio, any
    /// Phase 3f: messages made in a sheet (TGCompose.swift).
    case poll, contact, article, checklist
    var id: String { rawValue }

    @available(iOS 17.0, *)
    @MainActor func label(_ store: TGStore) -> String {
        switch self {
        case .gallery: store.t("Gallery")
        case .camera: store.t("Camera")
        case .voice: store.t("Audio") + " · " + store.t("Voice message")
        case .audio: store.t("Archivo de audio")
        case .any: store.t("Archivo")
        case .poll: store.t("Poll")
        case .contact: store.t("Contact")
        case .article: store.t("Article")
        case .checklist: store.t("Checklist")
        }
    }

    var symbol: String {
        switch self {
        case .gallery: "photo.on.rectangle"
        case .camera: "camera"
        case .voice: "mic"
        case .audio: "music.note"
        case .any: "doc"
        case .poll: "chart.bar.xaxis"
        case .contact: "person.crop.circle"
        case .article: "newspaper"
        case .checklist: "checklist"
        }
    }

    /// Whether it makes a message in a sheet of its own instead of choosing a file.
    var composes: Bool { [.poll, .contact, .article, .checklist].contains(self) }

    /// What «Adjuntar» offers in `chat` (app.js attachMenu): the camera only where there is one (not in the
    /// simulator); polls in groups, channels, bots and Saved Messages; none of the four in a secret chat;
    /// each one unless Settings › Advanced features turned it off.
    @available(iOS 17.0, *)
    @MainActor static func offered(_ store: TGStore, _ chat: TGChat) -> [TGAttachKind] {
        let secret = chat.kind == "secret"
        func feature(_ key: String) -> Bool { store.settings["advanced_features"]?[key]?.bool != false }
        // 4.3: a message for later being edited takes the place of its photo, video or file only, as Telegram
        // allows: no voice message, no poll, contact, article or checklist.
        let replacing = store.conversation.scheduledEditing != nil
        return allCases.filter { kind in
            if replacing, kind == .voice || kind.composes { return false }
            switch kind {
            case .camera: return UIImagePickerController.isSourceTypeAvailable(.camera)
            case .poll: return !secret && (chat.kind != "user" || chat.isSelf) && feature("polls")
            case .contact: return !secret && feature("contacts")
            case .article: return !secret && feature("articles")
            case .checklist: return !secret && feature("checklists")
            default: return true
            }
        }
    }
}

/// A photo or video of the library, copied to a file of ours while the picker still lends it.
@available(iOS 17.0, *)
struct TGPickedFile: Transferable {
    let url: URL

    static var transferRepresentation: some TransferRepresentation {
        FileRepresentation(importedContentType: .item) { received in
            TGPickedFile(url: try tgTemporaryCopy(of: received.file))
        }
    }
}

/// A copy in a folder of its own under the temporary directory, with the same name.
func tgTemporaryCopy(of file: URL) throws -> URL {
    let folder = FileManager.default.temporaryDirectory.appendingPathComponent("tg-attach-" + UUID().uuidString, isDirectory: true)
    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
    let target = folder.appendingPathComponent(file.lastPathComponent.isEmpty ? "file" : file.lastPathComponent)
    try FileManager.default.copyItem(at: file, to: target)
    return target
}

/// The system's camera: a photo (as a JPEG file) or a video.
struct TGCameraPicker: UIViewControllerRepresentable {
    let done: (URL?) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(done: done) }

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let picker = UIImagePickerController()
        picker.sourceType = .camera
        picker.mediaTypes = UIImagePickerController.availableMediaTypes(for: .camera) ?? [UTType.image.identifier]
        picker.videoQuality = .typeHigh
        picker.delegate = context.coordinator
        return picker
    }

    func updateUIViewController(_ controller: UIImagePickerController, context: Context) {}

    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let done: (URL?) -> Void
        init(done: @escaping (URL?) -> Void) { self.done = done }

        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { done(nil) }

        func imagePickerController(_ picker: UIImagePickerController,
                                   didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            let stamp = DateFormatter()
            stamp.dateFormat = "yyyyMMdd-HHmmss"
            stamp.locale = Locale(identifier: "en_US_POSIX")
            let name = stamp.string(from: Date())
            if let video = info[.mediaURL] as? URL {
                done(try? tgTemporaryCopy(of: video))
            } else if let image = info[.originalImage] as? UIImage, let data = image.jpegData(compressionQuality: 0.92) {
                let folder = FileManager.default.temporaryDirectory.appendingPathComponent("tg-attach-" + UUID().uuidString, isDirectory: true)
                try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                let target = folder.appendingPathComponent(name + ".jpg")
                done((try? data.write(to: target)) != nil ? target : nil)
            } else {
                done(nil)
            }
        }
    }
}

/// PhotosPicker can finish transferring a small image before dismissing. Presenting the
/// editor during that transition can cancel its load and give it the picker's safe area.
/// Observe the actual host window so another iPad scene's presentation never interferes.
@available(iOS 17.0, *)
private struct TGPhotoPresentationHost: UIViewRepresentable {
    @MainActor final class Host: ObservableObject {
        weak var view: UIView?

        func ready() async -> Bool {
            for _ in 0..<40 {
                // A full-screen camera can temporarily remove its presenter from the window.
                if var top = view?.window?.rootViewController {
                    while let next = top.presentedViewController { top = next }
                    if !top.isBeingDismissed && top.transitionCoordinator == nil &&
                        !(top is PHPickerViewController) && !(top is UIImagePickerController) { return true }
                }
                do { try await Task.sleep(for: .milliseconds(50)) } catch { return false }
            }
            // The photo remains in the composer if something else is still presenting.
            return false
        }
    }

    let host: Host
    func makeUIView(context: Context) -> UIView {
        let view = UIView(frame: .zero)
        host.view = view
        return view
    }
    func updateUIView(_ uiView: UIView, context: Context) {}
}

/// The pickers behind «Adjuntar» and what they do with what was chosen: each file goes to the core
/// (`conversation.attach`) and its temporary copy is removed. `kind` says which one is up.
@available(iOS 17.0, *)
struct TGAttachPickers: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    @Binding var kind: TGAttachKind?
    let modern: Bool
    @State private var photos: [PhotosPickerItem] = []
    @State private var photo: TGAttachment?
    @StateObject private var photoHost = TGPhotoPresentationHost.Host()
    @Environment(\.tgTheme) private var theme

    private func showing(_ wanted: TGAttachKind...) -> Binding<Bool> {
        Binding(get: { kind.map(wanted.contains) ?? false }, set: { if !$0, kind.map(wanted.contains) == true { kind = nil } })
    }

    func body(content: Content) -> some View {
        content
            .photosPicker(isPresented: showing(.gallery), selection: $photos, maxSelectionCount: max(1, conversation.attachmentRoom),
                          matching: .any(of: [.images, .videos]), preferredItemEncoding: .compatible)
            .onChange(of: photos) { _, chosen in
                guard !chosen.isEmpty else { return }
                photos = []
                Task {
                    for item in chosen {
                        guard let picked = try? await item.loadTransferable(type: TGPickedFile.self) else {
                            store.toast = store.t("Error")
                            continue
                        }
                        await send(picked.url, asFile: false, preview: chosen.count == 1)
                    }
                }
            }
            .fullScreenCover(isPresented: showing(.camera)) {
                TGCameraPicker { url in
                    kind = nil
                    if let url { Task { await send(url, asFile: false, preview: true) } }
                }
                .ignoresSafeArea()
            }
            .background { TGPhotoPresentationHost(host: photoHost).allowsHitTesting(false) }
            .fullScreenCover(item: $photo) { file in
                TGPhotoEditor(store: store, photo: file).environment(\.tgTheme, theme)
            }
            .fileImporter(isPresented: showing(.audio, .any), allowedContentTypes: kind == .audio ? [.audio] : [.item],
                          allowsMultipleSelection: true) { result in
                let asFile = kind != .audio
                guard case .success(let urls) = result else { return }
                Task {
                    for url in urls.prefix(conversation.attachmentRoom) {
                        // The files' app lends each file: it is copied while the loan lasts.
                        let lent = url.startAccessingSecurityScopedResource()
                        let copy = try? tgTemporaryCopy(of: url)
                        if lent { url.stopAccessingSecurityScopedResource() }
                        guard let copy else {
                            store.toast = store.t("Error")
                            continue
                        }
                        await send(copy, asFile: asFile)
                    }
                }
            }
            .sheet(isPresented: showing(.voice)) {
                TGVoiceSheet(store: store, conversation: conversation, modern: modern) { kind = nil }
                    .environment(\.tgTheme, theme)
            }
            // Phase 3f: a poll, a contact card, an article or a checklist.
            .background {
                Color.clear.sheet(item: Binding(get: { kind?.composes == true ? kind : nil }, set: { if $0 == nil { kind = nil } })) { which in
                    TGComposeSheet(store: store, conversation: conversation, kind: which, modern: modern) { kind = nil }
                        .environment(\.tgTheme, theme)
                }
            }
    }

    private func send(_ file: URL, asFile: Bool, preview: Bool = false) async {
        defer { try? FileManager.default.removeItem(at: file.deletingLastPathComponent()) }
        // Keep albums, "as file" and videos on the normal staged-attachment path.
        let open = preview && conversation.attachments.isEmpty && conversation.uploading == 0
        guard await conversation.attach(file, name: file.lastPathComponent, asFile: asFile),
              open, conversation.attachments.count == 1, let staged = conversation.attachments.first,
              staged.isPhoto, await photoHost.ready(),
              conversation.attachments == [staged], conversation.editing == nil, !store.locked else { return }
        photo = staged
    }
}

@available(iOS 17.0, *)
extension View {
    func tgAttachPickers(_ store: TGStore, _ conversation: TGConversation, kind: Binding<TGAttachKind?>, modern: Bool) -> some View {
        modifier(TGAttachPickers(store: store, conversation: conversation, kind: kind, modern: modern))
    }
}

// MARK: the attachments over the composer

@available(iOS 17.0, *)
extension TGAttachment {
    /// «name · 1,2 MB».
    var caption: String { name + " · " + ByteCountFormatter.string(fromByteCount: size, countStyle: .file) }
}

/// A staged picture, small (the core serves what waits to be sent at /staged).
@available(iOS 17.0, *)
struct TGAttachmentThumbnail: View {
    @ObservedObject var store: TGStore
    let attachment: TGAttachment
    let side: CGFloat
    let radius: CGFloat
    @Environment(\.tgTheme) private var theme

    @State private var editing = false

    var body: some View {
        Button { editing = true } label: {
            AsyncImage(url: store.client.resource("staged", ["key": attachment.key])) { phase in
                if let image = phase.image { image.resizable().scaledToFill() } else { theme.line }
            }
            .frame(width: side, height: side)
            .clipShape(RoundedRectangle(cornerRadius: radius, style: .continuous))
            .overlay(alignment: .bottomTrailing) {
                Image(systemName: "pencil").font(.caption.bold()).padding(3).foregroundStyle(.white)
                    .background(.black.opacity(0.7), in: Circle())
            }
            .frame(minWidth: 44, minHeight: 44)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(store.t("Preview and edit") + ": " + attachment.name)
        .fullScreenCover(isPresented: $editing) { TGPhotoEditor(store: store, photo: attachment) }
    }
}

/// `#attachments` in «Clásico»: a chip for each file («name · size [x]»), «Enviando...» while one is on
/// its way, and «Photo quality» when a photo is among them.
@available(iOS 17.0, *)
struct TGAttachmentsBar: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if !conversation.attachments.isEmpty || conversation.uploading > 0 {
            TGFlow(spacing: theme.emLength(0.3)) {
                ForEach(conversation.attachments) { file in
                    HStack(spacing: theme.emLength(0.4)) {
                        if file.isPhoto { TGAttachmentThumbnail(store: store, attachment: file, side: theme.emLength(1.8), radius: 0) }
                        Text(file.caption).font(theme.ems(0.85)).foregroundStyle(theme.text).lineLimit(1).truncationMode(.middle)
                        TGSymbolButton("x", label: store.t("Quitar") + ": " + file.name) { conversation.removeAttachment(file.key) }
                    }
                    .padding(.leading, theme.emLength(0.4))
                    .overlay(Rectangle().stroke(theme.line, lineWidth: 1))
                }
                if conversation.uploading > 0 {
                    HStack(spacing: theme.emLength(0.4)) {
                        TGSpinner(color: theme.strong)
                        Text(store.t("Enviando...")).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                    }
                    .frame(minHeight: theme.emLength(2.2))
                }
                if conversation.attachments.contains(where: \.isPhoto) {
                    Menu {
                        ForEach(TGAttachment.qualities, id: \.0) { value, name in
                            Button { conversation.setPhotoQuality(value) } label: {
                                if conversation.photoQuality == value { Label(store.t(name), systemImage: "checkmark") } else { Text(store.t(name)) }
                            }
                        }
                    } label: {
                        Text(store.t("Photo quality") + ": " + store.t(TGAttachment.qualities.first { $0.0 == conversation.photoQuality }?.1 ?? ""))
                            .font(theme.ems(0.85)).foregroundStyle(theme.control)
                            .frame(minHeight: theme.emLength(2.2))
                    }
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

/// The same in «Moderno»: rounded chips with the picture, in a row that scrolls.
@available(iOS 17.0, *)
struct TGModernAttachmentsBar: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if !conversation.attachments.isEmpty || conversation.uploading > 0 {
            VStack(alignment: .leading, spacing: 6) {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 8) {
                        ForEach(conversation.attachments) { file in
                            HStack(spacing: 8) {
                                if file.isPhoto {
                                    TGAttachmentThumbnail(store: store, attachment: file, side: 36, radius: 8)
                                } else {
                                    Image(systemName: "doc.fill").foregroundStyle(theme.strong).frame(width: 36, height: 36)
                                        .background(theme.strong.opacity(0.12), in: RoundedRectangle(cornerRadius: 8, style: .continuous))
                                }
                                VStack(alignment: .leading, spacing: 0) {
                                    Text(file.name).font(theme.font(.footnote, bold: true)).foregroundStyle(theme.text)
                                        .lineLimit(1).truncationMode(.middle)
                                    Text(ByteCountFormatter.string(fromByteCount: file.size, countStyle: .file))
                                        .font(theme.font(.caption2)).foregroundStyle(theme.secondary)
                                }
                                .frame(maxWidth: 150, alignment: .leading)
                                Button { conversation.removeAttachment(file.key) } label: {
                                    Image(systemName: "xmark.circle.fill").foregroundStyle(theme.secondary)
                                }
                                .accessibilityLabel(store.t("Quitar") + ": " + file.name)
                            }
                            .padding(6)
                            .background(theme.fill(theme.panel), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                            .transition(.scale.combined(with: .opacity))
                        }
                        if conversation.uploading > 0 {
                            HStack(spacing: 8) {
                                ProgressView()
                                Text(store.t("Enviando...")).font(theme.font(.footnote)).foregroundStyle(theme.secondary)
                            }
                            .padding(.horizontal, 10).frame(height: 48)
                            .background(theme.fill(theme.panel), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                        }
                    }
                    .padding(.horizontal, 8)
                }
                if conversation.attachments.contains(where: \.isPhoto) {
                    Picker(store.t("Photo quality"), selection: Binding(get: { conversation.photoQuality },
                                                                        set: { conversation.setPhotoQuality($0) })) {
                        ForEach(TGAttachment.qualities, id: \.0) { value, name in Text(store.t(name)).tag(value) }
                    }
                    .pickerStyle(.menu)
                    .tint(theme.controlStrong)
                    .font(theme.font(.footnote))
                    .padding(.horizontal, 4)
                }
            }
            .animation(theme.spring, value: conversation.attachments)
        }
    }
}

// MARK: voice messages

/// A voice message being recorded by the core, for the chat it started in (app.js voiceRecorder).
@available(iOS 17.0, *)
@MainActor
final class TGVoiceRecorder: ObservableObject {
    enum Phase { case preparing, recording, saving, recorded, sending }

    let store: TGStore
    let peer: Int64
    let account: String?
    let replyTo: Int64?
    /// The forum topic it is recorded for; nil in an ordinary chat.
    let topic: Int64?
    private(set) var capture = UUID().uuidString
    @Published private(set) var phase = Phase.preparing
    @Published private(set) var seconds: Double = 0
    @Published private(set) var level: Double = 0
    /// Why it stopped: shown in the sheet.
    @Published private(set) var problem: String?
    private var recorded: (key: String, preview: String?, duration: Double)?
    private var meter: Task<Void, Never>?
    private var finished = false
    private var player: AVAudioPlayer?
    private var listening: Task<Void, Never>?
    @Published private(set) var playing = false

    func stopListening() {
        listening?.cancel()
        listening = nil
        if let player {
            player.stop()
            try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        }
        player = nil
        playing = false
    }

    func listen() {
        if playing { stopListening(); return }
        guard phase == .recorded, let recorded, !finished else { return }
        problem = nil
        playing = true
        let url = api.resource("staged", ["key": recorded.preview ?? recorded.key])
        listening = Task { [weak self] in
            do {
                let (data, _) = try await URLSession.shared.data(from: url)
                guard let self, !Task.isCancelled, self.phase == .recorded, !self.finished else { return }
                let audio = try AVAudioPlayer(data: data)
                let session = AVAudioSession.sharedInstance()
                try session.setCategory(.playback)
                try session.setActive(true)
                self.player = audio
                guard audio.play() else { throw TGClientError.core(self.store.t("Error")) }
                while audio.isPlaying {
                    try await Task.sleep(for: .milliseconds(100))
                }
            } catch {
                if !Task.isCancelled { self?.problem = self?.store.t("Error") }
            }
            if !Task.isCancelled { self?.stopListening() }
        }
    }

    func resume() async {
        guard phase == .recorded, !finished else { return }
        stopListening()
        capture = UUID().uuidString
        await start()
    }

    init(store: TGStore, peer: Int64, account: String?, replyTo: Int64?, topic: Int64? = nil) {
        self.store = store
        self.peer = peer
        self.account = account
        self.replyTo = replyTo
        self.topic = topic
    }

    private var api: TGClient { store.client }
    private func message(_ error: Error) -> String? { store.failureText(error) }

    /// «0:07».
    var clock: String {
        let whole = max(0, Int(seconds.rounded()))
        return "\(whole / 60):" + String(format: "%02d", whole % 60)
    }

    /// Asks the core for the microphone and follows the clock and the level four times a second.
    func start() async {
        phase = .preparing
        problem = nil
        let base = recorded?.duration ?? 0
        seconds = base
        level = 0
        do {
            _ = try await api.voiceStart(capture: .string(capture), account: account.map(JSONValue.string))
        } catch {
            if !finished { problem = message(error) ?? problem; if recorded != nil { phase = .recorded } }
            return
        }
        guard !finished else {
            _ = try? await api.voiceCancel(capture: .string(capture))
            return
        }
        phase = .recording
        meter = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 250_000_000)
                guard let self, self.phase == .recording, !Task.isCancelled else { return }
                if let info = try? await self.api.voiceLevel(capture: .string(self.capture)), info["recording"]?.bool == true,
                   self.phase == .recording {
                    self.seconds = base + (info["seconds"]?.double ?? 0)
                    self.level = min(1, max(0, info["level"]?.double ?? 0))
                }
            }
        }
    }

    /// Stops recording; with `send`, the message goes at once. True when it went.
    func stop(send: Bool) async -> Bool {
        guard phase == .recording else { return false }
        meter?.cancel()
        phase = .saving
        do {
            let previous = recorded
            let result = try await api.voiceStop(capture: .string(capture), previous: previous.map { .string($0.key) })
            guard let key = result["key"]?.string else { throw TGClientError.core(store.t("Error")) }
            recorded = (key, result["preview"]?.string, result["duration"]?.double ?? seconds)
            seconds = recorded?.duration ?? seconds
            if let previous {
                let keys = [previous.key, previous.preview].compactMap { $0 }.map(JSONValue.string)
                Task { _ = try? await api.discardFiles(keys: .array(keys)) }
            }
        } catch {
            if !finished { problem = message(error) ?? problem }
            phase = recorded == nil ? .preparing : .recorded
            seconds = recorded?.duration ?? 0
            return false
        }
        if finished {
            discard()
            return false
        }
        phase = .recorded
        return send ? await self.send() : false
    }

    /// Sends what was recorded. True when it went (the sheet then closes).
    func send() async -> Bool {
        guard phase == .recorded, let recorded else { return false }
        guard store.conversation.peer == peer, store.conversation.topic?.id == topic, store.account == account else {
            cancel()
            return true
        }
        stopListening()
        phase = .sending
        do {
            let thread = topic.map { JSONValue.number(Double($0)) }
            _ = try await api.sendVoice(peer: .number(Double(peer)), key: .string(recorded.key), duration: .number(recorded.duration),
                                        preview: recorded.preview.map(JSONValue.string) ?? .null,
                                        replyTo: replyTo.map { .number(Double($0)) } ?? .null, threadRoot: thread,
                                        account: account.map(JSONValue.string), topicId: thread)
        } catch {
            problem = message(error) ?? problem
            phase = .recorded
            TGHaptics.error()
            return false
        }
        finished = true
        self.recorded = nil
        // The message it answered has been answered.
        if replyTo != nil, store.conversation.peer == peer, store.conversation.replyTo == replyTo { store.conversation.reply(nil) }
        TGHaptics.success()
        return true
    }

    /// «Record again»: what was recorded is thrown away and the microphone opens once more.
    func again() async {
        discard()
        capture = UUID().uuidString
        await start()
    }

    /// Closing the sheet any other way: nothing is kept.
    func cancel() {
        guard !finished else { return }
        finished = true
        meter?.cancel()
        discard()
    }

    private func discard() {
        stopListening()
        let keys = [recorded?.key, recorded?.preview].compactMap { $0 }.map(JSONValue.string)
        recorded = nil
        let capture = capture, api = api
        Task { _ = try? await api.voiceCancel(keys: .array(keys), capture: .string(capture)) }
    }
}

/// The voice message's sheet: «Preparing the microphone…», then the clock and the level with «Enviar»,
/// «Stop» and «Cancelar»; once stopped, «Enviar», «Record again» and «Delete».
@available(iOS 17.0, *)
struct TGVoiceSheet: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    let close: () -> Void
    @StateObject private var recorder: TGVoiceRecorder
    @Environment(\.tgTheme) private var theme

    init(store: TGStore, conversation: TGConversation, modern: Bool, close: @escaping () -> Void) {
        self.store = store
        self.modern = modern
        self.close = close
        _recorder = StateObject(wrappedValue: TGVoiceRecorder(store: store, peer: conversation.peer ?? 0, account: conversation.account,
                                                              replyTo: conversation.replyTo, topic: conversation.topic?.id))
    }

    private var status: String {
        if let problem = recorder.problem { return problem }
        switch recorder.phase {
        case .preparing: return store.t("Preparing the microphone…")
        case .recording: return store.t("Recording…")
        case .saving: return store.t("Saving…")
        case .recorded: return store.t("Voice message")
        case .sending: return store.t("Enviando...")
        }
    }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .interactiveDismissDisabled(recorder.phase == .recording || recorder.phase == .saving || recorder.phase == .sending)
        .task { await recorder.start() }
        .onDisappear { recorder.cancel() }
    }

    private func sendNow() {
        Task { if await (recorder.phase == .recording ? recorder.stop(send: true) : recorder.send()) { close() } }
    }

    private func leave() {
        recorder.cancel()
        close()
    }

    private var classicBody: some View {
        TGSheet(title: store.t("Voice message")) {
            VStack(alignment: .leading, spacing: theme.emLength(0.5)) {
                Text(status).font(theme.ems(0.9)).foregroundStyle(recorder.problem == nil ? theme.muted : theme.danger)
                    .fixedSize(horizontal: false, vertical: true)
                Text((recorder.phase == .recording ? "● " : "") + recorder.clock).font(theme.ems(1.6, bold: true)).foregroundStyle(theme.strong)
                    .monospacedDigit()
                // The web's meter: twenty cells, as many full as the level says.
                let bars = recorder.phase == .recording ? Int((recorder.level * 20).rounded()) : 0
                Text(String(repeating: "█", count: bars) + String(repeating: "░", count: 20 - bars))
                    .font(theme.ems(0.9)).foregroundStyle(theme.text).lineLimit(1).accessibilityHidden(true)
                TGFlow(spacing: theme.emLength(0.35)) {
                    switch recorder.phase {
                    case .recording:
                        TGButton(store.t("Enviar"), primary: true, action: sendNow)
                        TGButton(store.t("Stop")) { Task { _ = await recorder.stop(send: false) } }
                        TGButton(store.t("Cancelar"), action: leave)
                    case .recorded:
                        TGButton(store.t("Enviar"), primary: true, action: sendNow)
                        TGButton(store.t(recorder.playing ? "Stop" : "Play"), action: recorder.listen)
                        TGButton(store.t("Continue recording")) { Task { await recorder.resume() } }
                        TGButton(store.t("Record again")) { Task { await recorder.again() } }
                        TGButton(store.t("Delete"), action: leave)
                    case .saving, .sending:
                        TGSpinner(color: theme.strong)
                    case .preparing:
                        TGButton(store.t("Cancelar"), action: leave)
                    }
                }
            }
            .padding(.horizontal, theme.emLength(0.6))
            .padding(.bottom, theme.emLength(0.4))
        }
    }

    private var modernBody: some View {
        VStack(spacing: 16) {
            HStack {
                Text(store.t("Voice message")).accessibilityAddTraits(.isHeader).font(theme.font(.title3, bold: true)).foregroundStyle(theme.strong)
                Spacer()
                Button(store.t(recorder.phase == .recorded ? "Delete" : "Cancelar"), action: leave)
                    .foregroundStyle(recorder.phase == .recorded ? theme.danger : theme.controlStrong)
                    .disabled(recorder.phase == .saving || recorder.phase == .sending)
            }
            Text(status).font(theme.font(.subheadline)).foregroundStyle(recorder.problem == nil ? theme.secondary : theme.danger)
                .multilineTextAlignment(.center)
            HStack(spacing: 10) {
                if recorder.phase == .recording {
                    Circle().fill(theme.danger).frame(width: 10, height: 10)
                }
                Text(recorder.clock).font(.system(size: 40, weight: .semibold, design: .rounded)).monospacedDigit().foregroundStyle(theme.text)
            }
            // The level as a bar that follows the voice.
            GeometryReader { box in
                Capsule().fill(theme.line)
                    .overlay(alignment: .leading) {
                        Capsule().fill(theme.strong)
                            .frame(width: max(6, box.size.width * (recorder.phase == .recording ? recorder.level : 0)))
                    }
            }
            .frame(height: 6)
            .animation(.linear(duration: 0.25), value: recorder.level)
            .accessibilityHidden(true)
            if recorder.phase == .recorded {
                HStack {
                    Button(action: recorder.listen) {
                        Label(store.t(recorder.playing ? "Stop" : "Play"), systemImage: recorder.playing ? "stop.fill" : "play.fill")
                    }
                    Button { Task { await recorder.resume() } } label: {
                        Label(store.t("Continue recording"), systemImage: "mic.fill")
                    }
                }
                .buttonStyle(.bordered).tint(theme.controlStrong)
            }
            HStack(spacing: 12) {
                switch recorder.phase {
                case .recording:
                    Button(store.t("Stop")) { Task { _ = await recorder.stop(send: false) } }
                        .buttonStyle(.bordered).tint(theme.controlStrong)
                    Button(store.t("Enviar"), action: sendNow).buttonStyle(TGModernPrimaryButtonStyle())
                case .recorded:
                    Button(store.t("Record again")) { Task { await recorder.again() } }
                        .buttonStyle(.bordered).tint(theme.controlStrong)
                    Button(store.t("Enviar"), action: sendNow).buttonStyle(TGModernPrimaryButtonStyle())
                case .saving, .sending:
                    ProgressView().frame(maxWidth: .infinity)
                case .preparing:
                    EmptyView()
                }
            }
            .frame(minHeight: 50)
        }
        .padding(20)
        .frame(maxHeight: .infinity, alignment: .top)
        .presentationDetents([.height(390), .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.panel))
        .presentationCornerRadius(theme.modernSheetRadius)
        .preferredColorScheme(theme.dark ? .dark : .light)
    }
}
