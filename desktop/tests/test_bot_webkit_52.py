"""Exercise the desktop bridge in real WebKit with in-memory HTML and no accounts."""
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
import unittest


@unittest.skipUnless(sys.platform == 'darwin' and find_spec('WebKit'), 'Requires macOS and PyObjC WebKit')
class DesktopMiniAppTest(unittest.TestCase):
    def test_isolated_viewer(self):
        # Keep the Cocoa run loop and window classes separate from the Tk suite.
        result = subprocess.run([sys.executable, '-B', __file__, '--fixture'], capture_output=True,
                                text=True, timeout=40, cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-3000:])


if __name__ == '__main__' and '--fixture' in sys.argv:
    from tempfile import TemporaryDirectory
    from AppKit import NSApplication, NSButton
    from Foundation import NSDate, NSRunLoop, NSURL
    from WebKit import WKContentRuleListStore
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tg_ascii.bot_webkit import Viewer

    app = NSApplication.sharedApplication()
    setup = """window.events = [];
        window.Telegram = {WebView:{receiveEvent:name=>events.push(name)}};
        const send = (name, data) => TelegramWebviewProxy.postEvent(name, JSON.stringify(data));
        const main = data => send('web_app_setup_main_button', data);
        const secondary = data => send('web_app_setup_secondary_button', data);
    """
    both = """main({is_visible:true,text:'Confirmar'});
              secondary({is_visible:true,text:'Cancelar',is_active:false});"""

    class ViewerScenarios(unittest.TestCase):
        def setUp(self):
            self.view = Viewer.alloc().init()
            self.view.host = ('fixture.invalid', 443)
            self.view._create_window('Local test')
            self.addCleanup(self.view.dispose)
            self.web = self.view.web

        def wait(self, predicate):
            deadline = time.monotonic() + 6
            while not predicate():
                if time.monotonic() > deadline:
                    self.fail('Timed out waiting for WebKit')
                NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.02))

        def js(self, script):
            done = []
            self.web.evaluateJavaScript_completionHandler_(script, lambda value, error: done.append((value, error)))
            self.wait(lambda: done)
            self.assertIsNone(done[0][1])
            return done[0][0]

        def load(self, script=''):
            # No request is made. Same URL and origin for every document.
            html = '<html><script>' + setup + script + '</script><body>Fixture</body></html>'
            nav = self.web.loadHTMLString_baseURL_(html, NSURL.URLWithString_('https://fixture.invalid/a'))
            self.wait(lambda: self.view._navigation == nav and self.view._document_tag and not self.web.isLoading())
            self.assertEqual(self.js('location.origin'), 'https://fixture.invalid')

        def controls(self, *expected):
            self.assertEqual(set(self.view.buttons), set(expected))
            content = self.view.window.contentView()
            actual = [v for v in content.subviews() if isinstance(v, NSButton)]
            self.assertEqual(len(actual), len(expected))
            self.assertTrue(all(not v.isHidden() for v in actual))
            offset = 48 if expected else 0
            self.assertEqual(self.web.frame().origin.y, offset)
            self.assertEqual(self.web.frame().size.height, content.bounds().size.height - offset)

        def test_invalid_requests_never_reserve_space(self):
            self.controls()
            self.load("send('web_app_ready', {}); send('web_app_setup_button', {is_visible:true,text:'X'});")
            for value in (None, [], {}, True, {'text': 'X'}, {'is_visible': True}, {'is_visible': True, 'text': 42},
                          {'is_visible': True, 'text': 'X', 'is_active': 'true'},
                          *({'is_visible': v, 'text': 'X'} for v in (False, 1, 'true', 'false')),
                          *({'is_visible': True, 'text': v} for v in ('', '  ', '\u2060\u200d\u2800', '\n\t\x00'))):
                self.js(f'main({json.dumps(value)}); secondary({json.dumps(value)});')
                self.controls()

        def test_explicit_controls_and_same_document_navigation(self):
            self.load(both)
            self.wait(lambda: len(self.view.buttons) == 2)
            tag = self.view._document_tag
            self.js("history.pushState({}, '', '/path');history.replaceState({}, '', '/path2');location.hash='x'")
            self.assertEqual(self.js('location.pathname'), '/path2')
            self.assertEqual(self.view._document_tag, tag)
            self.controls('main', 'secondary')
            self.assertEqual(self.view.buttons['main'].title(), 'Confirmar')
            self.assertFalse(self.view.buttons['secondary'].isEnabled())
            self.view.buttons['main'].performClick_(None)
            self.assertTrue(self.js("events.includes('main_button_pressed')"))
            self.js("main({is_visible:false});secondary({is_visible:true,text:'👍'});")
            self.wait(lambda: len(self.view.buttons) == 1)
            self.controls('secondary')
            self.assertEqual(self.view.buttons['secondary'].title(), '👍')
            self.assertTrue(self.view.buttons['secondary'].isEnabled())
            self.js("secondary({is_visible:true,text:'   '})")
            self.wait(lambda: not self.view.buttons)
            self.controls()

        def test_new_document_rejects_delayed_and_foreign_events(self):
            self.load(both)
            self.wait(lambda: len(self.view.buttons) == 2)
            tag = self.view._document_tag
            self.load()
            self.assertNotEqual(tag, self.view._document_tag)
            self.controls()
            for token, main, host in [(tag, True, 'fixture.invalid'), (self.view._document_tag, False, 'fixture.invalid'),
                                      (self.view._document_tag, True, 'other.invalid')]:
                source = SimpleNamespace(protocol=lambda: 'https', host=lambda: host, port=lambda: 443)
                frame = SimpleNamespace(isMainFrame=lambda: main, securityOrigin=lambda: source)
                raw = json.dumps(dict(eventType='web_app_setup_main_button', eventData=dict(is_visible=True, text='X'),
                                      documentTag=token))
                message = SimpleNamespace(frameInfo=lambda: frame, body=lambda: raw, webView=lambda: self.web)
                self.view.userContentController_didReceiveScriptMessage_(None, message)
                self.controls()
            self.js("main({is_visible:true,text:'New'})")
            self.wait(lambda: self.view.buttons)
            self.controls('main')
            self.view.window.close()
            self.assertTrue(self.view.finished)
            self.controls()

        def test_blocked_reload_and_termination(self):
            # WebKit may request the base URL when reloading synthetic HTML.
            # Block every request, including the main frame, before calling reload.
            directory = TemporaryDirectory()
            self.addCleanup(directory.cleanup)
            store = WKContentRuleListStore.storeWithURL_(NSURL.fileURLWithPath_(directory.name))
            done = []
            rules = [{'trigger': {'url-filter': '.*'}, 'action': {'type': 'block'}}]
            store.compileContentRuleListForIdentifier_encodedContentRuleList_completionHandler_(
                'offline', json.dumps(rules), lambda result, error: done.append((result, error)))
            self.wait(lambda: done)
            self.assertIsNone(done[0][1])
            self.view.config.userContentController().addContentRuleList_(done[0][0])
            self.load()
            self.js(both)
            self.wait(lambda: len(self.view.buttons) == 2)
            previous = self.view._document_tag
            self.web.reload()
            self.wait(lambda: self.view._document_tag != previous and not self.web.isLoading())
            self.controls()
            self.js(both)
            self.wait(lambda: len(self.view.buttons) == 2)
            self.view.webViewWebContentProcessDidTerminate_(self.web)
            self.controls()
            self.assertIsNone(self.view._document_tag)
            self.view.dispose()
            self.controls()

    unittest.main(argv=[__file__, 'ViewerScenarios'], verbosity=2)
