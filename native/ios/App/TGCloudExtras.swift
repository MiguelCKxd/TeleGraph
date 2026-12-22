// 5.3.1 · Telegram panel entry points shared by both Apple designs.
import SwiftUI
import CoreImage.CIFilterBuiltins

@available(iOS 17.0, *)
extension TGStore {
    func panelText(_ key: String) -> String {
        let translated = t(key)
        guard translated == key else { return translated }
        if !language.hasPrefix("es") {
            guard !language.hasPrefix("en") else { return translated }
            switch key {
            case "Independent silhouette colors": return t("Pattern colors")
            case "Additional colors on this device": return t("Colors") + " · " + t("Only on this device")
            case "Dim image": return t("Dimming")
            case "Outgoing messages": return t("Color de burbujas enviadas")
            case "Incoming messages": return t("Color de burbujas recibidas")
            default: return translated
            }
        }
        switch key {
        case "Independent silhouette colors": return "Colores independientes de las siluetas"
        case "Only on this device": return "Solo en este dispositivo"
        case "Additional colors on this device": return "Colores adicionales solo en este dispositivo"
        case "Dim image": return "Oscurecer imagen"
        case "Incoming messages": return "Mensajes recibidos"
        case "Outgoing messages": return "Mensajes enviados"
        case "All": return "Todos"
        case "Quote selection": return "Citar selección"
        case "Message effects": return "Efectos de mensaje"
        case "Saved GIFs": return "GIF guardados"
        case "Member tags": return "Etiquetas de miembros"
        case "View as messages": return "Ver como mensajes"
        case "Invite links": return "Enlaces de invitación"
        case "Moderation": return "Moderación"
        case "Content protection": return "Protección del contenido"
        case "Edit story": return "Editar historia"
        case "Close friends": return "Mejores amigos"
        case "Auto-delete messages": return "Autoeliminar mensajes"
        case "Link preview": return "Vista previa del enlace"
        case "Caption above media": return "Texto encima del archivo"
        case "Inline bot": return "Bot integrado"
        case "Replay effect": return "Repetir efecto"
        default: return translated
        }
    }
}

/// Generate locally. Invitation secrets never leave the device for a QR service.
@available(iOS 17.0, *)
struct TGCloudInviteCode: View {
    let url: URL
    @State private var bitmap: UIImage?
    var body: some View {
        VStack {
            if let bitmap {
                Image(uiImage: bitmap).interpolation(.none).resizable().scaledToFit()
                    .frame(maxWidth: 250).padding(16).background(.white).accessibilityHidden(true)
            }
            ShareLink(item: url).buttonStyle(.borderless)
        }
        .frame(maxWidth: .infinity)
        .task(id: url) {
            bitmap = nil
            guard url.absoluteString.utf8.count < 1500 else { return }
            let code = CIFilter.qrCodeGenerator()
            code.message = Data(url.absoluteString.utf8)
            code.correctionLevel = "M"
            if let image = code.outputImage, let data = CIContext().createCGImage(image, from: image.extent) {
                bitmap = UIImage(cgImage: data)
            }
        }
    }
}

extension TGSendSheet {
    var label: String {
        switch self {
        case .bot: "Inline bot"
        case .preview: "Link preview"
        case .effects: "Message effects"
        default: ""
        }
    }

    var icon: String {
        switch self {
        case .bot: "at"
        case .preview: "link"
        default: "sparkles"
        }
    }
}

enum TGCloudInput {
    static func username(_ source: String) -> String? {
        let handle = source.hasPrefix("@") ? String(source.dropFirst()) : source
        guard (3...32).contains(handle.utf8.count),
              handle.utf8.allSatisfy({ (65...90).contains($0) || (97...122).contains($0) || (48...57).contains($0) || $0 == 95 })
        else { return nil }
        return handle
    }

    static func inline(_ text: String) -> Bool {
        guard text.hasPrefix("@"), let boundary = text.prefix(34).firstIndex(of: " ") else { return false }
        return username(String(text[..<boundary])) != nil
    }

    static func quote(_ message: String, selection: NSRange) -> [String: JSONValue]? {
        let length = message.utf16.count
        guard selection.location >= 0, selection.location <= length, selection.length > 0,
              selection.length <= length - selection.location,
              let range = Range(selection, in: message),
              range.lowerBound.samePosition(in: message) != nil,
              range.upperBound.samePosition(in: message) != nil else { return nil }
        let text = String(message[range])
        guard !text.allSatisfy(\.isWhitespace) else { return nil }
        return ["quote": .string(text), "quote_offset": .number(Double(selection.location))]
    }

    @available(iOS 17.0, *)
    @MainActor static func options(_ chat: TGChat, _ draft: TGConversation) -> [TGSendSheet] {
        guard chat.kind != "secret", chat.id == draft.peer, draft.canReply, draft.editing == nil,
              draft.attachments.isEmpty, draft.discussion == nil, !draft.preview, draft.uploading == 0 else { return [] }
        let text = draft.composerText
        if inline(text) { return [.bot] }
        var result: [TGSendSheet] = []
        if draft.composerFormats.contains(where: { $0.style == "link" })
            || text.contains("://") || text.range(of: #"[\p{L}\d-]+\.\p{L}{2,}"#, options: .regularExpression) != nil {
            result.append(.preview)
        }
        if chat.kind == "user", !chat.isSelf, chat.id > 0, draft.canSubmit { result.append(.effects) }
        return result
    }
}

@available(iOS 17.0, *)
struct TGPanelDraft: View {
    let store: TGStore
    let chat: TGChat
    let conversation: TGConversation
    let mode: String
    var quote: [String: JSONValue] = [:]
    @Environment(\.dismiss) private var dismiss
    @State private var draft: TGConversation.ComposeInput?
    @State private var reply: Int64?
    @State private var topic: Int64?

    var body: some View {
        Group {
            if let draft {
                TGCloudPanel(store: store, entry: .compose, peer: chat.id, topic: topic,
                             args: arguments(draft), completed: { value in
                    guard value["peer"]?.int == chat.id, topic == conversation.topic?.id else { return }
                    conversation.completePanel(draft, reply: reply, response: value)
                }) { _ in }
            } else { ProgressView() }
        }
        .onAppear {
            guard draft == nil else { return }
            guard let input = conversation.composeInput(chat), input.editing == nil,
                  conversation.discussion == nil, conversation.attachments.isEmpty,
                  conversation.canReply, !conversation.preview else { dismiss(); return }
            reply = mode == "quote" ? nil : conversation.replyTo
            topic = conversation.topic?.id
            draft = input
        }
        .onChange(of: conversation.peer) { dismiss() }
        .onChange(of: conversation.topic?.id) { dismiss() }
    }

    private func arguments(_ draft: TGConversation.ComposeInput) -> [String: JSONValue] {
        var args = quote
        args["mode"] = .string(mode)
        args["text"] = .string(draft.text)
        args["custom"] = TGDraftEmoji.spans(draft.emoji, in: draft.text)
        args["spans"] = TGDraftFormat.spans(draft.formats, in: draft.text)
        if let reply { args["reply_to"] = .number(Double(reply)) }
        return args
    }
}

@available(iOS 17.0, *)
struct TGCloudDraftBar: View {
    let store: TGStore
    let chat: TGChat
    @ObservedObject var conversation: TGConversation
    let text: String
    @State private var panel: TGSendSheet?
    @Environment(\.tgTheme) private var theme
    var body: some View {
        if chat.kind != "secret", conversation.offersCaptionPosition {
            Toggle(store.panelText("Caption above media"), isOn: $conversation.captionAbove)
                .font(.subheadline).padding(.horizontal, 12)
        } else if chat.kind != "secret", conversation.attachments.isEmpty, TGCloudInput.inline(text) {
            // Merely typing or touching "via" never runs a bot query.
            Button { panel = .bot } label: {
                Label(store.panelText("Inline bot"), systemImage: "at")
                    .font(.subheadline.bold()).padding(.horizontal, 12).frame(minHeight: 40)
                    .background(theme.fill(theme.panel), in: Capsule())
            }
            .buttonStyle(.plain)
            .foregroundStyle(theme.controlStrongStyle)
            .sheet(item: $panel) { item in
                TGPanelDraft(store: store, chat: chat, conversation: conversation, mode: item.rawValue)
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGEffectReplay: View {
    let store: TGStore
    let peer: Int64
    let message: TGMessage
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceMotion) private var reduced
    @State private var animation: URL?
    @State private var replay = 0
    @State private var emoji = ""
    @State private var busy = false
    @State private var work: Task<Void, Never>?

    var body: some View {
        Button(action: play) {
            Text(verbatim: emoji.isEmpty ? message.effectEmoji ?? "✨" : emoji)
                .font(.title3).frame(minWidth: 40, minHeight: 36)
                .phaseAnimator([false, true], trigger: reduced || theme.reduceMotion ? 0 : replay) { view, playing in
                    view.scaleEffect(playing ? 1.45 : 1)
                } animation: { _ in .easeInOut(duration: 0.18) }
                .overlay {
                    if let animation, !reduced, !theme.reduceMotion {
                        TGStickerFrames(url: animation, size: 200, replay: replay, vanish: true) { frame in
                            if let frame { Image(uiImage: frame).resizable().scaledToFit() }
                        }
                        .frame(width: 128, height: 128).allowsHitTesting(false)
                    }
                }
        }
        .disabled(busy).buttonStyle(.plain)
        .accessibilityLabel(store.panelText("Replay effect"))
        .onDisappear { work?.cancel(); busy = false }
    }

    private func play() {
        guard !busy, let owner = store.account, !store.locked else { return }
        if animation != nil || replay > 0 || reduced || theme.reduceMotion { replay += 1; TGHaptics.tap(); return }
        let revision = store.revision
        busy = true
        work = Task {
            defer { busy = false }
            let api = store.client.bound(to: owner)
            do {
                let response = try await api.telegramPanel(account: .string(owner), page: "effects",
                    peer: .number(Double(peer)), topicId: message.topicID.map { .number(Double($0)) },
                    args: ["message_id": .number(Double(message.id))])
                guard !Task.isCancelled, store.revision == revision, store.account == owner, !store.locked else { return }
                if let id = response["animation_id"]?.string, !id.isEmpty {
                    animation = store.animationURL(id: id, client: api)
                }
                emoji = response["emoji"]?.string ?? ""
                replay += 1
                TGHaptics.tap()
            } catch {
                if !Task.isCancelled, store.revision == revision { store.toast = store.failureText(error) }
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGInlineBotLabel: View {
    let store: TGStore
    let chat: TGChat
    let bot: String

    var body: some View {
        let handle = TGCloudInput.username(bot)
        let line = Text(verbatim: "via @" + (handle ?? bot))
        if let handle, chat.kind != "secret", store.conversation.peer == chat.id {
            Button { store.conversation.insertBot(handle) } label: { line }.buttonStyle(.plain)
        } else { line }
    }
}
