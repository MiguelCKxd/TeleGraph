// 4.0: the native interface's root and its first screens: start, sign-in, lock and account choice
// (phase 1), then the chat list (phase 2a, TGChatListView.swift). The rest: native/PANTALLAS-4.0.md.
// 4.0 «Diseños»: «Clásico» draws TeleGraph's own pieces (TGTerminal.swift), «Moderno» the system's
// (TGModern.swift); the root shows the screens of the design in `theme.design`.
import SwiftUI

@available(iOS 17.0, *)
public struct TGRootView: View {
    @ObservedObject var store: TGStore

    public init(store: TGStore) { self.store = store }

    private enum Screen: Hashable { case starting, lock, chooser, login, ready }

    private var screen: Screen {
        if !store.started { return .starting }
        if store.locked { return .lock }
        switch store.stage {
        case .chooseAccount: return .chooser
        case .ready: return .ready
        case .loading: return store.cachedStart ? .ready : .starting
        default: return .login
        }
    }

    public var body: some View {
        ZStack {
            store.theme.background.ignoresSafeArea()
            if store.theme.modern {
                switch screen {
                case .starting: TGModernStartingView(store: store).transition(.opacity)
                case .lock: TGModernLockView(store: store).transition(.opacity.combined(with: .scale(scale: 1.04)))
                case .chooser: TGModernChooserView(store: store).transition(.opacity)
                case .login: TGModernLoginView(store: store).transition(.opacity)
                case .ready: TGModernHomeView(store: store).transition(.opacity.combined(with: .scale(scale: 0.98)))
                }
            } else {
                switch screen {
                case .starting: TGStartingView(store: store).transition(.opacity)
                case .lock: TGLockView(store: store).transition(.opacity.combined(with: .scale(scale: 1.04)))
                case .chooser: TGChooserView(store: store).transition(.opacity)
                case .login: TGLoginView(store: store).transition(.opacity)
                case .ready: TGHomeView(store: store).transition(.opacity.combined(with: .scale(scale: 0.98)))
                }
            }
        }
        .animation(store.theme.spring, value: screen)
        .environment(\.tgTheme, store.theme)
        .environment(\.layoutDirection, store.rtl ? .rightToLeft : .leftToRight)
        .preferredColorScheme(store.theme.dark ? .dark : .light)
        .tint(store.theme.strong)
        .overlay(alignment: store.theme.modern ? .top : .bottom) {
            // 5.0.1: Moderno's notice slides in too (it appeared at once when set without an animation).
            if store.theme.modern { TGModernToast(store: store) } else { TGToast(store: store) }
        }
        // Phase 3w: a new message while the app is open, over every screen of the app in use.
        .overlay(alignment: .top) {
            if screen == .ready {
                if store.theme.modern { TGModernNoticeBanner(store: store, notices: store.notices) }
                else { TGNoticeBanner(store: store, notices: store.notices) }
            }
        }
        // Phase 3w: a link that leaves for another app does not lock TeleGraph meanwhile.
        .environment(\.openURL, OpenURLAction { url in
            if tgIsFolderLink(url) { store.folderLink = url.absoluteString; return .handled }
            if store.openMiniApp(url) { return .handled }
            store.expectExternal()
            return .systemAction(url)
        })
        // 4.2: a chat folder link, from a message, a profile or another app.
        .sheet(isPresented: Binding(get: { store.folderLink != nil }, set: { if !$0 { store.folderLink = nil } })) {
            if let link = store.folderLink {
                TGFolderJoinSheet(store: store, url: link, modern: store.theme.modern).environment(\.tgTheme, store.theme)
            }
        }
        .onOpenURL { url in if tgIsFolderLink(url) { store.folderLink = url.absoluteString } }
        .modifier(TGMiniAppPresenter(store: store))
        .onAppear { store.start() }
    }
}

/// The launch screen: the app's logo over «Conectando...» and the spinner, as the web's start.
@available(iOS 17.0, *)
struct TGStartingView: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(spacing: theme.emLength(1.2)) {
            TGLogo(store: store)
            HStack(spacing: theme.emLength(0.4)) {
                Text(store.t("Conectando...")).font(theme.ems(1)).foregroundStyle(theme.muted)
                TGSpinner(color: theme.muted)
            }
        }
    }
}

/// «TeleGraph» (or the name the person gave the app) in the app's typeface.
@available(iOS 17.0, *)
struct TGWordmark: View {
    @Environment(\.tgTheme) private var theme

    var body: some View {
        Text(theme.name)
            .font(theme.ems(2, bold: true))
            .foregroundStyle(theme.strong)
            .accessibilityAddTraits(.isHeader)
    }
}

/// Short messages from the core (`toast` events): near the bottom, on the panel colour inside a line
/// of the text colour (`.toast`); they rise in and leave alone.
@available(iOS 17.0, *)
struct TGToast: View {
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
        if let text = notices.toast {
            Text(text)
                .font(theme.ems(1))
                .foregroundStyle(theme.text)
                .multilineTextAlignment(.center)
                .padding(.horizontal, theme.emLength(0.9)).padding(.vertical, theme.emLength(0.6))
                .frame(maxWidth: .infinity)
                .background(theme.panel, in: theme.menuShape)
                .overlay(theme.menuShape.stroke(theme.text, lineWidth: 1))
                .padding(.horizontal, theme.emLength(0.8))
                .padding(.bottom, theme.emLength(5.5))
                .transition(.move(edge: .bottom).combined(with: .opacity))
                .onTapGesture { notices.toast = nil }
                .task(id: text) {
                    try? await Task.sleep(nanoseconds: 3_000_000_000)
                    if notices.toast == text { withAnimation(theme.spring) { notices.toast = nil } }
                }
                .accessibilityAddTraits(.isStaticText)
        }
    }
}
