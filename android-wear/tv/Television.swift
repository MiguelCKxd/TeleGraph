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
    var pending_polls: [Int]? = nil
    var pending_mentions: [Int]? = nil
    var media_days: [String?]? = nil
    var appearance: TelevisionLook?
    var export_token: UUID? = nil
    var revoked_token: UUID? = nil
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
    var large_emoji: Bool?  // Older phones and saved themes enlarge emoji by default.
    var reduce_animations: Bool?
    var logo: Data?
    var accent_gradient: [String]?

    @MainActor func accentRule() -> UIImage? {
        guard let stops = accent_gradient, stops.count == 2,
              let gradient = CGGradient(colorsSpace: CGColorSpaceCreateDeviceRGB(),
                                        colors: stops.map { Self.color($0).cgColor } as CFArray,
                                        locations: nil) else { return nil }
        return UIGraphicsImageRenderer(size: CGSize(width: 1024, height: 3)).image { output in
            output.cgContext.drawLinearGradient(gradient, start: .zero, end: CGPoint(x: 1024, y: 0), options: [])
        }.resizableImage(withCapInsets: .zero, resizingMode: .stretch)
    }

    /// 3.2: the phone's typeface with Apple's system designs (SF Pro, SF Pro
    /// Rounded, SF Mono, New York), sized from the text style and scale.
    @MainActor func uiFont(_ style: UIFont.TextStyle, bold: Bool = false) -> UIFont {
        let base = UIFont.preferredFont(forTextStyle: style)
        let size = base.pointSize * CGFloat(min(1.6, max(0.8, scale)))
        if font == "sf_compact" {
            for family in ["SF Compact", "SF Compact Text"] {
                let names = UIFont.fontNames(forFamilyName: family)
                let name = names.first { $0.localizedCaseInsensitiveContains(bold ? "bold" : "regular") } ?? names.first
                if let name, let installed = UIFont(name: name, size: size) { return installed }
            }
        }
        // 5.1: with Bold Text on in the TV's accessibility settings, the theme's typeface gets heavier too.
        let heavier = UIAccessibility.isBoldTextEnabled
        var weight: UIFont.Weight = bold ? (heavier ? .heavy : .bold) : (heavier ? .semibold : .regular)
        var design: UIFontDescriptor.SystemDesign = .default
        var traits: UIFontDescriptor.SymbolicTraits = []
        switch font {
        case "courier", "mono", "sf_mono", "typewriter": design = .monospaced
        case "rounded", "sf_rounded", "casual": design = .rounded
        case "serif", "classic", "book", "new_york", "noto_serif": design = .serif
        case "handwriting": design = .serif; traits.insert(.traitItalic)
        case "light": weight = bold ? .semibold : (heavier ? .regular : .light)
        case "medium": weight = bold ? .heavy : (heavier ? .semibold : .medium)
        case "condensed": traits.insert(.traitCondensed)
        default: break  // "", sans, system, sf, sf_compact, humanist, smallcaps: SF Pro.
        }
        var descriptor = UIFont.systemFont(ofSize: size, weight: weight).fontDescriptor
        descriptor = descriptor.withDesign(design) ?? descriptor
        if !traits.isEmpty { descriptor = descriptor.withSymbolicTraits(descriptor.symbolicTraits.union(traits)) ?? descriptor }
        return UIFont(descriptor: descriptor, size: size)
    }

    /// WCAG relative luminance of a «#rrggbb» colour, or nil when it is not one.
    static func luminance(_ hex: String) -> CGFloat? {
        guard hex.count == 7, hex.first == "#", let rgb = UInt32(hex.dropFirst(), radix: 16) else { return nil }
        func linear(_ channel: UInt32) -> CGFloat {
            let value = CGFloat(channel & 255) / 255
            return value <= 0.03928 ? value / 12.92 : pow((value + 0.055) / 1.055, 2.4)
        }
        return 0.2126 * linear(rgb >> 16) + 0.7152 * linear(rgb >> 8) + 0.0722 * linear(rgb)
    }

    /// 5.1: the theme decides whether the system draws light or dark (alerts, keyboard, edge fades).
    var isLight: Bool { (Self.luminance(bg) ?? 0) > 0.4 }

    @MainActor var animates: Bool {
        reduce_animations != true && !UIAccessibility.isReduceMotionEnabled
    }

    // Keep the saved theme unchanged. On the TV, substitute only unreadable
    // foregrounds (large type), including an accent set to the background.
    func readable(_ hex: String) -> String {
        guard let background = Self.luminance(bg), let ink = Self.luminance(hex) else { return hex }
        if (max(background, ink) + 0.05) / (min(background, ink) + 0.05) >= 3 { return hex }
        return background > 0.179 ? "#000000" : "#ffffff"
    }

    static func color(_ hex: String) -> UIColor {
        guard hex.count == 7, hex.first == "#", let rgb = UInt32(hex.dropFirst(), radix: 16) else { return .label }
        return UIColor(red: CGFloat(rgb >> 16) / 255, green: CGFloat((rgb >> 8) & 255) / 255,
                       blue: CGFloat(rgb & 255) / 255, alpha: 1)
    }
}

/// 5.1: every row of the TV has a stable identity, so an update from the iPhone changes only what changed (the
/// list no longer rebuilds and flashes) and the focus stays on the row being read instead of jumping elsewhere.
private enum TelevisionRow: Hashable {
    case connection, news, back, emptyNews, contact, export, reply
    case shared(String)
    /// The text and how many identical messages come before it, so repeated texts stay distinct.
    case message(String, Int)
}

/// 5.1: a message, a contact card or an article opens full screen and scrolls with the remote, instead of an
/// alert that cut long texts.
private final class TelevisionReader: UIViewController {
    private let heading: String
    private let body: String
    private let look: TelevisionLook
    private let textView = UITextView()
    private let isContact: Bool

    func isValid(in chat: SharedChat) -> Bool {
        guard heading == chat.title else { return false }
        if isContact { return chat.contact_card?.rows.joined(separator: "\n") == body }
        return chat.messages.contains(body)
    }

    init(title: String, body: String, look: TelevisionLook, isContact: Bool) {
        self.isContact = isContact
        heading = title
        self.body = body
        self.look = look
        super.init(nibName: nil, bundle: nil)
        overrideUserInterfaceStyle = look.isLight ? .light : .dark
    }

    required init?(coder: NSCoder) { nil }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = TelevisionLook.color(look.bg)
        let titleLabel = UILabel()
        titleLabel.text = heading
        titleLabel.font = look.uiFont(.title2, bold: true)
        titleLabel.textColor = TelevisionLook.color(look.readable(look.strong))
        titleLabel.numberOfLines = 2
        titleLabel.accessibilityTraits.insert(.header)
        textView.text = body
        textView.font = look.uiFont(.body)
        textView.textColor = TelevisionLook.color(look.readable(look.text))
        textView.backgroundColor = .clear
        // Selectable makes the text focusable on tvOS, and indirect touches let the remote's surface scroll it.
        textView.isSelectable = true
        textView.isScrollEnabled = true
        textView.isUserInteractionEnabled = true
        textView.panGestureRecognizer.allowedTouchTypes = [NSNumber(value: UITouch.TouchType.indirect.rawValue)]
        textView.textContainerInset = UIEdgeInsets(top: 8, left: 0, bottom: 40, right: 0)
        textView.textContainer.lineFragmentPadding = 0
        for item in [titleLabel, textView] as [UIView] {
            item.translatesAutoresizingMaskIntoConstraints = false
            view.addSubview(item)
        }
        let guide = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            titleLabel.topAnchor.constraint(equalTo: guide.topAnchor, constant: 20),
            titleLabel.leadingAnchor.constraint(equalTo: guide.leadingAnchor, constant: 40),
            titleLabel.trailingAnchor.constraint(equalTo: guide.trailingAnchor, constant: -40),
            textView.topAnchor.constraint(equalTo: titleLabel.bottomAnchor, constant: 30),
            textView.leadingAnchor.constraint(equalTo: titleLabel.leadingAnchor),
            textView.trailingAnchor.constraint(equalTo: titleLabel.trailingAnchor),
            textView.bottomAnchor.constraint(equalTo: guide.bottomAnchor),
        ])
    }

    override var preferredFocusEnvironments: [UIFocusEnvironment] { [textView] }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        UIAccessibility.post(notification: .screenChanged, argument: textView)
    }

    // Menu (Back) closes the reader here, so it never reaches the list underneath and leaves the chat too.
    override func pressesBegan(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        if presses.contains(where: { $0.type == .menu }) { return }
        super.pressesBegan(presses, with: event)
    }

    override func pressesEnded(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        if presses.contains(where: { $0.type == .menu }) {
            if !isBeingDismissed { dismiss(animated: look.animates) }
            return
        }
        super.pressesEnded(presses, with: event)
    }

    override func pressesCancelled(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        if presses.contains(where: { $0.type == .menu }) { return }
        super.pressesCancelled(presses, with: event)
    }

    override func accessibilityPerformEscape() -> Bool {
        dismiss(animated: look.animates)
        return true
    }
}

final class Television: UITableViewController {
    private var look = UserDefaults.standard.data(forKey: "tvLook").flatMap {
        try? JSONDecoder().decode(TelevisionLook.self, from: $0)
    } ?? TelevisionLook()
    private var savedAppearanceThisRun = false
    private var connection: NWConnection?
    private var readingLink: ObjectIdentifier?
    private var connectTimeout: Task<Void, Never>?
    private var pickerTask: Task<Void, Never>?
    private var selectionGeneration = UUID()
    private var chats: [SharedChat] = []
    private var pendingAction: PendingPhoneAction?
    private var actionTimeout: Task<Void, Never>?
    private var notices: [UUID: UUID] = [:]
    private var noticeTimers: [UUID: Task<Void, Never>] = [:]
    private var menuGeneration = UUID()
    private weak var noticeAlert: UIAlertController?
    private var alertNotice: UUID?
    private var feedback: [UUID: String] = [:]
    private var showingNews = false
    /// 5.1: the latest chat or post shared comes first, where it is seen without scrolling.
    private var displayed: [SharedChat] { chats.filter { ($0.news_id != nil) == showingNews }.reversed() }
    private var selected: String?
    private var chat: SharedChat? {
        guard let selected else { return nil }
        return chats.first { $0.key == selected }
    }
    private var status = "Conectar con el iPhone"
    private var shownLogo: Data?
    /// The row the focus should land on after a change of level; kept until the focus really gets there.
    private var preferredRow: TelevisionRow?

    private lazy var source = UITableViewDiffableDataSource<Int, TelevisionRow>(tableView: tableView) {
        [weak self] table, indexPath, row in
        let cell = table.dequeueReusableCell(withIdentifier: "row", for: indexPath)
        self?.configure(cell, row)
        return cell
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        tableView.register(UITableViewCell.self, forCellReuseIdentifier: "row")
        tableView.remembersLastFocusedIndexPath = false
        // 5.1: rows grow with their text (the fixed height cut every message to one line).
        tableView.rowHeight = UITableView.automaticDimension
        tableView.estimatedRowHeight = 96
        tableView.dataSource = source
        applyAppearance()
        refresh(reset: true)
        // 5.1: only on really leaving. Resigning active also happens for the TV's own overlays (Control Center,
        // a notice, Siri), and the session the iPhone had shared was lost each time.
        NotificationCenter.default.addObserver(self, selector: #selector(clearSession),
                                               name: UIApplication.didEnterBackgroundNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(boldTextChanged),
                                               name: UIAccessibility.boldTextStatusDidChangeNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(boldTextChanged),
                                               name: UIAccessibility.darkerSystemColorsStatusDidChangeNotification, object: nil)
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        applyWindowStyle()
    }

    @objc private func boldTextChanged() {
        applyAppearance()
        refresh()
    }

    /// 5.1: inside a chat or News, the remote's Menu (Back) button goes back one level, as in every tvOS app,
    /// instead of leaving the app and dropping the session.
    private var canGoBack: Bool { chat != nil || showingNews }

    override func pressesBegan(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        if canGoBack, presses.contains(where: { $0.type == .menu }) { return }
        super.pressesBegan(presses, with: event)
    }

    override func pressesEnded(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        if canGoBack, presses.contains(where: { $0.type == .menu }) {
            // A press that ends while something is on top of the list belongs to it.
            if presentedViewController == nil { goBack() }
            return
        }
        super.pressesEnded(presses, with: event)
    }

    override func pressesCancelled(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        if canGoBack, presses.contains(where: { $0.type == .menu }) { return }
        super.pressesCancelled(presses, with: event)
    }

    /// 5.1: going back lands on the chat or post just left (or on Noticias), not on the first row of the list.
    private func goBack() {
        let target: TelevisionRow
        if let selected {
            self.selected = nil
            target = .shared(selected)
        } else {
            showingNews = false
            target = .news
        }
        refresh(reset: true)
        focus(on: target)
    }

    private func open(_ item: SharedChat) {
        selected = item.key
        refresh(reset: true)
        // 5.1: a chat opens at its latest message, as in Telegram; the actions sit right below it.
        let rows = source.snapshot().itemIdentifiers
        focus(on: rows.last { if case .message = $0 { return true }; return false } ?? (rows.contains(.contact) ? .contact : .back))
    }

    private func toggleNews() {
        showingNews.toggle()
        refresh(reset: true)
        focus(on: showingNews ? (displayed.first.map { .shared($0.key) } ?? .emptyNews) : .news)
    }

    private func focus(on row: TelevisionRow, announce: Bool = true) {
        guard let indexPath = source.indexPath(for: row) else { return }
        preferredRow = row
        tableView.layoutIfNeeded()
        // The cell has to exist for the focus engine to pick it.
        tableView.scrollToRow(at: indexPath, at: .middle, animated: false)
        tableView.layoutIfNeeded()
        setNeedsFocusUpdate()
        updateFocusIfNeeded()
        if announce { UIAccessibility.post(notification: .screenChanged, argument: tableView.cellForRow(at: indexPath)) }
    }

    override func indexPathForPreferredFocusedView(in tableView: UITableView) -> IndexPath? {
        preferredRow.flatMap { source.indexPath(for: $0) }
    }

    override func tableView(_ tableView: UITableView, didUpdateFocusIn context: UITableViewFocusUpdateContext,
                            with coordinator: UIFocusAnimationCoordinator) {
        if context.nextFocusedIndexPath != nil { preferredRow = nil }
    }

    private func rows() -> [TelevisionRow] {
        if let chat {
            var rows: [TelevisionRow] = [.back]
            if chat.contact_card != nil { rows.append(.contact) }
            var seen: [String: Int] = [:]
            for text in chat.messages {
                let repeated = seen[text, default: 0]
                seen[text] = repeated + 1
                rows.append(.message(text, repeated))
            }
            if chat.news_id == nil, let token = chat.export_token {
                rows.append(.export)
                if notices[token] != nil { rows.append(.reply) }
            }
            return rows
        }
        let items = displayed.map { TelevisionRow.shared($0.key) }
        if showingNews { return [.back] + (items.isEmpty ? [.emptyNews] : items) }
        return [.connection, .news] + items
    }

    /// Shows the current state. Within a level only the rows that changed move or update in place, so neither the
    /// list nor the focus jumps; `reset` is for a change of level.
    private func refresh(reset: Bool = false, changes: Set<TelevisionRow>? = nil) {
        title = chat?.title ?? (showingNews ? "Noticias" : look.name)
        var snapshot = NSDiffableDataSourceSnapshot<Int, TelevisionRow>()
        snapshot.appendSections([0])
        snapshot.appendItems(rows())
        if reset {
            preferredRow = nil
            menuGeneration = UUID()
            source.applySnapshotUsingReloadData(snapshot)
            return
        }
        let old = source.snapshot().itemIdentifiers
        let before = Set(old)
        let updated = snapshot.itemIdentifiers.filter { before.contains($0) && changes?.contains($0) != false }
        if updated.isEmpty && old == snapshot.itemIdentifiers { return }
        snapshot.reconfigureItems(updated)
        source.apply(snapshot, animatingDifferences: view.window != nil && look.animates)
    }

    private func preview(_ text: String) -> String {
        let line = text.drop(while: { $0.isNewline }).prefix(161).prefix(while: { !$0.isNewline })
        return line.count > 160 ? String(line.prefix(160)) + "…" : String(line)
    }

    /// Apple TV only receives the text explicitly shared by the unlocked phone.
    private func emojiFont(_ text: String, base: UIFont) -> UIFont? {
        guard look.large_emoji != false else { return nil }
        var rows = 1, longest = 0, column = 0
        for char in text {
            if char.isNewline { rows += 1; column = 0; continue }
            if char.isWhitespace { continue }
            guard char.unicodeScalars.contains(where: {
                ($0.properties.isEmoji && $0.value > 127) || $0.value == 0x20e3
            }) else { return nil }
            column += 1; longest = max(longest, column)
        }
        guard longest > 0 else { return nil }
        let scale: [CGFloat] = [1, 0.84, 0.69, 0.53, 0.46, 0.38, 0.32, 0.27, 0.24, 0.21]
        let factor = scale[min(10, max(rows, longest)) - 1]
        return base.withSize(max(base.pointSize, min(112, floor(base.pointSize * 2.8 * factor))))
    }

    private func configure(_ cell: UITableViewCell, _ row: TelevisionRow) {
        var content = cell.defaultContentConfiguration()
        var bold = false
        var lines = 3
        switch row {
        case .connection:
            content.text = status
        case .news:
            content.text = "Noticias"
            bold = true
            let count = chats.lazy.filter { $0.news_id != nil }.count
            if count > 0 { content.secondaryText = count == 1 ? "1 publicación" : "\(count) publicaciones" }
        case .back:
            content.text = chat == nil ? "Volver" : (showingNews ? "Volver a Noticias" : "Volver a los chats")
        case .emptyNews:
            content.text = "Desde Noticias en el iPhone, elige una publicación y pulsa Mostrar en Apple TV."
        case let .shared(key):
            guard let item = chats.first(where: { $0.key == key }) else { break }
            content.text = item.title
            bold = true
            lines = 2
            if let token = item.export_token, let message = notices[token] == nil ? feedback[token] : "Nuevo mensaje" {
                content.secondaryText = message
            } else {
                // 5.1: like Telegram's list, each chat shows its latest message and each post its beginning, so
                // several posts of the same channel can be told apart.
                content.secondaryText = (item.news_id == nil ? item.messages.last : item.messages.first).map(preview)
            }
        case .contact:
            content.text = chat?.contact_card?.title
            bold = true
        case let .message(text, _):
            content.text = text
        case .export:
            content.text = "Exportar chat completo en el iPhone"
            if let token = chat?.export_token { content.secondaryText = feedback[token] }
        case .reply:
            content.text = "Nuevo mensaje · Responder"
            bold = true
        }
        content.textProperties.numberOfLines = lines
        let base = look.uiFont(.body, bold: bold)
        if case let .message(text, _) = row {
            content.textProperties.font = emojiFont(text, base: base) ?? base
        } else {
            content.textProperties.font = base
        }
        content.secondaryTextProperties.numberOfLines = 2
        content.secondaryTextProperties.font = look.uiFont(.callout)
        content.textToSecondaryTextVerticalPadding = 6
        // 5.1: the theme colour stays for resting rows; the focused one is drawn on the system's light platter,
        // so its text turns dark there (the theme's light text was unreadable on it).
        let text = TelevisionLook.color(look.readable(look.text))
        let secondaryAlpha: CGFloat = UIAccessibility.isDarkerSystemColorsEnabled ? 1 : 0.72
        cell.contentConfiguration = content
        cell.configurationUpdateHandler = { cell, state in
            let focused = state.isFocused || state.isHighlighted
            var updated = content
            updated.textProperties.color = focused ? .black : text
            updated.secondaryTextProperties.color = (focused ? UIColor.black : text).withAlphaComponent(secondaryAlpha)
            cell.contentConfiguration = updated
        }
        cell.accessibilityTraits = row == .emptyNews ? .staticText : .button
    }

    /// The theme's colours, typeface and logo. Only what changed is replaced, so the bar does not flicker.
    private func applyAppearance() {
        let background = TelevisionLook.color(look.bg)
        tableView.backgroundColor = background
        navigationController?.view.backgroundColor = background
        navigationController?.overrideUserInterfaceStyle = look.isLight ? .light : .dark
        navigationController?.view.tintColor = TelevisionLook.color(look.readable(look.strong))
        let bar = UINavigationBarAppearance()
        bar.configureWithOpaqueBackground()
        bar.backgroundColor = background
        if let rule = look.accentRule() {
            bar.shadowImage = rule
            bar.shadowColor = nil
        } else {
            bar.shadowColor = .clear
        }
        bar.titleTextAttributes = [.foregroundColor: TelevisionLook.color(look.readable(look.strong)), .font: look.uiFont(.headline, bold: true)]
        bar.largeTitleTextAttributes = [.foregroundColor: TelevisionLook.color(look.readable(look.strong)), .font: look.uiFont(.title1, bold: true)]
        navigationItem.standardAppearance = bar
        navigationItem.scrollEdgeAppearance = bar
        applyWindowStyle()
        let logo = look.logo.flatMap { $0.count <= 32768 ? $0 : nil }
        if logo == nil, navigationItem.leftBarButtonItem == nil { return }
        if logo == shownLogo, let view = navigationItem.leftBarButtonItem?.customView {
            view.accessibilityLabel = look.name
            return
        }
        shownLogo = logo
        if let logo, let image = UIImage(data: logo) {
            let view = UIImageView(image: image)
            view.contentMode = .scaleAspectFit
            view.translatesAutoresizingMaskIntoConstraints = false
            view.isAccessibilityElement = true
            view.accessibilityLabel = look.name
            NSLayoutConstraint.activate([view.widthAnchor.constraint(equalToConstant: 64),
                                         view.heightAnchor.constraint(equalToConstant: 64)])
            navigationItem.leftBarButtonItem = UIBarButtonItem(customView: view)
        } else {
            navigationItem.leftBarButtonItem = nil
        }
    }

    /// 5.1: the window takes the theme too, so the tvOS edge fades and alerts match it instead of showing black
    /// bands over a light theme.
    private func applyWindowStyle() {
        guard let window = viewIfLoaded?.window else { return }
        window.backgroundColor = TelevisionLook.color(look.bg)
        window.overrideUserInterfaceStyle = look.isLight ? .light : .dark
    }

    @objc private func clearSession() {
        close("Conectar con el iPhone")
    }

    /// 5.1: a connection that drops says so and offers to reconnect instead of silently resetting.
    private func connectionLost() {
        close("Se perdió la conexión con el iPhone · Volver a conectar")
        UIAccessibility.post(notification: .announcement, argument: "Se perdió la conexión con el iPhone")
    }

    private func close(_ label: String) {
        selectionGeneration = UUID()
        pickerTask?.cancel()
        pickerTask = nil
        connectTimeout?.cancel()
        connectTimeout = nil
        let previous = connection
        connection = nil
        readingLink = nil
        previous?.cancel()
        actionTimeout?.cancel()
        actionTimeout = nil
        pendingAction = nil
        for timer in noticeTimers.values { timer.cancel() }
        noticeTimers.removeAll()
        alertNotice = nil
        noticeAlert = nil
        notices.removeAll()
        feedback.removeAll()
        // Nothing shared may stay on screen: an open message, reply or picker goes too.
        if presentedViewController != nil { dismiss(animated: false) }
        let hadContent = canGoBack || !chats.isEmpty
        chats.removeAll()
        showingNews = false
        selected = nil
        status = label
        refresh(reset: true)
        // The focus goes to the row that reconnects, not to wherever the removed rows leave it.
        if hadContent { focus(on: .connection, announce: false) }
    }

    override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        guard let row = source.itemIdentifier(for: indexPath) else { return }
        // A second click while something is still opening must not stack another screen.
        guard presentedViewController == nil else { return }
        switch row {
        case .connection:
            guard let connection else { choosePhone(); return }
            // 5.1: disconnecting drops every shared chat, so it is confirmed; with nothing shared yet it just cancels.
            guard !chats.isEmpty, connection.state == .ready else { clearSession(); return }
            let ask = UIAlertController(title: "Desconectar el iPhone",
                                        message: "Se quitarán de la TV los chats y publicaciones compartidos.",
                                        preferredStyle: .alert)
            ask.addAction(UIAlertAction(title: "Cancelar", style: .cancel))
            ask.addAction(UIAlertAction(title: "Desconectar", style: .destructive) { [weak self] _ in self?.clearSession() })
            present(ask, animated: look.animates)
        case .news:
            toggleNews()
        case .back:
            if chat != nil { goBack() } else if showingNews { toggleNews() }
        case .emptyNews:
            break
        case let .shared(key):
            guard let item = chats.first(where: { $0.key == key }) else { return }
            open(item)
        case .contact, .message:
            read(row)
        case .export:
            guard let chat, chat.news_id == nil, let token = chat.export_token else { return }
            requestAction(.export, chat: token, grant: token)
        case .reply:
            guard let chat, let token = chat.export_token, let notice = notices[token] else { return }
            compose(chat: chat, notice: notice)
        }
    }

    private func read(_ row: TelevisionRow) {
        guard let chat, presentedViewController == nil else { return }
        let body: String
        switch row {
        case .contact: body = chat.contact_card?.rows.joined(separator: "\n") ?? ""
        case let .message(text, _): body = text
        default: return
        }
        present(TelevisionReader(title: chat.title, body: body, look: look, isContact: row == .contact),
                animated: look.animates)
    }

    /// Navigation stays within the messages the phone explicitly shared. Resolve
    /// the destination at activation, since a new share can replace this page.
    private func jumpToMessage(last: Bool, in key: String) {
        guard selected == key, chat?.news_id == nil else { return }
        let rows = source.snapshot().itemIdentifiers
        let isMessage: (TelevisionRow) -> Bool = { if case .message = $0 { return true }; return false }
        if let target = last ? rows.last(where: isMessage) : rows.first(where: isMessage) {
            focus(on: target)
        }
    }

    /// The phone only shares preview text and row positions. There is no
    /// Telegram account or operation to acknowledge votes on the television.
    private func nextSharedPoll(after row: TelevisionRow, in key: String) -> TelevisionRow? {
        guard selected == key, let chat, chat.news_id == nil, let pending = chat.pending_polls else { return nil }
        let messages = source.snapshot().itemIdentifiers.filter { if case .message = $0 { return true }; return false }
        let start = messages.firstIndex(of: row) ?? -1
        let valid = pending.filter { messages.indices.contains($0) && $0 != start }
        guard let index = valid.first(where: { $0 > start }) ?? valid.first else { return nil }
        return messages[index]
    }

    /// Both lists are indices in this exact snapshot. The remote never
    /// requests more content, changes a read marker or leaves the shared chat.
    private func localActions(after row: TelevisionRow, in key: String, generation: UUID) -> [UIMenuElement] {
        guard selected == key, let chat, chat.news_id == nil else { return [] }
        let messages = source.snapshot().itemIdentifiers.filter { if case .message = $0 { return true }; return false }
        let start = messages.firstIndex(of: row) ?? -1
        var actions: [UIMenuElement] = []
        func jump(_ index: Int, title: String, symbol: String) -> UIAction {
            let target = messages[index]
            return UIAction(title: title, image: UIImage(systemName: symbol)) { [weak self] _ in
                guard let self, self.selected == key, self.menuGeneration == generation,
                      self.source.indexPath(for: target) != nil else { return }
                self.focus(on: target)
            }
        }
        let mentions = (chat.pending_mentions ?? []).filter { messages.indices.contains($0) }
        if let index = mentions.first(where: { $0 > start }) ?? mentions.first {
            actions.append(jump(index, title: "Siguiente mención · \(mentions.count)", symbol: "at"))
        }
        if let dates = chat.media_days, dates.count == messages.count {
            var days: [String: [Int]] = [:]
            for (index, date) in dates.enumerated() {
                if let date, date.count == 10 { days[date, default: []].append(index) }
            }
            let items = days.keys.sorted(by: >).compactMap { day -> UIAction? in
                guard let indices = days[day], let index = indices.first(where: { $0 > start }) ?? indices.first else { return nil }
                let date = day.split(separator: "-").reversed().joined(separator: "/")
                return jump(index, title: date + " · " + String(indices.count), symbol: "photo")
            }
            if !items.isEmpty {
                actions.append(UIMenu(title: "Calendario multimedia", image: UIImage(systemName: "calendar"), children: items))
            }
        }
        return actions
    }

    /// 5.1: holding the remote's click on a shared chat offers to take it off the TV without disconnecting the
    /// iPhone, for when others are watching; on a message it opens it whole.
    @available(tvOS 17.0, *)
    override func tableView(_ tableView: UITableView, contextMenuConfigurationForRowAt indexPath: IndexPath,
                            point: CGPoint) -> UIContextMenuConfiguration? {
        guard let row = source.itemIdentifier(for: indexPath) else { return nil }
        switch row {
        case let .shared(key):
            let generation = menuGeneration
            return UIContextMenuConfiguration(identifier: nil, previewProvider: nil) { [weak self] _ in
                guard let self, self.menuGeneration == generation else { return nil }
                return UIMenu(children: [
                    UIAction(title: "Abrir", image: UIImage(systemName: "text.bubble")) { [weak self] _ in
                        guard let self, self.menuGeneration == generation, let item = self.chats.first(where: { $0.key == key }) else { return }
                        self.open(item)
                    },
                    UIAction(title: "Quitar de la TV", image: UIImage(systemName: "trash"), attributes: .destructive) { [weak self] _ in
                        guard let self, self.menuGeneration == generation else { return }
                        self.remove(key)
                    },
                ])
            }
        case .contact, .message:
            guard let key = selected else { return nil }
            let generation = menuGeneration
            return UIContextMenuConfiguration(identifier: nil, previewProvider: nil) { [weak self] _ in
                guard let self, self.selected == key, self.menuGeneration == generation else { return nil }
                var actions: [UIMenuElement] = [UIAction(title: "Leer completo", image: UIImage(systemName: "doc.plaintext")) { [weak self] _ in
                    guard let self, self.selected == key, self.menuGeneration == generation,
                          self.source.indexPath(for: row) != nil else { return }
                    self.read(row)
                }]
                actions += self.localActions(after: row, in: key, generation: generation)
                if self.nextSharedPoll(after: row, in: key) != nil {
                    actions.append(UIAction(title: "Ir a la siguiente encuesta con votos pendientes",
                                            image: UIImage(systemName: "chart.bar")) { [weak self] _ in
                        guard let self, self.menuGeneration == generation, self.source.indexPath(for: row) != nil,
                              let target = self.nextSharedPoll(after: row, in: key) else { return }
                        self.focus(on: target)
                    })
                }
                if let chat = self.chat, chat.news_id == nil, chat.messages.count > 1 {
                    let messages = self.source.snapshot().itemIdentifiers.filter { if case .message = $0 { return true }; return false }
                    for last in [false, true] where row != (last ? messages.last : messages.first) {
                        let name = last ? "Ir al último mensaje compartido" : "Ir al primer mensaje compartido"
                        let image = UIImage(systemName: last ? "arrow.down.to.line" : "arrow.up.to.line")
                        actions.append(UIAction(title: name, image: image) { [weak self] _ in
                            guard let self, self.menuGeneration == generation else { return }
                            self.jumpToMessage(last: last, in: key)
                        })
                    }
                }
                return UIMenu(children: actions)
            }
        default:
            return nil
        }
    }

    private func remove(_ key: String) {
        guard let index = chats.firstIndex(where: { $0.key == key }) else { return }
        let removed = chats.remove(at: index)
        menuGeneration = UUID()
        if let token = removed.export_token { dropGrant(token) }
        let before = source.snapshot().itemIdentifiers
        if selected == key {
            selected = nil
            refresh(reset: true)
            focus(on: showingNews ? .back : .connection, announce: false)
        } else {
            // The focus moves to the neighbouring row instead of jumping to the top.
            let position = before.firstIndex(of: .shared(key))
            refresh()
            let after = source.snapshot().itemIdentifiers
            if let position, !after.isEmpty { focus(on: after[min(position, after.count - 1)], announce: false) }
        }
        UIAccessibility.post(notification: .announcement, argument: "Se quitó \(removed.title) de la TV")
    }

    private func clearNotice(_ token: UUID) {
        if let notice = notices.removeValue(forKey: token), notice == alertNotice {
            noticeAlert?.dismiss(animated: false)
            noticeAlert = nil
            alertNotice = nil
        }
        noticeTimers.removeValue(forKey: token)?.cancel()
    }

    private func expireNotice(_ notice: UUID, chat token: UUID) {
        guard notices[token] == notice else { return }
        clearNotice(token)
        refreshActions(token)
    }

    private func dropGrant(_ token: UUID) {
        clearNotice(token)
        feedback[token] = nil
        if pendingAction?.chat == token {
            actionTimeout?.cancel()
            actionTimeout = nil
            pendingAction = nil
        }
    }

    private func refreshActions(_ token: UUID) {
        guard !showingNews, let item = chats.first(where: { $0.export_token == token }),
              selected == nil || selected == item.key else { return }
        refresh(changes: [.shared(item.key), .export, .reply])
    }

    private func compose(chat: SharedChat, notice: UUID) {
        guard let token = chat.export_token, notices[token] == notice, connection != nil,
              presentedViewController == nil else { return }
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
        present(editor, animated: look.animates)
    }

    private func showFeedback(_ message: String, chat token: UUID) {
        guard let item = chats.first(where: { $0.export_token == token }) else { return }
        feedback[token] = message
        refreshActions(token)
        if viewIfLoaded?.window != nil, presentedViewController == nil {
            let alert = UIAlertController(title: item.title, message: message, preferredStyle: .alert)
            alert.addAction(UIAlertAction(title: "De acuerdo", style: .default))
            present(alert, animated: look.animates)
        } else {
            UIAccessibility.post(notification: .announcement, argument: message)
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
        // 5.1: the row says the request is on its way while the iPhone answers.
        feedback[token] = kind == .export ? "Pidiendo la exportación al iPhone…" : "Enviando la respuesta…"
        refreshActions(token)
        let frame = Self.actionFrame(grant: grant, request: request, text: text)
        // A reply may spend 15 s checking policy and 18 s sending, plus transport.
        let seconds = kind == .reply ? 40 : 30
        actionTimeout = Task { @MainActor [weak self] in
            do { try await Task.sleep(for: .seconds(seconds)) } catch { return }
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
            clearNotice(token)
            notices[token] = notice
            // Match the phone's five-minute lifetime. The phone still validates
            // the actual deadline, permissions and message on every submission.
            noticeTimers[token] = Task { @MainActor [weak self] in
                do { try await Task.sleep(for: .seconds(300)) } catch { return }
                self?.expireNotice(notice, chat: token)
            }
            feedback[token] = nil
            refreshActions(token)
            if viewIfLoaded?.window != nil, presentedViewController == nil {
                let alert = UIAlertController(title: item.title, message: "Nuevo mensaje", preferredStyle: .alert)
                alert.addAction(UIAlertAction(title: "Después", style: .cancel))
                alert.addAction(UIAlertAction(title: "Responder", style: .default) { [weak self] _ in
                    guard let self, let current = self.chats.first(where: { $0.export_token == token }) else { return }
                    self.compose(chat: current, notice: notice)
                })
                noticeAlert = alert
                alertNotice = notice
                present(alert, animated: look.animates)
            } else {
                UIAccessibility.post(notification: .announcement, argument: "Nuevo mensaje en " + item.title)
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
                if status != "offline", notices[action.chat] == action.grant { clearNotice(action.chat) }
                finishAction(request, message: status == "sent" ? "Respuesta enviada." :
                            (status == "offline" ? "Envío sin confirmar. Comprueba el chat en el iPhone."
                                                : "No se pudo responder a este aviso. Comprueba el iPhone."))
            }
            return true
        }
        return false
    }

    private func choosePhone() {
        // A picker that went away without answering must not block every later attempt.
        if pickerTask != nil, !(presentedViewController is DDDevicePickerViewController) {
            selectionGeneration = UUID()
            pickerTask?.cancel()
            pickerTask = nil
        }
        guard pickerTask == nil, connection == nil, presentedViewController == nil,
              UIApplication.shared.applicationState != .background else { return }
        let descriptor = NWBrowser.Descriptor.applicationService(name: "telegraph-companion")
        let parameters = NWParameters.applicationService
        guard DDDevicePickerViewController.isSupported(descriptor, using: parameters),
              let picker = DDDevicePickerViewController(browseDescriptor: descriptor, parameters: parameters) else {
            close("Selector de dispositivos no disponible. Volver a intentar")
            return
        }
        let generation = selectionGeneration
        present(picker, animated: look.animates)
        pickerTask = Task { @MainActor [weak self] in
            let endpoint: NWEndpoint
            do {
                endpoint = try await picker.endpoint
            } catch {
                guard let self, !Task.isCancelled, self.selectionGeneration == generation else { return }
                if picker.presentingViewController != nil { picker.dismiss(animated: self.look.animates) }
                self.pickerTask = nil
                self.status = "Conectar con el iPhone"
                self.refresh()
                return
            }
            guard let self, !Task.isCancelled, self.selectionGeneration == generation else { return }
            self.pickerTask = nil
            if picker.presentingViewController != nil { picker.dismiss(animated: self.look.animates) }
            // 5.1: a system overlay (inactive, not in the background) no longer leaves the picker stuck and every
            // later attempt to connect ignored.
            guard UIApplication.shared.applicationState != .background else { self.clearSession(); return }
            let link = NWConnection(to: endpoint, using: parameters)
            self.connection = link
            self.status = "Conectando con el iPhone… · Cancelar"
            self.refresh()
            self.observe(link)
            self.startConnectTimeout(for: link)
            link.start(queue: .main)
        }
    }

    /// 5.1: a connection that never gets ready ends with a message instead of waiting forever.
    private func startConnectTimeout(for link: NWConnection) {
        connectTimeout?.cancel()
        connectTimeout = Task { @MainActor [weak self, weak link] in
            do { try await Task.sleep(nanoseconds: 60_000_000_000) } catch { return }
            guard let self, let link, self.connection === link, link.state != .ready else { return }
            self.close("No se pudo conectar con el iPhone · Volver a intentar")
            UIAccessibility.post(notification: .announcement, argument: "No se pudo conectar con el iPhone")
        }
    }

    private func observe(_ link: NWConnection) {
        link.stateUpdateHandler = { [weak self, weak link] state in
            // The connection delivers its state callbacks on the main queue.
            MainActor.assumeIsolated {
                guard let self, let link, self.connection === link else { return }
                switch state {
                case .ready:
                    self.connectTimeout?.cancel()
                    self.connectTimeout = nil
                    self.status = self.chats.isEmpty
                        ? "iPhone conectado · Comparte un chat desde el teléfono · Desconectar"
                        : "Desconectar el iPhone"
                    self.refresh()
                    UIAccessibility.post(notification: .announcement, argument: "iPhone conectado")
                    // 5.1: one reader per connection; a second one would split the frames and drop the session.
                    let id = ObjectIdentifier(link)
                    if self.readingLink != id {
                        self.readingLink = id
                        self.readHeader(link)
                    }
                case .waiting:
                    // The initial timer has already been cancelled after ready.
                    // As on the phone, end a stalled live session and offer retry.
                    if self.readingLink != nil { self.connectionLost(); return }
                    self.status = "Abre \(self.look.name) en el iPhone desbloqueado · Cancelar"
                    self.refresh()
                case .failed, .cancelled:
                    self.connectionLost()
                default: break
                }
            }
        }
    }

    private func receiveSharedChat(_ packet: SharedChat) {
        var chat = packet
        chat.appearance = nil

        chat.revoked_token = nil
        var updates: Set<TelevisionRow> = [.shared(chat.key)]
        var refreshPage = selected == chat.key
        if let token = packet.revoked_token, let index = chats.firstIndex(where: { $0.export_token == token }) {
            dropGrant(token)
            chats[index].export_token = nil
            updates.insert(.shared(chats[index].key))
            if selected == chats[index].key { refreshPage = true }
        }
        // Keep the most recent share first, including re-shares. Do not retain
        // an action or a reader for a permission or page the phone replaced.
        if let index = chats.firstIndex(where: { $0.key == chat.key }) {
            let old = chats.remove(at: index)
            if let token = old.export_token, token != chat.export_token { dropGrant(token) }
            if selected == chat.key, let reader = presentedViewController as? TelevisionReader,
               !reader.isValid(in: chat) { dismiss(animated: false) }
            if selected == nil || selected == chat.key { menuGeneration = UUID() }
        } else {
            if chat.news_id != nil { updates.insert(.news) }
            if chats.count >= 24, let oldest = chats.firstIndex(where: { $0.key != selected }) {
                let retired = chats.remove(at: oldest)
                if retired.news_id != nil { updates.insert(.news) }
                if let token = retired.export_token { dropGrant(token) }
            }
        }
        chats.append(chat)
        var appearanceChanged = false
        if let appearance = packet.appearance, appearance.name.unicodeScalars.count <= 64,
           appearance.logo.map({ $0.count <= 32768 }) ?? true {
            let changed = appearance != look
            let needsSave = !savedAppearanceThisRun || changed
            look = appearance
            if needsSave {
                savedAppearanceThisRun = false
                if let data = try? JSONEncoder().encode(appearance) {
                    UserDefaults.standard.set(data, forKey: "tvLook")
                    savedAppearanceThisRun = true
                }
            }
            if changed { appearanceChanged = true; applyAppearance() }
        }
        if status != "Desconectar el iPhone" { updates.insert(.connection) }
        status = "Desconectar el iPhone"
        guard appearanceChanged || selected == nil || refreshPage else { return }
        if refreshPage { updates.formUnion([.contact, .export, .reply]) }
        refresh(changes: appearanceChanged ? nil : updates)
    }

    private func readHeader(_ link: NWConnection) {
        // The connection runs on the main queue, so its callbacks are on the main actor.
        link.receive(minimumIncompleteLength: 4, maximumLength: 4) { [weak self] data, _, _, _ in
            MainActor.assumeIsolated {
                guard let self, self.connection === link else { return }
                guard let data, data.count == 4 else { self.connectionLost(); return }
                let bytes = data.reduce(0) { ($0 << 8) | Int($1) }
                guard (1...262144).contains(bytes) else { self.connectionLost(); return }
                self.readBody(link, bytes: bytes)
            }
        }
    }

    private func readBody(_ link: NWConnection, bytes: Int) {
        link.receive(minimumIncompleteLength: bytes, maximumLength: bytes) { [weak self] body, _, ended, error in
            MainActor.assumeIsolated {
                guard let self, self.connection === link else { return }
                guard error == nil, !ended, let body, body.count == bytes else { self.connectionLost(); return }
                guard let packet = try? JSONDecoder().decode(PhonePacket.self, from: body) else { self.connectionLost(); return }
                switch packet {
                case let .action(action):
                    guard self.receiveAction(action) else { self.connectionLost(); return }
                case let .snapshot(chat):
                    guard chat.messages.count <= 50,
                          chat.news_id.map({ $0 > 0 && $0 <= Int64(Int32.max) && chat.topic_id == nil && chat.messages.count == 1 }) ?? true
                    else { self.connectionLost(); return }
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
