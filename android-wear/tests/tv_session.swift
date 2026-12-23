// Append to Television.swift in a disposable simulator harness (without TVApp).
// Same-file extension exercises the actual controller's private lifecycle code.
extension Television {
    @MainActor private static func verifySharedAppearance() throws {
        let controller = Television(style: .plain)
        controller.loadViewIfNeeded()
        let base = UIFont.systemFont(ofSize: 36)
        let single = controller.emojiFont("👩‍🎤", base: base)
        let four = controller.emojiFont("😭😉😅😇", base: base)
        precondition((single?.pointSize ?? 0) > (four?.pointSize ?? 0) && (four?.pointSize ?? 0) > base.pointSize)
        precondition(controller.emojiFont("texto 😭", base: base) == nil)
        var first = TelevisionLook()
        first.name = "Apariencia de prueba"
        first.logo = UIGraphicsImageRenderer(size: CGSize(width: 2, height: 2)).pngData { context in
            UIColor.blue.setFill()
            context.fill(CGRect(x: 0, y: 0, width: 2, height: 2))
        }
        var second = first
        second.name = "Segundo estilo"
        second.logo = nil
        second.large_emoji = false

        func share(_ appearance: TelevisionLook, _ title: String) {
            controller.receiveSharedChat(SharedChat(id: 91, topic_id: nil, news_id: 7, title: title,
                                                    messages: ["Artículo de prueba"], appearance: appearance))
        }
        func persisted() throws -> TelevisionLook {
            guard let data = UserDefaults.standard.data(forKey: "tvLook") else {
                throw CocoaError(.fileNoSuchFile)
            }
            return try JSONDecoder().decode(TelevisionLook.self, from: data)
        }

        share(first, "Primer título")
        let firstOnDisk = try persisted()
        precondition(firstOnDisk == first && controller.navigationItem.leftBarButtonItem != nil)
        precondition(controller.chats.count == 1 && controller.chats[0].appearance == nil)
        controller.tableView(controller.tableView, didSelectRowAt: IndexPath(row: 1, section: 0))
        controller.tableView(controller.tableView, didSelectRowAt: IndexPath(row: 1, section: 0))
        share(first, "Título actualizado")
        precondition(controller.title == "Título actualizado" && controller.chat?.messages == ["Artículo de prueba"])
        let logoView = controller.navigationItem.leftBarButtonItem?.customView
        var renamed = first
        renamed.name = String(repeating: "A", count: 64)
        renamed.bg = "#ffffff"
        renamed.strong = "#ffffff"
        renamed.reduce_animations = true
        share(renamed, "Prueba de accesibilidad")
        precondition(controller.navigationItem.leftBarButtonItem?.customView === logoView)
        precondition(logoView?.accessibilityLabel == renamed.name && !controller.look.animates)
        precondition(controller.look.readable(renamed.strong) == "#000000")
        precondition(first.readable(first.text) == first.text)
        share(second, "Sin logotipo")
        let secondOnDisk = try persisted()
        precondition(secondOnDisk == second && controller.navigationItem.leftBarButtonItem == nil)
        precondition(controller.emojiFont("👩‍🎤", base: base) == nil)
        share(first, "Estilo restaurado")
        let restored = try persisted()
        precondition(restored == first && controller.navigationItem.leftBarButtonItem != nil)
        precondition(controller.emojiFont("👩‍🎤", base: base)?.pointSize == single?.pointSize)
        precondition(controller.chat?.key == "news/91/7" && controller.title == "Estilo restaurado")
        let reloaded = Television(style: .plain)
        reloaded.loadViewIfNeeded()
        precondition(reloaded.look == first && reloaded.title == first.name && reloaded.navigationItem.leftBarButtonItem != nil)
        precondition(reloaded.chats.isEmpty && reloaded.chat == nil)
    }

    @MainActor private static func wait(_ condition: () -> Bool, line: Int = #line) async throws {
        // A newly booted simulator can spend several seconds starting its loopback service.
        for _ in 0..<500 {
            if condition() { return }
            try await Task.sleep(nanoseconds: 20_000_000)
        }
        throw NSError(domain: "TVSessionQA", code: line,
                      userInfo: [NSLocalizedDescriptionKey: "Timed out waiting for condition at line \(line)"])
    }

    // 5.1: the real focus engine in a window: where the focus lands, that updates keep it, and going back.
    @MainActor private static func verifyFocus(in window: UIWindow) async throws {
        let controller = Television(style: .plain)
        window.rootViewController = UINavigationController(rootViewController: controller)
        controller.loadViewIfNeeded()
        func focused() -> TelevisionRow? {
            controller.tableView.visibleCells.first(where: \.isFocused)
                .flatMap { controller.tableView.indexPath(for: $0) }
                .flatMap { controller.source.itemIdentifier(for: $0) }
        }
        for id in 1...3 {
            controller.receiveSharedChat(SharedChat(id: Int64(id), topic_id: nil, title: "QA \(id)",
                                                    messages: ["uno", "dos", "uno"], appearance: nil))
        }
        try await wait { focused() != nil }
        guard let chatRow = controller.source.indexPath(for: .shared("2/")) else { throw CocoaError(.coderValueNotFound) }
        controller.tableView(controller.tableView, didSelectRowAt: chatRow)
        // The chat opens at its latest message; repeated texts are distinct rows.
        try await wait { focused() == .message("uno", 1) }
        let cell = controller.tableView.visibleCells.first(where: \.isFocused)
        controller.receiveSharedChat(SharedChat(id: 2, topic_id: nil, title: "QA 2 bis",
                                                messages: ["uno", "dos", "uno", "tres"], appearance: nil))
        try await Task.sleep(nanoseconds: 400_000_000)
        precondition(focused() == .message("uno", 1) && controller.tableView.visibleCells.first(where: \.isFocused) === cell,
                     "An update from the iPhone keeps the focused message")
        precondition(controller.title == "QA 2 bis", "The open chat's title follows the iPhone")
        // A remote jump crosses a full page, including duplicate text, and skips phone actions.
        controller.receiveSharedChat(SharedChat(id: 2, topic_id: nil, title: "QA 2",
                                                messages: Array(repeating: "uno", count: 50), pending_polls: [-1, 3, 45, 99],
                                                appearance: nil, export_token: UUID()))
        precondition(controller.nextSharedPoll(after: .message("uno", 3), in: "2/") == .message("uno", 45))
        precondition(controller.nextSharedPoll(after: .message("uno", 45), in: "2/") == .message("uno", 3))
        precondition(controller.nextSharedPoll(after: .message("uno", 0), in: "1/") == nil)
        controller.jumpToMessage(last: true, in: "2/")
        try await wait { focused() == .message("uno", 49) }
        controller.jumpToMessage(last: false, in: "2/")
        try await wait { focused() == .message("uno", 0) }
        controller.jumpToMessage(last: true, in: "1/")
        precondition(focused() == .message("uno", 0), "A stale action cannot navigate a different chat")
        controller.goBack()
        try await wait { focused() == .shared("2/") }
        controller.remove("2/")
        precondition(!controller.chats.contains { $0.key == "2/" } && controller.source.indexPath(for: .shared("2/")) == nil)
        // A picker that went away without answering no longer blocks connecting again.
        controller.pickerTask = Task<Void, Never> { }
        controller.choosePhone()
        precondition(controller.pickerTask == nil || controller.presentedViewController != nil, "Stale picker blocked connecting")
        controller.clearSession()
        window.rootViewController = UIViewController()
    }

    // A real loopback Network.framework stream, no Apple ID, BLE or external peer.
    @MainActor private static func verifyCompanionActions() async throws {
        let tcp = NWParameters.tcp
        tcp.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: .any)
        let listener = try NWListener(using: tcp)
        var remote: NWConnection?
        listener.newConnectionHandler = { link in
            MainActor.assumeIsolated { remote = link; link.start(queue: .main) }
        }
        listener.start(queue: .main)
        defer { remote?.cancel(); listener.cancel() }
        // With a required local endpoint, .any can appear briefly as port zero.
        try await wait { (listener.port?.rawValue ?? 0) > 0 }
        let controller = Television(style: .plain)
        controller.loadViewIfNeeded()
        let link = NWConnection(host: "127.0.0.1", port: listener.port!, using: .tcp)
        controller.connection = link
        controller.observe(link)
        link.start(queue: .main)
        defer { controller.clearSession() }
        try await wait { link.state == .ready && remote?.state == .ready }
        let phone = remote!

        func phonePacket(_ value: [String: Any]) async throws {
            let body = try JSONSerialization.data(withJSONObject: value)
            var size = UInt32(body.count).bigEndian
            var frame = withUnsafeBytes(of: &size) { Data($0) }
            frame.append(body)
            try await withCheckedThrowingContinuation { (reply: CheckedContinuation<Void, Error>) in
                phone.send(content: frame, completion: .contentProcessed { error in
                    if let error { reply.resume(throwing: error) } else { reply.resume() }
                })
            }
        }
        func read(_ count: Int) async throws -> Data {
            try await withCheckedThrowingContinuation { reply in
                phone.receive(minimumIncompleteLength: count, maximumLength: count) { data, _, _, error in
                    if let data, data.count == count { reply.resume(returning: data) }
                    else { reply.resume(throwing: error as Error? ?? CocoaError(.coderReadCorrupt)) }
                }
            }
        }
        func verifyCommand(_ grant: UUID, _ text: String) async throws -> UUID {
            let header = try await read(4)
            let count = header.reduce(0) { ($0 << 8) | Int($1) }
            precondition(count == 32 + text.utf8.count)
            let body = try await read(count)
            let guid = NSUUID(uuidBytes: Array(body.prefix(16))) as UUID
            precondition(guid == grant && String(data: Data(body.dropFirst(32)), encoding: .utf8) == text)
            return NSUUID(uuidBytes: Array(body.dropFirst(16).prefix(16))) as UUID
        }
        let token = UUID(), notice = UUID()
        try await phonePacket(["id": 88, "title": "Synthetic", "messages": ["Example"], "export_token": token.uuidString])
        try await wait { controller.chats.count == 1 }
        controller.tableView(controller.tableView, didSelectRowAt: IndexPath(row: 2, section: 0))
        precondition(controller.source.snapshot().numberOfItems == 3)
        controller.tableView(controller.tableView, didSelectRowAt: IndexPath(row: 2, section: 0))
        let export = try await verifyCommand(token, "")
        try await phonePacket(["export_reply": UUID().uuidString, "accepted": true])
        try await phonePacket(["export_reply": export.uuidString, "accepted": true])
        try await wait { controller.pendingAction == nil }
        precondition(controller.feedback[token] == "Confirma la exportación en el iPhone.")
        try await phonePacket(["notice": notice.uuidString, "chat_token": token.uuidString])
        try await wait { controller.notices[token] == notice }
        precondition(controller.source.snapshot().numberOfItems == 4)
        let text = "Prueba de respuesta 🛰️"
        controller.requestAction(.reply, chat: token, grant: notice, text: text)
        let reply = try await verifyCommand(notice, text)
        try await phonePacket(["reply_result": reply.uuidString, "status": "sent"])
        try await wait { controller.pendingAction == nil }
        precondition(controller.notices.isEmpty && controller.feedback[token] == "Respuesta enviada.")
        try await phonePacket(["notice": UUID().uuidString, "chat_token": UUID().uuidString])
        try await phonePacket(["id": 91, "news_id": 7, "title": "Artículo", "messages": ["Synthetic"]])
        try await wait { controller.chats.count == 2 }
        precondition(controller.notices.isEmpty)
        // A superseded grant cannot block a different action, even with late acks.
        controller.requestAction(.export, chat: token, grant: token)
        let stale = try await verifyCommand(token, "")
        let oldTimer = controller.actionTimeout
        let fresh = UUID()
        try await phonePacket(["id": 88, "title": "New", "messages": ["New"], "export_token": fresh.uuidString])
        try await wait { controller.chat?.export_token == fresh }
        precondition(controller.pendingAction == nil && controller.actionTimeout == nil && oldTimer?.isCancelled == true)
        precondition(controller.displayed.first?.id == 88 && controller.feedback[token] == nil)
        try await phonePacket(["export_reply": stale.uuidString, "accepted": true])
        let first = UUID(), last = UUID()
        for id in [first, last] {
            try await phonePacket(["notice": id.uuidString, "chat_token": fresh.uuidString])
            try await wait { controller.notices[fresh] == id }
        }
        controller.expireNotice(first, chat: fresh)
        precondition(controller.notices[fresh] == last && controller.noticeTimers.count == 1)
        controller.expireNotice(last, chat: fresh)
        precondition(controller.notices.isEmpty && controller.noticeTimers.isEmpty && controller.feedback.isEmpty)
        try await phonePacket(["id": 89, "title": "Other", "messages": [], "revoked_token": fresh.uuidString])
        try await wait { controller.chat?.export_token == nil }
        precondition(controller.chat?.id == 88 && !controller.rows().contains(.export))

        // 5.1: the iPhone going away is reported, not a silent reset.
        phone.cancel()
        try await wait { controller.connection == nil }
        precondition(controller.status.hasPrefix("Se perdió la conexión") && controller.chats.isEmpty)
        controller.clearSession()
        precondition(controller.pendingAction == nil && controller.notices.isEmpty && controller.feedback.isEmpty)
    }

    @MainActor static func verifySessionLifecycle(in window: UIWindow) async throws {
        try await verifyFocus(in: window)
        try await verifyCompanionActions()
        try verifySharedAppearance()
        let controller = Television(style: .plain)
        controller.loadViewIfNeeded()
        controller.look.logo = UIGraphicsImageRenderer(size: CGSize(width: 2, height: 2)).pngData { ctx in
            UIColor.blue.setFill()
            ctx.fill(CGRect(x: 0, y: 0, width: 2, height: 2))
        }
        controller.applyAppearance()
        precondition(controller.navigationItem.leftBarButtonItem != nil, "Logo should exist")
        controller.look.logo = nil
        controller.applyAppearance()
        precondition(controller.navigationItem.leftBarButtonItem == nil, "Reset must remove old logo")

        for id in 0..<40 {
            if id == 1 { controller.selected = "0/" }
            controller.receiveSharedChat(SharedChat(id: Int64(id), topic_id: nil,
                                                    title: "QA", messages: ["Synthetic"], appearance: nil))
        }
        precondition(controller.chats.count == 24, "Chat count must stay bounded")
        precondition(controller.chat?.id == 0, "Eviction must preserve selected chat")
        controller.receiveSharedChat(SharedChat(id: 39, topic_id: nil,
                                                title: "Updated", messages: [], appearance: nil))
        precondition(controller.chats.count == 24 && controller.chats.last?.title == "Updated",
                     "Same chat must update in place")
        controller.receiveSharedChat(SharedChat(id: 39, topic_id: 10,
                                                title: "Topic", messages: [], appearance: nil))
        precondition(controller.chats.contains { $0.key == "39/10" }, "Topics retain distinct keys")
        controller.selected = nil
        let post = SharedChat(id: -1000000000007, topic_id: nil, news_id: 15,
                              title: "Test channel", messages: ["Synthetic article"], appearance: nil)
        controller.receiveSharedChat(post)
        precondition(!controller.displayed.contains { $0.key == post.key }, "News is listed separately")
        controller.tableView(controller.tableView, didSelectRowAt: IndexPath(row: 1, section: 0))
        precondition(controller.showingNews && controller.displayed.map(\.key) == [post.key])
        controller.tableView(controller.tableView, didSelectRowAt: IndexPath(row: 1, section: 0))
        precondition(controller.chat?.messages == ["Synthetic article"])
        controller.tableView(controller.tableView, didSelectRowAt: IndexPath(row: 0, section: 0))
        precondition(controller.chat == nil && controller.showingNews)
        let token = UUID(), notice = UUID()
        controller.receiveSharedChat(SharedChat(id: 99, topic_id: nil, title: "Test", messages: [],
                                                appearance: nil, export_token: token))
        precondition(controller.receiveAction(PhoneActionPacket(notice: notice, chat_token: token)))
        let timer = controller.noticeTimers[token]
        let generation = controller.selectionGeneration
        let pending = Task<Void, Never> { }
        controller.pickerTask = pending
        controller.clearSession()
        precondition(pending.isCancelled && controller.pickerTask == nil, "Clear cancels pending picker")
        precondition(controller.selectionGeneration != generation, "Old endpoint must be invalidated")
        precondition(controller.chats.isEmpty && controller.selected == nil, "Clear releases shared messages")
        precondition(controller.connection == nil, "Clear disconnects")
        precondition(timer?.isCancelled == true && controller.noticeTimers.isEmpty && controller.notices.isEmpty)
        precondition(controller.preferredRow == nil || controller.preferredRow == .connection)
        let result = ["passed": 34, "shared_history_jumps": true, "large_emoji_sizing": true, "large_emoji_preference": true,
                      "duplex_actions_on_loopback": true, "appearance_restored_on_new_controller": true,
                      "grant_rotation_and_expiry": true, "appearance_accessibility": true,
                      "platform": "tvOS Simulator", "real_device_pairing": false] as [String: Any]
        let file = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("tv-session-result.json")
        try JSONSerialization.data(withJSONObject: result, options: .prettyPrinted).write(to: file, options: .atomic)
        print("TeleGraph TV lifecycle: 34 checks passed")
    }
}

final class TVSessionQAScene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        window = UIWindow(windowScene: scene)
        window?.rootViewController = UIViewController()
        window?.makeKeyAndVisible()
        Task { @MainActor in
            guard let window = self.window else { fatalError("TV lifecycle: no window") }
            do {
                try await Television.verifySessionLifecycle(in: window)
            } catch {
                let file = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
                    .appendingPathComponent("tv-session-result.json")
                let detail = ["error": error.localizedDescription]
                try? JSONSerialization.data(withJSONObject: detail).write(to: file, options: .atomic)
            }
        }
    }
}

@main final class TVSessionQA: UIResponder, UIApplicationDelegate {}
