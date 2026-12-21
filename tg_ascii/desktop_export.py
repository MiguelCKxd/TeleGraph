"""3.5: export a whole chat, as Telegram Desktop does.

The chat menu (list and in-chat ⋯) opens one window per app. The user picks
HTML or JSON, whether to include media and a per-file size limit, and the ZIP
to write. The shared engine ``tg_ascii.chat_export`` reads
the history through Telegram's Takeout API and writes the archive on the
worker:

    export_chat(client, peer, destination, *, format, include_media,
                max_file_bytes, progress, cancelled, overwrite) -> dict

This window only shows its progress, cancels it and explains its errors
(``ChatExportError.code`` and ``retry_after``).

Threading follows the download queue: the engine's ``progress`` callback runs
on the worker and only replaces one dict under a lock. The window polls that
dict on a Tk timer, so a long history never queues one Tk event per message.
Cancelling sets the engine's ``cancelled()`` predicate and also cancels the
worker task, so a slow request stops at once.

Secret chats and chats whose content is protected are not offered. The engine
also refuses them, with ``code == 'protected'``.

The demo has no Telegram client. ``DemoExportClient`` answers the engine's
Takeout requests from the demo's synthetic chats, so the demo, the packaged
self-test and QA run the real engine without any account.
"""
import asyncio
from dataclasses import dataclass, field
from datetime import date, datetime, time
import errno
import importlib
from pathlib import Path
import re
import threading
from types import SimpleNamespace
import tkinter as tk
from tkinter import ttk

from .i18n import tr

ENGINE = 'tg_ascii.chat_export'
FORMATS = ('html', 'json', 'both')
MEDIA_LIMITS_MB = (1, 5, 10, 20, 50, 100, 500, 1000, 2000, 4000)
DEFAULT_LIMIT_MB = 20  # The engine's own default.
MIB = 1024 * 1024
# Digit grouping: a comma in these languages, a narrow space in SPACE_GROUPS, a dot elsewhere.
COMMA_GROUPS = {'en', 'ja', 'ko', 'zh-Hans', 'th', 'he', 'hi', 'bn', 'ur', 'fil', 'ar'}
SPACE_GROUPS = {'fr', 'ru', 'uk', 'be', 'pl', 'fi', 'nb', 'sv'}
POLL_MS = 150
ACTIVE = ('running', 'cancelling')


def engine():
    """The shared export engine, or None while this build does not include it."""
    try:
        return importlib.import_module(ENGINE)
    except ModuleNotFoundError as error:
        if error.name == ENGINE:
            return None
        raise


def exportable(app, peer):
    from .chat_capabilities import chat_capabilities
    caps = chat_capabilities(app, peer)
    from .desktop_media_lifetime import restricted
    return caps.kind != 'secret' and caps.allows('forward') and not restricted(None, app, peer)


def menu_entry(app, peer):
    """('Export chat history', callback) for the chat menus, or None."""
    if peer is None or engine() is None or not exportable(app, peer):
        return None
    return (tr('Export chat history'), lambda: open_export(app, peer))


def chat_title(app, peer):
    chat = next((item for item in getattr(app, 'chats', ()) if item.id == peer), None)
    return getattr(chat, 'name', '') or str(peer)


def default_filename(title, today=None):
    """A portable file name: 'TeleGraph-Alex-2026-12-04.zip'."""
    safe = re.sub(r'[^\w.-]+', '-', title, flags=re.UNICODE).strip('-.')[:48] or 'chat'
    return f'TeleGraph-{safe}-{(today or date.today()).isoformat()}.zip'


def default_folder():
    home = Path.home()
    downloads = home / 'Downloads'
    return downloads if downloads.is_dir() else home


def normalize_destination(text):
    """The ZIP path to write, or a ValueError with the reason to show."""
    text = (text or '').strip()
    if not text:
        raise ValueError(tr('Choose where to save the archive.'))
    path = Path(text).expanduser()
    if path.is_dir():
        raise ValueError(tr('That is a folder. Choose a file name.'))
    if path.suffix.lower() != '.zip':
        path = path.with_name(path.name + '.zip')
        if path.is_dir():
            raise ValueError(tr('That is a folder. Choose a file name.'))
    if not path.parent.is_dir():
        raise ValueError(tr("That folder doesn't exist."))
    return path


def size_text(value):
    from .desktop_downloads import size_text as text
    return text(value)


PROTECTED = "This chat's content is protected and can't be exported."

PHASES = {
    'preparing': 'Preparing…',
    'messages': 'Reading messages…',
    'media': 'Downloading media…',
    'finalizing': 'Writing the archive…',
}


def count(value):
    return int(value or 0)


def number(value):
    """1,200 in English, 1.200 or 1 200 elsewhere, as each language writes it."""
    from .i18n import get_language
    text = f'{count(value):,}'
    language = get_language()
    if language in COMMA_GROUPS:
        return text
    return text.replace(',', '\u202f' if language in SPACE_GROUPS else '.')


def progress_text(progress):
    """'Reading messages… · Messages: 1,200 · Files: 3 (2.0 MiB) · Left out: 1'."""
    parts = [tr(PHASES.get(progress.get('phase'), PHASES['preparing'])),
             tr('Messages: {count}').format(count=number(progress.get('messages')))]
    files = count(progress.get('files'))
    if files:
        parts.append(tr('Files: {count} ({size})').format(count=number(files), size=size_text(count(progress.get('bytes')))))
    skipped = count(progress.get('skipped'))
    if skipped:
        parts.append(tr('Left out: {count}').format(count=number(skipped)))
    return ' · '.join(parts)


def result_text(result):
    """What the engine wrote: messages, files and anything Telegram held back."""
    result = result if isinstance(result, dict) else vars(result)
    messages, files = number(result.get('messages')), count(result.get('files'))
    if files:
        text = tr('Export complete. Messages: {count}. Files: {files} ({size}).').format(
            count=messages, files=number(files), size=size_text(count(result.get('bytes'))))
    else:
        text = tr('Export complete. Messages: {count}.').format(count=messages)
    reasons = dict(result.get('skipped_reasons') or {})
    limit = count(reasons.pop('file_limit', 0))
    other = count(result.get('skipped')) - limit if 'skipped' in result else sum(map(count, reasons.values()))
    if limit:
        text += ' ' + tr('Files over the size limit, left out: {count}.').format(count=number(limit))
    if other > 0:
        text += ' ' + tr('Protected, expiring or unavailable items left out: {count}.').format(count=number(other))
    if result.get('scope') == 'own':
        text += ' ' + tr('Telegram only lets you export your own messages from this chat.')
    return text


def wait_text(seconds):
    seconds = count(seconds)
    if seconds >= 3600:
        return tr('{count} h').format(count=number(-(-seconds // 3600)))
    return tr('{count} min').format(count=number(max(1, -(-seconds // 60))))


ERRORS = {
    'protected': PROTECTED,
    'invalid_options': "Those export options aren't valid. Check the format, the size limit and the file name.",
    'account_changed': 'The account changed during the export. Nothing was saved.',
    'busy': 'Another export is already running for this account. Wait for it to finish.',
    'unavailable': "This chat isn't available to export.",
    'access_denied': "Telegram doesn't let this account export this chat.",
    'destination_exists': 'A file with that name already exists. Choose another name.',
    'io_error': "Couldn't write the archive. Check the free space and the folder, then try again.",
    'history_incomplete': 'The chat changed while it was being exported. Try again.',
    'telegram_error': 'Telegram could not complete the export. Try again later.',
}


def error_text(error):
    code, wait = getattr(error, 'code', None), getattr(error, 'retry_after', None)
    if code == 'takeout_delay':
        if wait:
            return tr('For security, Telegram allows this export in {wait}. Confirm it from another device or try again then.').format(wait=wait_text(wait))
        return tr('Telegram asks you to confirm this export from another device. Then try again.')
    if code == 'flood_wait':
        if wait:
            return tr('Telegram asks to wait {wait} before exporting again.').format(wait=wait_text(wait))
        return tr('Telegram asks to wait before exporting again.')
    if code in ERRORS:
        return tr(ERRORS[code])
    if isinstance(error, OSError) and error.errno in (errno.EACCES, errno.EPERM, errno.EROFS):
        return tr("Can't write to that folder. Choose another place.")
    if isinstance(error, OSError) and error.errno == errno.ENOSPC:
        return tr('Not enough storage. Free space and try again.')
    from .desktop_downloads import download_error
    return download_error(error)


class DemoExportClient:
    """The Telethon requests the engine makes, answered from the demo's synthetic chats.

    Only the demo uses it: there is no account, session or network behind it.
    Every demo chat is presented as a one-to-one chat.
    """
    SELF = 777000

    def __init__(self, backend):
        self.backend = backend
        self.names = dict(getattr(backend, 'demo_chat_names', {}) or {})
        for ident in getattr(backend, 'messages', {}):
            self.names.setdefault(ident, str(ident))
        self.session = SimpleNamespace(dc_id=0, takeout_id=None)

    def user(self, ident, **extra):
        from telethon import types as T
        name = tr('Tu') if ident == self.SELF else self.names.get(ident, str(ident))
        return T.User(ident, first_name=name, access_hash=ident, **extra)

    async def get_input_entity(self, peer):
        from telethon import types as T, utils
        ident = peer if isinstance(peer, int) else utils.get_peer_id(peer)
        if ident not in self.names:
            raise ValueError(ident)
        return T.InputPeerUser(ident, ident)

    @staticmethod
    def stamp(text):
        try:
            return datetime.combine(date.today(), time.fromisoformat(text)).astimezone()
        except (TypeError, ValueError):
            return datetime.now().astimezone()

    async def history(self, query):
        from telethon import types as T
        ident = query.peer.user_id
        rows = sorted(await self.backend.history(ident), key=lambda m: m.id, reverse=True)
        rows = [m for m in rows if not query.offset_id or m.id < query.offset_id][:query.limit]
        messages = [T.Message(m.id, T.PeerUser(ident), date=self.stamp(m.time), message=m.text or '',
                              out=bool(m.outgoing), from_id=T.PeerUser(self.SELF if m.outgoing else ident))
                    for m in rows]
        return SimpleNamespace(messages=messages, users=[self.user(self.SELF, is_self=True), self.user(ident)], chats=[])

    async def __call__(self, request, *, flood_sleep_threshold=None):
        from telethon import functions as F
        query = getattr(request, 'query', request) if isinstance(request, F.InvokeWithTakeoutRequest) else request
        if isinstance(query, F.InvokeWithMessagesRangeRequest):
            query = query.query
        if isinstance(query, F.users.GetUsersRequest):
            return [self.user(self.SELF, is_self=True)]
        if isinstance(query, F.users.GetFullUserRequest):
            return SimpleNamespace(full_user=SimpleNamespace(), users=[self.user(query.id.user_id)])
        if isinstance(query, F.account.InitTakeoutSessionRequest):
            return SimpleNamespace(id=1)
        if isinstance(query, F.messages.GetSplitRangesRequest):
            from telethon import types as T
            return [T.MessageRange(1, 2**31 - 1)]
        if isinstance(query, F.messages.GetHistoryRequest):
            return await self.history(query)
        if isinstance(query, F.account.FinishTakeoutSessionRequest):
            return True
        raise ValueError(f'The demo cannot answer {type(query).__name__}.')


def export_client(backend):
    """The client the engine talks to: the account's Telethon client, or the demo's stand-in."""
    if getattr(backend, 'demo', False):
        return DemoExportClient(backend)
    return getattr(backend, 'client', None)


@dataclass
class ExportJob:
    peer: object
    destination: Path
    options: object
    valid: object
    overwrite: bool = False
    state: str = 'running'
    progress: dict = field(default_factory=dict)
    result: object = None
    error: object = None
    task: object = None
    cancelled: bool = False
    lock: object = field(default_factory=threading.Lock)

    def report(self, values):
        # Runs on the worker: replace one dict, never touch Tk.
        with self.lock:
            self.progress = dict(values or {})

    def stopped(self):
        # The engine's cancelled() predicate, also polled on the worker.
        return self.cancelled or not self.valid()

    def snapshot(self):
        with self.lock:
            return dict(self.progress)


class ExportWindow:
    """Options, then progress, then the outcome, in one window per app."""

    def __init__(self, app, peer):
        self.app, self.peer = app, peer
        self.account, self.backend = app.ui_account, app.service.backend
        self.owner = getattr(app, 'app', app)
        self.title = chat_title(app, peer)
        self.job, self.timer, self.window = None, None, None

    # -- scope -----------------------------------------------------------
    def valid(self):
        from .app_lock import is_locked
        app, owner = self.app, self.owner
        return (not getattr(app, 'closed', False) and not getattr(app, 'closing', False)
                and not getattr(owner, 'closing', False) and not is_locked(owner)
                and self.account not in getattr(owner, '_logging_out_accounts', ())
                and app.ui_account == self.account and app.service.backend is self.backend)

    def running(self):
        return self.job is not None and self.job.state in ACTIVE

    def exists(self):
        try:
            return self.window is not None and bool(self.window.winfo_exists())
        except tk.TclError:
            return False

    # -- options ---------------------------------------------------------
    def show(self):
        self.window, frame = self.app.dialog(tr('Export chat history'), '560x470')
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.window.bind('<Escape>', lambda _: self.close())
        self.frame = frame
        self.format = tk.StringVar(master=self.window, value='html')
        self.media = tk.BooleanVar(master=self.window, value=False)
        self.limit = tk.StringVar(master=self.window, value=f'{DEFAULT_LIMIT_MB} MB')
        self.path = tk.StringVar(master=self.window, value=str(default_folder() / default_filename(self.title)))
        self.confirmed = None  # A path whose replacement the save dialog already confirmed.
        self.message = tk.StringVar(master=self.window, value='')
        self.build_options()

    def clear(self):
        self.stop_bar()
        for child in self.frame.winfo_children():
            child.destroy()

    def stop_bar(self):
        # An indeterminate ttk bar keeps its own Tcl timer until it is stopped.
        bar, self.bar = getattr(self, 'bar', None), None
        if bar is not None:
            try:
                bar.stop()
            except tk.TclError:
                pass

    def build_options(self):
        self.clear()
        frame = self.frame
        ttk.Label(frame, text=self.title, style='Title.TLabel').pack(anchor='w')
        ttk.Label(frame, text=tr('Format')).pack(anchor='w', pady=(12, 2))
        for value, label in (('html', tr('HTML: easy to read in a browser')),
                             ('json', tr('JSON: machine-readable')),
                             ('both', tr('HTML and JSON: both in the same ZIP'))):
            ttk.Radiobutton(frame, text=label, value=value, variable=self.format).pack(anchor='w')
        self.media_check = ttk.Checkbutton(frame, text=tr('Include photos, videos, voice and files'),
                                           variable=self.media, command=self.media_changed)
        self.media_check.pack(anchor='w', pady=(12, 2))
        row = ttk.Frame(frame); row.pack(anchor='w', padx=(24, 0))
        ttk.Label(row, text=tr('Skip files larger than')).pack(side='left')
        self.limit_box = ttk.Combobox(row, textvariable=self.limit, state='readonly', width=9,
                                      values=[f'{size} MB' for size in MEDIA_LIMITS_MB])
        self.limit_box.pack(side='left', padx=6)
        ttk.Label(frame, text=tr('Save as ZIP')).pack(anchor='w', pady=(12, 2))
        row = ttk.Frame(frame); row.pack(fill='x')
        ttk.Entry(row, textvariable=self.path).pack(side='left', fill='x', expand=True)
        ttk.Button(row, text=tr('Choose…'), command=self.choose).pack(side='left', padx=(6, 0))
        ttk.Label(frame, textvariable=self.message, wraplength=500).pack(anchor='w', pady=8)
        actions = ttk.Frame(frame); actions.pack(fill='x', pady=(4, 0))
        self.start_button = ttk.Button(actions, text=tr('Export'), command=self.start)
        self.start_button.pack(side='right')
        ttk.Button(actions, text=tr('Cancel'), command=self.close).pack(side='right', padx=6)
        self.media_changed()

    def media_changed(self):
        self.limit_box.configure(state='readonly' if self.media.get() else 'disabled')

    def choose(self):
        from .app_dialogs import filedialog
        current = Path(self.path.get() or default_filename(self.title))
        chosen = filedialog.asksaveasfilename(parent=self.window, title=tr('Save as ZIP'),
                                              initialdir=str(current.parent if current.parent.is_dir() else default_folder()),
                                              initialfile=current.name, defaultextension='.zip', filetypes=[('ZIP', '*.zip')])
        if chosen:
            self.path.set(chosen)
            self.confirmed = str(Path(chosen))

    def options(self):
        """The engine's keyword options. The limit stays the user's choice even with media off."""
        return dict(format=self.format.get(), include_media=bool(self.media.get()),
                    max_file_bytes=int(self.limit.get().split()[0]) * MIB)

    def replace_allowed(self, destination):
        """None to stop, else whether the engine may replace an existing file."""
        if not destination.exists():
            return False
        if self.confirmed == str(destination):
            return True
        from .app_dialogs import messagebox
        return True if messagebox.askyesno(
            tr('Export chat history'),
            tr('{name} already exists. Replace it?').format(name=destination.name),
            parent=self.window) else None

    # -- running ---------------------------------------------------------
    def start(self):
        if self.running() or not self.valid():
            return
        module = engine()
        if module is None:
            self.message.set(tr('This build cannot export chats.'))
            return
        if not exportable(self.app, self.peer):
            self.message.set(tr(PROTECTED))
            return
        try:
            destination = normalize_destination(self.path.get())
        except ValueError as error:
            self.message.set(str(error))
            return
        overwrite = self.replace_allowed(destination)
        if overwrite is None:
            return
        client = export_client(self.backend)
        if client is None:
            self.message.set(tr("You're not connected to Telegram."))
            return
        job = self.job = ExportJob(self.peer, destination, self.options(), self.valid, overwrite)

        async def run():
            with job.lock:
                job.task = asyncio.current_task()
                if job.cancelled:
                    return 'cancelled', None
            try:
                result = await module.export_chat(client, job.peer, job.destination, **job.options, overwrite=job.overwrite,
                                                  progress=job.report, cancelled=job.stopped)
                return 'done', result
            except asyncio.CancelledError:
                return 'cancelled', None
            finally:
                with job.lock:
                    job.task = None

        self.build_progress()
        self.app.worker.submit(run(), lambda outcome: self.finished(job, *outcome), lambda error: self.finished(job, 'failed', error))
        self.refresh()

    def build_progress(self):
        self.clear()
        frame = self.frame
        ttk.Label(frame, text=self.title, style='Title.TLabel').pack(anchor='w')
        ttk.Label(frame, text=str(self.job.destination), wraplength=500).pack(anchor='w', pady=(4, 12))
        self.bar = ttk.Progressbar(frame, mode='indeterminate', maximum=100)
        self.bar.pack(fill='x')
        self.bar.start(60)
        self.detail = ttk.Label(frame, text=tr('Preparing…'), wraplength=500)
        self.detail.pack(anchor='w', pady=8)
        actions = ttk.Frame(frame); actions.pack(fill='x', pady=(4, 0))
        self.cancel_button = ttk.Button(actions, text=tr('Cancel'), command=self.cancel)
        self.cancel_button.pack(side='right')

    def refresh(self):
        self.timer = None
        job = self.job
        if job is None or not self.running():
            return
        if not self.valid():
            self.cancel()
        if self.exists():
            # Takeout gives no totals, so the bar stays indeterminate and the counters carry the progress.
            progress = job.snapshot()
            try:
                text = tr('Cancelling…') if job.state == 'cancelling' else progress_text(progress)
                if self.detail.cget('text') != text:
                    self.detail.configure(text=text)
            except (tk.TclError, AttributeError):
                pass  # The progress view was replaced while this tick was pending.
        self.timer = self.app.root.after(POLL_MS, self.refresh)

    def cancel(self):
        job = self.job
        if job is None or job.state != 'running':
            return
        with job.lock:
            job.cancelled = True
            task = job.task
        job.state = 'cancelling'
        if task is not None:
            try:
                self.app.worker.loop.call_soon_threadsafe(task.cancel)
            except RuntimeError:
                pass  # The worker is already shutting down and cancels it itself.
        try:
            self.cancel_button.configure(state='disabled')
        except (AttributeError, tk.TclError):
            pass

    def finished(self, job, state, value):
        if job is not self.job:
            return
        if self.timer is not None:
            try:
                self.app.root.after_cancel(self.timer)
            except tk.TclError:
                pass
            self.timer = None
        if job.cancelled and state == 'done':
            state = 'cancelled'  # Finished at the same moment: the user asked to stop.
        job.state = state
        job.result = value if state == 'done' else None
        job.error = value if state == 'failed' else None
        if not self.exists():
            return
        if state == 'done':
            self.show_outcome(result_text(value), success=True)
        elif state == 'cancelled':
            self.show_outcome(tr('Export cancelled. Nothing was saved.'))
        else:
            self.show_outcome(error_text(value), retry=True)

    def show_outcome(self, text, *, success=False, retry=False):
        self.clear()
        frame = self.frame
        ttk.Label(frame, text=self.title, style='Title.TLabel').pack(anchor='w')
        self.outcome = ttk.Label(frame, text=text, wraplength=500)
        self.outcome.pack(anchor='w', pady=12)
        if success:
            ttk.Label(frame, text=str(self.job.destination), wraplength=500).pack(anchor='w')
        actions = ttk.Frame(frame); actions.pack(fill='x', pady=(12, 0))
        ttk.Button(actions, text=tr('Close'), command=self.close).pack(side='right')
        if success:
            ttk.Button(actions, text=tr('Show in folder'), command=self.reveal).pack(side='right', padx=6)
        if retry or not success:
            ttk.Button(actions, text=tr('Change options'), command=self.build_options).pack(side='right', padx=6)

    def reveal(self):
        from .desktop_downloads import reveal_in_folder
        try:
            if not self.job.destination.is_file():
                raise FileNotFoundError(tr('The file is no longer there.'))
            reveal_in_folder(self.job.destination)
        except OSError as error:
            self.app.show_error(error)

    def close(self):
        if self.running():
            from .app_dialogs import messagebox
            if not messagebox.askyesno(tr('Export chat history'),
                                       tr('Stop the export? Nothing will be saved.'),
                                       parent=self.window):
                return
            self.cancel()
        if self.timer is not None:
            try:
                self.app.root.after_cancel(self.timer)
            except tk.TclError:
                pass
            self.timer = None
        if self.exists():
            self.stop_bar()
            self.window.destroy()


def open_export(app, peer):
    """One export window per app; a second request brings the first forward."""
    from .app_lock import is_locked
    if is_locked(getattr(app, 'app', app)) or engine() is None:
        return None
    current = getattr(app, '_chat_export', None)
    if current is not None and current.exists():
        if current.running() or current.peer == peer:
            current.window.deiconify(); current.window.lift()
            return current
        current.close()
    view = app._chat_export = ExportWindow(app, peer)
    view.show()
    return view

