import UIKit
import Network
import DeviceDiscoveryUI

private struct SharedContactCard: Decodable {
    let title: String
    let rows: [String]
}

private struct SharedChat: Decodable {
    var contact_card: SharedContactCard? = nil
    let id: Int64
    let topic_id: Int64?
    var news_id: Int64? = nil
    var key: String {
        if let news_id { return "news/\(id)/\(news_id)" }
        return "\(id)/\(topic_id.map(String.init) ?? "")"
    }
    let title: String
    let messages: [String]
    var appearance: TelevisionLook?
    var export_token: UUID? = nil
}

private struct PhoneActionPacket: Decodable {
    var notice: UUID?
    var chat_token: UUID?
    var export_reply: UUID?
    var accepted: Bool?
    var reply_result: UUID?
    var status: String?
}

private enum PhonePacket: Decodable {
    case action(PhoneActionPacket)
    case snapshot(SharedChat)

    private enum Keys: String, CodingKey { case notice, export_reply, reply_result }

    init(from decoder: Decoder) throws {
        let keys = try decoder.container(keyedBy: Keys.self)
        if keys.contains(.notice) || keys.contains(.export_reply) || keys.contains(.reply_result) {
            self = .action(try PhoneActionPacket(from: decoder))
        } else {
            self = .snapshot(try SharedChat(from: decoder))
        }
    }
}

private enum PhoneAction {
    case export, reply
}

private struct PendingPhoneAction {
    let request: UUID
    let chat: UUID
    let grant: UUID
    let kind: PhoneAction
}

private struct TelevisionLook: Codable, Equatable {
    var name = "TeleGraph", bg = "#08100c", text = "#8cf5a6", strong = "#bdffcd"
    var font = "", scale = 1.0
    var logo: Data?

    /// 3.2: the phone's typeface with Apple's system designs (SF Pro, SF Pro
    /// Rounded, SF Mono, New York), sized from the text style and scale.
    func uiFont(_ style: UIFont.TextStyle, bold: Bool = false) -> UIFont {
        let base = UIFont.preferredFont(forTextStyle: style)
        let size = base.pointSize * CGFloat(min(1.6, max(0.8, scale)))
        if font == "sf_compact" {
            for family in ["SF Compact", "SF Compact Text"] {
                let names = UIFont.fontNames(forFamilyName: family)
                let name = names.first { $0.localizedCaseInsensitiveContains(bold ? "bold" : "regular") } ?? names.first
                if let name, let installed = UIFont(name: name, size: size) { return installed }
            }
        }
        var weight: UIFont.Weight = bold ? .bold : .regular
        var design: UIFontDescriptor.SystemDesign = .default
        var traits: UIFontDescriptor.SymbolicTraits = []
        switch font {
        case "courier", "mono", "sf_mono", "typewriter": design = .monospaced
        case "rounded", "sf_rounded", "casual": design = .rounded
        case "serif", "classic", "book", "new_york", "noto_serif": design = .serif
        case "handwriting": design = .serif; traits.insert(.traitItalic)
        case "light": weight = bold ? .semibold : .light
        case "medium": weight = bold ? .heavy : .medium
        case "condensed": traits.insert(.traitCondensed)
        default: break  // "", sans, system, sf, sf_compact, humanist, smallcaps: SF Pro.
        }
        var descriptor = UIFont.systemFont(ofSize: size, weight: weight).fontDescriptor
        descriptor = descriptor.withDesign(design) ?? descriptor
        if !traits.isEmpty { descriptor = descriptor.withSymbolicTraits(descriptor.symbolicTraits.union(traits)) ?? descriptor }
        return UIFont(descriptor: descriptor, size: size)
    }

    static func color(_ hex: String) -> UIColor {
        guard hex.count == 7, hex.first == "#", let rgb = UInt32(hex.dropFirst(), radix: 16) else { return .label }
        return UIColor(red: CGFloat(rgb >> 16) / 255, green: CGFloat((rgb >> 8) & 255) / 255,
                       blue: CGFloat(rgb & 255) / 255, alpha: 1)
    }
}

final class Television: UITableViewController {
    private var look = UserDefaults.standard.data(forKey: "tvLook").flatMap {
        try? JSONDecoder().decode(TelevisionLook.self, from: $0)
    } ?? TelevisionLook()
    private var savedAppearanceThisRun = false
    private var connection: NWConnection?
    private var pickerTask: Task<Void, Never>?
    private var selectionGeneration = UUID()
    private var chats: [SharedChat] = []
    private var pendingAction: PendingPhoneAction?
    private var actionTimeout: Task<Void, Never>?
    private var notices: [UUID: UUID] = [:]
    private var feedback: [UUID: String] = [:]
    private var showingNews = false
    private var displayed: [SharedChat] { chats.filter { ($0.news_id != nil) == showingNews } }
    private var selected: String?
    private var chat: SharedChat? {
        guard let selected else { return nil }
        return chats.first { $0.key == selected }
    }
    private var status = "Conectar con el iPhone"

    override func viewDidLoad() {
        super.viewDidLoad()
        applyAppearance()
        tableView.register(UITableViewCell.self, forCellReuseIdentifier: "row")
        NotificationCenter.default.addObserver(self, selector: #selector(clearSession),
                                               name: UIApplication.willResignActiveNotification, object: nil)
    }

    private func applyAppearance() {
        title = chat?.title ?? (showingNews ? "Noticias" : look.name)
        tableView.backgroundColor = TelevisionLook.color(look.bg)
        navigationController?.view.tintColor = TelevisionLook.color(look.strong)
        let bar = UINavigationBarAppearance()
        bar.configureWithOpaqueBackground()
        bar.backgroundColor = TelevisionLook.color(look.bg)
        bar.titleTextAttributes = [.foregroundColor: TelevisionLook.color(look.strong), .font: look.uiFont(.headline, bold: true)]
        bar.largeTitleTextAttributes = [.foregroundColor: TelevisionLook.color(look.strong), .font: look.uiFont(.title1, bold: true)]
        navigationItem.standardAppearance = bar
        navigationItem.scrollEdgeAppearance = bar
        if let data = look.logo, data.count <= 32768, let logo = UIImage(data: data) {
            let image = UIImageView(image: logo)
            image.contentMode = .scaleAspectFit
            image.translatesAutoresizingMaskIntoConstraints = false
            NSLayoutConstraint.activate([image.widthAnchor.constraint(equalToConstant: 64),
                                         image.heightAnchor.constraint(equalToConstant: 64)])
            navigationItem.leftBarButtonItem = UIBarButtonItem(customView: image)
        } else {
            navigationItem.leftBarButtonItem = nil
        }
    }

    @objc private func clearSession() {
        close("Conectar con el iPhone")
    }

    private func close(_ label: String) {
        selectionGeneration = UUID()
        pickerTask?.cancel()
        pickerTask = nil
        let previous = connection
        connection = nil
        previous?.cancel()
        actionTimeout?.cancel()
        actionTimeout = nil
        pendingAction = nil
        notices.removeAll()
        feedback.removeAll()
        if presentedViewController is UIAlertController || presentedViewController is DDDevicePickerViewController {
            dismiss(animated: false)
        }
        chats.removeAll()
        showingNews = false
        selected = nil
        applyAppearance()
        status = label
        tableView.reloadData()
    }

    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        if let chat {
            let rows = (chat.contact_card == nil ? 1 : 2) + chat.messages.count
            guard chat.news_id == nil, let token = chat.export_token else { return rows }
            return rows + 1 + (notices[token] == nil ? 0 : 1)
        }
        return showingNews ? 1 + max(1, displayed.count) : 2 + displayed.count
    }

    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(withIdentifier: "row", for: indexPath)
        var text = cell.defaultContentConfiguration()
        if let chat {
            if indexPath.row == 0 {
                text.text = showingNews ? "Volver a Noticias" : "Volver a los chats"
            } else if let card = chat.contact_card, indexPath.row == 1 {
                text.text = card.title
            } else if indexPath.row < (chat.contact_card == nil ? 1 : 2) + chat.messages.count {
                text.text = chat.messages[indexPath.row - (chat.contact_card == nil ? 1 : 2)]
            } else if indexPath.row == (chat.contact_card == nil ? 1 : 2) + chat.messages.count {
                text.text = "Exportar chat completo en el iPhone"
            } else {
                text.text = "Nuevo mensaje · Responder"
            }
            if indexPath.row == 0, let token = chat.export_token { text.secondaryText = feedback[token] }
        } else {
            if showingNews {
                text.text = indexPath.row == 0 ? "Volver" : (displayed.isEmpty
                    ? "Desde Noticias en el iPhone, elige una publicación y pulsa Mostrar en Apple TV."
                    : displayed[indexPath.row - 1].title)
            } else {
                switch indexPath.row {
                case 0: text.text = status
                case 1: text.text = "Noticias"
                default:
                    let item = displayed[indexPath.row - 2]
                    text.text = item.title
                    if let token = item.export_token {
                        text.secondaryText = feedback[token] ?? (notices[token] == nil ? nil : "Nuevo mensaje")
                    }
                }
            }
        }
        text.textProperties.numberOfLines = 3
        text.textProperties.color = TelevisionLook.color(look.text)
        text.textProperties.font = look.uiFont(.body, bold: chat == nil && indexPath.row > 0)
        cell.contentConfiguration = text
        return cell
    }

    override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        if indexPath.row > 0, let chat {
            let first = chat.contact_card == nil ? 1 : 2
            if indexPath.row >= first + chat.messages.count {
                guard chat.news_id == nil, let token = chat.export_token else { return }
                if indexPath.row == first + chat.messages.count {
                    requestAction(.export, chat: token, grant: token)
                } else if let notice = notices[token] {
                    compose(chat: chat, notice: notice)
                }
                return
            }
            let message: String
            if let card = chat.contact_card, indexPath.row == 1 {
                message = card.rows.joined(separator: "\n")
            } else {
                message = chat.messages[indexPath.row - first]
            }
            let reader = UIAlertController(title: chat.title, message: message, preferredStyle: .alert)
            reader.addAction(UIAlertAction(title: "Volver", style: .default))
            present(reader, animated: true)
            return
        }
        if chat != nil {
            selected = nil
            applyAppearance()
            tableView.reloadData()
            return
        }
        if (showingNews && indexPath.row == 0) || (!showingNews && indexPath.row == 1) {
            showingNews.toggle()
            applyAppearance()
            tableView.reloadData()
            return
        }
        if indexPath.row > 0 {
            let index = indexPath.row - (showingNews ? 1 : 2)
            guard displayed.indices.contains(index) else { return }
            let choice = displayed[index]
            selected = choice.key
            title = choice.title
            tableView.reloadData()
            return
        }
        if connection != nil { clearSession(); return }
        choosePhone()
    }

    private func compose(chat: SharedChat, notice: UUID) {
        guard let token = chat.export_token, notices[token] == notice, connection != nil else { return }
        let editor = UIAlertController(title: "Responder en " + chat.title,
                                      message: "La respuesta se enviará al mensaje que originó el aviso.",
                                      preferredStyle: .alert)
        editor.addTextField { field in field.placeholder = "Tu respuesta" }
        editor.addAction(UIAlertAction(title: "Cancelar", style: .cancel))
        editor.addAction(UIAlertAction(title: "Enviar respuesta", style: .default) { [weak self, weak editor] _ in
            guard let self, self.notices[token] == notice,
                  let text = editor?.textFields?.first?.text, !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                  text.utf16.count <= 4096 else {
                self?.showFeedback("Escribe de 1 a 4096 caracteres y comprueba que el aviso siga vigente.", chat: token)
                return
            }
            self.requestAction(.reply, chat: token, grant: notice, text: text)
        })
        present(editor, animated: true)
    }

    private func showFeedback(_ message: String, chat token: UUID) {
        guard let item = chats.first(where: { $0.export_token == token }) else { return }
        feedback[token] = message
        tableView.reloadData()
        UIAccessibility.post(notification: .announcement, argument: message)
        if viewIfLoaded?.window != nil, presentedViewController == nil {
            let alert = UIAlertController(title: item.title, message: message, preferredStyle: .alert)
            alert.addAction(UIAlertAction(title: "De acuerdo", style: .default))
            present(alert, animated: true)
        }
    }

    private static func actionFrame(grant: UUID, request: UUID, text: String) -> Data {
        var g = grant.uuid, r = request.uuid
        var body = withUnsafeBytes(of: &g) { Data($0) }
        withUnsafeBytes(of: &r) { body.append(contentsOf: $0) }
        body.append(contentsOf: text.utf8)
        var size = UInt32(body.count).bigEndian
        var packet = withUnsafeBytes(of: &size) { Data($0) }
        packet.append(body)
        return packet
    }

    private func requestAction(_ kind: PhoneAction, chat token: UUID, grant: UUID, text: String = "") {
        guard let link = connection, link.state == .ready else {
            showFeedback("Vuelve a conectar el iPhone desbloqueado.", chat: token)
            return
        }
        guard pendingAction == nil else {
            showFeedback("Espera la respuesta del iPhone.", chat: token)
            return
        }
        let request = UUID()
        pendingAction = PendingPhoneAction(request: request, chat: token, grant: grant, kind: kind)
        let frame = Self.actionFrame(grant: grant, request: request, text: text)
        actionTimeout = Task { @MainActor [weak self] in
            do { try await Task.sleep(nanoseconds: 30_000_000_000) } catch { return }
            self?.finishAction(request, message: "El iPhone no ha confirmado la solicitud. Comprueba TeleGraph en el teléfono.")
        }
        link.send(content: frame, completion: .contentProcessed { [weak self] error in
            guard error != nil else { return }
            Task { @MainActor in self?.finishAction(request, message: "Error de conexión. Comprueba el iPhone.") }
        })
    }

    private func finishAction(_ request: UUID, message: String) {
        guard let action = pendingAction, action.request == request else { return }
        actionTimeout?.cancel()
        actionTimeout = nil
        pendingAction = nil
        showFeedback(message, chat: action.chat)
    }

    private func receiveAction(_ packet: PhoneActionPacket) -> Bool {
        if let notice = packet.notice, let token = packet.chat_token {
            guard let item = chats.first(where: { $0.news_id == nil && $0.export_token == token }),
                  notices[token] != notice else { return true }
            notices[token] = notice
            feedback[token] = nil
            tableView.reloadData()
            UIAccessibility.post(notification: .announcement, argument: "Nuevo mensaje en " + item.title)
            if viewIfLoaded?.window != nil, presentedViewController == nil {
                let alert = UIAlertController(title: item.title, message: "Nuevo mensaje", preferredStyle: .alert)
                alert.addAction(UIAlertAction(title: "Después", style: .cancel))
                alert.addAction(UIAlertAction(title: "Responder", style: .default) { [weak self] _ in
                    self?.compose(chat: item, notice: notice)
                })
                present(alert, animated: true)
            }
            return true
        }
        if let request = packet.export_reply, let accepted = packet.accepted {
            if pendingAction?.kind == .export {
                finishAction(request, message: accepted ? "Confirma la exportación en el iPhone."
                             : "La exportación no está disponible. Abre TeleGraph en el iPhone desbloqueado.")
            }
            return true
        }
        if let request = packet.reply_result, let status = packet.status {
            if let action = pendingAction, action.kind == .reply, action.request == request {
                if status == "sent", notices[action.chat] == action.grant { notices.removeValue(forKey: action.chat) }
                finishAction(request, message: status == "sent" ? "Respuesta enviada." :
                            (status == "offline" ? "Envío sin confirmar. Comprueba el chat en el iPhone."
                                                : "No se pudo responder a este aviso. Comprueba el iPhone."))
            }
            return true
        }
        return false
    }

    private func choosePhone() {
        guard pickerTask == nil, UIApplication.shared.applicationState == .active else { return }
        let descriptor = NWBrowser.Descriptor.applicationService(name: "telegraph-companion")
        let parameters = NWParameters.applicationService
        guard DDDevicePickerViewController.isSupported(descriptor, using: parameters),
              let picker = DDDevicePickerViewController(browseDescriptor: descriptor, parameters: parameters) else {
            close("Selector de dispositivos no disponible. Volver a intentar")
            return
        }
        let generation = selectionGeneration
        present(picker, animated: true)
        pickerTask = Task { @MainActor [weak self] in
            do {
                let endpoint = try await picker.endpoint
                guard let self, !Task.isCancelled, self.selectionGeneration == generation,
                      UIApplication.shared.applicationState == .active else { return }
                self.pickerTask = nil
                picker.dismiss(animated: true)
                let link = NWConnection(to: endpoint, using: parameters)
                self.connection = link
                self.status = "Esperando al iPhone · Desconectar"
                self.tableView.reloadData()
                self.observe(link)
                link.start(queue: .main)
            } catch {
                guard let self, !Task.isCancelled, self.selectionGeneration == generation else { return }
                picker.dismiss(animated: true)
                self.clearSession()
            }
        }
    }

    private func observe(_ link: NWConnection) {
        link.stateUpdateHandler = { [weak self, weak link] state in
            // The connection delivers its state callbacks on the main queue.
            MainActor.assumeIsolated {
                guard let self, let link, self.connection === link else { return }
                switch state {
                case .ready:
                    self.status = "iPhone conectado · Comparte un chat desde el teléfono · Desconectar"
                    self.tableView.reloadData()
                    self.readHeader(link)
                case .waiting:
                    self.status = "Abre \(self.look.name) en el iPhone desbloqueado · Cancelar"
                    self.tableView.reloadData()
                case .failed, .cancelled:
                    self.clearSession()
                default: break
                }
            }
        }
    }

    private func receiveSharedChat(_ packet: SharedChat) {
        var chat = packet
        chat.appearance = nil

        if let index = chats.firstIndex(where: { $0.key == chat.key }) {
            chats[index] = chat
        } else {
            // Each packet is already limited to 256 KiB. Keep at most
            // 24 conversations in memory, preserving the open one.
            if chats.count >= 24,
               let oldest = chats.firstIndex(where: { $0.key != selected }) {
                chats.remove(at: oldest)
            }
            chats.append(chat)
        }
        if !notices.isEmpty || !feedback.isEmpty {
            let tokens = Set(chats.compactMap(\.export_token))
            notices = notices.filter { tokens.contains($0.key) }
            feedback = feedback.filter { tokens.contains($0.key) }
        }
        if let appearance = packet.appearance, appearance.name.count <= 60,
           appearance.logo.map({ $0.count <= 32768 }) ?? true {
            let needsSave = !savedAppearanceThisRun || appearance != look
            look = appearance
            if needsSave {
                savedAppearanceThisRun = false
                if let data = try? JSONEncoder().encode(appearance) {
                    UserDefaults.standard.set(data, forKey: "tvLook")
                    savedAppearanceThisRun = true
                }
            }
            applyAppearance()
        }
        status = "Desconectar el iPhone"
        tableView.reloadData()
    }

    private func readHeader(_ link: NWConnection) {
        link.receive(minimumIncompleteLength: 4, maximumLength: 4) { [weak self] data, _, _, _ in
            guard let self, self.connection === link else { return }
            guard let data, data.count == 4 else { self.clearSession(); return }
            let bytes = data.reduce(0) { ($0 << 8) | Int($1) }
            guard (1...262144).contains(bytes) else { self.clearSession(); return }
            link.receive(minimumIncompleteLength: bytes, maximumLength: bytes) { [weak self] body, _, ended, error in
                guard let self, self.connection === link else { return }
                guard error == nil, !ended, let body, body.count == bytes else { self.clearSession(); return }
                guard let packet = try? JSONDecoder().decode(PhonePacket.self, from: body) else { self.clearSession(); return }
                switch packet {
                case let .action(action):
                    guard self.receiveAction(action) else { self.clearSession(); return }
                case let .snapshot(chat):
                    guard chat.messages.count <= 50,
                          chat.news_id.map({ $0 > 0 && $0 <= Int64(Int32.max) && chat.topic_id == nil && chat.messages.count == 1 }) ?? true
                    else { self.clearSession(); return }
                    self.receiveSharedChat(chat)
                }
                self.readHeader(link)
            }
        }
    }
}

final class TVScene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }
        window = UIWindow(windowScene: windowScene)
        window?.rootViewController = UINavigationController(rootViewController: Television(style: .plain))
        window?.makeKeyAndVisible()
    }
}

@main final class TVApp: UIResponder, UIApplicationDelegate {}
