"""A separate macOS window with no TeleGraph endpoint, credentials or persistent data."""
import json
import secrets
import unicodedata
import objc
from AppKit import (NSWindow, NSWindowStyleMaskTitled, NSWindowStyleMaskClosable,
                    NSWindowStyleMaskResizable, NSBackingStoreBuffered, NSViewWidthSizable,
                    NSViewHeightSizable, NSButton)
from Foundation import NSObject, NSURL, NSURLRequest
from WebKit import (WKWebView, WKWebViewConfiguration, WKWebsiteDataStore, WKUserScript,
                    WKUserScriptInjectionTimeAtDocumentStart, WKContentRuleListStore)
from .bot_apps import origin

# Telegram's SDK may set controls in an inline script before the navigation commit
# reaches AppKit. Buffer those requests in the document that made them, never in the
# viewer. A callback queued by the previous document cannot present its controls.
_SCRIPT = """
(() => {
  let tag = null;
  let unloading = false;
  const pending = new Map();
  const send = (eventType, eventData) => {
    const raw = JSON.stringify({ eventType, eventData, documentTag:tag });
    if (raw.length < 32768) window.webkit.messageHandlers.mini.postMessage(raw);
  };
  Object.defineProperty(window, '__tgBindMini', {value: value => {
    if (tag === value) return;
    tag = value;
    for (const [name, data] of pending) send(name, data);
    pending.clear();
  }});
  window.addEventListener('pagehide', () => { unloading = true; tag = null; pending.clear(); });
  window.addEventListener('pageshow', () => { unloading = false; });
  const postEvent = (eventType, payload) => {
    if (unloading || typeof eventType !== 'string' || eventType.length > 80) return;
    try {
      const raw = typeof payload === 'string' ? payload : JSON.stringify(payload ?? {});
      if (raw.length >= 32768) return;
      const data = JSON.parse(raw || '{}');
      if (tag !== null) send(eventType, data);
      else if (pending.size < 32 || pending.has(eventType)) pending.set(eventType, data);
    } catch {}
  };
  Object.defineProperty(window, 'TelegramWebviewProxy', {value:Object.freeze({postEvent})});
})();
"""


def _button_title(data):
    """Only explicit requests with a visible title can occupy a slot."""
    if (not isinstance(data, dict) or data.get('is_visible') is not True
            or not isinstance(data.get('text'), str) or type(data.get('is_active', True)) is not bool):
        return ''
    # Keep ZWJ emoji sequences intact. Format controls, filler glyphs, spaces
    # and standalone combining marks cannot by themselves label an action.
    title = ''.join(c for c in data['text'] if unicodedata.category(c) not in ('Cc', 'Cs')).strip()[:128].strip()
    if not any(unicodedata.category(c)[0] in 'LNPS' and c not in '\u115f\u1160\u2800\u3164\uffa0' for c in title):
        return ''
    return title


class TGDesktopMiniViewer(NSObject, protocols=[objc.protocolNamed('WKNavigationDelegate'),
                                  objc.protocolNamed('WKScriptMessageHandler'),
                                  objc.protocolNamed('NSWindowDelegate')]):
    @objc.python_method
    def _create_window(self, title):
        self.finished = False
        self.full = False
        self._navigation = None
        self._document_tag = None
        style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskResizable
        self.window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((0, 0), (490, 680)), style, NSBackingStoreBuffered, False)
        self.window.setReleasedWhenClosed_(False)
        self.window.setDelegate_(self)
        self.window.setTitle_(title)
        self.window.setContentMinSize_((340, 250))
        self.config = WKWebViewConfiguration.alloc().init()
        self.config.setWebsiteDataStore_(WKWebsiteDataStore.nonPersistentDataStore())
        controller = self.config.userContentController()
        controller.addScriptMessageHandler_name_(self, 'mini')
        controller.addUserScript_(WKUserScript.alloc().initWithSource_injectionTime_forMainFrameOnly_(
            _SCRIPT, WKUserScriptInjectionTimeAtDocumentStart, True))
        self.web = WKWebView.alloc().initWithFrame_configuration_(self.window.contentView().bounds(), self.config)
        self.web.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)
        self.web.setNavigationDelegate_(self)
        self.window.contentView().addSubview_(self.web)
        self.buttons = {}
        self.window.center()

    @objc.python_method
    def present(self, answer, title):
        self.host = origin(answer.url)
        self._create_window(title)
        controller = self.config.userContentController()
        # WebKit enforces the document origin before the request leaves the process.
        # Each launch has its own controller, browser process state and data store.
        host, port = self.host
        pattern = host.replace('.', r'\.') + (r'(:443)?' if port == 443 else ':' + str(port))
        rules = [
            {'trigger': {'url-filter': '.*', 'resource-type': ['document']}, 'action': {'type': 'block'}},
            {'trigger': {'url-filter': '^https://' + pattern + '/', 'resource-type': ['document']},
             'action': {'type': 'ignore-previous-rules'}},
        ]
        for pattern in ['^http:', '^ws:', '^file:', '^ftp:', r'^[a-z]+://([^/]*@)?[0-9.]+[:/]',
                        r'^[a-z]+://([^/]*@)?localhost[:/]', r'^[a-z]+://([^/]*@)?[^/]+\.local[:/]',
                        r'^[a-z]+://([^/]*@)?\[']:
            rules.append({'trigger': {'url-filter': pattern}, 'action': {'type': 'block'}})

        def ready(compiled, error):
            if self.finished:
                return
            if error or compiled is None:
                self.dispose()
                return
            controller.addContentRuleList_(compiled)
            self.window.makeKeyAndOrderFront_(None)
            self.web.loadRequest_(NSURLRequest.requestWithURL_(NSURL.URLWithString_(answer.url)))
            if getattr(answer, 'fullscreen', False):
                self.window.toggleFullScreen_(None)
        WKContentRuleListStore.defaultStore().compileContentRuleListForIdentifier_encodedContentRuleList_completionHandler_(
            'TeleGraphDesktop52', json.dumps(rules), ready)

    @objc.python_method
    def _clear_document(self):
        self._document_tag = None
        for button in self.buttons.values():
            button.setTarget_(None)
            button.removeFromSuperview()
        self.buttons.clear()
        self.layout(notify=False)

    @objc.python_method
    def _bind_document(self):
        if self._document_tag is None:
            self._document_tag = secrets.token_urlsafe(18)
        script = 'window.__tgBindMini?.(' + json.dumps(self._document_tag) + ')'
        self.web.evaluateJavaScript_completionHandler_(script, None)

    def webView_didStartProvisionalNavigation_(self, web, navigation):
        if web == self.web and not self.finished:
            self._navigation = navigation
            self._clear_document()

    def webView_didCommitNavigation_(self, web, navigation):
        if web == self.web and not self.finished and self._navigation == navigation:
            self._clear_document()
            self._bind_document()

    def webView_didFinishNavigation_(self, web, navigation):
        # Document-start injection may not yet be installed when didCommit fires.
        if web == self.web and not self.finished and self._navigation == navigation:
            self._bind_document()

    def webView_didFailProvisionalNavigation_withError_(self, web, navigation, error):
        if web == self.web and not self.finished and self._navigation == navigation:
            self._navigation = None
            self._clear_document()
            # A failed provisional load can leave the previous page interactive.
            # Its controls must be requested again, never restored automatically.
            self._bind_document()

    def webView_didFailNavigation_withError_(self, web, navigation, error):
        if web == self.web and not self.finished and self._navigation == navigation:
            self._navigation = None
            self._clear_document()

    def webViewWebContentProcessDidTerminate_(self, web):
        if web == self.web and not self.finished:
            self._navigation = None
            self._clear_document()

    @objc.python_method
    def _detach(self):
        self._navigation = None
        self._clear_document()
        self.finished = True
        self.web.setNavigationDelegate_(None)
        self.window.setDelegate_(None)
        self.web.stopLoading()
        self.config.userContentController().removeScriptMessageHandlerForName_('mini')

    @objc.python_method
    def dispose(self):
        if not self.finished:
            self._detach()
            self.window.close()

    def windowWillClose_(self, note):
        if not self.finished:
            self._detach()

    @objc.python_method
    def emit(self, event, data=None):
        if self.finished or not self.web.URL():
            return
        try:
            if origin(str(self.web.URL().absoluteString())) != self.host:
                return
        except ValueError:
            return
        # Both event and data are native constants or measurements.
        script = 'window.Telegram?.WebView?.receiveEvent?.(' + json.dumps(event) + ',' + json.dumps(data or {}) + ')'
        self.web.evaluateJavaScript_completionHandler_(script, None)

    @objc.python_method
    def layout(self, *, notify=True):
        if not hasattr(self, 'buttons') or self.finished:
            return
        size = self.window.contentView().bounds().size
        buttons = [self.buttons[key] for key in ('main', 'secondary') if key in self.buttons]
        bottom = 48 if buttons else 0
        for index, button in enumerate(buttons):
            width = size.width / len(buttons)
            button.setFrame_(((index * width + 6, 6), (width - 12, 36)))
        self.web.setFrame_(((0, bottom), (size.width, size.height - bottom)))
        if notify:
            self.emit('viewport_changed', dict(height=size.height-bottom, width=size.width, is_expanded=True, is_state_stable=True))

    def windowDidResize_(self, note):
        self.layout()

    def windowDidEnterFullScreen_(self, note):
        self.full = True
        self.emit('fullscreen_changed', dict(is_fullscreen=True, blur_enabled=False))

    def windowDidExitFullScreen_(self, note):
        self.full = False
        self.emit('fullscreen_changed', dict(is_fullscreen=False, blur_enabled=False))

    @objc.IBAction
    def pressed_(self, sender):
        for key, button in self.buttons.items():
            if sender == button and button.isEnabled() and self._document_tag:
                self.emit(key + '_button_pressed')

    def userContentController_didReceiveScriptMessage_(self, controller, message):
        frame = message.frameInfo()
        if self.finished or not frame.isMainFrame() or message.webView() != self.web:
            return
        source = frame.securityOrigin()
        if source.protocol() != 'https' or (source.host().lower(), source.port() or 443) != self.host:
            return
        text = message.body()
        if not isinstance(text, str) or len(text) > 32768:
            return
        try:
            payload = json.loads(text)
        except (ValueError, RecursionError):
            return
        if (not self._document_tag or not isinstance(payload, dict)
                or payload.get('documentTag') != self._document_tag):
            return
        name, data = payload.get('eventType'), payload.get('eventData', {})
        if name in ('web_app_setup_main_button', 'web_app_setup_secondary_button'):
            self._update_button('main' if name == 'web_app_setup_main_button' else 'secondary', data)
            return
        if not isinstance(data, dict):
            return
        if name == 'web_app_close':
            self.dispose()
        elif name in ('web_app_ready', 'web_app_request_viewport'):
            self.layout()
        elif name in ('web_app_request_safe_area', 'web_app_request_content_safe_area'):
            self.emit('content_safe_area_changed' if 'content' in name else 'safe_area_changed', dict(top=0, bottom=0, left=0, right=0))
        elif name in ('web_app_request_fullscreen', 'web_app_exit_fullscreen'):
            if self.full != (name == 'web_app_request_fullscreen'):
                self.window.toggleFullScreen_(None)

    @objc.python_method
    def _update_button(self, key, data):
        title = _button_title(data)
        button = self.buttons.get(key)
        if not title:
            if button is not None:
                button.setTarget_(None)
                button.removeFromSuperview()
                self.buttons.pop(key)
                self.layout()
            return
        new = button is None
        if new:
            button = NSButton.buttonWithTitle_target_action_(title, self, 'pressed:')
            self.buttons[key] = button
            self.window.contentView().addSubview_(button)
        else:
            button.setTitle_(title)
        button.setEnabled_(data.get('is_active', True))
        if new:
            self.layout()


Viewer = TGDesktopMiniViewer
