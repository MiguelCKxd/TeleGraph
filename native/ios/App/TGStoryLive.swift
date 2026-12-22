// The Live screen owns an account-scoped broadcast. Camera streams reuse
// the group-call engine. An external encoder receives only the endpoint
// explicitly requested for the chosen identity.
@preconcurrency import AVFoundation
import SwiftUI
import UniformTypeIdentifiers

@available(iOS 17.0, *)
private struct TGStoryComment: Identifiable {
    let id: Int64
    let name: String
    let text: String
    let stars: Int64

    init?(_ value: JSONValue) {
        guard let id = value["id"]?.int, let text = value["text"]?.string else { return nil }
        self.id = id
        self.text = text
        self.name = value["name"]?.string ?? ""
        self.stars = value["stars"]?.int ?? 0
    }
}

@available(iOS 17.0, *)
struct TGStoryLive: View {
    private enum Request: String, Identifiable {
        case start = "Start streaming now?", reset = "Reset the stream key? This disconnects external encoders."
        case stop = "End this live stream?", remove = "Delete this comment?"
        var id: String { rawValue }
        var label: String {
            switch self {
            case .start: "Start live stream"
            case .reset: "Reset stream key"
            case .stop: "End live stream"
            case .remove: "Delete comment"
            }
        }
    }

    @ObservedObject private var store: TGStore
    @ObservedObject private var calls: TGCalls
    @StateObject private var post: TGStoryPostOptions
    @Environment(\.dismiss) private var dismiss
    @Environment(\.scenePhase) private var phase
    @State private var external = false
    @State private var enabled = true
    @State private var price = "0"
    @State private var key = ""
    @State private var address = ""
    @State private var reveal = false
    @State private var copied = ""
    @State private var active: String?
    @State private var groupToken: String?
    @State private var comments: [TGStoryComment] = []
    @State private var viewers: Int64 = 0
    @State private var removing: Int64?
    @State private var request: Request?
    @State private var pending = false
    @State private var refreshing = false
    @State private var editing = false
    @State private var error = ""
    @State private var pollFailed = false
    @State private var receivedStatus = false
    private let closeCamera: () -> Void

    init(store: TGStore, closeCamera: @escaping () -> Void = {}) {
        self.store = store
        self.closeCamera = closeCamera
        calls = store.calls
        _post = StateObject(wrappedValue: TGStoryPostOptions(store: store, live: true))
    }

    private var validPrice: Int? {
        guard enabled, !price.isEmpty else { return 0 }
        guard let amount = Int(price), (0...1_000_000).contains(amount) else { return nil }
        return amount
    }

    private var canStart: Bool {
        guard active == nil, post.ready && !pending && validPrice != nil else { return false }
        if external { return post.rtmp && !key.isEmpty && !address.isEmpty }
        return post.live && calls.featureOn && calls.call == nil && calls.group == nil && AVCaptureDevice.default(for: .video) != nil
    }

    private var polling: String? {
        phase == .active && post.current && !pollFailed ? active : nil
    }

    var body: some View {
        NavigationStack {
            Group {
                if active == nil {
                    Form {
                        TGStoryAudience(post: post)
                        if post.loaded && post.activeRTMP == nil && (post.live || post.rtmp) {
                            controls
                            if post.rtmp {
                                Section {
                                    Toggle(store.t("Stream with another app"), isOn: $external)
                                    if external { endpoint }
                                }
                            }
                            if !external && AVCaptureDevice.default(for: .video) == nil {
                                Text(store.t("No camera on this device.")).foregroundStyle(.secondary)
                            } else if !external && !calls.featureOn {
                                Text(store.t("Enable calls in Complex features. Microphone and camera start only when you call or answer."))
                                    .foregroundStyle(.secondary)
                            }
                        }
                    }
                    .disabled(pending)
                } else {
                    monitor
                }
            }
            .navigationTitle(store.t("Live"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                if active == nil {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar")) { closePanel() }.disabled(pending)
                    }
                } else {
                    if external {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(store.t("Close")) { closePanel() }.disabled(pending)
                                .accessibilityIdentifier("TG.story.live.close")
                        }
                    }
                    ToolbarItem(placement: .topBarTrailing) {
                        Button { editing = true } label: { Label(store.t("Live settings"), systemImage: "gearshape") }
                            .disabled(pending || (post.activeRTMP != nil && !receivedStatus))
                    }
                }
            }
            .safeAreaInset(edge: .bottom) {
                VStack(spacing: 8) {
                    if !error.isEmpty { Text(error).font(.footnote).foregroundStyle(.red).multilineTextAlignment(.center) }
                    if pending { ProgressView() }
                    if active == nil {
                        Button(store.t("Start live stream")) { request = .start }
                            .buttonStyle(.borderedProminent).disabled(!canStart)
                    } else {
                        Button(store.t("End live stream"), role: .destructive) { request = .stop }
                            .buttonStyle(.bordered).disabled(pending)
                    }
                }
                .padding(10)
                .frame(maxWidth: .infinity)
                .background(.bar)
            }
        }
        .interactiveDismissDisabled(pending || active != nil)
        .sheet(isPresented: $editing) { settings }
        .confirmationDialog(request.map { store.t($0.rawValue) } ?? "",
                            isPresented: Binding(get: { request != nil }, set: { if !$0 { request = nil } }),
                            titleVisibility: .visible, presenting: request) { action in
            Button(store.t(action.label), role: action == .start ? nil : .destructive) {
                Task { await run(action) }
            }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .onChange(of: external) {
            clearKey()
            if external && active == nil && post.activeRTMP == nil { Task { await fetchEndpoint(reset: false) } }
        }
        .onChange(of: post.peer) {
            external = false
            clearKey()
            error = ""
        }
        .onChange(of: post.activeRTMP, initial: true) { resumeExternal() }
        .onChange(of: phase) { if phase != .active { reveal = false } }
        .onChange(of: store.revision) { clearKey(); dismiss() }
        .onChange(of: store.locked) { _, locked in if locked { clearKey(); dismiss() } }
        .onDisappear { clearKey() }
        .task(id: polling) {
            guard let token = polling else { return }
            while active == token && post.current && !Task.isCancelled {
                if !pending && !editing { await refresh(token: token) }
                do { try await Task.sleep(for: .seconds(2)) } catch { return }
            }
        }
    }

    @ViewBuilder private var controls: some View {
        Section {
            Toggle(store.t("Allow comments"), isOn: $enabled)
            if enabled {
                HStack {
                    Text(store.t("Stars per comment"))
                    Spacer()
                    TextField("0", text: $price).keyboardType(.numberPad)
                        .multilineTextAlignment(.trailing).frame(maxWidth: 105)
                        .accessibilityLabel(store.t("Stars per comment"))
                        .foregroundStyle(validPrice == nil ? Color.red : Color.primary)
                }
            }
        }
    }

    @ViewBuilder private var endpoint: some View {
        if key.isEmpty {
            if !pending { Button(store.t("Retry")) { Task { await fetchEndpoint(reset: false) } } }
        } else {
            copyable("Stream URL", address)
            copyable("Stream key", key, hidden: !reveal)
            Button(store.t(reveal ? "Hide stream key" : "Show stream key")) { reveal.toggle() }
            Button(store.t("Reset stream key"), role: .destructive) { request = .reset }
        }
    }

    private func copyable(_ label: String, _ value: String, hidden: Bool = false) -> some View {
        HStack {
            VStack(alignment: .leading) {
                Text(store.t(label)).font(.caption).foregroundStyle(.secondary)
                Text(verbatim: hidden ? "••••••••" : value).font(.callout.monospaced()).privacySensitive()
            }
            Spacer()
            Button {
                UIPasteboard.general.setItems([[UTType.plainText.identifier: value]],
                                              options: [.localOnly: true, .expirationDate: Date().addingTimeInterval(120)])
                copied = label
            } label: {
                Label(store.t(copied == label ? "Copied" : "Copy"), systemImage: copied == label ? "checkmark" : "doc.on.doc")
                    .labelStyle(.iconOnly)
            }
            .buttonStyle(.borderless)
        }
    }

    private var monitor: some View {
        List {
            if let owner = post.liveOwner {
                Label(owner, systemImage: external ? "antenna.radiowaves.left.and.right" : "video")
            }
            Label(store.t("Viewers") + " · " + String(viewers), systemImage: "eye")
            if let group = calls.group, let groupToken, groupToken == group.token, !external {
                if group.video, let frame = calls.local {
                    Image(uiImage: frame).resizable().scaledToFit().frame(maxHeight: 310)
                }
                if group.active, !group.viewOnly {
                    HStack {
                        Button {
                            Task { await media("mute", enabled: !group.muted, token: groupToken) }
                        } label: {
                            Label(store.t(group.muted ? "Unmute microphone" : "Mute microphone"),
                                  systemImage: group.muted ? "mic.slash" : "mic")
                        }
                        Spacer()
                        Button {
                            Task { await media("camera", enabled: !group.video, token: groupToken) }
                        } label: {
                            Label(store.t(group.video ? "Stop camera" : "Start camera"),
                                  systemImage: group.video ? "video.slash" : "video")
                        }
                    }
                    .buttonStyle(.borderless)
                    .disabled(pending)
                }
            }
            if pollFailed {
                Button(store.t("Retry")) { error = ""; pollFailed = false }
            }
            Section(store.t("Comments")) {
                ForEach(comments.reversed()) { comment in
                    VStack(alignment: .leading, spacing: 5) {
                        HStack {
                            Text(verbatim: comment.name).font(.headline)
                            if comment.stars > 0 { Label(String(comment.stars), systemImage: "star.fill").foregroundStyle(.orange) }
                        }
                        Text(verbatim: comment.text)
                    }
                    .swipeActions(allowsFullSwipe: false) {
                        Button(store.t("Delete comment"), role: .destructive) {
                            removing = comment.id
                            request = .remove
                        }
                    }
                }
            }
        }
    }

    private var settings: some View {
        NavigationStack {
            Form {
                controls
                if !error.isEmpty { Text(error).foregroundStyle(.red) }
            }
            .navigationTitle(store.t("Live settings"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar")) { editing = false }.disabled(pending)
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Save")) { Task { await save() } }.disabled(validPrice == nil || pending)
                }
            }
        }
        .interactiveDismissDisabled(pending)
    }

    /// The status task uses the existing token. Do not fetch an encoder key or start a new stream.
    private func resumeExternal() {
        guard active == nil, let token = post.activeRTMP else { return }
        clearKey()
        error = ""
        external = true
        active = token
    }

    private func closePanel() {
        clearKey()
        if external { closeCamera() }
        dismiss()
    }

    private func clearKey() {
        key = ""
        address = ""
        reveal = false
        copied = ""
    }

    private func send(_ action: String, fields: [String: JSONValue] = [:], token: String? = nil) async throws -> JSONValue {
        guard post.current else { throw CancellationError() }
        return try await store.client.bound(to: post.account).storyLive(account: .string(post.account),
            action: .string(action), options: .object(fields), token: token.map(JSONValue.string))
    }

    private func fetchEndpoint(reset: Bool) async {
        guard external, post.rtmp, !pending, active == nil, post.activeRTMP == nil else { return }
        let peer = post.peer
        clearKey()
        pending = true
        defer { pending = false }
        do {
            let value = try await send(reset ? "reset_rtmp" : "rtmp", fields: ["peer": .number(Double(peer))])
            guard post.current, peer == post.peer, external, active == nil, post.activeRTMP == nil else { return }
            guard let url = value["url"]?.string, !url.isEmpty, let new = value["key"]?.string, !new.isEmpty else {
                throw CocoaError(.fileReadCorruptFile)
            }
            error = ""
            address = url
            key = new
        } catch { self.error = store.t("Stream unavailable.") }
    }

    private var commentsPolicy: [String: JSONValue] {
        ["messages_enabled": .bool(enabled), "stars": .number(Double(validPrice ?? 0))]
    }

    private func run(_ action: Request) async {
        guard !pending, post.current else { return }
        if action == .reset { await fetchEndpoint(reset: true); return }
        if action == .start && !canStart { return }
        pending = true
        error = ""
        defer { pending = false }
        do {
            switch action {
            case .start:
                if !external {
                    guard await AVCaptureDevice.requestAccess(for: .video) else {
                        error = store.t("Allow camera access in Settings.")
                        return
                    }
                    guard post.current, await AVCaptureDevice.requestAccess(for: .audio) else {
                        error = store.t("Allow microphone access in Settings.")
                        return
                    }
                }
                guard post.ready, phase == .active else { return }
                var fields = post.options
                fields["caption"] = .string(post.caption)
                fields["audience"] = .string(post.audience)
                fields["rtmp"] = .bool(external)
                fields["video"] = .bool(true)
                fields.merge(commentsPolicy, uniquingKeysWith: { _, latest in latest })
                let result = try await send("start", fields: fields)
                guard post.current else { return }
                guard let token = result["token"]?.string, !token.isEmpty else { throw CocoaError(.fileReadCorruptFile) }
                if let group = result["group"], let id = group["token"]?.string, !id.isEmpty {
                    groupToken = id
                    if calls.group == nil { calls.receiveGroup(group) }
                }
                clearKey()
                active = token
            case .stop:
                try await stopStream()
            case .remove:
                guard let token = active, let id = removing, comments.contains(where: { $0.id == id }) else { return }
                _ = try await send("delete_comment", fields: ["id": .number(Double(id))], token: token)
                comments.removeAll { $0.id == id }
                removing = nil
            case .reset: break
            }
        } catch { self.error = store.failureText(error, or: "Stream unavailable.") ?? "" }
    }

    private func stopStream() async throws {
        guard let token = active else { return }
        _ = try await send("stop", token: token)
        guard post.current, active == token else { return }
        if let groupToken, groupToken == calls.group?.token { calls.receiveGroup(nil) }
        active = nil
        closePanel()
    }

    private func refresh(token: String) async {
        guard !refreshing else { return }
        refreshing = true
        defer { refreshing = false }
        do {
            let state = try await send("status", token: token)
            guard post.current, token == active, !pending, !Task.isCancelled else { return }
            receivedStatus = true
            viewers = state["viewers"]?.int ?? 0
            comments = state["comments"]?.array?.compactMap(TGStoryComment.init) ?? []
            if !editing {
                enabled = state["messages_enabled"]?.bool ?? enabled
                price = String(state["stars"]?.int ?? 0)
            }
        } catch {
            guard post.current, !Task.isCancelled, token == active else { return }
            pollFailed = true
            self.error = store.failureText(error, or: "Stream unavailable.") ?? ""
        }
    }

    private func save() async {
        guard let active, post.current, validPrice != nil, !pending else { return }
        pending = true
        defer { pending = false }
        do {
            _ = try await send("settings", fields: commentsPolicy, token: active)
            error = ""
            editing = false
        } catch { self.error = store.failureText(error, or: "Check your story settings.") ?? "" }
    }

    private func media(_ action: String, enabled: Bool, token: String) async {
        guard post.current, active != nil, !pending, calls.group?.token == token else { return }
        pending = true
        defer { pending = false }
        if await calls.groupAct(action, value: .bool(enabled)) == nil { error = store.t("Stream unavailable.") }
    }
}
