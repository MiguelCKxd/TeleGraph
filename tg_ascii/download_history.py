"""3.5.1: the desktop download history (Settings › Chats › Download history).

Local only, per account and bounded: what was saved, when, and where. Previews
in the private cache are not recorded. Every write re-reads the file, so chat
windows with their own download queue never overwrite each other's entries."""
from datetime import datetime, timezone
from pathlib import Path
import threading
import time

from .preferences import read_json, write_json

RETENTION = 90 * 86400  # without a setting (3.5.1: Settings › «Keep histories» decides)
STATES = ('done', 'failed', 'cancelled')
_LOCK = threading.Lock()


class DownloadHistory:
    def __init__(self, path=None, clock=time.time, retention=None):
        self.path = Path(path) if path else None
        self.clock = clock
        # 3.5.1: seconds to keep an entry, or None for no limit. Entries go only for
        # their age, never for their number.
        self.retention = retention if retention is not None else (lambda: RETENTION)

    def _load(self):
        if self.path is None:
            return []
        rows = read_json(self.path, {}).get('rows')
        try:
            keep = self.retention()
        except Exception:
            keep = RETENTION
        cutoff = float('-inf') if keep is None else self.clock() - keep
        return [row for row in rows if isinstance(row, dict) and type(row.get('stamp')) in (int, float)
                and row['stamp'] >= cutoff and isinstance(row.get('account'), str)
                and isinstance(row.get('name'), str) and isinstance(row.get('path'), str)
                and row.get('state') in STATES] if isinstance(rows, list) else []

    def _write(self, rows):
        try:
            write_json(self.path, {'version': 1, 'rows': rows})
        except OSError:
            pass  # A read-only or full disk must never break a download.

    def record(self, account, name, path, state, size=0):
        if self.path is None or state not in STATES:
            return
        with _LOCK:
            rows = self._load()
            rows.append({'stamp': self.clock(), 'account': str(account), 'name': str(name)[:255],
                         'path': str(path or ''), 'state': state,
                         'size': max(0, int(size)) if type(size) is int else 0})
            self._write(rows)

    def rows(self, account):
        with _LOCK:
            return [row for row in reversed(self._load()) if row['account'] == str(account)]

    def clear(self, account):
        if self.path is None:
            return
        with _LOCK:
            self._write([row for row in self._load() if row['account'] != str(account)])

    def delete(self, account, entry):
        """Remove one entry (3.5.1); the saved file itself stays where it is."""
        if self.path is None:
            return
        key = lambda row: (row['stamp'], row['account'], row['name'], row['path'], row['state'])
        with _LOCK:
            rows = self._load()
            for index, row in enumerate(rows):
                if row['account'] == str(account) and key(row) == key(entry):
                    del rows[index]
                    self._write(rows)
                    return

    def delete_range(self, account, start, end):
        """Remove this account's entries between start and end (start None: from the beginning)."""
        if self.path is None:
            return
        from .history_retention import in_range
        with _LOCK:
            self._write([row for row in self._load()
                         if row['account'] != str(account) or not in_range(row['stamp'], start, end)])

    def prune(self):
        """Apply the retention now (after the setting changes)."""
        if self.path is None:
            return
        with _LOCK:
            self._write(self._load())


def open_download_history(app):
    import tkinter as tk
    from tkinter import ttk
    from .app_dialogs import messagebox
    from .app_lock import is_locked
    from .desktop_downloads import center, reveal_in_folder, size_text
    from .i18n import tr
    from .interface_layout import caption
    from .timestamps import date_text
    if is_locked(app):
        return None
    history = center(app).history
    account = getattr(app, 'ui_account', None)
    window, frame = app.dialog('Download history', '760x420')
    footer = ttk.Frame(frame); footer.pack(side='bottom', fill='x', pady=(6, 0))
    # 3.5.1: several entries can be selected and deleted at once.
    table = ttk.Treeview(frame, columns=('time', 'name', 'size', 'state'), show='headings', selectmode='extended')
    for key, label, width in (('time', tr('Date'), 160), ('name', tr('Archivo adjunto'), 340), ('size', tr('Size'), 90),
                              ('state', tr('Status'), 110)):
        table.heading(key, text=label); table.column(key, width=width, stretch=key == 'name')
    bar = ttk.Scrollbar(frame, command=table.yview); bar.pack(side='right', fill='y')
    table.configure(yscrollcommand=bar.set); table.pack(fill='both', expand=True)
    labels = {'done': caption('Saved', 'Guardada'), 'failed': caption('Failed', 'Error'),
              'cancelled': caption('Cancelled', 'Cancelada')}
    rows = []

    def valid():
        try:
            return bool(window.winfo_exists()) and not is_locked(app) and getattr(app, 'ui_account', None) == account
        except tk.TclError:
            return False

    def selected():
        chosen = table.selection()
        return rows[int(chosen[0])] if len(chosen) == 1 else None

    def chosen_rows():
        return [rows[int(item)] for item in table.selection()]

    def file_of(row):
        if row is None or row['state'] != 'done' or not row['path']:
            return None
        if not Path(row['path']).is_file():
            app.show_error(FileNotFoundError(caption('The file is no longer there.', 'El archivo ya no está ahí.')))
            return None
        return Path(row['path'])

    def refresh():
        if not valid():
            return
        table.delete(*table.get_children())
        rows[:] = history.rows(account) if history is not None else []
        for index, row in enumerate(rows):
            stamp = datetime.fromtimestamp(row['stamp'], timezone.utc)
            size = row.get('size') if type(row.get('size')) is int else 0
            table.insert('', 'end', iid=str(index), values=(date_text(stamp, app.preferences.values), row['name'],
                                                            size_text(size) if size > 0 else '—', labels[row['state']]))
        changed()

    def changed():
        row = selected() if valid() else None
        ready = row is not None and row['state'] == 'done' and bool(row['path'])
        open_button.configure(state='normal' if ready else 'disabled')
        folder_button.configure(state='normal' if ready else 'disabled')
        delete_button.configure(state='normal' if valid() and table.selection() else 'disabled')
        clear_button.configure(state='normal' if rows else 'disabled')

    def open_selected():
        path = file_of(selected())
        if path is not None:
            from .native_open import open_with_system
            open_with_system(path, path.name, on_error=lambda error: app.worker.events.put((app.show_error, error)))

    def reveal_selected():
        path = file_of(selected())
        if path is not None:
            try:
                reveal_in_folder(path)
            except OSError as error:
                app.show_error(error)

    def clear():
        # Only the list is cleared: saved files stay where they are.
        if valid() and history is not None and messagebox.askyesno(
                tr('Download history'), caption('Clear the download history? Your saved files are kept.',
                                                '¿Borrar el historial de descargas? Tus archivos guardados se conservan.'),
                parent=window):
            history.clear(account)
            refresh()

    def delete_selected():
        # 3.5.1: the selected entries; the files themselves are kept.
        entries = chosen_rows() if valid() else []
        if entries and history is not None:
            for row in entries:
                history.delete(account, row)
            refresh()

    def by_period():
        from .history_tools import ask_period
        if valid() and history is not None:
            ask_period(app, window, lambda start, end: (history.delete_range(account, start, end), refresh()))

    open_button = ttk.Button(footer, text=tr('Open'), command=open_selected); open_button.pack(side='left')
    folder_button = ttk.Button(footer, text=caption('Show in folder', 'Mostrar en la carpeta'), command=reveal_selected)
    folder_button.pack(side='left', padx=6)
    delete_button = ttk.Button(footer, text=tr('Delete selected'), command=delete_selected)
    delete_button.pack(side='left')
    ttk.Button(footer, text=tr('Delete by period…'), command=by_period).pack(side='left', padx=6)
    clear_button = ttk.Button(footer, text=caption('Clear history', 'Borrar historial'), command=clear)
    clear_button.pack(side='left')
    ttk.Button(footer, text=caption('Current downloads', 'Descargas en curso'),
               command=lambda: center(app).show()).pack(side='right')
    ttk.Button(footer, text=tr('Refresh'), command=refresh).pack(side='right', padx=6)
    table.bind('<<TreeviewSelect>>', lambda _: changed())
    table.bind('<Double-1>', lambda _: open_selected())
    table.bind('<Delete>', lambda _: delete_selected())
    table.bind('<BackSpace>', lambda _: delete_selected())
    refresh()
    return window
