"""One Telegram tone library per account. Playback uses bounded in-memory audio."""
from .action_menus import action_text
import asyncio
import base64
from pathlib import Path
from tkinter import ttk

from .app_dialogs import Choice, filedialog, messagebox
from .audio_engine import AudioJob
from .desktop_discovery import AccountEditor, account_current
from .i18n import tr
from .scrolling import FlowFrame


def read_sound(path, limit):
    path = Path(path)
    if not path.is_file() or not 0 < path.stat().st_size <= limit:
        raise ValueError(tr('This sound exceeds the Telegram limits.'))
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError(tr('This sound exceeds the Telegram limits.'))
    return base64.b64encode(data).decode('ascii')


async def preview(backend, tone):
    from .account_tools import tone_preview
    data = await tone_preview(backend, tone)
    return base64.b64decode(data['base64'], validate=True)


def play(app, data):
    app.audio_jobs = [job for job in getattr(app, 'audio_jobs', ()) if not job.done.is_set()]
    job = AudioJob().play(data)
    app.audio_jobs.append(job)
    return job


def notice(app, view, account, backend, tone):
    """Foreground only. Keep native delivery and mute permissions under OS control."""
    if not tone or not tone.startswith('ringtone:'):
        view.root.bell()
        return
    if getattr(app, '_notice_tone', None) is not None:
        return
    ticket = app._notice_tone = object()

    def current():
        return (app._notice_tone is ticket and not app.closed and not app.closing
                and account in app.service.entries and app.service.service(account).backend is backend
                and app.preferences.values['notify_sound'] and app.preferences.values['notifications'])

    def finish(error=None):
        if current() and error:
            app.root.bell()
        if app._notice_tone is ticket:
            app._notice_tone = None

    def loaded(data):
        if not current():
            finish()
            return
        job = play(app, data)

        def watch():
            if job.done.is_set():
                finish(job.error)
            elif not current():
                job.stop()
                finish()
            else:
                app.root.after(150, watch)
        watch()

    app.worker.submit(asyncio.wait_for(preview(backend, tone), timeout=3), loaded, finish)


def validate_account(app, account, backend):
    if not account_current(app, account, backend):
        raise ValueError(tr('The active account changed.'))


def message_option(app, message, peer, entries, valid):
    if getattr(app, 'demo', False) or getattr(message, 'id', 0) <= 0 or getattr(message, 'protected', False):
        return
    if getattr(message, 'media_kind', None) != 'audio':
        # The player revalidates the original Telegram document before opening.
        from telethon import types
        document = getattr(message, 'document', None)
        if not any(isinstance(a, types.DocumentAttributeAudio) for a in getattr(document, 'attributes', ())):
            return
    from .desktop_media_lifetime import export_blocked
    from .secret_chats import is_secret_peer
    if is_secret_peer(peer) or export_blocked(message, app, peer):
        return
    account, backend = app.ui_account, app.service.backend

    def save():
        if (not account_current(app, account, backend) or app.busy
                or not valid() or export_blocked(message, app, peer)):
            return
        from .account_tools import tone_change

        def done(_):
            if account_current(app, account, backend):
                app.status.set(tr('Sound saved.'))
                changed(app, account)
        app.call(tone_change(backend, 'save', peer=peer, message_id=message.id,
                             validate=lambda: validate_account(app, account, backend)), done, tr('Saving...'))
    entries.append((action_text('sound'), save))


def changed(app, account):
    editor = getattr(app, '_tones_editor', None)
    if editor and editor.account == account and editor.valid() and not editor.saving and editor.refresh is None:
        editor.refresh = editor.window.after(250, editor.load)


def library(app, target='users', applied=None):
    if not app.demo and not app.busy:
        app._tones_editor = ToneEditor(app, target, applied)


class ToneEditor(AccountEditor):
    def __init__(self, app, target, applied):
        window, body = app.dialog('Notification sounds', '490x530')
        super().__init__(app, window)
        self.applied = applied
        self.refresh = None
        self.job = None
        self.play_timer = None
        self.targets = [target] if isinstance(target, int) else ['users', 'groups', 'channels']
        if isinstance(target, int):
            chat = next((row for row in app.chats if row.id == target), None)
            names = [chat.name if chat else tr('Chat') + f' · {target}']
        else:
            names = [tr('Private chats'), tr('Groups'), tr('Channels')]
        self.scope = Choice(body, values=names)
        self.scope.current(self.targets.index(target))
        self.scope.pack(fill='x', pady=(0, 6))
        self.scope.bind('<<ComboboxSelected>>', lambda _: self.load())
        self.selection = ttk.Label(body, wraplength=290)
        self.selection.pack(fill='x', pady=3)
        table = ttk.Frame(body)
        table.pack(fill='both', expand=True)
        self.listing = ttk.Treeview(table, show='tree', height=8, selectmode='browse')
        self.listing.column('#0', minwidth=80)
        scroll = ttk.Scrollbar(table, orient='vertical', command=self.listing.yview)
        scroll.pack(side='right', fill='y')
        self.listing.configure(yscrollcommand=scroll.set)
        self.listing.pack(fill='both', expand=True)
        self.listing.bind('<<TreeviewSelect>>', lambda _: self.update_buttons())
        self.listing.bind('<Return>', lambda _: self.listen())
        self.listing.bind('<Double-Button-1>', lambda _: self.listen())
        self.limits = ttk.Label(body, wraplength=290, style='Muted.TLabel')
        self.limits.pack(fill='x', pady=4)
        self.status = ttk.Label(body, wraplength=290)
        self.status.pack(fill='x')
        self.toolbar = FlowFrame(body)
        self.toolbar.pack(fill='x')
        self.use = ttk.Button(self.toolbar, text=tr('Use sound'), command=self.select)
        self.preview = ttk.Button(self.toolbar, text=tr('Play'), command=self.listen)
        self.add = ttk.Button(self.toolbar, text=tr('Add sound'), command=self.upload)
        self.remove = ttk.Button(self.toolbar, text=tr('Remove'), command=self.delete)
        self.retry = ttk.Button(self.toolbar, text=tr('Retry'), command=self.load)
        self.retry.flow_hidden = True
        self.buttons = [self.use, self.preview, self.add, self.remove]
        self.data = None
        self.load()

    @property
    def target(self):
        return self.targets[self.scope.current()]

    @property
    def selected(self):
        rows = self.listing.selection()
        return rows[0] if rows else ''

    def stop(self):
        if self.play_timer is not None:
            self.window.after_cancel(self.play_timer)
            self.play_timer = None
        if self.job:
            self.job.stop()
            self.job = None

    def cancel_refresh(self):
        if self.refresh is not None:
            self.window.after_cancel(self.refresh)
            self.refresh = None

    def close(self):
        self.cancel_refresh()
        self.stop()
        super().close()
        if getattr(self.app, '_tones_editor', None) is self:
            self.app._tones_editor = None

    def failed(self, error):
        from .auth import error_message
        self.status.configure(text=error_message(error))
        self.retry.flow_hidden = False
        self.toolbar.arrange()
        self.update_buttons()

    def update_buttons(self):
        if not self.valid():
            return
        custom = self.selected.startswith('ringtone:')
        for button, allowed in ((self.use, self.selected and self.selected != getattr(self, 'current', '')),
                                (self.add, self.data and len(self.data['items']) < self.data['max_count']),
                                (self.preview, self.job or custom), (self.remove, custom)):
            button.state(['!disabled'] if self.data and allowed and not self.saving else ['disabled'])

    def load(self):
        self.cancel_refresh()
        if not self.valid() or self.saving:
            return
        from .account_tools import tone_library, tone_settings
        self.reset()
        self.stop()
        self.preview.configure(text=tr('Play'))
        self.retry.flow_hidden = True
        self.toolbar.arrange()
        self.selection.configure(text='')
        self.listing.delete(*self.listing.get_children())
        self.loaded_target = None
        self.data = None
        self.update_buttons()
        self.status.configure(text=tr('Loading...'))
        target = self.target

        async def fetch():
            return await asyncio.gather(tone_library(self.backend), tone_settings(self.backend, target))

        def loaded(reply):
            if self.target != target:
                return
            self.loaded_target = target
            self.data, self.current = reply
            sounds = {'default': tr('Default'), 'none': tr('Off')}
            sounds.update({row['id']: row['title'] for row in self.data['items']})
            for value, title in sounds.items():
                self.listing.insert('', 'end', iid=value, text=('✓ ' if value == self.current else '    ') + title)
            if self.current in sounds:
                self.listing.selection_set(self.current)
                self.listing.see(self.current)
            self.selection.configure(text=tr('Selected sound') + ' · ' + sounds.get(self.current, tr('Default')))
            self.limits.configure(text=(f"{len(self.data['items'])}/{self.data['max_count']}   ·   "
                                        f"≤ {self.data['max_duration']} s   ·   ≤ {self.data['max_size']/1024:g} KiB"))
            self.status.configure(text='')
            self.update_buttons()
        self.submit('library', fetch(), loaded, self.failed)

    def listen(self):
        if self.job:
            self.stop()
            self.preview.configure(text=tr('Play'))
            self.toolbar.arrange()
            return
        tone = self.selected
        if not self.valid() or self.saving or not tone.startswith('ringtone:'):
            return

        def loaded(data):
            if self.selected != tone or self.saving:
                self.status.configure(text='')
                return
            self.status.configure(text='')
            self.job = job = play(self.app, data)
            self.preview.configure(text=tr('Stop'))
            self.toolbar.arrange()

            def watch():
                if self.job is not job:
                    return
                self.play_timer = None
                if not self.valid():
                    self.stop()
                    return
                if job.done.is_set():
                    self.job = None
                    self.preview.configure(text=tr('Play'))
                    self.toolbar.arrange()
                    self.update_buttons()
                    if job.error:
                        self.failed(job.error)
                else:
                    self.play_timer = self.window.after(120, watch)
            watch()
        self.status.configure(text=tr('Loading...'))
        self.submit('preview', preview(self.backend, tone), loaded, self.failed)

    def save(self, request, update=None):
        self.cancel_refresh()
        self.stop()
        self.reset()
        self.preview.configure(text=tr('Play'))
        self.retry.flow_hidden = True
        self.toolbar.arrange()

        def done(_):
            if update and self.applied:
                self.applied(*update)
            self.load()
        self.commit(request, self.status, [self.scope, self.listing, *self.buttons], done, self.failed)

    def select(self):
        if self.valid() and self.selected and not self.saving and self.loaded_target == self.target:
            from .account_tools import tone_settings
            self.save(tone_settings(self.backend, self.target, self.selected), (self.target, self.selected))

    def validate(self):
        validate_account(self.app, self.account, self.backend)

    def upload(self):
        if not self.valid() or self.saving or not self.data:
            return
        name = filedialog.askopenfilename(parent=self.window, title=tr('Add sound'),
                                          filetypes=[(tr('Audio'), '*.mp3 *.ogg *.opus *.oga *.wav *.m4a')])
        if not name or not self.valid() or not self.data:
            return
        limit = self.data['max_size']

        async def send():
            from .account_tools import tone_change
            data = await asyncio.to_thread(read_sound, name, limit)
            return await tone_change(self.backend, 'upload', filename=Path(name).name, data=data,
                                     validate=self.validate)
        self.save(send())

    def delete(self):
        tone = self.selected
        if not self.valid() or self.saving or not tone.startswith('ringtone:'):
            return
        if messagebox.askyesno(tr('Notification sounds'), tr('Remove sound from Telegram?'), parent=self.window):
            if self.valid() and not self.saving:
                from .account_tools import tone_change
                self.save(tone_change(self.backend, 'remove', tone=tone, validate=self.validate))
