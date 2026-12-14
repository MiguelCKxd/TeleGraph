// 4.0 «Diseños», design «Moderno» (the «4 beta» line): the native interface with the system's own
// controls and movements: rounded buttons, the system's search field, toolbar, context menu with the
// lifted chat, material toasts. It shares with «Clásico» the store, the theme (TGTheme: palette,
// typeface, Personalization), the routes, the QR code, the shake and the chat time; everything it
// draws carries the TGModern prefix. TGRootView chooses between the two by `theme.design`.
import SwiftUI

/// One set of choices backs both a sheet and the system dialog. The text of
/// each action includes its checkmark because iOS dialogs omit label images.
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
    /// Return nil for a form, searchable list, gallery or any other sheet
    /// whose contents cannot be represented by dialog actions.
    func tgChoiceSheet<Item: Identifiable, Sheet: View>(
        _ store: TGStore, item: Binding<Item?>, modern: Bool, onDismiss: @escaping () -> Void,
        choices: @escaping (Item) -> TGSystemChoices?, @ViewBuilder content: @escaping (Item) -> Sheet
    ) -> some View {
        modifier(TGChoicePresenter(store: store, item: item, modern: modern, onDismiss: onDismiss,
                                   choices: choices, sheet: content))
    }
}

@available(iOS 17.0, *)
private struct TGChoicePresenter<Item: Identifiable, Sheet: View>: ViewModifier {
    @ObservedObject var store: TGStore
    @Binding var item: Item?
    let modern: Bool
    let onDismiss: () -> Void
    let choices: (Item) -> TGSystemChoices?
    let sheet: (Item) -> Sheet
    @Environment(\.tgTheme) private var theme

    func body(content: Content) -> some View {
        let dialog = modern && theme.systemMenus ? item.flatMap(choices) : nil
        let id = item?.id
        let revision = store.revision
        let showing = Binding(get: { dialog != nil && item?.id == id }, set: { value in
            guard !value, dialog != nil, let id, item?.id == id else { return }
            item = nil
            onDismiss()
        })
        content
            .sheet(item: Binding(get: { dialog == nil ? item : nil }, set: { value in
                if dialog == nil, item?.id == id { item = value }
            }), onDismiss: onDismiss, content: sheet)
            // A stable source rect for the iPad popover, including a split
            // view's profile column when the menu followed a network call.
            .background {
                Color.clear.frame(width: 1, height: 1)
                    .confirmationDialog(dialog?.title ?? "", isPresented: showing, titleVisibility: .visible,
                                        presenting: dialog) { menu in
                        ForEach(menu.items.indices, id: \.self) { index in
                            let choice = menu.items[index]
                            Button((choice.chosen ? "✓ " : "") + choice.text, role: choice.danger ? .destructive : nil) {
                                showing.wrappedValue = false
                                Task { @MainActor in
                                    guard store.revision == revision, !store.locked else { return }
                                    await choice.work()
                                }
                            }
                        }
                        Button(menu.dismissLabel(cancel: store.t("Cancelar"), close: store.t("Close")), role: .cancel) {}
                    } message: { menu in
                        if !menu.note.isEmpty { Text(menu.note) }
                    }
            }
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
    var listTitle: String { presentation.listTitle.isEmpty ? name : presentation.listTitle }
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
            .foregroundStyle(theme.background)
            .background(theme.controlStrong.opacity(enabled ? 1 : 0.4), in: theme.modernButtonShape)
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
            .foregroundStyle(theme.controlStrong)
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
            .foregroundStyle(theme.strong)
            .accessibilityAddTraits(.isHeader)
    }
}

/// Short messages from the core (`toast` events): they slide in from the top and leave alone.
@available(iOS 17.0, *)
struct TGModernToast: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if let text = store.toast {
            Text(text)
                .font(theme.font(.subheadline))
                .foregroundStyle(theme.text)
                .padding(.horizontal, 16).padding(.vertical, 10)
                .background(.ultraThinMaterial, in: Capsule())
                .tgPanelEffects(theme, Capsule())
                .padding(.top, 8)
                .transition(.move(edge: .top).combined(with: .opacity))
                .onTapGesture { store.toast = nil }
                .task(id: text) {
                    try? await Task.sleep(nanoseconds: 3_000_000_000)
                    if store.toast == text { withAnimation(theme.spring) { store.toast = nil } }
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
    @State private var shown: TGStage = .phone
    @FocusState private var focused: Bool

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
        .disabled(store.busy)
        .overlay { if store.busy { ProgressView().controlSize(.large).tint(theme.strong) } }
        .onAppear { shown = store.stage }
        .onChange(of: store.stage) { old, new in
            let from = Self.order.firstIndex(of: old) ?? 0, to = Self.order.firstIndex(of: new) ?? 0
            forward = to >= from
            withAnimation(theme.spring) { shown = new }
            focused = [.code, .password, .phone].contains(new)
        }
        .onChange(of: store.failure) { _, failure in
            if failure != nil { withAnimation(theme.reduceMotion ? nil : .linear(duration: 0.4)) { shakes += 1 } }
        }
    }

    private var phoneStep: some View {
        VStack(spacing: 14) {
            Text(store.t("Iniciar sesion")).accessibilityAddTraits(.isHeader).font(theme.font(.title2, bold: true)).foregroundStyle(theme.text)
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
            .foregroundStyle(theme.text)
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
                .font(theme.font(.body)).foregroundStyle(theme.text).multilineTextAlignment(.center)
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
            Text(store.t("New account")).accessibilityAddTraits(.isHeader).font(theme.font(.title2, bold: true)).foregroundStyle(theme.text)
            Text(store.t("Create your account in the official Telegram app for iPhone or Android, then return here to sign in."))
                .font(theme.font(.body)).foregroundStyle(theme.text).multilineTextAlignment(.center)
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
            Image(systemName: "lock.fill").font(.system(size: 44)).foregroundStyle(theme.strong)
                .symbolEffect(.bounce, value: shakes)
            TGModernWordmark()
            Text(store.t("Unlock your messages")).font(theme.font(.subheadline)).foregroundStyle(theme.muted)
            SecureField(store.t("PIN o contraseña"), text: $pin)
                .textContentType(.password)
                .font(theme.font(.title3))
                .foregroundStyle(theme.text)
                .padding(14)
                .tgModernField(theme)
                .modifier(TGShake(shakes: CGFloat(shakes)))
                .focused($focused)
                .submitLabel(.go)
                .onSubmit(unlock)
            Button(store.t("Unlock"), action: unlock).buttonStyle(TGModernPrimaryButtonStyle()).disabled(pin.isEmpty || store.busy)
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
            } else {
                focused = true
            }
        }
    }

    private func unlock() {
        guard !pin.isEmpty else { return }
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
            Text(store.t("Choose account")).accessibilityAddTraits(.isHeader).font(theme.font(.title3, bold: true)).foregroundStyle(theme.text)
            List(store.accounts) { account in
                Button { Task { await store.choose(account, ask: ask) } } label: {
                    HStack(spacing: 14) {
                        TGModernAccountAvatar(store: store, account: account)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(account.title).font(theme.font(.headline)).foregroundStyle(theme.strong)
                            if !account.alias.isEmpty {
                                Text(account.label).font(theme.font(.subheadline)).foregroundStyle(theme.muted)
                            }
                        }
                    }
                    .padding(.vertical, 4)
                }
                .listRowBackground(theme.panel)
            }
            .scrollContentBackground(.hidden)
            Toggle(store.t("Choose account at startup when several are saved"), isOn: $ask)
                .font(theme.font(.footnote)).foregroundStyle(theme.text)
                .padding(.horizontal, 24).padding(.bottom, 12)
        }
        .disabled(store.busy)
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
    @ObservedObject var chats: TGChatList
    @ObservedObject var downloads: TGDownloads
    @ObservedObject var contacts: TGContacts
    @ObservedObject var sharing: TGSharing
    @Environment(\.tgTheme) private var theme
    @StateObject private var router = TGHomeRouter()
    @State private var composing = false
    /// The chat «Nuevo chat» found: pushed once its sheet has gone, so the two moves do not collide.
    @State private var found: TGChat?

    init(store: TGStore) {
        self.store = store
        chats = store.chats
        downloads = store.downloads
        contacts = store.contacts
        sharing = store.sharing
    }

    private var floating: Bool { theme.floatingButton && router.atList && chats.query.isEmpty && chats.selection.isEmpty }

    /// With the action menu on the selection bar, only its folder command
    /// needs a second chooser. Apple TV still needs a form with two toggles.
    private var folderRequest: TGChatActionRequest? {
        guard theme.systemMenus, let request = chats.actionSheet else { return nil }
        switch request.kind {
        case .folders, .selection: return request
        case .television: return nil
        }
    }

    var body: some View {
        TGHomeStacks(store: store, router: router, modern: true, tabs: TGTab.shown(store, theme), unread: chats.unreadChats,
                     barHidden: !chats.selection.isEmpty) {
            TGModernChatListView(store: store, chats: chats, archive: false, path: router.listPath, compose: { composing = true })
        } destination: { route in
            switch route {
            case .chat(let chat): TGChatRoute(store: store, chats: chats, seed: chat, modern: true)
            case .topic(let chat, let topic): TGModernChatScreen(store: store, chats: chats, seed: chat, topic: topic)
            case .comments(let chat, let post): TGModernChatScreen(store: store, chats: chats, seed: chat, comments: post)
            case .archive: TGModernChatListView(store: store, chats: chats, archive: true, path: router.listPath)
            case .profile(let chat): TGModernProfileScreen(store: store, chats: chats, seed: chat)
            case .contacts: TGModernContactsScreen(store: store, chats: chats)
            case .settings(let tab): TGModernSettingsScreen(store: store, tab: tab)
            case .devices: TGDevicesScreen(store: store, modern: true)
            case .stories: TGStoriesScreen(store: store, modern: true)
            case .news: TGNewsScreen(store: store, modern: true)
            case .calls: TGCallsScreen(store: store, modern: true)
            }
        } floating: {
            // Phase 3t: under the floating windows (as on Android), so it never covers a window's composer.
            if floating {
                TGModernFloatingButton(systemImage: "square.and.pencil", label: store.t("Nuevo chat")) { composing = true }
                    .transition(.scale(scale: 0.6).combined(with: .opacity))
            }
        }
        .animation(theme.spring, value: floating)
        .modifier(TGWindowWorkspace(store: store) { chat in router.open(chat) })
        // 4.2: the QR code screen; a person «Scan QR code» finds opens their card.
        .modifier(TGQRPresenter(store: store, modern: true) { chat in router.go(.profile(chat)) })
        // The floating windows push on the list's stack (the stacks set their own inside).
        .environment(\.tgNavigate) { route in router.go(route) }
        // Phase 3w: a tapped notice opens its chat in place of what was on screen (app.js openChat).
        .onReceive(store.notices.$opening) { chat in
            guard let chat else { return }
            store.notices.opening = nil
            router.show(.chat(chat))
        }
        // Phase 3p: «Diseños» of Settings leads back to Settings in the new design.
        .onAppear { if let route = store.reopened(store.theme.design) { router.show(route) } }
        .overlay(alignment: .top) {
            // Clear of the header above and of the composer or the tab bar below.
            TGDownloadIndicator(store: store, downloads: downloads, modern: true).padding(.top, 52).padding(.bottom, 64)
        }
        .animation(theme.spring, value: downloads.latest?.id)
        .overlay {
            if let request = folderRequest {
                TGModernFolderAssignment(store: store, chats: chats, request: request).id(request.id)
            }
        }
        .sheet(item: Binding(get: { folderRequest == nil ? chats.actionSheet : nil },
                             set: { if folderRequest == nil { chats.actionSheet = $0 } })) { request in
            TGChatActionSheet(store: store, chats: chats, request: request, modern: true)
        }
        .sheet(isPresented: $downloads.showing) { TGModernDownloadsSheet(store: store, downloads: downloads) }
        .sheet(isPresented: $composing, onDismiss: {
            if let chat = found { router.open(chat) }
            found = nil
        }) {
            TGModernNewChatSheet(store: store, chats: chats) { chat in
                found = chat
                composing = false
            }
            .presentationDetents([.height(260)])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.panel))
            .presentationCornerRadius(theme.modernSheetRadius)
        }
        // The forms of the contacts and of new groups; what they create or find opens once they have gone.
        .sheet(item: $contacts.form, onDismiss: {
            if let route = contacts.opening { router.go(route) }
            contacts.opening = nil
        }) { form in
            TGContactFormSheet(store: store, contacts: contacts, form: form, modern: true)
        }
        // The chat that receives forwarded messages or contact cards (phase 3c).
        .sheet(item: $sharing.request, onDismiss: { sharing.cancel() }) { request in
            TGShareSheet(store: store, chats: chats, sharing: sharing, request: request, modern: true)
        }
        // Phase 3k: a secret chat's key and exporting a chat, over any screen; a secret chat closed there
        // takes its screens with it.
        .tgSecretExportSheets(store, modern: true) { peer in router.remove(peer: peer) }
        .tgWallpaperSheets(store, modern: true)
        // Phase 3n: Telegram's notification settings, from Settings, a chat's menu or a profile.
        .tgNotificationSheets(store, modern: true)
        // Phase 3s: the call on now over every screen, and the calls' sheets.
        .overlay { TGCallLayer(store: store, modern: true) }
        .tgCallSheets(store, modern: true) { chat in router.go(.profile(chat)) }
        .onChange(of: chats.account) { router.reset() }
    }
}

@available(iOS 17.0, *)
struct TGModernChatListView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let archive: Bool
    @Binding var path: [TGRoute]
    var compose: () -> Void = {}
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgHero) private var hero
    @State private var editing: EditMode = .inactive
    @State private var muting: TGChat?
    /// The chat whose actions a «Menú del chat» swipe opened (the context menu's actions in a dialog).
    @State private var peeking: TGChat?
    /// 4.3: «Menú del chat» from a swipe opens the same system menu as holding the row (the chat and a new
    /// token each time); the dialog above stays only for systems without `performPrimaryAction` (before 17.4).
    @State private var menuFor: (chat: Int64, token: UUID)?
    /// Phase 3j: «Clear history», «Leave» or «Delete chat», asked before it happens.
    @State private var ending: TGEnding?
    @Environment(\.layoutDirection) private var direction
    @Namespace private var tabs

    @State private var archiveQuery = ""
    @State private var searchRevision: Int?
    @StateObject private var history = TGChatHistory()
    @State private var searchPresented = false
    private var scope: String { archive ? "archived" : "chats" }
    private var showingHistory: Bool { searchPresented && query.isEmpty }
    private var query: String { archive ? archiveQuery : chats.query }
    private func search(_ text: String) {
        if archive { archiveQuery = text } else { chats.search(text) }
    }
    private func remember(_ value: String? = nil) {
        guard searchRevision == store.revision else { return }
        chats.rememberSearch(value ?? query, scope: scope)
    }
    /// 4.3 (punto 18): the open shared folder's chats you are not in.
    @StateObject private var unjoined = TGFolderUnjoinedModel()
    private var rows: [TGChat] { chats.rows(archive: archive, search: query) }
    private var searching: Bool { !query.trimmingCharacters(in: .whitespaces).isEmpty }

    var body: some View {
        List {
            if !chats.selection.isEmpty {
                TGChatSelectionBar(store: store, chats: chats, visible: rows, modern: true)
                    .listRowInsets(EdgeInsets())
            }
            if showingHistory {
                TGChatSearchHistory(store: store, history: history, scope: scope, choose: { value in
                    search(value); remember(value)
                }, open: { peer in searchPresented = false; path.append(.chat(peer)) })
            }
            Section {
                if rows.isEmpty {
                    Text(loading ? store.t("Cargando...") : store.t("No hay chats."))
                        .font(theme.font(.subheadline)).foregroundStyle(theme.muted)
                        .frame(maxWidth: .infinity, minHeight: 120)
                        .listRowBackground(rowFill)
                        .listRowSeparator(.hidden)
                }
                ForEach(rows) { chat in
                    row(chat)
                }
                .onMove(perform: move)
            } header: {
                VStack(alignment: .leading, spacing: 4) {
                    if !archive && !chats.folders.isEmpty && !searching { folderTabs }
                }
                .background(rowFill)
                .listRowInsets(EdgeInsets())
            }
            if !archive && !searching {
                TGFolderUnjoined(store: store, chats: chats, model: unjoined, modern: true) { path.append(.chat($0.chat)) }
            }
            if !archive && chats.query.trimmingCharacters(in: .whitespaces).count >= 2 { globalResults }
        }
        .task(id: archive ? nil : chats.folder) { if !archive { await unjoined.load(store, chats: chats) } }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .background { ZStack { theme.background; TGBackdrop(store: store) }.ignoresSafeArea() }
        .environment(\.editMode, $editing)
        .animation(theme.spring, value: rows.map(\.id))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar { toolbar }
        .tgBarBackground(theme)
        .tint(theme.controlStrong)
        .searchable(text: Binding(get: { query }, set: search), isPresented: $searchPresented,
                    placement: .navigationBarDrawer(displayMode: .automatic), prompt: store.t("Buscar"))
        .onSubmit(of: .search) { remember() }
        .onChange(of: searchPresented) { _, isPresented in
            if isPresented { searchRevision = store.revision } else { remember(); searchRevision = nil }
        }
        .refreshable { await chats.refresh() }
        .task(id: showingHistory ? store.revision : nil) { await history.load(store, scope: scope, active: showingHistory) }
        .task { if archive { await chats.loadArchived() } }
        .onDisappear { chats.selection.removeAll(); if archive { chats.closeArchive() } }
        .confirmationDialog(peeking?.name ?? "", isPresented: Binding(get: { peeking != nil }, set: { if !$0 { peeking = nil } }),
                            titleVisibility: .visible, presenting: peeking) { chat in
            menu(chat)
        }
        .confirmationDialog(muting.map { store.t("Silenciar") + ": " + $0.name } ?? "",
                            isPresented: Binding(get: { muting != nil }, set: { if !$0 { muting = nil } }),
                            titleVisibility: .visible, presenting: muting) { chat in
            ForEach([("For 1 hour", 3600), ("For 8 hours", 8 * 3600), ("For 1 day", 86400), ("For 7 days", 7 * 86400)], id: \.1) { item in
                Button(store.t(item.0)) { Task { await chats.mute(chat, true, duration: item.1) } }
            }
            Button(store.t("Forever")) { Task { await chats.mute(chat, true) } }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .tgEndingQuestion(store, $ending, modern: true)
    }

    private var loading: Bool {
        archive ? chats.archived == nil : !chats.loaded && store.connection != "offline"
    }

    /// Rows over the background picture show it; otherwise they carry the palette's background.
    private var rowFill: Color { theme.picture.isEmpty ? theme.background : .clear }

    // MARK: rows

    private func row(_ chat: TGChat) -> some View {
        // The finger's direction on screen; in right-to-left layouts the leading edge is the right.
        let rtl = direction == .rightToLeft
        let leading = rtl ? theme.swipeLeft : theme.swipeRight
        let trailing = rtl ? theme.swipeRight : theme.swipeLeft
        return Button {
            if !chats.selection.isEmpty { chats.toggleSelection(chat.id) }
            else { remember(); path.append(.chat(chat)) }
        } label: {
            HStack {
                if !chats.selection.isEmpty {
                    Image(systemName: chats.selection.contains(chat.id) ? "checkmark.circle.fill" : "circle")
                }
                TGModernChatRow(store: store, looks: store.rowLooks, chat: chat, typing: chats.isTyping(chat.id), doing: chats.activity(chat.id, store.t),
                                tags: theme.folderTags ? chats.tags(chat.id) : [])
            }
        }
        .overlay {
            if let menuFor, menuFor.chat == chat.id {
                Menu { menu(chat) } label: {
                    TGMenuOpener(token: menuFor.token) { peeking = chat }
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
                .allowsHitTesting(false)
                .accessibilityHidden(true)
            }
        }
        .accessibilityAddTraits(chats.selection.contains(chat.id) ? .isSelected : [])
        .buttonStyle(TGModernRowButtonStyle())
        .listRowBackground(rowFill)
        // «Separators» (dashed draws as a line here), their colour and «Separator inset».
        .listRowSeparator(theme.presentation.separators == "none" ? .hidden : .automatic)
        .listRowSeparatorTint(theme.separator)
        .alignmentGuide(.listRowSeparatorLeading) { _ in theme.presentation.separatorInset }
        .listRowInsets(EdgeInsets(top: 6, leading: 14, bottom: 6, trailing: 14))
        .moveDisabled(!chat.pinned || searching)
        .swipeActions(edge: .leading, allowsFullSwipe: true) { swipe(leading, chat) }
        .swipeActions(edge: .trailing, allowsFullSwipe: true) { swipe(trailing, chat) }
        .accessibilityActions { menu(chat) }
        .contextMenu {
            menu(chat)
        } preview: {
            TGModernChatPeek(store: store, chat: chat)
        }
    }

    /// One of the two swipe actions of Personalization («Al deslizar un chat hacia la derecha /
    /// izquierda»), with Moderno's icon and colour for it.
    @ViewBuilder
    private func swipe(_ action: String, _ chat: TGChat) -> some View {
        if action != "none" && !editing.isEditing {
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
                Button { TGHaptics.tap(); muteOrUnmute(chat) } label: {
                    Label(store.t(chat.muted ? "Activar sonido" : "Silenciar"), systemImage: chat.muted ? "bell.fill" : "bell.slash.fill")
                }
                .tint(.indigo)
            case "folders":
                Button { chats.present(chats.request(.folders, peers: [chat.id])) } label: {
                    Label(store.t("Add to folder"), systemImage: "folder.badge.plus")
                }
            case "profile":
                Button { TGHaptics.tap(); hero?.mark(chat.id); path.append(.profile(chat)) } label: {
                    Label(store.t("Profile"), systemImage: "person.crop.circle.fill")
                }
                .tint(theme.strong)
            default:  // menu; folders: the chat's actions have «Add to folder», as in Clásico
                Button { TGHaptics.tap(); menuFor = (chat.id, UUID()) } label: {
                    Label(store.t("Menú del chat"), systemImage: "ellipsis.circle.fill")
                }
                .tint(theme.selected)
            }
        }
    }

    @ViewBuilder
    private func menu(_ chat: TGChat) -> some View {
        Button { chats.toggleSelection(chat.id) } label: { Label(store.t("Select"), systemImage: "checkmark.circle") }
        TGModernChatActions(store: store, chats: chats, chat: chat)
        Button { remember(); path.append(.chat(chat)) } label: { Label(store.t("Abrir chat"), systemImage: "bubble.left.and.bubble.right") }
        // 4.3: Web's «Vista previa»: the chat opens without marking it as read.
        Button {
            remember(); store.conversation.previewNext = chat.id; path.append(.chat(chat))
        } label: { Label(store.t("Preview"), systemImage: "eye") }
        // 4.3: the chat's messages for later, over the chat once it is open.
        if chat.kind != "secret" {
            Button {
                remember(); store.conversation.scheduledNext = chat.id; path.append(.chat(chat))
            } label: { Label(store.t("Scheduled messages"), systemImage: "clock") }
        }
        Button { Task { chat.hasUnread ? await chats.markRead(chat) : await chats.markUnread(chat) } } label: {
            Label(store.t(chat.hasUnread ? "Marcar como leido" : "Marcar como no leido"),
                  systemImage: chat.hasUnread ? "envelope.open" : "envelope.badge")
        }
        Button { Task { await chats.pin(chat, !chat.pinned) } } label: {
            Label(store.t(chat.pinned ? "Desfijar" : "Fijar"), systemImage: chat.pinned ? "pin.slash" : "pin")
        }
        Button { muteOrUnmute(chat) } label: {
            Label(store.t(chat.muted ? "Activar sonido" : "Silenciar"), systemImage: chat.muted ? "bell" : "bell.slash")
        }
        Button { Task { await chats.archive(chat, !chat.archived) } } label: {
            Label(store.t(chat.archived ? "Desarchivar" : "Archivar"), systemImage: chat.archived ? "tray.and.arrow.up" : "archivebox")
        }
        if chat.pinned && !searching {
            Divider()
            Button { Task { await chats.movePin(chat, by: -1) } } label: { Label(store.t("Move pin up"), systemImage: "arrow.up") }
            Button { Task { await chats.movePin(chat, by: 1) } } label: { Label(store.t("Move pin down"), systemImage: "arrow.down") }
        }
        // Phase 3k (app.js chatTools): a secret chat with this person, its key, or exporting it.
        Divider()
        ForEach(store.chatTools(chat) { started in path.append(.chat(started)) }) { tool in
            Button { Task { await tool.work() } } label: { Label(tool.title(modern: true), systemImage: tool.symbol) }
        }
        // Phase 3j (app.js leaveItems): clearing, leaving or deleting it, asked first.
        Divider()
        ForEach(store.endings(chat), id: \.ending.id) { item in
            Button(role: .destructive) { ending = item.ending } label: {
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

    private var folderTabs: some View {
        ScrollViewReader { reader in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 18) {
                    tab(nil, store.t("Todos los chats"))
                    ForEach(chats.folders) { folder in tab(folder.id, folder.title) }
                }
                .padding(.horizontal, 16)
            }
            .onChange(of: chats.folder, initial: true) { _, id in
                withAnimation(theme.spring) { reader.scrollTo(id ?? -1, anchor: .center) }
            }
        }
        .padding(.vertical, 6)
        .background(theme.background)
        .listRowInsets(EdgeInsets())
    }

    private func tab(_ id: Int64?, _ title: String) -> some View {
        let on = chats.folder == id
        let folder = chats.folders.first { $0.id == id }
        return Button {
            TGHaptics.tap()
            withAnimation(theme.spring) { chats.folder = id }
        } label: {
            VStack(spacing: 5) {
                HStack(spacing: 5) {
                    TGInlineLabel(store: store, text: title, emoji: folder?.emoji ?? [])
                        .font(theme.font(.subheadline, bold: on))
                        .foregroundStyle(on ? theme.title : theme.secondary)
                    if let folder { TGFolderCount(unread: folder.unreadChats(in: chats.chats), modern: true) }
                }
                ZStack {
                    Capsule().fill(.clear).frame(height: 3)
                    if on { Capsule().fill(theme.strong).frame(height: 3).matchedGeometryEffect(id: "underline", in: tabs) }
                }
            }
            .fixedSize()
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(on ? [.isSelected] : [])
        .id(id ?? -1)
    }

    @ViewBuilder
    private var globalResults: some View {
        Section {
            if let found = chats.global {
                if found.chats.isEmpty && found.messages.isEmpty {
                    Text(store.t("Sin resultados.")).font(theme.font(.subheadline)).foregroundStyle(theme.muted)
                        .listRowBackground(rowFill)
                }
                ForEach(found.chats) { chat in
                    Button { remember(); path.append(.chat(chat)) } label: { TGModernChatRow(store: store, looks: store.rowLooks, chat: chat, typing: false, compact: true) }
                        .buttonStyle(TGModernRowButtonStyle())
                        .listRowBackground(rowFill)
                }
                ForEach(found.messages) { item in
                    let chat = TGChat(found: item)
                    Button { remember(); path.append(.chat(chat)) } label: { TGModernChatRow(store: store, looks: store.rowLooks, chat: chat, typing: false) }
                        .buttonStyle(TGModernRowButtonStyle())
                        .listRowBackground(rowFill)
                }
            } else {
                ProgressView().tint(theme.muted).frame(maxWidth: .infinity).listRowBackground(rowFill)
            }
        } header: {
            Text(store.t("Search in Telegram")).font(theme.font(.footnote, bold: true)).foregroundStyle(theme.muted)
        }
    }

    // MARK: bar

    private var centred: Bool { theme.presentation.headerAlignment == "center" }

    /// Pinned chats can be put in another order (not while searching).
    private var canReorder: Bool { rows.contains(where: \.pinned) && !searching }

    private func toggleEditing() {
        withAnimation(theme.spring) { editing = editing.isEditing ? .inactive : .active }
    }

    /// The list's title («List title», «Title colour», «Title weight», «Header size») over the
    /// connection, or «En linea» when «Show online status» is on.
    private var heading: some View {
        VStack(alignment: centred ? .center : .leading, spacing: 1) {
            Text(archive ? store.t("Archivados") : theme.listTitle)
                .font(theme.presentation.headerFontSize > 0 ? theme.titleFont : theme.font(.headline))
                .fontWeight(TGTheme.weight(theme.presentation.titleWeight))
                .foregroundStyle(theme.title)
                .tgReadableLines()
            if store.connection != "online" && !store.connection.isEmpty {
                Text(store.t("Conectando...")).font(theme.font(.caption)).foregroundStyle(theme.secondary)
                    .transition(.opacity)
            } else if theme.presentation.showOnline && !archive {
                Text(store.t("En linea")).font(theme.font(.caption)).foregroundStyle(theme.secondary)
            }
        }
        .animation(theme.spring, value: store.connection)
        .fixedSize()
        .accessibilityAddTraits(.isHeader)
    }

    @ToolbarContentBuilder
    private var toolbar: some ToolbarContent {
        // «Header alignment»: centred in the bar, or at its start, on the same line as «Edit» and
        // before it, without a glass capsule of its own.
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
        if editing.isEditing || (archive && canReorder) {
            ToolbarItem(placement: .topBarTrailing) {
                Button(store.t(editing.isEditing ? "Listo" : "Editar")) { toggleEditing() }
                    .font(theme.font(.body, bold: editing.isEditing))
            }
        }
        if !archive && theme.presentation.primaryAction == "compose" {
            ToolbarItem(placement: .topBarTrailing) {
                Button { compose() } label: { Image(systemName: "square.and.pencil").accessibilityLabel(store.t("Nuevo chat")) }
            }
        }
        if !archive {
            ToolbarItem(placement: .topBarTrailing) {
                Menu {
                    if !theme.floatingButton && theme.presentation.primaryAction != "compose" {
                        Button { compose() } label: { Label(store.t("Nuevo chat"), systemImage: "square.and.pencil") }
                    }
                    // 4.0.1: what the bottom tabs already open leaves the menu.
                    let tabs = TGTab.shown(store, theme)
                    if !tabs.contains(.contacts) {
                        Button { path.append(.contacts) } label: { Label(store.t("Contactos"), systemImage: "person.crop.circle") }
                    }
                    Button { store.contacts.form = .community(channel: false) } label: {
                        Label(store.t("Nuevo grupo"), systemImage: "person.3")
                    }
                    Button { store.contacts.form = .community(channel: true) } label: {
                        Label(store.t("New channel"), systemImage: "megaphone")
                    }
                    Button { path.append(.archive) } label: { Label(store.t("Archivados"), systemImage: "archivebox") }
                    // 4.2: with every tab hidden the bar is gone, so they come back from here (only when one is hidden).
                    if theme.tabBar && !store.hiddenTabs.isEmpty {
                        Button { store.hiddenTabs = [] } label: { Label(store.t("Show hidden tabs"), systemImage: "eye") }
                    }
                    Button { store.windows.listing = true } label: { Label(store.t("Windows"), systemImage: "macwindow.on.rectangle") }
                    if !tabs.contains(.news) {
                        Button { path.append(.news) } label: { Label(store.t("Noticias"), systemImage: "newspaper") }
                    }
                    if store.calls.historyOn && !tabs.contains(.calls) {
                        Button { path.append(.calls) } label: { Label(store.t("Calls"), systemImage: "phone") }
                    }
                    if store.storiesOn && !tabs.contains(.stories) {
                        Button { path.append(.stories) } label: { Label(store.t("Stories"), systemImage: "circle.dashed") }
                    }
                    Button { store.downloads.show() } label: { Label(store.t("Descargas"), systemImage: "arrow.down.circle") }
                    Button {
                        Task { if let me = await chats.savedMessages() { path.append(.chat(me)) } }
                    } label: { Label(store.t("Saved Messages"), systemImage: "bookmark") }
                    Button { Task { await chats.reconnect() } } label: {
                        Label(store.t("Reconnect"), systemImage: "arrow.triangle.2.circlepath")
                    }
                    if canReorder {
                        Button { toggleEditing() } label: { Label(store.t("Editar"), systemImage: "arrow.up.arrow.down") }
                    }
                    Divider()
                    if !tabs.contains(.settings) {
                        Button { path.append(.settings(nil)) } label: { Label(store.t("Ajustes"), systemImage: "gearshape") }
                    }
                    Menu {
                        Picker(store.t("Diseños"), selection: Binding(get: { theme.design },
                                                                      set: { id in Task { await store.setDesign(id) } })) {
                            ForEach(TGDesign.builtin) { design in Text(store.t(design.name)).tag(design.id) }
                        }
                    } label: { Label(store.t("Diseños"), systemImage: "paintpalette") }
                } label: {
                    Image(systemName: "ellipsis.circle").accessibilityLabel(store.t("More options"))
                }
            }
        }
    }
}

/// A row that dims under the finger, without the chevron of a settings list.
@available(iOS 17.0, *)
struct TGModernRowButtonStyle: ButtonStyle {
    @Environment(\.tgTheme) private var theme

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .background(configuration.isPressed ? theme.selected : .clear, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .animation(.easeOut(duration: 0.15), value: configuration.isPressed)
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
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgHero) private var hero

    // «Composición de la interfaz»: photos, times and counters on or off, photo size, preview lines,
    // the sizes of names, previews and metadata, «Title weight», «Row height» and its colours.
    private var look: TGPresentation { theme.presentation }

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        HStack(spacing: 12) {
            if look.listAvatars {
                TGModernChatAvatar(store: store, chat: chat, size: look.avatarSize > 0 ? look.avatarSize : compact ? 40 : 54,
                                   online: theme.listActivity && chat.online)
                    .tgHeroSource(hero, chat.id)
            }
            VStack(alignment: .leading, spacing: 3) {
                HStack(spacing: 4) {
                    if chat.kind == "group" || chat.kind == "channel" {
                        Image(systemName: chat.kind == "group" ? "person.2.fill" : "megaphone.fill")
                            .font(.caption2).foregroundStyle(theme.secondary)
                            .accessibilityLabel(store.t(chat.kind == "group" ? "Group" : "Channel"))
                    }
                    TGInlineLabel(store: store, text: chat.isSelf ? store.t("Saved Messages") : chat.name, emoji: chat.nameEmoji, status: chat.emojiStatus)
                        .font(look.nameFontSize > 0 ? theme.ems(1, px: look.nameFontSize) : theme.font(.body))
                        .fontWeight(TGTheme.weight(look.titleWeight))
                        .foregroundStyle(chat.isSelf ? theme.title : store.peerPalette.apply(chat.peerStyle).nameColor(dark: theme.dark) ?? theme.title).lineLimit(typeSize.isAccessibilitySize ? nil : 1)
                    // Phase 4b: the muted and pinned marks go unsaid, as in Clásico: the row's actions say it.
                    if chat.muted {
                        Image(systemName: "speaker.slash.fill").font(.caption2).foregroundStyle(theme.secondary)
                            .accessibilityHidden(true)
                    }
                    Spacer(minLength: 4)
                    if !typeSize.isAccessibilitySize { metadata }
                }
                // Phase 4b: with the accessibility text sizes the name takes the whole width (beside the time it was
                // hyphenated into four lines) and the time goes under it.
                if typeSize.isAccessibilitySize {
                    HStack(spacing: 4) { metadata }
                }
                if !compact {
                    HStack(alignment: .top, spacing: 6) {
                        preview.lineLimit(typeSize.isAccessibilitySize ? nil : look.previewLines).frame(maxWidth: .infinity, alignment: .leading)
                        if look.listBadges { badges }
                    }
                    if !tags.isEmpty { TGFolderTags(tags: tags, modern: true) }
                }
            }
        }
        .padding(.vertical, 2)
        .frame(minHeight: look.rowHeight)
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
    }

    private var previewFont: Font { look.previewFontSize > 0 ? theme.ems(1, px: look.previewFontSize) : theme.font(.subheadline) }

    /// The ticks and the time.
    @ViewBuilder
    private var metadata: some View {
        tick
        if look.listTimes {
            Text(TGChatTime.short(chat.date))
                .font(look.metadataFontSize > 0 ? theme.ems(0.8, px: look.metadataFontSize) : theme.font(.caption))
                .foregroundStyle(theme.secondary)
        }
    }

    @ViewBuilder
    private var preview: some View {
        // «Typing and online in the chat list» (advanced features) decides whether typing shows.
        // 4.0.1: what is being done (recording a voice message, sending a photo…), not only «Typing…».
        if typing && theme.listActivity {
            Text(doing ?? store.t("Typing…")).font(previewFont).foregroundStyle(theme.strong)
                .transition(.opacity)
        } else if !chat.draft.isEmpty {
            TGInlineLabel(store: store, text: chat.draft, emoji: chat.draftEmoji, prefix: Text(store.t("Draft") + ": ").foregroundStyle(theme.danger)).foregroundStyle(theme.secondary)
                .font(previewFont)
        } else {
            TGInlineLabel(store: store, text: chat.preview, emoji: chat.previewEmoji,
                          prefix: Text(chat.out && !chat.preview.isEmpty ? store.t("Tu") + ": " : "").foregroundStyle(theme.text))
                .foregroundStyle(theme.secondary)
                .font(previewFont)
        }
    }

    @ViewBuilder
    private var tick: some View {
        switch chat.status {
        // Phase 4b: a screen reader hears what went wrong, not marks; sent and read go unsaid, as in the chat.
        // 4.0.1: one tick sent, two read (it was a tick in a circle), as in Clásico and Telegram.
        case "read": TGModernTicks(read: true).frame(width: 17, height: 12).foregroundStyle(theme.strong).accessibilityHidden(true)
        case "sent": TGModernTicks(read: false).frame(width: 13, height: 12).foregroundStyle(theme.muted).accessibilityHidden(true)
        case "pending":
            Image(systemName: "clock").font(.caption2).foregroundStyle(theme.muted).accessibilityLabel(store.t("Pendiente de envio"))
        case "failed":
            Image(systemName: "exclamationmark.circle.fill").font(.caption).foregroundStyle(theme.danger)
                .accessibilityLabel(store.t("No enviado"))
        default: EmptyView()
        }
    }

    @ViewBuilder
    private var badges: some View {
        if chat.hasUnread {
            Text(chat.unread > 0 ? (chat.unread > 999 ? "999+" : String(chat.unread)) : " ")
                .font(theme.font(.caption, bold: true))
                .foregroundStyle(theme.background)
                .padding(.horizontal, 7).frame(minWidth: 22, minHeight: 22)
                .background(chat.muted ? theme.muted : theme.modernBadge, in: Capsule())
                .contentTransition(.numericText())
        } else if chat.pinned {
            Image(systemName: "pin.fill").font(.caption).foregroundStyle(theme.muted).rotationEffect(.degrees(45))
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
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let colors = TGChat.palette[chat.paletteIndex]
        let initials = Text(chat.initials).font(.system(size: size * 0.38, weight: .semibold, design: .rounded)).foregroundStyle(.white)
        ZStack {
            LinearGradient(colors: [Color(hex: colors.0), Color(hex: colors.1)], startPoint: .top, endPoint: .bottom)
            if chat.isSelf {
                Image(systemName: "bookmark.fill").font(.system(size: size * 0.4)).foregroundStyle(.white)
            } else if let photo = chat.photo, let account = store.account {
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
                TGOnlineDot(size: size, ring: theme.background)
                    .accessibilityLabel(store.t("Online"))
            }
        }
    }
}

/// The card the context menu lifts over the blurred list: who it is and the last message.
@available(iOS 17.0, *)
struct TGModernChatPeek: View {
    @ObservedObject var store: TGStore
    let chat: TGChat
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 12) {
                TGModernChatAvatar(store: store, chat: chat, size: 44)
                TGInlineLabel(store: store, text: chat.isSelf ? store.t("Saved Messages") : chat.name, emoji: chat.nameEmoji, status: chat.emojiStatus).font(theme.font(.headline, bold: true)).foregroundStyle(chat.isSelf ? theme.strong : store.peerPalette.apply(chat.peerStyle).nameColor(dark: theme.dark) ?? theme.strong)
            }
            TGModernBubble(text: chat.preview, out: chat.out, date: chat.date, store: store, emoji: chat.previewEmoji)
        }
        .padding(18)
        .frame(width: 320, alignment: .leading)
        .background(theme.background)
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
            Text(store.t("Nuevo chat")).accessibilityAddTraits(.isHeader).font(theme.font(.title3, bold: true)).foregroundStyle(theme.strong)
            TextField("", text: $value)
                .font(theme.font(.body)).foregroundStyle(theme.text)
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
        .task {
            // After the sheet has risen: focusing during its animation may leave the keyboard down.
            try? await Task.sleep(nanoseconds: 450_000_000)
            focused = true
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

    private let size: CGFloat = 58, margin: CGFloat = 20

    var body: some View {
        GeometryReader { proxy in
            let point = place(corner, in: proxy.size)
            Image(systemName: systemImage)
                .font(.system(size: 22, weight: .semibold))
                .foregroundStyle(theme.background)
                .frame(width: size, height: size)
                .background(theme.controlStrong, in: Circle())
                .tgButtonEffects(theme, Circle())
                .shadow(color: .black.opacity(lifted ? 0.35 : 0.2), radius: lifted ? 16 : 8, y: lifted ? 8 : 4)
                .scaleEffect(lifted ? 1.12 : 1)
                .position(x: point.x + drag.width, y: point.y + drag.height)
                .onTapGesture { TGHaptics.tap(); action() }
                .gesture(
                    DragGesture(minimumDistance: 6)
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
                .animation(theme.spring, value: lifted)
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
        let y = corner < 2 ? 150 + size / 2 : area.height - margin - size / 2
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

    var body: some View {
        if topic == nil {
            Button { chats.present(chats.request(.folders, peers: [chat.id])) } label: {
                Label(store.t("Add to folder"), systemImage: "folder.badge.plus")
            }
        }
        if chat.kind != "secret" {
            Button { chats.present(chats.request(.television(chat, topic), peers: [chat.id])) } label: {
                Label(store.t(topic == nil ? "Mostrar en Apple TV" : "Compartir con Apple TV"), systemImage: "appletv")
            }
        }
        if topic == nil {
            Button {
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
