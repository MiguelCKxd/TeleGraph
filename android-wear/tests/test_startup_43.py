"""4.3, point 8: the window never blocks on the local server, so a slow start no longer closes the app."""
import asyncio
import concurrent.futures
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tg_ascii_mobile import runtime
from tg_ascii_mobile.core import Core


class FakeThread:
    def __init__(self):
        self.started = False

    def start(self):
        self.started = True

    def is_alive(self):
        return self.started


class Start(TestCase):
    def core(self, locked=False):
        core = Core.__new__(Core)
        core.thread = FakeThread()
        core.lock_record = lambda: {'hash': 'x'} if locked else None
        return core

    def test_the_window_gets_a_future_and_knows_the_lock_at_once(self):
        core = self.core(locked=True)
        pending = concurrent.futures.Future()
        with patch('asyncio.run_coroutine_threadsafe', lambda coroutine, loop: (coroutine.close(), pending)[1]):
            core.loop = None
            self.assertIs(core.start(wait=False), pending)
        self.assertTrue(core.locked)
        self.assertTrue(core.thread.started)

    def test_waiting_callers_get_the_port(self):
        core = self.core()
        ready = concurrent.futures.Future()
        ready.set_result(8765)
        with patch('asyncio.run_coroutine_threadsafe', lambda coroutine, loop: (coroutine.close(), ready)[1]):
            core.loop = None
            self.assertEqual(core.start(), 8765)
        self.assertFalse(core.locked)


class SharedWorker(TestCase):
    def tearDown(self):
        runtime._running = None

    def test_a_background_job_waits_for_the_window_s_worker(self):
        started = concurrent.futures.Future()
        made = []

        class Fake:
            START_TIMEOUT = 1

            def __init__(self, *args):
                self.thread = FakeThread()
                made.append(self)

            def start(self, wait=True):
                self.thread.start()
                self.started = started
                return started if not wait else started.result(timeout=1)

        with patch('tg_ascii_mobile.core.Core', Fake):
            window = runtime.get_core('/r', 'iOS', 'es', wait=False)
            self.assertFalse(started.done())
            started.set_result(8765)
            job = runtime.get_core('/r', 'iOS', 'es')
        self.assertIs(window, job)
        self.assertEqual(len(made), 1)

    def test_android_window_does_not_wait_for_pending_background_start(self):
        from threading import Event

        waiting = Event()
        made = []

        class Port(concurrent.futures.Future):
            def result(self, timeout=None):
                waiting.set()
                return super().result(timeout=timeout)

        started = Port()

        class Fake:
            START_TIMEOUT = 4

            def __init__(self, *args):
                self.thread = FakeThread()
                made.append(self)

            def start(self, wait=True):
                self.thread.start()
                self.started = started
                return started.result(timeout=self.START_TIMEOUT) if wait else started

        with patch('tg_ascii_mobile.core.Core', Fake), concurrent.futures.ThreadPoolExecutor(2) as pool:
            job = pool.submit(runtime.get_core, '/fixture', 'Android', 'es', lambda *args: None)
            try:
                self.assertTrue(waiting.wait(2))
                window = pool.submit(runtime.get_core, '/fixture', 'Android', 'es', wait=False)
                core = window.result(timeout=0.5)
                self.assertFalse(job.done())
                self.assertIs(core.started, started)
                self.assertTrue(core.in_background)
            finally:
                started.set_result(8765)
            self.assertIs(core, job.result(timeout=2))
            self.assertEqual(len(made), 1)

    def test_android_job_timeout_keeps_a_pending_start_but_failure_allows_retry(self):
        from unittest.mock import Mock
        made = []

        class Fake:
            START_TIMEOUT = 0

            def __init__(self, *args):
                self.thread = FakeThread()
                self.started = concurrent.futures.Future()
                self.loop = Mock()
                self.loop.is_closed.return_value = False
                made.append(self)

            def start(self, wait=True):
                self.thread.start()
                return self.started.result(timeout=0) if wait else self.started

        with patch('tg_ascii_mobile.core.Core', Fake):
            with self.assertRaises(TimeoutError):
                runtime.get_core('/fixture', 'Android', 'es')
            self.assertIs(runtime.get_core('/fixture', 'Android', 'es', wait=False), made[0])
            made[0].loop.call_soon_threadsafe.assert_not_called()
            made[0].started.set_exception(OSError('fixture'))
            with self.assertRaises(OSError):
                runtime.get_core('/fixture', 'Android', 'es')
            self.assertIsNot(runtime.get_core('/fixture', 'Android', 'es', wait=False), made[0])
            made[0].loop.call_soon_threadsafe.assert_called_once_with(made[0].loop.stop)
