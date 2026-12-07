"""Bounded notification diagnostics and policy-checked text of displayed notices."""
from collections import deque
from datetime import datetime,timezone
import asyncio,hashlib,sqlite3,threading,time
from pathlib import Path

PHASES={'received','duplicate','suppressed','in_app','submitted','failed'}
SOURCES={'live','push','system'}
LIMIT=500  # entries kept in memory when the file cannot be used
SHOWN=2000  # newest entries listed
RETENTION=7*86400  # without a setting (3.5.1: Settings › «Keep histories» decides)

class NotificationHistory:
    def __init__(self,path=None,clock=time.time,retention=None):
        self.path=Path(path) if path else None;self.clock=clock
        # 3.5.1: seconds to keep an entry, or None for no limit; read on every use.
        self.retention=retention if retention is not None else (lambda:RETENTION)
        self.lock=threading.RLock();self.db=None;self.memory=deque(maxlen=LIMIT);self.closed=False
    def _cutoff(self):
        try:keep=self.retention()
        except Exception:keep=RETENTION
        return None if keep is None else self.clock()-keep
    def _database(self):
        if self.path is None or self.closed:return None
        if self.db is None:
            try:
                self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                self.db=sqlite3.connect(self.path,timeout=1,check_same_thread=False)
                self.db.execute('CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, stamp REAL, phase TEXT, source TEXT, event TEXT, content TEXT)')
                try:
                    self.db.execute('ALTER TABLE history ADD COLUMN content TEXT')
                except sqlite3.OperationalError:
                    pass
                # Older versions saved text before checking lock/mute/preview.
                # Retain their diagnostics, but remove those unvetted summaries.
                self.db.execute("UPDATE history SET content='' WHERE phase NOT IN ('in_app','submitted') AND content!=''")
                self.db.commit();self.path.chmod(0o600)
            except (OSError,sqlite3.Error):self._fallback()
        return self.db
    def _fallback(self):
        if self.db is not None:
            try:self.db.close()
            except sqlite3.Error:pass
        self.db=None;self.path=None
    def record(self,phase,source='system',event='',content=''):
        if phase not in PHASES or source not in SOURCES:raise ValueError('Invalid notification history event')
        # Only a fixed digest of the opaque event key is retained.
        digest=hashlib.sha256(str(event).encode()).hexdigest()[:16] if event else ''
        text_content=str(content)[:256] if content and phase in ('in_app','submitted') else ''
        row=(self.clock(),phase,source,digest,text_content)
        with self.lock:
            if self.closed:return
            self.memory.append(row);db=self._database()
            if db is None:return
            try:
                with db:
                    db.execute('INSERT INTO history(stamp,phase,source,event,content) VALUES (?,?,?,?,?)',row)
                    cutoff=self._cutoff()
                    if cutoff is not None:db.execute('DELETE FROM history WHERE stamp<?',(cutoff,))
            except sqlite3.Error:self._fallback()
    def rows(self):
        """Newest first: (stamp, phase, source, event, content, id); id is None in memory."""
        cutoff=self._cutoff()
        floor=float('-inf') if cutoff is None else cutoff
        with self.lock:
            db=self._database()
            if db is not None:
                try:return list(db.execute('SELECT stamp,phase,source,event,coalesce(content,""),id FROM history WHERE stamp>=? ORDER BY id DESC LIMIT ?',(floor,SHOWN)))
                except sqlite3.Error:self._fallback()
            return [(r[0],r[1],r[2],r[3],r[4] if len(r)>4 else '',None) for r in reversed(self.memory) if r[0]>=floor]
    def delete(self,ids):
        """Remove the entries with these ids (3.5.1: «Delete» on one entry)."""
        ids=[int(i) for i in ids if type(i) is int]
        with self.lock:
            db=self._database()
            if db is None or not ids:return
            try:
                with db:db.executemany('DELETE FROM history WHERE id=?',[(i,) for i in ids])
            except sqlite3.Error:self._fallback()
    def delete_range(self,start,end):
        """Remove the entries between start and end (seconds; start None: from the beginning)."""
        with self.lock:
            lowest=float('-inf') if start is None else float(start)
            kept=[r for r in self.memory if not lowest<=r[0]<=end];self.memory.clear();self.memory.extend(kept)
            db=self._database()
            if db is None:return
            try:
                with db:db.execute('DELETE FROM history WHERE stamp>=? AND stamp<=?',(lowest,float(end)))
            except sqlite3.Error:self._fallback()
    def clear(self):
        with self.lock:
            self.memory.clear();db=self._database()
            if db is None:return
            try:
                with db:db.execute('DELETE FROM history')
            except sqlite3.Error:self._fallback()
    def prune(self):
        """Apply the retention now (after the setting changes)."""
        cutoff=self._cutoff()
        if cutoff is None:return
        with self.lock:
            while self.memory and self.memory[0][0]<cutoff:self.memory.popleft()
            db=self._database()
            if db is None:return
            try:
                with db:db.execute('DELETE FROM history WHERE stamp<?',(cutoff,))
            except sqlite3.Error:self._fallback()
    def close(self):
        with self.lock:
            self.closed=True
            if self.db is not None:self.db.close();self.db=None


def record_notice(app,phase,source='system',event='',content=''):
    journal=getattr(app,'notification_history',None)
    if journal is not None:
        app.worker.submit(asyncio.to_thread(journal.record,phase,source,event,content),lambda _:None,lambda _:None)


def open_history(app):
    from tkinter import ttk
    from .app_lock import is_locked
    from .i18n import tr
    from .timestamps import date_text
    if is_locked(app):return
    owner=getattr(app,'_linked_owner',None) or app
    journal=getattr(owner,'notification_history',None)
    if journal is None:return
    window,frame=app.dialog('Notification history','800x480')
    footer=ttk.Frame(frame);footer.pack(side='bottom',fill='x')
    # 3.5.1: several entries can be selected and deleted at once.
    table=ttk.Treeview(frame,columns=('time','event','source','content','key'),show='headings',selectmode='extended')
    columns_config = [
        ('time', 'Date', 150),
        ('event', 'Status', 120),
        ('source', 'Source', 65),
        ('content', 'Content', 365),
        ('key', 'Event', 100),
    ]
    for key,label,width in columns_config:
        table.heading(key,text=tr(label));table.column(key,width=width,stretch=(key=='content'))
    bar=ttk.Scrollbar(frame,command=table.yview);bar.pack(side='right',fill='y');table.configure(yscrollcommand=bar.set);table.pack(fill='both',expand=True)
    pending=[False];ids={}
    def valid():return window.winfo_exists() and not is_locked(app) and not getattr(app,'closing',False)
    def changed(_=None):
        if not valid():return
        chosen=[ids.get(item) for item in table.selection()]
        delete_button.configure(state='normal' if chosen and all(i is not None for i in chosen) else 'disabled')
        clear_button.configure(state='normal' if ids else 'disabled')
    def refresh():
        if not valid() or pending[0]:return
        pending[0]=True
        def loaded(rows):
            pending[0]=False
            if not valid():return
            table.delete(*table.get_children());ids.clear()
            labels={'received':'Received','duplicate':'Duplicate suppressed','suppressed':'Not shown','in_app':'Shown in app','submitted':'Submitted to system','failed':'Delivery failed'}
            for index,row in enumerate(rows):
                stamp, phase, source, event = row[0], row[1], row[2], row[3]
                content = row[4] if len(row) > 4 else ''
                item=table.insert('','end',values=(date_text(datetime.fromtimestamp(stamp,timezone.utc),app.preferences.values,seconds=True),tr(labels[phase]),source,content,event))
                ids[item]=row[5] if len(row)>5 else None
            changed()
        owner.worker.submit(asyncio.to_thread(journal.rows),loaded,lambda _:pending.__setitem__(0,False))
    def run(work):
        owner.worker.submit(asyncio.to_thread(work),lambda _:refresh(),lambda _:refresh())
    def delete_selected():
        chosen=[ids.get(item) for item in table.selection()]
        if valid() and chosen and all(i is not None for i in chosen):run(lambda:journal.delete(chosen))
    def clear():
        from .app_dialogs import messagebox
        if valid() and messagebox.askyesno(tr('Notification history'),tr('Delete the whole history?'),parent=window):run(journal.clear)
    def by_period():
        from .history_tools import ask_period
        if valid():ask_period(app,window,lambda start,end:run(lambda:journal.delete_range(start,end)))
    delete_button=ttk.Button(footer,text=tr('Delete selected'),command=delete_selected);delete_button.pack(side='left',pady=5)
    ttk.Button(footer,text=tr('Delete by period…'),command=by_period).pack(side='left',padx=6,pady=5)
    clear_button=ttk.Button(footer,text=tr('Clear history'),command=clear);clear_button.pack(side='left',pady=5)
    ttk.Button(footer,text=tr('Refresh'),command=refresh).pack(side='right',pady=5)
    table.bind('<<TreeviewSelect>>',changed)
    for key in ('<Delete>','<BackSpace>'):table.bind(key,lambda _:delete_selected())
    refresh()
