"""Full Tk/asyncio desktop with two DemoBackends, no real service or network."""
import asyncio
import gc
import os
from tempfile import TemporaryDirectory
import threading
import time
import tkinter as tk
from unittest import TestCase
from unittest.mock import patch

from tg_ascii.accounts import Accounts
from tg_ascii.desktop import Desktop


class RestoreTests(TestCase):
    def test_return_to_account_shows_its_cached_rows_and_draft_while_network_waits(self):
        gc.collect()
        with TemporaryDirectory() as folder, patch.dict(os.environ, {'TG_ASCII_DATA_DIR': folder}):
            root = tk.Tk()
            root.attributes('-alpha', 0)
            a, b = 'account', 'b'*32
            accounts = Accounts(demo=True, root=folder)
            accounts.entries[b] = {'label': 'Synthetic B'}
            errors = []
            with patch.object(
                    Desktop, '_install_macos_dock_handler', lambda self: None):
                app = Desktop(root, demo=True, service=accounts)
            app.show_error = errors.append
            root.report_callback_exception = lambda _, exc, tb: errors.append(exc)
            released, waiting = threading.Event(), threading.Event()

            def pump(until, timeout=5):
                deadline = time.monotonic() + timeout
                while True:
                    root.update()
                    self.assertFalse(errors, errors)
                    if until():
                        return
                    self.assertLess(time.monotonic(), deadline)
                    time.sleep(.01)
            try:
                if app.stage == 'choose_account':
                    app.start_chosen_account(a)
                pump(lambda: bool(app.chats) and not app.busy and not app._refresh_pending)
                backend = accounts.backend
                app.open_resolved(app.chats[0])
                pump(lambda: app.active is not None and not app._history_loading)
                peer = app.active
                app.editor.insert('end', 'Draft A')
                app.switch_account(b)
                pump(lambda: app.ui_account == b and not app._refresh_pending)
                self.assertEqual(app.editor.get('1.0', 'end-1c'), '')
                original = backend.chats
                async def slow():
                    waiting.set()
                    while not released.is_set():
                        await asyncio.sleep(.01)
                    return await original()
                backend.chats = slow
                app.switch_account(a)
                pump(lambda: app.ui_account == a and waiting.is_set())
                start = time.monotonic()
                pump(lambda: time.monotonic()-start >= .35)
                self.assertEqual(app.active, peer)
                self.assertEqual(app.editor.get('1.0', 'end-1c'), 'Draft A')
                self.assertTrue(app.chat_list.exists(str(peer)))
                self.assertTrue(app._refresh_pending)
                released.set()
                pump(lambda: not app._refresh_pending)
            finally:
                released.set()
                app.busy = False
                app.close()
                root.mainloop()
                app.worker.thread.join(timeout=3)
                self.assertFalse(app.worker.thread.is_alive())


class LinkedCancellationTests(TestCase):
    def test_cancelled_photo_requests_cannot_occupy_slots_of_new_account(self):
        from concurrent.futures import Future
        from types import SimpleNamespace as NS
        from unittest.mock import Mock
        from tg_ascii.interface_windows import WindowWorker
        app = object.__new__(Desktop)
        app._view_generation = 1
        app.closed = app.closing = False
        app.preferences = NS(values={'animated_emoji': False})
        app.animation_player = Mock()
        callbacks = []
        def submit(operation, done, failed):
            operation.close()
            callbacks.append(done)
            return Future()
        app.worker = WindowWorker(app, NS(loop=object(), events=Mock(), submit=submit))
        old, fresh = Mock(), Mock()
        with patch('tg_ascii.decode_pool.parallelism', return_value=2):
            app.request_photo('old1.png', (20, 20), old)
            app.request_photo('old2.png', (20, 20), old)
            app._view_generation += 1
            app.worker.cancel_pending()
            app.request_photo('new.png', (20, 20), fresh)
            self.assertEqual(len(callbacks), 3)
            for callback in callbacks:
                callback(('frames', 'durations'))
            old.assert_not_called()
            fresh.assert_called_once()
            self.assertFalse(app._photo_active)
            self.assertFalse(app._photo_requests)


def tearDownModule():
    # Destroy interpreter cycles on the Tk thread before later I/O tests
    # create workers that can trigger the cyclic collector.
    import gc
    gc.collect()
