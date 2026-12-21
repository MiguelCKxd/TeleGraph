"""The same tag catalogue edits one message or filters a saved history."""
import asyncio
import tkinter as tk
from tkinter import ttk

from .app_dialogs import simpledialog
from .app_lock import is_locked
from .chat_capabilities import account_premium
from .contact_profile import ProfileRequests
from .desktop_saved import identity
from .i18n import tr
from .scrolling import FlowFrame


def catalogue(data, selected, editing):
    """Keep selected but now unused tags removable; only the editor needs suggestions."""
    result = {str(r['value']): (r.get('title') or '', r['count']) for r in data['tags']}
    for value in selected:
        result.setdefault(str(value), ('', 0))
    if editing:
        for value in data['defaults']:
            result.setdefault(str(value), ('', 0))
    return result


class TagEditor:
    def __init__(self, app, *, browser=None, message=None, initial=None):
        self.app, self.browser, self.message = app, browser, message
        self.backend, self.account, self.me = app.service.backend, app.ui_account, identity(app)
        self.peer = browser.peer if browser else None
        self.selected = list(browser.filters) if message is None else []
        self.labels = {}
        self.photos = {}
        self.writing = False
        self.loaded = False
        self.dirty = False
        self.job = None
        self.confirmed = None
        self.window, self.frame = app.dialog('Tag message' if message else 'Filter by tags', '450x470')
        self.requests = ProfileRequests(app, self.window, self.account, self.backend)
        self.window.bind('<Destroy>', self.closed, add='+')
        app.__dict__.setdefault('_saved_views', []).append(self)
        self.status = tk.StringVar(master=self.window, value=tr('Loading...'))
        ttk.Label(self.frame, textvariable=self.status, wraplength=290).pack(fill='x', pady=(0, 6))
        buttons = FlowFrame(self.frame)
        buttons.pack(side='bottom', fill='x', pady=4)
        if message:
            self.action = ttk.Button(buttons, text=tr('Choose emoji'), command=self.pick)
        else:
            self.action = ttk.Button(buttons, text=tr('Search'), command=self.apply)
            ttk.Button(buttons, text=tr('Clear filters'), command=self.clear)
        self.rename = ttk.Button(buttons, text=tr('Edit tag name'), command=self.rename_selected)
        ttk.Button(buttons, text=tr('Close'), command=self.window.destroy)
        self.tree = ttk.Treeview(self.frame, show='tree', height=10, selectmode='browse',
                                 columns=('count', 'edit'))
        self.tree.column('#0', width=165, minwidth=80)
        self.tree.column('count', width=60, stretch=False, anchor='e')
        self.tree.column('edit', width=36, stretch=False, anchor='center')
        self.scroll = ttk.Scrollbar(self.frame, command=self.tree.yview)
        self.scroll.pack(side='right', fill='y')
        self.tree.configure(yscrollcommand=self.scrolled)
        self.tree.pack(fill='both', expand=True)
        self.tree.bind('<Map>', lambda _: self.scrolled(*self.tree.yview()))
        self.tree.bind('<ButtonRelease-1>', self.toggle)
        self.tree.bind('<Return>', self.toggle)
        self.tree.bind('<space>', self.toggle)
        self.tree.bind('<F2>', lambda _: self.rename_selected() or 'break')
        self.tree.bind('<<TreeviewSelect>>', lambda _: self.buttons())
        self.buttons()
        self.refresh(initial)

    def valid(self):
        try:
            return (self.requests.valid() and not is_locked(self.app)
                    and (self.browser.valid() and self.browser.peer == self.peer
                         if self.browser else self.app.active == self.me))
        except tk.TclError:
            return False

    def destroy(self):
        if self.window.winfo_exists():
            self.window.destroy()

    def closed(self, event):
        if event.widget is self.window:
            if self.job is not None:
                self.window.after_cancel(self.job)
            self.requests.close()
            if self in self.app._saved_views:
                self.app._saved_views.remove(self)

    def invalidate(self, kind=None, payload=None):
        # The edit event carries the exact post-write copy. It can arrive before
        # or after the write callback. Do not fetch or reconstruct its reactions.
        if self.message is not None and kind:
            if kind == 'edit' and payload[1].id == self.message.id:
                item = payload[1]
                self.confirmed = dict(saved_tags=item.saved_tags, legacy_reactions=item.legacy_reactions)
            elif kind in ('saved_changed', 'connection', 'reaction', 'delete'):
                self.confirmed = None
        if not account_premium(self.app):
            self.window.destroy()
        elif self.job is None and not self.writing:
            self.job = self.window.after(450, self.refresh)
        else:
            self.dirty = True

    def refresh(self, initial=None):
        self.job = None
        self.dirty = False
        if initial is None:
            initial, self.confirmed = self.confirmed, None
        if not self.valid() or not account_premium(self.app):
            self.window.destroy()
            return
        from . import saved_dialogs as api

        async def read():
            tags = api.saved_tags(self.backend, self.peer if self.message is None else None)
            if self.message is None or initial is not None:
                return await tags, initial
            return await asyncio.gather(tags, api.saved_message_tags(self.backend, self.message.id))

        def ready(result):
            if not self.valid():
                self.window.destroy()
                return
            data, current = result
            if not data['premium']:
                self.window.destroy()
                return
            if current is not None:
                if current['legacy_reactions']:
                    self.status.set(tr('This message has older reactions. Remove them first to use tags.'))
                    self.loaded = False
                    self.buttons()
                    return
                self.selected = list(map(str, current['saved_tags']))
            self.labels = catalogue(data, self.selected, self.message is not None)
            self.loaded = True
            self.render()

        self.requests.submit('tags', read(), ready, lambda _: self.status.set(tr('Search failed.')))

    def scrolled(self, start, end):
        self.scroll.set(start, end)
        # Custom emoji only request artwork when visible. Preserve the native
        # row command instead of opening the sticker pack over the tag picker.
        if not self.valid() or not self.tree.winfo_viewable():
            return
        from .ui_work import visible_tree_rows
        for value in visible_tree_rows(self.tree, overscan=2):
            if not value.isascii() or not value.isdecimal() or value in self.photos:
                continue
            self.photos[value] = None
            self.custom_art(value)

    def custom_art(self, value):
        def valid():
            return self.valid() and self.tree.exists(value)

        def loaded(path):
            if path and valid():
                self.app.request_photo(path, (20, 20), painted, owner=self.tree, valid=valid,
                                       tint=self.app.emoji_tint(int(value), self.account), enabled=False)

        def painted(photo):
            if valid() and photo:
                self.photos[value] = photo
                self.tree.item(value, image=photo, text=self.label(value))

        self.app.emoji_art(int(value), self.account, self.backend, loaded, valid=valid)

    def label(self, value):
        name = self.labels[value][0]
        if value.isascii() and value.isdecimal():
            value_text = '' if self.photos.get(value) else '◇'
        else:
            value_text = value
        return ('✓  ' if value in self.selected else '    ') + value_text + '  ' + name

    def render(self):
        selection = self.tree.selection()
        pos = self.tree.yview()[0]
        self.tree.delete(*self.tree.get_children())
        for value, (title, count) in self.labels.items():
            self.tree.insert('', 'end', iid=value, text=self.label(value), image=self.photos.get(value) or '',
                             values=(count or '', '✎'))
        if selection and self.tree.exists(selection[0]):
            self.tree.selection_set(selection[0])
            self.tree.focus(selection[0])
        self.tree.yview_moveto(pos)
        self.status.set((tr('Tags') + ' · ' + str(len(self.selected))) if self.labels else tr('No tags yet.'))
        self.buttons()

    def buttons(self):
        enabled = self.loaded and not self.writing
        self.action.configure(state='normal' if enabled else 'disabled')
        self.rename.configure(state='normal' if enabled and self.tree.selection() else 'disabled')

    def clear(self):
        if self.valid() and not self.writing and self.loaded:
            self.selected.clear()
            self.render()

    def apply(self):
        if self.valid() and self.loaded and not self.writing and account_premium(self.app):
            self.browser.apply_filters(self.selected, {k: v[0] for k, v in self.labels.items()})
            self.window.destroy()

    def pick(self):
        if self.valid() and not self.writing:
            self.app.reaction_picker(choose_tag=self.choose, tag_parent=self.window)

    def toggle(self, event):
        if event.type == tk.EventType.ButtonRelease:
            item = self.tree.identify_row(event.y)
            if not item or self.tree.selection() != (item,):
                return
            if self.tree.identify_column(event.x) == '#2':
                self.rename_selected()
                return 'break'
        selection = self.tree.selection()
        if selection:
            self.choose(selection[0])
        return 'break'

    def choose(self, value):
        if not self.valid() or not self.loaded or self.writing or not account_premium(self.app):
            return
        value = str(value)
        enabled = value not in self.selected
        if self.message is None:
            if enabled:
                self.selected.append(value)
            else:
                self.selected.remove(value)
            self.render()
            return
        from .saved_dialogs import saved_tag

        def updated(result):
            before = set(self.selected)
            self.selected = list(map(str, result['saved_tags']))
            for tag in before | set(self.selected):
                title, count = self.labels.get(tag, ('', 0))
                delta = int(tag in self.selected) - int(tag in before)
                self.labels[tag] = (title, max(0, count + delta))
            if self.browser:
                for row in self.browser.rows:
                    if row['id'] == self.message.id and 'message' in row:
                        row['saved_tags'] = self.selected
            self.render()

        self.write(saved_tag(self.backend, self.message.id, value, enabled), updated)

    def rename_selected(self):
        selection = self.tree.selection()
        if not self.valid() or not self.loaded or self.writing or not selection or not account_premium(self.app):
            return
        value = selection[0]
        title, count = self.labels[value]
        new = simpledialog.askstring(tr('Edit tag name'), tr('Tag name'), initialvalue=title, parent=self.window)
        if new is None or not self.valid() or title == new.strip():
            return
        title = new.strip()
        if len(title) > 12:
            self.status.set(tr('Tag names can have up to 12 characters.'))
            return
        from .saved_dialogs import saved_tag_title

        def renamed(_):
            self.labels[value] = (title, count)
            if self.app.active == self.me:
                self.app.__dict__.setdefault('_saved_labels', {})[value] = title
                self.app.request_message_render(False)
            if self.browser:
                self.browser.tag_names[value] = title
            self.render()

        self.write(saved_tag_title(self.backend, value, title), renamed)

    def write(self, operation, done):
        self.writing = True
        self.requests.reset()
        if self.job is not None:
            self.window.after_cancel(self.job)
            self.job = None
        self.buttons()
        self.status.set(tr('Saving...'))

        def finished(data=None, error=None):
            if not self.valid():
                return
            if error is not None:
                self.status.set(tr('Could not save changes.'))
                self.app.show_error(error)
            else:
                done(data)
            self.writing = False
            self.buttons()
            if self.dirty:
                self.invalidate()

        self.app.worker.submit(operation, lambda result: finished(result), lambda exc: finished(error=exc))
