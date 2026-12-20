"""Run Swift's real link recognizer, origin checks and bridge parser without a simulator."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest


IOS = Path(__file__).resolve().parents[1] / 'native/ios'
APP = IOS / 'App'
MINI = (APP / 'TGMiniApp.swift').read_text('utf-8')
CLIENT = (IOS / 'TGClient.swift').read_text('utf-8')


class MiniAppIOS(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift')
    def test_links_security_origins_and_bridge_messages(self):
        types = CLIENT[CLIENT.index('public enum JSONValue:'):CLIENT.index('public enum TGClientError:')]
        parser = MINI[MINI.index('enum TGMiniLinks'):MINI.index('@available')]
        rich = (APP / 'TGRichText.swift').read_text('utf-8')
        links = rich[rich.index('public struct TGTextLink:'):rich.index('/// A stretch')]
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'mini'
            source = 'import Foundation\n' + types + parser + links + r'''
for message in ["Mira t.me/Weather/Store", "En telegram.me/Weather?startapp", "En tg://resolve?domain=Weather&appname=Store"] {
    let text = TGTextLink.find(message).first!.link.target
    precondition(TGMiniLinks.bot(URL(string: text)!) == "Weather")
}
for host in ["t.me", "telegram.me", "www.t.me", "www.telegram.me"] {
    for name in ["/MyBot?startapp", "/MyBot?startapp=", "/MyBot?mode=compact&startapp=abc",
                 "/MyBot/Store", "/MyBot/Store_2/?startapp=value", "/MyBot/Shop?mode=fullscreen"] {
        precondition(TGMiniLinks.bot(URL(string: "https://" + host + name)!) == "MyBot")
    }
}
for value in ["tg://resolve?domain=Weather&appname=store", "tg://resolve?startapp&domain=Weather",
              "http://T.ME/Weather/main"] {
    precondition(TGMiniLinks.bot(URL(string: value)!) == "Weather")
}
for bad in ["https://t.me/Weather", "https://t.me/MyBot/124", "https://t.me/MyBot/post/33", "https://t.me/+token",
            "https://t.me/MyBot/APP//", "https://t.me/MyBot?start=script", "https://t.me/Bot/%2Ftest",
            "https://user@t.me/MyBot/store", "https://t.me:8080/MyBot/shop", "https://t.me.evil.org/MyBot/shop",
            "https://t.me/MyBot/__foo", "tg://resolve?domain=Weather&appname=5", "tg://resolve?domain=A&domain=B&startapp",
            "tg://join?domain=Weather&startapp", "https://t.me/Weather?startapp&startapp=X", "file://t.me/Bot/store",
            "https://t.me/abcdefghijklmnopqrstuvwxyzABCDEFG?startapp", "https://t.me/9foo/Main",
            "https://t.me/Bot/main?mode=bad", "https://t.me/Bot?startapp=%20", "https://t.me/Bot/App?mode=&mode=compact",
            "https://t.me/Bot?startapp=" + String(repeating: "a", count: 513)] {
    if let url = URL(string: bad) { precondition(TGMiniLinks.bot(url) == nil, bad) }
}
for name in ["addlist", "addtheme", "share", "c", "s", "iv", "bg", "login", "proxy", "socks", "addstickers",
             "addemoji", "joinchat", "giftcode", "boost", "contact", "invoice", "setlanguage", "confirmphone",
             "m", "nft", "a", "k", "msg", "msg_url", "gift", "premium_offer", "settings"] {
    precondition(TGMiniLinks.bot(URL(string: "https://t.me/" + name.uppercased() + "/Sample")!) == nil)
}
for bad in ["http://mini.example.com/", "https://127.0.0.1:8080/app", "https://[::1]/app", "https://LOCALHOST",
            "https://test.localhost/", "https://test.local/", "https://test.lan/", "https://internal/",
            "https://user:pass@mini.example.com", "https://127.1", "https://0x7f.0x00.0x00.0x01",
            "https://2130706433", "https://invalid-.org/", "https://x..org/", "https://web.test:99999/",
            "file:///tmp/foo", "javascript:void(0)", "https://[::ffff:127.0.0.1]/"] {
    if let url = URL(string: bad) { precondition(!TGMiniLinks.secure(url), bad) }
}
let origin = URL(string: "https://mini.example.com/start#signed")!
precondition(TGMiniLinks.matches(origin, scheme: "https", host: "Mini.Example.com", port: 0))
precondition(TGMiniLinks.matches(origin, scheme: "https", host: "mini.example.com", port: 443))
precondition(!TGMiniLinks.matches(origin, scheme: "http", host: "mini.example.com", port: 443))
precondition(!TGMiniLinks.matches(origin, scheme: "https", host: "example.com", port: 443))
precondition(!TGMiniLinks.matches(origin, scheme: "https", host: "mini.example.com", port: 444))
let main = TGMiniEvent(#"{"eventType":"web_app_setup_main_button","eventData":{"text":"Comprar","is_visible":true}}"#)
precondition(main?.data["text"]?.string == "Comprar" && main?.data["is_visible"]?.bool == true)
var buttons = TGMiniButtons()
let blank = TGMiniButtons()
precondition(buttons.main == nil && buttons.secondary == nil)
let hideMain = TGMiniEvent(#"{"eventType":"web_app_setup_main_button","eventData":{"is_visible":false,"text":"Continue"}}"#)!
let hideSecondary = TGMiniEvent(#"{"eventType":"web_app_setup_secondary_button","eventData":{"is_visible":false,"text":"Cancel"}}"#)!
buttons.receive(hideMain)
buttons.receive(hideSecondary)
precondition(buttons == blank)
buttons.receive(main!)
buttons.receive(TGMiniEvent(#"{"eventType":"web_app_setup_secondary_button","eventData":{"is_visible":true,"text":"  Aplazar "}}"#)!)
precondition(buttons.main?["text"]?.string == "Comprar" && buttons.secondary?["text"]?.string == "Aplazar")
buttons.receive(hideMain)
precondition(buttons.main == nil && buttons.secondary != nil)
buttons.receive(hideSecondary)
precondition(buttons == blank)
for payload in [#"{}"#, #"{"is_visible":null}"#, #"{"is_visible":"false","text":"Continue"}"#,
                #"{"text":"Continue"}"#, #"{"is_visible":true,"text":"  "}"#, #"{"is_visible":true,"text":"\u200b"}"#] {
    buttons.receive(main!)
    buttons.receive(TGMiniEvent(#"{"eventType":"web_app_setup_main_button","eventData":\#(payload)}"#)!)
    precondition(buttons == blank)
}
precondition(TGMiniEvent(#"{"eventType":"web_app_ready"}"#)?.type == "web_app_ready")
precondition(TGMiniEvent(#"{"eventType":"web_app_open_link","eventData":"wrong"}"#) == nil)
precondition(TGMiniEvent(["eventType":"web_app_ready"]) == nil)
precondition(TGMiniEvent(#"{"eventType":"anything"}"#) == nil)
precondition(TGMiniEvent(String(repeating: "x", count: 65537)) == nil)
precondition(TGMiniEvent.color("#aBc128") == "#aBc128" && TGMiniEvent.color("green") == nil)
'''
            subprocess.run(['swiftc', '-swift-version', '6', '-', '-o', exe], input=source, text=True, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires WebKit')
    def test_resource_rules_compile_in_a_private_store(self):
        rules = MINI[MINI.index('    private static func makeRules()'):MINI.index('    private func launch(')]
        rules = rules.replace('WKContentRuleListStore.default()',
                              'WKContentRuleListStore(url: URL(fileURLWithPath: CommandLine.arguments[1]))')
        program = '''
import Foundation
import WebKit
@main @MainActor struct Test {
''' + rules + '''
    static func main() async throws { _ = try await makeRules() }
}
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'rules'
            subprocess.run(['swiftc', '-swift-version', '6', '-parse-as-library', '-', '-o', exe],
                           input=program, text=True, check=True)
            subprocess.run([exe, work], check=True, timeout=15, env={**os.environ, 'HOME': work, 'CFFIXED_USER_HOME': work})

    def test_launch_paths_are_shared_and_non_retriable(self):
        for path in ('TGChatView.swift', 'TGModernChatView.swift', 'TGWindowsViews.swift'):
            chat = (APP / path).read_text('utf-8')
            self.assertIn('TGMiniAppMenu(store:', chat)
            self.assertIn('TGBotKeyboard(store:', chat)
        for path in ('TGRootView.swift', 'TGRichText.swift', 'TGMessageMenu.swift', 'TGQRCode.swift'):
            self.assertIn('store.openMiniApp(', (APP / path).read_text('utf-8'))
        self.assertIn('message: message.id, key: key', (APP / 'TGChatExtras.swift').read_text('utf-8'))
        self.assertIn('method != "mini_app_open", method != "mini_app_session"', CLIENT)
        store = (APP / 'TGStore.swift').read_text('utf-8')
        self.assertIn('case "mini_app_closed":', store)
        self.assertIn('miniApp?.session == session', store)

    def test_isolated_browser_and_account_bound_session(self):
        for required in ('client.bound(to: account)', 'store.revision == revision', 'message.frameInfo.isMainFrame',
                         'message.webView === browser', 'message.frameInfo.securityOrigin', 'TGMiniLinks.matches(',
                         'config.websiteDataStore = .nonPersistent()', 'config.userContentController.add(page.rules)',
                         'forMainFrameOnly: true', 'removeScriptMessageHandler(forName: "TeleGraph")',
                         'action: "send"', 'guard simple, !sending', 'action: "close"', 'action: "prolong"',
                         'Task.sleep(for: .seconds(50))', 'arguments: ["name": event, "data": data]'):
            self.assertIn(required, MINI)
        for forbidden in ('client.resource(', 'client.base', 'loadHTMLString(', 'X-TG-Token', 'evaluateJavaScript(',
                          'UIPasteboard', 'decisionHandler(.grant)'):
            self.assertNotIn(forbidden, MINI)
