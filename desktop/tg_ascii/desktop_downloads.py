"""Owned, bounded desktop downloads; progress never queues one Tk event per chunk.

3.5: explicit downloads and previews are told apart, a finished file can be
shown in its folder, and the main window shows the newest active transfer in
its status bar; a click opens the whole queue.
"""
import asyncio
from dataclasses import dataclass, field
import errno
import inspect
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import ttk

from .i18n import tr
from .interface_layout import caption

# 'pausing' keeps its slot until the old attempt has stopped writing: a resume
# before then would let two attempts share one partial file.
ACTIVE = {'running', 'cancelling', 'pausing'}
PENDING = ACTIVE | {'queued'}
PAUSABLE = {'queued', 'running'}
RESUMABLE = {'paused'}
MAX_ACTIVE = 2
MAX_JOBS = 32
# The state names the mobile download manager publishes for the same steps.
PUBLIC_STATES = {'running': 'downloading', 'pausing': 'paused', 'done': 'ready'}
INDICATOR_NAME = 36


def size_text(value):
    size = float(value)
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB'):
        if size < 1024 or unit == 'TiB':
            return f'{size:.1f} {unit}' if unit != 'B' else f'{int(size)} B'
        size /= 1024


def download_error(error):
    if isinstance(error, OSError) and error.errno in (errno.ENOSPC, errno.EDQUOT):
        return caption('Not enough storage. Free space and retry.', 'No queda espacio. Libera espacio y vuelve a intentarlo.')
    if isinstance(error, PermissionError) and error.errno is None:
        return tr('Protected content')
    from .auth import error_message
    return error_message(error)


@dataclass
class Download:
    key: tuple
    name: str
    operation: object
    valid: object
    done: object = None
    state: str = 'queued'
    current: int = 0
    total: int = 0
    path: object = None
    error: object = None
    task: object = None
    cancelled: bool = False
    paused: bool = False
    partial_path: object = None
    generation: int = 0
    kind: str = 'download'  # 'download': chosen by the user; 'preview': private cache
    lock: object = field(default_factory=threading.Lock)

    def snapshot(self):
        """A plain record in the shared (mobile) vocabulary: never Tk objects."""
        with self.lock:
            current, total = self.current, self.total
        state = PUBLIC_STATES.get(self.state, self.state)
        percent = (100 if self.state == 'done' else min(99, current * 100 // total)) if total else None
        return {'name': self.name, 'state': state, 'kind': self.kind, 'bytes': current,
                'total': total or None, 'percent': percent}

    def report(self, current, total):
        # Called on the worker: update just two numbers, never Tk or its queue.
        with self.lock:
            if self.cancelled or self.paused or not self.valid():
                raise asyncio.CancelledError
            self.current, self.total = max(0, int(current)), max(0, int(total or 0))


class DownloadQueue:
    """The UI owns the queue; the worker owns each active coroutine until cleanup."""
    def __init__(self, worker, changed=lambda: None, history=None):
        self.worker, self.changed, self.history = worker, changed, history
        self.jobs = []
        self.closed = False

    def add(self, key, name, operation, valid, done=None, kind='download', partial_path=None):
        if self.closed or not valid():
            return None
        previous = next((job for job in self.jobs if job.key == key and job.state in PENDING), None)
        if previous:
            return previous
        # Bound both retained history and queued work. Never evict active work.
        while len(self.jobs) >= MAX_JOBS:
            old = next((job for job in self.jobs if job.state not in PENDING), None)
            if old is None:
                raise ValueError(caption('The download queue is full. Cancel a download first.',
                                         'La cola está llena. Cancela una descarga primero.'))
            self.jobs.remove(old)
        job = Download(key, Path(name).name, operation, valid, done, kind=kind, partial_path=partial_path)
        self.jobs.append(job)
        self.advance()
        return job

    def advance(self):
        if self.closed:
            return
        for job in self.jobs:
            if job.state in PENDING and not job.valid():
                self.cancel(job)
        available = MAX_ACTIVE - sum(job.state in ACTIVE for job in self.jobs)
        for job in self.jobs:
            if available <= 0:
                break
            if job.state != 'queued':
                continue
            available -= 1
            job.state = 'running'
            self.worker.submit(self.run(job), lambda _: None, lambda _: None)
        self.changed()

    async def run(self, job):
        state, result = 'cancelled', None
        try:
            with job.lock:
                job.task = asyncio.current_task()
                cancelled = job.cancelled or job.paused
            if cancelled or not job.valid():
                return
            result = await job.operation(job.report, job.generation > 0)
            if not job.valid():
                return
            if not result or not Path(result).is_file():
                raise OSError(tr('No hay vista previa disponible. Puedes guardar el archivo.'))
            state = 'done'
        except asyncio.CancelledError:
            pass
        except Exception as error:
            state, result = 'failed', error
        finally:
            with job.lock:
                job.task = None
                if job.paused and state != 'done':
                    state, result = 'paused', None
                elif job.cancelled:
                    state, result = 'cancelled', None
            # One completion event per attempt, including cancellation. A slot
            # stays occupied until the backend has actually removed its partial.
            self.worker.events.put((lambda _: self.finish(job, state, result), None))

    def finish(self, job, state, result):
        if self.closed or job not in self.jobs:
            return
        if not job.valid():
            state, result = 'cancelled', None
        job.state = state
        if state == 'done':
            job.paused = False  # Finished before the pause reached it.
        job.path = Path(result) if state == 'done' else None
        job.error = result if state == 'failed' else None
        if self.history is not None and job.kind == 'download' and state in ('done', 'failed', 'cancelled'):
            size = job.total or job.current
            if state == 'done':
                try:
                    size = job.path.stat().st_size
                except OSError:
                    pass
            self.history.record(job.key[0], job.name, job.path if state == 'done' else '', state, size)
        if state in ('done', 'cancelled', 'failed') and job.partial_path is not None:
            try:
                Path(job.partial_path).unlink(missing_ok=True)
            except OSError:
                pass
        if state == 'done' and job.done:
            try:
                job.done(job.path)
            except Exception as error:
                job.error = error  # Download succeeded; opening can be retried.
        self.advance()

    def cancel(self, job):
        if job.state not in (PENDING | RESUMABLE) or job.cancelled:
            return
        with job.lock:
            was_paused = job.state == 'paused'
            job.cancelled = True
            job.paused = False
            task = job.task
        if was_paused and job.partial_path is not None:
            try:
                Path(job.partial_path).unlink(missing_ok=True)
            except OSError:
                pass
        job.state = 'cancelling' if job.state in ACTIVE else 'cancelled'
        if task is not None:
            try:
                self.worker.loop.call_soon_threadsafe(task.cancel)
            except RuntimeError:
                pass  # Worker shutdown already owns cancellation.
        self.changed()

    def pause(self, job):
        if job.state not in PAUSABLE or job.paused or job.cancelled:
            return
        with job.lock:
            job.paused = True
            task = job.task
        # A queued job has nothing running. A running one becomes 'paused' only
        # in finish(), once its coroutine has stopped and freed the slot.
        job.state = 'pausing' if job.state == 'running' else 'paused'
        if task is not None:
            try:
                self.worker.loop.call_soon_threadsafe(task.cancel)
            except RuntimeError:
                pass
        self.changed()

    def resume(self, job):
        if self.closed or job.state != 'paused' or not job.valid():
            return
        job.generation += 1
        job.paused = False
        job.cancelled = False
        job.error = None
        job.state = 'queued'
        self.advance()

    def remove(self, job):
        if job in self.jobs and job.state not in ACTIVE:
            if job.state == 'paused' and job.partial_path is not None:
                try:
                    Path(job.partial_path).unlink(missing_ok=True)
                except OSError:
                    pass
            self.jobs.remove(job)
            self.changed()

    def delete_file(self, job):
        if job.state in PENDING:
            self.cancel(job)
        if job.state in ACTIVE:
            return
        if job.path is not None:
            try:
                Path(job.path).unlink(missing_ok=True)
            except OSError:
                pass
            job.path = None
        if job.partial_path is not None:
            try:
                Path(job.partial_path).unlink(missing_ok=True)
            except OSError:
                pass
        if job in self.jobs:
            self.jobs.remove(job)
        self.changed()

    def retry(self, job):
        if self.closed or job.state not in ('failed', 'cancelled') or not job.valid():
            return
        job.generation += 1
        job.current = job.total = 0
        job.error = job.path = None
        job.cancelled = False
        job.state = 'queued'
        self.advance()

    def close(self):
        if self.closed:
            return
        self.closed = True
        for job in self.jobs:
            self.cancel(job)
        self.jobs.clear()


def reveal_in_folder(path):
    """Show a saved file selected in the system file manager."""
    path = Path(path)
    if sys.platform == 'darwin':
        command = ['/usr/bin/open', '-R', str(path)]
    elif sys.platform == 'win32':
        command = ['explorer', '/select,', str(path)]
    else:
        command = ['xdg-open', str(path.parent)]
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True)


def indicator_text(jobs):
    """'⬇ newest active · 42%  (+1)', or '' with nothing in progress."""
    active = [job for job in jobs if job.state in PENDING]
    if not active:
        return ''
    newest = active[-1].snapshot()
    name = newest['name'] if len(newest['name']) <= INDICATOR_NAME else newest['name'][:INDICATOR_NAME - 1] + '…'
    detail = f" · {newest['percent']}%" if newest['percent'] is not None else ''
    if active[-1].state == 'queued':
        detail = ' · ' + caption('Queued', 'En cola')
    more = f'  (+{len(active) - 1})' if len(active) > 1 else ''
    return f'⬇ {name}{detail}{more}'


class DownloadCenter:
    def __init__(self, app):
        self.app, self.window, self.timer = app, None, None
        from .download_history import DownloadHistory
        preferences = getattr(app, 'preferences', None)
        path = getattr(preferences, 'path', None)
        from .history_retention import retention_seconds
        self.history = DownloadHistory(None if getattr(app, 'demo', False) or path is None
                                       else Path(path).parent / 'download-history.json',
                                       retention=lambda: retention_seconds(getattr(preferences, 'values', {})))
        self.queue = DownloadQueue(app.worker, self.schedule, self.history)
        self.indicator = None
        self._root_binding = app.root.bind('<Destroy>', lambda event: self._root_destroyed() if event.widget is app.root else None, add='+')

    def _root_destroyed(self):
        self._root_binding = None  # Never remove the handler that is running.
        self.close()

    def has_indicator(self):
        """Views with a status bar (the main window) show progress there."""
        label = getattr(self.app, 'status_label', None)
        try:
            return label is not None and bool(label.winfo_exists())
        except tk.TclError:
            return False

    def update_indicator(self):
        if not self.has_indicator():
            return
        text = indicator_text([job for job in self.queue.jobs if job.valid()]) if not self.queue.closed else ''
        button = self.indicator
        try:
            if button is None or not button.winfo_exists():
                if not text:
                    return
                button = self.indicator = ttk.Button(self.app.root, command=self.show)
            if text:
                if button.cget('text') != text:
                    button.configure(text=text)
                if not button.winfo_manager():
                    button.pack(anchor='e', padx=8, before=self.app.status_label)
            elif button.winfo_manager():
                button.pack_forget()
        except tk.TclError:
            pass

    def schedule(self):
        if self.timer is None and not self.queue.closed:
            self.timer = self.app.root.after(150, self.refresh)

    def refresh(self):
        if self.timer is not None:
            self.app.root.after_cancel(self.timer)
        self.timer = None
        for job in self.queue.jobs:
            if job.state in PENDING and not job.valid():
                self.queue.cancel(job)
        self.update_indicator()
        if self.window is not None and self.window.winfo_exists():
            selected = self.tree.selection()
            keys = {str(id(job)) for job in self.queue.jobs}
            for key in self.tree.get_children():
                if key not in keys:
                    self.tree.delete(key)
            for job in self.queue.jobs:
                with job.lock:
                    current, total = job.current, job.total
                progress = size_text(current) + (f' / {size_text(total)} · {min(100 if job.state == "done" else 99, current * 100 // total)}%' if total else '')
                status = {'queued': caption('Queued', 'En cola'), 'running': tr('Downloading...'),
                          'pausing': caption('Pausing…', 'Pausando…'), 'paused': caption('Paused', 'Pausada'),
                          'cancelling': caption('Cancelling…', 'Cancelando…'),
                          'cancelled': caption('Cancelled', 'Cancelada'), 'done': tr('Archivo guardado.'),
                          'failed': caption('Failed', 'Error')}[job.state]
                name = job.name + (' · ' + caption('preview', 'vista previa') if job.kind == 'preview' else '')
                values = (name, status, progress)
                key = str(id(job))
                if self.tree.exists(key):
                    if tuple(self.tree.item(key, 'values')) != values:
                        self.tree.item(key, values=values)
                else:
                    self.tree.insert('', 'end', iid=key, values=values)
            if not set(selected).intersection(keys) and keys:
                key = str(id(self.queue.jobs[-1]))
                self.tree.selection_set(key)
                # ttk arrow navigation starts at the focused item. Selection
                # alone leaves keyboard users unable to move between rows.
                self.tree.focus(key)
            self.selection_changed()
        if any(job.state in PENDING for job in self.queue.jobs):
            self.schedule()

    def show(self):
        from .app_lock import is_locked
        if is_locked(getattr(self.app, 'app', self.app)):
            return
        if self.window is not None and self.window.winfo_exists():
            self.window.deiconify(); self.window.lift()
            return
        self.window, frame = self.app.dialog('Downloads', '760x400')
        self.tree = ttk.Treeview(frame, columns=('name', 'status', 'progress'), show='headings', selectmode='browse',height=7)
        for key, title, width in (('name', tr('Archivo adjunto'), 250), ('status', tr('Status'), 140), ('progress', caption('Progress', 'Progreso'), 230)):
            self.tree.heading(key, text=title); self.tree.column(key, width=width, minwidth=80)
        self.tree.pack(fill='both', expand=True)
        self.tree.bind('<<TreeviewSelect>>', lambda _: self.selection_changed())
        self.details = ttk.Label(frame, wraplength=680)
        self.details.pack(fill='x', pady=6)
        actions = ttk.Frame(frame); actions.pack(fill='x')
        self.pause_button = ttk.Button(actions, text=caption('Pause', 'Pausar'), command=lambda: self.action(self.queue.pause))
        self.pause_button.pack(side='left')
        self.resume_button = ttk.Button(actions, text=caption('Resume', 'Reanudar'), command=lambda: self.action(self.queue.resume))
        self.resume_button.pack(side='left', padx=4)
        self.cancel_button = ttk.Button(actions, text=tr('Cancel'), command=lambda: self.action(self.queue.cancel))
        self.cancel_button.pack(side='left')
        self.retry_button = ttk.Button(actions, text=tr('Retry'), command=lambda: self.action(self.queue.retry))
        self.retry_button.pack(side='left', padx=4)
        self.open_button = ttk.Button(actions, text=tr('Open'), command=lambda: self.action(self.open))
        self.open_button.pack(side='left')
        self.save_as_button = ttk.Button(actions, text=caption('Save as…', 'Guardar como…'), command=lambda: self.action(self.save_as))
        self.save_as_button.pack(side='left', padx=4)
        self.folder_button = ttk.Button(actions, text=caption('Show in folder', 'Mostrar en la carpeta'),
                                        command=lambda: self.action(self.reveal))
        self.folder_button.pack(side='left', padx=4)
        self.remove_button = ttk.Button(actions, text=caption('Remove', 'Quitar'), command=lambda: self.action(self.queue.remove))
        self.remove_button.pack(side='left', padx=4)
        self.delete_button = ttk.Button(actions, text=caption('Delete file', 'Eliminar archivo'), command=lambda: self.action(self.confirm_delete))
        self.delete_button.pack(side='left')
        self.refresh()

    def selected(self):
        keys = self.tree.selection()
        return next((job for job in self.queue.jobs if str(id(job)) in keys), None)

    def selection_changed(self):
        job = self.selected()
        valid = job is not None and job.valid()
        self.pause_button.configure(state='normal' if job and job.state in PAUSABLE else 'disabled')
        self.resume_button.configure(state='normal' if valid and job.state == 'paused' else 'disabled')
        self.cancel_button.configure(state='normal' if job and job.state in (PENDING | RESUMABLE) else 'disabled')
        self.retry_button.configure(state='normal' if valid and job.state in ('failed', 'cancelled') else 'disabled')
        self.open_button.configure(state='normal' if valid and job.state == 'done' else 'disabled')
        self.save_as_button.configure(state='normal' if valid and job.state == 'done' and job.path is not None else 'disabled')
        # A preview lives in the app's private cache: no folder to show.
        shown = valid and job.state == 'done' and job.kind == 'download' and job.path is not None
        self.folder_button.configure(state='normal' if shown else 'disabled')
        self.remove_button.configure(state='normal' if job and job.state not in ACTIVE else 'disabled')
        self.delete_button.configure(state='normal' if job and job.state in ('done', 'paused') else 'disabled')
        text = (download_error(job.error) if job and job.error else
                str(job.path) if valid and job.path and job.kind == 'download' else
                caption('Preview: not saved to your folders.', 'Vista previa: no se guarda en tus carpetas.')
                if valid and job.kind == 'preview' and job.state == 'done' else '')
        self.details.configure(text=text)

    def action(self, callback):
        job = self.selected()
        if job:
            callback(job)
        self.schedule()

    def open(self, job):
        if job.valid() and job.path is not None:
            from .native_open import open_with_system
            open_with_system(job.path, job.name,
                             on_error=lambda error: self.app.worker.events.put((self.app.show_error, error)))

    def confirm_delete(self, job):
        # The saved file is the user's: never delete it without asking.
        from .app_dialogs import messagebox
        if job.state == 'done' and job.path is not None and job.kind == 'download':
            question = caption('Delete “{name}” from your computer? This cannot be undone.',
                               '¿Eliminar «{name}» de tu ordenador? No se puede deshacer.').format(name=job.name)
            if not messagebox.askyesno(caption('Delete file', 'Eliminar archivo'), question, parent=self.window):
                return
        self.queue.delete_file(job)

    def save_as(self, job):
        if not (job.valid() and job.path is not None):
            return
        if not Path(job.path).is_file():
            self.app.show_error(FileNotFoundError(caption('The file is no longer there.', 'El archivo ya no está ahí.')))
            return
        from .app_dialogs import filedialog
        dest = filedialog.asksaveasfilename(parent=self.window, initialfile=job.name)
        if not dest:
            return
        try:
            shutil.copyfile(job.path, dest)
        except OSError as error:
            self.app.show_error(error)

    def reveal(self, job):
        if job.valid() and job.kind == 'download' and job.path is not None:
            if not Path(job.path).is_file():
                self.app.show_error(FileNotFoundError(caption('The file is no longer there.', 'El archivo ya no está ahí.')))
                return
            try:
                reveal_in_folder(job.path)
            except OSError as error:
                self.app.show_error(error)

    def close(self):
        self.queue.close()
        binding, self._root_binding = getattr(self, '_root_binding', None), None
        if binding:
            # Each account switch makes a new centre: do not pile up handlers.
            from .ui_work import unbind_one
            try:unbind_one(self.app.root, '<Destroy>', binding)
            except tk.TclError:pass
        if self.timer is not None:
            try:
                self.app.root.after_cancel(self.timer)
            except tk.TclError:
                pass
            self.timer = None
        self.update_indicator()
        indicator, self.indicator = self.indicator, None
        if indicator is not None:
            try:
                indicator.destroy()
            except tk.TclError:
                pass


def center(app):
    current = getattr(app, '_download_center', None)
    if current is None or current.queue.closed:
        current = app._download_center = DownloadCenter(app)
    return current


def stop(app, *, recursive=False):
    manager = getattr(app, '_download_center', None)
    if manager is not None:
        manager.close()
        if manager.window is not None and manager.window.winfo_exists():
            manager.window.destroy()
    if recursive:
        for view in (*getattr(app, '_app_windows', ()), *getattr(app, '_chat_windows', ())):
            stop(view)


def stop_account(app, account):
    for view in (app, *getattr(app, '_app_windows', ()), *getattr(app, '_chat_windows', ())):
        if getattr(view, 'ui_account', None) == account:
            stop(view)


def enqueue(app, message, peer, destination, *, media=None, filename='', done=None, kind='download'):
    """Capture scope once; retry refreshes file references and protected policy."""
    from .app_lock import is_locked
    from .desktop_media_lifetime import export_blocked, source_message
    account, backend = app.ui_account, app.service.backend
    owner = getattr(app, 'app', app)
    def valid():
        return (not getattr(app, 'closed', False) and not getattr(app, 'closing', False)
                and not getattr(owner, 'closing', False) and not is_locked(owner)
                and account not in getattr(owner, '_logging_out_accounts', ())
                and app.ui_account == account and app.service.backend is backend
                and (not hasattr(app, 'valid') or app.valid()))
    async def transfer(progress, retry, temporary, partial_path=None):
        current = media if media is not None else message
        ident = getattr(message, 'id', None)
        async def fresh():
            return await asyncio.wait_for(source_message(backend, peer, ident), 30) if ident is not None else current
        if retry:
            current = await fresh()
        from telethon.errors import FileReferenceExpiredError, FileReferenceInvalidError, FileReferenceEmptyError
        for attempt in range(2):
            if not valid():
                raise asyncio.CancelledError
            if export_blocked(message, app, peer) or export_blocked(current, app, peer):
                raise PermissionError(tr('Protected content'))
            try:
                from .media_cache import media_identity
                identity = media_identity(getattr(current, 'media', None) or current)
                kwargs = {'progress': progress}
                if partial_path is not None:
                    try:
                        if 'partial_path' in inspect.signature(backend.download_media).parameters:
                            kwargs['partial_path'] = partial_path
                    except (TypeError, ValueError):
                        pass
                result = await backend.download_media(getattr(current, 'media', None) or current, temporary, **kwargs)
                # An export is published only after its source is still allowed.
                # This is one read per completed explicit export, never per chunk.
                if ident is not None:
                    current = await fresh()
                if not valid():
                    raise asyncio.CancelledError
                if current is None or export_blocked(current, app, peer):
                    raise PermissionError(tr('Protected content'))
                if identity is not None and media_identity(getattr(current, 'media', None) or current) != identity:
                    raise ValueError(caption('The attachment changed. Retry to download the current file.',
                                             'El adjunto ha cambiado. Reintenta para descargar el archivo actual.'))
                return result
            except (FileReferenceExpiredError, FileReferenceInvalidError, FileReferenceEmptyError):
                if attempt or ident is None:
                    raise
                current = await fresh()
                progress(0, 0)
    partial = Path(destination).with_name(f'.{Path(destination).name}.tg-part')
    async def operation(progress, retry):
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor, temporary = tempfile.mkstemp(prefix='.tg-export-', suffix=target.suffix or '.media', dir=target.parent)
        os.close(descriptor)
        try:
            result = await transfer(progress, retry, Path(temporary), partial_path=partial)
            if not result or not Path(result).is_file():
                raise OSError(tr('No hay vista previa disponible. Puedes guardar el archivo.'))
            os.replace(result, target)
            partial.unlink(missing_ok=True)
            return target
        finally:
            Path(temporary).unlink(missing_ok=True)
    if not valid():
        return None
    manager = center(app)
    key = (account, id(backend), str(Path(destination).absolute()))
    try:
        job = manager.queue.add(key, filename or getattr(message, 'filename', '') or Path(destination).name,
                                operation, valid, done, kind=kind, partial_path=partial)
    except ValueError as error:
        app.show_error(error)
        return None
    # 3.5: the status bar follows the transfer; windows without one show the queue.
    if not manager.has_indicator() and kind == 'download':
        manager.show()
    manager.update_indicator()
    return job
