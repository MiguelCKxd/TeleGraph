import AVFoundation
import PhotosUI
import SwiftUI
import UniformTypeIdentifiers
import UIKit

@available(iOS 17.0, *)
struct TGHomeIconScreen: View {
    let accounts: [TGHomeAccount]
    let text: (String) -> String
    @Environment(\.dismiss) private var dismiss
    @State private var records: [TGHomeIcon] = []
    @State private var selection: TGHomeIcon?
    @State private var deleting: TGHomeIcon?
    @State private var unavailable = false

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Button {
                        selection = TGHomeIcon()
                    } label: {
                        Label(text("New icon"), systemImage: "plus.app.fill")
                    }
                    .accessibilityIdentifier("homeIcon.new")
                } footer: {
                    if !TGMac.running {
                        Text(text("Shortcuts open TeleGraph after you unlock it. The system app icon and notification badges stay unchanged."))
                    }
                }
                if !records.isEmpty {
                    Section(text("Only on this device")) {
                        ForEach(records) { record in
                            Button {
                                selection = record
                            } label: {
                                HStack(spacing: 12) {
                                    TGHomeIconThumbnail(record: record)
                                    VStack(alignment: .leading, spacing: 3) {
                                        Text(record.name).foregroundStyle(.primary)
                                        let owner = accounts.first { $0.key == record.account }?.label
                                        Text(owner ?? text("Last used account")).foregroundStyle(.secondary).font(.footnote)
                                    }
                                    Spacer()
                                    Image(systemName: "chevron.forward").font(.footnote).foregroundStyle(.tertiary)
                                }
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .accessibilityIdentifier("homeIcon.edit")
                            .swipeActions {
                                Button(text("Remove"), systemImage: "trash", role: .destructive) { deleting = record }
                            }
                            .contextMenu {
                                Button(text("Remove"), systemImage: "trash", role: .destructive) { deleting = record }
                            }
                        }
                    }
                }
            }
            .navigationTitle(text("Custom app icon"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(text("Close")) { dismiss() } } }
            .navigationDestination(item: $selection) { icon in
                TGHomeIconEditor(initial: icon, saved: records.contains { $0.id == icon.id }, accounts: accounts, text: text)
            }
            .onAppear(perform: refresh)
            .confirmationDialog(text("Delete icon?"), isPresented: Binding(
                get: { deleting != nil }, set: { if !$0 { deleting = nil } }),
                titleVisibility: .visible, presenting: deleting) { record in
                Button(text("Remove"), role: .destructive) {
                    do { try TGHomeIconLibrary.shared.remove(record); refresh() } catch { unavailable = true }
                }
            } message: { _ in
                Text(text("The icon code works on this device only. Removing the icon here disconnects the shortcut."))
            }
            .alert(text("Error"), isPresented: $unavailable) { Button(text("Close")) {} }
        }
        .presentationDetents([.large])
    }

    private func refresh() {
        do { records = try TGHomeIconLibrary.shared.all() } catch { unavailable = true }
    }
}

@available(iOS 17.0, *)
private struct TGHomeIconThumbnail: View {
    let record: TGHomeIcon
    @State private var picture: UIImage?

    var body: some View {
        Group {
            if let picture {
                TGHomeIconArtwork(icon: record, image: picture, side: 46)
            } else {
                Image(systemName: "photo").foregroundStyle(.secondary)
            }
        }
        .frame(width: 46, height: 46)
        .accessibilityHidden(true)
        .task(id: record.source) {
            let item = record
            let icon = await Task.detached(priority: .utility) {
                guard let data = try? TGHomeIconLibrary.shared.image(item) else { return UIImage?.none }
                return TGPhotoRender.decode(data, limit: 256)
            }.value
            if !Task.isCancelled { picture = icon }
        }
    }
}

/// The editor, thumbnails and exported PNG all use the same normalized frame. The clipping path
/// applies to the background as well as the photo; the system may apply its own outer mask later.
@available(iOS 17.0, *)
struct TGHomeIconArtwork: View {
    let icon: TGHomeIcon
    let image: UIImage
    let side: CGFloat

    var body: some View {
        let size = icon.imageSize(image.size, side: side)
        let offset = icon.position(CGSize(width: icon.x, height: icon.y), image: image.size)
        ZStack {
            switch icon.background {
            case .transparent: Color.clear
            case .color: Color(hex: icon.first)
            case .gradient:
                let angle = icon.angle * .pi / 180
                let length = 0.5 * (abs(sin(angle)) + abs(cos(angle)))
                let x = cos(angle) * length, y = sin(angle) * length
                LinearGradient(colors: [Color(hex: icon.first), Color(hex: icon.last)],
                               startPoint: UnitPoint(x: 0.5 - x, y: 0.5 - y),
                               endPoint: UnitPoint(x: 0.5 + x, y: 0.5 + y))
            }
            Image(uiImage: image).resizable().interpolation(.high)
                .frame(width: size.width, height: size.height)
                .rotationEffect(.degrees(Double(icon.turns) * 90))
                .offset(x: offset.width * side, y: offset.height * side)
        }
        .frame(width: side, height: side)
        .clipShape(RoundedRectangle(cornerRadius: side * icon.corner, style: icon.shape == .circle ? .circular : .continuous))
        .environment(\.layoutDirection, .leftToRight)
    }

    @MainActor static func render(icon: TGHomeIcon, image: UIImage) -> UIImage? {
        let renderer = ImageRenderer(content: Self(icon: icon, image: image, side: 1024))
        renderer.scale = 1
        renderer.isOpaque = false
        return renderer.uiImage
    }
}

@available(iOS 17.0, *)
private struct TGHomeIconCanvas: View {
    @Binding var icon: TGHomeIcon
    let image: UIImage
    let side: CGFloat
    let text: (String) -> String
    @GestureState private var drag: CGSize = .zero
    @GestureState private var pinch: CGFloat = 1

    private var current: TGHomeIcon {
        var next = icon
        next.zoom = max(0.25, min(5, icon.zoom * pinch))
        next.x += drag.width / side
        next.y += drag.height / side
        return next
    }

    var body: some View {
        TGHomeIconArtwork(icon: current, image: image, side: side)
            .background {
                RoundedRectangle(cornerRadius: 16).fill(.quaternary)
                    .overlay { RoundedRectangle(cornerRadius: 16).strokeBorder(.tertiary, style: StrokeStyle(dash: [4, 4])) }
            }
            .contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 1)
                .updating($drag) { value, state, _ in state = value.translation }
                .onEnded { value in
                    let delta = CGSize(width: icon.x + value.translation.width / side, height: icon.y + value.translation.height / side)
                    let position = icon.position(delta, image: image.size)
                    icon.x = position.width
                    icon.y = position.height
                })
            .simultaneousGesture(MagnifyGesture()
                .updating($pinch) { value, state, _ in state = value.magnification }
                .onEnded { value in icon.zoom = max(0.25, min(5, icon.zoom * value.magnification)) })
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(text("Preview"))
            .accessibilityValue(icon.name)
    }
}

@available(iOS 17.0, *)
private struct TGHomeIconEditor: View {
    let saved: Bool
    let accounts: [TGHomeAccount]
    let text: (String) -> String
    @Environment(\.dismiss) private var dismiss
    @Environment(\.verticalSizeClass) private var vertical
    // Each navigation entry owns a single working copy. Cancellation leaves the saved icon intact.
    @State private var icon: TGHomeIcon
    @State private var revision: UInt64
    @State private var image: UIImage?
    @State private var replaced = false
    @State private var busy = false
    @State private var error: String?
    @State private var resetting = false
    @State private var picker: PhotosPickerItem?
    @State private var camera = false
    @State private var files = false
    @FocusState private var typing: Bool
    @State private var flow: TGHomeIcon?
    @State private var method: Method = .automatic
    private enum Method: String, CaseIterable {
        case automatic = "Automatic", shortcut = "Apple Shortcuts", export = "Export icon"
    }

    init(initial: TGHomeIcon, saved: Bool, accounts: [TGHomeAccount], text: @escaping (String) -> String) {
        self.saved = saved
        self.accounts = accounts
        self.text = text
        _icon = State(initialValue: initial)
        _revision = State(initialValue: TGHomeIconLibrary.shared.revision)
    }

    var body: some View {
        VStack(spacing: 0) {
            if !typing { preview }
            Form {
                let gallery = text("Gallery")
                Section {
                    PhotosPicker(selection: $picker, matching: .images, preferredItemEncoding: .current) {
                        Label(gallery, systemImage: "photo.on.rectangle")
                    }
                    .accessibilityIdentifier("homeIcon.gallery")
                    Button(text("Files"), systemImage: "folder") { files = true }
                    if UIImagePickerController.isSourceTypeAvailable(.camera) {
                        Button(text("Camera"), systemImage: "camera", action: openCamera)
                    }
                    Button(text("Clipboard"), systemImage: "doc.on.clipboard", action: paste)
                        .accessibilityIdentifier("homeIcon.paste")
                } header: {
                    Text(text("Choose a photo"))
                }
                if let image {
                    TGHomeIconAdjustments(icon: $icon, image: image, text: text)
                    preferences
                }
            }
            .scrollDismissesKeyboard(.interactively)
        }
        .disabled(busy)
        .navigationTitle(text(saved ? "Edit" : "New icon"))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button(text("Save")) { save(next: false) }
                    .disabled(image == nil || busy)
                    .accessibilityIdentifier("homeIcon.save")
            }
        }
        .fileImporter(isPresented: $files, allowedContentTypes: [.image]) { result in
            do { let url = try result.get(); importImage { try Self.read(url, scoped: true) } }
            catch { showError("Could not open the file.") }
        }
        .fullScreenCover(isPresented: $camera) {
            TGHomeIconCamera { shot in
                camera = false
                if let shot { importImage { shot.jpegData(compressionQuality: 0.97) } }
            }.ignoresSafeArea()
        }
        .onChange(of: picker) { _, selected in
            guard let selected else { return }
            picker = nil
            importImage {
                guard let copy = try await selected.loadTransferable(type: TGPickedFile.self) else { return nil }
                defer { try? FileManager.default.removeItem(at: copy.url.deletingLastPathComponent()) }
                return try Self.read(copy.url, scoped: false)
            }
        }
        .task {
            guard saved, image == nil, !busy else { return }
            let item = icon
            importImage(existing: true) { try TGHomeIconLibrary.shared.image(item) }
        }
        .confirmationDialog(text("Reset this design?"), isPresented: $resetting, titleVisibility: .visible) {
            Button(text("Reset"), role: .destructive) { icon.reset() }
        }
        .alert(text(error ?? "Error"), isPresented: Binding(get: { error != nil }, set: { if !$0 { error = nil } })) {
            Button(text("Close")) { error = nil }
        }
        .sheet(item: $flow) { draft in
            if let image {
                TGIconDelivery(icon: draft, image: image,
                               shortcut: method != .export && !TGMac.running, text: text)
            }
        }
    }

    @ViewBuilder private var preview: some View {
        let compact = vertical == .compact
        VStack(spacing: 7) {
            if let image {
                TGHomeIconCanvas(icon: $icon, image: image, side: compact ? 76 : 152, text: text)
                Text(icon.name).lineLimit(1).font(.subheadline)
                if !compact { Text(text("Drag to move. Pinch to zoom.")).font(.caption).foregroundStyle(.secondary) }
            } else {
                Image(systemName: "photo.badge.plus")
                    .font(.system(size: compact ? 34 : 56)).foregroundStyle(.tint).accessibilityHidden(true)
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, compact ? 6 : 14)
        .padding(.horizontal)
        .background(Color(uiColor: .secondarySystemGroupedBackground))
        .overlay { if busy { ProgressView().padding().background(.regularMaterial, in: .circle) } }
    }

    @ViewBuilder private var preferences: some View {
        Section {
            TextField(text("Name"), text: $icon.title)
                .focused($typing)
                .submitLabel(.done)
                .onSubmit { typing = false }
                .onChange(of: icon.title) { _, value in
                    if value.count > 60 { icon.title = String(value.prefix(60)) }
                }
                .accessibilityLabel(text("Name"))
            if !TGMac.running {
                Picker(text("Account to open"), selection: $icon.account) {
                    Text(text("Last used account")).tag("")
                    ForEach(accounts) { account in Text(account.label).tag(account.key) }
                }
                Picker(text("Home screen"), selection: $method) {
                    ForEach(Method.allCases, id: \.self) { Text(text($0.rawValue)).tag($0) }
                }
            }
            Button(text("Save and continue")) { save(next: true) }
                .accessibilityIdentifier("homeIcon.continue")
            Button(text("Reset"), role: .destructive) { resetting = true }
        } header: { Text(text("Home screen")) }
    }

    private func showError(_ key: String) { error = key }

    private func openCamera() {
        Task {
            if await AVCaptureDevice.requestAccess(for: .video) { camera = true }
            else { showError("Allow camera access in Settings.") }
        }
    }

    private func paste() {
        // Never inspect the pasteboard until the explicit button tap.
        guard let photo = UIPasteboard.general.image else { return showError("No image on the clipboard.") }
        importImage { photo.pngData() }
    }

    private nonisolated static func read(_ url: URL, scoped: Bool) throws -> Data {
        let granted = scoped && url.startAccessingSecurityScopedResource()
        defer { if granted { url.stopAccessingSecurityScopedResource() } }
        let info = try url.resourceValues(forKeys: [.fileSizeKey, .isRegularFileKey])
        guard info.isRegularFile == true, let size = info.fileSize, size > 0, size <= 64 * 1024 * 1024 else {
            throw CocoaError(.fileReadTooLarge)
        }
        return try Data(contentsOf: url, options: .mappedIfSafe)
    }

    private func importImage(existing: Bool = false, source: @escaping @Sendable () async throws -> Data?) {
        guard !busy else { return }
        busy = true
        Task {
            let result: UIImage? = await Task.detached(priority: .userInitiated) {
                guard let data = try? await source(), data.count <= 64 * 1024 * 1024 else { return nil }
                return TGPhotoRender.decode(data, limit: 1536)
            }.value
            busy = false
            guard let result else { return showError("Could not open the file.") }
            image = result
            if !existing { replaced = true; icon.clearCrop() }
        }
    }

    private func save(next: Bool) {
        guard let image, !busy else { return }
        busy = true
        let draft = icon
        let replace = replaced
        let expected = revision
        Task {
            defer { busy = false }
            do {
                let item = try await Task.detached(priority: .userInitiated) {
                    let png = replace ? image.pngData() : nil
                    if replace, png == nil { throw CocoaError(.fileWriteUnknown) }
                    return try TGHomeIconLibrary.shared.save(draft, png: png, expected: expected)
                }.value
                icon = item
                replaced = false
                if next { flow = item } else { dismiss() }
            } catch { showError("Could not save changes.") }
        }
    }
}

@available(iOS 17.0, *)
private struct TGHomeIconAdjustments: View {
    @State private var firstOrigin = TGWindowReference()
    @State private var lastOrigin = TGWindowReference()
    @Binding var icon: TGHomeIcon
    let image: UIImage
    let text: (String) -> String

    var body: some View {
        Section(text("Crop")) {
            let limit = icon.position(CGSize(width: 3, height: 3), image: image.size)
            adjustment("Zoom", value: $icon.zoom, range: 0.25...5)
                .onChange(of: icon.zoom) { _, _ in
                    let center = icon.position(CGSize(width: icon.x, height: icon.y), image: image.size)
                    icon.x = center.width
                    icon.y = center.height
                }
            adjustment("Horizontal", value: $icon.x, range: -limit.width...limit.width)
            adjustment("Vertical", value: $icon.y, range: -limit.height...limit.height)
            Button(text("Rotate"), systemImage: "rotate.right") {
                icon.turns = (icon.turns + 1) % 4
                (icon.x, icon.y) = (-icon.y, icon.x)
            }
            .accessibilityIdentifier("homeIcon.rotate")
        }
        Section(text("Shape")) {
            Picker(text("Shape"), selection: $icon.shape) {
                ForEach(TGHomeIcon.Shape.allCases, id: \.self) { Text(text($0.rawValue)).tag($0) }
            }
            if icon.shape == .rounded { adjustment("Corners", value: $icon.radius, range: 0...0.5) }
            Picker(text("Background"), selection: $icon.background) {
                ForEach(TGHomeIcon.Background.allCases, id: \.self) { Text(text($0.rawValue)).tag($0) }
            }
            if icon.background != .transparent { color($icon.first, index: 1) }
            if icon.background == .gradient {
                color($icon.last, index: 2)
                adjustment("Angle", value: $icon.angle, range: 0...360)
            }
        }
    }

    private func adjustment(_ key: String, value: Binding<Double>, range: ClosedRange<Double>) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack {
                Text(text(key))
                Spacer()
                Text(key == "Angle" ? "\(Int(value.wrappedValue))°" : "\(Int((value.wrappedValue * 100).rounded()))%")
                    .monospacedDigit().foregroundStyle(.secondary)
            }
            Slider(value: value, in: range).accessibilityLabel(text(key))
        }
    }

    private func color(_ binding: Binding<String>, index: Int) -> some View {
        let title = text("Color") + " \(index)"
        let origin = index == 1 ? firstOrigin : lastOrigin
        return Button {
            TGColourPicker.present(title: title, colour: Color(hex: binding.wrappedValue), in: origin.window) { hex in
                binding.wrappedValue = hex
                return true
            }
        } label: {
            HStack {
                Text(title)
                Spacer()
                Text(binding.wrappedValue.uppercased()).font(.footnote.monospaced())
                Circle().fill(Color(hex: binding.wrappedValue)).frame(width: 28, height: 28)
            }.contentShape(Rectangle())
        }.buttonStyle(.plain)
        .background { TGWindowAnchor(owner: origin).frame(width: 0, height: 0) }
    }
}

@available(iOS 17.0, *)
private struct TGHomeIconCamera: UIViewControllerRepresentable {
    let finish: (UIImage?) -> Void
    func makeCoordinator() -> Coordinator { Coordinator(finish) }
    func makeUIViewController(context: Context) -> UIImagePickerController {
        let camera = UIImagePickerController()
        camera.sourceType = .camera
        camera.mediaTypes = [UTType.image.identifier]
        camera.delegate = context.coordinator
        return camera
    }
    func updateUIViewController(_ controller: UIImagePickerController, context: Context) {}
    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let finish: (UIImage?) -> Void
        init(_ finish: @escaping (UIImage?) -> Void) { self.finish = finish }
        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { finish(nil) }
        func imagePickerController(_ picker: UIImagePickerController,
                                   didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            finish(info[.originalImage] as? UIImage)
        }
    }
}

private struct TGIconDocument: FileDocument {
    static var readableContentTypes: [UTType] { [.png] }
    let png: Data
    init(_ png: Data) { self.png = png }
    init(configuration: ReadConfiguration) throws {
        guard let data = configuration.file.regularFileContents else { throw CocoaError(.fileReadCorruptFile) }
        png = data
    }
    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper { FileWrapper(regularFileWithContents: png) }
}

@available(iOS 17.0, *)
private struct TGIconDelivery: View {
    let icon: TGHomeIcon
    let image: UIImage
    let shortcut: Bool
    let text: (String) -> String
    @Environment(\.dismiss) private var dismiss
    @State private var document: TGIconDocument?
    @State private var exporting = false
    @State private var busy = false
    @State private var feedback = ""
    @State private var failed = false

    var body: some View {
        NavigationStack {
            List {
                Section {
                    HStack(spacing: 16) {
                        TGHomeIconArtwork(icon: icon, image: image, side: 70).accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 4) {
                            Text(icon.name).font(.headline)
                            Text("PNG · 1024 × 1024").font(.caption).foregroundStyle(.secondary)
                        }
                    }
                    Button(text("Save to Files"), systemImage: "square.and.arrow.up", action: export)
                        .accessibilityIdentifier("homeIcon.export")
                        .disabled(busy)
                    if !feedback.isEmpty { Text(text(feedback)).font(.footnote).foregroundStyle(.secondary) }
                } header: {
                    Text(text("Icon saved on this device."))
                }
                if shortcut {
                    Section {
                        Text(text("Save the PNG to Files and copy the icon code. In Shortcuts, add the TeleGraph Icon action and paste the code in ID."))
                        Button(text("Copy icon code"), systemImage: "doc.on.doc") {
                            UIPasteboard.general.setItems([[UTType.utf8PlainText.identifier: icon.code.uuidString]],
                                                           options: [.localOnly: true, .expirationDate: Date().addingTimeInterval(600)])
                            feedback = "Copied."
                        }
                        .accessibilityIdentifier("homeIcon.copy")
                        Text(text("Choose Add to Home Screen, tap the icon, select the PNG in Files and enter the name."))
                        Button(text("Create in Shortcuts"), systemImage: "arrow.up.forward.app") {
                            guard let url = URL(string: "shortcuts://create-shortcut") else { return }
                            UIApplication.shared.open(url) { success in failed = !success }
                        }
                    } header: {
                        Text(text("Apple Shortcuts"))
                    } footer: {
                        Text(text("Apple manages the name and picture in Shortcuts. To replace or remove the shortcut, edit your Home Screen."))
                    }
                } else if TGMac.running {
                    Text(text("Save the PNG, then open Get Info for the app in Finder and paste the image onto the small icon."))
                }
            }
            .navigationTitle(text(shortcut ? "Home screen" : "Export icon"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(text("Close")) { dismiss() } } }
            .fileExporter(isPresented: $exporting, document: document, contentType: .png,
                          defaultFilename: icon.name.replacingOccurrences(of: "/", with: "-")) { result in
                document = nil
                switch result {
                case .success: feedback = "Image exported."
                case .failure(let error):
                    if (error as? CocoaError)?.code != .userCancelled { failed = true }
                }
            }
            .alert(text("Unavailable on this device."), isPresented: $failed) { Button(text("Close")) {} }
        }
        .presentationDetents([.large])
    }

    private func export() {
        guard !busy, let rendered = TGHomeIconArtwork.render(icon: icon, image: image) else {
            failed = true
            return
        }
        busy = true
        Task {
            defer { busy = false }
            guard let png = await Task.detached(priority: .userInitiated, operation: { rendered.pngData() }).value else {
                failed = true
                return
            }
            document = TGIconDocument(png)
            exporting = true
        }
    }
}

private struct TGIconLanguage: Decodable {
    let lang: String
    let strings: [String: String]
}

extension TGNativeRoot {
    @MainActor private static weak var webHomeIcons: UIViewController?

    @MainActor @objc(showHomeIconsInWindow:accounts:language:)
    public static func showHomeIcons(in window: UIWindow, accounts: String, language: String) -> Bool {
        guard #available(iOS 17.0, *), !attached, webHomeIcons == nil, !window.isHidden,
              let root = window.rootViewController, root.presentedViewController == nil,
              let choices = try? JSONDecoder().decode([TGHomeAccount].self, from: Data(accounts.utf8)),
              let words = try? JSONDecoder().decode(TGIconLanguage.self, from: Data(language.utf8)) else { return false }
        let editor = TGHomeIconScreen(accounts: choices, text: { words.strings[$0] ?? $0 })
            .environment(\.locale, Locale(identifier: words.lang))
        let host = UIHostingController(rootView: editor)
        webHomeIcons = host
        root.present(host, animated: true)
        return true
    }

    @MainActor @objc(closeHomeIcons)
    public static func closeHomeIcons() {
        // Dismiss also any document picker or camera owned by the web editor, never a sibling.
        guard let editor = webHomeIcons else { return }
        webHomeIcons = nil
        editor.viewIfLoaded?.isHidden = true
        editor.presentingViewController?.dismiss(animated: false)
    }
}
