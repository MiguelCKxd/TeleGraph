"""Saved Messages — the account's own timeline, grouped by the source of each forward.

The ordinary chat stays mounted behind the source list, preserving its draft,
selection and scroll position. A profile only constructs a history when its
Saved tab is selected. Neither of these views ever writes to the original chat.
"""
from datetime import datetime
from .action_menus import action_text
import tkinter as tk
from tkinter import font, ttk

from .app_dialogs import popup_menu
from .app_lock import is_locked
from .chat_capabilities import account_premium
from .contact_profile import ProfileRequests
from .i18n import tr
from .preferences import read_json, write_json
from .scrolling import FlowFrame


def identity(app):
    backend = getattr(getattr(app, 'service', None), 'backend', None)
    value = getattr(getattr(backend, 'account_profile', None), 'user_id', None)
    return value if type(value) is int and value > 0 else None


def in_saved(app):
    return (getattr(app, 'active', None) is not None and not getattr(app, 'demo', False)
            and app.active == identity(app))


def view_preference(app, value=None):
    """The menu persists a default, independently of temporary title taps."""
    owner = identity(app)
    if owner is None:
        return False
    path = app.service.root / 'saved-views.json'
    views = read_json(path, {})
    key = str(owner)
    if value is not None:
        if value:
            views[key] = True
        else:
            views.pop(key, None)
        write_json(path, views)
    return views.get(key) is True


def source_title(item):
    if item.get('anonymous'):
        return tr('Hidden Author')
    if item.get('self'):
        return tr('My Notes')
    return item.get('name') or tr('Hidden Author')


def move_pinned(rows, peer, step):
    """Only Saved peers participate, in server order, never ordinary dialog pins."""
    pins = [item['id'] for item in rows if item['pinned']]
    if peer not in pins:
        return None
    before = pins.index(peer)
    after = before + step
    if not 0 <= after < len(pins):
        return None
    pins[before], pins[after] = pins[after], pins[before]
    return pins


def merge_page(previous, page):
    """Deduplicate overlapping cursors without moving already displayed rows."""
    by_id = {row['id']: row for row in previous}
    for item in page:
        row = dict(item)
        if 'message' in row:
            row['id'] = row['message'].id
        by_id[row['id']] = row
    return list(by_id.values())


def active_browser(app):
    browser = getattr(app, '_saved_browser', None)
    return browser if browser and browser.valid() else None


def leave_browser(app):
    browser = getattr(app, '_saved_browser', None)
    if browser is not None:
        browser.destroy()
        if in_saved(app) and hasattr(app, 'acknowledge_visible'):
            from .read_visibility import schedule
            schedule(app)


def tag_titles(app, message):
    """Reuse the active account's titles for both native Text and bubble rows."""
    tags = getattr(message, 'saved_tags', ())
    if not tags or not in_saved(app):
        return {}
    labels = getattr(app, '_saved_labels', {})
    return {str(value): labels.get(str(value), '') for value in tags}


def insert_tags(app, message):
    labels = tag_titles(app, message)
    if labels:
        line = '  '.join((('◇' if value.isdecimal() else value) + ' ' + label).rstrip()
                         for value, label in labels.items())
        app.history.insert('end', app.text_display(line, True) + '\n', 'sender')


def sync_titles(app):
    """A single lazy catalogue read per revision, never one per message."""
    if not account_premium(app):
        app._saved_labels = {}
        app._saved_label_version = None
        return
    backend = app.service.backend
    revision = getattr(backend, '_saved_revision', 0)
    if getattr(app, '_saved_label_version', None) == revision:
        return
    if not any(getattr(m, 'saved_tags', ()) for m in getattr(app, 'messages', ())):
        return
    app._saved_label_version = revision
    requests = app._saved_label_requests
    from .saved_dialogs import saved_tags

    def loaded(data):
        if not in_saved(app) or not account_premium(app) or is_locked(app):
            return
        names = {str(r['value']): r['title'] for r in data['tags']}
        if names != app._saved_labels:
            app._saved_labels = names
            app.request_message_render(False)

    requests.submit('titles', saved_tags(backend), loaded)


def sync_browser(app, *, reveal=False):
    """Called on redraw. A redraw within a chat never re-applies its default."""
    browser = getattr(app, '_saved_browser', None)
    if browser and (reveal or not browser.valid()):
        browser.destroy()
    for view in tuple(getattr(app, '_saved_views', ())):
        if not view.requests.valid() or (hasattr(view, 'browser') and not view.valid()):
            view.destroy()
    scope = (app.ui_account, app.active, app.service.backend, app.chat_conversation) if in_saved(app) else None
    if scope != getattr(app, '_saved_scope', None):
        previous = getattr(app, '_saved_label_requests', None)
        if previous is not None:
            previous.close()
        app._saved_scope = scope
        app._saved_labels = {}
        app._saved_label_version = app._saved_label_requests = None
        if scope is not None:
            app.title.set(tr('Saved Messages'))
            app._saved_label_requests = ProfileRequests(app, app.chat_conversation, app.ui_account, app.service.backend)
            if not reveal and view_preference(app):
                show_browser(app)
    if scope is not None and not is_locked(app):
        sync_titles(app)


def show_browser(app, *, search=False):
    if not in_saved(app) or is_locked(app):
        return
    browser = active_browser(app)
    if not browser:
        from .desktop_chat_search import close_search
        close_search(app)
        browser = SavedBrowser(app, app.chat_conversation, main=True)
        app._saved_browser = browser
    if search:
        browser.search()


def set_default(app, chats, scope):
    if not in_saved(app) or scope != (app.ui_account, app.active, app.service.backend):
        return
    try:
        view_preference(app, chats)
    except OSError as exc:
        app.show_error(exc)
        return
    if chats:
        show_browser(app)
    else:
        leave_browser(app)


def menu_entries(app):
    if not in_saved(app):
        return []
    scope = app.ui_account, app.active, app.service.backend
    default = view_preference(app)
    return [(action_text('as_chats' if chats else 'as_messages', ('✓ ' if chats == default else '') + tr(label)),
             lambda to_chats=chats: set_default(app, to_chats, scope))
            for label, chats in [('View as messages', False), ('View as chats', True)]]


def title_clicked(app):
    if not in_saved(app):
        app.show_contact_profile()
    elif active_browser(app):
        leave_browser(app)
    else:
        show_browser(app)


def changed(app, account, kind, payload):
    if account != app.ui_account:
        return
    online = kind == 'connection' and payload == 'online'
    if (kind == 'saved_changed' or online) and getattr(app, '_saved_scope', None) and in_saved(app):
        if online:
            app._saved_label_version = None
        app.request_message_render(False)
    if not getattr(app, '_saved_views', None):
        return
    if kind in ('message', 'edit', 'reaction', 'delete'):
        peer = payload[0]
        if peer != identity(app) and not (kind == 'delete' and peer is None):
            return
    elif kind not in ('saved_changed', 'premium') and not online:
        return
    for view in tuple(app._saved_views):
        if view.valid():
            view.invalidate(kind, payload)


def tag_message(app, message, scope):
    if not in_saved(app) or scope != (app.ui_account, app.active, app.service.backend):
        return
    if not account_premium(app) or app.busy or is_locked(app):
        return
    from .desktop_saved_tags import TagEditor
    TagEditor(app, message=message)


class SavedBrowser:
    """One bounded page request at a time, independent of global chat loading."""

    def __init__(self, app, host, *, main=False, peer=None, window=None):
        self.app, self.main, self.window = app, main, window
        self.backend, self.account, self.me = app.service.backend, app.ui_account, identity(app)
        self.peer = peer
        self.source = None
        self.rows, self.filters, self.tag_names = [], [], {}
        self.label_version = None
        self.cursor = self.timer = self.change_job = None
        self.loading = self.writing = False
        self.dirty = True
        self.cached_dialogs = None
        self.frame = ttk.Frame(host, padding=(2, 4))
        self.frame.flow_hidden = main
        self.requests = ProfileRequests(app, self.frame, self.account, self.backend)
        self.frame.bind('<Destroy>', self._destroyed, add='+')
        self.frame.bind('<Map>', self._mapped, add='+')
        app.__dict__.setdefault('_saved_views', []).append(self)
        self.query = tk.StringVar(master=self.frame)
        self.status = tk.StringVar(master=self.frame)
        self.back_row = ttk.Frame(self.frame)
        self.back_button = ttk.Button(self.back_row, text='←', width=3, command=self.back)
        self.back_button.pack(side='left')
        self.heading = ttk.Label(self.back_row, anchor='w', width=1)
        self.heading.pack(side='left', fill='x', expand=True, padx=4)
        self.search_row = ttk.Frame(self.frame)
        self.search_row.pack(fill='x', pady=(0, 4))
        self.entry = ttk.Entry(self.search_row, textvariable=self.query, width=8)
        self.entry.pack(side='left', fill='x', expand=True)
        self.tags_button = ttk.Button(self.search_row, text=tr('Tags'), command=self.tag_filter)
        self.clear = ttk.Button(self.search_row, text='×', width=3, command=self.reset_filters)
        ttk.Button(self.search_row, text=tr('Search'), command=self.start_search).pack(side='right')
        self.entry.bind('<Return>', lambda _: self.start_search() or 'break')
        self.entry.bind('<Escape>', lambda _: self.back() or 'break')
        self.query_trace = self.query.trace_add('write', self.typed)
        controls = self.controls = FlowFrame(self.frame)
        controls.pack(side='bottom', fill='x', pady=(4, 0))
        self.open_button = ttk.Button(controls, text=tr('Open'), command=self.open)
        self.action_button = ttk.Button(controls, text='⋯', width=3, command=self.context)
        self.more = ttk.Button(controls, text=tr('More'), command=lambda: self.load(more=True))
        ttk.Button(controls, text=tr('Actualizar'), command=self.load)
        if self.me:
            from .desktop_cloud import title
            ttk.Button(controls, text=title('calendar'), command=self.calendar)
        ttk.Label(self.frame, textvariable=self.status, style='Muted.TLabel', width=1).pack(side='bottom', fill='x')
        style = ttk.Style(self.frame)
        family = style.lookup('Treeview', 'font') or 'TkDefaultFont'
        line = font.Font(root=self.frame, font=family).metrics('linespace')
        style.configure('Saved.Treeview', rowheight=2 * line + 12)
        tree = self.tree = ttk.Treeview(self.frame, show='tree', height=4, selectmode='browse',
                                        columns=('date', 'actions'), style='Saved.Treeview')
        tree.column('#0', width=184, minwidth=40)
        tree.column('date', width=86, anchor='e', stretch=False)
        tree.column('actions', width=32, anchor='center', stretch=False)
        self.scroll = ttk.Scrollbar(self.frame, command=tree.yview)
        self.scroll.pack(side='right', fill='y')
        tree.configure(yscrollcommand=self.scroll.set)
        tree.pack(fill='both', expand=True)
        self.frame._scroll_target = tree
        tree.bind('<Return>', self.open)
        tree.bind('<Escape>', lambda _: self.back() or 'break')
        tree.bind('<ButtonRelease-1>', self.clicked)
        tree.bind('<Button-3>', self.context)
        if tree.tk.call('tk', 'windowingsystem') == 'aqua':
            tree.bind('<Button-2>', self.context)
            tree.bind('<Control-Button-1>', self.context)
        tree.bind('<Shift-F10>', self.context)
        tree.bind('<Alt-Up>', lambda _: self.move(-1) or 'break')
        tree.bind('<Alt-Down>', lambda _: self.move(1) or 'break')
        tree.bind('<<TreeviewSelect>>', lambda _: self.buttons())
        self.buttons()
        if main:
            self._header = app.header_details
            self._fit_binding = self._header.bind('<Configure>', self.fit, add='+')
            self.fit()
            self.frame.lift()
            self.tree.focus_set()
        else:
            self.frame.pack(fill='both', expand=True)
        from .themes import apply_widget
        apply_widget(self.frame)

    def valid(self):
        try:
            return (self.requests.valid() and not getattr(self.app, 'closed', False)
                    and not getattr(self.app, 'closing', False) and not is_locked(self.app)
                    and (not self.main or self.app.active == self.me))
        except tk.TclError:
            return False

    def calendar(self):
        if self.valid() and self.me:
            from .desktop_cloud import show
            source = {'saved_peer': self.peer} if self.peer else {}
            show(self.app, 'calendar', self.me, initial=source)

    def fit(self, _=None):
        top = self._header.winfo_y() + self._header.winfo_height()
        self.frame.place(x=0, y=top, relwidth=1, relheight=1, height=-top)

    def _destroyed(self, event):
        if event.widget is not self.frame:
            return
        self.cancel('timer')
        self.cancel('change_job')
        self.query.trace_remove('write', self.query_trace)
        self.requests.close()
        from .image_tools import release_variables
        release_variables([self.query, self.status])
        if self in self.app._saved_views:
            self.app._saved_views.remove(self)
        for view in tuple(self.app._saved_views):
            if getattr(view, 'browser', None) is self:
                view.destroy()
        if self.main:
            if self._header.winfo_exists():
                from .ui_work import unbind_one
                unbind_one(self._header, '<Configure>', self._fit_binding)
            if getattr(self.app, '_saved_browser', None) is self:
                self.app._saved_browser = None

    def destroy(self):
        if self.frame.winfo_exists():
            self.frame.destroy()

    def cancel(self, key):
        timer = getattr(self, key)
        if timer is not None:
            self.frame.after_cancel(timer)
            setattr(self, key, None)

    def _mapped(self, _=None):
        if self.valid() and self.dirty:
            self.load()

    def invalidate(self, kind=None, payload=None):
        self.dirty = True
        self.cached_dialogs = None
        # Hidden profile tabs refresh once on their next Map, not on every update.
        if self.frame.winfo_viewable() and self.change_job is None and not self.writing:
            self.change_job = self.frame.after(500, self.refresh_if_needed)

    def refresh_if_needed(self):
        self.change_job = None
        if self.valid() and self.dirty and not self.loading and self.timer is None and self.frame.winfo_viewable():
            self.load()

    def is_dialogs(self):
        return self.main and self.peer is None and not self.query.get().strip() and not self.filters

    def buttons(self):
        dialogs = self.is_dialogs()
        self.action_button.flow_hidden = not dialogs and not account_premium(self.app)
        if getattr(self, '_hide_actions', None) != self.action_button.flow_hidden:
            self._hide_actions = self.action_button.flow_hidden
            self.tree.configure(displaycolumns=('date',) if self._hide_actions else ('date', 'actions'))
        self.more.flow_hidden = not self.cursor
        self.more.configure(state='disabled' if self.loading or self.writing else 'normal')
        state = 'normal' if self.tree.selection() and not self.writing else 'disabled'
        self.action_button.configure(state=state)
        self.open_button.configure(state=state)
        self.controls.arrange()
        if self.main:
            if not self.back_row.winfo_manager():
                self.back_row.pack(fill='x', before=self.search_row, pady=(0, 4))
            name = self.source or tr('All saved chats' if dialogs else 'Search saved messages')
            self.heading.configure(text=name)
        if account_premium(self.app):
            self.tags_button.configure(text=tr('Tags') + (f' ({len(self.filters)})' if self.filters else ''))
            if not self.tags_button.winfo_manager():
                self.tags_button.pack(side='right')
        else:
            self.tags_button.pack_forget()
        if self.query.get() or self.filters:
            if not self.clear.winfo_manager():
                self.clear.pack(side='right')
        else:
            self.clear.pack_forget()

    def search(self):
        self.entry.focus_set()
        self.entry.select_range(0, 'end')

    def typed(self, *_):
        self.cancel('timer')
        self.requests.reset()
        self.loading = False
        self.cursor = None
        self.rows = []
        self.tree.delete(*self.tree.get_children())
        self.buttons()
        self.timer = self.frame.after(320, self.load)

    def reset_filters(self):
        self.filters.clear()
        self.query.set('')
        self.load()

    def start_search(self):
        self.search()
        self.load()

    def tag_filter(self):
        if self.valid() and not self.writing:
            from .desktop_saved_tags import TagEditor
            TagEditor(self.app, browser=self)

    def apply_filters(self, values, names):
        if not self.valid():
            return
        self.filters = list(values)
        self.tag_names = names
        self.typed()
        self.load()

    def back(self):
        if self.filters or self.query.get():
            self.reset_filters()
        elif self.main and self.peer is not None:
            self.peer = self.source = None
            if self.cached_dialogs is not None:
                rows, cursor, selection, position = self.cached_dialogs
                self.cached_dialogs = None
                self.requests.reset()
                self.loading = False
                self.rows, self.cursor = rows, cursor
                self.render(selection, position)
            else:
                self.typed()
                self.load()
        elif self.main:
            leave_browser(self.app)

    def load(self, more=False):
        self.cancel('timer')
        self.cancel('change_job')
        if not self.valid() or self.writing or more and (self.loading or not self.cursor):
            return
        if not self.frame.winfo_viewable():
            self.dirty = True
            return
        from . import saved_dialogs as api
        if not account_premium(self.app):
            self.tag_names.clear()
            self.label_version = None
            if self.filters:
                self.filters.clear()
                self.rows, self.cursor, more = [], None, False
                self.tree.delete(*self.tree.get_children())
        dialogs = self.is_dialogs()
        if dialogs:
            operation = api.saved_dialogs(self.backend, self.cursor if more else '')
        else:
            operation = api.saved_history(self.backend, self.peer, self.cursor if more else 0,
                                          self.query.get().strip(), list(self.filters))
        self.loading, self.dirty = True, False
        self.buttons()
        self.status.set(tr('Loading...'))

        def ready(data):
            if not self.valid():
                return
            self.loading = False
            if data.get('me') != self.me:
                self.destroy()
                return
            rows = data['dialogs' if dialogs else 'messages']
            if not dialogs and account_premium(self.app) and any(row['saved_tags'] for row in rows):
                self.load_titles()
            top = int(round(self.tree.yview()[0] * len(self.rows)))
            self.rows = merge_page(self.rows if more else [], rows)
            self.cursor = data['next'] if not more or self.cursor != data['next'] else None
            self.render(self.tree.selection(), top / max(len(self.rows), 1))
            if self.dirty:
                self.invalidate()

        def failed(_):
            self.loading = False
            self.buttons()
            self.status.set(tr('Search failed.'))

        self.requests.submit('rows', operation, ready, failed)

    def load_titles(self):
        revision = getattr(self.backend, '_saved_revision', 0)
        if self.label_version == revision:
            return
        from .saved_dialogs import saved_tags

        def ready(data):
            if self.valid() and not self.is_dialogs() and data['premium'] and account_premium(self.app):
                self.label_version = revision
                self.tag_names = {str(r['value']): r['title'] for r in data['tags']}
                if self.rows:
                    self.render(self.tree.selection(), self.tree.yview()[0])

        self.requests.submit('titles', saved_tags(self.backend), ready)

    def render(self, selection=(), position=0):
        dialogs = self.is_dialogs()
        existing = set(self.tree.get_children())
        wanted = [str(row['id']) for row in self.rows]
        removed = existing.difference(wanted)
        if removed:
            self.tree.delete(*removed)
        for item, row in zip(wanted, self.rows):
            if dialogs:
                name = source_title(row)
                first = ('📌 ' if row['pinned'] else '') + name
                second = row.get('preview') or ''
                stamp = row.get('date')
                date = datetime.fromtimestamp(stamp).strftime('%x') if stamp else ''
            else:
                message = row['message']
                first = message.raw_text or message.text or message.filename or message.media_kind
                labels = [(('◇' if str(value).isdecimal() else str(value)) + ' ' +
                           self.tag_names.get(str(value), '')).rstrip() for value in row['saved_tags']]
                second = '  '.join(labels) or (message.filename or message.sender or '')
                date = message.date.astimezone().strftime('%x') if message.date else message.time
            value = '\n'.join(self.app.text_display((text or '')[:256], True) for text in (first, second))
            options = dict(text=value, values=(date, '⋯'))
            if item in existing:
                self.tree.item(item, **options)
            else:
                self.tree.insert('', 'end', iid=item, **options)
        if wanted:
            self.tree.set_children('', *wanted)
        if selection and self.tree.exists(selection[0]):
            self.tree.selection_set(selection[0])
            self.tree.focus(selection[0])
        self.tree.yview_moveto(position)
        if self.rows:
            self.status.set(str(len(self.rows)))
        elif self.query.get().strip() or self.filters:
            self.status.set(tr('No results'))
        else:
            self.status.set(tr('No messages saved from this chat.' if self.peer else 'No saved messages yet.'))
        self.buttons()

    def selected(self):
        selection = self.tree.selection()
        if not selection:
            return None
        return next((row for row in self.rows if str(row['id']) == selection[0]), None)

    def clicked(self, event):
        if event.state & 4 and self.tree.tk.call('tk', 'windowingsystem') == 'aqua':
            return
        item = self.tree.identify_row(event.y)
        if item and not self.writing and self.tree.selection() == (item,):
            if self.tree.identify_column(event.x) == '#2':
                return self.context(event)
            self.open()

    def open(self, event=None):
        if not self.valid() or self.writing or self.app.busy:
            return
        row = self.selected()
        if row is None:
            return
        if self.is_dialogs():
            self.cached_dialogs = self.rows, self.cursor, self.tree.selection(), self.tree.yview()[0]
            self.peer, self.source = row['id'], source_title(row)
            self.rows, self.cursor = [], None
            self.tree.delete(*self.tree.get_children())
            self.load()
        else:
            if self.window:
                self.window.destroy()
            leave_browser(self.app)
            self.app.jump_message(row['id'], self.me)
        return 'break'

    def context(self, event=None):
        if not self.valid() or self.writing:
            return
        if event is not None and event.type in (tk.EventType.ButtonPress, tk.EventType.ButtonRelease):
            item = self.tree.identify_row(event.y)
            if not item:
                return
            self.tree.selection_set(item)
        row = self.selected()
        if not row:
            return
        if not self.is_dialogs():
            if account_premium(self.app) and not row['message'].service:
                from .desktop_saved_tags import TagEditor
                TagEditor(self.app, browser=self, message=row['message'], initial=row)
        else:
            entries = [(tr('Open'), self.open),
                       (tr('Unpin chat' if row['pinned'] else 'Pin chat'), lambda: self.pin(row))]
            if row['pinned']:
                for direction, label in [(-1, 'Move up'), (1, 'Move down')]:
                    if move_pinned(self.rows, row['id'], direction):
                        entries.append((tr(label), lambda step=direction: self.move(step)))
            popup_menu(self.frame, entries, event=event, anchor=None if event else self.action_button)
        return 'break'

    def pin(self, row):
        if self.valid() and self.is_dialogs() and not self.writing and row in self.rows:
            from .saved_dialogs import saved_pin
            self.write(saved_pin(self.backend, row['id'], not row['pinned']))

    def move(self, step):
        if self.valid() and self.is_dialogs() and not self.writing:
            row = self.selected()
            order = move_pinned(self.rows, row['id'], step) if row else None
            if order:
                from .saved_dialogs import saved_order
                self.write(saved_order(self.backend, order))
        return 'break'

    def write(self, operation):
        self.writing = True
        self.requests.reset()
        self.loading = False
        self.status.set(tr('Saving...'))
        self.buttons()

        def finished(error=None):
            if self.valid():
                self.writing = False
                self.load()
                if error is not None:
                    self.app.show_error(error)

        # A submitted write belongs to its original account even if the pane closes.
        self.app.worker.submit(operation, lambda _: finished(), finished)
