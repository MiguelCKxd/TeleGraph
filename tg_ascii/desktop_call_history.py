"""Desktop call history, contact picker and explicit conference invitations."""
import asyncio
import tkinter as tk
from tkinter import ttk

from .advanced_features import feature_enabled
from .app_lock import is_locked
from .appearance import app_palette
from .desktop_community import Panel
from .i18n import tr
from .scrolling import FlowFrame
from .timestamps import date_text

MISSED_COLOR = '#ff3b30'


def group_calls(records):
    """Combine neighbours only. Conference invites identify a specific room."""
    groups = []
    previous = None
    for row in records:
        key = (row['peer'], row['date'].astimezone().date(), row['missed'])
        if key == previous and not row.get('conference'):
            groups[-1].append(row)
        else:
            groups.append([row])
        previous = None if row.get('conference') else key
    return groups


def kind(row, detail=False):
    if row.get('conference'):
        result = tr('Conference call')
    elif row['missed']:
        result = tr('Perdida')
    else:
        result = tr('Saliente' if row['outgoing'] else 'Entrante')
    if row['video']:
        result += ' · ' + tr('Vídeo')
    if detail:
        from .call_outcomes import LABELS
        reason = row.get('outcome')
        if reason in LABELS and reason != 'ended':
            result += ' · ' + tr(LABELS[reason])
        if row.get('duration'):
            minutes, seconds = divmod(int(row['duration']), 60)
            result += f' · {minutes}:{seconds:02}'
    return result


async def delete_calls(backend, rows, everyone):
    if rows is None:
        from telethon import functions
        while True:
            result = await backend.client(functions.messages.DeletePhoneCallHistoryRequest(revoke=everyone))
            if not getattr(result, 'offset', 0):
                return
    else:
        by_person = {}
        for row in rows:
            by_person.setdefault(row['peer'], []).append(row['id'])
        for peer, ids in by_person.items():
            # The existing deletion policy checks each message belongs to
            # this peer, including service messages and conference entries.
            await backend.delete_selected_messages(peer, ids, everyone)


def share_link(panel, link):
    """Prepare a draft for the selected chat. Sending remains a separate action."""
    from .chat_capabilities import chat_capabilities
    app = panel.app
    chooser = Panel(app, 'Share', '440x540')
    targets = [chat for chat in app.chats if chat_capabilities(app, chat.id, chat=chat).writable]
    listing = tk.Listbox(chooser.body, exportselection=False, height=14)
    listing.pack(fill='both', expand=True)
    for chat in targets:
        listing.insert('end', chat.name)
    def prepare():
        if not listing.curselection() or not panel.available() or app.busy:
            return
        chat = targets[listing.curselection()[0]]
        if not chat_capabilities(app, chat.id, chat=chat).writable:
            return
        app.open_resolved(chat)
        if app.active != chat.id:
            return
        app.editor.insert('end', ('\n' if app.editor.get('1.0', 'end-1c') else '') + link)
        chooser.window.destroy()
        panel.window.destroy()
        app.editor.focus_set()
    chooser.button('Abrir chat', prepare)


def show_link(panel, link, call):
    from .app_dialogs import messagebox
    from .call_links import revoke_link
    panel.clear()
    panel.window.title(tr('Call link'))
    ttk.Label(panel.body, text=tr('Anyone with this link can join the call.'),
              wraplength=355).pack(fill='x', pady=8)
    value = tk.StringVar(panel.body, link)
    ttk.Entry(panel.body, textvariable=value, state='readonly').pack(fill='x', pady=6)
    def copy():
        panel.window.clipboard_clear()
        panel.window.clipboard_append(link)
        panel.status.configure(text=tr('Link copied.'))
    def open_call():
        from .calls import engine_available
        if not engine_available():
            panel.status.configure(text=tr('Call engine is not installed.'))
            return
        if not feature_enabled(panel.app, 'calls'):
            panel.app.call_settings()
            return
        panel.app.start_group_call(peer='me', conference=True, link_call=call, video=camera.get())
    def revoke():
        if messagebox.askyesno(tr('Revoke call link'), tr('Revoke the link and end the call for everyone?'), parent=panel.window):
            panel.run(lambda: revoke_link(panel.backend.client, call), lambda _: panel.window.destroy())
    qr = ttk.Label(panel.body)
    def toggle_qr():
        if qr.winfo_manager():
            qr.pack_forget()
            return
        try:
            import qrcode
            from PIL import ImageTk
            image = qrcode.QRCode(box_size=5, border=4)
            image.add_data(link)
            image.make(fit=True)
            qr.image = ImageTk.PhotoImage(image.make_image().convert('RGB'), master=qr)
            qr.configure(image=qr.image)
            qr.pack(anchor='center')
        except ImportError:
            panel.status.configure(text=tr('QR support is missing from this build.'))
    panel.button('Copy link', copy)
    panel.button('Share', lambda: share_link(panel, link))
    camera = tk.BooleanVar(panel.body)
    ttk.Checkbutton(panel.body, text=tr('Join with camera on'), variable=camera).pack(anchor='w')
    panel.button('Open call', open_call)
    panel.button('Revoke call link', revoke)
    panel.button('Get QR code', toggle_qr)


def new_call(app):
    from telethon import types, utils
    from .call_links import create_link
    from .calls import engine_available
    from .contact_search import contact_matches
    from .desktop_calls import call_allowed
    if app.demo or is_locked(app) or not feature_enabled(app, 'calls'):
        return
    panel = Panel(app, 'New call', '480x590')
    def conference_link():
        panel.run(lambda: create_link(panel.backend.client), lambda result: show_link(panel, *result))
    panel.button('Create call link', conference_link)
    if not engine_available():
        panel.button('Ajustes', app.call_settings)
        return
    async def lookup():
        users = await asyncio.wait_for(panel.backend.contacts(), 30)
        people = {user.id: user for user in users if isinstance(user, types.User)
                  and not (user.is_self or user.deleted or user.bot)}
        getattr(panel.backend, '_capability_entities', {}).update(people)
        return people
    def contacts(people):
        selected = {}
        camera = tk.BooleanVar(panel.body)
        query = tk.StringVar(panel.body)
        ttk.Label(panel.body, text=tr('Search contacts')).pack(anchor='w')
        ttk.Entry(panel.body, textvariable=query).pack(fill='x')
        frame = ttk.Frame(panel.body)
        frame.pack(fill='x', pady=8)
        rows = ttk.Treeview(frame, show='tree', selectmode='none', height=11)
        scroll = ttk.Scrollbar(frame, command=rows.yview)
        scroll.pack(side='right', fill='y')
        rows.configure(yscrollcommand=scroll.set)
        rows.pack(side='left', fill='x', expand=True)
        def allowed(peer):
            return call_allowed(app, peer, panel.account, video=camera.get())
        def render(*_):
            if not panel.valid():
                return
            rows.delete(*rows.get_children())
            for peer, person in people.items():
                if contact_matches(person, query.get()) and allowed(peer):
                    name = utils.get_display_name(person) or str(peer)
                    rows.insert('', 'end', iid=str(peer), text=('☑ ' if peer in selected else '☐ ') + name)
            update()
        def update():
            action.configure(text=f"{tr('Call')} ({len(selected)})",
                             state='normal' if selected and all(map(allowed, selected)) else 'disabled')
        def toggle(event):
            key = rows.focus() if event.keysym == 'space' else rows.identify_row(event.y)
            if not key:
                return
            rows.focus(key)
            peer = int(key)
            if peer in selected:
                del selected[peer]
            else:
                selected[peer] = None
            rows.item(key, text=('☑ ' if peer in selected else '☐ ') + (utils.get_display_name(people[peer]) or key))
            update()
            return 'break'
        def start():
            if not selected or not all(map(allowed, selected)):
                return
            peer, *others = selected
            video = camera.get()
            panel.window.destroy()
            if others:
                app.start_group_call(peer=peer, conference=True, video=video, invite=tuple(others))
            else:
                app.start_call(peer, account=panel.account, video=video)
        def change_camera():
            for peer in list(selected):
                if not allowed(peer):
                    del selected[peer]
            render()
        ttk.Checkbutton(panel.body, text=tr('Join with camera on'), variable=camera,
                        command=change_camera).pack(anchor='w')
        action = panel.button('Call', start)
        query.trace_add('write', render)
        rows.bind('<Button-1>', toggle)
        rows.bind('<space>', toggle)
        render()
    panel.run(lookup, contacts)


class CallHistory:
    def __init__(self, app, page):
        self.app, self.page = app, page
        self.backend, self.account = app.service.backend, app.ui_account
        self.items, self.groups = [], {}
        self.future = self.cursor = None
        self.loaded = self.editing = False
        self.filter_generation = 0
        self.missed = tk.BooleanVar(page, False)
        top = FlowFrame(page)
        top.pack(fill='x', pady=(0, 6))
        self.edit = ttk.Button(top, text=tr('Edit'), command=self.toggle)
        self.edit.pack(side='left')
        for label, choice in (('All calls', False), ('Missed calls', True)):
            ttk.Radiobutton(top, variable=self.missed, text=tr(label), value=choice,
                            command=self.filter).pack(side='left')
        if feature_enabled(app, 'calls'):
            ttk.Button(top, text='☎ +', width=4, command=self.new).pack(side='right')
            ttk.Button(page, text='☎ +   ' + tr('New call'), command=self.new).pack(fill='x')
        else:
            ttk.Button(top, text=tr('Calls and video'), command=app.call_settings).pack(side='right')
        ttk.Label(page, text=tr('Recent calls')).pack(anchor='w', pady=6)
        self.status = ttk.Label(page, wraplength=355)
        self.status.pack(side='bottom', fill='x')
        controls = self.controls = FlowFrame(page)
        controls.pack(side='bottom', fill='x')
        ttk.Button(controls, text=tr('Actualizar'), command=self.fetch).pack(side='left')
        self.more = ttk.Button(controls, text=tr('More'), command=lambda: self.fetch(True))
        self.more.pack(side='left')
        self.details = ttk.Button(controls, text=tr('Call details'), command=self.inspect)
        self.chat = ttk.Button(controls, text=tr('Abrir chat'), command=self.open_chat)
        self.erase = ttk.Button(controls, text=tr('Delete'), command=self.remove)
        self.clear = ttk.Button(controls, text=tr('Clear call history'), command=lambda: self.remove(True))
        frame = ttk.Frame(page)
        frame.pack(fill='both', expand=True)
        self.listing = tree = ttk.Treeview(frame, show='tree', columns=('date', 'info'), height=6,
                                           selectmode='browse', style='RecentCalls.Treeview')
        tree.column('#0', width=240, minwidth=120)
        tree.column('date', width=132, minwidth=94, stretch=False, anchor='e')
        tree.column('info', width=34, minwidth=34, stretch=False, anchor='center')
        scroll = ttk.Scrollbar(frame, command=tree.yview)
        scroll.pack(side='right', fill='y')
        def scroll_changed(first, last):
            scroll.set(first, last)
            app.request_avatars()
        tree.configure(yscrollcommand=scroll_changed)
        tree.bind('<Map>', lambda _: app.request_avatars(), add='+')
        tree.pack(fill='both', expand=True)
        style = ttk.Style(page)
        style.configure('RecentCalls.Treeview', rowheight=max(46, app.chat_avatar_px() + 4))
        values = app.preferences.values
        tree.tag_configure('answered', foreground=values.get('title_color') or app_palette(values)['strong'])
        tree.tag_configure('missed', foreground=values.get('missed_call_color') or MISSED_COLOR)
        tree.bind('<Button-1>', self.tap)
        tree.bind('<Double-Button-1>', self.open)
        tree.bind('<Return>', self.inspect)
        tree.bind('<<TreeviewSelect>>', self.update)
        app.notebook.bind('<<NotebookTabChanged>>', self.selected, add='+')
        page.bind('<Destroy>', self.close, add='+')
        self.update()

    def valid(self):
        return (self.page.winfo_exists() and not self.app.closing and not is_locked(self.app)
                and self.account == self.app.ui_account and self.backend is self.app.service.backend
                and feature_enabled(self.app, 'call_history'))

    def new(self):
        if self.valid():
            new_call(self.app)

    def toggle(self):
        self.editing = not self.editing
        self.listing.configure(selectmode='extended' if self.editing else 'browse')
        self.listing.selection_remove(*self.listing.selection())
        self.update()

    def update(self, event=None):
        n = len(self.listing.selection())
        self.edit.configure(text=tr('Done' if self.editing else 'Edit'))
        for button in (self.erase, self.clear, self.details, self.chat):
            button.flow_hidden = self.editing != (button in (self.erase, self.clear))
        self.controls.arrange()
        for button, enabled in ((self.erase, n), (self.clear, self.groups), (self.chat, n == 1),
                                (self.details, n == 1), (self.more, self.cursor is not None)):
            button.configure(state='normal' if enabled and self.future is None else 'disabled')

    def group(self):
        keys = self.listing.selection()
        return self.groups.get(keys[0]) if len(keys) == 1 else None

    def tap(self, event):
        key = self.listing.identify_row(event.y)
        if key and self.editing:
            self.listing.selection_toggle(key)
            return 'break'
        if key and self.listing.identify_column(event.x) == '#2':
            self.listing.selection_set(key)
            self.inspect()
            return 'break'

    def open(self, event):
        if self.editing or self.listing.identify_column(event.x) == '#2':
            return 'break'
        group = self.group()
        if not self.listing.identify_row(event.y):
            return
        if self.valid() and group and group[0].get('conference') and feature_enabled(self.app, 'calls'):
            from .desktop_conference import open_invitation
            open_invitation(self.app, group[0]['peer'], group[0]['id'])
        else:
            self.open_chat()

    def open_chat(self):
        group = self.group()
        if not (group and self.valid()) or self.app.busy:
            return
        def resolved(chat):
            if self.valid():
                self.app.open_resolved(chat)
        self.app.call(self.backend.resolve_chat(group[0]['peer']), resolved, tr('Cargando...'))

    def inspect(self, _=None):
        group = self.group()
        if not (self.valid() and group):
            return
        from .desktop_calls import call_allowed
        panel = Panel(self.app, 'Call details', '440x550')
        first, peer = group[0], group[0]['peer']
        ttk.Label(panel.body, text=first['name'], wraplength=336).pack(fill='x', pady=6)
        panel.button('Ver perfil', lambda: self.app.show_contact_profile(peer))
        if first.get('conference') and feature_enabled(self.app, 'calls'):
            from .desktop_conference import open_invitation
            panel.button('Open call', lambda: open_invitation(self.app, peer, first['id']))
        elif not first.get('conference'):
            for title, video in (('Call', False), ('Video call', True)):
                if call_allowed(self.app, peer, self.account, video=video):
                    panel.button(title, lambda v=video: self.app.start_call(peer, account=self.account, video=v))
        for item in group:
            title = date_text(item['date'], self.app.preferences.values) + ' · ' + kind(item, True)
            ttk.Label(panel.body, text=title, wraplength=336).pack(fill='x', pady=5)

    def remove(self, clear=False):
        if not self.valid() or self.app.demo or not self.editing or self.future is not None:
            return
        rows = None if clear else [row for key in self.listing.selection() for row in self.groups[key]]
        if rows == []:
            return
        panel = Panel(self.app, 'Delete', '460x420')
        label = ('Delete the entire call history and its service messages?' if clear else
                 'Delete these call entries and their service messages?')
        ttk.Label(panel.body, text=tr(label), wraplength=365).pack(fill='x', pady=6)
        if rows:
            text = str(len(rows)) + ' · ' + ', '.join(dict.fromkeys(row['name'] for row in rows))
            ttk.Label(panel.body, text=text, wraplength=365).pack(fill='x', pady=4)
        def done(_):
            panel.window.destroy()
            if self.valid():
                if self.editing:
                    self.toggle()
                self.fetch()
        def execute(everyone):
            if self.valid() and panel.available():
                panel.run(lambda: asyncio.wait_for(delete_calls(self.backend, rows, everyone), 90), done)
        panel.button('Delete for me', lambda: execute(False))
        panel.button('Delete for everyone', lambda: execute(True))
        panel.button('Cancel', panel.window.destroy)

    def visible_avatars(self):
        from types import SimpleNamespace
        from .ui_work import visible_tree_rows
        if not self.valid() or not self.listing.winfo_viewable():
            return {}
        entities = getattr(self.backend, '_capability_entities', {})
        rows = {}
        for key in visible_tree_rows(self.listing, overscan=2):
            group = self.groups.get(key)
            if group:
                peer = group[0]['peer']
                rows[peer] = SimpleNamespace(id=peer, name=group[0]['name'], entity=entities.get(peer))
                photo = self.app.avatar_images.get((self.account, peer, 'avatar'))
                if photo and str(photo) not in self.listing.item(key, 'image'):
                    self.listing.item(key, image=photo)
        return rows

    def paint(self):
        tree = self.listing
        selected = set(tree.selection())
        tree.delete(*tree.get_children())
        self.groups.clear()
        for group in group_calls(self.items):
            first = group[0]
            key = f"{first['peer']}.{first['id']}"
            self.groups[key] = group
            name = first['name'] + (f' ({len(group)})' if len(group) > 1 else '')
            description = ', '.join(dict.fromkeys(kind(row) for row in group))
            image = self.app.avatar_images.get((self.account, first['peer'], 'avatar'))
            tree.insert('', 'end', iid=key, text=name + '\n' + description,
                        image=image if image is not None else '',
                        values=(date_text(first['date'], self.app.preferences.values), 'ⓘ'),
                        tags=('missed' if first['missed'] else 'answered',))
        tree.selection_set(*selected.intersection(self.groups))
        self.app.request_avatars()
        self.update()

    def filter(self):
        self.filter_generation += 1
        self.items.clear()
        self.cursor = None
        self.loaded = False
        self.paint()
        self.fetch()

    def fetch(self, more=False):
        if (not self.valid() or self.app.demo or self.future is not None
                or more and self.cursor is None):
            return
        cursor = self.cursor if more else None
        missed = self.missed.get()
        generation = self.filter_generation
        self.status.configure(text=tr('Cargando...'))
        def current():
            self.future = None
            if not self.valid():
                return False
            if missed != self.missed.get() or (more and generation != self.filter_generation):
                self.fetch()
                return False
            return True
        def ready(result):
            if not current():
                return
            if not more:
                self.items.clear()
            known = {(row['peer'], row['id']) for row in self.items}
            for row in result['items']:
                key = (row['peer'], row['id'])
                if key not in known:
                    known.add(key)
                    self.items.append(row)
            self.loaded = True
            self.cursor = result['next'] if result['more'] else None
            self.status.configure(text=str(len(self.items)) if self.items else tr('No results.'))
            self.paint()
        def failed(error):
            if current():
                self.status.configure(text=str(error))
                self.update()
        async def request():
            return await asyncio.wait_for(self.backend.call_history(cursor, missed), 30)
        self.future = self.app.worker.submit(request(), ready, failed)
        self.update()

    def selected(self, _=None):
        if self.valid() and self.app.notebook.select() == str(self.page) and not self.loaded:
            self.fetch()

    def close(self, event):
        if event.widget is self.page and self.future is not None:
            self.future.cancel()
