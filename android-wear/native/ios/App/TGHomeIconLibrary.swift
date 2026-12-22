// Home screen artwork is local. Shortcuts receives an opaque reference only when a person
// configures that action, never an account key, photograph, name or session.
import Foundation

struct TGHomeIcon: Identifiable, Codable, Hashable, Sendable {
    enum Shape: String, Codable, CaseIterable {
        case automatic = "Automatic", circle = "Circle", square = "Square", rounded = "Rounded"
    }
    enum Background: String, Codable, CaseIterable {
        case transparent = "Transparent", color = "Color", gradient = "Gradient"
    }

    var id = UUID()
    var code = UUID()
    var source = UUID()
    var title = "TeleGraph"
    var account = ""
    var shape = Shape.automatic
    var radius = 0.22
    var background = Background.transparent
    var first = "#1978F7"
    var last = "#963AFF"
    var angle = 45.0
    var zoom = 1.0
    var x = 0.0
    var y = 0.0
    var turns = 0

    mutating func clearCrop() {
        zoom = 1
        x = 0
        y = 0
        turns = 0
    }

    mutating func reset() {
        clearCrop()
        let defaults = Self()
        shape = defaults.shape
        radius = defaults.radius
        background = defaults.background
        first = defaults.first
        last = defaults.last
        angle = defaults.angle
        title = defaults.title
        account = defaults.account
    }

    var name: String {
        let value = title.trimmingCharacters(in: .whitespacesAndNewlines)
        return value.isEmpty ? "TeleGraph" : value
    }

    var corner: Double {
        switch shape {
        case .automatic: 0.224
        case .circle: 0.5
        case .square: 0
        case .rounded: radius
        }
    }

    func imageSize(_ source: CGSize, side: CGFloat) -> CGSize {
        let factor = side * zoom / max(1, min(source.width, source.height))
        return CGSize(width: source.width * factor, height: source.height * factor)
    }

    /// Keep a visible part of the picture even when the background is deliberately exposed.
    func position(_ offset: CGSize, image: CGSize) -> CGSize {
        let scaled = imageSize(image, side: 1)
        let h = min(3, (turns.isMultiple(of: 2) ? scaled.width : scaled.height) / 2 + 0.42)
        let v = min(3, (turns.isMultiple(of: 2) ? scaled.height : scaled.width) / 2 + 0.42)
        return CGSize(width: min(h, max(-h, offset.width)), height: min(v, max(-v, offset.height)))
    }
}

struct TGHomeAccount: Decodable, Identifiable {
    var key: String
    var label: String
    var id: String { key }
}

/// AppIntents, the web host and SwiftUI may call from different queues. All access to the
/// manifest and pending route is serialized. The potentially large image transfers happen
/// outside the critical section. No image is decoded at launch.
final class TGHomeIconLibrary: @unchecked Sendable {
    static let shared = TGHomeIconLibrary()
    static let activated = Notification.Name("TeleGraph.homeIconActivated")
    private let lock = NSLock()
    private let directory: URL
    private var pending: (code: UUID, expires: TimeInterval)?
    private var webListener: (() -> Void)?
    private var generation: UInt64 = 0

    init(directory: URL? = nil) {
        let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
            ?? URL(fileURLWithPath: NSHomeDirectory(), isDirectory: true).appendingPathComponent("Library/Application Support")
        self.directory = directory ?? support.appendingPathComponent("TeleGraphHomeIcons", isDirectory: true)
    }

    func setListener(_ block: @escaping () -> Void) {
        lock.withLock { webListener = block }
    }

    private var index: URL { directory.appendingPathComponent("icons.json") }
    private func imageURL(_ icon: TGHomeIcon) -> URL {
        directory.appendingPathComponent(icon.source.uuidString).appendingPathExtension("png")
    }

    private func read() throws -> [TGHomeIcon] {
        guard FileManager.default.fileExists(atPath: index.path) else { return [] }
        return try JSONDecoder().decode([TGHomeIcon].self, from: Data(contentsOf: index))
    }

    private func write(_ records: [TGHomeIcon]) throws {
        try JSONEncoder().encode(records).write(to: index, options: [.atomic, .completeFileProtection])
    }

    func all() throws -> [TGHomeIcon] { try lock.withLock { try read() } }
    var hasPending: Bool { lock.withLock { pending != nil } }
    var revision: UInt64 { lock.withLock { generation } }

    func image(_ icon: TGHomeIcon) throws -> Data {
        try Data(contentsOf: imageURL(icon), options: .mappedIfSafe)
    }

    /// A new source file is written first. A failed edit never overwrites the last saved photo.
    func save(_ icon: TGHomeIcon, png: Data?, expected: UInt64) throws -> TGHomeIcon {
        var dir = directory
        let files = FileManager.default
        try files.createDirectory(at: dir, withIntermediateDirectories: true,
                                  attributes: [.protectionKey: FileProtectionType.complete])
        var resources = URLResourceValues()
        resources.isExcludedFromBackup = true
        try dir.setResourceValues(resources)
        var record = icon
        if let png {
            record.source = UUID()
            try png.write(to: imageURL(record), options: [.atomic, .completeFileProtection])
        }
        do {
            try lock.withLock {
                guard expected == generation else { throw CancellationError() }
                var list = try read()
                let previous = list.first { $0.id == record.id }
                guard png != nil || previous?.source == record.source else { throw CocoaError(.fileReadNoSuchFile) }
                list.removeAll { $0.id == record.id }
                list.insert(record, at: 0)
                try write(list)
                if let previous, previous.source != record.source { try? files.removeItem(at: imageURL(previous)) }
            }
        } catch {
            if png != nil { try? files.removeItem(at: imageURL(record)) }
            throw error
        }
        return record
    }

    func remove(_ icon: TGHomeIcon) throws {
        try lock.withLock {
            var list = try read()
            guard let pos = list.firstIndex(where: { $0.id == icon.id }) else { return }
            let removed = list.remove(at: pos)
            try write(list)
            generation &+= 1
            if pending?.code == removed.code { pending = nil }
            try? FileManager.default.removeItem(at: imageURL(removed))
        }
    }

    func forget(_ account: String) {
        lock.withLock {
            generation &+= 1
            pending = nil
            if account.isEmpty {
                // «Delete all data» also revokes shortcuts for the last-used account.
                try? FileManager.default.removeItem(at: directory)
                return
            }
            guard var list = try? read() else { return }
            var changed = false
            for i in list.indices where list[i].account == account {
                // Invalidate any reference held by Shortcuts before account keys can be reused.
                list[i].account = ""
                list[i].code = UUID()
                changed = true
            }
            if changed { try? write(list) }
        }
    }

    @MainActor func activate(_ code: UUID) throws {
        let listener: (() -> Void)? = try lock.withLock {
            pending = nil
            guard try read().contains(where: { $0.code == code }) else {
                throw CocoaError(.fileReadNoSuchFile)
            }
            pending = (code, ProcessInfo.processInfo.systemUptime + 120)
            return webListener
        }
        NotificationCenter.default.post(name: Self.activated, object: nil)
        listener?()
    }

    /// Called only by the active main screen or the unlocked web bridge.
    func take() -> String? {
        lock.withLock {
            guard let item = pending else { return nil }
            pending = nil
            guard item.expires >= ProcessInfo.processInfo.systemUptime,
                  let record = try? read().first(where: { $0.code == item.code }) else { return nil }
            return record.account.isEmpty ? "__last__" : record.account
        }
    }
}
