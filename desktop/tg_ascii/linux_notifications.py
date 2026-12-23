"""3.5: freedesktop.org notifications over D-Bus, with direct replies.

``DBusCenter`` replaces the notify-send adapter whenever the session bus and
PyGObject (already bundled for the tray icon) are available. Each server gets
what it can show:

* ``inline-reply`` (KDE Plasma): a text field inside the notification. The
  server answers with ``NotificationReplied(id, text)``.
* ``actions`` without inline replies (GNOME Shell and most others): a
  "Reply" button. ``ActionInvoked(id, 'reply')`` opens a short TeleGraph reply
  window for that account, chat and message.
* No ``actions``: a plain notification without reply or click.

Rules shared with macOS and Windows:

* One notification per chat, updated in place (``replaces_id``).
* A reply callback runs at most once: the entry is forgotten at its first
  event, and the desktop callback itself is one-use.
* Closing or dismissing a notification cancels its reply. Nothing is sent.
* Locking the app closes every notification it has shown, forgets every
  pending reply, and shows later ones without names, text or reply.

The D-Bus calls run on one GLib thread, never on Tk. Signals arrive on that
thread too; the desktop callbacks only queue work for Tk.
"""
from collections import OrderedDict
from dataclasses import dataclass
import threading

from . import APP_NAME
from .i18n import tr

BUS = 'org.freedesktop.Notifications'
PATH = '/org/freedesktop/Notifications'
INTERFACE = 'org.freedesktop.Notifications'
SIGNALS = ('ActionInvoked', 'NotificationReplied', 'NotificationClosed')
DESKTOP_ENTRY = 'telegraph'  # telegraph.desktop (tg-ascii.desktop up to 5.1)
LIMIT = 64


@dataclass
class Entry:
    key: str
    generation: int
    title: str
    reply: object = None
    activate: object = None
    offered: frozenset = frozenset()  # Only what this notification showed can come back.


def clean(value, limit):
    return ''.join(c for c in str(value) if c >= ' ' or c in '\n\t')[:limit]


class GioTransport:
    """The three D-Bus calls and three signals this adapter needs, on a private GLib thread."""

    def __init__(self, on_signal, bus=None):
        from gi.repository import Gio, GLib
        self.Gio, self.GLib, self.on_signal = Gio, GLib, on_signal
        self.bus = bus or Gio.bus_get_sync(Gio.BusType.SESSION, None)
        # A failed probe falls back to notify-send. Do not start a GLib loop
        # and retain this adapter on the shared bus in that case.
        self.capabilities = set(self.call('GetCapabilities', None, '(as)')[0])
        self.context = GLib.MainContext.new()
        self.loop = GLib.MainLoop.new(self.context, False)
        ready, failures = threading.Event(), []

        def run():
            # Subscriptions dispatch to the thread-default context at the time they are made.
            self.context.push_thread_default()
            try:
                self.subscriptions = [self.bus.signal_subscribe(BUS, INTERFACE, name, PATH, None,
                                                                Gio.DBusSignalFlags.NONE, self.signal)
                                      for name in SIGNALS]
            except Exception as error:  # pragma: no cover - depends on the session bus
                failures.append(error)
            ready.set()
            if not failures:
                self.loop.run()
            self.context.pop_thread_default()

        self.thread = threading.Thread(target=run, name='tg-linux-notifications', daemon=True)
        self.thread.start()
        if not ready.wait(5) or failures:
            raise failures[0] if failures else RuntimeError('The notification bus did not start.')

    def call(self, method, parameters, answer):
        GLib = self.GLib
        result = self.bus.call_sync(BUS, PATH, INTERFACE, method, parameters,
                                    GLib.VariantType.new(answer) if answer else None,
                                    self.Gio.DBusCallFlags.NONE, 3000, None)
        return result.unpack() if result is not None else None

    def submit(self, job):
        # Run on the GLib thread, so a slow notification server never blocks Tk.
        source = self.GLib.idle_source_new()
        source.set_callback(lambda *_: (job(), False)[1])  # run once
        source.attach(self.context)

    def notify(self, replaces, icon, summary, body, actions, hints):
        GLib = self.GLib
        variants = {key: GLib.Variant(kind, value) for key, (kind, value) in hints.items()}
        parameters = GLib.Variant('(susssasa{sv}i)', (APP_NAME, int(replaces or 0), icon, summary, body,
                                                     list(actions), variants, -1))
        return int(self.call('Notify', parameters, '(u)')[0])

    def close(self, ident):
        self.call('CloseNotification', self.GLib.Variant('(u)', (int(ident),)), None)

    def signal(self, _connection, _sender, _path, _interface, name, parameters, *_):
        self.on_signal(name, parameters.unpack())

    def stop(self):
        self.loop.quit()


class DBusCenter:
    """The notification adapter for Linux desktops that expose org.freedesktop.Notifications."""

    def __init__(self, transport=None, report=None):
        from .logos import asset_path
        self.icon = str(asset_path('title-short', 'dark'))
        self.lock = threading.RLock()
        self.ids = OrderedDict()      # chat key -> notification id
        self.entries = OrderedDict()  # notification id -> Entry
        self.privacy_locked = False
        self.privacy_generation = 0
        self.report = report or (lambda error: None)
        self.transport = transport or GioTransport(self.signal)
        self.capabilities = set(getattr(self.transport, 'capabilities', ()))

    # -- what this server can show -----------------------------------------
    def reply_mode(self):
        if 'inline-reply' in self.capabilities:
            return 'inline'
        if 'actions' in self.capabilities:
            return 'button'
        return None

    def set_locked(self, locked):
        with self.lock:
            self.privacy_locked = bool(locked)
            self.privacy_generation += 1
            if not locked:
                return
            ids = list(self.ids.values())
            self.ids.clear()
            self.entries.clear()  # every pending reply and click is forgotten
        if ids:
            self.transport.submit(lambda: self.close_all(ids))

    def withdraw_all(self, wait=2.0):
        """Close every card this process showed, before it quits.

        A card outlives its sender on some servers; its Reply would then reach nobody. The
        closes run on the GLib thread and are awaited briefly: a hung server cannot hold the quit.
        """
        with self.lock:
            self.privacy_generation += 1  # deliveries still on their way close themselves
            ids = list(self.ids.values())
            self.ids.clear()
            self.entries.clear()
        done = threading.Event()
        self.transport.submit(lambda: (self.close_all(ids), done.set()))
        done.wait(wait)

    def close_all(self, ids):
        for ident in ids:
            try:
                self.transport.close(ident)
            except Exception:
                pass

    def show(self, title, body, key, report, reply=None, activate=None, *, sound=False):
        with self.lock:
            generation = self.privacy_generation
            if self.privacy_locked:
                title, body, reply = APP_NAME, tr('New message'), None
        mode = self.reply_mode() if reply is not None else None
        actions, hints = [], {'desktop-entry': ('s', DESKTOP_ENTRY), 'category': ('s', 'im.received')}
        if activate is not None and 'actions' in self.capabilities:
            actions += ['default', tr('Open')]
        if mode == 'inline':
            actions += ['inline-reply', tr('Reply')]
            hints['x-kde-reply-placeholder-text'] = ('s', tr('Reply'))
            hints['x-kde-reply-submit-button-text'] = ('s', tr('Enviar >'))
        elif mode == 'button' and getattr(reply, 'compose', None) is not None:
            actions += ['reply', tr('Reply')]
        else:
            reply = None  # This server cannot take a reply: show the message only.
        if sound:
            hints['sound-name'] = ('s', 'message-new-instant')
        summary, text = clean(title, 200), clean(body, 1000)

        def deliver():
            # GLib serializes deliveries. Resolve the ID here, after the
            # preceding message's Notify returned, not when Tk queued it.
            with self.lock:
                if generation != self.privacy_generation:
                    return
                previous = self.ids.get(key)
            try:
                ident = self.transport.notify(previous, self.icon, summary, text, actions, hints)
            except Exception as error:
                report('Linux: ' + str(error)[:200])
                return
            retire = []
            with self.lock:
                stale = generation != self.privacy_generation
                if not stale:
                    if previous is not None and previous != ident:
                        self.entries.pop(previous, None)
                        retire.append(previous)
                    # A restarted server may reuse a numeric ID.
                    reused = self.entries.get(ident)
                    if reused is not None and reused.key != key:
                        self.ids.pop(reused.key, None)
                    self.ids[key] = ident
                    self.ids.move_to_end(key)
                    self.entries[ident] = Entry(key, generation, summary, reply, activate, frozenset(actions[::2]))
                    self.entries.move_to_end(ident)
                    while len(self.ids) > LIMIT:
                        _, expired = self.ids.popitem(last=False)
                        self.entries.pop(expired, None)
                        retire.append(expired)
            self.close_all([ident] if stale else retire)
        self.transport.submit(deliver)

    # -- what the server reports --------------------------------------------
    def take(self, ident):
        with self.lock:
            entry = self.entries.pop(ident, None)
            if entry is None or self.ids.get(entry.key) != ident:
                return None
            self.ids.pop(entry.key)
            if self.privacy_locked or entry.generation != self.privacy_generation:
                return None
            return entry

    def signal(self, name, values):
        try:
            if name == 'NotificationReplied':
                ident, text = values
                with self.lock:
                    known = self.entries.get(ident)
                if known is None or 'inline-reply' not in known.offered:
                    return  # No text field was shown: this server cannot have a reply from the user.
                entry = self.take(ident)
                if entry is not None and entry.reply is not None:
                    entry.reply(text)
                    self.transport.submit(lambda: self.close_all([ident]))
            elif name == 'ActionInvoked':
                ident, action = values
                with self.lock:
                    known = self.entries.get(ident)
                if known is None or action not in known.offered:
                    return
                entry = self.take(ident)
                if entry is None:
                    return
                if action == 'default' and entry.activate is not None:
                    entry.activate()
                elif action in ('reply', 'inline-reply') and entry.reply is not None:
                    compose = getattr(entry.reply, 'compose', None)
                    if compose is not None:
                        compose(entry.title)
            elif name == 'NotificationClosed':
                self.take(values[0])  # Dismissed: its reply is cancelled, nothing is sent.
        except Exception as error:
            self.report(str(error))


def open_reply_window(app, context):
    """The reply window behind a notification's "Reply" button (servers without a text field).

    ``context`` is (account, peer, message_id, backend, title, send). ``send`` is
    the notification's one-use reply callback, so Send, the notification and a
    second click can never send twice. Closing the window sends nothing.
    """
    import tkinter as tk
    from tkinter import ttk
    from .app_lock import show_locked
    if getattr(app, 'closed', False) or getattr(app, 'closing', False):
        return None
    if show_locked(app, lambda: open_reply_window(app, context)):
        return None
    account, peer, message_id, backend, title, send = context
    service = app.service.services.get(account)
    if account not in app.service.entries or service is None or service.backend is not backend:
        app.status.set(tr('Inicia sesion de nuevo'))
        return None
    windows = app.__dict__.setdefault('_notification_replies', {})
    target = (account, peer, message_id)
    current = windows.get(target)
    if current is not None and current.winfo_exists():
        current.deiconify(); current.lift(); current.focus_force()
        return current
    app.reopen_window()
    try:
        # Two replies to different messages must not close each other's window.
        window, frame = app.dialog('Reply', '460x260', unique=False)
    except TypeError:
        window, frame = app.dialog('Reply', '460x260')
    windows[target] = window
    ttk.Label(frame, text=title, wraplength=420).pack(fill='x')
    editor = tk.Text(frame, height=5, wrap='word')
    editor.pack(fill='both', expand=True, pady=8)
    actions = ttk.Frame(frame)
    actions.pack(fill='x')

    def close(*_):
        windows.pop(target, None)
        if window.winfo_exists():
            window.destroy()

    def submit(*_):
        text = editor.get('1.0', 'end-1c')
        if not text.strip():
            return 'break'
        button.configure(state='disabled')
        send(text)
        close()
        return 'break'

    button = ttk.Button(actions, text=tr('Enviar >'), command=submit)
    button.pack(side='right')
    ttk.Button(actions, text=tr('Cancel'), command=close).pack(side='right', padx=6)
    window.protocol('WM_DELETE_WINDOW', close)
    window.bind('<Escape>', close)
    editor.bind('<Control-Return>', submit)
    editor.focus_set()
    window.reply_editor, window.reply_button = editor, button
    return window


def create(report=None):
    """The D-Bus adapter, or an exception when this session has no notification server."""
    return DBusCenter(report=report)
