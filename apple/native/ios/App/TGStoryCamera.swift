// Capture never posts to Telegram. On success, the editor owns exactly one
// private temporary file and confirms the audience before publishing.
@preconcurrency import AVFoundation
import CoreImage
import PhotosUI
import SwiftUI
import UniformTypeIdentifiers

@available(iOS 17.0, *)
enum TGStoryLayout: String, CaseIterable {
    case one, rows, columns, three, four, six

    var symbol: String {
        switch self {
        case .one: "rectangle"
        case .rows: "rectangle.split.1x2"
        case .columns: "rectangle.split.2x1"
        case .three: "rectangle.stack"
        case .four: "square.grid.2x2"
        case .six: "square.grid.3x2"
        }
    }

    var dimensions: (cols: Int, rows: Int) {
        switch self {
        case .one: (1, 1)
        case .rows: (1, 2)
        case .columns: (2, 1)
        case .three: (1, 3)
        case .four: (2, 2)
        case .six: (2, 3)
        }
    }

    var count: Int { dimensions.cols * dimensions.rows }

    func box(_ index: Int, in size: CGSize) -> CGRect {
        let w = size.width / CGFloat(dimensions.cols)
        let h = size.height / CGFloat(dimensions.rows)
        return CGRect(x: CGFloat(index % dimensions.cols) * w, y: CGFloat(index / dimensions.cols) * h,
                      width: w, height: h)
    }

    static let videoSize = CGSize(width: 720, height: 1280)

    // The sensor's native axis can differ between lenses on the same phone.
    static func preferredFormat(rotation: CGFloat) -> CGSize {
        rotation == 90 || rotation == 270 ? CGSize(width: videoSize.height, height: videoSize.width) : videoSize
    }
}

/// Relative to the portrait viewfinder, with the origin at its top left.
/// The same placement is used for preview, JPEG and every recorded frame.
@available(iOS 17.0, *)
private struct TGStoryInset: Equatable, Sendable {
    enum Shape: String, CaseIterable, Sendable {
        case rectangle, rounded, square, circle
        var symbol: String {
            switch self {
            case .rectangle: "rectangle.portrait"
            case .rounded: "rectangle.portrait.fill"
            case .square: "square"
            case .circle: "circle"
            }
        }
        var label: String {
            switch self {
            case .rectangle: "Original"
            case .rounded: "Rounded"
            case .square: "Square"
            case .circle: "Circle"
            }
        }
    }

    let shape: Shape
    let x: CGFloat
    let y: CGFloat
    private static let key = "tg.story.inset"
    private static func height(_ shape: Shape) -> CGFloat {
        shape == .square || shape == .circle ? 0.30 * 9 / 16 : 0.30
    }

    init(shape: Shape = .rectangle, x: CGFloat = 0.195, y: CGFloat = 0.27) {
        self.shape = shape
        // Keep the frame within the canvas and clear of the top camera tools.
        let halfHeight = Self.height(shape) / 2
        self.x = min(0.825, max(0.175, x.isFinite ? x : 0.195))
        self.y = min(0.975 - halfHeight, max(0.10 + halfHeight, y.isFinite ? y : 0.27))
    }

    static func saved(in defaults: UserDefaults = .standard) -> Self {
        guard let values = defaults.dictionary(forKey: key),
              let name = values["shape"] as? String, let shape = Shape(rawValue: name),
              let x = values["x"] as? Double, let y = values["y"] as? Double else { return Self() }
        return Self(shape: shape, x: CGFloat(x), y: CGFloat(y))
    }

    func save(in defaults: UserDefaults = .standard) {
        defaults.set(["shape": shape.rawValue, "x": Double(x), "y": Double(y)], forKey: Self.key)
    }

    func moved(_ distance: CGSize, in size: CGSize) -> Self {
        guard size.width > 0, size.height > 0 else { return self }
        return Self(shape: shape, x: x + distance.width / size.width, y: y + distance.height / size.height)
    }

    func box(_ size: CGSize) -> CGRect {
        let width = size.width * 0.30
        let height = shape == .square || shape == .circle ? width : size.height * 0.30
        return CGRect(x: size.width * x - width / 2, y: size.height * y - height / 2,
                      width: width, height: height)
    }

    func radius(_ size: CGSize) -> CGFloat {
        switch shape {
        case .rectangle, .square: 0
        case .rounded: box(size).width * 0.14
        case .circle: box(size).width / 2
        }
    }
}

/// Dedicated scratch directory to match the editor's ownership convention.
@available(iOS 17.0, *)
private enum TGStoryRaster {
    static func file(_ ext: String) throws -> URL {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent("tg-story-" + UUID().uuidString,
                                                                                 isDirectory: true)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
        return folder.appendingPathComponent("story." + ext)
    }

    static func remove(_ file: URL) {
        let folder = file.deletingLastPathComponent()
        guard folder.lastPathComponent.hasPrefix("tg-story-") || folder.lastPathComponent.hasPrefix("tg-attach-"),
              folder.deletingLastPathComponent().standardizedFileURL == FileManager.default.temporaryDirectory.standardizedFileURL
        else { return }
        try? FileManager.default.removeItem(at: folder)
    }

    // Input coordinates follow SwiftUI (top to bottom), images use the Core Image origin.
    static func fill(_ image: CIImage, rect: CGRect, canvas: CGSize) -> CIImage {
        let scale = max(rect.width / image.extent.width, rect.height / image.extent.height)
        let scaled = image.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
        let target = CGRect(x: rect.minX, y: canvas.height - rect.maxY, width: rect.width, height: rect.height).integral
        let image = scaled.transformed(by: CGAffineTransform(translationX: target.midX - scaled.extent.midX,
                                                             y: target.midY - scaled.extent.midY))
        return image.cropped(to: target)
    }

    // Both streams are already upright and mirrored as appropriate by their
    // individual connections. Reuse the same mask for photos and every video frame.
    static func insetMask(_ placement: TGStoryInset) -> CIImage? {
        let size = TGStoryLayout.videoSize
        guard placement.radius(size) > 0 else { return nil }
        let box = placement.box(size)
        let target = CGRect(x: box.minX, y: size.height - box.maxY, width: box.width, height: box.height)
        return CIFilter(name: "CIRoundedRectangleGenerator", parameters: [
            "inputExtent": CIVector(cgRect: target), "inputRadius": placement.radius(size),
            "inputColor": CIColor.white
        ])?.outputImage
    }

    static func dual(_ main: CIImage, _ second: CIImage, placement: TGStoryInset, mask: CIImage?) -> CIImage {
        let size = TGStoryLayout.videoSize
        let base = fill(main, rect: CGRect(origin: .zero, size: size), canvas: size)
        let small = fill(second, rect: placement.box(size), canvas: size)
        guard let mask else { return small.composited(over: base) }
        return small.applyingFilter("CISourceInCompositing", parameters: [kCIInputBackgroundImageKey: mask])
            .composited(over: base)
    }

    static func save(_ image: CIImage, using context: CIContext) throws -> URL {
        let url = try file("jpg")
        do {
            try context.writeJPEGRepresentation(of: image, to: url, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!,
                                                options: [.init(rawValue: kCGImageDestinationLossyCompressionQuality as String): 0.91])
            return url
        } catch { remove(url); throw error }
    }

    static func collage(_ shots: [URL], layout: TGStoryLayout) throws -> URL {
        guard layout.count == shots.count else { throw CocoaError(.fileReadCorruptFile) }
        let size = CGSize(width: 1080, height: 1920)
        var result = CIImage(color: .black).cropped(to: CGRect(origin: .zero, size: size))
        for (index, url) in shots.enumerated() {
            guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
                  let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                    kCGImageSourceCreateThumbnailFromImageAlways: true,
                    kCGImageSourceCreateThumbnailWithTransform: true,
                    kCGImageSourceThumbnailMaxPixelSize: 1920
                  ] as CFDictionary) else { throw CocoaError(.fileReadCorruptFile) }
            let rect = layout.box(index, in: size)
            result = fill(CIImage(cgImage: image), rect: rect, canvas: size).composited(over: result)
        }
        return try save(result, using: CIContext(options: [.cacheIntermediates: false]))
    }
}

/// Both lenses and their timestamps enter one writer. No raw second video
/// or microphone recording survives. All methods except finish run on the camera queue.
@available(iOS 17.0, *)
private final class TGStoryWriter: @unchecked Sendable {
    let url: URL
    private let writer: AVAssetWriter
    private let video: AVAssetWriterInput
    private let audio: AVAssetWriterInput?
    private let adaptor: AVAssetWriterInputPixelBufferAdaptor
    private var start: CMTime?
    private let size = TGStoryLayout.videoSize

    init(url: URL, microphone: Bool) throws {
        self.url = url
        writer = try AVAssetWriter(outputURL: url, fileType: .mp4)
        video = AVAssetWriterInput(mediaType: .video, outputSettings: [
            AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: Int(size.width), AVVideoHeightKey: Int(size.height),
            AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 3_600_000]])
        video.expectsMediaDataInRealTime = true
        adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: video, sourcePixelBufferAttributes: [
            kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
            kCVPixelBufferWidthKey as String: Int(size.width), kCVPixelBufferHeightKey as String: Int(size.height),
            kCVPixelBufferIOSurfacePropertiesKey as String: [:] as [String: String]])
        guard writer.canAdd(video) else { throw CocoaError(.fileWriteUnknown) }
        writer.add(video)
        if microphone {
            let sound = AVAssetWriterInput(mediaType: .audio, outputSettings: [
                AVFormatIDKey: kAudioFormatMPEG4AAC, AVNumberOfChannelsKey: 1,
                AVSampleRateKey: 44100, AVEncoderBitRateKey: 96000])
            sound.expectsMediaDataInRealTime = true
            guard writer.canAdd(sound) else { throw CocoaError(.fileWriteUnknown) }
            writer.add(sound)
            audio = sound
        } else { audio = nil }
        guard writer.startWriting() else { throw CocoaError(.fileWriteUnknown) }
    }

    func appendAudio(_ buffer: CMSampleBuffer) {
        guard let start, buffer.presentationTimeStamp >= start, writer.status == .writing,
              let audio, audio.isReadyForMoreMediaData else { return }
        audio.append(buffer)
    }

    func frame(_ image: CIImage, at time: CMTime, using context: CIContext) -> Bool {
        guard writer.status == .writing else { return false }
        if start == nil { start = time; writer.startSession(atSourceTime: time) }
        guard video.isReadyForMoreMediaData else { return true }
        var pixel: CVPixelBuffer?
        guard let pool = adaptor.pixelBufferPool,
              CVPixelBufferPoolCreatePixelBuffer(kCFAllocatorDefault, pool, &pixel) == kCVReturnSuccess, let pixel else { return true }
        context.render(image, to: pixel)
        return adaptor.append(pixel, withPresentationTime: time)
    }

    func cancel() {
        if writer.status == .writing { writer.cancelWriting() }
        TGStoryRaster.remove(url)
    }

    func finish(_ done: @escaping @Sendable (URL?) -> Void) {
        guard start != nil, writer.status == .writing else { cancel(); done(nil); return }
        video.markAsFinished()
        audio?.markAsFinished()
        writer.finishWriting { [self] in
            if writer.status == .completed { done(url) }
            else { TGStoryRaster.remove(url); done(nil) }
        }
    }
}

/// Single serial queue for configuration, camera callbacks, image composition
/// and writer state. The display renderers accept buffers on this queue. They
/// drop late frames instead of accumulating compressed photos on the main actor.
@available(iOS 17.0, *)
private final class TGStoryCapture: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate,
                                    AVCaptureAudioDataOutputSampleBufferDelegate, @unchecked Sendable {
    enum Event: Sendable { case ready(dual: Bool, light: Bool), unavailable, file(URL?), failed }
    typealias Callback = @MainActor @Sendable (Event) -> Void
    let main: AVSampleBufferDisplayLayer
    let inset: AVSampleBufferDisplayLayer
    private let mainRenderer: AVSampleBufferVideoRenderer
    private let insetRenderer: AVSampleBufferVideoRenderer

    @MainActor init(main: AVSampleBufferDisplayLayer, inset: AVSampleBufferDisplayLayer) {
        self.main = main
        self.inset = inset
        mainRenderer = main.sampleBufferRenderer
        insetRenderer = inset.sampleBufferRenderer
        super.init()
    }

    private let queue = DispatchQueue(label: "org.tgas.story.camera", qos: .userInitiated)
    private lazy var context = CIContext(options: [.cacheIntermediates: false])
    private var placement = TGStoryInset()
    private var insetMask: CIImage?
    private var send: Callback?
    private var session: AVCaptureSession?
    private var primary: AVCaptureVideoDataOutput?
    private var other: AVCaptureVideoDataOutput?
    private var torch: AVCaptureDevice?
    private var last: CVPixelBuffer?
    private var second: CVPixelBuffer?
    private var audio: AVCaptureAudioDataOutput?
    private var notified = false
    private var writer: TGStoryWriter?

    static var dualSupported: Bool {
        guard AVCaptureMultiCamSession.isMultiCamSupported else { return false }
        let discovery = AVCaptureDevice.DiscoverySession(deviceTypes: [.builtInWideAngleCamera], mediaType: .video, position: .unspecified)
        return discovery.supportedMultiCamDeviceSets.contains { pair in
            pair.contains { $0.position == .front } && pair.contains { $0.position == .back }
        }
    }

    private func signal(_ event: Event) {
        guard let send else {
            if case let .file(url?) = event { TGStoryRaster.remove(url) }
            return
        }
        Task { @MainActor in send(event) }
    }

    func start(front: Bool, dual: Bool, microphone: Bool, flash: Bool, callback: @escaping Callback) {
        queue.async { [self] in
            shutdown()
            send = callback
            do {
                do { try configure(front: front, dual: dual, microphone: microphone) }
                catch where dual {
                    shutdown()
                    send = callback
                    try configure(front: front, dual: false, microphone: microphone)
                }
                guard let session else { throw CocoaError(.fileReadUnknown) }
                session.startRunning()
                guard session.isRunning else { throw CocoaError(.fileReadUnknown) }
                light(flash)
            } catch {
                signal(.unavailable)
                shutdown()
            }
        }
    }

    private func configure(front: Bool, dual: Bool, microphone: Bool) throws {
        let session = dual ? AVCaptureMultiCamSession() : AVCaptureSession()
        self.session = session
        session.beginConfiguration()
        do {
            if !dual, session.canSetSessionPreset(.hd1920x1080) { session.sessionPreset = .hd1920x1080 }
            primary = try addCamera(front: front, dual: dual, to: session)
            if dual { other = try addCamera(front: !front, dual: true, to: session) }
            if microphone {
                guard let mic = AVCaptureDevice.default(for: .audio) else { throw CocoaError(.fileReadUnknown) }
                let input = try AVCaptureDeviceInput(device: mic)
                let output = AVCaptureAudioDataOutput()
                guard session.canAddInput(input) else { throw CocoaError(.fileReadUnknown) }
                session.addInput(input)
                guard session.canAddOutput(output) else { throw CocoaError(.fileReadUnknown) }
                session.addOutput(output)
                output.setSampleBufferDelegate(self, queue: queue)
                guard output.connection(with: .audio) != nil else { throw CocoaError(.fileReadUnknown) }
                audio = output
            }
        } catch { session.commitConfiguration(); throw error }
        session.commitConfiguration()
        if let multi = session as? AVCaptureMultiCamSession, multi.hardwareCost > 1 {
            throw CocoaError(.fileReadUnknown)
        }
        NotificationCenter.default.addObserver(self, selector: #selector(interrupted(_:)),
                                                name: AVCaptureSession.runtimeErrorNotification, object: session)
        NotificationCenter.default.addObserver(self, selector: #selector(interrupted(_:)),
                                                name: AVCaptureSession.wasInterruptedNotification, object: session)
    }

    @objc private func interrupted(_ note: Notification) {
        guard let source = note.object as? AVCaptureSession else { return }
        queue.async { [self] in
            guard source === session else { return }
            signal(.unavailable)
            shutdown()
        }
    }

    private func addCamera(front: Bool, dual: Bool, to session: AVCaptureSession) throws -> AVCaptureVideoDataOutput {
        let preferred = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: front ? .front : .back)
        guard let device = preferred ?? (dual ? nil : AVCaptureDevice.default(for: .video)) else { throw CocoaError(.fileReadUnknown) }
        let input = try AVCaptureDeviceInput(device: device)
        guard session.canAddInput(input) else { throw CocoaError(.fileReadUnknown) }
        session.addInputWithNoConnections(input)
        let coordinator = AVCaptureDevice.RotationCoordinator(device: device, previewLayer: nil)
        let rotation: CGFloat
        #if compiler(>=6.4) && !targetEnvironment(macCatalyst)
        if #available(iOS 27.0, *) {
            // Story canvases stay portrait even when the phone is held flat.
            rotation = coordinator.videoRotationAngleRelative(toDeviceOrientation: .portrait)
        } else {
            rotation = coordinator.videoRotationAngleForHorizonLevelCapture
        }
        #else
        rotation = coordinator.videoRotationAngleForHorizonLevelCapture
        #endif
        if dual {
            let preferredSize = TGStoryLayout.preferredFormat(rotation: rotation)
            let formats = device.formats.filter { value in
                let size = value.formatDescription.dimensions
                return value.isMultiCamSupported && max(size.width, size.height) == 1280 && min(size.width, size.height) == 720 &&
                    value.videoSupportedFrameRateRanges.contains { $0.minFrameRate <= 30 && $0.maxFrameRate >= 30 }
            }
            guard let format = formats.first(where: {
                $0.formatDescription.dimensions.width == Int32(preferredSize.width)
            }) ?? formats.first else { throw CocoaError(.fileReadUnknown) }
            try device.lockForConfiguration()
            device.activeFormat = format
            device.activeVideoMinFrameDuration = CMTime(value: 1, timescale: 30)
            device.activeVideoMaxFrameDuration = CMTime(value: 1, timescale: 30)
            device.unlockForConfiguration()
        }
        if device.hasTorch { torch = device }
        let output = AVCaptureVideoDataOutput()
        output.alwaysDiscardsLateVideoFrames = true
        output.videoSettings = [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange]
        guard session.canAddOutput(output), let port = input.ports.first(where: { $0.mediaType == .video })
        else { throw CocoaError(.fileReadUnknown) }
        session.addOutputWithNoConnections(output)
        let connection = AVCaptureConnection(inputPorts: [port], output: output)
        guard session.canAddConnection(connection) else { throw CocoaError(.fileReadUnknown) }
        session.addConnection(connection)
        // Set the absolute angle once, before startRunning. AVCaptureVideoDataOutput
        // physically rotates its buffers, including those enqueued for the preview.
        guard connection.isVideoRotationAngleSupported(rotation) else { throw CocoaError(.fileReadUnknown) }
        connection.videoRotationAngle = rotation
        if connection.isVideoMirroringSupported {
            connection.automaticallyAdjustsVideoMirroring = false
            connection.isVideoMirrored = device.position == .front
        }
        output.setSampleBufferDelegate(self, queue: queue)
        return output
    }

    private func light(_ enabled: Bool) {
        guard let torch, torch.isTorchAvailable, (try? torch.lockForConfiguration()) != nil else { return }
        defer { torch.unlockForConfiguration() }
        if enabled { try? torch.setTorchModeOn(level: 0.6) }
        else { torch.torchMode = .off }
    }

    func setLight(_ value: Bool) { queue.async { self.light(value) } }

    func setInset(_ value: TGStoryInset) {
        queue.async { [self] in
            guard value != placement else { return }
            placement = value
            insetMask = TGStoryRaster.insetMask(value)
        }
    }

    private func shutdown() {
        NotificationCenter.default.removeObserver(self)
        light(false)
        session?.stopRunning()
        primary = nil; other = nil; torch = nil
        last = nil; second = nil
        writer?.cancel()
        writer = nil
        session = nil
        audio = nil
        notified = false
        send = nil
        mainRenderer.flush(removingDisplayedImage: true)
        insetRenderer.flush(removingDisplayedImage: true)
    }

    func stop() { queue.async { self.shutdown() } }

    func photo() {
        queue.async { [self] in
            guard let last, writer == nil else { signal(.failed); return }
            // Keep the entire sensor framing for a collage cell. The editor
            // sets the crop to the aspect ratio shown in each cell.
            let dimensions = CGSize(width: CVPixelBufferGetWidth(last), height: CVPixelBufferGetHeight(last))
            let image = composite(last, size: dimensions)
            signal(.file(try? TGStoryRaster.save(image, using: context)))
        }
    }

    func record() {
        queue.async { [self] in
            guard notified, writer == nil, let file = try? TGStoryRaster.file("mp4") else { signal(.failed); return }
            do { writer = try TGStoryWriter(url: file, microphone: audio != nil) }
            catch { TGStoryRaster.remove(file); signal(.failed) }
        }
    }

    func finish() {
        queue.async { [self] in
            guard let active = writer, let send else { signal(.failed); return }
            writer = nil
            active.finish { url in Task { @MainActor in send(.file(url)) } }
        }
    }

    private func composite(_ source: CVPixelBuffer, size: CGSize) -> CIImage {
        let image = CIImage(cvPixelBuffer: source)
        if let second {
            return TGStoryRaster.dual(image, CIImage(cvPixelBuffer: second), placement: placement, mask: insetMask)
        }
        return TGStoryRaster.fill(image, rect: CGRect(origin: .zero, size: size), canvas: size)
    }

    func captureOutput(_ output: AVCaptureOutput, didOutput sample: CMSampleBuffer, from connection: AVCaptureConnection) {
        guard session?.isRunning == true else { return }
        if output is AVCaptureAudioDataOutput {
            if output === audio { writer?.appendAudio(sample) }
            return
        }
        guard let buffer = sample.imageBuffer, output === primary || output === other else { return }
        let renderer = output === primary ? mainRenderer : insetRenderer
        if renderer.isReadyForMoreMediaData { renderer.enqueue(sample) }
        if output === other { second = buffer; return }
        last = buffer
        guard other == nil || second != nil else { return }
        if !notified {
            signal(.ready(dual: other != nil, light: torch?.isTorchAvailable == true))
            notified = true
        }
        if let writer, !writer.frame(composite(buffer, size: TGStoryLayout.videoSize),
                                     at: sample.presentationTimeStamp, using: context) {
            writer.cancel()
            self.writer = nil
            signal(.failed)
        }
    }
}

@available(iOS 17.0, *)
private struct TGStoryViewfinder: UIViewRepresentable {
    let source: AVSampleBufferDisplayLayer

    final class Holder: UIView {
        weak var preview: AVSampleBufferDisplayLayer?
        override func layoutSubviews() {
            super.layoutSubviews()
            CATransaction.begin()
            CATransaction.setDisableActions(true)
            preview?.frame = bounds
            CATransaction.commit()
        }
    }

    func makeUIView(context: Context) -> Holder {
        let host = Holder()
        source.videoGravity = .resizeAspectFill
        host.layer.addSublayer(source)
        host.preview = source
        host.clipsToBounds = true
        return host
    }
    func updateUIView(_ host: Holder, context: Context) {}
}

@available(iOS 17.0, *)
struct TGStoryCamera: View {
    private enum Mode: String, CaseIterable { case photo = "Photo", video = "Video", live = "Live" }

    @ObservedObject var store: TGStore
    let done: (URL) -> Void
    @Environment(\.dismiss) private var dismiss
    @Environment(\.scenePhase) private var phase
    @State private var camera = TGStoryCapture(main: .init(), inset: .init())
    @State private var placement = TGStoryInset.saved()
    @GestureState private var translation = CGSize.zero
    @State private var mode: Mode = .photo
    @State private var owner = ""
    @State private var revision = -1
    @State private var generation = 0
    @State private var visible = false
    @State private var ready = false
    @State private var light = false
    @State private var flash = false
    @State private var mic = true
    @State private var dual = false
    @State private var front = false
    @State private var recording: Date?
    @State private var busy = false
    @State private var notice = ""
    @State private var item: PhotosPickerItem?
    @State private var library = false
    @State private var files = false
    @State private var live = false
    @State private var leaveAfterLive = false
    @State private var discard = false
    @State private var layout = TGStoryLayout.one
    @State private var shots: [URL] = []
    @State private var thumbnails: [UIImage] = []
    @State private var importing: Task<Void, Never>?

    private var current: Bool {
        visible && !store.locked && store.stage == .ready && owner == store.account && revision == store.revision
    }

    private var locked: Bool { busy || recording != nil }
    private var video: Bool { mode == .video }
    private var collage: Bool { layout != .one }

    var body: some View {
        VStack(spacing: 0) {
            GeometryReader { geo in
                let height = min(geo.size.height, geo.size.width * 16 / 9)
                let size = CGSize(width: height * 9 / 16, height: height)
                ZStack {
                    viewfinder(size).clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
                    VStack {
                        tools
                        Spacer()
                        if !notice.isEmpty {
                            Button {
                                if notice.hasPrefix("Allow "), let url = URL(string: UIApplication.openSettingsURLString) {
                                    UIApplication.shared.open(url)
                                } else { configure() }
                            } label: {
                                Text(store.t(notice)).font(.callout).multilineTextAlignment(.center)
                                    .padding(12).background(.black.opacity(0.65), in: RoundedRectangle(cornerRadius: 16))
                            }
                            .padding(8)
                        }
                        if busy { ProgressView().tint(.white) }
                        Spacer()
                        if let recording {
                            Text(recording, style: .timer).monospacedDigit().font(.body.bold())
                                .frame(width: 76).padding(6).background(.red, in: Capsule())
                        }
                    }
                    .padding(12)
                }
                .frame(width: min(geo.size.width, max(300, size.width)), height: height)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            controls.frame(maxWidth: 450)
        }
        .background(Color.black.ignoresSafeArea())
        .foregroundStyle(.white)
        .preferredColorScheme(.dark)
        .interactiveDismissDisabled(locked || !shots.isEmpty)
        .confirmationDialog(store.t("Discard collage?"), isPresented: $discard, titleVisibility: .visible) {
            Button(store.t("Cerrar"), role: .destructive) { close() }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .photosPicker(isPresented: $library, selection: $item, matching: collage ? .images : .any(of: [.images, .videos]),
                      preferredItemEncoding: .compatible)
        .onChange(of: item) { _, selected in
            guard let selected else { return }
            item = nil
            load { try await selected.loadTransferable(type: TGPickedFile.self)?.url }
        }
        .fileImporter(isPresented: $files, allowedContentTypes: collage ? [.image] : [.image, .movie]) { result in
            guard let url = try? result.get() else { return }
            load {
                try await Task.detached(priority: .userInitiated) {
                    let access = url.startAccessingSecurityScopedResource()
                    defer { if access { url.stopAccessingSecurityScopedResource() } }
                    return try tgTemporaryCopy(of: url)
                }.value
            }
        }
        .fullScreenCover(isPresented: $live, onDismiss: {
            if leaveAfterLive { close() } else { configure() }
        }) {
            TGStoryLive(store: store) { leaveAfterLive = true }
        }
        .onAppear {
            if !visible {
                visible = true
                owner = store.account ?? ""
                revision = store.revision
            }
            camera.setInset(placement)
            configure()
        }
        .onChange(of: phase) { _, state in
            if state == .background { stop() }
            else if state == .active, !ready && !live && !locked { configure() }
        }
        .onChange(of: store.revision) { close() }
        .onChange(of: store.locked) { _, locked in if locked { close() } }
        .onDisappear {
            stop()
            if !live && !library && !files { dispose() }
        }
        .task(id: recording) {
            guard recording != nil else { return }
            do { try await Task.sleep(for: .seconds(60)) } catch { return }
            if recording != nil { capture() }
        }
    }

    @ViewBuilder private func viewfinder(_ size: CGSize) -> some View {
        ZStack(alignment: .topLeading) {
            Color(white: 0.075)
            ForEach(0..<layout.count, id: \.self) { index in
                let tile = layout.box(index, in: size)
                Group {
                    if thumbnails.indices.contains(index) {
                        Image(uiImage: thumbnails[index]).resizable().scaledToFill()
                    } else if index == thumbnails.count {
                        TGStoryViewfinder(source: camera.main)
                    } else { Color(white: 0.14) }
                }
                .frame(width: tile.width, height: tile.height)
                .clipped()
                .accessibilityHidden(true)
                .overlay { if collage { Rectangle().stroke(.white.opacity(0.55), lineWidth: 1) } }
                .offset(x: tile.minX, y: tile.minY)
            }
            if dual && !collage {
                secondary(size)
            }
        }
        .frame(width: size.width, height: size.height)
    }

    private func place(_ next: TGStoryInset) {
        guard next != placement else { return }
        placement = next
        camera.setInset(next)
        next.save()
    }

    private func secondary(_ size: CGSize) -> some View {
        let current = placement.moved(translation, in: size)
        let box = current.box(size)
        let shape = RoundedRectangle(cornerRadius: current.radius(size), style: .circular)
        return TGStoryViewfinder(source: camera.inset)
            .frame(width: box.width, height: box.height)
            .clipShape(shape)
            .contentShape(shape)
            .gesture(DragGesture(minimumDistance: 1, coordinateSpace: .global)
                .updating($translation) { drag, value, _ in value = drag.translation }
                .onEnded { place(placement.moved($0.translation, in: size)) })
            .onChange(of: current) { _, value in camera.setInset(value) }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(store.t("Dual camera"))
            .accessibilityValue(store.t(current.shape.label))
            .accessibilityIdentifier("TG.story.inset")
            .accessibilityAction(named: Text(store.t("Left"))) { place(placement.moved(CGSize(width: -size.width, height: 0), in: size)) }
            .accessibilityAction(named: Text(store.t("Right"))) { place(placement.moved(CGSize(width: size.width, height: 0), in: size)) }
            .accessibilityAction(named: Text(store.t("Top"))) { place(placement.moved(CGSize(width: 0, height: -size.height), in: size)) }
            .accessibilityAction(named: Text(store.t("Bottom"))) { place(placement.moved(CGSize(width: 0, height: size.height), in: size)) }
            .offset(x: box.minX, y: box.minY)
    }

    private var insetMenu: some View {
        Menu {
            Picker(store.t("Dual camera"), selection: Binding(get: { placement.shape }, set: { shape in
                place(TGStoryInset(shape: shape, x: placement.x, y: placement.y))
            })) {
                ForEach(TGStoryInset.Shape.allCases, id: \.self) { shape in
                    Label(store.t(shape.label) + (shape == .rectangle ? " · 9:16" : ""),
                          systemImage: shape.symbol).tag(shape)
                }
            }
            Button { place(TGStoryInset()) } label: { Label(store.t("Reset"), systemImage: "arrow.counterclockwise") }
        } label: {
            Image(systemName: placement.shape.symbol).font(.system(size: 18, weight: .semibold))
                .frame(width: 42, height: 42).background(.black.opacity(0.36), in: Circle())
        }
        .accessibilityLabel(store.t("Dual camera") + " · " + store.t(placement.shape.label))
        .accessibilityIdentifier("TG.story.insetMenu")
        .disabled(locked)
    }

    private func tool(_ label: String, _ symbol: String, active: Bool = false,
                      action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: 18, weight: .semibold)).foregroundStyle(active ? .yellow : .white)
                .frame(width: 42, height: 42).background(.black.opacity(0.36), in: Circle())
        }
        .accessibilityLabel(store.t(label))
        .accessibilityAddTraits(active ? .isSelected : [])
    }

    private var tools: some View {
        HStack(spacing: 4) {
            tool("Cerrar", "xmark") {
                if shots.isEmpty { close() } else { discard = true }
            }.disabled(locked)
            Spacer()
            if light {
                tool("Flash", flash ? "bolt.fill" : "bolt.slash.fill", active: flash) {
                    flash.toggle()
                    camera.setLight(flash)
                }
            }
            if mode == .photo {
                Menu {
                    ForEach(TGStoryLayout.allCases, id: \.self) { option in
                        Button {
                            layout = option
                            if collage && dual { dual = false; configure() }
                        } label: {
                            Label(option == .one ? store.t("Off") : "\(option.dimensions.cols) × \(option.dimensions.rows)",
                                  systemImage: option.symbol)
                        }
                    }
                } label: {
                    Image(systemName: collage ? layout.symbol : "square.grid.2x2")
                        .frame(width: 42, height: 42).background(.black.opacity(0.36), in: Circle())
                }
                .accessibilityLabel(store.t("Collage"))
                .disabled(locked || !shots.isEmpty)
            }
            if !collage && TGStoryCapture.dualSupported {
                tool("Dual camera", "rectangle.inset.topleft.filled", active: dual) { dual.toggle(); configure() }
                    .disabled(locked)
                if dual { insetMenu }
            }
            if video {
                tool("Microphone", mic ? "mic.fill" : "mic.slash.fill") { mic.toggle(); configure() }
                    .disabled(locked)
            }
        }
    }

    private var controls: some View {
        VStack(spacing: 8) {
            HStack(spacing: 8) {
                if shots.isEmpty {
                    tool("Photo library", "photo.on.rectangle") { library = true }.disabled(locked)
                } else {
                    tool("Retake", "arrow.uturn.backward") {
                        TGStoryRaster.remove(shots.removeLast())
                        thumbnails.removeLast()
                    }.disabled(locked)
                }
                tool("Files", "folder") { files = true }.disabled(locked)
                Spacer(minLength: 0)
                Button(action: capture) {
                    ZStack {
                        Circle().stroke(.white, lineWidth: 3)
                        if mode == .live {
                            Image(systemName: "dot.radiowaves.left.and.right").font(.title2)
                        } else {
                            RoundedRectangle(cornerRadius: recording == nil ? 32 : 7, style: .continuous)
                                .fill(video ? .red : .white).padding(recording == nil ? 6 : 20)
                        }
                    }
                    .frame(width: 68, height: 68)
                }
                .accessibilityLabel(store.t(recording != nil ? "Stop" : mode.rawValue))
                .disabled(busy || (!ready && mode != .live && recording == nil))
                .opacity(ready || mode == .live ? 1 : 0.42)
                Spacer(minLength: 0)
                HStack(spacing: 8) {
                    if !shots.isEmpty { tool("Photo library", "photo") { library = true }.disabled(locked) }
                    if AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: front ? .back : .front) != nil {
                        tool("Switch camera", "arrow.triangle.2.circlepath.camera.fill") { front.toggle(); configure() }
                            .disabled(locked)
                    }
                }
                .frame(width: 92, alignment: .trailing)
            }
            Picker(store.t("Camera"), selection: $mode) {
                ForEach(Mode.allCases, id: \.self) { value in Text(store.t(value.rawValue)).tag(value) }
            }
            .pickerStyle(.segmented)
            .disabled(locked || !shots.isEmpty)
            .onChange(of: mode) {
                if mode != .photo { layout = .one }
                configure()
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
    }

    private func configure() {
        guard current, !live, !leaveAfterLive, phase == .active, recording == nil else { return }
        stop()
        notice = ""
        guard AVCaptureDevice.default(for: .video) != nil else { notice = "No camera on this device."; return }
        let ticket = generation
        Task { @MainActor in
            let granted = await AVCaptureDevice.requestAccess(for: .video)
            guard current && generation == ticket else { return }
            guard granted else { notice = "Allow camera access in Settings."; return }
            if video && mic {
                if AVCaptureDevice.default(for: .audio) == nil {
                    mic = false
                    notice = "Microphone is unavailable."
                } else {
                    let sound = await AVCaptureDevice.requestAccess(for: .audio)
                    guard current && generation == ticket else { return }
                    if !sound { mic = false; notice = "Allow microphone access in Settings." }
                }
            }
            camera.start(front: front, dual: dual, microphone: video && mic, flash: flash) { event in
                guard current && generation == ticket else {
                    if case let .file(url?) = event { TGStoryRaster.remove(url) }
                    return
                }
                switch event {
                case let .ready(active, torch):
                    ready = true
                    dual = active
                    light = torch
                case .unavailable:
                    stop()
                    notice = "Camera is unavailable."
                case let .file(result): accept(result)
                case .failed:
                    recording = nil
                    busy = false
                    notice = "Error"
                }
            }
        }
    }

    private func capture() {
        guard current && !busy else { return }
        if mode == .live {
            stop()
            live = true
        } else if recording != nil {
            recording = nil
            busy = true
            camera.finish()
        } else if ready && video {
            recording = Date()
            camera.record()
        } else if ready {
            busy = true
            camera.photo()
        }
    }

    private func load(_ operation: @escaping @MainActor () async throws -> URL?) {
        guard current && !locked else { return }
        busy = true
        importing = Task { @MainActor in
            let selected = try? await operation()
            guard current, !Task.isCancelled else {
                if let selected { TGStoryRaster.remove(selected) }
                return
            }
            importing = nil
            accept(selected)
        }
    }

    private func accept(_ url: URL?) {
        guard let url else { busy = false; notice = "Could not open the file."; return }
        guard current else { TGStoryRaster.remove(url); return }
        guard collage else { deliver(url); return }
        busy = true
        importing = Task { @MainActor in
            defer { importing = nil }
            let preview = await Task.detached {
                guard let source = CGImageSourceCreateWithURL(url as CFURL, nil) else { return nil as CGImage? }
                return CGImageSourceCreateThumbnailAtIndex(source, 0, [
                    kCGImageSourceCreateThumbnailFromImageAlways: true,
                    kCGImageSourceCreateThumbnailWithTransform: true,
                    kCGImageSourceThumbnailMaxPixelSize: 640
                ] as CFDictionary)
            }.value
            guard current, !Task.isCancelled, let preview else {
                TGStoryRaster.remove(url)
                busy = false
                notice = "Could not open the file."
                return
            }
            thumbnails.append(UIImage(cgImage: preview))
            shots.append(url)
            guard shots.count == layout.count else { busy = false; return }
            let image = await Task.detached { [shots, layout] in try? TGStoryRaster.collage(shots, layout: layout) }.value
            guard current, !Task.isCancelled, let image else {
                if let image { TGStoryRaster.remove(image) }
                if !shots.isEmpty { TGStoryRaster.remove(shots.removeLast()); thumbnails.removeLast() }
                busy = false
                notice = "Error"
                return
            }
            deliver(image)
        }
    }

    private func deliver(_ file: URL) {
        dispose()
        done(file)
        dismiss()
    }

    private func stop() {
        generation &+= 1
        camera.stop()
        ready = false
        light = false
        recording = nil
        if importing == nil { busy = false }
    }

    private func dispose() {
        visible = false
        stop()
        importing?.cancel()
        importing = nil
        shots.forEach(TGStoryRaster.remove)
        shots = []
        thumbnails = []
    }

    private func close() {
        dispose()
        dismiss()
    }
}
