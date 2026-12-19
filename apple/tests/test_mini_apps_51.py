"""5.1: mini apps that needed several tries, went blank after a redirect or a link, and a header of bare symbols."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IOS = (ROOT / 'native/ios/App/TGMiniApp.swift').read_text('utf-8')
APP = ROOT / 'native/android/App'


class MiniApps51(unittest.TestCase):
    def test_ios_retries_and_survives_lost_answers(self):
        run = IOS.split('    func run() async {', 1)[1].split('    func close()', 1)[0]
        self.assertIn('defer { if page == nil && !failed { requested = false } }', run)
        self.assertEqual(run.count('try await launch(colors)'), 2)
        self.assertIn('guard let result = try? await client.miniAppSession', run)
        self.assertIn('func retry()', IOS)
        self.assertIn('Button { app.retry() }', IOS)
        self.assertIn('.task(id: "\\(app.opened)-\\(app.attempt)")', IOS)

    def test_ios_redirect_and_turned_away_navigation(self):
        self.assertIn('if let from = home { rebridge(webView, from: from, to: url) }', IOS)
        failed = IOS.split('private func navigationFailed(', 1)[1].split('\n    }\n', 1)[0]
        self.assertIn('error.code == 102', failed)
        self.assertIn('if loading { failed = true }', failed)
        crash = IOS.split('func webViewWebContentProcessDidTerminate(', 1)[1].split('\n    }\n', 1)[0]
        self.assertIn('reloaded = true', crash)

    def test_ios_header_says_what_each_control_does(self):
        header = IOS.split('    private var header: some View {', 1)[1].split('    private var question', 1)[0]
        for key in ('"Close"', '"Back"', '"Settings"', '"Reload"', '"Expand"', '"Minimize"', '"More options"'):
            self.assertIn(key, header)
        self.assertIn('Menu {', header)
        self.assertNotIn('func control(', IOS)

    def test_ios_menu_button_does_not_blink(self):
        menu = IOS.split('struct TGMiniAppMenu: View {', 1)[1].split('struct TGMiniAppPresenter', 1)[0]
        self.assertIn('private static var known', menu)
        self.assertNotIn('            menu = nil\n            guard chat.kind', menu)

    def test_android_failure_offers_retry(self):
        apps = (APP / 'TGMiniApps.kt').read_text('utf-8')
        fail = apps.split('    fun fail() {', 1)[1].split('\n    }\n', 1)[0]
        self.assertIn('failed = true', fail)
        self.assertNotIn('showToast', fail)
        self.assertIn('fun retry(theme: TGTheme)', apps)
        self.assertIn('delay(800L)', apps)
        views = (APP / 'TGMiniAppViews.kt').read_text('utf-8')
        self.assertIn('"Mini app unavailable.", request.title, "Retry"', views)
        self.assertIn('produceState(apps.knownMenu(chat.id)', views)

    def test_android_header_has_words_and_a_menu(self):
        views = (APP / 'TGMiniAppViews.kt').read_text('utf-8')
        header = views.split('private fun TGMiniHeader(', 1)[1].split('private fun TGMiniActions(', 1)[0]
        self.assertNotIn('TGSymbolButton', header)
        for key in ('"Back"', '"Close"', '"Settings"', '"Reload"', '"Expand"', '"Minimize"', '"More options"'):
            self.assertIn(key, header)
        page = (APP / 'TGMiniAppPage.kt').read_text('utf-8')
        self.assertIn('fun land(destination: String)', page)
        self.assertIn('fun reload()', page)

    def test_reload_and_retry_are_translated(self):
        from tg_ascii_mobile import strings
        strings.install()
        from tg_ascii.translations import CATALOGUES
        self.assertEqual(CATALOGUES['es']['Reload'], 'Recargar')
        self.assertEqual(CATALOGUES['es']['Retry'], 'Reintentar')
        self.assertEqual(CATALOGUES['de']['Retry'], 'Erneut versuchen')
        self.assertIn('Reload', strings.NATIVE_LIST_KEYS)
        self.assertIn('Retry', strings.NATIVE_LIST_KEYS)


if __name__ == '__main__':
    unittest.main()
