"""Local home screen icons. Native hosts own the pictures and the opaque launch IDs.

Only the primary window consumes a launch, using the existing account selector.
No network reads, chat opens or read receipts are needed to display the counter.
"""
import asyncio
import json
import re


def editor_language():
    from tg_ascii.i18n import get_language, tr
    from .home_icon_keys import ICON_KEYS
    return json.dumps({'lang': get_language(), 'strings': {k: tr(k) for k in ICON_KEYS}},
                      ensure_ascii=False, separators=(',', ':'))


class HomeIcons:
    def __init__(self, app):
        self.app = app
        self.core = app.core
        self.pending = None
        self.counts = {}
        self.snapshot = None
        self.language = None
        self.host = None
        self.apple = app._system == 'iOS'
        self.editor_owner = None

    def install(self):
        app, core = self.app, self.core

        def received():
            core.loop.call_soon_threadsafe(core.emit, 'notification_route', {})

        if self.apple:
            from rubicon.objc import Block
            root = app.native_root()
            if not root or not root.supported:
                return
            self.host = root.root
            self.route = Block(received, None)
            self.host.setHomeIconListener_(self.route)
        else:
            from java import dynamic_proxy, jclass

            class Action(dynamic_proxy(jclass('java.lang.Runnable'))):
                def __init__(self, callback):
                    super().__init__()
                    self.callback = callback

                def run(self):
                    self.callback()

            self.host = jclass('org.tgas.nativeui.TGHomeIcons')
            self.context = app._impl.native
            self.callbacks = (Action(received), Action(lambda: app.chat_window_visibility('home-icons', True)),
                              Action(lambda: app.chat_window_visibility('home-icons', False)))
            self.host.setVisibilityListener(*self.callbacks[1:])
            self.host.setListener(self.callbacks[0])
        core.home_icons = self
        core.loop.call_soon_threadsafe(self.sync)

    def event(self, kind):
        if kind in ('stage', 'lock', 'accounts', 'settings', 'appearance'):
            self.sync()
        elif not self.apple and kind in ('chats', 'chat', 'chat_patch') and self.pending is None:
            # One update per burst, even while the dialog list is being rebuilt.
            self.pending = self.core.loop.call_later(.35, self.sync)

    def incoming(self, key):
        if not self.apple and key in self.core.accounts.identities:
            self.counts[key] = self.counts.get(key, 0) + 1
            self.event('chat')

    def accounts(self):
        core = self.core
        if core.locked or not core.accounts:
            return []
        rows = []
        for acc in core.account_list():
            key = acc['key']
            if not core.accounts.identities.get(key):
                continue
            current = key == core.account
            if current and core.stage == 'ready' and not self.apple:
                self.counts[key] = sum(max(0, c.unread or 0) for c in core.chats)
            name = acc.get('alias') or acc.get('label') or 'TeleGraph'
            rows.append({'key': key, 'name': name, 'active': current, 'unread': self.counts.get(key, 0)})
        return rows

    def sync(self):
        if self.pending is not None:
            self.pending.cancel()
            self.pending = None
        core = self.core
        try:
            if self.apple:
                if self.editor_owner and (core.locked or self.editor_owner != core.account or core.stage != 'ready'):
                    self.editor_owner = None
                    self.app.on_main_thread(lambda: self.host.closeHomeIcons())
                return
            from tg_ascii.i18n import get_language
            values = core.prefs.values if core.prefs else {}
            theme = values.get('theme', 'dark')
            if theme == 'system':
                theme = getattr(core, 'system_theme', 'dark')
            accent = values.get('accent_color')
            if not isinstance(accent, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', accent):
                accent = '#3688ff'
            if not self.language or self.language[0] != get_language():
                self.language = (get_language(), editor_language())
            rows = json.dumps(self.accounts(), ensure_ascii=False, separators=(',', ':'))
            snapshot = (rows, bool(core.locked), self.language[1], theme != 'light', int(accent[1:], 16) - 0x1000000)
            if snapshot != self.snapshot:
                self.host.sync(self.context, *snapshot)
                self.snapshot = snapshot
        except Exception as exc:
            # A missing launcher must never interfere with login, locks or message delivery.
            self.snapshot = None
            print('sync home icons:', type(exc).__name__)

    def forget(self, key):
        if key:
            self.counts.pop(key, None)
        else:
            self.counts.clear()
        self.snapshot = None
        try:
            if self.apple:
                self.host.forgetHomeIconAccount_(key)
            else:
                self.host.forget(self.context, key)
        except Exception as exc:
            print('remove home icon:', type(exc).__name__)

    def take(self):
        core = self.core
        if (core.locked or core.stage not in ('ready', 'choose_account') or core.in_background
                or getattr(core, 'switching_account', False) or not core.accounts):
            return None
        try:
            if self.apple:
                # The SwiftUI root consumes its own intent. A detached WebView must not steal it.
                if core.native_interface_enabled() and not core.visiting_web:
                    return None
                raw = self.host.takeHomeIconAccount()
            else:
                raw = self.host.takePending(self.context)
        except Exception:
            return None
        key = str(raw) if raw else ''
        if key == '__last__':
            key = core.account
        if key and core.accounts.identities.get(key) and key in core.accounts.entries:
            return {'account': key, 'home_icon': True}
        return None

    async def open(self, account):
        core = self.core
        if core.locked or core.stage != 'ready' or account != core.account:
            return False
        self.sync()
        if self.apple:
            accounts = json.dumps([dict(key=r['key'], label=r['name']) for r in self.accounts()], ensure_ascii=False)
            language = editor_language()
        result = core.loop.create_future()

        def run():
            opened = False
            try:
                if result.done() or core.locked or core.stage != 'ready' or account != core.account:
                    return
                if self.apple:
                    self.editor_owner = account
                    opened = self.host.showHomeIconsInWindow_accounts_language_(
                        self.app.main_window._impl.native, accounts, language)
                    if not opened:
                        self.editor_owner = None
                else:
                    opened = self.host.openEditor(self.context)
            except Exception as exc:
                print('open home icons:', type(exc).__name__)
            finally:
                core.loop.call_soon_threadsafe(lambda: result.done() or result.set_result(bool(opened)))
        self.app.on_ui_thread(run)
        return await asyncio.wait_for(result, 10)
