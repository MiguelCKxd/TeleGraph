// 4.0 «Diseños», design «Moderno» (the «4 beta» line): the native interface with the system's own
// controls and movements: rounded buttons, the system's search field, toolbar, context menu with the
// lifted chat, material toasts. It shares with «Clásico» the store, the theme (TGTheme: palette,
// typeface, Personalization), the routes, the QR code, the shake and the chat time; everything it
// draws carries the TGModern prefix. TGRootView chooses between the two by `theme.design`.
import SwiftUI

/// A titled list of choices, drawn by the sheets of calls, communities, settings, stories and wallpapers.
@available(iOS 17.0, *)
struct TGSystemChoices {
    let title: String
    var note = ""
    let items: [TGSettingItem]

    /// A scheduled call can itself have a destructive “Cancel” action.
    func dismissLabel(cancel: String, close: String) -> String {
        items.contains { $0.text == cancel } ? close : cancel
    }
}

@available(iOS 17.0, *)
extension View {
    /// The sheet of one of the stores' choices (calls, communities, settings, stories, wallpapers, message tools).
    /// 5.0: always TeleGraph's own sheet; the system dialog of 4.3 is gone with «native dialogs» in the apps.
    func tgChoiceSheet<Item: Identifiable, Sheet: View>(
        _ store: TGStore, item: Binding<Item?>, modern: Bool, onDismiss: @escaping () -> Void,
        @ViewBuilder content: @escaping (Item) -> Sheet
    ) -> some View {
        sheet(item: item, onDismiss: onDismiss, content: content)
    }
}

// Personalization in «Moderno»: every setting of «Apariencia» and «Personalización» applies as in
// «Clásico»; where a setting is at its «0, keep the usual shape» value, Moderno keeps its own
// rounded shapes.
@available(iOS 17.0, *)
extension TGTheme {
    /// «Button corners» when set; Moderno's own rounding otherwise.
    var modernButtonShape: RoundedRectangle { RoundedRectangle(cornerRadius: buttonRadius > 0 ? buttonRadius : 14, style: .continuous) }
    /// Text fields and the search field (panels on the web): «Menu corners» when set.
    var modernFieldShape: RoundedRectangle { RoundedRectangle(cornerRadius: menuRadius > 0 ? menuRadius : 12, style: .continuous) }
    var modernBubbleShape: RoundedRectangle { RoundedRectangle(cornerRadius: bubbleRadius > 0 ? bubbleRadius : 18, style: .continuous) }
    /// Sheets: «Menu corners» when set, the system's otherwise.
    var modernSheetRadius: CGFloat? { menuRadius > 0 ? menuRadius : nil }
    /// The list title: «List title» or the app's name.
    /// Badges: «Badge colour», or the accent.
    var modernBadge: Color { presentation.badgeColor ?? strong }
}

@available(iOS 17.0, *)
extension View {
    /// A text field on a panel, with the panels' effects.
    func tgModernField(_ theme: TGTheme) -> some View {
        background(theme.fill(theme.panel), in: theme.modernFieldShape).tgPanelEffects(theme, theme.modernFieldShape)
    }
}

/// The app's main button: full width, the accent colour, a press that shrinks it slightly.
@available(iOS 17.0, *)
struct TGModernPrimaryButtonStyle: ButtonStyle {
    @Environment(\.tgTheme) private var theme
    @Environment(\.isEnabled) private var enabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(theme.font(.headline))
            .frame(maxWidth: .infinity, minHeight: max(50, theme.presentation.buttonHeight))
            .foregroundStyle(theme.accentInk)
            .background(theme.accentFill(theme.controlStrong).opacity(enabled ? 1 : 0.4), in: theme.modernButtonShape)
            .tgButtonEffects(theme, theme.modernButtonShape)
            .scaleEffect(configuration.isPressed ? 0.97 : 1)
            .animation(theme.spring, value: configuration.isPressed)
    }
}

/// Secondary actions: the accent text on the panel colour.
@available(iOS 17.0, *)
struct TGModernSecondaryButtonStyle: ButtonStyle {
    @Environment(\.tgTheme) private var theme

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(theme.font(.body))
            .frame(maxWidth: .infinity, minHeight: max(46, theme.presentation.buttonHeight))
            .foregroundStyle(theme.controlStrongStyle)
            .background(theme.panel, in: theme.modernButtonShape)
            .tgButtonEffects(theme, theme.modernButtonShape)
            .opacity(configuration.isPressed ? 0.7 : 1)
            .scaleEffect(configuration.isPressed ? 0.98 : 1)
            .animation(theme.spring, value: configuration.isPressed)
    }
}

/// The app's name over a quiet progress line, as the launch screen.
@available(iOS 17.0, *)
struct TGModernStartingView: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(spacing: 18) {
            TGLogo(store: store)  // the logo chosen in «App logos»
            ProgressView().tint(theme.muted)
            Text(store.t("Conectando...")).font(theme.font(.footnote)).foregroundStyle(theme.muted)
        }
    }
}

/// «TeleGraph» (or the name the person gave the app) in the app's typeface.
@available(iOS 17.0, *)
struct TGModernWordmark: View {
    @Environment(\.tgTheme) private var theme

    var body: some View {
        Text(theme.name)
            .font(theme.font(.largeTitle, bold: true))
            .foregroundStyle(theme.accentFill(theme.strong))
            .accessibilityAddTraits(.isHeader)
    }
}

/// Short messages from the core (`toast` events): they slide in from the top and leave alone.
@available(iOS 17.0, *)
struct TGModernToast: View {
    let store: TGStore
    @ObservedObject private var notices: TGStoreStatus
    @Environment(\.tgTheme) private var theme

    init(store: TGStore) {
        self.store = store
        notices = store.status
    }

    var body: some View {
        // 5.0.1: it observes the notices only, and animates its own arrival and departure.
        ZStack { line }.animation(theme.spring, value: notices.toast)
    }

    @ViewBuilder private var line: some View {
        if let text = notices.toast, notices.held == 0 {
            Text(text)
                .font(theme.font(.subheadline))
                .foregroundStyle(theme.textStyle)
                .padding(.horizontal, 16).padding(.vertical, 10)
                .background(.ultraThinMaterial, in: Capsule())
                .tgPanelEffects(theme, Capsule())
                .padding(.top, 8)
                .transition(.move(edge: .top).combined(with: .opacity))
                .onTapGesture { notices.toast = nil }
                .task(id: text) {
                    // 5.1: VoiceOver reads it, and it stays long enough to be heard.
                    AccessibilityNotification.Announcement(text).post()
                    try? await Task.sleep(nanoseconds: UIAccessibility.isVoiceOverRunning ? 6_000_000_000 : 3_000_000_000)
                    if notices.toast == text { withAnimation(theme.spring) { notices.toast = nil } }
                }
                .accessibilityAddTraits(.isStaticText)
        }
    }
}

// 4.0, phase 1: sign-in (phone, code, two-step password, QR, new account), lock and account choice.
// Same steps and texts as loginView, lockView and chooserView in app.js; native movement:
// each step slides in over the previous one, a wrong code shakes the field and taps the haptic engine.

@available(iOS 17.0, *)
struct TGModernLoginView: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme
    @State private var phone = ""
    @State private var code = ""
    @State private var password = ""
    @State private var shakes = 0
    @State private var forward = true
    /// 5.0: starts on the step the core is at, so the phone step no longer shows for a frame first.
    @State private var shown: TGStage
    @FocusState private var focused: Bool

    init(store: TGStore) {
        self.store = store
        _shown = State(initialValue: store.stage)
    }

    private static let order: [TGStage] = [.signup, .phone, .qr, .code, .password, .error]

    var body: some View {
        ScrollView {
            VStack(spacing: 22) {
                TGModernWordmark().padding(.top, 48)
                Group {
                    switch shown {
                    case .phone: phoneStep
                    case .code: field(store.t("Codigo de Telegram"), text: $code, help: store.t("Te hemos enviado el codigo a Telegram o por SMS."),
                                      content: .oneTimeCode, keyboard: .numberPad) { await store.submitCode(code) }
                    case .password: field(store.t("Contraseña de verificacion en dos pasos"), text: $password, help: nil,
                                          content: .password, keyboard: .default, secure: true) { await store.submitPassword(password) }
                    case .qr: qrStep
                    case .signup: signupStep
                    default: errorStep
                    }
                }
                .id(shown)
                .transition(.asymmetric(insertion: .move(edge: forward ? .trailing : .leading).combined(with: .opacity),
                                        removal: .move(edge: forward ? .leading : .trailing).combined(with: .opacity)))
                if let failure = store.failure ?? (store.coreError.isEmpty || shown == .error ? nil : store.coreError) {
                    Text(failure).font(theme.font(.footnote)).foregroundStyle(theme.danger).multilineTextAlignment(.center)
                        .transition(.opacity)
                }
                otherAccounts
            }
            .padding(.horizontal, 24)
            .frame(maxWidth: 520)
            .frame(maxWidth: .infinity)
        }
        .scrollDismissesKeyboard(.interactively)
        .tgDisabledWhileBusy(store)
        .overlay {
            TGStatusReader(notices: store.status) { notices in
                if notices.busy { ProgressView().controlSize(.large).tint(theme.strong) }
            }
        }
        .onAppear { shown = store.stage }
        .onChange(of: store.stage) { old, new in
            let from = Self.order.firstIndex(of: old) ?? 0, to = Self.order.firstIndex(of: new) ?? 0
            // 5.0.1: the direction is drawn first, so the step leaving takes it too (going back, it slid the wrong way).
            forward = to >= from
            DispatchQueue.main.async { withAnimation(theme.spring) { shown = new } }
            focused = [.code, .password, .phone].contains(new)
        }
        .onChange(of: store.failure) { _, failure in
            if failure != nil { withAnimation(theme.reduceMotion ? nil : .linear(duration: 0.4)) { shakes += 1 } }
        }
    }

    private var phoneStep: some View {
        VStack(spacing: 14) {
            Text(store.t("Iniciar sesion")).accessibilityAddTraits(.isHeader).font(theme.font(.title2, bold: true)).foregroundStyle(theme.textStyle)
            field(store.t("Numero de telefono"), text: $phone, help: store.t("Include + and your country calling code. Example: +1 202 555 0123"),
                  content: .telephoneNumber, keyboard: .phonePad) { await store.submitPhone(phone) }
            Button { Task { await store.startQR() } } label: {
                Label(store.t("Entrar con codigo QR"), systemImage: "qrcode")
            }.buttonStyle(TGModernSecondaryButtonStyle())
            Button(store.t("New account")) { Task { await store.signupHelp() } }.buttonStyle(TGModernSecondaryButtonStyle())
        }
    }

    private func field(_ label: String, text: Binding<String>, help: String?, content: UITextContentType, keyboard: UIKeyboardType,
                       secure: Bool = false, submit: @escaping () async -> Void) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(label).font(theme.font(.subheadline)).foregroundStyle(theme.muted)
            Group {
                if secure { SecureField("", text: text) } else { TextField("", text: text) }
            }
            .textContentType(content)
            .keyboardType(keyboard)
            .autocorrectionDisabled()
            .textInputAutocapitalization(.never)
            .font(theme.font(.title3))
            .foregroundStyle(theme.textStyle)
            .padding(14)
            .tgModernField(theme)
            .modifier(TGShake(shakes: CGFloat(shakes)))
            .focused($focused)
            .submitLabel(.continue)
            .onSubmit { Task { await submit() } }
            .accessibilityLabel(label)
            if let help { Text(help).font(theme.font(.caption)).foregroundStyle(theme.muted) }
            Button(store.t("Continuar")) { Task { await submit() } }
                .buttonStyle(TGModernPrimaryButtonStyle())
                .disabled(text.wrappedValue.trimmingCharacters(in: .whitespaces).isEmpty)
                .padding(.top, 6)
        }
    }

    private var qrStep: some View {
        VStack(spacing: 18) {
            Text(store.t("Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo."))
                .font(theme.font(.body)).foregroundStyle(theme.textStyle).multilineTextAlignment(.center)
            ZStack {
                RoundedRectangle(cornerRadius: 20, style: .continuous).fill(.white)
                if let matrix = store.qr { TGQRCode(matrix: matrix).padding(14).transition(.scale.combined(with: .opacity)) }
                else { ProgressView().tint(.black) }
            }
            .frame(width: 260, height: 260)
            .animation(theme.spring, value: store.qr)
            .accessibilityHidden(true)
            Button(store.t("Volver")) { Task { await store.cancelQR() } }.buttonStyle(TGModernSecondaryButtonStyle())
        }
    }

    private var signupStep: some View {
        VStack(spacing: 14) {
            Text(store.t("New account")).accessibilityAddTraits(.isHeader).font(theme.font(.title2, bold: true)).foregroundStyle(theme.textStyle)
            Text(store.t("Create your account in the official Telegram app for iPhone or Android, then return here to sign in."))
                .font(theme.font(.body)).foregroundStyle(theme.textStyle).multilineTextAlignment(.center)
            Link(destination: URL(string: "https://telegram.org/apps")!) {
                Text(store.t("Open") + " Telegram (Android / iOS)")
            }.buttonStyle(TGModernPrimaryButtonStyle())
            Button(store.t("Sign in again")) { Task { await store.signupBack() } }.buttonStyle(TGModernSecondaryButtonStyle())
        }
    }

    private var errorStep: some View {
        VStack(spacing: 14) {
            Text(store.coreError.isEmpty ? store.t("Error") : store.coreError)
                .font(theme.font(.body)).foregroundStyle(theme.danger).multilineTextAlignment(.center)
            Button(store.t("Reintentar")) { Task { await store.retry() } }.buttonStyle(TGModernPrimaryButtonStyle())
        }
    }

    @ViewBuilder private var otherAccounts: some View {
        let others = store.accounts.filter { !$0.label.isEmpty && !$0.current }
        if !others.isEmpty && [.phone, .qr, .signup].contains(shown) {
            VStack(alignment: .leading, spacing: 8) {
                Text(store.t("Cuentas")).font(theme.font(.subheadline)).foregroundStyle(theme.muted)
                ForEach(others) { account in
                    Button(account.title) { Task { await store.select(account) } }.buttonStyle(TGModernSecondaryButtonStyle())
                }
            }
            .padding(.top, 10)
        }
    }
}

@available(iOS 17.0, *)
struct TGModernLockView: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme
    @State private var pin = ""
    @State private var shakes = 0
    @State private var triedDevice = false
    @FocusState private var focused: Bool

    private var device: Bool { store.lock.biometric && store.lock.biometricAvailable }

    var body: some View {
        VStack(spacing: 20) {
            Spacer()
            Image(systemName: "lock.fill").font(.system(size: 44)).foregroundStyle(theme.accentFill(theme.strong))
                .symbolEffect(.bounce, value: shakes)
            TGModernWordmark()
            Text(store.t("Unlock your messages")).font(theme.font(.subheadline)).foregroundStyle(theme.muted)
            SecureField(store.t("PIN o contraseña"), text: $pin)
                .textContentType(.password)
                .font(theme.font(.title3))
                .foregroundStyle(theme.textStyle)
                .padding(14)
                .tgModernField(theme)
                .modifier(TGShake(shakes: CGFloat(shakes)))
                .focused($focused)
                .submitLabel(.go)
                .onSubmit(unlock)
            Button(store.t("Unlock"), action: unlock).buttonStyle(TGModernPrimaryButtonStyle()).tgDisabledWhileBusy(store, also: pin.isEmpty)
            if device {
                Button { Task { await store.unlockWithDevice() } } label: {
                    Label(store.t("Use device authentication"), systemImage: "faceid")
                }.buttonStyle(TGModernSecondaryButtonStyle())
            }
            if let failure = store.failure {
                Text(failure).font(theme.font(.footnote)).foregroundStyle(theme.danger).multilineTextAlignment(.center)
            }
            Spacer()
        }
        .padding(.horizontal, 24)
        .frame(maxWidth: 520)
        .onChange(of: store.failure) { _, failure in
            if failure != nil {
                pin = ""
                withAnimation(theme.reduceMotion ? nil : .linear(duration: 0.4)) { shakes += 1 }
            }
        }
        .task {
            // As the web lock screen: the device's own authentication first, once.
            if device && !triedDevice {
                triedDevice = true
                try? await Task.sleep(nanoseconds: 350_000_000)
                await store.unlockWithDevice()
                // 5.1: Face ID refused or cancelled: the PIN field is ready to type in, as without it.
                if store.locked { focused = true }
            } else {
                focused = true
            }
        }
        // 5.1: the last failure goes once the user types again, so it is not read as about the new PIN.
        .onChange(of: pin) { _, value in if !value.isEmpty, store.failure != nil { store.failure = nil } }
    }

    private func unlock() {
        // 5.1: Return while an attempt runs no longer sends the PIN a second time (a wrong one counted twice).
        guard !pin.isEmpty, !store.busy else { return }
        let value = pin
        Task { await store.unlock(pin: value) }
    }
}

@available(iOS 17.0, *)
struct TGModernChooserView: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme
    @State private var ask = true

    var body: some View {
        VStack(spacing: 16) {
            TGModernWordmark().padding(.top, 40)
            Text(store.t("Choose account")).accessibilityAddTraits(.isHeader).font(theme.font(.title3, bold: true)).foregroundStyle(theme.textStyle)
            List(store.accounts) { account in
                Button { Task { await store.choose(account, ask: ask) } } label: {
                    HStack(spacing: 14) {
                        TGModernAccountAvatar(store: store, account: account)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(account.title).font(theme.font(.headline)).foregroundStyle(theme.accentFill(theme.strong))
                            if !account.alias.isEmpty {
                                Text(account.label).font(theme.font(.subheadline)).foregroundStyle(theme.muted)
                            }
                        }
                        Spacer(minLength: 0)
                        // 5.1: the chosen account says it is opening while the core gets it ready.
                        if store.chosen == account.key { ProgressView().tint(theme.muted).accessibilityHidden(true) }
                    }
                    .padding(.vertical, 4)
                    .contentShape(Rectangle())
                }
                .listRowBackground(theme.panel)
                .accessibilityValue(store.chosen == account.key ? store.t("Conectando...") : "")
            }
            .scrollContentBackground(.hidden)
            // 5.1: not wider than the sign-in form on an iPad.
            .frame(maxWidth: 520)
            // 5.1: a choice that failed says so here (it only buzzed).
            if let failure = store.failure {
                Text(failure).font(theme.font(.footnote)).foregroundStyle(theme.danger).multilineTextAlignment(.center)
                    .padding(.horizontal, 24)
            }
            Toggle(store.t("Choose account at startup when several are saved"), isOn: $ask)
                .font(theme.font(.footnote)).foregroundStyle(theme.textStyle)
                .padding(.horizontal, 24).padding(.bottom, 12)
        }
        .tgDisabledWhileBusy(store, also: store.chosen != nil)
        .onAppear { ask = store.settings["ask_account_startup"]?.bool != false }
    }
}

/// The account's photo from /account-avatar, over its initials while it loads or when there is none.
@available(iOS 17.0, *)
struct TGModernAccountAvatar: View {
    @ObservedObject var store: TGStore
    let account: TGAccount
    @Environment(\.tgTheme) private var theme

    var body: some View {
        AsyncImage(url: store.client.resource("/account-avatar", ["account": account.key])) { phase in
            if let image = phase.image { image.resizable().scaledToFill() }
            else {
                Group {
                    if let initial = account.title.first(where: \.isLetter) {
                        Text(String(initial).uppercased()).font(theme.font(.headline, bold: true))
                    } else {
                        Image(systemName: "person.fill").font(.headline)
                    }
                }
                .foregroundStyle(.white)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(LinearGradient(colors: [Color(hex: "#5caffa"), Color(hex: "#408acf")], startPoint: .top, endPoint: .bottom))
            }
        }
        .frame(width: 44, height: 44)
        .clipShape(Circle())
        .accessibilityHidden(true)
    }
}

/// The signed-in app: the list under a navigation stack, the floating button over it; on an iPad or a
/// wide window, the conversation beside the list (phase 4a, TGWide.swift).
@available(iOS 17.0, *)
struct TGModernHomeView: View {
    @ObservedObject var store: TGStore
    let chats: TGChatList
    @ObservedObject private var signals: TGHomeSignals
    // 5.0: observed only by the small layers that show them (`TGHomeDownloads`, `TGHomeForms`): a download's
    // progress or a form opening no longer redraws the whole home.
    let downloads: TGDownloads
    let contacts: TGContacts
    let sharing: TGSharing
    @Environment(\.tgTheme) private var theme
    @StateObject private var router = TGHomeRouter()
    @State private var composing = false
    /// 5.1: the list's search is open: the floating button steps aside (it rode the keyboard up and vanished at the
    /// first letter).
    @State private var searchFocused = false
    /// The chat «Nuevo chat» found: pushed once its sheet has gone, so the two moves do not collide.
    @State private var found: TGChat?

    init(store: TGStore) {
        self.store = store
        chats = store.chats
        signals = store.chats.signals
        downloads = store.downloads
        contacts = store.contacts
        sharing = store.sharing
    }

    private var floating: Bool { wanted && router.atList }
    private var wanted: Bool { theme.floatingButton && signals.quiet && !searchFocused }

    var body: some View {
        TGHomeStacks(store: store, router: router, modern: true, tabs: TGTab.shown(store, theme), unread: signals.unread,
                     barHidden: signals.selecting, compose: { composing = true }) {
            TGModernChatListView(store: store, chats: chats, archive: false, path: router.listPath, searchFocused: $searchFocused,
                                 compose: { composing = true })
        } destination: { route in
            switch route {
            case .chat(let chat): TGChatRoute(store: store, chats: chats, seed: chat, modern: true)
            case .topic(let chat, let topic): TGModernChatScreen(store: store, chats: chats, seed: chat, topic: topic)
            case .comments(let chat, let post): TGModernChatScreen(store: store, chats: chats, seed: chat, comments: post)
            case .archive:
                TGModernChatListView(store: store, chats: chats, archive: true, path: router.listPath, searchFocused: .constant(false))
            case .profile(let chat, let fromChat): TGModernProfileScreen(store: store, chats: chats, seed: chat, fromChat: fromChat)
            case .contacts: TGModernContactsScreen(store: store, chats: chats)
            case .settings(let tab): TGModernSettingsScreen(store: store, tab: tab)
            case .devices: TGDevicesScreen(store: store, modern: true)
            case .stories: TGStoriesScreen(store: store, modern: true)
            case .news: TGNewsScreen(store: store, modern: true)
            case .calls: TGCallsScreen(store: store, modern: true)
            }
        } floating: {
            // Phase 3t: under the floating windows (as on Android), so it never covers a window's composer.
            // 5.1: the spring belongs to the button alone; set on the whole home, it also animated whatever changed
            // with it (the list as a search began, the push into a chat), which then lagged and wobbled.
            ZStack {
                if floating {
                    TGModernFloatingButton(systemImage: "square.and.pencil", label: store.t("Nuevo chat")) { composing = true }
                        .transition(.scale(scale: 0.6).combined(with: .opacity))
                }
            }
            // 5.1: opening a chat (or coming back) only fades it, quickly: with the spring it shrank for half a
            // second over the chat sliding in, since the button sits above the stack and does not move with the list.
            .animation(theme.reduceMotion ? nil : theme.spring, value: wanted)
            .animation(theme.reduceMotion ? nil : router.atList ? .easeOut(duration: 0.2).delay(0.15) : .easeOut(duration: 0.14),
                       value: router.atList)
        }
        .modifier(TGWindowWorkspace(store: store) { chat in router.open(chat) })
        // 4.2: the QR code screen; a person «Scan QR code» finds opens their card.
        .modifier(TGQRPresenter(store: store, modern: true) { chat in router.go(.profile(chat)) })
        // The floating windows push on the list's stack (the stacks set their own inside).
        .tgNavigation(router)
        // Phase 3w: a tapped notice opens its chat in place of what was on screen (app.js openChat).
        .onReceive(store.notices.$opening) { chat in
            guard let chat else { return }
            store.notices.opening = nil
            router.show(.chat(chat))
        }
        // Phase 3p: «Diseños» of Settings leads back to Settings in the new design.
        .onAppear { if let route = store.reopened(store.theme.design) { router.show(route) } }
        .modifier(TGHomeDownloads(store: store, downloads: downloads, modern: true))
        .modifier(TGHomeListLayer(store: store, chats: chats, modern: true, removed: router.closeBeside) { router.reset() })
        .sheet(isPresented: $composing, onDismiss: {
            if let chat = found { router.open(chat) }
            found = nil
        }) {
            TGModernNewChatSheet(store: store, chats: chats) { chat in
                // 5.1: an answer that comes after the sheet was swiped away is dropped; kept, it opened that old
                // chat (maybe of another account) the next time «New chat» was cancelled.
                guard composing else { return }
                found = chat
                composing = false
            }
            .tgFittedDetent("new-chat", fallback: 260)
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.panel))
            .presentationCornerRadius(theme.modernSheetRadius)
        }
        .modifier(TGHomeForms(store: store, chats: chats, contacts: contacts, sharing: sharing, modern: true) { router.go($0) })
        // Phase 3k: a secret chat's key and exporting a chat, over any screen; a secret chat closed there
        // takes its screens with it.
        .tgSecretExportSheets(store, modern: true) { peer in router.remove(peer: peer) }
        .tgWallpaperSheets(store, modern: true)
        // Phase 3n: Telegram's notification settings, from Settings, a chat's menu or a profile.
        .tgNotificationSheets(store, modern: true)
        // Phase 3s: the call on now over every screen, and the calls' sheets.
        .overlay { TGCallLayer(store: store, modern: true) }
        .tgCallSheets(store, modern: true) { chat in router.go(.profile(chat)) }
    }
}

/// Keep the concrete SwiftUI type and its construction stack local to one layer.
/// In optimized builds the full modifier chain exhausted the iPhone main stack
/// resolving generic metadata on first entry. The List and ForEach remain native.
@available(iOS 17.0, *)
private struct TGModernListLayer: View {
    private let render: @MainActor () -> AnyView

    init<Content: View>(_ build: @escaping @MainActor () -> Content) {
        render = { AnyView(build()) }
    }

    var body: some View { render() }
}

@available(iOS 17.0, *)
struct TGModernChatListView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let archive: Bool
    @Binding var path: [TGRoute]
    @Binding var searchFocused: Bool
    var compose: () -> Void = {}
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgHero) private var hero
    @Environment(\.tgSearchRequest) private var searchRequest
    @Environment(\.tgScrollTopRequest) private var scrollTopRequest
    /// 5.1: the first row is in sight, and the list itself (for `TGChatList.orderHeld`).
    @State private var topShown = true
    @State private var pinEdge = TGPinCoverage()
    @State private var listShown = false
    @State private var barWidth: CGFloat = 0
    @State private var editing: EditMode = .inactive
    @State private var muting: TGChat?
    /// 5.1: the chat opened from this list, lit until the list shows again and then faded, as iOS lists do.
    @State private var opened: Int64?
    /// 5.1: the folders are out of the way while a search is open (set with the theme's spring).
    @State private var foldersHidden = false
    /// 5.1: the times change at midnight (or with the clock or the time zone) without waiting for news.
    @State private var clockTick = 0
    @StateObject private var peek = TGPeekPresentation()
    @Environment(\.scenePhase) private var peekPhase
    @AppStorage(TGChatListMenuStyle.preference) private var chatListMenu: TGChatListMenuStyle = .telegraph
    @AppStorage(TGPeekFeedback.preference) private var pressFeedback = false
    private var showPressFeedback: Bool { pressFeedback && chatListMenu == .telegraph && !editingList }
    @State private var systemMenu: (chat: Int64, token: UUID, revision: Int)?
    @State private var menuFallback: TGChat?
    /// A direct swipe on «Silenciar» still uses its single-purpose system menu.
    @State private var muteMenu: (chat: Int64, token: UUID)?
    /// Phase 3j: «Clear history», «Leave» or «Delete chat», asked before it happens.
    @State private var ending: TGEnding?
    @Environment(\.layoutDirection) private var direction
    @Namespace private var tabs
    @StateObject private var folderLens = TGFolderLens()
    @Environment(\.accessibilityVoiceOverEnabled) private var folderVoiceOver
    @Environment(\.accessibilityReduceTransparency) private var reduceFolderTransparency

    @State private var storyPicker = false
    @State private var storyDeck = TGListStoryDeck()
    private var storyHeader: Bool {
        !archive && theme.presentation.headerStories && !editingList && chats.selection.isEmpty
            && !searching && !searchPresented
    }
    private var header: TGListHeader {
        TGListHeader(store: store, edit: { withAnimation(theme.spring) { editing = .active } },
                     search: { searchPresented = true }, compose: compose, camera: { storyPicker = true }, push: push)
    }
    private var editingList: Bool { !archive && editing.isEditing }

    @State private var searchRevision: Int?
    @StateObject private var history = TGChatHistory()
    @State private var searchPresented = false
    private var scope: String { archive ? "archived" : "chats" }
    private var showingHistory: Bool { searchPresented && query.isEmpty && (archive || !chats.globalFilter.active) }
    private var query: String { archive ? chats.archiveQuery : chats.query }
    /// 5.1: the archive with news, as a row over «Todos los chats» (as in Telegram), while nothing is searched or chosen.
    private var showsArchiveRow: Bool {
        !archive && chats.folder == nil && chats.archiveSummary.shown && theme.presentation.archiveRow && chats.selection.isEmpty
            && !searching
    }
    private func search(_ text: String) {
        if archive { chats.archiveQuery = text } else { chats.search(text) }
    }
    private func remember(_ value: String? = nil) {
        guard searchRevision == store.revision else { return }
        chats.rememberSearch(value ?? query, scope: scope)
    }
    /// 4.3 (punto 18): the open shared folder's chats you are not in.
    @StateObject private var unjoined = TGFolderUnjoinedModel()
    private var rows: [TGChat] { !archive && chats.globalFilter.active ? [] : chats.rows(archive: archive, search: query) }
    private var searching: Bool { (!archive && chats.globalFilter.active) || !query.trimmingCharacters(in: .whitespaces).isEmpty }

    /// The list and what belongs to it; `body` adds the bar, the search and the dialogs (one chain was too long to
    /// type-check).
    private var glassFolders: Bool {
        if #available(iOS 26.0, *) { return store.settings["advanced_features"]?["native_liquid_glass"]?.bool == true }
        return false
    }

    private var showPins: Bool { store.listOptions.pinnedBackground && !searching && !searchPresented }
    private var hasFolderStrip: Bool { !archive && !chats.folders.isEmpty && !foldersHidden }
    private var chatTable: some View {
        List {
            if !searchPresented {
                TGListSearchRow(placement: pinEdge.search, prompt: store.t("Buscar"), query: query) { searchPresented = true }
                    .tgFolderRowState(chats.reorderingFolders)
                    .background { if storyHeader { TGStoryPullProbe(motion: storyDeck.motion) } }
            }
            if !archive && (searchPresented || searching) {
                TGGlobalFilters(chats: chats)
                    .listRowInsets(EdgeInsets())
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
            }
            if showingHistory {
                TGChatSearchHistory(store: store, history: history, scope: scope, choose: { value in
                    search(value); remember(value)
                }, open: { peer in searchPresented = false; push(.chat(peer)) }, design: .modern(rowFill))
            }
            Section {
                // 5.1: one empty message: while Telegram is asked, its own section says what it found.
                if rows.isEmpty && loading && !searching && !showingHistory {
                    // 5.1: rows shaped like chats from the first frame, not an empty screen with small grey text.
                    TGChatListSkeleton(label: emptyText, modern: true)
                        .listRowInsets(EdgeInsets())
                        .listRowBackground(rowFill)
                        .listRowSeparator(.hidden)
                } else if rows.isEmpty && (archive || !chats.globalFilter.active) && !(searching && asksTelegram) && !(showingHistory && !history.isEmpty) {
                    VStack(spacing: 12) {
                        Text(emptyText)
                            .font(theme.font(.subheadline)).foregroundStyle(theme.muted)
                            .multilineTextAlignment(.center)
                        if archive && chats.archiveFailed {
                            Button(store.t("Reintentar")) { Task { await chats.loadArchived() } }
                                .font(theme.font(.subheadline, bold: true))
                                .buttonStyle(.borderless)
                        }
                    }
                    .frame(maxWidth: .infinity, minHeight: 120)
                    .listRowBackground(rowFill)
                    .listRowSeparator(.hidden)
                }
                if showsArchiveRow {
                    Button { push(.archive) } label: { TGArchiveRow(store: store, summary: chats.archiveSummary, modern: true).environment(\.tgTheme, theme.listRowTheme) }
                        .buttonStyle(TGModernRowButtonStyle(bleed: EdgeInsets(top: 0, leading: 16, bottom: 0, trailing: 14)))
                        // 5.1.1 (2): as in Telegram, swiped or held, the row hides itself; the list's menu shows it again.
                        .tgFolderRowState(chats.reorderingFolders)
                        .swipeActions(edge: .trailing, allowsFullSwipe: true) {
                            if folderMode != .folders && !chats.reorderingFolders {
                                Button { store.showArchiveRow(false) } label: { Label(store.t("Hide archived chats"), systemImage: "eye.slash") }
                                    .tint(theme.muted)
                            }
                        }
                        .contextMenu {
                            Button { store.showArchiveRow(false) } label: { Label(store.t("Hide archived chats"), systemImage: "eye.slash") }
                        }
                        .listRowBackground(showPins ? theme.pinnedFill : rowFill)
                        .background {
                            if showPins {
                                TGPinMarker(edge: pinEdge)
                                TGPinStartMarker(edge: pinEdge.start)
                            }
                        }
                        .tgChatSeparator(theme, inset: separatorStart)
                        .listRowInsets(EdgeInsets(top: 0, leading: 16, bottom: 0, trailing: 14))
                }
                let first = rows.first?.id
                ForEach(rows) { chat in
                    row(chat)
                        .tgFolderRowState(chats.reorderingFolders)
                        .background {
                            if chat.id == first && chat.pinned && showPins && !showsArchiveRow {
                                TGPinStartMarker(edge: pinEdge.start)
                            }
                        }
                        .onAppear { if chat.id == first { topShown = true; syncHold() } }
                        .onDisappear { if chat.id == first { topShown = false; syncHold() } }
                }
                .onMove(perform: move)
            } header: {
                VStack(alignment: .leading, spacing: 4) {
                    // 5.1: the folders go as soon as the search opens and come back when it closes; gone at the first
                    // letter (and back when the field emptied), they made the list jump while typing.
                    if hasFolderStrip {
                        folderTabs.transition(.opacity)
                    }
                }
                .background {
                    if !glassFolders {
                        TGListSurface(edge: pinEdge, base: theme.picture.isEmpty ? theme.backgroundStyle : AnyShapeStyle(Color.clear), pins: showPins)
                    } else if hasFolderStrip && theme.presentation.telegramBlur {
                        // Draw *behind* the sticky controls. The fade reaches 8 pt
                        // beyond the tabs when the search field has collapsed.
                        GeometryReader { layout in
                            TGListFade(edge: pinEdge, pins: showPins).frame(height: layout.size.height + 8)
                        }
                    }
                }
                // 5.1: another folder starts at its top, not at the place the last one was scrolled to.
                .background(TGScrollToTop(value: chats.folder, swipe: folderLens))
                // 5.1: «Chats» touched again: back to the top, gliding.
                .background(TGScrollToTop(value: scrollTopRequest, animated: !theme.reduceMotion))
                .listRowInsets(EdgeInsets())
            }
            if !archive && !searching {
                TGFolderUnjoined(store: store, chats: chats, model: unjoined, modern: true) { path.append(.chat($0.chat)) }
                    .tgFolderRowState(chats.reorderingFolders)
            }
            if asksTelegram { globalResults }
        }
    }

    private var listSurface: some View {
        TGModernListLayer { self.chatTable }
        // 5.1: the archive refreshes the archive (it refreshed the main list under it).
        .modifier(TGListStoryRefresh(deck: storyDeck, available: !archive, enabled: storyHeader, store: store, picker: $storyPicker) {
            if archive { await chats.loadArchived() } else { await chats.refresh() }
        })
        .task(id: archive ? nil : TGFolderUnjoinedModel.Key(folder: chats.folder, revision: store.revision,
            shared: chats.folders.contains { $0.shared && $0.id == chats.folder })) {
            if !archive { await unjoined.load(store, chats: chats) }
        }
        .listStyle(.plain)
        .listSectionSpacing(0)
        .scrollContentBackground(.hidden)
        .background(alignment: .top) { if showPins { TGPinUnderlay(edge: pinEdge.start) } }
        .background { if showPins { TGListBarUnderlay(edge: pinEdge) } }
        .background { ZStack { theme.backdrop; TGBackdrop(store: store) }.ignoresSafeArea() }
        .coordinateSpace(name: TGPinMarker.space)
        .overlay(alignment: .top) {
            if showPins || theme.presentation.telegramBlur {
                TGListTopSurface(edge: pinEdge, pins: showPins, folders: hasFolderStrip && glassFolders, search: !searchPresented)
            }
        }
    }

    private var listBody: some View {
        TGModernListLayer { self.listSurface }
        .environment(\.editMode, $editing)
        // The default List minimum (44 pt) would silently override a 70% row (39 pt).
        .environment(\.defaultMinListRowHeight, 1)
        // A new folder replaces the rows at once; only a chat moving within the same folder animates.
        .transaction(value: chats.folder) { $0.animation = nil }
        // The first rows (launch, another account, the lock opening) appear in place instead of springing in.
        .transaction(value: rows.isEmpty) { $0.animation = nil }
        .animation(theme.spring, value: chats.orderRevision)
        // 5.1: the floating button never hides the last row (Clásico keeps the same room at its end).
        .contentMargins(.bottom, theme.floatingButton && !archive ? 78 : 0, for: .scrollContent)
        // 5.1: the selection's commands stay at the foot of the screen while the list scrolls (as a row of the list
        // they scrolled away with it).
        .safeAreaInset(edge: .bottom, spacing: 0) {
            if !chats.selection.isEmpty {
                TGChatSelectionBar(store: store, chats: chats, visible: rows, modern: true)
                    .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        .animation(theme.spring, value: chats.selection.isEmpty)
    }

    private var listNavigation: some View {
        TGModernListLayer { self.listBody }
        .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { barWidth = $0 }
        .navigationBarTitleDisplayMode(.inline)
        .toolbar { toolbar }
        .modifier(TGListNavigationSurface(theme: theme, pins: store.listOptions.pinnedBackground))
        .tint(theme.controlStrong)
        .toolbar(searchPresented ? .hidden : .visible, for: .navigationBar)
        .safeAreaInset(edge: .top, spacing: 0) {
            if searchPresented {
                TGListSearchField(prompt: store.t("Buscar"), query: Binding(get: { query }, set: search),
                                  submit: { remember() }, cancel: {
                                      remember()
                                      search("")
                                      if !archive { chats.filterGlobal(TGGlobalFilter()) }
                                      searchPresented = false
                                  })
                    .frame(height: 54)
                    .padding(.horizontal, 8)
                    .background(theme.backgroundStyle, ignoresSafeAreaEdges: .top)
            }
        }
    }

    private var listSearch: some View {
        TGModernListLayer { self.listNavigation }
        .onChange(of: searchPresented) { _, isPresented in
            if isPresented { searchRevision = store.revision } else { remember(); searchRevision = nil }
            if !archive, searchFocused != isPresented { searchFocused = isPresented }
            hideFolders()
        }
        .onChange(of: searching) { hideFolders() }
        .onChange(of: searchRequest) { if !archive { searchPresented = true } }
        .onAppear {
            if foldersHidden != (searchPresented || searching) { foldersHidden = searchPresented || searching }
            // 5.1: ⌘F that opened the tab built this list: the request came before it could watch for it.
            if !archive, searchRequest.fresh { searchPresented = true }
            listShown = true
            syncHold()
        }
        // 5.1: back from the chat: its row fades out once the list is really back (a back swipe given up halfway
        // returns to the chat with the row still lit).
        .background(TGAppearWatch {
            if opened != nil { withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.3).delay(0.15)) { opened = nil } }
        }.frame(width: 0, height: 0).accessibilityHidden(true))
        .onChange(of: openChat) { if opened != nil { opened = nil } }
        // 5.1: ⌥↑/⌥↓ change the chat on top: that one is lit on the way back, not the first one opened.
        .onChange(of: path) { if case .chat(let chat) = path.last, opened != nil, opened != chat.id { opened = chat.id } }
    }

    private var listLifecycle: some View {
        TGModernListLayer { self.listSearch }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.significantTimeChangeNotification)) { _ in
            TGChatTime.reset()
            clockTick &+= 1
        }
        .background {
            if !archive {
                TGListStoryPicker(store: store, presented: $storyPicker, deck: storyDeck, showHeader: storyHeader,
                                  openRoute: push).id(store.revision)
            }
        }
        .onChange(of: store.revision) { storyPicker = false; systemMenu = nil; menuFallback = nil }
        .onChange(of: chatListMenu) { systemMenu = nil; menuFallback = nil }
        .task(id: showingHistory ? store.revision : nil) { await history.load(store, scope: scope, active: showingHistory) }
        .task { if archive { await chats.loadArchived() } }
        // 5.1: the archive is only forgotten when it leaves the path. Opening one of its chats covers it, and
        // emptying it then made the way back show «Cargando…» and lose the scroll position.
        .onDisappear {
            guard !peek.blocking else { return }
            chats.selection.removeAll()
            listShown = false
            syncHold()
            if !archive, searchFocused { searchFocused = false }
            if archive, !path.contains(where: { if case .archive = $0 { true } else { false } }) {
                chats.closeArchive()
            }
        }
    }

    var body: some View {
        TGModernListLayer { self.listLifecycle }
        .fullScreenCover(item: $peek.request, onDismiss: { peek.finished(store, chats: chats) }) { target in
            TGChatPeekOverlay(store: store, chats: chats, presentation: peek, target: target) { chat in
                menu(chat, nested: true)
            }
        }
        .onChange(of: peekPhase) { _, phase in
            if phase == .background { peek.cancel() }
        }
        .confirmationDialog(menuFallback?.name ?? "",
                            isPresented: Binding(get: { menuFallback != nil }, set: { if !$0 { menuFallback = nil } }),
                            titleVisibility: .visible, presenting: menuFallback) { chat in
            menu(chat)
        }
        // Only where the row's own menu cannot open (before iOS 17.4).
        .confirmationDialog(muting.map { store.t("Silenciar") + ": " + $0.name } ?? "",
                            isPresented: Binding(get: { muting != nil }, set: { if !$0 { muting = nil } }),
                            titleVisibility: .visible, presenting: muting) { chat in
            muteDurations(chat)
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .tgEndingQuestion(store, $ending, modern: true)
    }

    /// 5.1: the main list holds its order while its first row is out of sight (see `TGChatList.orderHeld`).
    private func syncHold() {
        guard !archive else { return }
        let held = listShown && !topShown
        if chats.orderHeld != held { chats.orderHeld = held }
    }

    /// 5.1: a chat opened from the list. Only from the list itself: a second tap while the first chat slides in pushed
    /// another one over it (and back led to the first).
    private func push(_ route: TGRoute) {
        guard path.isEmpty || archive && path.count == 1 else { return }
        path.append(route)
    }

    /// 5.1: a message Telegram found: its chat opens at that message.
    private func open(_ item: TGFoundMessage, as chat: TGChat) {
        guard path.isEmpty || archive && path.count == 1 else { return }
        remember()
        if item.message != 0 {
            let conversation = store.conversation
            Task { await conversation.jumpWhenOpen(item.peer, item.message, topicID: item.topicID) }
        }
        if let root = item.topicID {
            path.append(.topic(chat, TGForumTopic(id: root, title: chat.name)))
            return
        }
        path.append(.chat(chat))
    }

    private func hideFolders() {
        let hidden = searchPresented || searching
        guard hidden != foldersHidden else { return }
        withAnimation(theme.spring) { foldersHidden = hidden }
    }

    /// Telegram is asked as well: it says what it found (or that it found nothing) below.
    private var asksTelegram: Bool { !archive && chats.globalFilter.accepts(chats.query) }

    /// 5.1: what an empty list says: what is happening (loading, offline, a failed archive) or why it is empty.
    private var emptyText: String {
        if loading { return store.t("Cargando...") }
        if archive && chats.archiveFailed { return store.t(store.connection == "offline" ? "Sin conexion" : "Error") }
        if searching { return store.t("Sin resultados.") }
        if !archive && !chats.loaded && store.connection == "offline" { return store.t("Sin conexion") }
        return store.t("No hay chats.")
    }

    @ViewBuilder
    private func muteDurations(_ chat: TGChat) -> some View {
        ForEach([("For 1 hour", 3600), ("For 8 hours", 8 * 3600), ("For 1 day", 86400), ("For 7 days", 7 * 86400)], id: \.1) { item in
            TGPeekButton { Task { await chats.mute(chat, true, duration: item.1) } } label: { Text(store.t(item.0)) }
        }
        TGPeekButton { Task { await chats.mute(chat, true) } } label: { Text(store.t("Forever")) }
    }

    private var loading: Bool {
        archive ? chats.archived == nil && !chats.archiveFailed : !chats.loaded && store.connection != "offline"
    }

    /// Rows over the background picture show it; otherwise they carry the palette's background.
    @Environment(\.tgOpenChat) private var openChat
    // Let the one backdrop span all rows, never repeat a gradient per cell.
    private var rowFill: Color { theme.picture.isEmpty && !theme.hasBackgroundGradient ? theme.background : .clear }

    // MARK: rows

    /// Only one long-press recognizer should own the row. Both presentations
    /// use the same commands and the same read-only transcript.
    @ViewBuilder
    private func chatMenuRow<Content: View>(_ content: Content, chat: TGChat) -> some View {
        if chatListMenu == .system {
            content.contextMenu {
                if !editingList { TGDeferred { menu(chat, nested: true) } }
            } preview: {
                TGReadOnlyChatPeek(store: store, chat: chat)
            }
            .menuOrder(theme.presentation.menuCSV["menu_chat"] == nil ? .automatic : .fixed)
        } else {
            content.modifier(TGPeekGesture(feedback: showPressFeedback, glass: glassFolders) { if !editingList { peek.show(chat, in: store) } })
                .background { TGPeekAnchor(presentation: peek, peer: chat.id).allowsHitTesting(false) }
        }
    }

    /// A fallback avatar contains text too, so UIKit's first-text heuristic chose its initials.
    /// Always measure the avatar column, including the space for selection if it is active.
    private var separatorStart: CGFloat {
        let look = theme.presentation
        if look.separatorInset > 0 || !look.listAvatars { return look.separatorInset }
        return theme.listAvatar(modern: true) + (TGTheme.telegramAvatarGap * look.listScale).rounded()
    }

    private func row(_ chat: TGChat) -> some View {
        // The finger's direction on screen; in right-to-left layouts the leading edge is the right.
        let rtl = direction == .rightToLeft
        let leading = rtl ? theme.swipeLeft : theme.swipeRight
        let trailing = rtl ? theme.swipeRight : theme.swipeLeft
        // 5.1.1: «Tamaño de los chats»; the normal size is Telegram's: a low row with the name and two lines.
        let room = theme.listPadding(modern: true)
        let pinned = showPins && chat.pinned
        let fill = pinned ? theme.pinnedFill : rowFill
        let insets = EdgeInsets(top: room, leading: 16, bottom: room, trailing: 14)
        let button = Button {
            guard !peek.blocking else { return }
            if editingList || !chats.selection.isEmpty { chats.toggleSelection(chat.id) }
            else if path.isEmpty || archive && path.count == 1 { remember(); opened = chat.id; path.append(.chat(chat)) }
        } label: {
            HStack {
                if editingList || !chats.selection.isEmpty {
                    Image(systemName: chats.selection.contains(chat.id) ? "checkmark.circle.fill" : "circle")
                        .transition(.move(edge: .leading).combined(with: .opacity))
                }
                TGModernChatRow(store: store, looks: store.rowLooks &+ clockTick, chat: chat, typing: chats.isTyping(chat.id),
                                doing: chats.activity(chat.id, store.t), tags: theme.folderTags ? chats.tags(chat.id) : [],
                                ring: openChat == chat.id || opened == chat.id ? theme.selected : fill)
                    // 5.1.1: the text fits the size and the lines chosen.
                    .environment(\.tgTheme, theme.listRowTheme)
            }
        }
        .contentShape(Rectangle())
        return chatMenuRow(button, chat: chat)
        .padding(.trailing, chat.botHasMainApp && !editing.isEditing && chats.selection.isEmpty ? 80 : 0)
        .overlay(alignment: .leading) {
            if !archive && theme.presentation.listAvatars && !editingList && chats.selection.isEmpty {
                TGListStoryRing(deck: storyDeck, chat: chat, modern: true)
            }
        }
        .overlay(alignment: .trailing) {
            if chat.botHasMainApp && !editing.isEditing && chats.selection.isEmpty {
                TGOpenBotApp(store: store, peer: chat.id, name: chat.name)
            }
        }
        .overlay {
            if let muteMenu, muteMenu.chat == chat.id {
                Menu {
                    muteDurations(chat)
                } label: {
                    TGMenuOpener(token: muteMenu.token) { muting = chat }
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
                .allowsHitTesting(false)
                .accessibilityHidden(true)
            } else if let systemMenu, systemMenu.chat == chat.id, systemMenu.revision == store.revision,
                      chatListMenu == .system {
                Menu {
                    menu(chat, nested: true)
                } label: {
                    TGMenuOpener(token: systemMenu.token) {
                        guard self.systemMenu?.token == systemMenu.token,
                              systemMenu.revision == store.revision, !store.locked else { return }
                        menuFallback = chat
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
                .allowsHitTesting(false)
                .accessibilityHidden(true)
                .onDisappear {
                    if self.systemMenu?.token == systemMenu.token { self.systemMenu = nil }
                }
            }
        }
        .opacity(peek.lifted == chat.id && peek.request != nil ? 0 : 1)
        .accessibilityAddTraits(chats.selection.contains(chat.id) ? .isSelected : [])
        // 5.1: pressed, opened beside the list or just opened: the same full-width colour (the press was a rounded
        // card inside the row's margins, the open chat the whole row).
        .buttonStyle(TGModernRowButtonStyle(bleed: insets, customPress: showPressFeedback))
        .listRowBackground(openChat == chat.id || opened == chat.id ? theme.selected : fill)
        .background { if pinned { TGPinMarker(edge: pinEdge) } }
        .tgChatSeparator(theme, inset: separatorStart, bottom: room)
        .listRowInsets(insets)
        .moveDisabled(!chat.pinned || searching)
        .swipeActions(edge: .leading, allowsFullSwipe: true) { swipe(leading, chat) }
        .swipeActions(edge: .trailing, allowsFullSwipe: true) { swipe(trailing, chat) }
        // 5.0: built when VoiceOver or the menu asks, not with every redraw of every row.
        .accessibilityActions { TGDeferred { menu(chat) } }
    }

    /// One of the two swipe actions of Personalization («Al deslizar un chat hacia la derecha /
    /// izquierda»), with Moderno's icon and colour for it.
    @ViewBuilder
    private func swipe(_ action: String, _ chat: TGChat) -> some View {
        if action != "none" && !editing.isEditing && folderMode != .folders && !chats.reorderingFolders {
            switch action {
            case "read":
                Button { TGHaptics.tap(); Task { chat.hasUnread ? await chats.markRead(chat) : await chats.markUnread(chat) } } label: {
                    Label(store.t(chat.hasUnread ? "Marcar como leido" : "Marcar como no leido"),
                          systemImage: chat.hasUnread ? "envelope.open.fill" : "envelope.badge.fill")
                }
                .tint(.blue)
            case "pin":
                Button { TGHaptics.tap(); Task { await chats.pin(chat, !chat.pinned) } } label: {
                    Label(store.t(chat.pinned ? "Desfijar" : "Fijar"), systemImage: chat.pinned ? "pin.slash.fill" : "pin.fill")
                }
                .tint(.orange)
            case "archive":
                Button { TGHaptics.tap(); Task { await chats.archive(chat, !chat.archived) } } label: {
                    Label(store.t(chat.archived ? "Desarchivar" : "Archivar"),
                          systemImage: chat.archived ? "tray.and.arrow.up.fill" : "archivebox.fill")
                }
                .tint(.gray)
            case "mute":
                Button {
                    TGHaptics.tap()
                    systemMenu = nil
                    if chat.muted { Task { await chats.mute(chat, false) } } else { muteMenu = (chat.id, UUID()) }
                } label: {
                    Label(store.t(chat.muted ? "Activar sonido" : "Silenciar"), systemImage: chat.muted ? "bell.fill" : "bell.slash.fill")
                }
                .tint(.indigo)
            case "folders":
                Button { TGHaptics.tap(); chats.present(chats.request(.folders, peers: [chat.id])) } label: {
                    Label(store.t("Add to folder"), systemImage: "folder.badge.plus")
                }
                .tint(.teal)
            case "profile":
                Button { TGHaptics.tap(); hero?.mark(chat.id); path.append(.profile(chat)) } label: {
                    Label(store.t("Profile"), systemImage: "person.crop.circle.fill")
                }
                .tint(theme.strong)
            default:  // menu; folders: the chat's actions have «Add to folder», as in Clásico
                if chatListMenu == .system {
                    Button {
                        muteMenu = nil
                        systemMenu = (chat.id, UUID(), store.revision)
                    } label: {
                        Label(store.t("Menú del chat"), systemImage: "ellipsis.circle.fill")
                    }
                    .tint(theme.selected)
                } else {
                    Button { peek.show(chat, in: store) } label: {
                        Label(store.t("Menú del chat"), systemImage: "ellipsis.circle.fill")
                    }
                    .tint(theme.selected)
                }
            }
        }
    }

    /// `nested`: a real menu, where «Silenciar» opens its durations as a submenu (5.0.1, as the HIG prefers to a
    /// second dialog); a confirmation dialog or the accessibility actions can't nest and keep the dialog.
    @ViewBuilder
    private func menu(_ chat: TGChat, nested: Bool = false) -> some View {
        let layout = theme.menuOrder(.chat)
        let tools = rowTools(chat)
        let pinned = chat.pinned && !searching ? Array(chats.rows(archive: chat.archived).prefix { $0.pinned }) : []
        ForEach(layout.visible, id: \.self) { id in
            switch id {
            case "select":
                TGPeekButton { chats.toggleSelection(chat.id) } label: { Label(store.t("Select"), systemImage: "checkmark.circle") }
            case "folder", "tv", "tv_disconnect":
                TGModernChatActions(store: store, chats: chats, chat: chat, only: id)
            case "open":
                TGPeekButton { remember(); path.append(.chat(chat)) } label: { Label(store.t("Abrir chat"), systemImage: "bubble.left.and.bubble.right") }
            case "preview":
                // 4.3: Web's «Vista previa»: the chat opens without marking it as read.
                TGPeekButton {
                    remember(); store.conversation.previewNext = chat.id; path.append(.chat(chat))
                } label: { Label(store.t("Preview"), systemImage: "eye") }
            case "scheduled":
                // 4.3: the chat's messages for later, over the chat once it is open.
                if chat.kind != "secret" {
                    TGPeekButton {
                        remember(); store.conversation.scheduledNext = chat.id; path.append(.chat(chat))
                    } label: { Label(store.t("Scheduled messages"), systemImage: "clock") }
                }
            case "read":
                TGPeekButton { Task { chat.hasUnread ? await chats.markRead(chat) : await chats.markUnread(chat) } } label: {
                    Label(store.t(chat.hasUnread ? "Marcar como leido" : "Marcar como no leido"),
                          systemImage: chat.hasUnread ? "envelope.open" : "envelope.badge")
                }
            case "pin":
                TGPeekButton { Task { await chats.pin(chat, !chat.pinned) } } label: {
                    Label(store.t(chat.pinned ? "Desfijar" : "Fijar"), systemImage: chat.pinned ? "pin.slash" : "pin")
                }
            case "mute":
                if nested && !chat.muted {
                    Menu { muteDurations(chat) } label: { Label(store.t("Silenciar"), systemImage: "bell.slash") }
                } else {
                    TGPeekButton { muteOrUnmute(chat) } label: {
                        Label(store.t(chat.muted ? "Activar sonido" : "Silenciar"), systemImage: chat.muted ? "bell" : "bell.slash")
                    }
                }
            case "archive":
                TGPeekButton { Task { await chats.archive(chat, !chat.archived) } } label: {
                    Label(store.t(chat.archived ? "Desarchivar" : "Archivar"), systemImage: chat.archived ? "tray.and.arrow.up" : "archivebox")
                }
            case "move_up" where chat.pinned && !searching:
                if !layout.custom { Divider() }
                if pinned.first?.id != chat.id {
                    TGPeekButton { Task { await chats.movePin(chat, by: -1) } } label: { Label(store.t("Move pin up"), systemImage: "arrow.up") }
                }
            case "move_down" where chat.pinned && !searching:
                if pinned.last?.id != chat.id {
                    TGPeekButton { Task { await chats.movePin(chat, by: 1) } } label: { Label(store.t("Move pin down"), systemImage: "arrow.down") }
                }
            default:
                rowTool(id, chat: chat, tools: tools, grouped: !layout.custom)
            }
        }
    }

    private func rowTools(_ chat: TGChat) -> [TGChatTool] {
        store.chatTools(chat) { started in path.append(.chat(started)) }
    }

    @ViewBuilder private func rowTool(_ id: String, chat: TGChat, tools: [TGChatTool], grouped: Bool) -> some View {
        if let tool = tools.first(where: { $0.menuID == id }) {
            if grouped && id == tools.first?.menuID { Divider() }
            TGPeekButton { Task { await tool.work() } } label: { Label(tool.title(modern: true), systemImage: tool.symbol) }
        } else if (id == "delete" || id == "clear"), let item = store.endings(chat).first(where: { $0.ending.clear == (id == "clear") }) {
            if grouped && id == "clear" { Divider() }
            TGPeekButton(role: .destructive) { ending = item.ending } label: {
                Label(item.label, systemImage: item.ending.clear ? "trash" : "rectangle.portrait.and.arrow.right")
            }
        }
    }

    private func muteOrUnmute(_ chat: TGChat) {
        if chat.muted { Task { await chats.mute(chat, false) } } else { muting = chat }
    }

    /// A pinned row dropped elsewhere: as many places as it moved, kept among the pinned ones.
    private func move(from source: IndexSet, to destination: Int) {
        let list = rows
        guard let index = source.first, list.indices.contains(index), list[index].pinned else { return }
        let pinned = list.prefix { $0.pinned }.count
        let target = min(max(destination > index ? destination - 1 : destination, 0), pinned - 1)
        guard target != index else { return }
        TGHaptics.tap()
        Task { await chats.movePin(list[index], by: target - index) }
    }

    // MARK: folders and search

    private var folderMode: TGFolderSwipeMode {
        if archive || chats.folders.isEmpty || searching { return .actions }
        return TGFolderSwipeMode(rawValue: theme.presentation.chatSwipeMode) ?? .actions
    }

    private var folderEditing: Bool { !archive && (chats.reorderingFolders || chats.showingUnread) }

    private func finishFolderEditing() {
        if chats.reorderingFolders { Task { await chats.saveFolderOrder() } }
        else { chats.showingUnread = false }
    }

    private var pageEnabled: Bool {
        listShown && path.isEmpty && !editing.isEditing && !chats.reorderingFolders
            && chats.selection.isEmpty && !archive && !store.locked && !searching
            && !searchPresented && !peek.blocking && menuFallback == nil && muting == nil && systemMenu == nil
    }

    private var nativeFolderControl: Bool {
        glassFolders && pageEnabled && !theme.reduceMotion && !reduceFolderTransparency && !folderVoiceOver
    }

    private var folderTabs: some View {
        ScrollViewReader { reader in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: glassFolders ? 0 : 18) {
                    ForEach(chats.folderTabIDs, id: \.self) { key in
                        tab(key == 0 ? nil : key, key == 0 ? store.t("Todos los chats")
                            : chats.folders.first(where: { $0.id == key })?.title ?? "")
                    }
                }
                .padding(.horizontal, glassFolders ? 3 : 16)
                .padding(.vertical, glassFolders ? 3 : 0)
                .backgroundPreferenceValue(TGFolderSlot.self) { slots in
                    if #available(iOS 26.0, *), nativeFolderControl {
                        GeometryReader { proxy in
                            TGFolderGlass(lens: folderLens, chats: chats, ids: chats.folderTabIDs,
                                          frames: slots.mapValues { proxy[$0] }, selected: chats.folder ?? 0,
                                          threshold: theme.presentation.gestures.drag(2), spring: theme.spring,
                                          color: UIColor(theme.background).withAlphaComponent(0.55),
                                          rtl: direction == .rightToLeft)
                                .accessibilityHidden(true)
                                .contextMenu { TGFolderTabActions(store: store, chats: chats, id: chats.folder ?? 0) }
                        }
                    }
                }
            }
            .onChange(of: chats.folder, initial: true) { previous, id in
                if folderLens.consumeCentre(id ?? 0) { return }
                withAnimation(previous == id || theme.reduceMotion ? nil : theme.spring) {
                    reader.scrollTo(id ?? -1, anchor: .center)
                }
            }
        }
        .tgFolderTabEditor(store: store, chats: chats, modern: true)
        .padding(.vertical, glassFolders ? 0 : 6)
        .modifier(TGFolderPill(enabled: glassFolders) { EmptyView() })
        // Measure the entire stationary header, including the capsule's
        // inner and outer padding. The page snapshot starts BELOW this box.
        .background {
            if folderMode != .actions {
                TGFolderPaging(store: store, chats: chats, theme: theme, modern: true, openChat: openChat,
                               storyDeck: storyDeck, mode: folderMode, rtl: direction == .rightToLeft, enabled: pageEnabled, lens: folderLens)
            }
        }
        .listRowInsets(EdgeInsets())
        // The list drops the folder change's animation for its rows; the underline still slides.
        .transaction(value: chats.folder) { $0.animation = theme.spring }
    }

    private func tab(_ id: Int64?, _ title: String) -> some View {
        let on = chats.folder == id
        let folder = chats.folders.first { $0.id == id }
        return Group {
            VStack(spacing: 5) {
                HStack(spacing: 5) {
                    TGInlineLabel(store: store, text: title, emoji: folder?.emoji ?? [])
                        .font(theme.font(.subheadline, bold: on))
                        .foregroundStyle(glassFolders ? theme.textStyle : (on ? theme.titleStyle : theme.secondaryStyle))
                        .tgReservingWidth(of: TGInlineLabel(store: store, text: title, emoji: folder?.emoji ?? [])
                            .font(theme.font(.subheadline, bold: true)))
                    if !chats.reorderingFolders, let folder { TGFolderCount(unread: chats.unread(in: folder), active: on || chats.hasUnmutedUnread(in: folder), modern: true) }
                }
                .padding(.horizontal, glassFolders ? 15 : 0)
                .frame(minHeight: glassFolders ? 34 : 0)
                .anchorPreference(key: TGFolderSlot.self, value: .bounds) { [id ?? 0: $0] }
                .background {
                    if glassFolders && !nativeFolderControl && on {
                        Capsule().fill(theme.background.opacity(0.55))
                            .matchedGeometryEffect(id: "selectedFolder", in: tabs)
                    }
                }
                if !glassFolders {
                    ZStack {
                        Capsule().fill(.clear).frame(height: 3)
                        if on { Capsule().fill(theme.accentFill(theme.strong)).frame(height: 3).matchedGeometryEffect(id: "underline", in: tabs) }
                    }
                }
            }
            .fixedSize()
        }
        .tgFolderTabMenu(store: store, chats: chats, id: id)
        .allowsHitTesting(!nativeFolderControl || !on)
        .buttonStyle(.plain)
        .accessibilityAddTraits(on ? [.isSelected] : [])
        .id(id ?? -1)
    }

    @ViewBuilder
    private var globalResults: some View {
        Section {
            if let found = chats.global {
                // 5.1: chats already listed above are not listed again; the rows they open are the list's own.
                let others = chats.globalChats(found, shown: rows)
                if found.failed {
                    Text(store.t(store.connection == "offline" ? "Sin conexion" : "Search failed."))
                        .font(theme.font(.subheadline)).foregroundStyle(theme.muted)
                        .listRowBackground(rowFill)
                } else if others.isEmpty && found.messages.isEmpty {
                    Text(store.t("Sin resultados.")).font(theme.font(.subheadline)).foregroundStyle(theme.muted)
                        .listRowBackground(rowFill)
                }
                Group {
                    ForEach(others) { chat in
                        Button { remember(); push(.chat(chat)) } label: {
                            TGModernChatRow(store: store, looks: store.rowLooks &+ clockTick, chat: chat, typing: false, compact: true)
                        }
                        .buttonStyle(TGModernRowButtonStyle())
                        .listRowBackground(rowFill)
                    }
                    ForEach(found.messages) { item in
                        let chat = chats.row(for: item)
                        Button { open(item, as: chat) } label: {
                            TGModernChatRow(store: store, looks: store.rowLooks &+ clockTick, chat: chat, typing: false)
                        }
                        .buttonStyle(TGModernRowButtonStyle())
                        .listRowBackground(rowFill)
                    }
                }
                // 5.1: the answer for the last words stays, dimmed, until the new one comes.
                .opacity(chats.searching ? 0.45 : 1)
                .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.2), value: chats.searching)
                TGGlobalNext(chats: chats, page: found).listRowBackground(rowFill)
            } else {
                ProgressView().tint(theme.muted).frame(maxWidth: .infinity).listRowBackground(rowFill)
            }
        } header: {
            Text(store.t("Search in Telegram")).font(theme.font(.footnote, bold: true)).foregroundStyle(theme.muted)
        }
    }

    // MARK: bar

    private var centred: Bool { theme.presentation.headerAlignment == "center" }

    // UIKit can initially propose an icon-sized slot to a leading toolbar item.
    // Ask for the label's natural width, capped by this column's real space so
    // a long custom title cannot push the controls out of a split view.
    private var leadingTitleLimit: CGFloat {
        let custom = !archive && !editingList && chats.selection.isEmpty
        let leading = archive ? 60 : (custom && !header.left.isEmpty ? 80 : 0)
        let limit = header.primaryCompose ? 1 : 2
        let right = custom ? header.right.count : 0
        let actions = (right > limit ? 1 : right) + (archive ? 0 : (header.primaryCompose ? 2 : 1))
        let editingWidth = editingList || !chats.selection.isEmpty || (archive && canReorder) ? 80 : 0
        let controls = CGFloat(leading + actions * 50 + editingWidth)
        return max(44, (barWidth > 0 ? barWidth : 320) - controls - 64)
    }

    /// Pinned chats can be put in another order (not while searching).
    private var canReorder: Bool { rows.contains(where: \.pinned) && !searching }

    private func toggleEditing() {
        withAnimation(theme.spring) {
            if editingList { chats.selection.removeAll() }
            editing = editing.isEditing ? .inactive : .active
        }
    }

    /// The list's title («List title», «Title colour», «Title weight», «Header size») over the
    /// connection, or «En linea» when «Show online status» is on.
    private var heading: some View {
        // 5.1: the bar's height never follows the connection. With «En linea» the line under the title is always
        // there and says «Conectando...» when it must; without it the title itself says so for a moment, as in
        // Telegram (a line that came and went made the title jump).
        let connecting = store.connection != "online" && !store.connection.isEmpty
        let subtitle = theme.presentation.showOnline && !archive
        let reconnecting = connecting && !subtitle
        let title = reconnecting ? store.t("Conectando...") : archive ? store.t("Archivados") : store.listHeading(theme)
        return VStack(alignment: centred ? .center : .leading, spacing: 1) {
            HStack(spacing: 5) {
                if storyHeader && !reconnecting {
                    TGCompactStories(deck: storyDeck, motion: storyDeck.motion, store: store)
                }
                TGInlineLabel(store: store, text: title, status: archive || reconnecting ? nil : store.listHeadingStatus(theme),
                              account: store.account)
                    .font(theme.presentation.headerFontSize > 0 ? theme.titleFont : theme.font(.headline))
                    .fontWeight(TGTheme.weight(theme.presentation.titleWeight))
                    .foregroundStyle(theme.titleStyle)
                    .lineLimit(1)
                    .truncationMode(.tail)
                    .minimumScaleFactor(0.82)
                    .layoutPriority(1)
                    .contentTransition(.opacity)
            }
            if subtitle {
                Text(store.t(connecting ? "Conectando..." : "En linea")).font(theme.font(.caption)).foregroundStyle(theme.secondaryStyle)
                    .lineLimit(1)
                    .contentTransition(.opacity)
            }
        }
        .animation(theme.reduceMotion ? nil : .easeInOut(duration: 0.2), value: connecting)
        .frame(maxWidth: centred ? nil : leadingTitleLimit, alignment: centred ? .center : .leading)
        .fixedSize(horizontal: !centred, vertical: true)
        .accessibilityAddTraits(.isHeader)
    }

    @ToolbarContentBuilder
    private var toolbar: some ToolbarContent {
        // «Header alignment»: centred in the bar, or at its start, on the same line as «Edit» and
        // before it, without a glass capsule of its own.
        if folderEditing {
            ToolbarItem(placement: .topBarLeading) {
                Button(store.t("Listo"), action: finishFolderEditing).disabled(chats.savingFolderOrder)
            }
        } else if !archive && !editingList && chats.selection.isEmpty && !header.left.isEmpty {
            ToolbarItemGroup(placement: .topBarLeading) { TGHeaderButtons(header: header, leading: true) }
        }
        if centred {
            ToolbarItem(placement: .principal) { heading }
        } else if #available(iOS 26, *) {
            ToolbarItem(placement: .topBarLeading) { heading.padding(.horizontal, 4) }
                .sharedBackgroundVisibility(.hidden)
        } else {
            ToolbarItem(placement: .topBarLeading) { heading }
        }
        // «Editar» (moving the pinned chats) lives in «⋯»; while it lasts, «Listo» ends it. The
        // archive has no «⋯», so there it is a button of its own.
        if !chats.selection.isEmpty && !editing.isEditing {
            // 5.1: a way out of the selection other than unticking every chat.
            ToolbarItem(placement: .topBarTrailing) {
                Button(store.t("Listo")) { withAnimation(theme.spring) { chats.selection.removeAll() } }
                    .font(theme.font(.body, bold: true))
            }
        } else if editing.isEditing || (archive && canReorder) {
            ToolbarItem(placement: .topBarTrailing) {
                Button(store.t(editing.isEditing ? "Listo" : "Editar")) { toggleEditing() }
                    .font(theme.font(.body, bold: editing.isEditing))
            }
        }
        if !chats.reorderingFolders && !archive && !editingList && chats.selection.isEmpty && !header.right.isEmpty {
            ToolbarItemGroup(placement: .topBarTrailing) {
                TGHeaderButtons(header: header, leading: false, limit: header.primaryCompose ? 1 : 2)
            }
        }
        if !chats.reorderingFolders && !archive && header.primaryCompose {
            ToolbarItem(placement: .topBarTrailing) {
                Button { compose() } label: { Image(systemName: "square.and.pencil").accessibilityLabel(store.t("Nuevo chat")) }
            }
        }
        if !chats.reorderingFolders && !archive {
            ToolbarItem(placement: .topBarTrailing) {
                Menu {
                    listMenu
                } label: {
                    Image(systemName: "ellipsis.circle").accessibilityLabel(store.t("More options"))
                }
                .menuOrder(theme.presentation.menuCSV["menu_chats"] == nil ? .automatic : .fixed)
            }
        }
    }

    @ViewBuilder private var listMenu: some View {
        let tabs = TGTab.shown(store, theme)
        let layout = theme.menuOrder(.chats)
        ForEach(layout.visible, id: \.self) { id in
            switch id {
            case "new_chat":
                if !theme.floatingButton && theme.presentation.primaryAction != "compose" {
                    Button { compose() } label: { Label(store.t("Nuevo chat"), systemImage: "square.and.pencil") }
                }
            case "contacts":
                // 4.0.1: what the bottom tabs already open leaves the menu.
                if !tabs.contains(.contacts) {
                    Button { path.append(.contacts) } label: { Label(store.t("Contactos"), systemImage: "person.crop.circle") }
                }
            case "new_group":
                Button { store.contacts.form = .community(channel: false) } label: {
                    Label(store.t("Nuevo grupo"), systemImage: "person.3")
                }
            case "new_channel":
                Button { store.contacts.form = .community(channel: true) } label: {
                    Label(store.t("New channel"), systemImage: "megaphone")
                }
            case "archive":
                Button { path.append(.archive) } label: { Label(store.t("Archivados"), systemImage: "archivebox") }
            case "show_archive":
                // 5.1.1 (2): the archive's row, hidden from its own menu, comes back from here (as in Telegram).
                if !theme.presentation.archiveRow {
                    Button { store.showArchiveRow(true) } label: { Label(store.t("Show archived chats"), systemImage: "eye") }
                }
            case "show_tabs":
                // 4.2: with every tab hidden the bar is gone, so they come back from here (only when one is hidden).
                if theme.tabBar && !store.hiddenTabs.isEmpty {
                    Button { store.hiddenTabs = [] } label: { Label(store.t("Show hidden tabs"), systemImage: "eye") }
                }
            case "windows":
                Button { store.windows.listing = true } label: { Label(store.t("Windows"), systemImage: "macwindow.on.rectangle") }
            case "news":
                if !tabs.contains(.news) {
                    Button { path.append(.news) } label: { Label(store.t("Noticias"), systemImage: "newspaper") }
                }
            case "calls":
                if store.calls.historyOn && !tabs.contains(.calls) {
                    Button { path.append(.calls) } label: { Label(store.t("Calls"), systemImage: "phone") }
                }
            case "stories":
                if store.storiesOn && !tabs.contains(.stories) {
                    Button { path.append(.stories) } label: { Label(store.t("Stories"), systemImage: "circle.dashed") }
                }
            case "downloads":
                Button { store.downloads.show() } label: { Label(store.t("Descargas"), systemImage: "arrow.down.circle") }
            case "saved":
                Button {
                    // 5.1: only for the same account, and only if the list is still what is shown.
                    let account = store.account, revision = store.revision
                    Task {
                        guard let me = await chats.savedMessages(), store.account == account, store.revision == revision,
                              path.isEmpty else { return }
                        path.append(.chat(me))
                    }
                } label: { Label(store.t("Saved Messages"), systemImage: "bookmark") }
            case "reconnect":
                Button { Task { await chats.reconnect() } } label: {
                    Label(store.t("Reconnect"), systemImage: "arrow.triangle.2.circlepath")
                }
            case "edit":
                if canReorder {
                    Button { toggleEditing() } label: { Label(store.t("Editar"), systemImage: "arrow.up.arrow.down") }
                }
            case "settings":
                if !layout.custom { Divider() }
                if !tabs.contains(.settings) {
                    Button { path.append(.settings(nil)) } label: { Label(store.t("Ajustes"), systemImage: "gearshape") }
                }
            case "designs":
                Menu {
                    Picker(store.t("Diseños"), selection: Binding(get: { theme.design },
                                                                  set: { id in Task { await store.setDesign(id) } })) {
                        ForEach(TGDesign.builtin) { design in Text(store.t(design.name)).tag(design.id) }
                    }
                } label: { Label(store.t("Diseños"), systemImage: "paintpalette") }
            default: EmptyView()
            }
        }
    }
}

/// 5.1: puts the list it is in back at its top when `value` changes (another folder). A sticky section header
/// would cover the first row scrolled to with `ScrollViewReader`, so the list's own scroll view is moved.
@available(iOS 17.0, *)
struct TGScrollToTop<Value: Equatable>: UIViewRepresentable {
    let value: Value
    var animated = false
    var swipe: TGFolderLens? = nil

    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.isUserInteractionEnabled = false
        context.coordinator.last = value
        return view
    }

    func updateUIView(_ view: UIView, context: Context) {
        guard context.coordinator.last != value else { return }
        context.coordinator.last = value
        // After the new rows are in.
        let collapsed = swipe?.searchInset ?? 0
        swipe?.searchInset = 0
        let animated = animated
        let coordinator = context.coordinator
        coordinator.request &+= 1
        let request = coordinator.request
        DispatchQueue.main.async { [weak view, weak coordinator] in
            guard coordinator?.request == request, let view, view.window != nil else { return }
            var node = view.superview
            while let current = node, !(current is UIScrollView) { node = current.superview }
            guard let scroll = node as? UIScrollView, !scroll.isTracking, !scroll.isDragging else { return }
            let top = -scroll.adjustedContentInset.top + collapsed
            if scroll.contentOffset.y > top { scroll.setContentOffset(CGPoint(x: scroll.contentOffset.x, y: top), animated: animated) }
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator() }

    final class Coordinator {
        var last: Value?
        var request = 0
    }
}

/// A row that dims under the finger, without the chevron of a settings list.
@available(iOS 17.0, *)
struct TGModernRowButtonStyle: ButtonStyle {
    /// 5.1: a list's row: the press fills the whole row out to these margins, as its open chat does.
    var bleed: EdgeInsets? = nil
    var customPress = false
    @Environment(\.tgTheme) private var theme

    @ViewBuilder
    func makeBody(configuration: Configuration) -> some View {
        if customPress {
            if #available(iOS 18.0, *) {
                // TGPeekHold observes the same touch as the menu, including cancellation during a drag.
                configuration.label
            } else {
                configuration.label.modifier(TGPeekPressEffect(pressing: configuration.isPressed, glass: false))
            }
        } else {
            configuration.label
                .background {
                    if let bleed {
                        Rectangle().fill(configuration.isPressed ? theme.selected : .clear)
                            .padding(EdgeInsets(top: -bleed.top, leading: -bleed.leading, bottom: -bleed.bottom, trailing: -bleed.trailing))
                    } else {
                        RoundedRectangle(cornerRadius: 12, style: .continuous).fill(configuration.isPressed ? theme.selected : .clear)
                    }
                }
                .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.15), value: configuration.isPressed)
        }
    }
}

/// One chat: photo, name, time and ticks over the last message, typing or draft, and its badges.
@available(iOS 17.0, *)
struct TGModernChatRow: View {
    /// 4.2: not observed: rows draw again when their chat, `looks` (texts and name colours) or the theme
    /// changes, not with every change of the store (a toast, a busy mark, the connection).
    let store: TGStore
    var looks = 0
    let chat: TGChat
    let typing: Bool
    /// 4.0.1: what someone is doing there («escribiendo…», «grabando un audio…»), said instead of the last message.
    var doing: String? = nil
    /// 4.0.1: «Etiquetas de carpetas»: the folders the chat is in.
    var tags: [TGFolder] = []
    var compact = false
    /// 5.1: what is under the row (lit, or the wallpaper), for the online dot's ring.
    var ring: Color? = nil
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgHero) private var hero

    // «Composición de la interfaz»: photos, times and counters on or off, photo size, preview lines,
    // the sizes of names, previews and metadata, «Title weight», «Row height» and its colours.
    private var look: TGPresentation { theme.presentation }

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        HStack(spacing: (TGTheme.telegramAvatarGap * look.listScale).rounded()) {
            if look.listAvatars {
                TGModernChatAvatar(store: store, chat: chat, size: compact && look.avatarSize == 0 ? min(40, theme.listAvatar(modern: true)) : theme.listAvatar(modern: true),
                                   online: theme.listActivity && chat.online, ring: ring)
                    .tgHeroSource(hero, chat.id)
            }
            VStack(alignment: .leading, spacing: tags.isEmpty ? 3 * look.listScale : look.listScale) {
                // 5.1: the name and the time on one baseline, whatever their sizes.
                HStack(alignment: .firstTextBaseline, spacing: 4) {
                    HStack(alignment: .firstTextBaseline, spacing: 4) {
                        if chat.kind == "group" || chat.kind == "channel" {
                            Image(systemName: chat.kind == "group" ? "person.2.fill" : "megaphone.fill")
                                .font(theme.font(.caption2)).foregroundStyle(theme.secondaryStyle)
                                .accessibilityLabel(store.t(chat.kind == "group" ? "Group" : "Channel"))
                        } else if chat.kind == "secret" {
                            // 5.1: a secret chat is told from the normal one with the same person: a green lock and
                            // name, as in Telegram.
                            Image(systemName: "lock.fill").font(theme.font(.caption2)).foregroundStyle(theme.secretGreen)
                                .accessibilityLabel(store.t("Secret chat"))
                        }
                        if let id = chat.verificationIcon, !chat.isSelf {
                            TGVerificationIcon(store: store, id: id)
                                .padding(.trailing, 0)
                        }
                        TGInlineLabel(store: store, text: chat.isSelf ? store.t("Saved Messages") : chat.name, emoji: chat.nameEmoji, status: chat.emojiStatus, glyphSize: theme.em)
                            .font(look.nameFontSize > 0 ? theme.ems(1, px: look.nameFontSize) : theme.font(.body))
                            .fontWeight(TGTheme.weight(look.titleWeight))
                            .foregroundStyle(theme.titleStyle(overriding: chat.isSelf ? nil : chat.kind == "secret" ? theme.secretGreen
                                             : store.peerPalette.apply(chat.peerStyle).nameColor(dark: theme.dark, enabled: theme.presentation.peerColors)))
                            .lineLimit(typeSize.isAccessibilitySize ? nil : 1)
                        TGNameMarks(store: store, chat: chat, modern: true)
                        // Phase 4b: the muted and pinned marks go unsaid, as in Clásico: the row's actions say it.
                        if chat.muted {
                            Image(systemName: "speaker.slash.fill").font(theme.font(.caption2)).foregroundStyle(theme.secondaryStyle)
                                .accessibilityHidden(true)
                        }
                    }
                    .tgTextAlignment(theme, .name)
                    if look.placement(.name) == .auto { Spacer(minLength: 4) }
                    if !typeSize.isAccessibilitySize { metadata }
                }
                // Phase 4b: with the accessibility text sizes the name takes the whole width (beside the time it was
                // hyphenated into four lines) and the time goes under it.
                if typeSize.isAccessibilitySize {
                    HStack(spacing: 4) { metadata }
                }
                if !compact {
                    HStack(alignment: .top, spacing: 6) {
                        // 5.1: every row keeps room for its preview lines and for the counter, so one short message (or
                        // a counter taller than the line) no longer makes a row of another height.
                        preview.modifier(TGPreviewLines(lines: typeSize.isAccessibilitySize ? nil : look.listPreviewLines(tags: !tags.isEmpty)))
                            .tgTextAlignment(theme, .preview)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        if look.listBadges { badges }
                    }
                    .frame(minHeight: look.listBadges ? badgeSide : nil, alignment: .top)
                    // 5.1: the counter and the preview change together (only the counter moved, the text jumped).
                    .animation(theme.spring, value: chat.unread)
                    if !tags.isEmpty { TGFolderTags(store: store, tags: tags, modern: true) }
                }
            }
        }
        .padding(.vertical, 2)
        // 5.1.1 (2): Telegram's row height at 100 % (the list adds listPadding above and below it).
        .frame(minHeight: compact ? look.rowHeight : max(look.rowHeight, theme.listRowHeight(modern: true) - 2 * theme.listPadding(modern: true)))
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
    }

    /// 5.1.1: the counters and their marks grow and shrink with the row's text («Tamaño de los chats»).
    private var badgeSide: CGFloat { min(max((22 * theme.listText).rounded(), 12), 32) }

    private var previewFont: Font { look.previewFontSize > 0 ? theme.ems(1, px: look.previewFontSize) : theme.font(.subheadline) }

    /// The ticks and the time.
    @ViewBuilder
    private var metadata: some View {
        tick
        if look.listTimes {
            Text(TGChatTime.short(chat.date))
                .font(look.metadataFontSize > 0 ? theme.ems(0.8, px: look.metadataFontSize) : theme.font(.caption))
                .foregroundStyle(theme.secondaryStyle)
        }
    }

    /// 5.0.1: «Typing…» fades in and out instead of replacing the preview at once.
    private var preview: some View {
        previewContent.animation(theme.spring, value: typing && theme.listActivity)
    }

    @ViewBuilder
    private var previewContent: some View {
        // «Typing and online in the chat list» (advanced features) decides whether typing shows.
        // 4.0.1: what is being done (recording a voice message, sending a photo…), not only «Typing…».
        if typing && theme.listActivity {
            Text(doing ?? store.t("Typing…")).font(previewFont).foregroundStyle(theme.accentFill(theme.strong))
                .transition(.opacity)
        } else if !chat.draft.isEmpty {
            TGInlineLabel(store: store, text: chat.draft, emoji: chat.draftEmoji, prefix: Text(store.t("Draft") + ": ").foregroundStyle(theme.danger), glyphSize: theme.em * 15 / 17).foregroundStyle(theme.secondaryStyle)
                .font(previewFont)
        } else {
            // 5.1: «Ana: …» in groups, as in Telegram.
            TGChatPreviewLine(store: store, chat: chat,
                          prefix: Text(chat.out && !chat.preview.isEmpty ? store.t("Tu") + ": " : chat.previewAuthor.map { $0 + ": " } ?? "")
                              .foregroundStyle(theme.textStyle), glyphSize: theme.em * 15 / 17)
                .foregroundStyle(theme.secondaryStyle)
                .font(previewFont)
        }
    }

    @ViewBuilder
    private var tick: some View {
        switch chat.status {
        // Phase 4b: a screen reader hears what went wrong, not marks; sent and read go unsaid, as in the chat.
        // 4.0.1: one tick sent, two read (it was a tick in a circle), as in Clásico and Telegram.
        case "read": TGModernTicks(read: true).frame(width: 17 * theme.listText, height: 12 * theme.listText).foregroundStyle(theme.accentFill(theme.strong)).accessibilityHidden(true)
        case "sent": TGModernTicks(read: false).frame(width: 13 * theme.listText, height: 12 * theme.listText).foregroundStyle(theme.muted).accessibilityHidden(true)
        case "pending":
            Image(systemName: "clock").font(theme.font(.caption2)).foregroundStyle(theme.muted).accessibilityLabel(store.t("Pendiente de envio"))
        case "failed":
            Image(systemName: "exclamationmark.circle.fill").font(theme.font(.caption)).foregroundStyle(theme.danger)
                .accessibilityLabel(store.t("No enviado"))
        default: EmptyView()
        }
    }

    @ViewBuilder
    private var badges: some View {
        // 5.1: unread reactions and @-mentions before the counter, as in Telegram.
        if chat.pollVotes > 0 { TGPollBadge(store: store, count: chat.pollVotes) }
        if chat.reactions > 0 {
            // 5.1: the theme's red, with the background's colour on it as every other badge.
            Image(systemName: "heart.fill").font(theme.font(.caption2, bold: true)).foregroundStyle(theme.background)
                .frame(width: badgeSide, height: badgeSide)
                .background(theme.danger, in: Circle())
                .accessibilityLabel(store.t("Unread reactions"))
        }
        if chat.mentions > 0 {
            Image(systemName: "at").font(theme.font(.caption, bold: true)).foregroundStyle(theme.background)
                .frame(width: badgeSide, height: badgeSide)
                .background(theme.modernBadgeStyle, in: Circle())
                .accessibilityLabel(store.t("Unread mentions"))
        }
        if chat.hasUnread {
            Text(chat.unread > 0 ? (chat.unread > 999 ? "999+" : String(chat.unread)) : " ")
                .font(theme.font(.caption, bold: true))
                .foregroundStyle(theme.background)
                .padding(.horizontal, 7).frame(minWidth: badgeSide, minHeight: badgeSide)
                .background(chat.muted ? AnyShapeStyle(theme.muted) : theme.modernBadgeStyle, in: Capsule())
                // 5.0.1: the number rolls (driven by the animation on the line, which moves the preview with it).
                .contentTransition(.numericText())
                .accessibilityLabel(tgUnreadLabel(chat, store.t))
        } else if chat.pinned {
            Image(systemName: "pin.fill").font(theme.font(.caption)).foregroundStyle(theme.muted).rotationEffect(.degrees(45))
                .accessibilityHidden(true)
        }
    }
}

/// The chat's photo (/avatar) over its initials on Telegram's gradient while it loads or when there is none.
@available(iOS 17.0, *)
struct TGModernChatAvatar: View {
    /// 4.2: not observed: every change of the store drew every photo of the list again (only the account is read).
    let store: TGStore
    let chat: TGChat
    var size: CGFloat = 54
    /// 4.0.1: the online dot on the photo, as Telegram's list.
    var online = false
    /// 5.1: the colour under the photo, so the dot's ring does not show as a dark halo on a lit row or a wallpaper.
    var ring: Color? = nil
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let colors = chat.avatarColors(peerColors: theme.presentation.peerColors)
        // Clip the photo just once. A gradient beneath an opaque photo can
        // bleed through its antialiased edge, particularly on black avatars.
        let initials = ZStack {
            LinearGradient(colors: [Color(hex: colors.0), Color(hex: colors.1)], startPoint: .top, endPoint: .bottom)
            if chat.isSelf {
                TGSavedMessagesMark(size: size)
            } else {
                Text(chat.initials).font(.system(size: size * 0.38, weight: .semibold, design: .rounded)).foregroundStyle(.white)
            }
        }
        Group {
            if !chat.isSelf, let photo = chat.photo, let account = store.account {
                TGCachedImage(url: store.client.resource("/avatar", ["peer": String(chat.id), "account_key": account, "p": photo]),
                              side: size) { initials }
            } else {
                initials
            }
        }
        .frame(width: size, height: size)
        .clipShape(Circle())
        .accessibilityHidden(true)
        .overlay(alignment: .bottomTrailing) {
            if online && !chat.isSelf {
                TGOnlineDot(size: size, ring: ring ?? theme.background)
                    .accessibilityLabel(store.t("Online"))
            }
        }
    }
}

/// The chat's last message as a bubble, in the peek of the list.
@available(iOS 17.0, *)
struct TGModernBubble: View {
    let text: String
    let out: Bool
    let date: Double?
    @Environment(\.tgTheme) private var theme

    var store: TGStore?
    var emoji: [TGDraftEmoji] = []
    @ViewBuilder private var words: some View {
        if let store { TGInlineLabel(store: store, text: text, emoji: emoji) }
        else { Text(text) }
    }

    var body: some View {
        // «Burbujas» on: bubbles with «Bubble corners»; off: the plain lines of the web, as in Clásico.
        if !text.isEmpty {
            let filled = theme.bubbles && out
            HStack(alignment: .bottom, spacing: 8) {
                words.font(theme.font(.body)).foregroundStyle(filled ? theme.background : theme.text).tgMessageText(theme)
                Text(TGChatTime.clock(date)).font(theme.font(.caption2)).foregroundStyle(filled ? theme.background.opacity(0.7) : theme.muted)
            }
            .padding(.horizontal, 12).padding(.vertical, 8)
            .background(theme.bubbles ? (out ? theme.strong : theme.panel) : .clear, in: theme.modernBubbleShape)
            .overlay(alignment: .leading) { if out && !theme.bubbles { Capsule().fill(theme.line).frame(width: 3) } }
            .frame(maxWidth: .infinity, alignment: out && theme.bubbles ? .trailing : .leading)
        }
    }
}

/// «Nuevo chat»: an @username or an international phone, then the chat opens over the list.
@available(iOS 17.0, *)
struct TGModernNewChatSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let open: (TGChat) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var value = "@"
    @State private var busy = false
    @FocusState private var focused: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(store.t("Nuevo chat")).accessibilityAddTraits(.isHeader).font(theme.font(.title3, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                .tgTextAlignment(theme, .sheet)
            TextField("", text: $value)
                .font(theme.font(.body)).foregroundStyle(theme.textStyle)
                // 5.1: as in Clásico: usernames and t.me links without capitals or corrections.
                .keyboardType(.URL)
                .textInputAutocapitalization(.never).autocorrectionDisabled()
                .padding(12)
                .tgModernField(theme)
                .focused($focused)
                .submitLabel(.go)
                .onSubmit(go)
            Text(store.t("Introduce un @usuario o telefono internacional.")).font(theme.font(.footnote)).foregroundStyle(theme.muted)
            Button(action: go) {
                if busy { ProgressView().tint(theme.background) } else { Text(store.t("Continuar")) }
            }
            .buttonStyle(TGModernPrimaryButtonStyle())
            .disabled(busy || value.trimmingCharacters(in: .whitespaces).count < 2)
        }
        .padding(20)
        // 5.1: the keyboard rises with the sheet; a second try after the sheet's animation covers the few cases in
        // which the first one does not take (it used to wait those 450 ms every time).
        .onAppear { focused = true }
        .task {
            try? await Task.sleep(nanoseconds: 450_000_000)
            if !focused { focused = true }
        }
    }

    private func go() {
        let text = value.trimmingCharacters(in: .whitespaces)
        guard !busy, text.count >= 2 else { return }
        busy = true
        Task {
            let chat = await chats.resolve(text)
            busy = false
            if let chat { open(chat) }
        }
    }
}

/// A round button over the list that the finger can carry to any corner; it stays where it was left.
@available(iOS 17.0, *)
struct TGModernFloatingButton: View {
    let systemImage: String
    let label: String
    let action: () -> Void
    @Environment(\.tgTheme) private var theme
    /// 0 top leading, 1 top trailing, 2 bottom leading, 3 bottom trailing.
    @AppStorage("tg.native.floating-corner") private var corner = 3
    @GestureState private var drag: CGSize = .zero
    @State private var lifted = false
    /// 5.1: the finger is on it: it gives a little, as a button does.
    @GestureState private var touching = false
    /// The top corners sit below the navigation bar, the search field and the folders; they grow with the text size.
    @ScaledMetric(relativeTo: .subheadline) private var headerClearance: CGFloat = 150

    private let size: CGFloat = 58, margin: CGFloat = 20

    var body: some View {
        GeometryReader { proxy in
            let point = place(corner, in: proxy.size)
            Image(systemName: systemImage)
                .font(.system(size: 22, weight: .semibold))
                .foregroundStyle(theme.accentInk)
                .frame(width: size, height: size)
                .background(theme.accentFill(theme.controlStrong), in: Circle())
                .tgButtonEffects(theme, Circle())
                .shadow(color: .black.opacity(lifted ? 0.35 : 0.2), radius: lifted ? 16 : 8, y: lifted ? 8 : 4)
                .scaleEffect(lifted ? 1.12 : touching ? 0.92 : 1)
                .position(x: point.x + drag.width, y: point.y + drag.height)
                .onTapGesture { TGHaptics.tap(); action() }
                .gesture(
                    DragGesture(minimumDistance: theme.presentation.gestures.drag(6))
                        .updating($drag) { value, state, _ in state = value.translation }
                        .onChanged { _ in if !lifted { lifted = true; TGHaptics.tap() } }
                        .onEnded { value in
                            let end = CGPoint(x: point.x + value.predictedEndTranslation.width,
                                              y: point.y + value.predictedEndTranslation.height)
                            let nearest = (0..<4).min { distance(place($0, in: proxy.size), end) < distance(place($1, in: proxy.size), end) } ?? corner
                            withAnimation(theme.spring) { corner = nearest; lifted = false }
                            TGHaptics.tap()
                        }
                )
                .simultaneousGesture(DragGesture(minimumDistance: 0).updating($touching) { _, state, _ in state = true })
                .animation(theme.spring, value: lifted)
                .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.12), value: touching)
                .accessibilityElement()
                .accessibilityLabel(label)
                .accessibilityAddTraits(.isButton)
                .accessibilityAction { action() }
                .accessibilityValue(Text("\(corner + 1) / 4"))
                .accessibilityAdjustableAction { direction in
                    switch direction {
                    case .increment: corner = (corner + 1) % 4
                    case .decrement: corner = (corner + 3) % 4
                    @unknown default: break
                    }
                }
        }
    }

    private func place(_ corner: Int, in area: CGSize) -> CGPoint {
        let x = corner % 2 == 0 ? margin + size / 2 : area.width - margin - size / 2
        let y = corner < 2 ? headerClearance + size / 2 : area.height - margin - size / 2
        return CGPoint(x: x, y: y)
    }

    private func distance(_ a: CGPoint, _ b: CGPoint) -> CGFloat { hypot(a.x - b.x, a.y - b.y) }
}

@available(iOS 17.0, *)
struct TGModernChatActions: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let chat: TGChat
    var topic: TGForumTopic?
    var only: String?

    var body: some View {
        if topic == nil, only == nil || only == "folder" {
            TGPeekButton { chats.present(chats.request(.folders, peers: [chat.id])) } label: {
                Label(store.t("Add to folder"), systemImage: "folder.badge.plus")
            }
        }
        if chat.kind != "secret", only == nil || only == "tv" {
            TGPeekButton { chats.present(chats.request(.television(chat, topic), peers: [chat.id])) } label: {
                Label(store.t(topic == nil ? "Mostrar en Apple TV" : "Compartir con Apple TV"), systemImage: "appletv")
            }
        }
        if topic == nil, only == nil || only == "tv_disconnect" {
            TGPeekButton {
                let request = chats.request(.television(chat, nil), peers: [chat.id])
                Task { await chats.disconnectTV(request) }
            } label: { Label(store.t("Desconectar Apple TV"), systemImage: "xmark.circle") }
        }
    }
}

/// 4.0.1: Moderno's ticks, one for sent and two for read: the «check» and «done all» of Material that
/// the Android design draws, so both systems show the same marks.
@available(iOS 17.0, *)
struct TGModernTicks: Shape {
    let read: Bool

    func path(in rect: CGRect) -> Path {
        // Material's 24-unit drawings, cut to the ticks' own box and stretched into `rect`.
        let box = read ? CGRect(x: 0.4, y: 5.6, width: 23.3, height: 13.4) : CGRect(x: 3.4, y: 5.6, width: 17.6, height: 13.4)
        let scale = min(rect.width / box.width, rect.height / box.height)
        let dx = rect.midX - box.midX * scale, dy = rect.midY - box.midY * scale
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: dx + x * scale, y: dy + y * scale) }
        var path = Path()
        if read {
            path.addLines([p(18, 7), p(16.59, 5.59), p(10.25, 11.93), p(11.66, 13.34)])
            path.closeSubpath()
            path.addLines([p(22.24, 5.59), p(11.66, 16.17), p(7.48, 12), p(6.07, 13.41), p(11.66, 19), p(23.66, 7)])
            path.closeSubpath()
            path.addLines([p(0.41, 13.41), p(6, 19), p(7.41, 17.59), p(1.83, 12)])
            path.closeSubpath()
        } else {
            path.addLines([p(9, 16.17), p(4.83, 12), p(3.41, 13.41), p(9, 19), p(21, 7), p(19.59, 5.59)])
            path.closeSubpath()
        }
        return path
    }
}

/// 4.3: opens the system menu of the `Menu` it is the label of (UIKit draws a SwiftUI `Menu` as a control
/// whose menu is its primary action), once per `token`, after the swipe has closed; `fallback` when it cannot.
@available(iOS 17.0, *)
struct TGMenuOpener: UIViewRepresentable {
    let token: UUID
    let fallback: () -> Void
    /// The swipe's buttons slide back first; a menu opened while they move would be anchored to where they were.
    private static let settle: TimeInterval = 0.35

    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.isUserInteractionEnabled = false
        return view
    }

    func updateUIView(_ view: UIView, context: Context) {
        guard context.coordinator.opened != token else { return }
        context.coordinator.opened = token
        let fallback = fallback
        DispatchQueue.main.asyncAfter(deadline: .now() + Self.settle) { [weak view] in
            var node = view?.superview
            while let current = node, !(current is UIControl) { node = current.superview }
            if #available(iOS 17.4, *), let control = node as? UIControl, control.window != nil {
                control.performPrimaryAction()
            } else {
                fallback()
            }
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator() }

    final class Coordinator { var opened: UUID? }
}
