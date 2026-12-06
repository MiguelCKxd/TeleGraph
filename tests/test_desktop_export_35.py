"""3.5 desktop chat export: menu entry, options, progress, cancellation and errors.

Only synthetic data: the demo backend's chats, served to the engine by
``DemoExportClient``. Most tests use a stand-in for the shared engine
``tg_ascii.chat_export`` with its published signature (keyword options,
``progress`` dicts with a ``phase``, a ``cancelled()`` predicate, a result dict
and ``ChatExportError.code``). ``RealEngineTests`` runs the real engine on the
demo chats whenever this tree includes it.
"""
import asyncio
import gc
from datetime import date
import errno
import importlib
import json
import os
from pathlib import Path
import queue
import sys
import tempfile
import tkinter as tk
from tkinter import ttk
import types
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import Mock, patch
import zipfile

from tg_ascii import desktop_export as export
from tg_ascii.backend import DemoBackend
from tg_ascii.interface_layout import caption

MIB = 1024 * 1024


def real_engine():
    try:
        return importlib.import_module(export.ENGINE)
    except ModuleNotFoundError:
        return None


def fake_engine():
    """A stand-in with the engine's signature. ``gate`` pauses it, ``error`` makes it fail."""
    module = types.ModuleType('tg_ascii.chat_export')

    class ChatExportError(Exception):
        def __init__(self, code, retry_after=None):
            super().__init__(code)
            self.code, self.retry_after = code, retry_after

    async def export_chat(client, peer, destination, *, format='html', include_media=False,
                          max_file_bytes=20 * MIB, progress=None, cancelled=None, overwrite=False):
        path = Path(destination)
        module.calls.append(dict(client=client, peer=peer, destination=path, format=format,
                                 include_media=include_media, max_file_bytes=max_file_bytes, overwrite=overwrite))
        if not overwrite and path.exists():
            raise ChatExportError('destination_exists')

        def check():
            if cancelled and cancelled():
                raise asyncio.CancelledError()

        counts = dict(format=format, scope='all', messages=0, files=0, bytes=0, skipped=0)

        async def report(phase):
            check()
            if progress:
                progress(dict(counts, phase=phase))
            await asyncio.sleep(0)
            check()

        await report('preparing')
        history = await client.backend.history(peer)
        with tempfile.TemporaryDirectory(prefix='.telegraph-export-', dir=path.parent) as work:
            for _ in history:
                counts['messages'] += 1
                await report('messages')
            while module.gate is not None and not module.gate.is_set():
                check()  # cooperative cancellation, as the engine does between requests
                await asyncio.sleep(0.01)
            if module.error is not None:
                raise module.error
            await report('finalizing')
            archive = Path(work) / 'export.zip'
            rows = [{'id': m.id, 'from': m.sender, 'text': m.text} for m in history]
            with zipfile.ZipFile(archive, 'w') as out:
                if format == 'json':
                    out.writestr('messages.json', json.dumps({'messages': rows}))
                else:
                    out.writestr('messages.html', ''.join(f'<p>{row["text"]}</p>' for row in rows))
            os.replace(archive, path)
        return dict(counts, skipped_reasons={}, path=str(path))

    module.ChatExportError, module.export_chat = ChatExportError, export_chat
    module.calls, module.gate, module.error = [], None, None
    return module


class HelperTests(TestCase):
    def test_default_name_is_portable(self):
        self.assertEqual(export.default_filename('Proyecto TG/ASCII: v3?', date(2026, 12, 4)),
                         'TeleGraph-Proyecto-TG-ASCII-v3-2026-12-04.zip')
        self.assertEqual(export.default_filename('///', date(2026, 12, 4)), 'TeleGraph-chat-2026-12-04.zip')
        self.assertLess(len(export.default_filename('x' * 300)), 80)

    def test_destination_is_a_zip_in_an_existing_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(export.normalize_destination(f'{folder}/chat'), Path(folder) / 'chat.zip')
            self.assertEqual(export.normalize_destination(f' {folder}/chat.ZIP '), Path(folder) / 'chat.ZIP')
            for wrong in ('', '   ', folder, f'{folder}/missing/chat.zip'):
                with self.assertRaises(ValueError):
                    export.normalize_destination(wrong)

    def speak(self, language):
        from tg_ascii import i18n
        i18n.set_language(language)
        self.addCleanup(i18n.set_language, 'en')

    def test_progress_and_result_texts(self):
        self.speak('en')
        text = export.progress_text({'phase': 'media', 'messages': 1200, 'files': 3, 'bytes': 2 * MIB, 'skipped': 1})
        self.assertEqual(text, 'Downloading media… · Messages: 1,200 · Files: 3 (2.0 MiB) · Left out: 1')
        self.assertEqual(export.progress_text({}), 'Preparing… · Messages: 0')
        self.assertEqual(export.result_text({'messages': 3, 'files': 0, 'bytes': 0, 'skipped': 0, 'scope': 'all'}),
                         'Export complete. Messages: 3.')
        text = export.result_text({'messages': 9, 'files': 4, 'bytes': 2048, 'skipped': 5, 'scope': 'own',
                                   'skipped_reasons': {'file_limit': 2, 'expiring': 3}})
        self.assertIn('Export complete. Messages: 9. Files: 4 (2.0 KiB).', text)
        self.assertIn('Files over the size limit, left out: 2.', text)
        self.assertIn('Protected, expiring or unavailable items left out: 3.', text)
        self.assertIn('only lets you export your own messages', text)
        self.speak('es')
        self.assertEqual(export.progress_text({'phase': 'messages', 'messages': 1200}), 'Leyendo mensajes… · Mensajes: 1.200')
        self.speak('fr')
        self.assertEqual(export.progress_text({'phase': 'messages', 'messages': 1200}), 'Lecture des messages… · Messages : 1\u202f200')
        self.speak('ja')
        self.assertEqual(export.result_text({'messages': 1200, 'files': 0}), 'エクスポートが完了しました。メッセージ：1,200。')

    def test_error_texts(self):
        error = fake_engine().ChatExportError
        self.speak('en')
        for code in ('protected', 'invalid_options', 'account_changed', 'busy', 'unavailable', 'access_denied',
                     'destination_exists', 'io_error', 'history_incomplete', 'telegram_error'):
            self.assertEqual(export.error_text(error(code)), export.ERRORS[code])
        self.assertIn('in 24 h', export.error_text(error('takeout_delay', 86400)))
        self.assertIn('another device', export.error_text(error('takeout_delay')))
        self.assertIn('wait 2 min', export.error_text(error('flood_wait', 61)))
        self.assertIn("Can't write", export.error_text(PermissionError(errno.EACCES, 'denied')))
        self.assertIn('storage', export.error_text(OSError(errno.ENOSPC, 'full')))


class DemoClientTests(IsolatedAsyncioTestCase):
    async def test_demo_client_answers_takeout_requests_with_synthetic_chats(self):
        from telethon import functions as F, types as T
        backend = DemoBackend()
        client = export.export_client(backend)
        self.assertIsInstance(client, export.DemoExportClient)
        self.assertIsNone(export.export_client(NS(demo=False)))
        me = (await client(F.users.GetUsersRequest([T.InputUserSelf()])))[0]
        self.assertTrue(me.is_self)
        peer = await client.get_input_entity(2)
        with self.assertRaises(ValueError):
            await client.get_input_entity(99)
        query = F.messages.GetHistoryRequest(peer, 0, None, 0, 1, 0, 0, 0)
        page = await client(F.InvokeWithTakeoutRequest(1, F.InvokeWithMessagesRangeRequest(T.MessageRange(1, 9), query)))
        self.assertEqual([m.id for m in page.messages], [3])  # newest first, as Telegram pages
        self.assertTrue(page.messages[0].out)
        query.offset_id, query.limit = 3, 100
        page = await client(F.InvokeWithTakeoutRequest(1, query))
        self.assertEqual([m.message for m in page.messages], ['Ya tenemos ventana propia y chats clicables.'])
        with self.assertRaises(ValueError):
            await client(F.contacts.GetContactsRequest(0))


@skipUnless(real_engine(), 'this tree does not include tg_ascii.chat_export yet')
class RealEngineTests(IsolatedAsyncioTestCase):
    async def test_real_engine_exports_the_demo_chats(self):
        module = real_engine()
        with tempfile.TemporaryDirectory() as folder:
            for kind, name in (('json', 'messages.json'), ('html', None)):
                target = Path(folder) / f'demo-{kind}.zip'
                events = []
                result = await module.export_chat(export.export_client(DemoBackend()), 2, target, format=kind,
                                                  progress=events.append)
                self.assertEqual(result['messages'], 2)
                self.assertEqual(events[0]['phase'], 'preparing')
                self.assertIn('Messages: 2.', export.result_text(result))
                with zipfile.ZipFile(target) as archive:
                    self.assertIsNone(archive.testzip())
                    if name:
                        texts = [m['text'] for m in json.loads(archive.read(name))['messages']]
                        self.assertEqual(texts, ['Ya tenemos ventana propia y chats clicables.',
                                                 'Y un borrador distinto para cada chat.'])
            self.assertEqual(sorted(p.name for p in Path(folder).iterdir()), ['demo-html.zip', 'demo-json.zip'])

    async def test_real_engine_cancels_through_the_predicate(self):
        module = real_engine()
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'cancelled.zip'
            with self.assertRaises(asyncio.CancelledError):
                await module.export_chat(export.export_client(DemoBackend()), 2, target, cancelled=lambda: True)
            self.assertEqual(list(Path(folder).iterdir()), [])


class MenuTests(TestCase):
    def app(self, kind='user', actions=('forward',)):
        return NS(chats=[NS(id=7, name='Alex')], caps=NS(kind=kind, allows=lambda action: action in actions))

    def entry(self, app, module):
        with patch.object(export, 'engine', return_value=module), \
                patch('tg_ascii.chat_capabilities.chat_capabilities', return_value=app.caps):
            return export.menu_entry(app, 7)

    def test_offered_only_with_the_engine_and_an_exportable_chat(self):
        module = fake_engine()
        self.assertIsNotNone(self.entry(self.app(), module))
        self.assertIsNone(self.entry(self.app(), None))                       # this build has no engine
        self.assertIsNone(self.entry(self.app(kind='secret'), module))        # secret chats are never exported
        self.assertIsNone(self.entry(self.app(actions=()), module))           # protected content
        with patch.object(export, 'engine', return_value=module):
            self.assertIsNone(export.menu_entry(self.app(), None))

    def test_the_engine_is_looked_up_by_name(self):
        with patch.dict(sys.modules, {export.ENGINE: fake_engine()}):
            self.assertIs(export.engine(), sys.modules[export.ENGINE])
        with patch.object(export.importlib, 'import_module', side_effect=ModuleNotFoundError(name=export.ENGINE)):
            self.assertIsNone(export.engine())
        with patch.object(export.importlib, 'import_module', side_effect=ModuleNotFoundError(name='zipfile')):
            with self.assertRaises(ModuleNotFoundError):  # a broken engine is an error, not a hidden entry
                export.engine()


class Worker:
    """Same delivery as the desktop worker: results come back through ``events``."""
    def __init__(self):
        self.loop = asyncio.get_running_loop()
        self.events = queue.SimpleQueue()

    def submit(self, coroutine, success, failure):
        task = self.loop.create_task(coroutine)

        def complete(done):
            if done.cancelled():
                return
            error = done.exception()
            self.events.put((failure, error) if error else (success, done.result()))
        task.add_done_callback(complete)
        return task

    def drain(self):
        while not self.events.empty():
            callback, value = self.events.get_nowait()
            callback(value)


class WindowTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.root.withdraw()
        self.folder = tempfile.TemporaryDirectory()
        self.engine = fake_engine()
        modules = patch.dict(sys.modules, {export.ENGINE: self.engine})
        modules.start()
        self.addCleanup(modules.stop)
        backend = DemoBackend()
        self.app = NS(root=self.root, worker=Worker(), service=NS(backend=backend), ui_account='synthetic',
                      chats=await backend.chats(), closed=False, errors=[], popups=[])
        self.app.show_error = self.app.errors.append

        def dialog(title, size):
            window = tk.Toplevel(self.root)
            window.title(title)
            frame = ttk.Frame(window)
            frame.pack(fill='both', expand=True)
            return window, frame
        self.app.dialog = dialog

    async def asyncTearDown(self):
        view = getattr(self.app, '_chat_export', None)
        if view is not None and view.running():
            view.cancel()
            await self.settle(lambda: not view.running())
        self.root.destroy()
        self.folder.cleanup()
        # Free the Tcl interpreter here: a later gc on another thread would abort the process.
        self.root = self.app = None
        gc.collect()

    async def settle(self, condition, seconds=5):
        for _ in range(int(seconds * 100)):
            self.root.update()
            self.app.worker.drain()
            if condition():
                return
            await asyncio.sleep(0.01)
        self.fail('condition not reached')

    def open(self, peer=2, name='chat.zip'):
        view = export.open_export(self.app, peer)
        view.path.set(str(Path(self.folder.name) / name))
        return view

    async def test_html_export_without_media(self):
        view = self.open()
        self.assertEqual(view.title, 'Proyecto TG-ASCII')
        self.assertEqual(str(view.limit_box.cget('state')), 'disabled')  # no media: no limit
        view.start()
        await self.settle(lambda: view.job.state == 'done')
        call = self.engine.calls[0]
        self.assertIsInstance(call.pop('client'), export.DemoExportClient)
        destination = Path(self.folder.name) / 'chat.zip'
        self.assertEqual(call, dict(peer=2, destination=destination, format='html', include_media=False,
                                    max_file_bytes=20 * MIB, overwrite=False))
        with zipfile.ZipFile(destination) as archive:
            self.assertIn('Ya tenemos ventana propia', archive.read('messages.html').decode())
        self.assertIn('2', view.outcome.cget('text'))
        self.assertEqual([p.name for p in Path(self.folder.name).iterdir()], ['chat.zip'])

    async def test_json_with_media_and_a_size_limit(self):
        view = self.open(name='chat')  # the .zip suffix is added
        view.format.set('json')
        view.media.set(True)
        view.media_changed()
        self.assertEqual(str(view.limit_box.cget('state')), 'readonly')
        self.assertIn('4000 MB', view.limit_box.cget('values'))
        view.limit.set('50 MB')
        view.start()
        await self.settle(lambda: view.job.state == 'done')
        call = self.engine.calls[0]
        self.assertEqual(call['destination'].name, 'chat.zip')
        self.assertEqual((call['format'], call['include_media'], call['max_file_bytes']), ('json', True, 50 * MIB))
        with zipfile.ZipFile(call['destination']) as archive:
            self.assertEqual(len(json.loads(archive.read('messages.json'))['messages']), 2)

    async def test_progress_is_polled_and_cancel_leaves_nothing(self):
        self.engine.gate = asyncio.Event()  # never set: the export waits until cancelled
        view = self.open()
        view.start()
        await self.settle(lambda: view.job.snapshot().get('messages') == 2)
        await self.settle(lambda: 'Messages: 2' in view.detail.cget('text'))
        self.assertEqual(str(view.bar.cget('mode')), 'indeterminate')  # Takeout gives no totals
        self.assertFalse(view.job.stopped())
        view.cancel()
        self.assertTrue(view.job.stopped())
        self.assertEqual(view.job.state, 'cancelling')
        await self.settle(lambda: view.job.state == 'cancelled')
        self.assertIn(caption('Export cancelled. Nothing was saved.', 'Exportación cancelada. No se guardó nada.'),
                      view.outcome.cget('text'))
        self.assertEqual(list(Path(self.folder.name).iterdir()), [])  # neither the ZIP nor its partial

    async def test_engine_errors_are_explained_and_options_come_back(self):
        self.engine.error = self.engine.ChatExportError('takeout_delay', 3600)
        view = self.open()
        view.start()
        await self.settle(lambda: view.job.state == 'failed')
        self.assertEqual(view.outcome.cget('text'), export.error_text(self.engine.error))
        self.assertIn('1 h', view.outcome.cget('text'))
        self.assertEqual(list(Path(self.folder.name).iterdir()), [])
        buttons = [w for w in view.frame.winfo_children()[-1].winfo_children() if isinstance(w, ttk.Button)]
        change = next(b for b in buttons if b.cget('text') == caption('Change options', 'Cambiar opciones'))
        change.invoke()
        self.assertTrue(view.start_button.winfo_exists())  # back to the options, path kept
        self.assertTrue(view.path.get().endswith('chat.zip'))

    async def test_invalid_destination_is_reported_before_starting(self):
        view = self.open()
        view.path.set(str(Path(self.folder.name) / 'missing' / 'chat.zip'))
        view.start()
        self.assertIsNone(view.job)
        self.assertEqual(self.engine.calls, [])
        self.assertTrue(view.message.get())

    async def test_an_existing_file_is_replaced_only_when_confirmed(self):
        existing = Path(self.folder.name) / 'chat.zip'
        existing.write_bytes(b'older')
        dialogs = Mock()
        dialogs.askyesno.return_value = False
        view = self.open()
        with patch('tg_ascii.app_dialogs.messagebox', dialogs):
            view.start()
        self.assertIsNone(view.job)  # declined: nothing starts, the file stays
        self.assertEqual(existing.read_bytes(), b'older')
        dialogs.askyesno.return_value = True
        with patch('tg_ascii.app_dialogs.messagebox', dialogs):
            view.start()
        await self.settle(lambda: view.job.state == 'done')
        self.assertTrue(self.engine.calls[-1]['overwrite'])
        self.assertTrue(zipfile.is_zipfile(existing))

    async def test_the_save_dialog_confirmation_counts(self):
        existing = Path(self.folder.name) / 'picked.zip'
        existing.write_bytes(b'older')
        view = self.open()
        dialogs, files = Mock(), Mock()
        files.asksaveasfilename.return_value = str(existing)
        with patch('tg_ascii.app_dialogs.filedialog', files), patch('tg_ascii.app_dialogs.messagebox', dialogs):
            view.choose()
            view.start()
        dialogs.askyesno.assert_not_called()
        await self.settle(lambda: view.job.state == 'done')
        self.assertTrue(self.engine.calls[-1]['overwrite'])

    async def test_without_a_client_nothing_starts(self):
        self.app.service.backend = NS(demo=False, client=None)
        view = export.ExportWindow(self.app, 2)
        view.show()
        view.path.set(str(Path(self.folder.name) / 'chat.zip'))
        with patch.object(export, 'exportable', return_value=True):
            view.start()
        self.assertIsNone(view.job)
        self.assertTrue(view.message.get())
        view.close()

    async def test_account_switch_cancels_a_running_export(self):
        self.engine.gate = asyncio.Event()
        view = self.open()
        view.start()
        await self.settle(lambda: view.job.snapshot().get('messages') == 2)
        self.app.ui_account = 'other'
        await self.settle(lambda: view.job.state == 'cancelled')
        self.assertEqual(list(Path(self.folder.name).iterdir()), [])

    async def test_closing_while_running_asks_first(self):
        self.engine.gate = asyncio.Event()
        view = self.open()
        view.start()
        await self.settle(lambda: view.job.snapshot().get('messages') == 2)
        dialogs = Mock()
        dialogs.askyesno.return_value = False
        with patch('tg_ascii.app_dialogs.messagebox', dialogs):
            view.close()
            self.assertTrue(view.exists() and view.running())
            dialogs.askyesno.return_value = True
            view.close()
        self.assertFalse(view.exists())
        await self.settle(lambda: view.job.state == 'cancelled')
        self.assertEqual(list(Path(self.folder.name).iterdir()), [])

    async def test_one_export_window_per_app(self):
        self.engine.gate = asyncio.Event()
        first = self.open()
        first.start()
        self.assertIs(export.open_export(self.app, 3), first)  # running: the same window comes forward
        first.cancel()
        await self.settle(lambda: first.job.state == 'cancelled')
        second = export.open_export(self.app, 3)
        self.assertIsNot(second, first)
        self.assertFalse(first.exists())
        self.assertEqual(second.title, 'Design ideas')
