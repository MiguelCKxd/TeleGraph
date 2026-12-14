// 4.2. The same geometry, filters and marks drive the preview and the full-size export.
import SwiftUI
import CoreImage
import ImageIO

struct TGPhotoCrop: Equatable, Sendable {
    static let full = CGRect(x: 0, y: 0, width: 1, height: 1)
    var rect = full
    var turns = 0
    var mirror = false
    var angle: Double = 0
    var horizontal: Double = 0
    var vertical: Double = 0

    /// A named aspect ratio is measured in image pixels, never in normalized coordinates.
    static func fit(_ ratio: CGFloat?, in box: CGRect, image: CGSize) -> CGRect {
        guard let ratio, ratio > 0, image.width > 0, image.height > 0 else { return box }
        let target = ratio * image.height / image.width
        let width = min(box.width, box.height * target), height = min(box.height, box.width / target)
        return CGRect(x: box.midX - width / 2, y: box.midY - height / 2, width: width, height: height)
    }

    /// The shortest scale that keeps all four corners covered after straightening.
    static func coverage(_ radians: CGFloat, size: CGSize) -> CGFloat {
        abs(cos(radians)) + abs(sin(radians)) * max(size.height / size.width, size.width / size.height)
    }

    func corners(_ size: CGSize) -> [CGPoint] {
        let w = size.width, h = size.height
        let x = min(0.35, max(-0.35, horizontal / 100)), y = min(0.35, max(-0.35, vertical / 100))
        let top = max(0, y) * w, bottom = max(0, -y) * w
        let left = max(0, x) * h, right = max(0, -x) * h
        return [CGPoint(x: top, y: h - left), CGPoint(x: w - top, y: h - right),
                CGPoint(x: w - bottom, y: right), CGPoint(x: bottom, y: left)]
    }
}

enum TGPhotoKnob: String, CaseIterable, Sendable {
    case enhance = "Enhance", brightness = "Brightness", contrast = "Contrast", exposure = "Exposure"
    case saturation = "Saturation", warmth = "Warmth", fade = "Fade", highlights = "Highlights"
    case shadows = "Shadows", vignette = "Vignette", grain = "Grain", sharpen = "Sharpen"
    var range: ClosedRange<Double> {
        switch self {
        case .enhance, .fade, .vignette, .grain, .sharpen: 0...100
        default: -100...100
        }
    }
}

struct TGPhotoAdjustments: Equatable, Sendable {
    enum Focus: String, CaseIterable, Sendable { case off = "Off", radial = "Radial", linear = "Linear" }
    static let channels = ["All", "Red", "Green", "Blue"]
    static let neutral: [Double] = [0, 0.25, 0.5, 0.75, 1]
    var values: [TGPhotoKnob: Double] = [:]
    var tints = [0x367cff, 0xffac43]
    var strengths = [0.0, 0.0]
    var focus = Focus.off
    var center = CGPoint(x: 0.5, y: 0.5)
    var radius = 30.0
    var blur = 50.0
    var rotation = 0.0
    var curves = Array(repeating: neutral, count: 4)

    subscript(_ knob: TGPhotoKnob) -> Double {
        get { values[knob, default: 0] }
        set { values[knob] = newValue == 0 ? nil : min(knob.range.upperBound, max(knob.range.lowerBound, newValue)) }
    }

    static func sample(_ curve: [Double], _ x: Double) -> Double {
        let scaled = min(1, max(0, x)) * 4
        let index = min(3, Int(scaled))
        return curve[index] + (scaled - Double(index)) * (curve[index + 1] - curve[index])
    }

    /// Perceptual RGB, remapped in the combined curve first and then in its own channel.
    func ramp(_ component: Int) -> [Float] {
        let offset = (2 - component) * 8
        let shadow = Double((tints[0] >> offset) & 255) / 255
        let light = Double((tints[1] >> offset) & 255) / 255
        let darkMix = strengths[0] / 100, lightMix = strengths[1] / 100
        return (0...32).map { index in
            let x = Double(index) / 32
            let t = Self.sample(curves[component + 1], Self.sample(curves[0], x))
            let low = (shadow - t) * (1 - t) * (1 - t) * darkMix
            let high = (light - t) * t * t * lightMix
            return Float(min(1, max(0, t + low + high)))
        }
    }
}

enum TGPhotoPen: String, CaseIterable, Sendable {
    case pencil = "Pencil", marker = "Marker", highlighter = "Highlighter"
    case neon = "Neon", arrow = "Arrow", eraser = "Eraser"

    var icon: String {
        switch self {
        case .pencil: "pencil"
        case .marker: "pencil.tip"
        case .highlighter: "highlighter"
        case .neon: "wand.and.stars"
        case .arrow: "arrow.up.right"
        case .eraser: "eraser"
        }
    }
}

struct TGPhotoStroke: Sendable {
    var points: [CGPoint]
    var pen: TGPhotoPen
    var color: UIColor
    var thickness: Double

    func draw(_ ctx: CGContext, in size: CGSize) {
        guard !points.isEmpty else { return }
        ctx.saveGState()
        defer { ctx.restoreGState() }
        let unit = min(size.width, size.height)
        let weight = max(1, unit * thickness / 100)
        let transform = CGAffineTransform(scaleX: size.width, y: size.height)
        let path = CGMutablePath()
        let first = points[0].applying(transform)
        path.move(to: first)
        if points.count == 1 { path.addLine(to: CGPoint(x: first.x + 0.1, y: first.y)) }
        else { path.addLines(between: points, transform: transform) }
        if pen == .arrow, let last = points.last {
            let end = last.applying(transform)
            let length = max(weight * 4, unit * 0.035)
            let tail = points.last {
                let p = $0.applying(transform)
                return hypot(p.x - end.x, p.y - end.y) >= length
            }?.applying(transform) ?? first
            let direction = atan2(tail.y - end.y, tail.x - end.x)
            for a in [direction - 0.54, direction + 0.54] {
                path.move(to: end)
                path.addLine(to: CGPoint(x: end.x + length * cos(a), y: end.y + length * sin(a)))
            }
        }
        ctx.setLineJoin(.round)
        ctx.setLineCap(.round)
        ctx.setLineWidth(weight)
        ctx.setStrokeColor(color.cgColor)
        switch pen {
        case .marker:
            ctx.setLineWidth(weight * 1.8)
            ctx.setAlpha(0.85)
        case .highlighter:
            ctx.setLineCap(.square)
            ctx.setAlpha(0.42)
            ctx.setLineWidth(weight * 3)
        case .neon:
            ctx.setShadow(offset: .zero, blur: weight * 1.8, color: color.cgColor)
            ctx.addPath(path)
            ctx.strokePath()
            ctx.setStrokeColor(UIColor.white.cgColor)
            ctx.setLineWidth(weight * 0.45)
        case .eraser:
            ctx.setBlendMode(.clear)
            ctx.setLineWidth(weight * 2)
        default: break
        }
        ctx.addPath(path)
        ctx.strokePath()
    }
}

struct TGPhotoText: Sendable {
    static let fonts = ["San Francisco", "Georgia", "Avenir Next", "Courier New", "Chalkboard SE",
                        "Typewriter", "Noteworthy", "Papyrus", "Snell Roundhand"]
    static let names = ["", "Georgia-Bold", "AvenirNext-Bold", "CourierNewPS-BoldMT", "ChalkboardSE-Bold",
                        "AmericanTypewriter-Bold", "Noteworthy-Bold", "Papyrus", "SnellRoundhand-Bold"]
    static let styles = ["Normal", "Outline", "Background"]
    var string = ""
    var color = UIColor.white
    var font = 0
    var style = 0
    var alignment = 1

    var emoji: [TGDraftEmoji] = []
    var pictures: [String: UIImage] = [:]

    mutating func change(_ value: String) {
        emoji = TGDraftEmoji.follow(emoji, from: string, to: value)
        string = value
        discardUnusedPictures()
    }

    private mutating func discardUnusedPictures() {
        let ids = Set(emoji.map(\.id))
        pictures = pictures.filter { ids.contains($0.key) }
    }

    /// The selection belongs to UITextView. Replacing an emoji with a different
    /// document that has the very same fallback must still replace the artwork.
    mutating func insert(_ doc: TGStickerDoc, image: UIImage, selection: TGComposerChoice?) -> Int {
        let total = string.utf16.count
        let start = min(total, max(0, selection?.start ?? total))
        let end = min(total, max(start, selection?.end ?? start))
        let alt = doc.emoji.isEmpty ? "◆" : doc.emoji
        let after = start + alt.utf16.count
        string = (string as NSString).replacingCharacters(in: NSRange(location: start, length: end - start), with: alt)
        emoji = emoji.compactMap { item in
            if item.at + item.alt.utf16.count <= start { return item }
            guard item.at >= end else { return nil }
            return TGDraftEmoji(id: item.id, alt: item.alt, at: item.at + after - end)
        }
        if !doc.standard, let id = doc.docID {
            emoji.append(TGDraftEmoji(id: id, alt: alt, at: start))
            emoji.sort { $0.at < $1.at }
            pictures[id] = image
        }
        discardUnusedPictures()
        return after
    }

    /// Draw attachments from the end so UTF-16 offsets stay valid. The editable
    /// characters and document IDs are retained alongside the exported texture.
    @MainActor func image() -> UIImage {
        let font = UIFont(name: Self.names[font], size: 96) ?? UIFont.boldSystemFont(ofSize: 96)
        let paragraph = NSMutableParagraphStyle()
        paragraph.alignment = [NSTextAlignment.left, .center, .right][alignment]
        var red: CGFloat = 0, green: CGFloat = 0, blue: CGFloat = 0
        color.getRed(&red, green: &green, blue: &blue, alpha: nil)
        let contrast = 0.21 * red + 0.72 * green + 0.07 * blue > 0.6 ? UIColor.black : UIColor.white
        var attributes: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: color, .paragraphStyle: paragraph]
        if style == 1 {
            attributes[.strokeColor] = contrast
            attributes[.strokeWidth] = -4
        }
        let text = NSMutableAttributedString(string: string, attributes: attributes)
        for item in emoji.reversed() {
            let range = NSRange(location: item.at, length: item.alt.utf16.count)
            guard let picture = pictures[item.id], NSMaxRange(range) <= text.length,
                  (text.string as NSString).substring(with: range) == item.alt else { continue }
            let attachment = NSTextAttachment()
            attachment.image = picture
            let side = font.pointSize * 1.08
            attachment.bounds = CGRect(x: 0, y: (font.capHeight - side) / 2, width: side, height: side)
            let token = NSMutableAttributedString(attachment: attachment)
            token.addAttributes([.paragraphStyle: paragraph, .font: font], range: NSRange(location: 0, length: 1))
            text.replaceCharacters(in: range, with: token)
        }
        let maxBounds = CGSize(width: 1250, height: 2400)
        let options: NSStringDrawingOptions = [.usesLineFragmentOrigin, .usesFontLeading]
        let box = text.boundingRect(with: maxBounds, options: options, context: nil).integral
        let size = CGSize(width: min(maxBounds.width, box.width) + 52, height: min(maxBounds.height, box.height) + 40)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        return UIGraphicsImageRenderer(size: size, format: format).image { _ in
            let rect = CGRect(origin: .zero, size: size)
            if style == 2 {
                contrast.withAlphaComponent(0.9).setFill()
                UIBezierPath(roundedRect: rect, cornerRadius: 28).fill()
            }
            text.draw(with: rect.insetBy(dx: 24, dy: 18), options: options, context: nil)
        }
    }
}

struct TGPhotoDecal: Identifiable, Sendable {
    let id = UUID()
    var image: UIImage
    var caption: TGPhotoText?
    var center = CGPoint(x: 0.5, y: 0.5)
    var scale: CGFloat = 1
    var angle: CGFloat = 0

    func duplicate() -> Self {
        let next = CGPoint(x: center.x + (center.x > 0.8 ? -0.07 : 0.07),
                           y: center.y + (center.y > 0.8 ? -0.07 : 0.07))
        return Self(image: image, caption: caption, center: next, scale: scale, angle: angle)
    }

    func moved(in size: CGSize, by delta: CGSize) -> Self {
        func moved(_ value: CGFloat, _ length: CGFloat, _ offset: CGFloat) -> CGFloat {
            guard length > 0, offset != 0 else { return value }
            let next = value + offset / length
            return abs(next - 0.5) * length < 4 ? 0.5 : min(1, max(0, next))
        }
        var result = self
        result.center.x = moved(center.x, size.width, delta.width)
        result.center.y = moved(center.y, size.height, delta.height)
        return result
    }

    /// Both handles turn around the same fixed centre. The starting touch can
    /// be anywhere in the handle's hit area without jumping to its centre.
    func dragged(in size: CGSize, from start: CGPoint, to end: CGPoint) -> Self {
        let x = center.x * size.width, y = center.y * size.height
        let before = hypot(start.x - x, start.y - y)
        let after = hypot(end.x - x, end.y - y)
        guard before > 1, start != end else { return self }
        var result = self
        result.scale = min(5, max(0.15, scale * after / before))
        if after > 1 {
            let raw = angle + atan2(end.y - y, end.x - x) - atan2(start.y - y, start.x - x)
            let quarter = CGFloat.pi / 2
            let nearest = (raw / quarter).rounded() * quarter
            result.angle = abs(raw - nearest) < 0.05 ? nearest : raw
        }
        return result
    }

    func size(in frame: CGSize) -> CGSize {
        let ratio = image.size.width / max(1, image.size.height)
        let side = min(frame.width, frame.height)
        let width = caption == nil ? min(1, ratio) * side * 0.32 : min(frame.width * 0.8, side * 0.15 * ratio)
        return CGSize(width: width * scale, height: width * scale / max(0.001, ratio))
    }
}

struct TGPhotoMarks: Sendable {
    var ink: [TGPhotoStroke] = []
    var decals: [TGPhotoDecal] = []
    var empty: Bool { ink.isEmpty && decals.isEmpty }

    func draw(on image: UIImage) -> UIImage {
        guard !empty else { return image }
        let size = image.size, format = UIGraphicsImageRendererFormat()
        format.scale = 1
        return UIGraphicsImageRenderer(size: size, format: format).image { renderer in
            image.draw(at: .zero)
            let ctx = renderer.cgContext
            if !ink.isEmpty {
                // Erasure affects the ink only. Never punch a hole in the photo.
                let erasing = ink.contains { $0.pen == .eraser }
                if erasing { ctx.beginTransparencyLayer(auxiliaryInfo: nil) }
                for stroke in ink { stroke.draw(ctx, in: size) }
                if erasing { ctx.endTransparencyLayer() }
            }
            for decal in decals {
                let box = decal.size(in: size)
                ctx.saveGState()
                ctx.translateBy(x: decal.center.x * size.width, y: decal.center.y * size.height)
                ctx.rotate(by: decal.angle)
                decal.image.draw(in: CGRect(x: -box.width / 2, y: -box.height / 2, width: box.width, height: box.height))
                ctx.restoreGState()
            }
        }
    }
}

/// Cropping moves any marks with the picture. Undo can return to the editable objects before a crop.
struct TGPhotoDocument: Sendable {
    struct Stage: Sendable {
        let id = UUID()
        let marks: TGPhotoMarks
        let crop: TGPhotoCrop
    }
    var stages: [Stage] = []
    var marks = TGPhotoMarks()
    var adjustments = TGPhotoAdjustments()

    var hasMarks: Bool { !marks.empty || stages.contains { !$0.marks.empty } }

    /// Marks are separate overlays except during a crop. Moving the crop rectangle only
    /// moves the guide. The last immutable stage identifies the entire prefix, even on undo.
    struct PreviewKey: Equatable {
        let stage: UUID?
        let adjustments: TGPhotoAdjustments
        let crop: TGPhotoCrop?
    }

    func previewKey(cropping crop: TGPhotoCrop?) -> PreviewKey {
        var transform = crop
        transform?.rect = TGPhotoCrop.full
        if marks.empty, transform == TGPhotoCrop() { transform = nil }
        return PreviewKey(stage: stages.last?.id, adjustments: adjustments, crop: transform)
    }

    mutating func clearMarks() {
        // Marks committed before a crop are still independent from the original photo.
        stages = stages.map { Stage(marks: TGPhotoMarks(), crop: $0.crop) }
        marks = TGPhotoMarks()
    }

    mutating func crop(_ crop: TGPhotoCrop) {
        guard crop != TGPhotoCrop() else { return }
        stages.append(Stage(marks: marks, crop: crop))
        marks = TGPhotoMarks()
    }
}

actor TGPhotoRender {
    static let shared = TGPhotoRender()
    private let context = CIContext(options: [.cacheIntermediates: false, .workingColorSpace: CGColorSpace(name: CGColorSpace.sRGB)!])

    nonisolated static func decode(_ data: Data, limit: Int) -> UIImage? {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil),
              let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                kCGImageSourceCreateThumbnailFromImageAlways: true,
                kCGImageSourceCreateThumbnailWithTransform: true,
                kCGImageSourceShouldCacheImmediately: true,
                kCGImageSourceThumbnailMaxPixelSize: limit
              ] as CFDictionary) else { return nil }
        return UIImage(cgImage: image)
    }

    private func bitmap(_ image: CIImage) -> UIImage? {
        guard image.extent.width >= 1, image.extent.height >= 1, let cg = context.createCGImage(image, from: image.extent) else { return nil }
        return UIImage(cgImage: cg)
    }

    func render(_ base: UIImage, _ document: TGPhotoDocument, export: Bool) -> UIImage? {
        guard !Task.isCancelled else { return nil }
        if document.stages.isEmpty && document.adjustments == TGPhotoAdjustments() {
            return export ? document.marks.draw(on: base) : base
        }
        guard var image = CIImage(image: base) else { return nil }
        for stage in document.stages {
            if Task.isCancelled { return nil }
            if !stage.marks.empty {
                guard let photo = bitmap(image), let next = CIImage(image: stage.marks.draw(on: photo)) else { return nil }
                image = next
            }
            image = geometry(image, stage.crop)
        }
        guard !Task.isCancelled, let rendered = bitmap(adjust(image, document.adjustments)) else { return nil }
        return export ? document.marks.draw(on: rendered) : rendered
    }

    /// Stream the PNG to the temporary file without retaining a second encoded image in memory.
    func write(_ data: Data, _ document: TGPhotoDocument, to url: URL) -> Bool {
        guard !Task.isCancelled, let base = Self.decode(data, limit: 4096),
              let result = render(base, document, export: true)?.cgImage,
              let writer = CGImageDestinationCreateWithURL(url as CFURL, "public.png" as CFString, 1, nil)
        else { return false }
        CGImageDestinationAddImage(writer, result, nil)
        return CGImageDestinationFinalize(writer)
    }

    private func origin(_ image: CIImage) -> CIImage {
        image.transformed(by: .init(translationX: -image.extent.minX, y: -image.extent.minY))
    }

    private func geometry(_ input: CIImage, _ crop: TGPhotoCrop) -> CIImage {
        var image = origin(input.oriented([CGImagePropertyOrientation.up, .right, .down, .left][crop.turns]))
        if crop.mirror { image = origin(image.oriented(.upMirrored)) }
        let frame = image.extent
        if crop.horizontal != 0 || crop.vertical != 0 {
            let p = crop.corners(frame.size)
            let corrected = origin(image.applyingFilter("CIPerspectiveCorrection", parameters: [
                "inputTopLeft": CIVector(cgPoint: p[0]), "inputTopRight": CIVector(cgPoint: p[1]),
                "inputBottomRight": CIVector(cgPoint: p[2]), "inputBottomLeft": CIVector(cgPoint: p[3])
            ]))
            image = corrected.transformed(by: .init(scaleX: frame.width / max(1, corrected.extent.width),
                                                    y: frame.height / max(1, corrected.extent.height)))
        }
        if crop.angle != 0 {
            let angle = -crop.angle * .pi / 180
            let zoom = TGPhotoCrop.coverage(angle, size: frame.size)
            let transform = CGAffineTransform(translationX: frame.midX, y: frame.midY).rotated(by: angle)
                .scaledBy(x: zoom, y: zoom).translatedBy(x: -frame.midX, y: -frame.midY)
            image = image.transformed(by: transform)
        }
        // SwiftUI measures from the top left. Core Image starts at the bottom left.
        let box = crop.rect
        let region = CGRect(x: box.minX * frame.width, y: (1 - box.maxY) * frame.height,
                            width: box.width * frame.width, height: box.height * frame.height).integral.intersection(frame)
        return origin(image.cropped(to: region))
    }

    /// One RGB table per renderer, with no reference to the edited photo. Dragging unrelated
    /// controls reuses it. When a curve changes write the floats straight into Core Image's data.
    private var cube: (options: TGPhotoAdjustments, data: Data)?
    private func colorCube(_ options: TGPhotoAdjustments) -> Data {
        if let cube, cube.options.curves == options.curves, cube.options.tints == options.tints,
           cube.options.strengths == options.strengths { return cube.data }
        let r = options.ramp(0), g = options.ramp(1), b = options.ramp(2)
        var data = Data(count: 33 * 33 * 33 * 4 * MemoryLayout<Float>.stride)
        data.withUnsafeMutableBytes { raw in
            let values = raw.bindMemory(to: Float.self)
            var i = 0
            for blue in b {
                for green in g {
                    for red in r {
                        values[i] = red
                        values[i + 1] = green
                        values[i + 2] = blue
                        values[i + 3] = 1
                        i += 4
                    }
                }
            }
        }
        cube = (options, data)
        return data
    }

    private func adjust(_ original: CIImage, _ options: TGPhotoAdjustments) -> CIImage {
        let bounds = original.extent
        let unit = min(bounds.width, bounds.height)
        var image = original
        func filter(_ name: String, _ values: [String: Any]) {
            image = image.applyingFilter(name, parameters: values)
        }
        let enhance = options[.enhance] / 100
        if enhance > 0 || options[.shadows] != 0 || options[.highlights] != 0 {
            // The Core Image highlight slider stops at 1. Two cubic lobes instead give both
            // controls a positive and negative range, leaving pure black and white anchored.
            let low = options[.shadows] / 80 + enhance * 0.25
            let high = options[.highlights] / 80 - enhance * 0.25
            let values = CIVector(x: 0, y: 1 + low, z: high - 2 * low, w: low - high)
            filter("CIColorPolynomial", ["inputRedCoefficients": values, "inputGreenCoefficients": values,
                                         "inputBlueCoefficients": values])
        }
        if options[.exposure] != 0 { filter("CIExposureAdjust", ["inputEV": options[.exposure] / 45]) }
        if enhance > 0 || options[.brightness] != 0 || options[.saturation] != 0 || options[.contrast] != 0 {
            filter("CIColorControls", ["inputBrightness": options[.brightness] / 220,
                                       "inputSaturation": 1 + options[.saturation] / 100 + 0.20 * enhance,
                                       "inputContrast": 1 + options[.contrast] / 125 + 0.15 * enhance])
        }
        if options[.warmth] != 0 {
            filter("CITemperatureAndTint", ["inputNeutral": CIVector(x: 6500 + options[.warmth] * 30, y: 0),
                                             "inputTargetNeutral": CIVector(x: 6500, y: 0)])
        }
        if options[.fade] > 0 {
            let fade = options[.fade] / 400
            filter("CIColorControls", ["inputContrast": 1 - fade, "inputSaturation": 1 - fade, "inputBrightness": fade * 0.2])
        }
        if options.strengths.contains(where: { $0 != 0 }) || options.curves.contains(where: { $0 != TGPhotoAdjustments.neutral }) {
            filter("CIColorCube", ["inputCubeDimension": 33, "inputCubeData": colorCube(options)])
        }
        if options[.sharpen] > 0 || enhance > 0 {
            filter("CISharpenLuminance", ["inputSharpness": options[.sharpen] / 65 + enhance * 0.4])
        }
        if options[.vignette] > 0 {
            filter("CIVignette", ["inputIntensity": options[.vignette] / 48, "inputRadius": 1.2])
        }
        if options[.grain] > 0, let noise = CIFilter(name: "CIRandomGenerator")?.outputImage {
            let amount = options[.grain] / 140
            let bias = (1 - amount) / 2
            let mono = CIVector(x: amount, y: 0, z: 0, w: 0)
            let grain = noise.cropped(to: bounds).applyingFilter("CIColorMatrix", parameters: [
                "inputRVector": mono, "inputGVector": mono, "inputBVector": mono,
                "inputBiasVector": CIVector(x: bias, y: bias, z: bias, w: 1),
                "inputAVector": CIVector(x: 0, y: 0, z: 0, w: 0)
            ])
            image = grain.applyingFilter("CISoftLightBlendMode", parameters: ["inputBackgroundImage": image])
        }
        if options.focus != .off && options.blur > 0 {
            let point = CGPoint(x: options.center.x * bounds.width, y: (1 - options.center.y) * bounds.height)
            let radius = unit * options.radius / 100
            let colors = ["inputColor0": CIColor.black, "inputColor1": CIColor.white]
            func mask(_ name: String, _ params: [String: Any]) -> CIImage? {
                CIFilter(name: name, parameters: params.merging(colors) { a, _ in a })?.outputImage?.cropped(to: bounds)
            }
            let gradient: CIImage?
            if options.focus == .radial {
                gradient = mask("CIRadialGradient", ["inputCenter": CIVector(cgPoint: point),
                    "inputRadius0": radius * 0.6, "inputRadius1": radius * 1.4])
            } else {
                let angle = options.rotation * .pi / 180
                func side(_ sign: CGFloat) -> CIImage? {
                    func edge(_ amount: CGFloat) -> CIVector {
                        CIVector(x: point.x + sin(angle) * radius * sign * amount, y: point.y + cos(angle) * radius * sign * amount)
                    }
                    return mask("CISmoothLinearGradient", ["inputPoint0": edge(0.6), "inputPoint1": edge(1.4)])
                }
                gradient = side(1).flatMap { positive in
                    side(-1).map { positive.applyingFilter("CIMaximumCompositing", parameters: ["inputBackgroundImage": $0]) }
                }
            }
            if let gradient {
                let soft = image.clampedToExtent().applyingGaussianBlur(sigma: unit * options.blur / 4000).cropped(to: bounds)
                image = soft.applyingFilter("CIBlendWithMask", parameters: ["inputBackgroundImage": image, "inputMaskImage": gradient])
            }
        }
        return image.cropped(to: bounds)
    }
}
