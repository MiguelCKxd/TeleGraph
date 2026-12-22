// 4.0, phase 1: sign-in (phone, code, two-step password, QR, new account), lock and account choice.
// Same steps and texts as loginView, lockView and chooserView in app.js; native movement:
// each step slides in over the previous one, a wrong code shakes the field and taps the haptic engine.
// 4.0 alfa: the web's look: the logo, «[ Continuar ]», square fields with their label above.
import SwiftUI

@available(iOS 17.0, *)
struct TGLoginView: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme
    @Environment(\.openURL) private var openURL
    @State private var phone = ""
    @State private var code = ""
    @State private var password = ""
    @State private var shakes = 0
    @State private var forward = true
    @State private var shown: TGStage = .phone
    /// 5.1: the step whose field has the keyboard. One flag for every field was set before the steps swapped, so it
    /// stayed on the field leaving and the keyboard went down with it and came back; now it moves to the new field
    /// once that is on screen, and the keyboard stays up.
    @FocusState private var focused: TGStage?

    private static let order: [TGStage] = [.signup, .phone, .qr, .code, .password, .error]

    var body: some View {
        ScrollView {
            VStack(spacing: 22) {
                TGLogo(store: store).padding(.top, 48)
                Group {
                    switch shown {
                    case .phone: phoneStep
                    case .code: field(.code, store.t("Codigo de Telegram"), text: $code, help: store.t("Te hemos enviado el codigo a Telegram o por SMS."),
                                      content: .oneTimeCode, keyboard: .numberPad) { await store.submitCode(code) }
                    case .password: field(.password, store.t("Contraseña de verificacion en dos pasos"), text: $password, help: nil,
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
                    Text(failure).font(theme.ems(0.9)).foregroundStyle(theme.danger).multilineTextAlignment(.center)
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
                if notices.busy { TGSpinner(color: theme.strong, size: 1.4).padding(theme.emLength(0.8)).background(theme.panel) }
            }
        }
        .onAppear { shown = store.stage }
        .onChange(of: store.stage) { old, new in
            let from = Self.order.firstIndex(of: old) ?? 0, to = Self.order.firstIndex(of: new) ?? 0
            // 5.0.1: the direction is drawn first, so the step leaving takes it too (going back, it slid the wrong way).
            forward = to >= from
            DispatchQueue.main.async { withAnimation(theme.spring) { shown = new } }
        }
        .onChange(of: shown) { _, new in
            if [.code, .password, .phone].contains(new) { focused = new } else { focused = nil }
        }
        .onChange(of: store.failure) { _, failure in
            if failure != nil { withAnimation(theme.reduceMotion ? nil : .linear(duration: 0.4)) { shakes += 1 } }
        }
    }

    private var phoneStep: some View {
        VStack(spacing: 14) {
            TGHeading(store.t("Iniciar sesion"))
            field(.phone, store.t("Numero de telefono"), text: $phone, help: store.t("Include + and your country calling code. Example: +1 202 555 0123"),
                  content: .telephoneNumber, keyboard: .phonePad) { await store.submitPhone(phone) }
            TGButton(store.t("Entrar con codigo QR")) { Task { await store.startQR() } }
            TGButton(store.t("New account")) { Task { await store.signupHelp() } }
        }
    }

    private func field(_ step: TGStage, _ label: String, text: Binding<String>, help: String?, content: UITextContentType, keyboard: UIKeyboardType,
                       secure: Bool = false, submit: @escaping () async -> Void) -> some View {
        VStack(spacing: theme.emLength(0.8)) {
            TGLabeledField(label: label, help: help) {
                Group {
                    if secure { SecureField("", text: text) } else { TextField("", text: text) }
                }
                .textContentType(content)
                .keyboardType(keyboard)
                .tgField(focused: focused == step)
                .modifier(TGShake(shakes: CGFloat(shakes)))
                .focused($focused, equals: step)
                .submitLabel(.continue)
                .onSubmit { Task { await submit() } }
                .accessibilityLabel(label)
            }
            TGButton(store.t("Continuar"), primary: true) { Task { await submit() } }
                .disabled(text.wrappedValue.trimmingCharacters(in: .whitespaces).isEmpty)
        }
    }

    private var qrStep: some View {
        VStack(spacing: 18) {
            Text(store.t("Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo."))
                .font(theme.ems(1)).foregroundStyle(theme.textStyle).multilineTextAlignment(.center)
            ZStack {
                Rectangle().fill(.white)
                if let matrix = store.qr { TGQRCode(matrix: matrix).padding(14).transition(.scale.combined(with: .opacity)) }
                else { TGSpinner(color: .black, size: 1.4) }
            }
            .frame(width: 260, height: 260)
            .animation(theme.spring, value: store.qr)
            .accessibilityHidden(true)
            TGButton(store.t("Volver")) { Task { await store.cancelQR() } }
        }
    }

    private var signupStep: some View {
        VStack(spacing: 14) {
            TGHeading(store.t("New account"))
            Text(store.t("Create your account in the official Telegram app for iPhone or Android, then return here to sign in."))
                .font(theme.ems(1)).foregroundStyle(theme.textStyle).multilineTextAlignment(.center)
            TGButton(store.t("Open") + " Telegram (Android / iOS)", primary: true) { openURL(URL(string: "https://telegram.org/apps")!) }
            TGButton(store.t("Sign in again")) { Task { await store.signupBack() } }
        }
    }

    private var errorStep: some View {
        VStack(spacing: 14) {
            Text(store.coreError.isEmpty ? store.t("Error") : store.coreError)
                .font(theme.ems(1)).foregroundStyle(theme.danger).multilineTextAlignment(.center)
            TGButton(store.t("Reintentar"), primary: true) { Task { await store.retry() } }
        }
    }

    @ViewBuilder private var otherAccounts: some View {
        let others = store.accounts.filter { !$0.label.isEmpty && !$0.current }
        if !others.isEmpty && [.phone, .qr, .signup].contains(shown) {
            VStack(alignment: .leading, spacing: 8) {
                TGSectionTitle(store.t("Cuentas"))
                ForEach(others) { account in
                    TGButton(account.title) { Task { await store.select(account) } }
                }
            }
            .padding(.top, 10)
        }
    }
}

/// A form's heading (the web's h2).
@available(iOS 17.0, *)
struct TGHeading: View {
    let text: String
    @Environment(\.tgTheme) private var theme

    init(_ text: String) { self.text = text }

    var body: some View {
        Text(text).font(theme.ems(1.35, bold: true)).foregroundStyle(theme.textStyle).multilineTextAlignment(.center)
            .accessibilityAddTraits(.isHeader)
    }
}

/// The sign-in QR code drawn from the core's matrix, sharp at any size.
@available(iOS 17.0, *)
struct TGQRCode: View {
    let matrix: [[Bool]]
    @Environment(\.displayScale) private var scale

    var body: some View {
        Canvas { context, size in
            // Whole device pixels per cell, centred: no seams between neighbouring cells.
            let count = CGFloat(max(matrix.count, 1))
            let cell = max(1, (min(size.width, size.height) * scale / count).rounded(.down)) / scale
            let origin = CGPoint(x: ((size.width - cell * count) / 2 * scale).rounded() / scale,
                                 y: ((size.height - cell * count) / 2 * scale).rounded() / scale)
            var path = Path()
            for (y, row) in matrix.enumerated() {
                for (x, dark) in row.enumerated() where dark {
                    path.addRect(CGRect(x: origin.x + CGFloat(x) * cell, y: origin.y + CGFloat(y) * cell,
                                        width: cell, height: cell))
                }
            }
            context.fill(path, with: .color(.black))
        }
        .aspectRatio(1, contentMode: .fit)
    }
}

/// A short horizontal shake (a wrong code or password).
struct TGShake: GeometryEffect {
    var shakes: CGFloat
    var animatableData: CGFloat {
        get { shakes }
        set { shakes = newValue }
    }

    func effectValue(size: CGSize) -> ProjectionTransform {
        ProjectionTransform(CGAffineTransform(translationX: 8 * sin(shakes * .pi * 4), y: 0))
    }
}

@available(iOS 17.0, *)
struct TGLockView: View {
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
            TGLogo(store: store).modifier(TGShake(shakes: CGFloat(shakes)))
            Text(store.t("Unlock your messages")).font(theme.ems(1)).foregroundStyle(theme.muted)
            TGLabeledField(label: store.t("PIN o contraseña")) {
                SecureField("", text: $pin)
                    .textContentType(.password)
                    .tgField(focused: focused)
                    .modifier(TGShake(shakes: CGFloat(shakes)))
                    .focused($focused)
                    .submitLabel(.go)
                    .onSubmit(unlock)
                    .accessibilityLabel(store.t("PIN o contraseña"))
            }
            TGButton(store.t("Unlock"), primary: true, action: unlock).tgDisabledWhileBusy(store, also: pin.isEmpty)
            if device {
                TGButton(store.t("Use device authentication")) { Task { await store.unlockWithDevice() } }
            }
            if let failure = store.failure {
                Text(failure).font(theme.ems(0.9)).foregroundStyle(theme.danger).multilineTextAlignment(.center)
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
struct TGChooserView: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme
    @State private var ask = true

    var body: some View {
        VStack(spacing: theme.emLength(1)) {
            TGLogo(store: store).padding(.top, 40)
            Text(store.t("Choose account")).font(theme.ems(1.17, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                .accessibilityAddTraits(.isHeader)
            ScrollView {
                VStack(spacing: 0) {
                    ForEach(Array(store.accounts.enumerated()), id: \.element.id) { index, account in
                        Button { Task { await store.choose(account, ask: ask) } } label: {
                            HStack(spacing: theme.emLength(0.6)) {
                                TGAccountAvatar(store: store, account: account)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(account.title).font(theme.ems(1, bold: true)).foregroundStyle(theme.titleStyle)
                                    if !account.alias.isEmpty {
                                        Text(account.label).font(theme.ems(0.85)).foregroundStyle(theme.secondaryStyle)
                                    }
                                }
                                Spacer(minLength: 0)
                                // 5.1: the chosen account says it is opening while the core gets it ready.
                                if store.chosen == account.key { TGSpinner(color: theme.muted).accessibilityHidden(true) }
                            }
                            .padding(theme.emLength(0.7))
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(TGItemPressStyle())
                        .accessibilityValue(store.chosen == account.key ? store.t("Conectando...") : "")
                        .tgSeparator(theme, style: index < store.accounts.count - 1 ? "dashed" : "none", color: theme.line)
                    }
                }
                .overlay(Rectangle().stroke(theme.line, lineWidth: 1))
                .frame(maxWidth: theme.emLength(26))
                .padding(.horizontal, theme.emLength(1))
            }
            // 5.1: a choice that failed says so here (it only buzzed).
            if let failure = store.failure {
                Text(failure).font(theme.ems(0.9)).foregroundStyle(theme.danger).multilineTextAlignment(.center)
                    .padding(.horizontal, theme.emLength(1))
            }
            HStack(spacing: theme.emLength(0.4)) {
                TGToggle(isOn: $ask, label: store.t("Choose account at startup when several are saved"))
                Text(store.t("Choose account at startup when several are saved")).font(theme.ems(0.85)).foregroundStyle(theme.textStyle)
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, 24).padding(.bottom, 12)
        }
        .tgDisabledWhileBusy(store, also: store.chosen != nil)
        .onAppear { ask = store.settings["ask_account_startup"]?.bool != false }
    }
}

/// The account's photo from /account-avatar, over its initials while it loads or when there is none.
@available(iOS 17.0, *)
struct TGAccountAvatar: View {
    @ObservedObject var store: TGStore
    let account: TGAccount
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let size = theme.emLength(2.6)
        // 5.1: through the app's picture cache (AsyncImage kept nothing, so the initials showed each time first).
        TGCachedImage(url: store.client.resource("/account-avatar", ["account": account.key]), side: size) {
            Group {
                if let initial = account.title.first(where: \.isLetter) {
                    Text(String(initial).uppercased()).font(.system(size: size * 0.38, weight: .semibold))
                } else {
                    Image(systemName: "person.fill").font(.headline)
                }
            }
            .foregroundStyle(.white)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(LinearGradient(colors: [Color(hex: "#5caffa"), Color(hex: "#408acf")], startPoint: .top, endPoint: .bottom))
            .frame(width: size, height: size)
            .clipShape(Circle())
        }
        .frame(width: size, height: size)
        .clipShape(theme.buttonShape)
        .accessibilityHidden(true)
    }
}
