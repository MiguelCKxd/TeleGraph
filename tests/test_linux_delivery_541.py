"""Serialized GLib work, delayed IDs and shutdown. No running bus required."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from tg_ascii import linux_notifications as linux
from tg_ascii.notifications import notification_key, NotificationCenter


class Bus:
    capabilities = {'inline-reply', 'actions'}

    def __init__(self):
        self.pending, self.shown, self.closed = [], [], []
        self.allocate = False

    def submit(self, fn):
        self.pending.append(fn)

    def drain(self):
        while self.pending:
            self.pending.pop(0)()

    def notify(self, replaces, icon, title, body, actions, hints):
        ident = (None if self.allocate else replaces) or len(self.shown) + 1
        self.shown.append(NS(id=ident, title=title, body=body))
        return ident

    def close(self, ident):
        self.closed.append(ident)


class DeliveryTests(TestCase):
    def setUp(self):
        self.bus = Bus()
        self.center = linux.DBusCenter(self.bus)

    def send(self, key):
        reply = Mock()
        self.center.show('sender', 'content', key, self.fail, reply)
        return reply

    def test_burst_before_first_id_and_independent_account(self):
        first = self.send(notification_key('a', 1))
        second = self.send(notification_key('a', 1))
        other = self.send(notification_key('b', 1))
        self.bus.drain()
        self.assertEqual([x.id for x in self.bus.shown], [1, 1, 3])
        self.center.signal('NotificationReplied', (1, 'ok'))
        first.assert_not_called()
        second.assert_called_once_with('ok')
        other.assert_not_called()
        self.center.set_locked(True)
        self.bus.drain()
        self.assertCountEqual(self.bus.closed, [1, 3])

    def test_pending_private_work_never_sent_after_lock_or_quit(self):
        for lock in (True, False):
            with self.subTest(lock=lock):
                self.send('x')
                if lock:
                    self.center.set_locked(True)
                    self.center.set_locked(False)
                else:
                    self.center.withdraw_all(wait=0)
                self.bus.drain()
                self.assertFalse(self.bus.shown)

    def test_rollover_closes_oldest_and_keeps_recent(self):
        for i in range(linux.LIMIT + 3):
            self.send(str(i))
        self.bus.drain()
        self.assertEqual(len(self.center.entries), linux.LIMIT)
        self.assertEqual(self.bus.closed, [1, 2, 3])
        self.center.withdraw_all(wait=0)
        self.bus.drain()
        self.assertCountEqual(self.bus.closed, range(1, linux.LIMIT + 4))

    def test_changed_server_id_retires_old_action(self):
        self.bus.allocate = True
        old = self.send('x')
        self.bus.drain()
        new = self.send('x')
        self.bus.drain()
        self.center.signal('NotificationReplied', (1, 'stale'))
        self.center.signal('NotificationReplied', (2, 'current'))
        old.assert_not_called()
        new.assert_called_once_with('current')
        self.assertIn(1, self.bus.closed)

    def test_no_glib_thread_when_capabilities_are_unavailable(self):
        modules = {'gi': Mock(), 'gi.repository': NS(Gio=Mock(), GLib=Mock())}
        with patch.dict('sys.modules', modules), patch('threading.Thread') as thread, \
                patch('threading.Event.wait', return_value=True), \
                patch.object(linux.GioTransport, 'call', side_effect=OSError('no daemon')):
            with self.assertRaises(OSError):
                linux.GioTransport(Mock(), bus=Mock())
        thread.assert_not_called()

    def test_empty_linux_lock_does_not_open_session_bus(self):
        center = NotificationCenter(self.fail)
        with patch('sys.platform', 'linux'), patch.object(center, '_create_adapter') as create:
            center.set_locked(True)
            create.assert_not_called()
            self.assertTrue(center.locked)


class NotifySendTests(TestCase):
    def setUp(self):
        from tg_ascii.notifications import LinuxCenter
        with patch('shutil.which', side_effect=lambda name: '/fake/' + name):
            self.center = LinuxCenter()

    def test_slow_closes_are_serialized_off_tk_and_quit_joins_them(self):
        import threading
        ui = threading.get_ident()
        calls = []
        self.center.ids.update({'one': '12', 'two': '14'})
        self.center._close = lambda ident: calls.append((ident, threading.get_ident()))
        self.center.set_locked(True)
        self.center.withdraw_all()
        self.assertEqual([x[0] for x in calls], ['12', '14'])
        self.assertEqual(len(set(x[1] for x in calls)), 1)
        self.assertNotEqual(calls[0][1], ui)

    def test_replaced_process_cannot_reclaim_id_or_activate(self):
        from io import StringIO
        def process(value):
            result = Mock(stdout=StringIO(value + '\ndefault\n'))
            result.wait.return_value = 0
            return result
        callbacks = []
        first, second = Mock(), Mock()
        self.center._close = Mock()
        with patch('subprocess.Popen', side_effect=[process('11'), process('22')]), \
                patch('threading.Thread') as thread:
            for activate in (first, second):
                self.center.show('sender', 'content', 'chat', self.fail, activate=activate)
                callbacks.append(thread.call_args.kwargs['target'])
        callbacks[1]()
        callbacks[0]()
        self.assertEqual(self.center.ids['chat'], '22')
        first.assert_not_called()
        second.assert_called_once()
        self.center._close.assert_called_once_with('11')
