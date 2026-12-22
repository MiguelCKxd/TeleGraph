"""Live story controls. RTMP credentials exist only in the open, masked dialog."""
import tkinter as tk
from tkinter import ttk

from . import story_broadcast as streaming
from .advanced_features import feature_enabled
from .app_dialogs import messagebox
from .calls import engine_available
from .desktop_story_editor import button, entry, flag, label, report, row
from .i18n import tr


class LivePanel:
    def __init__(self, editor):
        self.editor, self.session = editor, editor.session
        self.key_dialog = None
        self.key_request = 0
        self.stopping = False
        self.comment_ids = []
        self.page = editor.page('Live')
        self.controls = ttk.Frame(self.page)
        self.controls.pack(fill='x')
        camera = engine_available() and feature_enabled(editor.app, 'calls')
        self.external = tk.BooleanVar(self.page, not camera)
        self.source = ttk.Checkbutton(self.controls, text=tr('Stream with another app'), variable=self.external,
                                      command=self.source_changed)
        self.source.pack(anchor='w', pady=4)
        if not camera:
            self.source.state(['disabled'])
        self.video_row = row(self.controls)
        self.video = flag(self.video_row, 'Video', True)
        self.key_row = row(self.controls)
        button(self.key_row, 'Stream key', self.credentials)
        button(self.key_row, 'Reset stream key', lambda: self.credentials(True))
        self.allow = flag(self.page, 'Allow comments', True)
        self.price = entry(self.page, 'Stars per comment', '0')
        self.source_changed()

    def source_changed(self):
        self.clear_key()
        if self.external.get():
            self.video_row.pack_forget()
            self.key_row.pack(fill='x')
        else:
            self.key_row.pack_forget()
            self.video_row.pack(fill='x')

    def show(self, visible):
        editor = self.editor
        if visible:
            editor.tools.add(self.page, text=tr('Live'))
            editor.tools.select(self.page)
            editor.post_options.pack_forget()
        else:
            self.clear_key()
            editor.tools.hide(self.page)
            editor.post_options.pack(fill='x')

    def clear_key(self):
        self.key_request += 1
        if self.key_dialog and self.key_dialog.winfo_exists():
            self.key_dialog.destroy()
        self.key_dialog = None

    def credentials(self, revoke=False):
        editor = self.editor
        if not self.external.get() or not editor.policy or not editor.policy['allowed']:
            return
        if revoke and not messagebox.askyesno(tr('Reset stream key'),
                   tr('Reset the stream key? This disconnects external encoders.'), parent=editor.window):
            return
        self.clear_key()
        request = self.key_request
        peer = editor.policy['peer']

        def display(result):
            if request != self.key_request or not editor.policy or peer != editor.policy['peer']:
                return
            dialog = self.key_dialog = tk.Toplevel(editor.window)
            dialog.transient(editor.window)
            dialog.title('RTMP')
            box = ttk.Frame(dialog, padding=12)
            box.pack(fill='both', expand=True)
            label(box, 'Anyone with the stream key can broadcast. Keep it private.', wraplength=400)
            for title, value in zip(('Server URL', 'Stream key'), result):
                label(box, title)
                field = ttk.Entry(box, width=48, show='•' if title == 'Stream key' else '')
                field.insert(0, value)
                field.configure(state='readonly')
                field.pack(fill='x')
            self.reveal = flag(box, 'Show stream key', command=lambda:
                               field.configure(show='' if self.reveal.get() else '•'))
            button(row(box), 'Close', self.clear_key)
            dialog.protocol('WM_DELETE_WINDOW', self.clear_key)
        editor.run(self.session.credentials(peer, revoke), display,
                   lambda _: editor.notice.configure(text=tr(streaming.UNAVAILABLE)))

    @staticmethod
    def comments(allow, price):
        enabled, stars = streaming.settings(dict(messages_enabled=allow.get(), stars=int(price.get() or '0')))
        return dict(messages_enabled=enabled, stars=stars)

    def settings(self):
        return dict(rtmp=self.external.get(), video=self.video.get(), **self.comments(self.allow, self.price))

    def started(self, _):
        editor = self.editor
        editor.notice.configure(text='')
        self.clear_key()
        self.panel = ttk.Frame(editor.frame, padding=8)
        self.panel.pack(fill='both', expand=True)
        self.stats = label(self.panel, 'Live')
        if self.external.get():
            button(row(self.panel), 'Stream key', self.credentials)
        self.listing = tk.Listbox(self.panel, height=12, exportselection=False)
        self.listing.pack(fill='both', expand=True)
        button(row(self.panel), 'Delete comment', self.delete)
        self.live_allow = flag(self.panel, 'Allow comments', self.allow.get())
        self.live_price = entry(self.panel, 'Stars per comment', self.price.get())
        button(row(self.panel), 'Save', self.save)
        controls = row(self.panel)
        self.stop_button = button(controls, 'End live stream', self.end)
        if self.external.get():
            button(controls, 'Close', editor.window.destroy)
        self.poll()

    def poll(self):
        if self.stopping or not self.session.valid():
            return

        def update(status):
            if self.stopping:
                return
            self.stats.configure(text=f"{tr('Viewers')} {status['viewers']}")
            selected = self.selected()
            self.listing.delete(0, 'end')
            self.comment_ids.clear()
            for item in status['comments']:
                self.comment_ids.append(item['id'])
                self.listing.insert('end', f"{item['name']}  ·  {item['text']}" +
                                    (f"  ★ {item['stars']}" if item['stars'] else ''))
            if selected in self.comment_ids:
                self.listing.selection_set(self.comment_ids.index(selected))
            elif self.comment_ids:
                self.listing.see('end')
            self.editor.window.after(1200, self.poll)
        self.editor.run(self.session.control('status'), update, self.failed)

    def failed(self, exc):
        if not self.session.live or self.session.live.ended:
            self.finished(None)
        else:
            self.editor.notice.configure(text=report(exc))
            if self.stopping:
                self.stopping = False
                self.stop_button.state(['!disabled'])
                self.poll()

    def save(self):
        try:
            settings = self.comments(self.live_allow, self.live_price)
        except ValueError:
            self.editor.notice.configure(text=tr('Check your story settings.'))
            return
        self.editor.run(self.session.control('settings', **settings),
                        lambda _: self.editor.notice.configure(text=tr('Done')), self.failed)

    def selected(self):
        current = self.listing.curselection()
        return self.comment_ids[current[0]] if current else None

    def delete(self):
        ident = self.selected()
        if ident and messagebox.askyesno(tr('Delete comment'), tr('Delete this comment?'), parent=self.editor.window):
            self.editor.run(self.session.control('delete_comment', id=ident), lambda _: None, self.failed)

    def end(self):
        if self.stopping:
            return
        if not messagebox.askyesno(tr('End live stream'), tr('End this live stream?'), parent=self.editor.window):
            return
        self.stopping = True
        if hasattr(self, 'stop_button'):
            self.stop_button.state(['disabled'])
        self.editor.run(self.session.stop(), self.finished, self.failed)

    def finished(self, _):
        self.editor.window.destroy()
        self.editor.app.status.set(tr('Stream ended.'))
        self.editor.app.load_stories()
