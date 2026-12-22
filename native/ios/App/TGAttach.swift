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
    case currentPhoto, gallery, camera, voice, audio, any
    /// Phase 3f: messages made in a sheet (TGCompose.swift).
    case poll, contact, article, checklist
    var id: String { rawValue }

    @available(iOS 17.0, *)
    @MainActor func label(_ store: TGStore) -> String {
        switch self {
        case .currentPhoto: store.t("Editar") + " · " + store.t("Foto")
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
        case .currentPhoto: "pencil"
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
        let replacing = store.conversation.editing != nil
        return allCases.filter { kind in
            if kind == .currentPhoto {
                guard let id = store.conversation.editing, let item = store.conversation.message(id) else { return false }
                return store.conversation.editsSent && item.editable && item.kind == "image" && !item.protected
            }
            if replacing {
                if kind == .voice || kind.composes { return false }
                switch store.conversation.editMedia {
                case "visual": if kind != .gallery && kind != .camera { return false }
                case "file": return kind == .any
                case "audio": return kind == .audio
                case nil: return false
                default: break
                }
            }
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

    /// 5.1: a picture or a video first, by name: «any item» could take a Live Photo as its bundle (a folder the
    /// upload refused) instead of its photo. A GIF is an image and stays a GIF.
    static var transferRepresentation: some TransferRepresentation {
        FileRepresentation(importedContentType: .image) { received in
            TGPickedFile(url: try tgTemporaryCopy(of: received.file))
        }
        FileRepresentation(importedContentType: .movie) { received in
            TGPickedFile(url: try tgTemporaryCopy(of: received.file))
        }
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
/// 5.1: `prepared` comes at once with the file still being written: the photo's JPEG is encoded off the main thread
/// (encoding a 12-megapixel photo there froze the chat for a moment after the shot).
struct TGCameraPicker: UIViewControllerRepresentable {
    let done: (Task<URL?, Never>?) -> Void

    init(prepared: @escaping (Task<URL?, Never>?) -> Void) { done = prepared }

    /// The file once it is written.
    init(done: @escaping (URL?) -> Void) {
        self.done = { file in
            guard let file else { return done(nil) }
            Task { @MainActor in done(await file.value) }
        }
    }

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
        let done: (Task<URL?, Never>?) -> Void
        init(done: @escaping (Task<URL?, Never>?) -> Void) { self.done = done }

        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { done(nil) }

        func imagePickerController(_ picker: UIImagePickerController,
                                   didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            let stamp = DateFormatter()
            stamp.dateFormat = "yyyyMMdd-HHmmss"
            stamp.locale = Locale(identifier: "en_US_POSIX")
            let name = stamp.string(from: Date())
            if let video = info[.mediaURL] as? URL {
                // Copied while the picker still holds it (a clone on the same volume: no time).
                let copy = try? tgTemporaryCopy(of: video)
                done(Task { copy })
            } else if let image = info[.originalImage] as? UIImage {
                done(Task.detached(priority: .userInitiated) { Self.write(image, name: name) })
            } else {
                done(nil)
            }
        }

        private nonisolated static func write(_ image: UIImage, name: String) -> URL? {
            guard let data = image.jpegData(compressionQuality: 0.92) else { return nil }
            let folder = FileManager.default.temporaryDirectory.appendingPathComponent("tg-attach-" + UUID().uuidString, isDirectory: true)
            try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            let target = folder.appendingPathComponent(name + ".jpg")
            return (try? data.write(to: target)) != nil ? target : nil
        }
    }
}

/// 5.1: what is still on its way into a chat's composer (a video the library is preparing, a photo being encoded):
/// the attachments' bar shows it with its progress at once. Nothing was shown while a long video loaded.
@available(iOS 17.0, *)
@MainActor @Observable
final class TGAttachProgress {
    static let shared = TGAttachProgress()

    struct Job: Identifiable {
        let id = UUID()
        let peer: Int64?
        let account: String?
        var fraction: Double?
    }

    private(set) var jobs: [Job] = []

    func start(peer: Int64?, account: String?) -> UUID {
        let job = Job(peer: peer, account: account)
        jobs.append(job)
        return job.id
    }

    func update(_ id: UUID, fraction: Double?) {
        guard let index = jobs.firstIndex(where: { $0.id == id }) else { return }
        let rounded = fraction.map { (min(1, max(0, $0)) * 100).rounded() / 100 }
        if jobs[index].fraction != rounded { jobs[index].fraction = rounded }
    }

    func finish(_ id: UUID) { jobs.removeAll { $0.id == id } }

    /// The jobs for the chat the composer shows.
    func jobs(for conversation: TGConversation) -> [Job] {
        jobs.filter { $0.peer == conversation.peer && $0.account == conversation.account }
    }

    /// «45%» while something is being read from the library.
    static func percent(_ jobs: [Job]) -> String? {
        let known = jobs.compactMap(\.fraction)
        guard !known.isEmpty else { return nil }
        return "\(Int((known.reduce(0, +) / Double(known.count) * 100).rounded()))%"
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
    /// 5.1: which importer is up, kept until it answers. `kind` is already nil when it does, so songs went as files.
    @State private var importing: TGAttachKind?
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
                // 5.1: what was picked in one chat goes to that chat only. A slow video still loading when another
                // chat was opened was staged (and could be sent) there.
                let chat = (conversation.peer, conversation.account, conversation.editing)
                let progress = TGAttachProgress.shared
                let jobs = chosen.map { _ in progress.start(peer: chat.0, account: chat.1) }
                Task {
                    defer { jobs.forEach(progress.finish) }
                    for (item, job) in zip(chosen, jobs) {
                        let picked = await Self.load(item) { progress.update(job, fraction: $0) }
                        progress.update(job, fraction: nil)
                        guard let picked else {
                            progress.finish(job)
                            store.toast = store.t("Error")
                            continue
                        }
                        guard conversation.peer == chat.0, conversation.account == chat.1, conversation.editing == chat.2 else {
                            try? FileManager.default.removeItem(at: picked.url)
                            break
                        }
                        await send(picked.url, asFile: false, preview: chosen.count == 1)
                        progress.finish(job)
                    }
                }
            }
            .fullScreenCover(isPresented: showing(.camera)) {
                let chat = (conversation.peer, conversation.account, conversation.editing)
                TGCameraPicker(prepared: { file in
                    kind = nil
                    guard let file else { return }
                    let progress = TGAttachProgress.shared
                    let job = progress.start(peer: chat.0, account: chat.1)
                    Task {
                        defer { progress.finish(job) }
                        guard let url = await file.value else {
                            store.toast = store.t("Error")
                            return
                        }
                        guard conversation.peer == chat.0, conversation.account == chat.1, conversation.editing == chat.2 else {
                            try? FileManager.default.removeItem(at: url.deletingLastPathComponent())
                            return
                        }
                        await send(url, asFile: false, preview: true)
                    }
                })
                .ignoresSafeArea()
            }
            .background { TGPhotoPresentationHost(host: photoHost).allowsHitTesting(false) }
            .fullScreenCover(isPresented: showing(.currentPhoto)) {
                if let id = conversation.editing, let item = conversation.message(id), let peer = conversation.peer,
                   let owner = conversation.account, !item.protected, item.editable {
                    let source = store.client.bound(to: owner).resource("/media", [
                        "peer": String(peer), "id": String(id), "thumb": "0", "v": String(item.editedAt ?? 0)])
                    TGPhotoEditor(store: store, source: source) { url in
                        guard conversation.peer == peer, conversation.account == owner, conversation.editing == id,
                              conversation.editsSent, !store.locked else { return false }
                        return await conversation.attach(url, name: "photo.png")
                    }.environment(\.tgTheme, theme)
                }
            }
            .fullScreenCover(item: $photo) { file in
                TGPhotoEditor(store: store, photo: file).environment(\.tgTheme, theme)
            }
            .onChange(of: kind) { _, now in if now == .audio || now == .any { importing = now } }
            .fileImporter(isPresented: showing(.audio, .any), allowedContentTypes: (kind ?? importing) == .audio ? [.audio] : [.item],
                          allowsMultipleSelection: conversation.editing == nil) { result in
                let asFile = importing != .audio
                guard case .success(let urls) = result else { return }
                let chat = (conversation.peer, conversation.account, conversation.editing)
                Task {
                    for url in urls.prefix(conversation.attachmentRoom) {
                        guard conversation.peer == chat.0, conversation.account == chat.1, conversation.editing == chat.2 else { break }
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

    /// A library item copied to a file of ours, telling how far the library has got (a video may first come down from
    /// iCloud or be converted).
    private static func load(_ item: PhotosPickerItem, progress: @escaping @MainActor (Double) -> Void) async -> TGPickedFile? {
        await withCheckedContinuation { continuation in
            let tracker = item.loadTransferable(type: TGPickedFile.self) { result in
                continuation.resume(returning: try? result.get())
            }
            Task { @MainActor in
                while !tracker.isFinished && !tracker.isCancelled {
                    progress(tracker.fractionCompleted)
                    do { try await Task.sleep(for: .milliseconds(200)) } catch { return }
                }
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
            // 5.1: through the memory of previews (AsyncImage kept nothing, so every rebuild of the composer
            // flashed grey before the picture came back).
            TGCachedPicture(url: store.client.resource("staged", ["key": attachment.key])) { image in
                if let image { Image(uiImage: image).resizable().scaledToFill() } else { theme.line }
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
        let loading = TGAttachProgress.shared.jobs(for: conversation)
        if !conversation.attachments.isEmpty || conversation.uploading > 0 || !loading.isEmpty {
            TGFlow(spacing: theme.emLength(0.3)) {
                ForEach(conversation.attachments) { file in
                    HStack(spacing: theme.emLength(0.4)) {
                        if file.isPhoto { TGAttachmentThumbnail(store: store, attachment: file, side: theme.emLength(1.8), radius: 0) }
                        Text(file.caption).font(theme.ems(0.85)).foregroundStyle(theme.textStyle).lineLimit(1).truncationMode(.middle)
                        TGSymbolButton("x", label: store.t("Quitar") + ": " + file.name) { conversation.removeAttachment(file.key) }
                    }
                    .padding(.leading, theme.emLength(0.4))
                    .overlay(Rectangle().stroke(theme.line, lineWidth: 1))
                }
                // 5.1: «Cargando…» (with how far, while the library prepares it) until the file waits here: it said
                // «Enviando...» though nothing was being sent yet.
                if conversation.uploading > 0 || !loading.isEmpty {
                    HStack(spacing: theme.emLength(0.4)) {
                        TGSpinner(color: theme.strong)
                        Text(store.t("Cargando...") + (TGAttachProgress.percent(loading).map { " " + $0 } ?? ""))
                            .font(theme.ems(0.85)).foregroundStyle(theme.muted).monospacedDigit()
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
                            .font(theme.ems(0.85)).foregroundStyle(theme.controlStyle)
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
        let loading = TGAttachProgress.shared.jobs(for: conversation)
        if !conversation.attachments.isEmpty || conversation.uploading > 0 || !loading.isEmpty {
            VStack(alignment: .leading, spacing: 6) {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 8) {
                        ForEach(conversation.attachments) { file in
                            HStack(spacing: 8) {
                                if file.isPhoto {
                                    TGAttachmentThumbnail(store: store, attachment: file, side: 36, radius: 8)
                                } else {
                                    Image(systemName: "doc.fill").foregroundStyle(theme.accentFill(theme.strong)).frame(width: 36, height: 36)
                                        .background(theme.strong.opacity(0.12), in: RoundedRectangle(cornerRadius: 8, style: .continuous))
                                }
                                VStack(alignment: .leading, spacing: 0) {
                                    Text(file.name).font(theme.font(.footnote, bold: true)).foregroundStyle(theme.textStyle)
                                        .lineLimit(1).truncationMode(.middle)
                                    Text(ByteCountFormatter.string(fromByteCount: file.size, countStyle: .file))
                                        .font(theme.font(.caption2)).foregroundStyle(theme.secondaryStyle)
                                }
                                .frame(maxWidth: 150, alignment: .leading)
                                Button { conversation.removeAttachment(file.key) } label: {
                                    Image(systemName: "xmark.circle.fill").foregroundStyle(theme.secondaryStyle)
                                }
                                .accessibilityLabel(store.t("Quitar") + ": " + file.name)
                            }
                            .padding(6)
                            .background(theme.fill(theme.panel), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                            .transition(.scale.combined(with: .opacity))
                        }
                        if conversation.uploading > 0 || !loading.isEmpty {
                            HStack(spacing: 8) {
                                ProgressView()
                                Text(store.t("Cargando...") + (TGAttachProgress.percent(loading).map { " " + $0 } ?? ""))
                                    .font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).monospacedDigit()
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
    /// 5.1: every level heard, ten a second (halved when it grows long): the sheet draws them as the voice's
    /// waveform while recording, and the whole message's while listening to it.
    @Published private(set) var levels: [Double] = []
    /// 5.1: where listening has got to, and how long the recording is, for the sheet's scrubber.
    @Published private(set) var position: Double = 0
    @Published private(set) var length: Double = 0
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
            TGAudioRoute.release()
        }
        player = nil
        playing = false
        position = 0
    }

    /// 5.1: listening goes on from there.
    func seek(_ seconds: Double) {
        guard let player else { return }
        player.currentTime = max(0, min(seconds, player.duration))
        position = player.currentTime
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
                TGAudioRoute.claim(.spokenAudio)
                self.player = audio
                self.length = audio.duration
                guard audio.play() else { throw TGClientError.core(self.store.t("Error")) }
                while audio.isPlaying {
                    if abs(self.position - audio.currentTime) >= 0.05 { self.position = audio.currentTime }
                    try await Task.sleep(for: .milliseconds(50))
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

    /// Asks the core for the microphone and follows the clock and the level ten times a second.
    /// 5.1: ten, not four: the meter jumped. The core answers on this device, so it costs little.
    func start() async {
        phase = .preparing
        problem = nil
        let base = recorded?.duration ?? 0
        seconds = base
        level = 0
        if recorded == nil { levels = [] }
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
                try? await Task.sleep(nanoseconds: 100_000_000)
                guard let self, self.phase == .recording, !Task.isCancelled else { return }
                if let info = try? await self.api.voiceLevel(capture: .string(self.capture)), info["recording"]?.bool == true,
                   self.phase == .recording {
                    self.seconds = base + (info["seconds"]?.double ?? 0)
                    self.level = min(1, max(0, info["level"]?.double ?? 0))
                    var heard = self.levels
                    heard.append(self.level)
                    if heard.count > 1200 { heard = stride(from: 0, to: heard.count - 1, by: 2).map { max(heard[$0], heard[$0 + 1]) } }
                    self.levels = heard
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
        // 5.1: the chat goes down to one's own voice message, as for any send (it stayed where the reader was).
        let chat = store.conversation
        chat.noteSent()
        do {
            let thread = topic.map { JSONValue.number(Double($0)) }
            _ = try await api.sendVoice(peer: .number(Double(peer)), key: .string(recorded.key), duration: .number(recorded.duration),
                                        preview: recorded.preview.map(JSONValue.string) ?? .null,
                                        replyTo: replyTo.map { .number(Double($0)) } ?? .null, threadRoot: thread,
                                        account: account.map(JSONValue.string), topicId: thread)
        } catch {
            chat.justSent = false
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
        levels = []
        length = 0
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

/// 5.1: a voice's levels as bars: the last ones scrolling in while it records, the whole recording otherwise.
@available(iOS 17.0, *)
struct TGVoiceWave: View {
    let levels: [Double]
    let live: Bool
    /// How much has been listened to, 0…1, or nil.
    let heard: Double?
    let ink: Color
    let rest: Color

    private static let bars = 40

    private var shown: [Double] {
        if live || levels.count <= Self.bars { return Array(levels.suffix(Self.bars)) }
        let size = Double(levels.count) / Double(Self.bars)
        return (0..<Self.bars).map { index in
            let from = Int(Double(index) * size), to = max(from + 1, Int(Double(index + 1) * size))
            return levels[from..<min(to, levels.count)].max() ?? 0
        }
    }

    var body: some View {
        let values = shown
        Canvas { context, size in
            let step = size.width / CGFloat(Self.bars)
            // While recording the newest is on the right; a recording fills from the left.
            let first = live ? Self.bars - values.count : 0
            for (index, value) in values.enumerated() {
                let slot = CGFloat(first + index)
                let height = max(3, size.height * CGFloat(min(1, max(0, value))))
                let bar = CGRect(x: slot * step + step * 0.2, y: (size.height - height) / 2, width: step * 0.6, height: height)
                let played = heard.map { (slot + 0.5) / CGFloat(Self.bars) <= CGFloat($0) } ?? (live || heard == nil)
                context.fill(Path(roundedRect: bar, cornerRadius: step * 0.3), with: .color(played ? ink : rest))
            }
        }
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
    /// 5.1: the height Moderno's sheet needs for what it shows (it only grows, so it does not bounce while recording).
    @State private var fit: CGFloat = 390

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
                Text((recorder.phase == .recording ? "● " : "") + recorder.clock).font(theme.ems(1.6, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                    .monospacedDigit()
                // The web's meter: twenty cells, as many full as the level says.
                let bars = recorder.phase == .recording ? Int((recorder.level * 20).rounded()) : 0
                Text(String(repeating: "█", count: bars) + String(repeating: "░", count: 20 - bars))
                    .font(theme.ems(0.9)).foregroundStyle(theme.textStyle).lineLimit(1).accessibilityHidden(true)
                if recorder.playing { scrubber }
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

    /// 5.1: where listening has got to, to move through it (there was only Play and Stop).
    private var scrubber: some View {
        HStack(spacing: 8) {
            Text(TGMediaPreview.clock(Int(recorder.position))).monospacedDigit()
            Slider(value: Binding(get: { recorder.position }, set: { recorder.seek($0) }), in: 0...max(0.1, recorder.length))
                .tint(modern ? theme.controlStrong : theme.strong)
                .accessibilityLabel(store.t("Voice message"))
                .accessibilityValue(TGMediaPreview.clock(Int(recorder.position)))
            Text(TGMediaPreview.clock(Int(recorder.length.rounded()))).monospacedDigit()
        }
        .font(modern ? theme.font(.footnote) : theme.ems(0.85))
        .foregroundStyle(modern ? theme.secondary : theme.muted)
        .lineLimit(1)
    }

    private var modernBody: some View {
        // 5.1: a fixed 390-point sheet clipped its buttons with large text; it is measured, and scrolls beyond the screen.
        ScrollView {
            VStack(spacing: 16) {
                HStack {
                    Text(store.t("Voice message")).accessibilityAddTraits(.isHeader).font(theme.font(.title3, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                        .tgTextAlignment(theme, .sheet)
                    if theme.presentation.placement(.sheet) == .auto { Spacer() }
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
                    Text(recorder.clock).font(.system(size: 40, weight: .semibold, design: .rounded)).monospacedDigit().foregroundStyle(theme.textStyle)
                }
                // 5.1: the voice's waveform, moving while it records and the whole message once recorded, filled as far
                // as it has been listened to (it was one bar that jumped four times a second).
                TGVoiceWave(levels: recorder.levels, live: recorder.phase == .recording,
                            heard: recorder.playing && recorder.length > 0 ? recorder.position / recorder.length : nil,
                            ink: theme.strong, rest: theme.line)
                    .frame(height: 36)
                    .accessibilityHidden(true)
                if recorder.playing { scrubber }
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
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { fit = max(fit, ceil($0) + 24) }
        }
        .scrollBounceBehavior(.basedOnSize)
        .presentationDetents([.height(fit), .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.panel))
        .presentationCornerRadius(theme.modernSheetRadius)
        .preferredColorScheme(theme.dark ? .dark : .light)
    }
}

@available(iOS 17.0, *)
extension TGConversation {
    func acceptsReplacement(name: String) -> Bool {
        let type = UTType(filenameExtension: (name as NSString).pathExtension)
        switch editMedia {
        case "all": return true
        case "visual": return type?.conforms(to: .image) == true || type?.conforms(to: .movie) == true
        case "audio": return type?.conforms(to: .audio) == true
        case "file": return type?.conforms(to: .image) != true && type?.conforms(to: .movie) != true
                          && type?.conforms(to: .audio) != true
        default: return false
        }
    }
}
