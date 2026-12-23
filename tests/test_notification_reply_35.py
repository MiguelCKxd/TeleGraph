"""3.5 direct replies from desktop notifications, Linux D-Bus path.

Synthetic only: a fake notification server per desktop (KDE text field, GNOME
reply button, a server without actions), synthetic accounts and messages, and
a backend whose ``send_formatted`` is a mock. Nothing reaches Telegram.
"""
import asyncio
from pathlib import Path
import gc
from queue import SimpleQueue
import sys
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii import linux_notifications as linux
from tg_ascii.i18n import tr
from tg_ascii.desktop_plus import DesktopPlus
from tg_ascii.notifications import LinuxCenter, NotificationCenter

KDE = {'actions', 'body', 'inline-reply', 'persistence'}
GNOME = {'actions', 'body', 'body-markup', 'icon-static', 'persistence', 'sound'}
MINIMAL = {'body'}


class Server:
    """A synthetic org.freedesktop.Notifications. ``submit`` runs at once, like the GLib idle job."""
    def __init__(self, capabilities):
        self.capabilities = set(capabilities)
        self.shown, self.closed, self.next = [], [], 40
        self.fail = None

    def submit(self, job):
        job()

    def notify(self, replaces, icon, summary, body, actions, hints):
        if self.fail:
            raise self.fail
        ident = replaces or self.next
        self.next += 1
        self.shown.append(NS(id=ident, replaces=replaces, summary=summary, body=body, actions=list(actions), hints=dict(hints)))
        return ident

    def close(self, ident):
        self.closed.append(ident)


def center(capabilities):
    with patch('tg_ascii.logos.asset_path', return_value='/synthetic/icon.png'):
        return linux.DBusCenter(Server(capabilities))


def reply_callback():
    reply = Mock()
    reply.compose = Mock()
    return reply


class ServerKindsTests(TestCase):
    def test_kde_gets_a_text_field_and_sends_once(self):
        adapter, reply, report = center(KDE), reply_callback(), Mock()
        adapter.show('Synthetic · Ana', 'hola', 'chat-1', report, reply, Mock())
        shown = adapter.transport.shown[-1]
        self.assertEqual(shown.actions, ['default', tr('Open'), 'inline-reply', tr('Reply')])
        self.assertIn('x-kde-reply-placeholder-text', shown.hints)
        self.assertEqual(shown.hints['desktop-entry'], ('s', 'telegraph'))
        adapter.signal('NotificationReplied', (shown.id, 'respuesta sintética'))
        adapter.signal('NotificationReplied', (shown.id, 'duplicada'))           # server repeats itself
        adapter.signal('ActionInvoked', (shown.id, 'inline-reply'))
        reply.assert_called_once_with('respuesta sintética')
        reply.compose.assert_not_called()
        self.assertEqual(adapter.transport.closed, [shown.id])
        report.assert_not_called()

    def test_gnome_has_no_text_field_so_a_reply_button_opens_the_window(self):
        adapter, reply = center(GNOME), reply_callback()
        adapter.show('Synthetic · Ana', 'hola', 'chat-1', Mock(), reply, Mock())
        shown = adapter.transport.shown[-1]
        self.assertEqual(shown.actions, ['default', tr('Open'), 'reply', tr('Reply')])
        self.assertNotIn('x-kde-reply-placeholder-text', shown.hints)
        adapter.signal('ActionInvoked', (shown.id, 'reply'))
        adapter.signal('ActionInvoked', (shown.id, 'reply'))
        reply.compose.assert_called_once_with('Synthetic · Ana')
        reply.assert_not_called()  # the window sends, not the notification

    def test_a_server_without_actions_shows_the_message_only(self):
        adapter, reply, activate = center(MINIMAL), reply_callback(), Mock()
        adapter.show('Synthetic · Ana', 'hola', 'chat-1', Mock(), reply, activate)
        shown = adapter.transport.shown[-1]
        self.assertEqual(shown.actions, [])
        adapter.signal('NotificationReplied', (shown.id, 'no field, no reply'))
        adapter.signal('ActionInvoked', (shown.id, 'reply'))
        adapter.signal('ActionInvoked', (shown.id, 'default'))
        reply.assert_not_called(); reply.compose.assert_not_called(); activate.assert_not_called()
        self.assertEqual(len(adapter.entries), 1)                  # nothing offered, nothing consumed

    def test_only_offered_actions_come_back(self):
        gnome, kde = center(GNOME), center(KDE)
        for adapter in (gnome, kde):
            adapter.show('t', 'b', 'chat-1', Mock(), reply_callback(), None)
        reply = gnome.entries[gnome.transport.shown[-1].id].reply
        gnome.signal('NotificationReplied', (gnome.transport.shown[-1].id, 'GNOME has no text field'))
        gnome.signal('ActionInvoked', (gnome.transport.shown[-1].id, 'default'))   # no click was offered
        reply.assert_not_called()
        self.assertEqual(len(gnome.entries), 1)
        reply = kde.entries[kde.transport.shown[-1].id].reply
        kde.signal('ActionInvoked', (kde.transport.shown[-1].id, 'reply'))         # KDE showed the field instead
        reply.compose.assert_not_called()

    def test_a_reply_without_a_window_is_not_offered_as_a_button(self):
        adapter = center(GNOME)
        adapter.show('t', 'b', 'chat-1', Mock(), Mock(spec=[]), None)  # no compose attribute
        self.assertEqual(adapter.transport.shown[-1].actions, [])

    def test_click_opens_the_chat_once(self):
        adapter, activate = center(GNOME), Mock()
        adapter.show('t', 'b', 'chat-1', Mock(), None, activate)
        ident = adapter.transport.shown[-1].id
        adapter.signal('ActionInvoked', (ident, 'default'))
        adapter.signal('ActionInvoked', (ident, 'default'))
        activate.assert_called_once_with()

    def test_dismissing_cancels_the_reply(self):
        adapter, reply = center(KDE), reply_callback()
        adapter.show('t', 'b', 'chat-1', Mock(), reply, None)
        ident = adapter.transport.shown[-1].id
        adapter.signal('NotificationClosed', (ident, 2))
        adapter.signal('NotificationReplied', (ident, 'too late'))
        reply.assert_not_called()

    def test_other_apps_notifications_are_ignored(self):
        adapter, reply = center(KDE), reply_callback()
        adapter.show('t', 'b', 'chat-1', Mock(), reply, Mock())
        adapter.signal('NotificationReplied', (999, 'someone else'))
        adapter.signal('ActionInvoked', (999, 'default'))
        adapter.signal('NotificationClosed', (999, 1))
        reply.assert_not_called()
        self.assertEqual(len(adapter.entries), 1)

    def test_one_notification_per_chat_and_each_reply_goes_to_its_own_message(self):
        adapter = center(KDE)
        first, second, other = reply_callback(), reply_callback(), reply_callback()
        adapter.show('Ana', 'one', 'chat-1', Mock(), first, None)
        adapter.show('Ana', 'two', 'chat-1', Mock(), second, None)
        adapter.show('Luis', 'three', 'chat-2', Mock(), other, None)
        shown = adapter.transport.shown
        self.assertEqual(shown[1].replaces, shown[0].id)          # updated in place
        self.assertNotEqual(shown[2].id, shown[0].id)
        adapter.signal('NotificationReplied', (shown[1].id, 'to the latest'))
        second.assert_called_once_with('to the latest')
        first.assert_not_called(); other.assert_not_called()

    def test_notify_failure_is_reported_and_nothing_is_kept(self):
        adapter, report = center(KDE), Mock()
        adapter.transport.fail = OSError('server gone')
        adapter.show('t', 'b', 'chat-1', report, reply_callback(), None)
        report.assert_called_once()
        self.assertEqual(adapter.entries, {})

    def test_text_is_cleaned_and_bounded(self):
        adapter = center(MINIMAL)
        adapter.show('a\x00b' + 'x' * 300, 'c\x07d' + 'y' * 2000, 'chat-1', Mock())
        shown = adapter.transport.shown[-1]
        self.assertTrue(shown.summary.startswith('ab') and len(shown.summary) == 200)
        self.assertTrue(shown.body.startswith('cd') and len(shown.body) == 1000)


class LockTests(TestCase):
    def test_lock_closes_everything_and_forgets_pending_replies(self):
        adapter, reply, activate = center(KDE), reply_callback(), Mock()
        adapter.show('Private name', 'Private text', 'chat-1', Mock(), reply, activate)
        ident = adapter.transport.shown[-1].id
        adapter.set_locked(True)
        self.assertEqual(adapter.transport.closed, [ident])
        adapter.signal('NotificationReplied', (ident, 'must not send'))
        adapter.signal('ActionInvoked', (ident, 'default'))
        adapter.set_locked(False)
        adapter.signal('NotificationReplied', (ident, 'still must not send'))
        reply.assert_not_called(); activate.assert_not_called()

    def test_locked_notifications_are_redacted_and_offer_no_reply(self):
        adapter = center(KDE)
        adapter.set_locked(True)
        adapter.show('Private name', 'Private text', 'chat-1', Mock(), reply_callback(), Mock())
        shown = adapter.transport.shown[-1]
        self.assertEqual((shown.summary, shown.body), ('TeleGraph', tr('New message')))
        self.assertNotIn('inline-reply', shown.actions)

    def test_a_notification_delivered_after_the_lock_is_closed(self):
        adapter, reply = center(KDE), reply_callback()
        # Lock after the request leaves the client but before its ID returns.
        # Work still in the idle queue should never call Notify at all.
        notify = adapter.transport.notify
        def in_flight(*args):
            ident = notify(*args)
            adapter.set_locked(True)
            return ident
        adapter.transport.notify = in_flight
        adapter.show('Private name', 'Private text', 'chat-1', Mock(), reply, None)
        ident = adapter.transport.shown[-1].id
        self.assertIn(ident, adapter.transport.closed)
        self.assertEqual(adapter.entries, {})


class CenterTests(TestCase):
    def test_linux_prefers_dbus_and_falls_back_to_notify_send(self):
        center_ = NotificationCenter(Mock())
        with patch.object(sys, 'platform', 'linux'), patch('tg_ascii.linux_notifications.create', return_value='dbus'):
            center_._create_adapter()
        self.assertEqual(center_.adapter, 'dbus')
        with patch.object(sys, 'platform', 'linux'), \
                patch('tg_ascii.linux_notifications.create', side_effect=ImportError('no gi')), \
                patch.object(LinuxCenter, '__init__', return_value=None):
            center_._create_adapter()
        self.assertIsInstance(center_.adapter, LinuxCenter)


def desktop(backend, account='one'):
    app = NS(worker=NS(events=SimpleQueue()), closed=False, closing=False, demo=False, status=Mock(),
             service=NS(entries={account: {}}, services={account: NS(backend=backend)}),
             account_event=Mock(), reopen_window=Mock())
    app.reply_from_notification = lambda context: DesktopPlus.reply_from_notification(app, context)
    return app


def drain(app):
    while not app.worker.events.empty():
        handler, value = app.worker.events.get_nowait()
        handler(value)


class EndToEndTests(IsolatedAsyncioTestCase):
    """Notification → desktop callback → backend, with a synthetic account."""

    def worker(self, app):
        loop = asyncio.get_running_loop()
        pending = []

        def submit(coroutine, success, failure):
            task = loop.create_task(coroutine)
            task.add_done_callback(lambda done: (failure(done.exception()) if done.exception() else success(done.result())))
            pending.append(task)
        app.worker.submit = submit
        return pending

    async def test_kde_reply_reaches_the_right_account_chat_and_message_once(self):
        backend = NS(send_formatted=AsyncMock(return_value=NS(id=900)))
        app = desktop(backend)
        pending = self.worker(app)
        reply = DesktopPlus.notification_reply_callback(app, 'one', 42, 7, backend)
        adapter = center(KDE)
        adapter.show('Synthetic · Ana', 'hola', 'chat-1', Mock(), reply, None)
        ident = adapter.transport.shown[-1].id
        with patch('tg_ascii.app_lock.show_locked', return_value=False):
            adapter.signal('NotificationReplied', (ident, 'ok'))
            adapter.signal('NotificationReplied', (ident, 'ok'))   # duplicated by the server
            reply('ok')                                             # and by anything else holding it
            drain(app)
            await asyncio.gather(*pending)
        backend.send_formatted.assert_awaited_once_with(42, 'ok', [], reply_to=7)
        app.account_event.assert_called_once()

    async def test_a_reply_after_logout_is_not_sent(self):
        backend = NS(send_formatted=AsyncMock())
        app = desktop(backend)
        app.dialog = Mock(return_value=(Mock(), Mock()))
        reply = DesktopPlus.notification_reply_callback(app, 'one', 42, 7, backend)
        app.service.entries.clear()                                 # the account logged out meanwhile
        with patch('tg_ascii.app_lock.show_locked', return_value=False), \
                patch('tg_ascii.desktop_plus.ttk'), patch('tg_ascii.desktop_plus.tk'):
            reply('hola')
            drain(app)
        backend.send_formatted.assert_not_called()

    async def test_compose_is_ignored_once_the_reply_was_used(self):
        backend = NS(send_formatted=AsyncMock())
        app = desktop(backend)
        self.worker(app)
        reply = DesktopPlus.notification_reply_callback(app, 'one', 42, 7, backend)
        reply('first')
        app.worker.events.get_nowait()
        reply.compose('Synthetic · Ana')
        self.assertTrue(app.worker.events.empty())


class ReplyWindowTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.root.withdraw()
        self.backend = NS(send_formatted=AsyncMock(return_value=NS(id=901)))
        self.app = desktop(self.backend)
        self.app.root = self.root

        def dialog(title, size, unique=True):
            window = tk.Toplevel(self.root)
            frame = ttk.Frame(window)
            frame.pack(fill='both', expand=True)
            return window, frame
        self.app.dialog = dialog
        self.sent = []

        def submit(coroutine, success, failure):
            self.sent.append(asyncio.get_running_loop().create_task(coroutine))
        self.app.worker.submit = submit
        self.reply = DesktopPlus.notification_reply_callback(self.app, 'one', 42, 7, self.backend)

    async def asyncTearDown(self):
        self.root.destroy()
        # Free the Tcl interpreter here: a later gc on another thread would abort the process.
        self.root = self.app = self.reply = None
        gc.collect()

    def open(self):
        with patch('tg_ascii.app_lock.show_locked', return_value=False):
            self.reply.compose('Synthetic · Ana')
            drain(self.app)
        return getattr(self.app, '_notification_replies', {}).get(('one', 42, 7))

    async def test_send_from_the_window_once(self):
        window = self.open()
        self.app.reopen_window.assert_called_once()
        self.assertIs(self.open(), window)                       # a second click focuses the same window
        window.reply_editor.insert('1.0', 'desde la ventana')
        with patch('tg_ascii.app_lock.show_locked', return_value=False):
            window.reply_button.invoke()
            self.assertFalse(window.winfo_exists())               # closed on the first press
            self.assertIsNone(self.open())                        # the used reply cannot reopen
            drain(self.app)
            await asyncio.gather(*self.sent)
        self.backend.send_formatted.assert_awaited_once_with(42, 'desde la ventana', [], reply_to=7)

    async def test_cancel_and_empty_text_send_nothing(self):
        window = self.open()
        window.reply_button.invoke()                              # empty: stays open
        self.assertTrue(window.winfo_exists())
        buttons = [w for w in window.reply_button.master.winfo_children() if isinstance(w, ttk.Button)]
        next(b for b in buttons if b is not window.reply_button).invoke()   # Cancel
        self.assertFalse(window.winfo_exists())
        drain(self.app)
        self.backend.send_formatted.assert_not_called()
        self.assertIsNotNone(self.open())                         # cancelled: the reply can still be written

    async def test_locked_app_waits_for_unlock(self):
        with patch('tg_ascii.app_lock.show_locked', return_value=True) as locked:
            self.reply.compose('Synthetic · Ana')
            drain(self.app)
        locked.assert_called_once()
        self.assertFalse(getattr(self.app, '_notification_replies', {}))

    async def test_switched_account_opens_nothing(self):
        self.app.service.services['one'] = NS(backend=object())    # signed in again: another backend
        self.assertIsNone(self.open())
        self.app.status.set.assert_called_once()


class RaceTests(IsolatedAsyncioTestCase):
    """Between the notification callback and the send: lock, deletion and permission (synthetic client)."""

    async def asyncSetUp(self):
        from telethon import types as T
        self.T = T
        self.original = T.Message(7, T.PeerUser(42), message='original sintético')
        self.client = NS(get_messages=AsyncMock(return_value=self.original))
        self.backend = NS(client=self.client, send_formatted=AsyncMock(return_value=NS(id=901)),
                          _capability_entities={}, _capability_full={}, account_profile=NS(user_id=1))
        self.app = desktop(self.backend)
        self.app.dialog = Mock(return_value=(Mock(), Mock()))
        self.locked = False
        self.after_unlock = []
        loop = asyncio.get_running_loop()
        self.tasks = []

        def submit(coroutine, success, failure):
            task = loop.create_task(coroutine)
            task.add_done_callback(lambda done: failure(done.exception()) if done.exception() else success(done.result()))
            self.tasks.append(task)
        self.app.worker.submit = submit

    def show_locked(self, app, after=None):
        if self.locked and after is not None:
            self.after_unlock.append(after)
        return self.locked

    async def reply(self, text='respuesta'):
        with patch('tg_ascii.app_lock.show_locked', self.show_locked), \
                patch('tg_ascii.app_lock.is_locked', lambda app: self.locked), \
                patch('tg_ascii.desktop_plus.ttk'), patch('tg_ascii.desktop_plus.tk'):
            DesktopPlus.reply_from_notification(self.app, ('one', 42, 7, self.backend, text))
            while self.tasks:
                await asyncio.gather(*self.tasks, return_exceptions=True)
                self.tasks = [t for t in self.tasks if not t.done()]
                await asyncio.sleep(0)

    async def test_existing_message_gets_the_directed_reply_once(self):
        await self.reply()
        self.client.get_messages.assert_awaited_once_with(42, ids=7)
        self.backend.send_formatted.assert_awaited_once_with(42, 'respuesta', [], reply_to=7)

    async def test_deleted_original_sends_nothing_and_keeps_the_text(self):
        for missing in (None, self.T.MessageEmpty(7, self.T.PeerUser(42))):
            self.client.get_messages.return_value = missing
            self.app.dialog.reset_mock()
            await self.reply()
            self.backend.send_formatted.assert_not_called()   # never sent without its quote
            self.app.dialog.assert_called_once()               # the copyable-text window

    async def test_lock_while_queued_holds_the_reply_until_unlock(self):
        real = DesktopPlus.reply_from_notification
        calls = []

        def locking_fetch(peer, ids):
            self.locked = True                                  # the app locks during the check
            return self.original
        self.client.get_messages.side_effect = locking_fetch
        with patch.object(DesktopPlus, 'reply_from_notification', lambda app, context: (calls.append(context), real(app, context))):
            self.app.reply_from_notification = lambda context: DesktopPlus.reply_from_notification(self.app, context)
            await self.reply()
        self.backend.send_formatted.assert_not_called()
        self.assertEqual(len(self.after_unlock), 1)            # waiting for the unlock, not dropped
        self.locked = False
        self.client.get_messages.side_effect = None
        with patch('tg_ascii.app_lock.show_locked', self.show_locked), \
                patch('tg_ascii.app_lock.is_locked', lambda app: self.locked):
            self.after_unlock.pop()()
            while self.tasks:
                await asyncio.gather(*self.tasks, return_exceptions=True)
                self.tasks = [t for t in self.tasks if not t.done()]
        self.backend.send_formatted.assert_awaited_once_with(42, 'respuesta', [], reply_to=7)

    async def test_locked_before_the_worker_ran_checks_again_after_unlock(self):
        self.locked = True
        await self.reply()
        self.client.get_messages.assert_not_called()
        self.backend.send_formatted.assert_not_called()
        self.assertEqual(len(self.after_unlock), 1)

    async def test_lost_permission_sends_nothing(self):
        T = self.T
        self.backend._capability_entities[42] = T.Channel(
            42, 'Grupo sintético', T.ChatPhotoEmpty(), None, megagroup=True, access_hash=1,
            default_banned_rights=T.ChatBannedRights(until_date=None, send_messages=True))
        await self.reply()
        self.backend.send_formatted.assert_not_called()
        self.app.dialog.assert_called_once()

    async def test_logout_during_the_check_sends_nothing(self):
        def logout(peer, ids):
            self.app.service.entries.clear()
            return self.original
        self.client.get_messages.side_effect = logout
        await self.reply()
        self.backend.send_formatted.assert_not_called()

    async def test_secret_chats_are_not_fetched(self):
        with patch('tg_ascii.secret_chats.is_secret_peer', return_value=True):
            await self.reply()
        self.client.get_messages.assert_not_called()
        self.backend.send_formatted.assert_awaited_once()


class MacUN:
    """Synthetic UNUserNotificationCenter: records what TeleGraph removes."""
    def __init__(self):
        self.removed = []

    def removeAllPendingNotificationRequests(self):
        self.removed.append('pending')

    def removeAllDeliveredNotifications(self):
        self.removed.append('delivered')


def mac_process():
    """A MacCenter as a fresh process holds it, without the native framework."""
    import threading
    from collections import OrderedDict
    from tg_ascii.notifications import MacCenter
    adapter = MacCenter.__new__(MacCenter)
    adapter.center, adapter.lock = MacUN(), threading.RLock()
    adapter.actions, adapter.pending = OrderedDict(), OrderedDict()
    adapter.privacy_locked, adapter.privacy_generation = False, 0
    return adapter


class ColdStartTests(TestCase):
    """A card still on screen after TeleGraph quit, answered from the system."""

    def setUp(self):
        from tg_ascii import notifications
        self.notifications = notifications
        self.heard = []
        notifications.set_orphan_listener(None)
        self.addCleanup(notifications.set_orphan_listener, None)

    def test_mac_reply_to_a_card_of_an_earlier_process_is_reported_not_lost(self):
        earlier, later = mac_process(), mac_process()
        reply = Mock()
        earlier.actions['token-1'] = {'reply': reply, 'open': None}
        # Process ends; macOS relaunches TeleGraph to deliver the typed reply to the new process.
        self.notifications.set_orphan_listener(self.heard.append)
        later.handle_reply('token-1', 'respuesta sintética')
        reply.assert_not_called()
        self.assertEqual(self.heard, [('respuesta sintética', 'token-1')])

    def test_mac_orphan_waits_for_the_app_listener(self):
        mac_process().handle_reply('token-x', 'antes de la ventana')
        mac_process().handle_reply('token-y', '   ')           # empty text is not a reply
        self.notifications.set_orphan_listener(self.heard.append)
        self.assertEqual(self.heard, [('antes de la ventana', 'token-x')])

    def test_mac_quit_withdraws_cards_and_their_actions(self):
        adapter, reply = mac_process(), Mock()
        adapter.actions['token-1'] = {'reply': reply, 'open': None}
        adapter.withdraw_all()
        self.assertEqual(adapter.center.removed, ['pending', 'delivered'])
        self.notifications.set_orphan_listener(self.heard.append)
        adapter.handle_reply('token-1', 'tarde')
        reply.assert_not_called()
        self.assertEqual(self.heard, [('tarde', 'token-1')])

    def test_windows_quit_clears_the_action_center(self):
        from tg_ascii.notifications import APP_ID, WindowsCenter
        cleared, hidden = [], []
        manager = NS(history=NS(clear_with_id=cleared.append))
        module = NS(ToastNotificationManager=manager)
        adapter = WindowsCenter.__new__(WindowsCenter)
        adapter.notifier = NS(hide=hidden.append)
        adapter.retained = {'chat-1': 'toast-1', 'chat-2': 'toast-2'}
        with patch.dict(sys.modules, {'winrt': NS(), 'winrt.windows': NS(), 'winrt.windows.ui': NS(),
                                      'winrt.windows.ui.notifications': module}):
            adapter.withdraw_all()
        self.assertEqual(cleared, [APP_ID])
        self.assertEqual(hidden, ['toast-1', 'toast-2'])
        self.assertEqual(adapter.retained, {})

    def test_linux_quit_closes_every_card_so_no_reply_reaches_nobody(self):
        for capabilities in (KDE, GNOME):
            with self.subTest(capabilities=sorted(capabilities)):
                adapter, reply = center(capabilities), reply_callback()
                adapter.show('Synthetic · Ana', 'hola', 'chat-1', Mock(), reply, None)
                adapter.show('Synthetic · Bo', 'hey', 'chat-2', Mock(), reply_callback(), None)
                ids = [shown.id for shown in adapter.transport.shown]
                adapter.withdraw_all()
                self.assertEqual(sorted(adapter.transport.closed), sorted(ids))
                adapter.signal('NotificationReplied', (ids[0], 'tarde'))
                adapter.signal('ActionInvoked', (ids[0], 'reply'))
                reply.assert_not_called()
                reply.compose.assert_not_called()

    def test_linux_new_process_ignores_ids_it_never_showed(self):
        earlier, reply = center(KDE), reply_callback()
        earlier.show('Synthetic · Ana', 'hola', 'chat-1', Mock(), reply, None)
        ident = earlier.transport.shown[-1].id
        later = center(KDE)  # D-Bus signals are broadcast: the id may be another app's
        self.notifications.set_orphan_listener(self.heard.append)
        later.signal('NotificationReplied', (ident, 'tarde'))
        reply.assert_not_called()
        self.assertEqual(self.heard, [])

    def test_center_withdraws_through_its_adapter_and_startup_clears_old_cards(self):
        hub = NotificationCenter(Mock())
        hub.withdraw_all()  # nothing shown in this process: nothing to do
        adapter = NS(withdraw_all=Mock(), set_locked=Mock())
        hub.adapter = adapter
        hub.withdraw_all()
        adapter.withdraw_all.assert_called_once()
        report = Mock()
        fresh = NotificationCenter(report)
        with patch.object(sys, 'platform', 'darwin'), \
                patch.object(NotificationCenter, '_create_adapter', lambda self: setattr(self, 'adapter', adapter)):
            fresh.clear_previous()
        self.assertEqual(adapter.withdraw_all.call_count, 2)
        failing = NotificationCenter(report)
        with patch.object(sys, 'platform', 'win32'), \
                patch.object(NotificationCenter, '_create_adapter', Mock(side_effect=OSError('no identity'))):
            failing.clear_previous()
        self.assertIsNone(failing.adapter)
        report.assert_not_called()  # a source run without notifications stays quiet
        with patch.object(sys, 'platform', 'linux'), patch.object(NotificationCenter, '_create_adapter') as create:
            NotificationCenter(report).clear_previous()
        create.assert_not_called()


class OrphanDialogTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.root.withdraw()

    async def asyncTearDown(self):
        self.root.destroy()
        self.root = None
        gc.collect()

    async def test_orphaned_reply_shows_the_text_and_sends_nothing(self):
        backend = NS(send_formatted=AsyncMock())
        app = desktop(backend)
        frames = []

        def dialog(title, size):
            window = tk.Toplevel(self.root)
            frame = ttk.Frame(window)
            frame.pack()
            frames.append(frame)
            return window, frame
        app.dialog = dialog
        with patch('tg_ascii.app_lock.show_locked', return_value=False):
            DesktopPlus.notification_reply_orphaned(app, ('respuesta sintética', None))
        editor = next(child for child in frames[0].winfo_children() if isinstance(child, tk.Text))
        self.assertEqual(editor.get('1.0', 'end-1c'), 'respuesta sintética')
        labels = [child.cget('text') for child in frames[0].winfo_children() if isinstance(child, ttk.Label)]
        self.assertIn(tr('TeleGraph was closed when you replied.'), labels)
        backend.send_formatted.assert_not_awaited()

    async def test_orphaned_reply_waits_while_locked(self):
        app = desktop(NS(send_formatted=AsyncMock()))
        app.dialog = Mock()
        with patch('tg_ascii.app_lock.show_locked', return_value=True) as locked:
            DesktopPlus.notification_reply_orphaned(app, ('privada', None))
        locked.assert_called_once()
        app.dialog.assert_not_called()


class ReplyTargetStoreTests(TestCase):
    def setUp(self):
        import tempfile
        from tg_ascii.notification_targets import ReplyTargets
        self.ReplyTargets = ReplyTargets
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'data' / 'notification-replies.sqlite'

    def test_a_token_survives_the_process_and_is_taken_once(self):
        self.ReplyTargets(self.path).put('t1', 'one', 42, 7)
        later, other = self.ReplyTargets(self.path), self.ReplyTargets(self.path)   # relaunch, and a second process
        self.assertEqual(later.peek('t1'), ('one', 42, 7))
        self.assertEqual(later.take('t1'), ('one', 42, 7))
        self.assertIsNone(other.take('t1'))
        self.assertIsNone(later.take('t1'))
        from tg_ascii.notification_targets import TAKEN
        self.assertEqual(other.peek('t1'), TAKEN)   # a duplicate is recognised, not reported as lost
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_tokens_expire_and_lock_forgets_them(self):
        now = [1000.0]
        store = self.ReplyTargets(self.path, clock=lambda: now[0])
        store.put('old', 'one', 42, 7)
        store.put('new', 'one', 43, 8)
        now[0] += store.LIFETIME + 1
        self.assertIsNone(store.take('old'))
        store.put('fresh', 'one', 44, 9)
        store.clear()
        self.assertIsNone(self.ReplyTargets(self.path, clock=lambda: now[0]).peek('fresh'))

    def test_only_identifiers_are_stored(self):
        self.ReplyTargets(self.path).put('t1', 'one', 42, 7)
        raw = self.path.read_bytes()
        self.assertNotIn('respuesta'.encode(), raw)

    def test_memory_store_when_there_is_no_folder(self):
        store = self.ReplyTargets(None)
        self.assertFalse(store.persistent)
        store.put('t1', 'one', 42, 7)
        self.assertEqual(store.take('t1'), ('one', 42, 7))
        self.assertIsNone(store.take('t1'))
        from tg_ascii.notification_targets import TAKEN
        self.assertEqual(store.peek('t1'), TAKEN)


class MacStoredTargetTests(TestCase):
    def test_lock_clears_the_store_and_keeps_cards_only_with_a_persistent_store(self):
        from tg_ascii.notification_targets import ReplyTargets
        adapter = mac_process()
        self.assertFalse(adapter.keeps_cards)
        adapter.targets = ReplyTargets(None)
        self.assertFalse(adapter.keeps_cards)
        adapter.targets = Mock(persistent=True)
        self.assertFalse(adapter.keeps_cards)  # macOS does not hand a relaunched TeleGraph the reply
        adapter.set_locked(True)
        adapter.targets.clear.assert_called_once()
        self.assertEqual(adapter.center.removed, ['pending', 'delivered'])

    def test_center_keeps_mac_cards_on_quit_when_they_can_be_answered(self):
        hub = NotificationCenter(Mock())
        hub.adapter = NS(withdraw_all=Mock(), set_locked=Mock(), keeps_cards=True)
        hub.withdraw_all()
        hub.adapter.withdraw_all.assert_not_called()
        with patch.object(sys, 'platform', 'darwin'):
            hub.clear_previous()
        hub.adapter.withdraw_all.assert_not_called()

    def test_mac_delegate_is_set_before_launch_and_reused_by_the_app(self):
        # A reply that relaunches TeleGraph reaches only a delegate set before Tk finishes launching.
        from tg_ascii import notifications
        early = mac_process()
        self.addCleanup(setattr, notifications, '_early_mac', None)
        notifications._early_mac = None
        with patch.object(sys, 'platform', 'darwin'), patch.object(notifications, 'MacCenter', Mock(return_value=early)) as made:
            notifications.install_early()
            notifications.install_early()                       # once per process
            made.assert_called_once_with()
            notifications.set_orphan_listener(None)
            self.addCleanup(notifications.set_orphan_listener, None)
            early.handle_reply('token-frio', 'respuesta al relanzar')  # before the app has any listener
            hub = NotificationCenter(Mock())
            hub.targets = store = Mock(persistent=True)
            hub.clear_previous()
            made.assert_called_once_with()                      # the app takes the early adapter
        self.assertIs(hub.adapter, early)
        self.assertIs(early.targets, store)
        self.assertIsNone(notifications._early_mac)
        heard = []
        notifications.set_orphan_listener(heard.append)
        self.assertEqual(heard, [('respuesta al relanzar', 'token-frio')])

    def test_mac_registers_background_reply_before_posting_and_withdraws_it_on_quit(self):
        from tg_ascii import notifications
        center, content = Mock(), Mock()
        events = []
        action = Mock()
        category = Mock()
        def make_action(ident, title, options, button, placeholder):
            self.assertEqual((ident, options), ('reply', 1))
            return action
        def make_category(ident, actions, intents, options):
            self.assertEqual(actions, [action])
            category.identifier.return_value = ident
            return category
        def registered(categories):
            self.assertEqual(categories, {category})
            events.append('registered')
        def posted(request, completion):
            self.assertEqual(request, content)
            content.setCategoryIdentifier_.assert_called_once_with(category.identifier())
            events.append('posted')
            completion(None)
        center.setNotificationCategories_.side_effect = registered
        center.addNotificationRequest_withCompletionHandler_.side_effect = posted
        center.requestAuthorizationWithOptions_completionHandler_.side_effect = lambda opts, done: done(True, None)
        api = NS(UNNotificationActionOptionAuthenticationRequired=1, UNNotificationActionOptionForeground=4,
                 UNAuthorizationOptionAlert=1, UNUserNotificationCenter=NS(currentNotificationCenter=lambda: center),
                 UNMutableNotificationContent=NS(alloc=lambda: NS(init=lambda: content)),
                 UNNotificationRequest=NS(requestWithIdentifier_content_trigger_=lambda ident, obj, trigger: obj),
                 UNTextInputNotificationAction=NS(actionWithIdentifier_title_options_textInputButtonTitle_textInputPlaceholder_=make_action),
                 UNNotificationCategory=NS(categoryWithIdentifier_actions_intentIdentifiers_options_=make_category))
        foundation = NS(NSBundle=NS(mainBundle=lambda: NS(bundleIdentifier=lambda: notifications.APP_ID)))
        with patch.dict(sys.modules, {'Foundation': foundation, 'UserNotifications': api, 'objc': Mock()}), \
                patch.object(notifications, '_mac_delegate_class', Mock()):
            adapter = notifications.MacCenter()
        self.assertEqual(events, ['registered'])
        adapter.targets = NS(persistent=True, put=Mock())
        reply = Mock()
        reply.target = ('one', 42, 7)
        adapter.show('Test', 'Synthetic', 'sample', Mock(), reply)
        hub = NotificationCenter(Mock())
        hub.adapter = adapter
        hub.withdraw_all()
        self.assertEqual(events, ['registered', 'posted'])
        center.removeAllDeliveredNotifications.assert_called_once_with()  # even with a persistent store

    def test_install_early_does_nothing_off_macos_or_unbundled(self):
        from tg_ascii import notifications
        self.addCleanup(setattr, notifications, '_early_mac', None)
        notifications._early_mac = None
        with patch.object(sys, 'platform', 'win32'), patch.object(notifications, 'MacCenter') as made:
            notifications.install_early()
        made.assert_not_called()
        with patch.object(sys, 'platform', 'darwin'), patch.object(notifications, 'MacCenter', Mock(side_effect=RuntimeError)):
            notifications.install_early()
        self.assertIsNone(notifications._early_mac)

    def test_the_reply_callback_names_its_target(self):
        app = desktop(NS())
        reply = DesktopPlus.notification_reply_callback(app, 'one', 42, 7, NS())
        self.assertEqual(reply.target, ('one', 42, 7))


class ColdReplyRouteTests(IsolatedAsyncioTestCase):
    """macOS relaunched TeleGraph with a reply typed on a card of the earlier process."""

    async def asyncSetUp(self):
        import tempfile
        from tg_ascii.notification_targets import ReplyTargets
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        path = Path(self.folder.name) / 'notification-replies.sqlite'
        ReplyTargets(path).put('token-1', 'one', 42, 7)       # stored by the earlier process
        self.store = ReplyTargets(path)                         # this process
        self.client = NS(is_connected=Mock(return_value=True),
                         get_messages=AsyncMock(return_value=NS(id=7, message='hola')))
        self.backend = NS(client=self.client, send_formatted=AsyncMock(return_value=NS(id=901)))
        self.app = desktop(self.backend)
        self.app.reply_targets = self.store
        self.app.notification_reply_orphaned = lambda payload, attempt=0: DesktopPlus.notification_reply_orphaned(self.app, payload, attempt)
        self.app.root = NS(after=Mock())
        self.app.dialog = Mock(side_effect=AssertionError('no dialog expected'))
        self.pending = []
        loop = asyncio.get_running_loop()

        def submit(coroutine, success, failure):
            task = loop.create_task(coroutine)
            task.add_done_callback(lambda done: (failure(done.exception()) if done.exception() else success(done.result())))
            self.pending.append(task)
        self.app.worker.submit = submit

    async def deliver(self, *payloads):
        with patch('tg_ascii.app_lock.show_locked', return_value=False), \
                patch('tg_ascii.app_lock.is_locked', return_value=False):
            for payload in payloads:
                DesktopPlus.notification_reply_orphaned(self.app, payload)
            drain(self.app)
            await asyncio.gather(*self.pending, return_exceptions=True)

    async def test_reply_reaches_the_original_message_once(self):
        await self.deliver(('respuesta en frío', 'token-1'), ('respuesta en frío', 'token-1'))
        self.backend.send_formatted.assert_awaited_once_with(42, 'respuesta en frío', [], reply_to=7)
        self.client.get_messages.assert_awaited_once_with(42, ids=7)
        from tg_ascii.notification_targets import TAKEN
        self.assertEqual(self.store.peek('token-1'), TAKEN)

    async def test_a_deleted_original_is_not_answered_and_the_text_is_kept(self):
        from telethon import types
        self.client.get_messages = AsyncMock(return_value=types.MessageEmpty(7, types.PeerUser(42)))
        self.app.dialog = Mock(return_value=(None, None))
        with patch('tg_ascii.desktop_plus.ttk'), patch('tg_ascii.desktop_plus.tk'):
            await self.deliver(('respuesta en frío', 'token-1'))
        self.backend.send_formatted.assert_not_awaited()
        self.app.dialog.assert_called_once()

    async def test_waits_for_the_account_to_connect(self):
        self.client.is_connected = Mock(return_value=False)
        await self.deliver(('respuesta en frío', 'token-1'))
        self.backend.send_formatted.assert_not_awaited()
        self.app.root.after.assert_called_once()
        self.assertEqual(self.store.peek('token-1'), ('one', 42, 7))   # still claimable when it connects
        self.client.is_connected = Mock(return_value=True)
        retry = self.app.root.after.call_args[0][1]
        with patch('tg_ascii.app_lock.show_locked', return_value=False), \
                patch('tg_ascii.app_lock.is_locked', return_value=False):
            retry()
            drain(self.app)
            await asyncio.gather(*self.pending)
        self.backend.send_formatted.assert_awaited_once_with(42, 'respuesta en frío', [], reply_to=7)

    async def test_an_account_that_left_gets_the_text_to_copy(self):
        self.app.service.entries.clear()
        self.app.dialog = Mock(return_value=(None, None))
        with patch('tg_ascii.desktop_plus.ttk'), patch('tg_ascii.desktop_plus.tk'), \
                patch('tg_ascii.app_lock.show_locked', return_value=False):
            DesktopPlus.notification_reply_orphaned(self.app, ('respuesta en frío', 'token-1'), 90)
        self.backend.send_formatted.assert_not_awaited()
        self.app.dialog.assert_called_once()
        self.assertIsNotNone(self.store.peek('token-1'))
        self.assertIsNone(self.store.take('token-1'))

    async def test_locked_app_waits_and_sends_nothing(self):
        with patch('tg_ascii.app_lock.show_locked', return_value=True):
            DesktopPlus.notification_reply_orphaned(self.app, ('respuesta en frío', 'token-1'))
        self.backend.send_formatted.assert_not_awaited()
        self.assertEqual(self.store.peek('token-1'), ('one', 42, 7))


class WindowsActivatorTests(TestCase):
    """3.5: a reply typed on a Windows card after quitting reaches TeleGraph through its COM activator."""

    def setUp(self):
        from tg_ascii import notifications
        self.notifications = notifications
        notifications.set_orphan_listener(None)
        self.addCleanup(notifications.set_orphan_listener, None)
        self.addCleanup(setattr, notifications, '_windows_center', None)

    def windows(self, store):
        from collections import OrderedDict
        from tg_ascii.notifications import WindowsCenter
        adapter = WindowsCenter.__new__(WindowsCenter)
        adapter.notifier, adapter.retained, adapter.targets = Mock(setting=1), OrderedDict(), store
        return adapter

    def test_reply_arguments_and_typed_text(self):
        from tg_ascii.windows_activation import reply_of
        self.assertEqual(reply_of('reply:abc', {'reply': 'hola'}), ('abc', 'hola'))
        self.assertEqual(reply_of('reply', {'reply': 'hola'}), (None, 'hola'))
        self.assertIsNone(reply_of('open', {'reply': 'hola'}))
        self.assertIsNone(reply_of('reply:abc', {'reply': '  '}))
        self.assertIsNone(reply_of(None, {}))

    def test_registration_names_this_executable_per_user(self):
        from tg_ascii.windows_activation import CLSID, registry_values
        values = registry_values('C:\\Users\\qa\\TeleGraph\\TeleGraph.exe', 'org.tgas.desktop')
        self.assertIn((f'Software\\Classes\\CLSID\\{CLSID}\\LocalServer32', None, '"C:\\Users\\qa\\TeleGraph\\TeleGraph.exe"'), values)
        self.assertIn(('Software\\Classes\\AppUserModelId\\org.tgas.desktop', 'CustomActivator', CLSID), values)

    def test_source_runs_neither_serve_nor_register(self):
        from tg_ascii import windows_activation
        with patch.object(sys, 'platform', 'win32'):
            self.assertFalse(windows_activation.serve(Mock()))
            self.assertFalse(windows_activation.register('org.tgas.desktop'))

    def test_card_carries_an_opaque_token_bound_to_its_target(self):
        from tg_ascii.notification_targets import ReplyTargets
        store = ReplyTargets(None)
        adapter, document, toast = self.windows(store), Mock(), Mock()
        reply = Mock(); reply.target = ('qa-a', 42, 7)
        modules = {'winrt.windows.data.xml.dom': NS(XmlDocument=Mock(return_value=document)),
                   'winrt.windows.ui.notifications': NS(ToastNotification=Mock(return_value=toast), ToastActivatedEventArgs=object,
                                                        NotificationSetting=NS(ENABLED=1)),
                   'winrt.system': NS(unbox_string=lambda value: value)}
        with patch.dict('sys.modules', modules):
            adapter.show('QA', 'sintético', 'key', Mock(), reply)
        token, = adapter.actions
        self.assertIn(f'arguments="reply:{token}"', document.load_xml.call_args.args[0])
        self.assertIn('activationType="foreground"', document.load_xml.call_args.args[0])
        self.assertNotIn('qa-a', document.load_xml.call_args.args[0])
        self.assertEqual(store.peek(token), ('qa-a', 42, 7))
        # The WinRT event and the COM activator may both deliver the same reply: it is sent once.
        heard = []
        self.notifications.set_orphan_listener(heard.append)
        event = Mock(); event.as_.return_value = NS(arguments=f'reply:{token}', user_input={'reply': 'hola'})
        with patch.dict('sys.modules', modules):
            toast.add_activated.call_args.args[0](None, event)
        adapter.handle_reply(token, 'hola')
        reply.assert_called_once_with('hola')
        self.assertEqual(store.peek(token), self.notifications_taken())
        self.assertEqual(heard, [('hola', token)])  # the duplicate reaches the app, which finds it taken

    def notifications_taken(self):
        from tg_ascii.notification_targets import TAKEN
        return TAKEN

    def test_cards_stay_after_quitting_only_with_activator_and_persistent_store(self):
        adapter = self.windows(Mock(persistent=True))
        self.assertFalse(adapter.keeps_cards)
        adapter.activator = True
        self.assertTrue(adapter.keeps_cards)
        adapter.targets = Mock(persistent=False)
        self.assertFalse(adapter.keeps_cards)

    def test_lock_forgets_stored_targets(self):
        store = Mock(persistent=True)
        adapter = self.windows(store)
        adapter.actions['t'] = {'reply': Mock(), 'open': None}
        modules = {'winrt.windows.ui.notifications': NS(ToastNotificationManager=NS(history=Mock()))}
        with patch.dict('sys.modules', modules):
            adapter.set_locked(True)
        store.clear.assert_called_once_with()
        self.assertIsNone(adapter.actions['t']['reply'])

    def test_activator_reply_waits_for_the_app_then_goes_to_the_center(self):
        heard = []
        self.notifications._activated_reply('tok-1', 'antes')
        self.notifications.set_orphan_listener(heard.append)
        self.assertEqual(heard, [('antes', 'tok-1')])
        center = Mock()
        self.notifications._windows_center = center
        self.notifications._activated_reply('tok-2', 'después')
        center.handle_reply.assert_called_once_with('tok-2', 'después')

    def test_install_early_serves_the_activator_on_windows(self):
        from tg_ascii import windows_activation
        with patch.object(sys, 'platform', 'win32'), patch.object(windows_activation, 'serve') as serve:
            self.notifications.install_early()
        serve.assert_called_once_with(self.notifications._activated_reply)
