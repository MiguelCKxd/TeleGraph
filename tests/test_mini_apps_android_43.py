"""Android Mini App routing, secure WebView boundaries and chat integration."""
import ast
import importlib.util
import re
import runpy
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class MiniAppsAndroid(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_routes_origins_and_messages(self):
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'MiniChecks.kt'
            rich = (APP / 'TGRichText.kt').read_text('utf-8')
            links = Path(work) / 'TextLink.kt'
            links.write_text('package org.tgas.nativeui\n' +
                             rich[rich.index('data class TGTextLink('):rich.index('/** A stretch')], encoding='utf-8')
            runner.write_text(r'''
package org.tgas.nativeui
import org.json.JSONObject

fun main() {
    val policy = TGMiniAppPolicy
    for (text in listOf("t.me/News_bot?startapp", "https://t.me/News_bot/App", "telegram.me/News_bot/App",
        "tg://resolve?domain=News_bot&appname=App", "tg://resolve?domain=News_bot&startapp=ok")) {
        check(TGTextLink.mayContainLink(text))
        check(policy.link(TGTextLink.find(text).single().second.target)?.bot == "News_bot") { text }
    }
    check(TGTextLink.find("tg://resolve?domain=User").isEmpty())
    for (host in listOf("t.me", "telegram.me", "www.t.me", "www.telegram.me")) {
        check(policy.link("https://$host/noSuffix?startapp") == TGMiniLink("noSuffix", "https://t.me/noSuffix?startapp="))
        check(policy.link("http://$host/Example_bot/App_12/")?.url == "https://t.me/Example_bot/App_12")
        check(policy.link("HTTPS://$host/F/?mode=fullscreen&startapp=A%2DB_c")?.url ==
            "https://t.me/F?startapp=A-B_c&mode=fullscreen")
    }
    check(policy.link("tg://resolve?domain=Sample&appname=Chat&startapp=ok&mode=compact")?.url ==
        "https://t.me/Sample/Chat?startapp=ok&mode=compact")
    check(policy.link("tg://resolve?appname=Mini&domain=Example")?.url == "https://t.me/Example/Mini")
    check(policy.link("tg://resolve?domain=Example&startapp")?.url == "https://t.me/Example?startapp=")
    check(policy.link("https://t.me/" + "a".repeat(32) + "?startapp=" + "a".repeat(512)) != null)
    for (route in listOf("addlist", "addtheme", "share", "c", "s", "iv", "bg", "login", "proxy", "socks",
        "addstickers", "addemoji", "joinchat", "giftcode", "boost", "contact", "invoice", "setlanguage",
        "confirmphone", "m", "nft", "a", "k", "msg", "msg_url", "gift", "premium_offer", "settings")) {
        check(policy.link("https://t.me/$route/invite") == null)
        check(policy.link("https://t.me/" + route.uppercase() + "?startapp") == null)
    }
    for (bad in listOf(
        "https://t.me/Bot", "https://t.me/User?start=bot", "https://t.me/Channel/1234",
        "https://t.me/Bot/app/extra", "https://t.me/Bot/%2Fapp", "https://t.me/Bot/app//",
        "https://t.me/@Bot?startapp", "https://t.me/Bot?xstartapp", "https://t.me/Bot#?startapp",
        "https://t.me/Bot?startapp=x&startapp=y", "https://t.me/Bot?startapp=%0a",
        "https://t.me/Bot?startapp=x&mode=invalid", "https://t.me/Bot/App?" + "x=1&".repeat(41),
        "https://t.me/Bot?startapp=" + "a".repeat(513), "https://t.me/" + "A".repeat(33) + "/app",
        "https://t.me.example.org/Bot/App", "https://t.me@evil.test/Bot/App", "https://evil@t.me/Bot/App",
        "https://t.me:8080/Bot/App", "tg://openmessage?domain=Bot&appname=Mini",
        "tg://resolve?domain=Bot", "tg://resolve?domain=Bot&appname=_App",
        "tg://resolve?domain=First&domain=Second&startapp=abc", "file://t.me/Bot/App"
    )) check(policy.link(bad) == null) { bad }
    check(policy.origin("https://web.ONE.example:443/a?query#tgWebAppData=x") == "https://web.one.example")
    check(policy.origin("https://web.example:8443/path") == "https://web.example:8443")
    // 5.0.1: what browsers accept in a path or query must not cost the request its origin.
    check(policy.origin("https://fonts.googleapis.com/css?family=Roboto:400|Open+Sans") == "https://fonts.googleapis.com")
    check(policy.origin("https://api.example.com/v1/items?filter[a]=1&q={x}^`x`") == "https://api.example.com")
    for (bad in listOf("http://public.test/", "javascript:alert(1)", "file:///tmp/index", "content://example.org",
        "https://localhost/", "https://127.0.0.1:8080", "https://0177.1", "https://0x7f.0x1/",
        "https://[::1]:80", "https://2130706433", "https://10.0.2.2/", "https://dev.local",
        "https://test.localhost", "https://dev.home.arpa", "https://user@example.com",
        "https://test.example:70000", "https://test.example:0", "https://test.example\\@target.test/",
        "https://test.example.\n", "https://test.example./")) check(policy.origin(bad) == null) { bad }
    val raw = """{"eventType":"web_app_setup_main_button","eventData":{"text":"Continue","is_visible":true,
        "color":"#11AAFF","text_color":"invalid","is_active":false,"is_progress_visible":true}}"""
    val event = checkNotNull(TGMiniEvent.read(raw))
    val button = checkNotNull(TGMiniButton.from(event.data))
    check(!button.enabled && button.progress && button.foreground == null && button.background == "#11AAFF")
    check(TGMiniButton.from(JSONObject().put("is_visible", false).put("text", "hidden")) == null)
    for (flag in listOf("true", "TRUE", 1, JSONObject.NULL, false)) {
        check(TGMiniButton.from(JSONObject().put("is_visible", flag).put("text", "Confirmar")) == null)
    }
    for (label in listOf("", " ", "\t\n", "\u200B\u200D\uFEFF\u2800", "\u200c".repeat(64) + "a",
        "\u2067\u2069\uFE0F", 77, JSONObject.NULL)) {
        check(TGMiniButton.from(JSONObject().put("is_visible", true).put("text", label)) == null)
    }
    for (label in listOf("Cancelar", "Confirmar", "👩‍💻", "بله")) {
        check(TGMiniButton.from(JSONObject().put("is_visible", true).put("text", label))?.text == label)
    }
    check(TGMiniButton.from(JSONObject().put("text", "Cancelar")) == null)
    check(TGMiniEvent.read(raw + "trailing") == null)
    check(TGMiniEvent.read(raw.replace("web_app_", "invalid_")) == null)
    val document = TGMiniDocument<Any>()
    val old = Any()
    val next = Any()
    val secondary = raw.replace("main_button", "secondary_button")
    check(document.accept(old, raw) == null)
    document.accept(old, TGMiniDocument.START)
    check(document.accept(old, raw) != null && document.accept(old, secondary) != null)
    document.reset()
    document.accept(old, TGMiniDocument.START)
    check(document.accept(old, raw) == null)
    document.accept(next, TGMiniDocument.START)
    check(document.accept(old, secondary) == null && document.accept(next, secondary) != null)
    document.reset()
    check(document.current == null)
    check(TGMiniEvent.read("{}") == null && TGMiniEvent.read(raw.repeat(2000)) == null)
    check(TGMiniEvent.read("""{"eventType":"web_app_close","eventData":"{}"}""") == null)
    val js = TGMiniEvent.script("https://test.example", "viewport_changed",
        JSONObject().put("value", "\"</script>\n\u2028"))
    check("window.location.origin === " in js && "JSON.parse(" in js && '\n' !in js && '\u2028' !in js)
}
''', encoding='utf-8')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib',
                            '-no-reflect', '-classpath', libs, '-d', work, APP / 'TGMiniAppPolicy.kt',
                            APP / 'TGMiniAppBridge.kt', links, runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.MiniChecksKt'], check=True)

    def test_webview_is_credential_free_and_bound_to_the_main_origin(self):
        web = (APP / 'TGMiniAppWeb.kt').read_text('utf-8')
        for fragment in ('DOCUMENT_START_SCRIPT', 'WEB_MESSAGE_LISTENER', 'setOf(origin)',
                         'sender === view', 'main &&', 'TGMiniAppPolicy.origin(sourceOrigin.toString()) == origin',
                         'shouldOverrideUrlLoading', 'shouldInterceptRequest', 'request.hasGesture()',
                         'MIXED_CONTENT_NEVER_ALLOW', 'allowFileAccess = false', 'allowContentAccess = false',
                         'request.deny()', 'web.destroy()', 'web.onPause()', 'web.onResume()'):
            self.assertIn(fragment, web)
        for forbidden in ('addJavascriptInterface', 'client.base', 'client.resource', 'X-TG-Token', 'request.grant'):
            self.assertNotIn(forbidden, web)
        self.assertLess(web.index('addWebMessageListener'), web.index('addDocumentStartJavaScript'))
        self.assertLess(web.index('addDocumentStartJavaScript'), web.index('internal fun TGMiniBrowser('))
        # 5.1: the bridge goes in (through listen) before the page loads, and again after a redirect at launch.
        self.assertLess(web.index('    listen(web)\n'), web.index('web.loadUrl(url)'))
        self.assertIn('request.isRedirect && page.firstLoad', web)

    def test_buttons_reset_with_document_and_only_occupy_space_when_requested(self):
        web = (APP / 'TGMiniAppWeb.kt').read_text('utf-8')
        page = (APP / 'TGMiniAppPage.kt').read_text('utf-8')
        views = (APP / 'TGMiniAppViews.kt').read_text('utf-8')
        apps = (APP / 'TGMiniApps.kt').read_text('utf-8')
        self.assertIn('TGMiniDocument.bootstrap', web)
        self.assertIn('document.accept(proxy, it)', web)
        self.assertIn('page.resetControls()', web.split('override fun onPageStarted', 1)[1].split('override fun onPageFinished', 1)[0])
        self.assertNotIn('resetControls()', web.split('override fun shouldOverrideUrlLoading', 1)[1].split('override fun shouldInterceptRequest', 1)[0])
        self.assertIn('resetControls()', page.split('fun reload()', 1)[1].split('web.reload()', 1)[0])
        reset = page.split('fun resetControls()', 1)[1].split('fun receive(', 1)[0]
        for fragment in ('document.reset()', 'main = null', 'secondary = null', 'bottom = null'):
            self.assertIn(fragment, reset)
        for action in ('close', 'fail'):
            self.assertIn('previous?.resetControls()', apps.split(f'fun {action}()', 1)[1].split('page = null', 1)[0])
        self.assertIn('val hasActions = page.main != null || page.secondary != null', views)
        self.assertIn('TGMiniActions(page)', views.split('if (hasActions) {', 1)[1].split('}', 1)[0])
        self.assertNotIn('windowInsetsBottomHeight', views)

    def test_external_filters_and_reserved_telegram_routes(self):
        source = (ROOT / 'tools/patch_ids.py').read_text('utf-8')
        add_links = next(node for node in ast.parse(source).body
                         if isinstance(node, ast.FunctionDef) and node.name == 'android_mini_links')
        methods = {'re': re}
        exec(compile(ast.Module(body=[add_links], type_ignores=[]), 'filters', 'exec'), methods)
        patch = methods['android_mini_links']
        reserved = runpy.run_path(str(ROOT / 'src/tg_ascii_mobile/mini_apps.py'))['_RESERVED']
        ns = '{http://schemas.android.com/apk/res/android}'
        with tempfile.TemporaryDirectory() as work:
            res = Path(work)
            manifest = patch('<manifest xmlns:android="http://schemas.android.com/apk/res/android">'
                             '<application></application></manifest>', res, reserved)
            self.assertEqual(patch(manifest, res, reserved), manifest)
            activity = ET.fromstring(manifest).find('application/activity')
            self.assertEqual(activity.get(ns + 'enabled'), '@bool/tg_mini_links')
            for folder, flag in [('values', 'false'), ('values-v35', 'true')]:
                self.assertEqual(ET.parse(res / folder / 'tg_mini_links.xml').findtext('bool'), flag)
            web, resolve = activity.findall('intent-filter')
            self.assertEqual({tag.get(ns + 'host') for tag in web.findall('data')} - {None},
                             {'t.me', 'telegram.me', 'www.t.me', 'www.telegram.me'})
            self.assertEqual({tag.get(ns + 'host') for tag in resolve.findall('data')} - {None}, {'resolve'})

            def matches(route, query=''):
                for group in web.findall('uri-relative-filter-group'):
                    path = next(tag.get(ns + 'pathAdvancedPattern') for tag in group if ns + 'pathAdvancedPattern' in tag.attrib)
                    if (re.fullmatch(path, route) and all(tag.get(ns + 'query', query) == query
                            and query.startswith(tag.get(ns + 'queryPrefix', '')) for tag in group)):
                        return group.get(ns + 'allow') == 'true'
                return False

            for key in reserved:
                self.assertFalse(matches('/' + key.upper() + '/invite'))
                self.assertFalse(matches('/' + key, 'startapp=1'))
            self.assertFalse(matches('/User'))
            self.assertFalse(matches('/Channel/1234'))
            self.assertFalse(matches('/User', 'start=1'))
            self.assertTrue(matches('/WidgetBot', 'startapp'))
            self.assertTrue(matches('/Example/', 'startapp=xyz'))
            self.assertTrue(matches('/Example/Widget/'))

    def test_account_bound_launchers_lifecycle_and_events(self):
        for screen, modern in [('TGChatView.kt', 'false'), ('TGModernChatView.kt', 'true')]:
            self.assertIn(f'TGMiniAppButton(store, chat, modern = {modern})', (APP / screen).read_text('utf-8'))
        keys = (APP / 'TGChatExtras.kt').read_text('utf-8')
        self.assertLess(keys.index('key.kind == "webview"'), keys.index('conversation.pressButton('))
        self.assertIn('key.kind == "simplewebview"', keys)
        root = (APP / 'TGRoot.kt').read_text('utf-8')
        self.assertLess(root.index('miniApps.openLink(uri)'), root.index('systemLinks.openUri(uri)'))
        self.assertIn('if (screenOf(state) == Screen.READY) TGMiniAppHost(miniApps)', root)
        owner = (APP / 'TGMiniApps.kt').read_text('utf-8')
        for item in ('state.account == account', 'state.revision == revision', 'request === item',
                     'row = item.key?.row', 'column = item.key?.column', 'signature = item.key?.signature',
                     'action = "prolong"', 'action = "close"', 'action = "send"', '!item.simple', 'item.sending'):
            self.assertIn(item, owner)
        refresh = owner.split('suspend fun prolong(', 1)[1].split('fun send(', 1)[0]
        self.assertEqual(refresh.count('if (!active(item) || item.sending) return'), 2)
        # 5.1: a lost answer does not end the app; only the server saying it is over does.
        self.assertIn('if (response != null && !response.optBoolean("active")) close()', refresh)
        self.assertNotIn('fail()', refresh)
        page = (APP / 'TGMiniAppPage.kt').read_text('utf-8')
        for event in ('web_app_ready', 'theme_changed', 'viewport_changed', 'web_app_expand', 'web_app_close',
                      'web_app_setup_main_button', 'web_app_setup_back_button', 'back_button_pressed',
                      'web_app_data_send', 'web_app_setup_closing_behavior'):
            self.assertIn(f'"{event}"', page)
        views = (APP / 'TGMiniAppViews.kt').read_text('utf-8')
        for item in ('"Open mini app?"', 'main_button_pressed', 'closed == page.session', 'delay(50_000L)',
                     'onDispose { apps.dispose() }'):
            self.assertIn(item, views)
        self.assertIn('"mini_app_closed"', (APP / 'TGStore.kt').read_text('utf-8'))
        self.assertIn('method != "mini_app_session"', (APP.parent / 'TGClient.kt').read_text('utf-8'))
