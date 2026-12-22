"""Desktop interface for forum topics and channel discussions (3.3).

The Telegram work lives in the shared core (forum_topics.py). This module only
presents it, following the published contract:
``forum_topics``, ``forum_topic``, ``forum_create``, ``forum_edit``,
``forum_pin``, ``forum_delete`` and ``linked_discussion`` on the backend of
one account, and ``on_change('forum_topics', (peer, topic_id_or_None))``.
Topic conversations open in ``LinkedChatWindow`` in topic mode.

3.5: in a window with a chat list, a forum shows its topics in the
conversation area (``ForumPane``) and a topic opens there too, with its
composer. A separate window opens only when the user asks for one.
"""
from collections import OrderedDict
import tkinter as tk
from tkinter import ttk

from .i18n import tr
from .interface_layout import caption
from .contact_profile import ProfileRequests

GENERAL = 1
SEARCH_DELAY_MS = 300
# The core reports every new forum message; one reload covers a burst.
CHANGE_DELAY_MS = 1500


def cancel_topic_timers(view):
    for name in ('_search_job', '_change_job'):
        job = getattr(view, name, None)
        if job is not None:
            try:
                view.window.after_cancel(job)
            except tk.TclError:
                pass
        setattr(view, name, None)


def topic_label(row):
    """One list line: state marks, title and unread count."""
    marks = ''.join(mark for flag, mark in (('pinned', '📌'), ('closed', '🔒'), ('hidden', '🙈')) if row.get(flag))
    title = row.get('title') or (caption('General', 'General') if row.get('id') == GENERAL else '#' + str(row.get('id')))
    unread = row.get('unread_count') or 0
    new_reactions = row.get('unread_reactions') or 0
    votes = row.get('unread_poll_votes') or 0
    mentions = row.get('mentions') or 0
    badge = ' '.join(s for s in (str(unread) if unread else '', f'♡{new_reactions}' if new_reactions else '',
                                 f'@{mentions}' if mentions else '',
                                 f'☑{votes}' if votes else '') if s)
    if row.get('has_draft') or row.get('draft'):
        title += ' · ' + tr('Draft')
        preview = ' '.join((row.get('draft') or '').split())[:65]
        if preview:
            title += ' · ' + preview
    return (marks + ' ' if marks else '') + title, badge


def sort_topics(rows):
    """Pinned first (server order kept), then the rest in server order."""
    rows = list(rows)
    return [row for row in rows if row.get('pinned')] + [row for row in rows if not row.get('pinned')]


def topic_actions(row):
    """[(label, action_name, value)] the user may run on a topic, by can_* rights."""
    actions = []
    if row.get('can_edit'):
        actions.append((caption('Rename topic', 'Renombrar tema'), 'rename', None))
        actions.append((caption('Reopen topic', 'Reabrir tema') if row.get('closed') else caption('Close topic', 'Cerrar tema'),
                        'closed', not row.get('closed')))
    if row.get('can_hide') and row.get('id') == GENERAL:
        actions.append((caption('Show General', 'Mostrar General') if row.get('hidden') else caption('Hide General', 'Ocultar General'),
                        'hidden', not row.get('hidden')))
    if row.get('can_pin'):
        actions.append((caption('Unpin topic', 'Desfijar tema') if row.get('pinned') else caption('Pin topic', 'Fijar tema'),
                        'pinned', not row.get('pinned')))
    if row.get('can_delete') and row.get('id') != GENERAL:
        actions.append((caption('Delete topic', 'Borrar tema'), 'delete', None))
    return actions


class TopicBrowser:
    """The topics of one forum group, for one account.

    In its own window, or (3.5) inside ``host``, a frame the caller owns.
    """

    def __init__(self, app, account, peer, title, host=None):
        self.app, self.account, self.peer = app, account, peer
        self.backend = app.service.backend
        self.rows, self.cursor, self.can_create = [], None, False
        self.loading = False
        self.serial = 0
        self._search_job = None
        self._change_job = None
        self.embedded = host is not None
        if self.embedded:
            self.window = frame = host
        else:
            self.window, frame = app.dialog(caption('Topics', 'Temas') + ' · ' + title, '520x560')
        self.requests = ProfileRequests(app, self.window, account, self.backend)
        self.window.bind('<Destroy>', lambda event: self.forget() if event.widget is self.window else None, add='+')
        if not self.embedded:
            self.window.protocol('WM_DELETE_WINDOW', self.close)
            from .back_gesture import install as install_back
            install_back(self.window, self.close)
            top = ttk.Frame(frame)
            top.pack(fill='x')
            ttk.Label(top, text=title, style='Title.TLabel').pack(side='left')
        from .desktop_cloud import direct_button
        direct_button(frame, app, 'forum_view', peer, valid=self.valid).pack(fill='x', pady=(3, 0))
        self.query = tk.StringVar(master=self.window)
        search = ttk.Frame(frame)
        search.pack(fill='x', pady=(8, 4))
        ttk.Label(search, text=caption('Search topics', 'Buscar temas'), style='Muted.TLabel').pack(anchor='w')
        self.query.entry = ttk.Entry(search, textvariable=self.query)
        self.query.entry.pack(fill='x')
        self.query.trace_add('write', lambda *_: self.schedule_search())
        self.tree = ttk.Treeview(frame, columns=('unread',), show='tree', selectmode='browse', height=14)
        self.tree.column('#0', stretch=True, width=380 if not self.embedded else 200, minwidth=120)
        self.tree.column('unread', width=60, anchor='e', stretch=False)
        self.tree.pack(fill='both', expand=True, pady=4)
        self.tree.bind('<Double-Button-1>', lambda _: self.open_selected())
        self.tree.bind('<Return>', lambda _: self.open_selected())
        self.tree.bind('<Button-2>' if self.app.root.tk.call('tk', 'windowingsystem') == 'aqua' else '<Button-3>', self.context)
        self.status = tk.StringVar(master=self.window)
        ttk.Label(frame, textvariable=self.status, style='Muted.TLabel').pack(fill='x')
        buttons = ttk.Frame(frame)
        buttons.pack(fill='x', pady=4)
        ttk.Button(buttons, text=tr('Abrir chat'), command=self.open_selected).pack(side='left')
        self.more_button = ttk.Button(buttons, text=caption('More topics', 'Más temas'), command=lambda: self.load(more=True))
        self.create_button = ttk.Button(buttons, text=caption('New topic', 'Nuevo tema'), command=self.create)
        ttk.Button(buttons, text=tr('Actualizar'), command=self.load).pack(side='right')
        app.__dict__.setdefault('_topic_browsers', []).append(self)
        self.load()

    # -- lifetime ----------------------------------------------------------------------
    def valid(self):
        try:
            alive = bool(self.window.winfo_exists())
        except tk.TclError:
            alive = False
        return alive and self.app.ui_account == self.account and self.app.service.backend is self.backend

    def forget(self):
        cancel_topic_timers(self)
        self.requests.close()
        browsers = getattr(self.app, '_topic_browsers', [])
        if self in browsers:
            browsers.remove(self)

    def close(self):
        self.forget()
        try:
            self.window.destroy()
        except tk.TclError:
            pass

    def change(self, account, kind, payload):
        """Topic changes from Telegram refresh this group's list."""
        if kind != 'forum_topics' or account != self.account or not self.valid():
            return
        try:
            peer = payload[0]
        except (TypeError, IndexError):
            return
        if peer == self.peer and self._change_job is None:
            self._change_job = self.window.after(CHANGE_DELAY_MS, self.changed_reload)

    def changed_reload(self):
        self._change_job = None
        if self.valid():
            self.load()

    # -- loading ---------------------------------------------------------------------
    def schedule_search(self):
        if self._search_job is not None:
            self.window.after_cancel(self._search_job)
        self._search_job = self.window.after(SEARCH_DELAY_MS, self.load)

    def load(self, more=False):
        if not self.valid() or (more and not self.cursor):
            return
        cancel_topic_timers(self)
        self.serial += 1
        serial, query = self.serial, self.query.get().strip()
        cursor = self.cursor if more else None
        self.status.set(tr('Loading...'))

        def loaded(result):
            if serial != self.serial or not self.valid():
                return
            rows = [dict(row) for row in result.get('topics') or ()]
            self.rows = merge_topics(self.rows, rows) if more else merge_topics([], rows)
            self.cursor = result.get('next_cursor')
            self.can_create = bool(result.get('can_create'))
            self.status.set('' if self.rows else caption('No topics found', 'No hay temas'))
            self.render()

        def failed(error):
            if serial != self.serial or not self.valid():
                return
            from .auth import error_message
            self.status.set(error_message(error))
        self.requests.submit('topics', self.backend.forum_topics(self.peer, query, cursor), loaded, failed)

    def render(self):
        from .desktop_topic_drafts import set_preview
        store = getattr(getattr(self.app, 'draft_manager', None), 'store', None)
        selected = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        badges = []
        for row in sort_topics(self.rows):
            if store:
                # Pinning or renaming also replaces rows with fresh server metadata.
                draft = store.get(f"topic:{self.account}:{row['id']}", self.peer)
                if draft:
                    set_preview(row, draft)
            text, unread = topic_label(row)
            if unread:
                badges.append(unread)
            self.tree.insert('', 'end', iid=str(row['id']), text=text, values=(unread,))
        if badges:
            from tkinter import font
            face = font.nametofont('TkDefaultFont', root=self.window)
            self.tree.column('unread', width=max(60, max(map(face.measure, set(badges))) + 12))
        if selected and self.tree.exists(selected[0]):
            self.tree.selection_set(selected[0])
        if self.cursor:
            self.more_button.pack(side='left', padx=4)
        else:
            self.more_button.pack_forget()
        if self.can_create:
            self.create_button.pack(side='left', padx=4)
        else:
            self.create_button.pack_forget()

    def row(self, ident):
        return next((row for row in self.rows if str(row.get('id')) == str(ident)), None)

    def selected(self):
        selection = self.tree.selection()
        return self.row(selection[0]) if selection else None

    # -- actions ---------------------------------------------------------------------
    def open_selected(self):
        row = self.selected()
        if row is not None and self.valid():
            open_topic(self.app, self.account, self.peer, row)

    def context(self, event):
        ident = self.tree.identify_row(event.y)
        if not ident:
            return
        self.tree.selection_set(ident)
        row = self.row(ident)
        entries = [(tr('Abrir chat'), self.open_selected),
                   (tr('Open chat in new window'), lambda r=row: open_topic(self.app, self.account, self.peer, r, window=True))]
        if row.get('mentions'):
            def jump():
                if self.valid():
                    view = open_topic(self.app, self.account, self.peer, row)
                    if view and not view.closed:
                        view.mention_nav.open_first()
            entries.append(('@ ' + caption('Mentions', 'Menciones'), jump))
        for label, action, value in topic_actions(row):
            entries.append((label, lambda a=action, v=value, r=row: self.run(r, a, v)))
        from .app_dialogs import popup_menu
        popup_menu(self.window, entries, event=event)
        return 'break'

    def run(self, row, action, value):
        if not self.valid():
            return
        from .app_dialogs import messagebox, simpledialog
        peer, ident = self.peer, row['id']
        if action == 'rename':
            title = simpledialog.askstring(caption('Rename topic', 'Renombrar tema'), caption('Title', 'Título'),
                                           initialvalue=row.get('title', ''), parent=self.window)
            if not title or not title.strip() or not self.valid():
                return
            operation = self.backend.forum_edit(peer, ident, title=title.strip()[:128])
        elif action == 'delete':
            if not messagebox.askyesno(caption('Delete topic', 'Borrar tema'),
                                       caption('Delete this topic and all its messages for everyone?',
                                               '¿Borrar este tema y todos sus mensajes para todos?'), parent=self.window):
                return
            if not self.valid():
                return
            operation = self.backend.forum_delete(peer, ident)
        elif action == 'pinned':
            operation = self.backend.forum_pin(peer, ident, value)
        else:
            operation = self.backend.forum_edit(peer, ident, **{action: value})

        def done(result):
            if not self.valid():
                return
            if action == 'delete':
                self.rows = [item for item in self.rows if item.get('id') != ident]
            elif isinstance(result, dict):
                self.rows = [result if item.get('id') == ident else item for item in self.rows]
            self.render()

        def failed(error):
            if self.valid():
                self.app.show_error(error)
        self.app.worker.submit(operation, done, failed)

    def create(self):
        if not self.valid() or not self.can_create:
            return
        from .app_dialogs import simpledialog
        title = simpledialog.askstring(caption('New topic', 'Nuevo tema'), caption('Title', 'Título'), parent=self.window)
        if not title or not title.strip() or not self.valid():
            return

        def created(row):
            if not self.valid() or not isinstance(row, dict):
                return
            self.rows = [row] + [item for item in self.rows if item.get('id') != row.get('id')]
            self.render()
            open_topic(self.app, self.account, self.peer, row)

        self.app.worker.submit(self.backend.forum_create(self.peer, title.strip()[:128]), created,
                               lambda error: self.app.show_error(error) if self.valid() else None)


def open_topics(app, peer=None):
    """Show the topic list of a forum chat: in the window (3.5) or its own."""
    peer = app.active if peer is None else peer
    if peer is None or getattr(app, 'demo', False):
        return None
    pane = forum_pane(app)
    if pane is not None:
        return pane.show(peer)
    for browser in getattr(app, '_topic_browsers', ()):
        if browser.peer == peer and browser.account == app.ui_account and browser.valid():
            browser.window.deiconify()
            browser.window.lift()
            return browser
    chat = getattr(app, '_chat_by_id', {}).get(peer)
    return TopicBrowser(app, app.ui_account, peer, getattr(chat, 'name', str(peer)))


def open_topic(app, account, peer, row, message=None, *, window=False):
    """A topic's conversation, optionally at a message.

    3.5: in the window that shows the forum unless ``window`` asks for a
    separate one (or this view cannot host it).
    """
    pane = None if window or account != getattr(app, 'ui_account', None) else forum_pane(app)
    if pane is not None and pane.show(peer) is pane:
        return pane.open_topic(row, message)
    for window in getattr(app, '_chat_windows', ()):
        if (getattr(window, 'topic_id', None) == row.get('id') and window.peer == peer
                and window.account == account and not window.closed and not window.embedded):
            window.window.deiconify()
            window.window.lift()
            if message:
                window.reveal_message(message)
            return window
    from .interface_windows import LinkedChatWindow
    window = LinkedChatWindow(app, account, peer, topic=row, initial_message=message)
    app.__dict__.setdefault('_chat_windows', []).append(window)
    return window


def open_discussion(app, peer=None):
    """A channel's linked discussion group (a forum opens its topics)."""
    peer = app.active if peer is None else peer
    if peer is None or getattr(app, 'demo', False) or app.busy:
        return
    account, backend = app.ui_account, app.service.backend

    def loaded(link):
        if account != app.ui_account or backend is not app.service.backend:
            return
        if not link:
            app.status.set(caption('This channel has no discussion group.', 'Este canal no tiene grupo de debate.'))
            return
        from .backend import Chat
        chat = next((item for item in app.chats if item.id == link['peer']), None)
        if chat is None:
            chat = Chat(link['peer'], link.get('title') or str(link['peer']), kind=link.get('kind', 'group'))
            try:
                chat.forum = bool(link.get('forum'))
            except AttributeError:
                pass
        app.open_resolved(chat)
        if link.get('forum'):
            open_topics(app, link['peer'])

    app.call(backend.linked_discussion(peer), loaded, tr('Loading...'))


def chat_flags(chat):
    """(forum, has_link) for a Chat, tolerant of cores without the fields."""
    return bool(getattr(chat, 'forum', False)), bool(getattr(chat, 'has_link', False))


def reveal_in_context(app, peer, ident, topic_id=None):
    """Gallery "Go to message": open the right place and highlight the message.

    A message of a forum topic other than General opens in its topic window
    (loading its page when it is not loaded); everything else goes through
    the main window's jump, which loads the surrounding history if needed.
    """
    chat = getattr(app, '_chat_by_id', {}).get(peer)
    forum, _ = chat_flags(chat)
    # 3.5: in a window that hosts topics, General messages open in General too.
    if forum and not getattr(app, 'demo', False) and open_in_topic(app, peer, ident, topic_id or GENERAL):
        return
    if forum and topic_id and not getattr(app, 'demo', False):
        account, backend = app.ui_account, app.service.backend

        def loaded(row):
            if account == app.ui_account and backend is app.service.backend and isinstance(row, dict):
                open_topic(app, account, peer, row, message=ident)

        def failed(_):
            # The same scope check as loaded: never jump in another account.
            if account == app.ui_account and backend is app.service.backend:
                app.jump_message(ident, peer)
        app.worker.submit(backend.forum_topic(peer, topic_id), loaded, failed)
        return
    app.jump_message(ident, peer)



# -- 3.3 extension: picking a topic, topic tools, enabling topics ------------------------
def writable_topics(rows):
    """Topics a message can be sent or forwarded to."""
    return [row for row in sort_topics(rows) if row.get('can_send', True) is not False]


def merge_topics(existing, page):
    """Append a page of topics, keeping the first copy of every topic id."""
    seen = {row.get('id') for row in existing}
    merged = list(existing)
    for row in page:
        if row.get('id') not in seen:
            seen.add(row.get('id'))
            merged.append(row)
    return merged


class TopicPicker:
    """Writable topics of a forum, searchable and paged with the core's opaque cursor."""

    def __init__(self, app, account, peer, title, chosen):
        self.app, self.account, self.peer, self.chosen = app, account, peer, chosen
        self.backend = app.service.backend
        self.rows, self.cursor, self.serial, self._search_job = [], None, 0, None
        self.window, frame = app.dialog(caption('Choose a topic', 'Elige un tema') + ' · ' + title, '440x500')
        self.requests = ProfileRequests(app, self.window, account, self.backend)
        self.window.bind('<Destroy>', lambda event: self.closed() if event.widget is self.window else None, add='+')
        self.query = tk.StringVar(master=self.window)
        entry = ttk.Entry(frame, textvariable=self.query)
        entry.pack(fill='x', pady=(0, 4))
        self.query.trace_add('write', lambda *_: self.schedule_search())
        self.listing = tk.Listbox(frame, exportselection=False, height=12)
        self.listing.pack(fill='both', expand=True, pady=4)
        self.status = tk.StringVar(master=self.window, value=tr('Loading...'))
        ttk.Label(frame, textvariable=self.status, style='Muted.TLabel').pack(fill='x')
        buttons = ttk.Frame(frame)
        buttons.pack(fill='x', pady=6)
        self.more_button = ttk.Button(buttons, text=caption('More topics', 'Más temas'), command=lambda: self.load(more=True))
        ttk.Button(buttons, text=tr('Enviar >'), command=self.confirm).pack(side='right')
        self.listing.bind('<Double-Button-1>', self.confirm)
        self.listing.bind('<Return>', self.confirm)
        self.load()

    def valid(self):
        try:
            return (bool(self.window.winfo_exists()) and self.app.ui_account == self.account
                    and self.app.service.backend is self.backend)
        except tk.TclError:
            return False

    def closed(self):
        cancel_topic_timers(self)
        self.requests.close()

    def schedule_search(self):
        if self._search_job is not None:
            self.window.after_cancel(self._search_job)
        self._search_job = self.window.after(SEARCH_DELAY_MS, self.load)

    def load(self, more=False):
        if not self.valid() or (more and not self.cursor):
            return
        cancel_topic_timers(self)
        self.serial += 1
        serial, query = self.serial, self.query.get().strip()
        cursor = self.cursor if more else None
        self.status.set(tr('Loading...'))

        def loaded(result):
            # A late page of an older search, another account or backend changes nothing.
            if serial != self.serial or not self.valid():
                return
            page = writable_topics(result.get('topics') or ())
            self.rows = merge_topics(self.rows, page) if more else merge_topics([], page)
            self.cursor = result.get('next_cursor')
            self.render()

        def failed(error):
            if serial == self.serial and self.valid():
                from .auth import error_message
                self.status.set(error_message(error))
        self.requests.submit('topics', self.backend.forum_topics(self.peer, query, cursor, 100), loaded, failed)

    def render(self):
        self.listing.delete(0, 'end')
        for row in self.rows:
            self.listing.insert('end', topic_label(row)[0])
        self.status.set('' if self.rows or self.cursor else caption('No topic accepts messages.', 'Ningún tema admite mensajes.'))
        if self.cursor:
            self.more_button.pack(side='left')
        else:
            self.more_button.pack_forget()

    def confirm(self, _=None):
        selection = self.listing.curselection()
        if not selection or not self.valid():
            return
        row = self.rows[selection[0]]
        self.window.destroy()
        self.chosen(row)


def choose_topic(app, account, peer, title, chosen):
    """A picker of a forum's writable topics; ``chosen(row)`` on confirm."""
    return TopicPicker(app, account, peer, title, chosen)


def forward_to(app, account, backend, chat, source, ids, done):
    """Forward ``ids`` from ``source`` to ``chat``, asking for the topic in a forum."""
    forum, _ = chat_flags(chat)
    if not forum:
        return False

    def chosen(row):
        if account != app.ui_account or backend is not app.service.backend:
            return
        from .desktop_cloud import direct_sender, refresh_senders
        from .send_as import selection
        def sent(result):
            refresh_senders(app)
            done(result)
        operation = direct_sender(backend, chat.id)(backend.forum_forward, chat.id, row['id'], source, list(ids))
        app.call(operation, sent if selection(backend, chat.id)[0] else done, tr('Enviando...'))
    choose_topic(app, account, chat.id, chat.name, chosen)
    return True


def topic_search(window):
    """Search inside one topic (text, or pinned only); results jump to the message."""
    if not window.topic_id or not window.valid():
        return
    top = tk.Toplevel(window.window)
    top.title(caption('Search in topic', 'Buscar en el tema') + ' · ' + str((window.topic or {}).get('title', '')))
    top.geometry('480x460')
    from .back_gesture import install as install_back
    install_back(top, top.destroy)
    query = tk.StringVar(master=top)
    pinned = tk.BooleanVar(master=top, value=False)
    entry = ttk.Entry(top, textvariable=query)
    entry.pack(fill='x', padx=8, pady=(8, 4))
    ttk.Checkbutton(top, text=caption('Pinned messages only', 'Solo mensajes fijados'), variable=pinned).pack(anchor='w', padx=8)
    listing = tk.Listbox(top, exportselection=False)
    listing.pack(fill='both', expand=True, padx=8, pady=4)
    status = tk.StringVar(master=top)
    from .image_tools import release_variables
    top.bind('<Destroy>', lambda event: release_variables([query, pinned, status])
             if event.widget is top else None, add='+')
    ttk.Label(top, textvariable=status).pack(fill='x', padx=8)
    found = []
    serial = [0]  # only the newest search may fill the list

    def loaded(messages, ticket):
        if ticket != serial[0] or not top.winfo_exists() or not window.valid():
            return
        found[:] = list(messages)
        listing.delete(0, 'end')
        for message in found:
            when = message.date.astimezone().strftime('%Y-%m-%d %H:%M') if getattr(message, 'date', None) else message.time
            listing.insert('end', f'{when} · {message.sender}: ' + (message.raw_text or message.text or '').replace('\n', ' ')[:100])
        status.set('' if found else caption('No results.', 'Sin resultados.'))

    def search(_=None):
        if not window.valid() or not top.winfo_exists():
            return
        status.set(tr('Loading...'))
        serial[0] += 1
        ticket = serial[0]
        window.call(window.backend.forum_search(window.peer, window.topic_id, query.get().strip(), pinned.get()),
                    lambda messages: loaded(messages, ticket),
                    lambda error: status.set(str(error)) if ticket == serial[0] and top.winfo_exists() else None)

    def open_selected(_=None):
        selection = listing.curselection()
        if selection and window.valid():
            window.reveal_message(found[selection[0]].id)
    entry.bind('<Return>', search)
    listing.bind('<Double-Button-1>', open_selected)
    listing.bind('<Return>', open_selected)
    buttons = ttk.Frame(top)
    buttons.pack(fill='x', padx=8, pady=6)
    ttk.Button(buttons, text=tr('Search'), command=search).pack(side='left')
    ttk.Button(buttons, text=tr('Go to message'), command=open_selected).pack(side='left', padx=4)
    entry.focus_set()
    return top


def topic_scheduled(window):
    """Scheduled messages of one topic: send now or delete, as for a whole chat."""
    if not window.topic_id or not window.valid():
        return
    from .app_dialogs import messagebox
    top = tk.Toplevel(window.window)
    top.title(tr('Scheduled messages') + ' · ' + str((window.topic or {}).get('title', '')))
    top.geometry('520x420')
    from .back_gesture import install as install_back
    install_back(top, top.destroy)
    listing = tk.Listbox(top, exportselection=False)
    listing.pack(fill='both', expand=True, padx=8, pady=8)
    records = []

    def loaded(items):
        if not top.winfo_exists():
            return
        records[:] = list(items)
        listing.delete(0, 'end')
        for item in records:
            listing.insert('end', item.date.astimezone().strftime('%Y-%m-%d %H:%M') + ' · ' +
                           (item.raw_text or tr('Archivo adjunto')).replace('\n', ' ')[:100])
        if not records:
            listing.insert('end', caption('No scheduled messages in this topic.', 'No hay mensajes programados en este tema.'))

    def refresh():
        if window.valid() and top.winfo_exists():
            window.call(window.backend.forum_scheduled(window.peer, window.topic_id), loaded, lambda _: None)

    def apply(send_now):
        selection = listing.curselection()
        if not selection or selection[0] >= len(records) or not window.valid():
            return
        label = tr('Send now') if send_now else tr('Delete message')
        if not messagebox.askyesno(tr('Scheduled messages'), label + '?', parent=top) or not window.valid():
            return
        window.call(window.backend.change_scheduled(window.peer, records[selection[0]].id, send_now), lambda _: refresh())
    buttons = ttk.Frame(top)
    buttons.pack(fill='x', padx=8, pady=(0, 8))
    ttk.Button(buttons, text=tr('Send now'), command=lambda: apply(True)).pack(side='left')
    ttk.Button(buttons, text=tr('Delete message'), command=lambda: apply(False)).pack(side='left', padx=4)
    ttk.Button(buttons, text=tr('Actualizar'), command=refresh).pack(side='right')
    refresh()
    return top


def topics_toggle_entry(app, peer):
    """(label, callback) for the ⋯ menu when the account owns this group, else None."""
    if getattr(app, 'demo', False):
        return None
    entity = getattr(app.service.backend, '_capability_entities', {}).get(peer)
    if entity is None or not getattr(entity, 'creator', False) or getattr(entity, 'broadcast', False):
        return None
    enabled = bool(getattr(entity, 'forum', False))
    label = caption('Disable topics', 'Desactivar temas') if enabled else caption('Enable topics', 'Activar temas')
    return label, lambda: toggle_topics(app, peer, not enabled, basic=not getattr(entity, 'megagroup', False))


def toggle_confirmation(enabled, basic):
    """The question asked before Telegram changes the group (None: not possible)."""
    if enabled and basic:
        return caption('To enable topics Telegram converts this group into a supergroup. '
                       'This cannot be undone. Continue?',
                       'Para activar los temas, Telegram convierte este grupo en supergrupo. '
                       'No se puede deshacer. ¿Continuar?')
    if enabled:
        return caption('Enable topics in this group?', '¿Activar los temas en este grupo?')
    return caption('Disable topics? Messages are kept; the group shows one conversation again.',
                   '¿Desactivar los temas? Los mensajes se conservan y el grupo vuelve a ser una sola conversación.')


def toggle_topics(app, peer, enabled, basic=False):
    if app.busy or getattr(app, 'demo', False):
        return
    from .app_dialogs import messagebox
    if not messagebox.askyesno(caption('Topics', 'Temas'), toggle_confirmation(enabled, basic), parent=app.root):
        return
    account, backend = app.ui_account, app.service.backend

    def done(chat):
        if account != app.ui_account or backend is not app.service.backend or chat is None:
            return
        # A converted basic group comes back with a new (supergroup) peer.
        app.chats = [item for item in app.chats if item.id not in (peer, chat.id)] + [chat]
        app.open_resolved(chat)
        if hasattr(app, 'update_chat_capabilities'):
            app.update_chat_capabilities()
        if chat_flags(chat)[0]:
            open_topics(app, chat.id)
    app.call(backend.forum_toggle(peer, enabled, migrate=bool(enabled and basic)), done, tr('Guardando...'))



# -- 3.5: the forum inside the main window ------------------------------------------------
PANE_MEMORY = 8      # topics whose last page and position are remembered
PANE_MESSAGES = 200  # messages kept per remembered topic, as for chats


def can_host(app):
    """A view with a conversation area shows forums in place."""
    conversation = getattr(app, 'chat_conversation', None)
    try:
        return conversation is not None and bool(conversation.winfo_exists())
    except tk.TclError:
        return False


def forum_pane(app, create=True):
    pane = getattr(app, '_forum_pane', None)
    if pane is not None and pane.alive():
        return pane
    if not create or getattr(app, 'demo', False) or not can_host(app):
        return None
    pane = app._forum_pane = ForumPane(app, app.chat_conversation)
    return pane


class ForumPane:
    """A forum's topics, then one topic, over the conversation area.

    The chat below is left as it is: hiding the pane shows it again. Every
    view is scoped to one account and forum; a change of chat or account
    closes them (drafts are saved by the topic view itself).
    """

    def __init__(self, app, conversation):
        self.app = app
        self.account = self.peer = self.backend = None
        self.title = ''
        self.browser = self.view = None
        self.topic_id = None
        self.as_messages = False
        self.memory = OrderedDict()  # (account, peer, topic) -> {'messages', 'position', 'bottom'}
        self.frame = ttk.Frame(conversation)
        # The conversation's size and controls are measured without this layer.
        self.frame.flow_hidden = True
        header = ttk.Frame(self.frame)
        header.pack(fill='x', pady=(0, 6))
        self.back_button = ttk.Button(header, text='← ' + caption('Topics', 'Temas'), command=self.back)
        self.messages_button = ttk.Button(header, text=caption('View as messages', 'Ver como mensajes'),
                                          command=self.view_as_messages)
        self.heading = tk.StringVar(master=self.frame)
        title_label = getattr(app, 'chat_title_label', None)
        font = title_label.cget('font') if title_label is not None and title_label.winfo_exists() else ('TkDefaultFont', 15, 'bold')
        self.heading_label = ttk.Label(header, textvariable=self.heading, font=font)
        from .desktop_alignment import explicit, physical_anchor
        alignment = explicit(app.preferences.values, 'align_chat_header')
        if alignment:
            self.heading_label.configure(anchor=physical_anchor(self.heading_label, alignment), justify=alignment)
            self.heading_label.pack(side='left', padx=(0, 8), fill='x', expand=True)
        else:
            self.heading_label.pack(side='left', padx=(0, 8))
        self.header = header
        self.list_frame = ttk.Frame(self.frame)
        self.topic_frame = ttk.Frame(self.frame)
        self.frame.bind('<Destroy>', lambda event: self.destroyed() if event.widget is self.frame else None, add='+')
        self._resize = conversation.bind('<Configure>', lambda _: self.fit(), add='+')
        from .themes import apply_widget
        apply_widget(self.frame)

    # -- state -----------------------------------------------------------------------------
    def alive(self):
        try:
            return bool(self.frame.winfo_exists())
        except tk.TclError:
            return False

    def shown(self):
        return self.peer is not None and not self.as_messages and bool(self.frame.winfo_manager())

    def current(self, peer=None):
        app = self.app
        return (self.alive() and self.peer is not None and app.ui_account == self.account
                and app.active == self.peer and (peer is None or peer == self.peer)
                and getattr(getattr(app, 'service', None), 'backend', None) is self.backend)

    def fit(self):
        if self.shown():
            # Wrap the heading to the space the conversation really has.
            width = max(120, self.frame.winfo_width() - 160)
            self.heading_label.configure(wraplength=width)

    # -- showing ---------------------------------------------------------------------------
    def show(self, peer):
        """Show ``peer``'s topics (or its open topic). ``None`` if it is not the open chat."""
        app = self.app
        if peer is None or getattr(app, 'demo', False):
            return None
        if app.active != peer:
            chat = next((item for item in getattr(app, 'chats', ()) if item.id == peer), None)
            if chat is None or getattr(app, 'busy', False) or not hasattr(app, 'open_resolved'):
                return None
            # open_resolved selects the row in the unfiltered main or archived list.
            app.archive_view = bool(getattr(chat, 'archived', False))
            app.open_resolved(chat)  # selecting the chat shows this pane (chat_selected)
            return self if self.current(peer) else None
        if not (self.peer == peer and self.account == app.ui_account and self.backend is app.service.backend):
            self.reset()
            self.account, self.peer, self.backend = app.ui_account, peer, app.service.backend
            chat = getattr(app, '_chat_by_id', {}).get(peer) or next(
                (item for item in getattr(app, 'chats', ()) if item.id == peer), None)
            self.title = getattr(chat, 'name', None) or str(peer)
        self.as_messages = False
        if self.view is None:
            self.show_list()
        self.frame.place(x=0, y=0, relwidth=1, relheight=1)
        self.frame.lift()
        self.fit()
        return self

    def show_list(self):
        self.close_topic()
        self.topic_frame.pack_forget()
        self.back_button.pack_forget()
        self.messages_button.pack(side='right', before=self.heading_label)
        self.heading.set(self.title)
        if self.browser is None or not self.browser.valid():
            for child in self.list_frame.winfo_children():
                child.destroy()
            host = ttk.Frame(self.list_frame)
            host.pack(fill='both', expand=True)
            self.browser = TopicBrowser(self.app, self.account, self.peer, self.title, host=host)
            from .themes import apply_widget
            apply_widget(host)
        self.list_frame.pack(fill='both', expand=True)
        try:
            self.browser.tree.focus_set()
        except tk.TclError:
            pass

    def open_topic(self, row, message=None):
        """Open ``row``'s conversation in this pane; returns the topic view."""
        if not self.current() or not isinstance(row, dict) or row.get('id') is None:
            return None
        self.as_messages = False
        self.frame.place(x=0, y=0, relwidth=1, relheight=1)
        self.frame.lift()
        if self.view is not None and not self.view.closed and self.topic_id == row.get('id'):
            if message:
                self.view.reveal_message(message)
            return self.view
        self.close_topic()
        self.list_frame.pack_forget()
        self.messages_button.pack_forget()
        self.back_button.pack(side='left', before=self.heading_label)
        self.topic_id = row['id']
        self.retitle(row.get('title') or ('General' if row['id'] == GENERAL else '#' + str(row['id'])))
        for child in self.topic_frame.winfo_children():
            child.destroy()
        self.topic_frame.pack(fill='both', expand=True)
        remembered = self.memory.get((self.account, self.peer, self.topic_id)) or {}
        from .interface_windows import LinkedChatWindow
        view = LinkedChatWindow(self.app, self.account, self.peer, topic=row, host=self.topic_frame,
                                retitled=self.retitled, cached=remembered.get('messages'), initial_message=message)
        if remembered and not message and not remembered.get('bottom', True):
            view.follow = False
            view._restore_view = remembered.get('position')
        self.app.__dict__.setdefault('_chat_windows', []).append(view)
        self.view = view
        try:
            view.editor.focus_set()
        except tk.TclError:
            pass
        return view

    def retitled(self, text):
        # The topic view titles "# topic · forum · app"; the pane shows the topic.
        if text.startswith('# '):
            topic = text[2:].rsplit(' · ', 2)[0].strip()
            if topic:
                self.retitle(topic)

    def retitle(self, topic):
        self.heading.set(self.title + ' › ' + topic)

    # -- leaving ---------------------------------------------------------------------------
    def remember(self, view):
        if view is None or view.closed or view.topic_id is None:
            return
        position, bottom = view.view_position()
        key = (self.account, self.peer, view.topic_id)
        self.memory.pop(key, None)
        self.memory[key] = {'messages': list(view.messages)[-PANE_MESSAGES:], 'position': position, 'bottom': bottom}
        while len(self.memory) > PANE_MEMORY:
            self.memory.popitem(last=False)

    def close_topic(self):
        view, self.view, self.topic_id = self.view, None, None
        if view is None:
            return
        if not view.closed:
            self.remember(view)
            view.close()

    def back(self):
        if self.peer is not None and self.current():
            self.show_list()
        else:
            self.hide()

    def view_as_messages(self):
        """The forum's whole recent history, as before 3.5 (Topics brings this back)."""
        self.close_topic()
        self.as_messages = True
        self.frame.place_forget()

    def hide(self):
        self.reset()
        self.frame.place_forget()

    def reset(self):
        self.close_topic()
        browser, self.browser = self.browser, None
        if browser is not None:
            browser.forget()
        for child in self.list_frame.winfo_children():
            child.destroy()
        self.account = self.peer = None
        self.backend = None
        self.as_messages = False

    def destroyed(self):
        from .image_tools import release_variables
        release_variables([self.heading])
        view, self.view = self.view, None
        if view is not None and not view.closed:
            view.close(destroy=False)
        if self.browser is not None:
            self.browser.forget()
            self.browser = None
        self.memory.clear()
        if getattr(self.app, '_forum_pane', None) is self:
            self.app._forum_pane = None


def chat_selected(app, chat_id):
    """The main window chose a chat: a forum shows its topics, others hide them."""
    pane = forum_pane(app, create=False)
    chat = next((item for item in getattr(app, 'chats', ()) if item.id == chat_id), None)
    if chat_flags(chat)[0] and not getattr(app, 'demo', False) and can_host(app):
        selected = forum_pane(app)
        if getattr(chat, 'forum_as_messages', False):
            selected.reset()
            selected.account, selected.peer, selected.backend = app.ui_account, chat_id, app.service.backend
            selected.title = chat.name
            selected.view_as_messages()
        else:
            selected.show(chat_id)
    elif pane is not None:
        pane.hide()


def sync_pane(app):
    """Cheap check on every redraw: a pane never outlives its chat or account."""
    pane = getattr(app, '_forum_pane', None)
    if pane is not None and pane.peer is not None and not pane.current():
        pane.hide()


def covers_chat(app):
    """True while the pane hides the chat below it (its messages are not seen)."""
    pane = getattr(app, '_forum_pane', None)
    return pane is not None and pane.alive() and pane.shown()


def open_in_topic(app, peer, ident, topic_id):
    """Open message ``ident`` in its topic, in this window. False if it cannot."""
    pane = forum_pane(app)
    if pane is None or (pane.peer == peer and pane.as_messages) or pane.show(peer) is not pane:
        return False
    row = next((item for item in (pane.browser.rows if pane.browser else ()) if item.get('id') == topic_id), None)
    view = pane.open_topic(row or {'id': topic_id, 'title': '' if topic_id != GENERAL else 'General'}, ident)
    if view is not None and row is None:
        # Fill in title and rights; a failure leaves the page usable.
        view.call(view.backend.forum_topic(peer, topic_id), view.topic_changed, view.topic_failed)
    return view is not None


def forum_jump(app, peer, ident, messages=()):
    """A jump to a forum message goes to its topic when the message is known."""
    chat = next((item for item in getattr(app, 'chats', ()) if item.id == peer), None)
    if not chat_flags(chat)[0] or getattr(app, 'demo', False) or not can_host(app):
        return False
    message = next((item for item in messages or () if getattr(item, 'id', None) == ident), None)
    if message is None:
        return False
    return open_in_topic(app, peer, ident, getattr(message, 'topic_id', None) or GENERAL)
