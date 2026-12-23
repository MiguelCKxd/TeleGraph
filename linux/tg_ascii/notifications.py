"""Native notification-center delivery (macOS, Windows; Linux through notify-send). No floating desktop windows."""
from collections import OrderedDict
import hashlib
import sys
import threading
import time
import uuid
from . import APP_NAME
from .i18n import tr
from xml.sax.saxutils import escape

APP_ID = 'org.tgas.desktop'

# 3.5: macOS relaunches TeleGraph to deliver a reply typed on a card from an earlier run.
# That process has no callback for it: (text, token) waits here until the app can route it
# through its reply store (notification_targets) or, failing that, show the text to copy.
_orphans, _orphan_listener, _orphan_lock = [], None, threading.Lock()


def orphaned_reply(text, token=None):
    if not isinstance(text, str) or not text.strip():
        return
    with _orphan_lock:
        listener = _orphan_listener
        if listener is None:
            _orphans.append((text, token))
            del _orphans[:-20]
    if listener is not None:
        listener((text, token))


def set_orphan_listener(listener):
    global _orphan_listener
    with _orphan_lock:
        _orphan_listener = listener
        waiting, _orphans[:] = list(_orphans), []
    for text in waiting if listener is not None else ():
        listener(text)


def route_reply(adapter, token, text):
    """3.5: a reply typed on a card, from whichever delivery comes first (macOS delegate, WinRT
    event, Windows COM activator). The process that showed the card answers it and claims its stored
    target, so a second delivery of the same reply is silent. A card from an earlier run goes to the
    app's reply store (and its checks) through orphaned_reply."""
    with adapter.lock:
        known = token in adapter.actions
        action = adapter.actions.pop(token, {})
    if not known:
        orphaned_reply(text, token)
        return
    callback = action.get('reply') if not getattr(adapter, 'privacy_locked', False) else None
    if callback:
        targets = getattr(adapter, 'targets', None)
        if targets is not None and getattr(callback, 'target', None) is not None:
            if targets.take(token) is None:
                # The cold delivery may already have claimed this exact message.
                # The orphan handler distinguishes a duplicate from an expired target.
                orphaned_reply(text, token)
                return
        callback(text)


def notification_key(account, peer):
    # Keep account identifiers out of OS metadata and respect Windows' tag length.
    return hashlib.sha256(f'{account}:{peer}'.encode()).hexdigest()[:16]


def notification_xml(title, body, reply=False, *, silent=True, token=None):
    clean = lambda value: ''.join(c for c in str(value) if c >= ' ' or c in '\n\t')
    actions = ('<actions><input id="reply" type="text" placeHolder=' + '"' + escape(tr('Reply'), {'"':'&quot;'}) + '"/>'
               '<action content="' + escape(tr('Reply'), {'"':'&quot;'}) + '" arguments="' + ('reply:' + escape(token) if token else 'reply') + '" activationType="foreground" hint-inputId="reply"/></actions>') if reply else ''
    return ('<toast launch="open"><visual><binding template="ToastGeneric"><text>' + escape(clean(title)) +
            '</text><text>' + escape(clean(body)) +
            '</text></binding></visual><audio silent="' + ('true' if silent else 'false') + '"/>' + actions + '</toast>')


class WindowsCenter:
    def __init__(self):
        import winreg
        import ctypes
        identify = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        identify.argtypes = [ctypes.c_wchar_p]
        identify.restype = ctypes.c_long
        if identify(APP_ID) < 0: raise OSError('Cannot register the notification app identity.')
        from winrt.windows.ui.notifications import ToastNotificationManager
        # Per-user identity for this portable app, without administrator access.
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, 'Software\\Classes\\AppUserModelId\\' + APP_ID) as key:
            winreg.SetValueEx(key, 'DisplayName', 0, winreg.REG_SZ, APP_NAME)
            winreg.SetValueEx(key, 'ShowInSettings', 0, winreg.REG_DWORD, 1)
        self.notifier = ToastNotificationManager.create_toast_notifier_with_id(APP_ID)
        self.retained = OrderedDict()
        self.privacy_locked = False
        self.lock = threading.RLock()
        self.actions = OrderedDict()
        # 3.5: name this executable as the app's notification activator (per user), so a reply typed
        # after quitting starts TeleGraph with the text. Only when main() serves the activator.
        from . import windows_activation
        self.activator = False
        if windows_activation.serve(_activated_reply):
            try:
                self.activator = windows_activation.register(APP_ID)
            except OSError:
                self.activator = False
        global _windows_center
        _windows_center = self

    def __getattr__(self, name):
        # Adapters built without __init__ (tests, a failed identity step) still route replies.
        defaults = {'lock': threading.RLock, 'actions': OrderedDict, 'activator': bool}
        if name not in defaults:
            raise AttributeError(name)
        value = defaults[name]()
        setattr(self, name, value)
        return value

    @property
    def keeps_cards(self):
        # Cards stay answerable after quitting when Windows can start TeleGraph with the reply
        # and a persistent store routes it. Otherwise quitting withdraws them, as before.
        targets = getattr(self, 'targets', None)
        return bool(self.activator and targets is not None and targets.persistent)

    def handle_reply(self, token, text):
        route_reply(self, token, text)

    def set_locked(self, locked):
        self.privacy_locked = bool(locked)
        if not locked:
            return
        with self.lock:
            for action in self.actions.values():
                action['reply'] = None
        targets = getattr(self, 'targets', None)
        if targets is not None:
            targets.clear()
        # Explicit app identity restricts removal to this client's notifications.
        from winrt.windows.ui.notifications import ToastNotificationManager
        try:
            ToastNotificationManager.history.clear_with_id(APP_ID)
        finally:
            for toast in tuple(self.retained.values()):
                try:
                    self.notifier.hide(toast)
                except Exception:
                    pass
            self.retained.clear()

    def withdraw_all(self):
        # 3.5: without the COM activator a toast's reply handler lives in this process, so a card left
        # in the Action Center after quitting could take a reply nobody receives. Remove them all.
        with self.lock:
            self.actions.clear()
        from winrt.windows.ui.notifications import ToastNotificationManager
        try:
            ToastNotificationManager.history.clear_with_id(APP_ID)
        finally:
            for toast in tuple(self.retained.values()):
                try:
                    self.notifier.hide(toast)
                except Exception:
                    pass
            self.retained.clear()

    def show(self, title, body, key, report, reply=None, activate=None, *, sound=False):
        if getattr(self, 'privacy_locked', False):
            title, body, reply = APP_NAME, tr('New message'), None
        from winrt.windows.data.xml.dom import XmlDocument
        from winrt.windows.ui.notifications import ToastNotification
        from winrt.windows.ui.notifications import NotificationSetting
        try:
            setting = self.notifier.setting
        except OSError as error:
            # A fresh portable AUMID has no notification settings record until
            # its first toast. ERROR_NOT_FOUND is not a denial: let Windows
            # enforce its policy when showing the toast instead of permanently
            # preventing that first delivery. Other failures remain visible.
            code = getattr(error, 'winerror', 0) or 0
            if code & 0xffffffff != 0x80070490:
                raise
            setting = None
        if setting is not None and setting != NotificationSetting.ENABLED:
            report('Notifications are disabled in Windows settings.')
            return False
        token = uuid.uuid4().hex if reply else None
        if reply:
            with self.lock:
                self.actions[token] = {'reply': reply, 'open': activate}
                while len(self.actions) > 500: self.actions.popitem(last=False)
            target, targets = getattr(reply, 'target', None), getattr(self, 'targets', None)
            if target is not None and targets is not None:
                targets.put(token, *target)
        document = XmlDocument()
        document.load_xml(notification_xml(title, body, bool(reply), silent=not sound, token=token))
        toast = ToastNotification(document)
        toast.tag, toast.group = key, 'messages'
        toast.suppress_popup = False
        toast.add_failed(lambda _, event: report('Windows: ' + str(event.error_code)))
        if reply or activate:
            def activated(_, event):
                try:
                    from winrt.windows.ui.notifications import ToastActivatedEventArgs
                    from winrt.system import unbox_string
                    args = event.as_(ToastActivatedEventArgs)
                    if args.arguments.startswith('reply'):
                        from .windows_activation import reply_of
                        value = args.user_input['reply']
                        typed = reply_of(args.arguments, {'reply': value if isinstance(value, str) else unbox_string(value)})
                        if typed is not None:
                            self.handle_reply(token, typed[1])  # this card's own token
                    elif args.arguments in ('', 'open') and activate:
                        activate()
                except Exception as exc: report(str(exc))
            toast.add_activated(activated)
        self.retained[key] = toast
        while len(self.retained) > 500: self.retained.popitem(last=False)
        self.notifier.show(toast)


_mac_delegate_class = None
_early_mac = None
_windows_center = None


def _activated_reply(token, text):
    """Windows COM activator: to the notification center once it exists, else the orphan queue."""
    center = _windows_center
    if center is not None:
        center.handle_reply(token, text)
    else:
        orphaned_reply(text, token)


def install_early():
    """3.5, macOS, first thing at startup, before Tk finishes launching the app. When a reply typed
    on a card relaunches TeleGraph, macOS delivers it only to a delegate set by then; one installed
    later never receives it. Until the app sets up its notifications, the reply waits in the orphan
    queue. On Windows it serves the COM notification activator, for a reply typed after quitting
    (windows_activation). Elsewhere, and in an unbundled run, this does nothing."""
    global _early_mac
    if sys.platform == 'win32':
        from . import windows_activation
        try:
            windows_activation.serve(_activated_reply)
        except Exception:
            pass
        return
    if sys.platform != 'darwin' or _early_mac is not None:
        return
    try:
        _early_mac = MacCenter()
    except Exception:
        _early_mac = None


class MacCenter:
    reply_category = 'messages'
    _reply_labels = None

    def __init__(self):
        import Foundation
        # Calling UNUserNotificationCenter from an unbundled Python process can
        # terminate the process. Only a real, identified .app may use this API.
        if Foundation.NSBundle.mainBundle().bundleIdentifier() != APP_ID:
            raise RuntimeError('Native notifications require the compiled TeleGraph.app.')
        import UserNotifications as un
        import objc
        global _mac_delegate_class
        if _mac_delegate_class is None:
            class TgAsNotificationDelegate(Foundation.NSObject, protocols=[objc.protocolNamed('UNUserNotificationCenterDelegate')]):
                def userNotificationCenter_willPresentNotification_withCompletionHandler_(self, center, notification, completion):
                    completion(un.UNNotificationPresentationOptionList | un.UNNotificationPresentationOptionBanner)
                def userNotificationCenter_didReceiveNotificationResponse_withCompletionHandler_(self, center, response, completion):
                    try:
                        token = response.notification().request().content().userInfo().get('reply_token')
                        if response.actionIdentifier() == 'reply':
                            self.target.handle_reply(token, str(response.userText()))
                        elif response.actionIdentifier() == un.UNNotificationDefaultActionIdentifier:
                            self.target.handle_open(token)
                    finally: completion()
            _mac_delegate_class = TgAsNotificationDelegate
        self.api = un
        self.delegate = _mac_delegate_class.alloc().init()
        self.delegate.target = self
        self.center = un.UNUserNotificationCenter.currentNotificationCenter()
        self.center.setDelegate_(self.delegate)
        self.pending = OrderedDict()
        self.requesting = False
        self.lock = threading.RLock()
        self.actions = OrderedDict()
        self.privacy_locked = False
        self.privacy_generation = 0
        self.register_reply()

    def set_locked(self, locked):
        with self.lock:
            self.privacy_locked = bool(locked)
            self.privacy_generation = getattr(self, 'privacy_generation', 0) + 1
            if not locked:
                return
            for key, (_, _, report, token, _, sound) in tuple(self.pending.items()):
                self.pending[key] = (APP_NAME, tr('New message'), report, token, False, sound)
            for action in self.actions.values():
                action['reply'] = None
            self.center.removeAllPendingNotificationRequests()
            self.center.removeAllDeliveredNotifications()
        targets = getattr(self, 'targets', None)
        if targets is not None:
            targets.clear()  # Locking forgets every pending reply, also those of earlier runs.

    @property
    def keeps_cards(self):
        # 3.5: macOS relaunches TeleGraph for a reply typed on a card of a process that has quit, but
        # does not hand it the text: usernoted logs "cannot queue" for background and foreground
        # actions alike, and AppKit's launch notification carries no response (six native attempts,
        # macOS 27.3). A card left after quitting would lose the reply silently, so quitting and
        # starting withdraw every card, as on Linux; a reply always reaches a living process.
        return False

    def handle_reply(self, token, text):
        route_reply(self, token, text)

    def withdraw_all(self):
        with self.lock:
            for action in self.actions.values():
                action['reply'] = None
            self.actions.clear()
            self.pending.clear()
            self.privacy_generation = getattr(self, 'privacy_generation', 0) + 1
        self.center.removeAllPendingNotificationRequests()
        self.center.removeAllDeliveredNotifications()

    def register_reply(self):
        """Install the same authenticated action at launch and when the UI language changes. It answers in
        the background: the running process sends the reply without bringing TeleGraph to the front."""
        labels = (tr('Reply'), tr('Enviar >'))
        with self.lock:
            if labels == self._reply_labels:
                return
            # macOS associates the action options with the card at posting time.
            options = self.api.UNNotificationActionOptionAuthenticationRequired
            action = self.api.UNTextInputNotificationAction.actionWithIdentifier_title_options_textInputButtonTitle_textInputPlaceholder_(
                'reply', labels[0], options, labels[1], labels[0])
            category = self.api.UNNotificationCategory.categoryWithIdentifier_actions_intentIdentifiers_options_(
                self.reply_category, [action], [], 0)
            self.center.setNotificationCategories_({category})
            self._reply_labels = labels

    def handle_open(self, token):
        with self.lock: action = self.actions.pop(token, {})
        callback=action.get('open')
        if callback: callback()

    def show(self, title, body, key, report, reply=None, activate=None, *, sound=False):
        # Serialize permission/settings callbacks through one request; coalesce
        # messages from the same chat while the permission sheet is on screen.
        token = uuid.uuid4().hex
        if reply:
            self.register_reply()
        with self.lock:
            if getattr(self, 'privacy_locked', False):
                title, body, reply = APP_NAME, tr('New message'), None
            if reply or activate: self.actions[token] = {'reply':reply,'open':activate}
            target, targets = getattr(reply, 'target', None), getattr(self, 'targets', None)
            if reply and target is not None and targets is not None:
                targets.put(token, *target)
            while len(self.actions) > 500: self.actions.popitem(last=False)
            self.pending[key] = (title, body, report, token if reply or activate else None, bool(reply), sound)
            while len(self.pending) > 50: self.pending.popitem(last=False)
            if self.requesting: return
            self.requesting = True
        def authorized(granted, error):
            with self.lock:
                pending = list(self.pending.items())
                self.pending.clear()
                self.requesting = False
            for ident, (heading, text, callback, reply_token, can_reply, play_sound) in pending:
                if not granted or error:
                    callback('Notification permission is disabled in macOS.'); continue
                with self.lock:
                    # The permission callback may arrive after the interface locks.
                    # Check again immediately before submitting to the OS.
                    if getattr(self, 'privacy_locked', False):
                        heading, text, can_reply = APP_NAME, tr('New message'), False
                    generation = getattr(self, 'privacy_generation', 0)
                    content = self.api.UNMutableNotificationContent.alloc().init()
                    content.setTitle_(heading)
                    content.setBody_(text)
                    if play_sound:
                        content.setSound_(self.api.UNNotificationSound.defaultSound())
                    content.setThreadIdentifier_(ident)
                    if reply_token:
                        if can_reply: content.setCategoryIdentifier_(self.reply_category)
                        content.setUserInfo_({'reply_token': reply_token})
                    request = self.api.UNNotificationRequest.requestWithIdentifier_content_trigger_(ident, content, None)
                    def completed(err, fn=callback, ident=ident, generation=generation):
                        with self.lock:
                            if generation != getattr(self, 'privacy_generation', 0):
                                # Covers an add already handed to the OS when lock
                                # removed the earlier delivered/pending requests.
                                self.center.removePendingNotificationRequestsWithIdentifiers_([ident])
                                self.center.removeDeliveredNotificationsWithIdentifiers_([ident])
                        if err:
                            fn(str(err))
                    self.center.addNotificationRequest_withCompletionHandler_(request, completed)
        options = self.api.UNAuthorizationOptionAlert
        if sound:
            options |= self.api.UNAuthorizationOptionSound
        self.center.requestAuthorizationWithOptions_completionHandler_(options, authorized)



class LinuxCenter:
    """freedesktop.org notifications (GNOME, KDE, …) through libnotify's
    notify-send (1.5.5). Clicking a notification opens its chat; locking the
    app closes every notification it has shown. No D-Bus library is bundled:
    notify-send and gdbus are part of every desktop install."""
    MAX_WAITING = 8

    def __init__(self):
        import shutil
        self.tool = shutil.which('notify-send')
        if self.tool is None:
            raise RuntimeError('notify-send (libnotify) is not installed.')
        self.gdbus = shutil.which('gdbus')
        from .logos import asset_path
        self.icon = str(asset_path('title-short', 'dark'))
        self.lock = threading.Lock()
        self.ids = OrderedDict()      # key -> notification id
        self.waiting = OrderedDict()  # key -> process waiting for a click
        self._close_queue = OrderedDict()
        self._close_worker = None
        self.privacy_locked = False
        self.privacy_generation = 0

    def set_locked(self, locked):
        with self.lock:
            self.privacy_locked = bool(locked)
            self.privacy_generation += 1
            if not locked:
                return
            ids, self.ids = list(self.ids.values()), OrderedDict()
            waiting, self.waiting = list(self.waiting.values()), OrderedDict()
        for process in waiting:
            try:
                process.terminate()
            except OSError:
                pass
        # gdbus can time out once per card. Lock the UI immediately and
        # serialize the subprocesses on one worker, including repeated locks.
        if ids and self.gdbus:
            with self.lock:
                self._close_queue.update((ident, None) for ident in ids)
                if self._close_worker is None:
                    self._close_worker = threading.Thread(target=self._drain_closes,
                                                          name='tg-linux-withdraw', daemon=True)
                    self._close_worker.start()

    def _drain_closes(self):
        while True:
            with self.lock:
                if not self._close_queue:
                    self._close_worker = None
                    return
                ident, _ = self._close_queue.popitem(last=False)
            self._close(ident)

    def withdraw_all(self):
        self.set_locked(True)
        with self.lock:
            worker = self._close_worker
        if worker is not None:
            worker.join(timeout=2)

    def _close(self, ident):
        if not self.gdbus or not ident:
            return
        import subprocess
        from .linux_runtime import system_environment
        try:
            subprocess.run([self.gdbus, 'call', '--session', '--dest', 'org.freedesktop.Notifications',
                            '--object-path', '/org/freedesktop/Notifications',
                            '--method', 'org.freedesktop.Notifications.CloseNotification', str(ident)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3,
                           env=system_environment() if getattr(sys, 'frozen', False) else None)
        except (OSError, subprocess.SubprocessError):
            pass

    def show(self, title, body, key, report, reply=None, activate=None, *, sound=False):
        import subprocess
        from .linux_runtime import system_environment
        clean = lambda value: ''.join(c for c in str(value) if c >= ' ' or c in '\n\t')
        command = [self.tool, f'--app-name={APP_NAME}', f'--icon={self.icon}', '--print-id']
        with self.lock:
            generation = self.privacy_generation
            if self.privacy_locked:
                title, body = APP_NAME, tr('New message')
            previous = self.ids.get(key)
            old = self.waiting.pop(key, None)
        if previous:
            command.append(f'--replace-id={previous}')  # One notification per chat, updated.
        if sound:
            command.append('--hint=string:sound-name:message-new-instant')
        if activate is not None:
            command.append('--action=default=' + tr('Open'))
        command += ['--', clean(title)[:200], clean(body)[:1000]]
        if old is not None:
            try:
                old.terminate()
            except OSError:
                pass
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True,
                                   env=system_environment() if getattr(sys, 'frozen', False) else None)
        with self.lock:
            if activate is not None:
                self.waiting[key] = process
                while len(self.waiting) > self.MAX_WAITING:
                    _, oldest = self.waiting.popitem(last=False)
                    try:
                        oldest.terminate()  # The notification stays; only its click is forgotten.
                    except OSError:
                        pass

        def watch():
            ident = process.stdout.readline().strip()
            retired = []
            if ident.isdigit():
                with self.lock:
                    current = self.ids.get(key)
                    stale = (generation != self.privacy_generation or
                             (activate is not None and self.waiting.get(key) is not process))
                    if stale:
                        if ident != current:
                            retired.append(ident)
                    else:
                        if current and current != ident:
                            retired.append(current)
                        self.ids[key] = ident
                        self.ids.move_to_end(key)
                        while len(self.ids) > 64:
                            retired.append(self.ids.popitem(last=False)[1])
                for expired in retired:
                    self._close(expired)
            action = process.stdout.readline().strip() if activate is not None else ''
            code = process.wait()
            with self.lock:
                owner = self.waiting.get(key) is process
                if owner:
                    self.waiting.pop(key, None)
                allowed = (owner and not self.privacy_locked and generation == self.privacy_generation
                           and self.ids.get(key) == ident)
            if action == 'default' and activate is not None and allowed:
                activate()
            elif code not in (0, -15) and not ident:
                report('Linux: ' + (process.stderr.read().strip()[:200] or f'notify-send {code}'))
        threading.Thread(target=watch, name='tg-linux-notification', daemon=True).start()


class NotificationCenter:
    def __init__(self, report):
        self.report = report
        self.targets = None  # 3.5: ReplyTargets, set by the app before the first card
        self.adapter = None
        self.unavailable = False
        self.retry_at = 0.0
        self.locked = False

    def set_locked(self, locked):
        self.locked = bool(locked)
        try:
            # A lock also clears this app's notifications from an earlier run.
            # Adapter construction itself does not request notification consent.
            # Linux cannot withdraw cards from a prior process. Connecting
            # to its session bus here needlessly blocks the lock screen.
            if self.adapter is None and locked and not sys.platform.startswith('linux'):
                self._create_adapter()
            if self.adapter is not None:
                self.adapter.set_locked(self.locked)
        except Exception as exc:
            self.report(str(exc))

    def withdraw_all(self):
        """3.5: quitting removes this app's cards, so none can take a reply after the process is gone,
        except where the system relaunches TeleGraph with the reply and a stored target can route it."""
        try:
            if self.adapter is None:
                return
            if not getattr(self.adapter, 'keeps_cards', False):
                self.adapter.withdraw_all()
        except Exception as exc:
            self.report(str(exc))

    def clear_previous(self):
        """3.5, at startup. macOS: take over the delegate install_early set before Tk, so a reply that
        relaunched TeleGraph is routed; earlier cards stay answerable through the reply store. Windows: remove cards a
        crashed or killed run left behind, whose handlers died with it. D-Bus ties a card to its
        sender's connection, so Linux needs nothing."""
        if not (sys.platform == 'darwin' or sys.platform == 'win32'):
            return
        try:
            if self.adapter is None:
                self._create_adapter()
                self.adapter.set_locked(self.locked)
            if not getattr(self.adapter, 'keeps_cards', False):
                self.adapter.withdraw_all()
        except Exception:
            self.adapter = None  # Not available in this run (unbundled source, no Windows identity).

    def _create_adapter(self):
        if sys.platform == 'darwin':
            global _early_mac
            self.adapter, _early_mac = _early_mac or MacCenter(), None
            self.adapter.targets = getattr(self, 'targets', None)
        elif sys.platform == 'win32':
            self.adapter = WindowsCenter()
            self.adapter.targets = getattr(self, 'targets', None)
        elif sys.platform.startswith('linux'):
            # 3.5: D-Bus first, for replies (KDE text field, GNOME reply button); notify-send otherwise.
            try:
                from .linux_notifications import create
                self.adapter = create(self.report)
            except Exception:
                self.adapter = LinuxCenter()
        else: raise RuntimeError('Native notifications are supported on macOS, Windows and Linux.')

    def show(self, title, body, key, reply=None, activate=None, *, sound=False, on_failed=None):
        if self.unavailable and time.monotonic() < self.retry_at:
            if on_failed:
                on_failed()
            return False
        self.unavailable = False
        def failed(error):
            if on_failed:
                on_failed()
            self.report(error)
        try:
            if self.adapter is None:
                self._create_adapter()
                self.adapter.set_locked(self.locked)
            if self.locked:
                title, body, reply = APP_NAME, tr('New message'), None
            accepted = self.adapter.show(title, body, key, failed, reply, activate, sound=sound)
            return accepted is not False
        except Exception as exc:
            # No modal error and no desktop-popup fallback. The app remains usable.
            self.unavailable = True
            self.retry_at = time.monotonic() + 30
            self.adapter = None
            failed(str(exc))
            return False


def clear_locked_notification_history(report=None):
    """Clear this app's old OS notices before creating Accounts at startup.

    Adapter initialization and history removal do not ask for notification
    consent or open Telegram. Retain the returned center until the startup
    panel closes, so macOS keeps its native delegate alive.
    """
    center = NotificationCenter(report or (lambda error: None))
    center.set_locked(True)
    return center


def app_foreground(root):
    try:
        return root.state() in ('normal', 'zoomed') and root.focus_displayof() is not None
    except Exception:
        return False


def foreground_view(app):
    """Return the full app view containing focus, including its own dialogs."""
    owner = getattr(app, '_linked_owner', None) or app
    try:
        widget = owner.root.focus_displayof()
    except Exception:
        widget = None
    if widget is not None:
        views = (owner, *tuple(getattr(owner, '_app_windows', ())))
        roots = {id(view.root): view for view in views if not getattr(view, 'closed', False)}
        current = widget
        while current is not None:
            view = roots.get(id(current))
            if view is not None and app_foreground(view.root):
                return view
            current = getattr(current, 'master', None)
        # Lightweight adapters and native widgets may not expose their parent.
        if app_foreground(owner.root):
            return owner
    return None


class InlineNotice:
    """One passive notice inside the main window, never a top-level window."""
    def __init__(self, root):
        self.root, self.frame, self.timer, self.watch = root, None, None, None
        self.replying=False;self.pending=None

    def close(self):
        self.replying=False;self.pending=None
        for timer in (self.timer, self.watch):
            if timer:
                try: self.root.after_cancel(timer)
                except Exception: pass
        self.timer = self.watch = None
        if self.frame is not None:
            self.frame.destroy()
            self.frame = None

    def finish(self):
        pending=self.pending
        self.close()
        if pending:
            self.root.after_idle(lambda:self.show(*pending) if app_foreground(self.root) else None)

    def show(self, title, body, activate=None, reply=None):
        import tkinter as tk
        from tkinter import ttk
        from .themes import _palette
        if self.frame is not None and self.replying:
            self.pending=(title,body,activate,reply)
            return  # An incoming notice must not erase a reply being composed.
        self.close()
        self.frame = tk.Frame(self.root, bg=_palette['panel'], highlightbackground=_palette['line'], highlightthickness=1)
        heading = tk.Frame(self.frame, bg=_palette['panel'])
        heading.pack(fill='x')
        ttk.Button(heading, text='×', width=2, command=self.finish).pack(side='right', padx=3, pady=3)
        self.title = tk.Label(heading, text=title, anchor='w', justify='left', bg=_palette['panel'], fg=_palette['strong'])
        self.title.pack(side='left', fill='x', expand=True, padx=8)
        self.body = tk.Label(self.frame, text=body, anchor='w', justify='left', bg=_palette['panel'], fg=_palette['text'])
        self.body.pack(fill='x', padx=8, pady=(0,8))
        if reply:
            reply_row=ttk.Frame(self.frame)
            entry=ttk.Entry(reply_row)
            entry.pack(side='left',fill='x',expand=True)
            submitted=[False]
            def submit(_=None):
                if submitted[0]:return 'break'
                text=entry.get()
                if not text.strip():return 'break'
                submitted[0]=True
                reply(text)
                self.finish()
                return 'break'
            ttk.Button(reply_row,text=tr('Enviar >'),command=submit).pack(side='right',padx=(4,0))
            def start_reply():
                self.replying=True
                if self.timer:
                    self.root.after_cancel(self.timer);self.timer=None
                reply_row.pack(fill='x',padx=8,pady=(0,8))
                entry.focus_set()
            ttk.Button(heading,text=tr('Reply'),command=start_reply).pack(side='right',padx=3,pady=3)
            entry.bind('<Return>',submit)
            entry.bind('<Escape>',lambda e:(self.finish(),'break')[1])
        if activate:
            used=[False]
            def open_message(_=None):
                if used[0]:return 'break'
                used[0]=True;self.close();self.root.after_idle(activate)
                return 'break'
            for widget in (self.frame,heading,self.title,self.body):
                widget.configure(cursor='hand2')
                widget.bind('<Button-1>',open_message)
            self.frame.configure(takefocus=True)
            self.frame.bind('<Return>',open_message)
            self.frame.bind('<space>',open_message)
        self.frame.place(x=10, y=10, width=min(320, max(160, self.root.winfo_width()-20)))
        self.frame.lift()
        self.timer = self.root.after(6000, self.close)
        self.monitor()

    def monitor(self):
        self.watch = None
        if not app_foreground(self.root) and not self.replying: self.close(); return
        width = min(320, max(160, self.root.winfo_width()-20))
        self.frame.place_configure(width=width)
        self.title.configure(wraplength=width-55)
        self.body.configure(wraplength=width-20)
        self.watch = self.root.after(200, self.monitor)
