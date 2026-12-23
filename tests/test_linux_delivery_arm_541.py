"""GLib and notify-send ordering without a desktop bus or real subprocesses."""
from collections import deque
from types import SimpleNamespace as NS
import threading
import unittest
from unittest.mock import Mock, patch

from tg_ascii import linux_notifications as linux
from tg_ascii.notifications import LinuxCenter


class DeferredBus:
    capabilities = {'actions', 'inline-reply'}

    def __init__(self):
        self.queue = deque()
        self.shown = {}
        self.counter = 0
        self.closed = []
        self.new_id = False

    def submit(self, job):
        self.queue.append(job)

    def drain(self):
        while self.queue:
            self.queue.popleft()()

    def notify(self, previous, icon, title, body, actions, hints):
        self.counter += 1
        ident = self.counter if self.new_id else previous or self.counter
        self.shown[ident] = body
        return ident

    def close(self, ident):
        self.closed.append(ident)
        self.shown.pop(ident, None)


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.bus = DeferredBus()
        self.center = linux.DBusCenter(self.bus)

    def show(self, key, text, callback=None):
        self.center.show('Synthetic', text, key, self.fail, reply=callback)

    def test_burst_reuses_one_card_per_account_and_withdraws_both(self):
        first, last = Mock(), Mock()
        self.show('a:7', 'first', first)
        self.show('b:7', 'other')
        self.show('a:7', 'last', last)
        self.bus.drain()
        self.assertCountEqual(self.bus.shown.values(), ['other', 'last'])
        self.center.set_locked(True)
        self.bus.drain()
        self.assertFalse(self.bus.shown)

    def test_lock_before_idle_job_never_submits_plaintext(self):
        self.show('a:7', 'queued')
        self.center.set_locked(True)
        self.center.set_locked(False)
        self.bus.drain()
        self.assertEqual(self.bus.counter, 0)

    def test_reassigned_id_revokes_old_reply(self):
        self.bus.new_id = True
        old, current = Mock(), Mock()
        self.show('a:7', 'old', old)
        self.bus.drain()
        self.show('a:7', 'current', current)
        self.bus.drain()
        self.center.signal('NotificationReplied', (1, 'late'))
        self.center.signal('NotificationReplied', (2, 'current'))
        old.assert_not_called()
        current.assert_called_once_with('current')
        self.bus.drain()
        self.assertFalse(self.bus.shown)

    def test_limit_withdraws_evicted_cards(self):
        for i in range(linux.LIMIT + 3):
            self.show(str(i), 'body')
        self.bus.drain()
        self.assertEqual(len(self.bus.shown), linux.LIMIT)
        self.center.withdraw_all(wait=0)
        self.bus.drain()
        self.assertFalse(self.bus.shown)

    def test_failed_capabilities_do_not_leave_a_dispatch_thread(self):
        bus = Mock()
        bus.call_sync.side_effect = OSError('service unavailable')
        with patch.dict('sys.modules', {'gi.repository': NS(Gio=Mock(), GLib=Mock())}), \
                patch.object(threading, 'Thread') as thread, patch.object(threading.Event, 'wait', return_value=True):
            with self.assertRaises(OSError):
                linux.GioTransport(Mock(), bus)
            thread.return_value.start.assert_not_called()

    def test_notify_send_lock_never_runs_close_on_tk_thread(self):
        with patch('shutil.which', return_value='fixture'):
            center = LinuxCenter()
        center.ids.update({'a':'1', 'b':'2'})
        threads, done = [], threading.Event()
        def close(ident):
            threads.append(threading.get_ident())
            if ident == '2':
                done.set()
        center._close = close
        center.set_locked(True)
        self.assertTrue(done.wait(2))
        self.assertNotIn(threading.get_ident(), threads)
        self.assertFalse(center.ids)

    def test_notify_send_withdraws_evicted_id(self):
        from io import StringIO
        with patch('shutil.which', return_value='fixture'):
            center = LinuxCenter()
        center._close = Mock()
        center.ids.update((str(i), str(i)) for i in range(1, 65))
        proc = Mock(stdout=StringIO('65\n'), stderr=StringIO(''))
        proc.wait.return_value = 0
        with patch('subprocess.Popen', return_value=proc), patch('threading.Thread') as thread:
            center.show('fixture', 'text', '65', self.fail)
            thread.call_args.kwargs['target']()
        center._close.assert_called_once_with('1')

    def test_lock_before_first_linux_notice_never_waits_for_a_bus(self):
        from tg_ascii.notifications import NotificationCenter
        hub = NotificationCenter(Mock())
        with patch('sys.platform', 'linux'), patch.object(hub, '_create_adapter') as create:
            hub.set_locked(True)
            create.assert_not_called()
        self.assertTrue(hub.locked)

    def test_late_notify_send_process_cannot_replace_or_activate_newer_card(self):
        from io import StringIO
        with patch('shutil.which', return_value='fixture'):
            center = LinuxCenter()
        center._close = Mock()
        callbacks = [Mock(), Mock()]
        jobs = []
        for i, callback in enumerate(callbacks, 1):
            proc = Mock(stdout=StringIO(str(i)+'\ndefault\n'), stderr=StringIO(''))
            proc.wait.return_value = 0
            with patch('subprocess.Popen', return_value=proc), patch('threading.Thread') as thread:
                center.show('fixture', 'text', 'chat', self.fail, activate=callback)
                jobs.append(thread.call_args.kwargs['target'])
        jobs[1]()
        jobs[0]()
        self.assertEqual(center.ids['chat'], '2')
        center._close.assert_called_once_with('1')
        callbacks[0].assert_not_called()
        callbacks[1].assert_called_once()
