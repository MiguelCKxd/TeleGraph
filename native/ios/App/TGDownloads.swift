// 4.0 phase 3a: downloads, as downloads.js. The core fetches a file once and keeps it; this model follows
// its jobs through the `downloads` event (and the `state` snapshot) and opens, saves or shares a finished
// one. The panel lists them with their progress and the actions each state allows; while one is on its
// way, a small indicator over the screens leads to it. Both designs draw the same model.
import SwiftUI

/// A download of the core (`DownloadJob.snapshot()`).
@available(iOS 17.0, *)
public struct TGDownload: Identifiable, Hashable, Sendable {
    public let id: String
    public let peer: Int64
    public let messageID: Int64
    public let name: String
    public let state: String
    public let bytes: Int64
    public let total: Int64?
    public let percent: Int?
    public let error: String?
    public let attempt: JSONValue
    public let revision: Int64
    public let startedRevision: Int64
    public let action: String?
    let account: String

    init?(_ value: JSONValue) {
        guard let id = value["id"]?.string, let account = value["account"]?.string else { return nil }
        self.id = id
        self.account = account
        peer = value["peer"]?.int ?? 0
        messageID = value["message_id"]?.int ?? 0
        name = value["name"]?.string ?? ""
        state = value["state"]?.string ?? "queued"
        bytes = max(0, value["bytes"]?.int ?? 0)
        total = value["total"]?.int.flatMap { $0 > 0 ? $0 : nil }
        percent = value["percent"]?.int.map { Int($0) }
        error = value["error"]?.string
        attempt = value["attempt"] ?? .null
        revision = value["revision"]?.int ?? 0
        startedRevision = value["started_revision"]?.int ?? 0
        action = value["action"]?.string
    }

    /// Still coming (the indicator shows these).
    var coming: Bool { ["queued", "downloading", "cancelling"].contains(state) }
    /// A bar while it is not finished.
    var showsProgress: Bool { ["queued", "downloading", "pausing", "paused"].contains(state) }

    /// What it is doing, as the panel says it (downloads.js labels).
    var stateKey: String {
        if state == "opening" {
            if action == "save" || action == "save_gallery" { return "Guardando…" }
            if action == "share" { return "Preparando para compartir…" }
        }
        return TGDownload.labels[state] ?? "En cola"
    }

    /// «1,2 MB / 3 MB · 40%», or only what has arrived when the size is unknown.
    var amount: String {
        let have = TGDownload.size(bytes)
        guard let total else { return have }
        return have + " / " + TGDownload.size(total) + (percent.map { " · \($0)%" } ?? "")
    }

    /// A size in the system's words, but «0 bytes» rather than «Zero KB» before anything arrives.
    static func size(_ bytes: Int64) -> String {
        let format = ByteCountFormatter()
        format.countStyle = .file
        format.allowsNonnumericFormatting = false
        return format.string(fromByteCount: bytes)
    }

    /// A photo or a video, which can also go to the gallery.
    var galleryMedia: Bool { TGDownload.galleryName(name) }

    static func galleryName(_ name: String?) -> Bool {
        let suffix = (name ?? "").split(separator: ".").last.map { $0.lowercased() } ?? ""
        return ["jpg", "jpeg", "png", "webp", "gif", "heic", "mp4", "mov", "m4v", "webm", "mkv"].contains(suffix)
    }

    static let labels = ["queued": "En cola", "downloading": "Descargando…", "pausing": "Pausando…", "paused": "Pausada",
                         "ready": "Descarga completada", "failed": "Descarga fallida", "cancelling": "Cancelando…",
                         "cancelled": "Descarga cancelada", "opening": "Abriendo…"]
    static let errors = [
        "permission": "Este archivo está protegido o la cuenta ya no está disponible.",
        "timeout": "La descarga se interrumpió por falta de respuesta. Puedes reintentarla.",
        "network": "La descarga se interrumpió. Comprueba la conexión y vuelve a intentarlo.",
        "storage_full": "No hay espacio suficiente para guardar el archivo.",
        "rate_limited": "Telegram ha limitado temporalmente las descargas. Espera antes de volver a intentarlo.",
        "unavailable": "El archivo ya no está disponible.",
        "unexpected": "No se pudo completar la descarga. Puedes reintentarla.",
        "open_failed": "No se pudo abrir el archivo. Puedes guardarlo o compartirlo.",
    ]
    var errorKey: String? { error.map { TGDownload.errors[$0] ?? TGDownload.errors["unexpected"]! } }
}

/// The downloads of the active account. Everything is dropped when the account, the stage or the lock changes.
@available(iOS 17.0, *)
@MainActor
public final class TGDownloads: ObservableObject {
    unowned let store: TGStore
    /// Newest first, as the core lists them.
    @Published public private(set) var items: [TGDownload] = []
    /// The panel is open.
    @Published public var showing = false
    /// A line over the list: what failed.
    @Published public private(set) var notice: String?

    /// What the panel says over the list: what failed, or that there is nothing.
    public var heading: String? { notice ?? (items.isEmpty ? store.t("No hay descargas.") : nil) }
    private var owner: String?
    private var ownerRevision = -1
    private var revision: Int64 = -1
    /// What to do with a download once it is ready (open, save, share).
    private var pending: [String: (attempt: JSONValue, action: String)] = [:]

    private func current(_ item: TGDownload) -> TGDownload? {
        guard context, ownerRevision == store.revision, owner == store.account, item.account == owner else { return nil }
        return items.first { $0.id == item.id && $0.attempt == item.attempt }
    }

    init(store: TGStore) {
        self.store = store
    }

    private var context: Bool { !store.locked && store.stage == .ready && store.account != nil }

    /// The newest download still on its way, for the indicator.
    public var latest: TGDownload? { items.filter(\.coming).max { $0.startedRevision < $1.startedRevision } }

    /// The one for a message, if there is one.
    public func item(peer: Int64, message: Int64) -> TGDownload? {
        items.first { $0.peer == peer && $0.messageID == message }
    }

    /// Another account, the lock or signing out: nothing of the previous one stays.
    func follow() {
        guard owner != store.account || ownerRevision != store.revision || !context else { return }
        // 5.1: the panel stays open while the same account goes on (from its saved chats to ready).
        let sameAccount = owner != nil && owner == store.account && context
        items = []
        pending = [:]
        revision = -1
        notice = nil
        if !sameAccount { showing = false }
        owner = store.account
        ownerRevision = store.revision
    }

    /// The `downloads` event or the `state` snapshot: every job of the account, with a revision.
    func update(_ payload: JSONValue?) {
        follow()
        guard context, let payload, payload["account"]?.string == owner, let list = payload["items"]?.array else { return }
        let incoming = payload["revision"]?.int ?? 0
        guard incoming >= revision else { return }
        revision = incoming
        let known = Dictionary(items.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        var seen = Set<String>()
        let next = list.compactMap(TGDownload.init).filter {
            $0.account == owner && seen.insert($0.id).inserted
        }.map { item in
            // An answer to an action can be newer than the event that follows it.
            if let old = known[item.id], old.revision > item.revision { return old }
            return item
        }
        if items != next { items = next }
        pending = pending.filter { seen.contains($0.key) }
        settle()
    }

    /// Events can overtake a start response. A retry reuses the id, never its authorization.
    @discardableResult
    private func accept(_ item: TGDownload) -> TGDownload? {
        guard context, ownerRevision == store.revision, owner == store.account, item.account == owner else { return nil }
        if let index = items.firstIndex(where: { $0.id == item.id }) {
            if items[index].revision > item.revision {
                return items[index].attempt == item.attempt ? items[index] : nil
            }
            items[index] = item
        } else {
            guard item.revision >= revision else { return nil }
            items.insert(item, at: 0)
        }
        revision = max(revision, item.revision)
        return item
    }

    /// Consume an action once, only on the matching attempt and account generation.
    private func settle() {
        for item in items {
            guard let request = pending[item.id] else { continue }
            guard request.attempt == item.attempt, ["queued", "downloading", "ready"].contains(item.state) else {
                pending[item.id] = nil
                continue
            }
            guard item.state == "ready" else { continue }
            pending[item.id] = nil
            let started = ownerRevision
            Task {
                guard started == ownerRevision else { return }
                await open(item, request.action)
            }
        }
    }

    /// The panel, with the latest state.
    public func show() {
        follow()
        guard context else { return }
        showing = true
        Task { await refresh() }
    }

    public func refresh() async {
        guard context, let account = owner else { return }
        let started = store.revision
        do {
            let answer = try await store.client.downloadStatus(account: .string(account))
            guard started == store.revision else { return }
            notice = nil
            update(answer)
        } catch {
            guard !(error is CancellationError) else { return }
            if started == store.revision { notice = store.t("No se pudo consultar la descarga. Vuelve a intentarlo.") }
        }
    }

    /// Fetches a message's file (once) and then opens, saves or shares it. `panel`: show the panel meanwhile,
    /// as the web does; the viewer shows the progress itself.
    public func start(peer: Int64, message: TGMessage, action: String = "file", panel: Bool = true) async {
        follow()
        guard context, let account = owner else { return }
        if panel { showing = true }
        let started = store.revision
        do {
            let answer = try await store.client.downloadStart(peer: .number(Double(peer)), id: .number(Double(message.id)),
                                                              account: .string(account),
                                                              name: message.filename.map(JSONValue.string))
            guard started == store.revision, !Task.isCancelled, let answerItem = TGDownload(answer),
                  let item = accept(answerItem) else { return }
            if ["queued", "downloading", "ready"].contains(item.state) {
                pending[item.id] = (item.attempt, action)
            }
            notice = nil
            settle()
        } catch {
            guard started == store.revision, !(error is CancellationError) else { return }
            let text = store.t("No se pudo iniciar la descarga. Comprueba la conexión y vuelve a intentarlo.")
            if panel { notice = text } else { store.toast = text }
            TGHaptics.error()
        }
    }

    /// pause, resume, cancel, retry, dismiss or delete.
    public func control(_ item: TGDownload, _ action: String) async {
        guard current(item) != nil, let account = owner else { return }
        pending[item.id] = nil
        let started = store.revision
        let id = JSONValue.string(item.id), owner = JSONValue.string(account)
        do {
            let answer: JSONValue
            switch action {
            case "pause": answer = try await store.client.downloadPause(id: id, account: owner, attempt: item.attempt)
            case "resume": answer = try await store.client.downloadResume(id: id, account: owner, attempt: item.attempt)
            case "cancel": answer = try await store.client.downloadCancel(id: id, account: owner, attempt: item.attempt)
            case "retry": answer = try await store.client.downloadRetry(id: id, account: owner, attempt: item.attempt)
            case "delete": answer = try await store.client.downloadDelete(id: id, account: owner, attempt: item.attempt)
            default: answer = try await store.client.downloadDismiss(id: id, account: owner, attempt: item.attempt)
            }
            guard started == store.revision, current(item) != nil else { return }
            if action == "delete" || action == "dismiss" {
                items.removeAll { $0.id == item.id }
            } else if let fresh = TGDownload(answer) {
                accept(fresh)
            }
        } catch {
            guard !(error is CancellationError) else { return }
            if started == store.revision, current(item) != nil { failed() }
        }
    }

    /// file (open with the system), save, save_gallery or share a finished download.
    public func open(_ item: TGDownload, _ action: String) async {
        guard item.state == "ready", current(item)?.state == "ready", let account = owner else { return }
        let started = store.revision
        do {
            let answer = try await store.client.downloadOpen(id: .string(item.id), action: .string(action),
                                                            account: .string(account), attempt: item.attempt)
            guard started == store.revision, current(item) != nil else { return }
            if answer["cancelled"]?.bool == true { return }  // the system's picker was closed
            if answer["opened"]?.bool != true {
                say(store.t(TGDownload.errors["open_failed"]!))
            } else if action == "save_gallery" {
                say(store.t("Guardado en la galería."))
                TGHaptics.success()
            } else if action == "save" {
                say(store.t("Archivo guardado."))
                TGHaptics.success()
            }
            await refresh()
        } catch {
            guard !(error is CancellationError) else { return }
            if started == store.revision, current(item) != nil { failed() }
        }
    }

    private func failed() {
        say(store.t("No se pudo completar esta acción. Vuelve a intentarlo."))
        TGHaptics.error()
    }

    /// In the panel when it is open, as a toast otherwise.
    private func say(_ text: String) {
        if showing { notice = text } else { store.toast = text }
    }
}

// MARK: Classic

/// The panel (`.downloads-sheet`): «+-- Descargas --+», one block per download with its state, its bar,
/// what has arrived and the actions of its state, then «[Actualizar] [Close]».
@available(iOS 17.0, *)
struct TGDownloadsSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var downloads: TGDownloads
    @Environment(\.tgTheme) private var theme
    @State private var choosing: TGDownload?
    @State private var deleting: TGDownload?

    var body: some View {
        TGSheet(title: store.t("Descargas")) {
            if let notice = downloads.heading {
                Text(notice).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                    .padding(.horizontal, theme.emLength(0.4)).padding(.bottom, theme.emLength(0.4))
            }
            if !downloads.items.isEmpty {
                ScrollView {
                    VStack(spacing: 0) { ForEach(downloads.items) { row($0) } }
                }
                .frame(maxHeight: tgWindowHeight() * 0.55)
            }
            Text(store.t("Puedes cerrar este panel. Las descargas continuarán mientras la app esté activa."))
                .font(theme.ems(0.85)).foregroundStyle(theme.muted)
                .padding(theme.emLength(0.4))
            HStack(spacing: theme.emLength(0.4)) {
                TGButton(store.t("Actualizar")) { Task { await downloads.refresh() } }
                TGButton(store.t("Close"), primary: true) { downloads.showing = false }
            }
            .padding(.horizontal, theme.emLength(0.2))
        }
        .confirmationDialog(store.t("Save"), isPresented: Binding(get: { choosing != nil }, set: { if !$0 { choosing = nil } }),
                            presenting: choosing) { item in
            Button(store.t("Guardar en archivos")) { Task { await downloads.open(item, "save") } }
            Button(store.t("Guardar en galería")) { Task { await downloads.open(item, "save_gallery") } }
        }
        .alert(store.t("¿Eliminar el archivo descargado? No se puede deshacer."),
               isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }), presenting: deleting) { item in
            Button(store.t("Eliminar archivo"), role: .destructive) { Task { await downloads.control(item, "delete") } }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
    }

    private func row(_ item: TGDownload) -> some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.25)) {
            Text(item.name.isEmpty ? store.t("File") : item.name).font(theme.ems(1, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                .lineLimit(2)
            Text(store.t(item.stateKey)).font(theme.ems(0.85)).foregroundStyle(theme.muted)
            if item.showsProgress { TGProgressLine(fraction: item.percent.map { Double(min(99, $0)) / 100 }) }
            Text(item.amount).font(theme.ems(0.85)).foregroundStyle(theme.textStyle)
                .accessibilityLabel(store.t("Progreso de descarga") + " " + item.amount)
            if let error = item.errorKey {
                Text(store.t(error)).font(theme.ems(0.85)).foregroundStyle(theme.danger)
            }
            TGFlow(spacing: theme.emLength(0.3)) {
                ForEach(actions(item), id: \.0) { key, danger, act in
                    TGButton(store.t(key), danger: danger, action: act)
                }
            }
        }
        .padding(theme.emLength(0.5))
        .frame(maxWidth: .infinity, alignment: .leading)
        .tgSeparator(theme, style: "dashed", color: theme.line)
        .accessibilityElement(children: .contain)
    }

    /// The actions its state allows, in the web's order.
    private func actions(_ item: TGDownload) -> [(String, Bool, () -> Void)] {
        tgDownloadActions(item, downloads: downloads, save: { choosing = $0 }, delete: { deleting = $0 })
    }
}

/// The actions a download's state allows (downloads.js draw()): pause, resume, cancel, retry, open, save,
/// share, remove from the list, delete the file. `save` and `delete` ask first.
@available(iOS 17.0, *)
@MainActor
func tgDownloadActions(_ item: TGDownload, downloads: TGDownloads, save: @escaping (TGDownload) -> Void,
                       delete: @escaping (TGDownload) -> Void) -> [(String, Bool, () -> Void)] {
    var list: [(String, Bool, () -> Void)] = []
    let state = item.state
    func control(_ action: String) -> () -> Void { { Task { await downloads.control(item, action) } } }
    if ["queued", "downloading"].contains(state) { list.append(("Pausar", false, control("pause"))) }
    if state == "paused" { list.append(("Reanudar", false, control("resume"))) }
    if ["queued", "downloading", "paused"].contains(state) { list.append(("Cancelar", false, control("cancel"))) }
    if ["failed", "cancelled"].contains(state) { list.append(("Reintentar desde el principio", false, control("retry"))) }
    if state == "ready" {
        list.append(("Open", false, { Task { await downloads.open(item, "file") } }))
        list.append(("Save", false, {
            if item.galleryMedia { save(item) } else { Task { await downloads.open(item, "save") } }
        }))
        list.append(("Share", false, { Task { await downloads.open(item, "share") } }))
    }
    if !["queued", "downloading", "cancelling", "pausing", "opening"].contains(state) { list.append(("Quitar", false, control("dismiss"))) }
    if state == "ready" { list.append(("Eliminar archivo", true, { delete(item) })) }
    else if state == "paused" { list.append(("Eliminar archivo", true, control("delete"))) }  // only a partial file
    return list
}

/// A progress bar in the text colour over a quiet track (`progress`); moving when the size is unknown.
@available(iOS 17.0, *)
struct TGProgressLine: View {
    let fraction: Double?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        GeometryReader { box in
            ZStack(alignment: .leading) {
                Rectangle().fill(theme.line.opacity(0.6))
                if let fraction {
                    Rectangle().fill(theme.text).frame(width: box.size.width * max(0, min(1, fraction)))
                        .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.2), value: fraction)
                } else {
                    TGSweepingBar(width: box.size.width, color: theme.text, still: theme.reduceMotion)
                }
            }
            .clipped()
        }
        .frame(height: 4)
    }
}

/// 5.0: the bar that crosses the track while the size is unknown. One repeating animation that the system draws,
/// instead of drawing the view again twenty times a second (the same 1.2 s sweep as before).
@available(iOS 17.0, *)
private struct TGSweepingBar: View {
    let width: CGFloat
    let color: Color
    let still: Bool
    @State private var moving = false

    var body: some View {
        Rectangle().fill(color).frame(width: width * 0.3)
            .offset(x: still ? -width * 0.3 : (moving ? width : -width * 0.3))
            .onAppear {
                guard !still else { return }
                withAnimation(.linear(duration: 1.2).repeatForever(autoreverses: false)) { moving = true }
            }
    }
}

/// The active download's progress, with its own remembered corner.
@available(iOS 17.0, *)
struct TGDownloadIndicator: View {
    @ObservedObject var store: TGStore
    @ObservedObject var downloads: TGDownloads
    var modern = false
    @Environment(\.tgTheme) private var theme
    @AppStorage("tg.native.download-corner") private var corner = 1
    /// 5.1: kept in @State and set back to zero inside the corner's own animation. A @GestureState went back to
    /// zero in an empty transaction when the finger lifted, so the indicator snapped to its old corner first.
    @State private var drag: CGSize = .zero
    /// Only tells a cancelled drag (no onEnded) apart, so the indicator still goes back to its corner.
    @GestureState private var dragging = false
    @State private var buttonSize: CGSize = .zero

    var body: some View {
        // A real container (not Group, which hands its modifiers to a child that may not be there).
        ZStack { content }
            // 5.1: the size measured for the last download was kept, so the next one drew one frame placed for the
            // previous size and then jumped; it is measured again (and hidden meanwhile) once the last one has gone.
            .onChange(of: downloads.latest == nil) { _, gone in if gone { buttonSize = .zero } }
            .onChange(of: dragging) { _, now in
                guard !now else { return }
                DispatchQueue.main.async {
                    guard drag != .zero else { return }
                    withAnimation(theme.reduceMotion ? nil : theme.spring) { drag = .zero }
                }
            }
    }

    @ViewBuilder private var content: some View {
        if let item = downloads.latest {
            GeometryReader { proxy in
                let area = proxy.size
                let anchor = position(corner, in: area)
                // The button's own size, not the frame's that caps it, so a corner holds it 12 points from the edges.
                indicator(item)
                    .onGeometryChange(for: CGSize.self) { $0.size } action: { buttonSize = $0 }
                    .frame(maxWidth: min(320, area.width * 0.75))
                    .fixedSize(horizontal: false, vertical: true)
                    // Before the button's tap, so letting go after a drag does not open the panel too.
                    .highPriorityGesture(
                        DragGesture(minimumDistance: theme.presentation.gestures.drag(8), coordinateSpace: .global)
                            .updating($dragging) { _, state, _ in state = true }
                            .onChanged { value in drag = value.translation }
                            .onEnded { value in
                                let x = anchor.x + value.translation.width
                                let y = anchor.y + value.translation.height
                                let next = (x < area.width / 2 ? 0 : 1) + (y < area.height / 2 ? 0 : 2)
                                withAnimation(theme.reduceMotion ? nil : theme.spring) {
                                    corner = next
                                    drag = .zero
                                }
                                TGHaptics.tap()
                            }
                    )
                    .position(dragged(from: anchor, in: area))
                    // 5.0: hidden until its size is known, so its first frame is not drawn off its corner and jumps.
                    .opacity(buttonSize == .zero ? 0 : 1)
                    .animation(theme.reduceMotion ? nil : theme.spring, value: corner)
            }
            .transition(.opacity)
        }
    }

    private func dragged(from anchor: CGPoint, in area: CGSize) -> CGPoint {
        let halfWidth = min(buttonSize.width, area.width) / 2
        let halfHeight = min(buttonSize.height, area.height) / 2
        return CGPoint(x: min(max(halfWidth, anchor.x + drag.width), area.width - halfWidth),
                       y: min(max(halfHeight, anchor.y + drag.height), area.height - halfHeight))
    }

    private func position(_ corner: Int, in size: CGSize) -> CGPoint {
        let insetX = min(size.width / 2, 12 + buttonSize.width / 2)
        let insetY = min(size.height / 2, 12 + buttonSize.height / 2)
        return CGPoint(x: corner % 2 == 0 ? insetX : size.width - insetX,
                       y: corner < 2 ? insetY : size.height - insetY)
    }

    private func indicator(_ item: TGDownload) -> some View {
        let name = item.name.isEmpty ? store.t("File") : item.name
        let progress = item.percent.map { "\($0)%" } ?? item.amount
        return Button { downloads.show() } label: {
            HStack(spacing: 8) {
                if modern {
                    // iOS draws the circular ProgressView as a spinner even with a value: a ring that fills instead.
                    if let percent = item.percent {
                        ZStack {
                            Circle().stroke(theme.strong.opacity(0.25), lineWidth: 2)
                            Circle().trim(from: 0, to: CGFloat(min(100, max(0, percent))) / 100)
                                .stroke(theme.strong, style: StrokeStyle(lineWidth: 2, lineCap: .round))
                                .rotationEffect(.degrees(-90))
                        }
                        .frame(width: 16, height: 16)
                        .animation(.easeOut(duration: 0.25), value: percent)
                    } else {
                        ProgressView().progressViewStyle(.circular).controlSize(.small).tint(theme.strong)
                            .frame(width: 18, height: 18)
                    }
                } else {
                    Text("↓").font(theme.ems(1, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                }
                Text(name).lineLimit(1).truncationMode(.middle).foregroundStyle(theme.textStyle)
                Text(progress).monospacedDigit().foregroundStyle(theme.muted)
            }
            .font(modern ? theme.font(.footnote) : theme.ems(0.85))
            .padding(.horizontal, 12).padding(.vertical, 7)
            .frame(minHeight: 44)
            .background {
                if modern { Capsule().fill(.regularMaterial) } else { theme.buttonShape.fill(theme.fill(theme.panel)) }
            }
            .overlay { if !modern { theme.buttonShape.stroke(theme.line, lineWidth: 1) } }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel([store.t("Descargas"), name, progress].joined(separator: " · "))
    }
}

// MARK: Modern

/// The panel with the system's controls: a sheet at half height that can grow, a row per download
/// with a bar and its actions in buttons and a menu.
@available(iOS 17.0, *)
struct TGModernDownloadsSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var downloads: TGDownloads
    @Environment(\.tgTheme) private var theme
    @State private var choosing: TGDownload?
    @State private var deleting: TGDownload?

    var body: some View {
        NavigationStack {
            List {
                if let notice = downloads.heading {
                    Text(notice).font(theme.font(.footnote)).foregroundStyle(theme.muted).listRowBackground(Color.clear)
                }
                ForEach(downloads.items) { item in
                    row(item).listRowBackground(theme.text.opacity(0.06))
                }
                Section {
                } footer: {
                    Text(store.t("Puedes cerrar este panel. Las descargas continuarán mientras la app esté activa."))
                        .font(theme.font(.footnote)).foregroundStyle(theme.muted)
                }
            }
            .scrollContentBackground(.hidden)
            .background(theme.backgroundStyle)
            .refreshable { await downloads.refresh() }
            .navigationTitle(store.t("Descargas"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Close")) { downloads.showing = false }.font(theme.font(.body, bold: true))
                }
            }
        }
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.background)
        .tint(theme.strong)
        .preferredColorScheme(theme.dark ? .dark : .light)
        .confirmationDialog(store.t("Save"), isPresented: Binding(get: { choosing != nil }, set: { if !$0 { choosing = nil } }),
                            presenting: choosing) { item in
            Button(store.t("Guardar en archivos")) { Task { await downloads.open(item, "save") } }
            Button(store.t("Guardar en galería")) { Task { await downloads.open(item, "save_gallery") } }
        }
        .alert(store.t("¿Eliminar el archivo descargado? No se puede deshacer."),
               isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }), presenting: deleting) { item in
            Button(store.t("Eliminar archivo"), role: .destructive) { Task { await downloads.control(item, "delete") } }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
    }

    private func row(_ item: TGDownload) -> some View {
        let actions = tgDownloadActions(item, downloads: downloads, save: { choosing = $0 }, delete: { deleting = $0 })
        return VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Image(systemName: item.state == "ready" ? "checkmark.circle.fill"
                      : item.state == "failed" ? "exclamationmark.triangle.fill" : "arrow.down.circle")
                    .foregroundStyle(item.state == "failed" ? theme.danger : theme.strong)
                Text(item.name.isEmpty ? store.t("File") : item.name).font(theme.font(.body, bold: true))
                    .foregroundStyle(theme.textStyle).lineLimit(2)
            }
            if item.showsProgress {
                if let percent = item.percent {
                    ProgressView(value: Double(min(99, percent)), total: 100).tint(theme.strong)
                } else {
                    ProgressView().progressViewStyle(.linear).tint(theme.strong)
                }
            }
            HStack {
                Text(store.t(item.stateKey))
                Spacer()
                Text(item.amount).monospacedDigit()
            }
            .font(theme.font(.footnote)).foregroundStyle(theme.muted)
            if let error = item.errorKey {
                Text(store.t(error)).font(theme.font(.footnote)).foregroundStyle(theme.danger)
            }
            if !actions.isEmpty {
                HStack(spacing: 8) {
                    ForEach(Array(actions.prefix(3).enumerated()), id: \.offset) { _, entry in
                        Button(store.t(entry.0), role: entry.1 ? .destructive : nil, action: entry.2)
                            .buttonStyle(.bordered).controlSize(.small)
                    }
                    if actions.count > 3 {
                        Menu {
                            ForEach(Array(actions.dropFirst(3).enumerated()), id: \.offset) { _, entry in
                                Button(store.t(entry.0), role: entry.1 ? .destructive : nil, action: entry.2)
                            }
                        } label: {
                            Image(systemName: "ellipsis.circle").font(.title3)
                        }
                        .accessibilityLabel(store.t("Más"))
                    }
                }
                .font(theme.font(.footnote))
            }
        }
        .padding(.vertical, 4)
        .accessibilityElement(children: .contain)
    }
}
