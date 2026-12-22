"""Telegram tools in the native desktop windows, scoped to one account and peer."""
from .action_menus import action_text
import base64
import calendar
import io
import time
import tkinter as tk
import unicodedata
from dataclasses import dataclass, field
from types import SimpleNamespace
from tkinter import ttk
from tkinter.font import nametofont

from .app_dialogs import Choice, messagebox, popup_menu, scrollable
from .app_lock import is_locked
from .cloud_panel import public_posts_enabled
from .desktop_discovery import account_current
from .i18n import tr
from .interface_layout import telegram_caption as caption
from .scrolling import FlowFrame
from .ui_work import visible_tree_rows

TITLES = {
    'compose': ('Compose message', 'Redactar mensaje'),
    'effects': ('Replay effect', 'Repetir efecto'),
    'gif': ('Manage saved GIF', 'Gestionar GIF guardado'),
    'tags': ('Member tags', 'Etiquetas de miembros'),
    'forum_view': ('Forum view and pinned topics', 'Vista del foro y temas fijados'),
    'invites': ('Invite links', 'Enlaces de invitación'),
    'moderation': ('Access and moderation', 'Acceso y moderación'),
    'protect': ('Content protection', 'Protección del contenido'),
    'story_editor': ('Edit story', 'Editar historia'),
    'friends': ('Close friends', 'Mejores amigos'),
    'ttl': ('Auto-delete messages', 'Autoeliminar mensajes'),
    'home': ('Telegram tools', 'Herramientas de Telegram'),
    'privacy': ('Blocked users and connected websites', 'Usuarios bloqueados y sitios conectados'),
    'posts': ('Public posts', 'Publicaciones públicas'),
    'business': ('Telegram Business', 'Telegram Business'),
    'stories': ('Story albums', 'Álbumes de historias'),
    'calendar': ('Media calendar', 'Calendario multimedia'),
    'identity': ('Send as', 'Enviar como'),
    'shortcuts': ('Quick replies', 'Respuestas rápidas'),
    'admin': ('Requests and recent actions', 'Solicitudes y acciones recientes'),
    'stats': ('Statistics', 'Estadísticas'),
}
TITLES['tools'] = TITLES['home']
TITLES['albums'] = TITLES['stories']


def title(page):
    return caption(*TITLES[page])


POST_PAGES = {'posts', 'post_results', 'post_paid'}


def posts_available(view):
    """Only the live backend of this window. Never open a session from a keypress."""
    account = getattr(view, 'ui_account', None)
    if not account or getattr(view, 'demo', False) or getattr(view, '_switching_account', False):
        return False
    registry = getattr(getattr(view, 'app', view).service, 'services', None)
    service = registry.get(account) if registry is not None else view.service
    backend = getattr(service, 'backend', None)
    return bool(backend is not None and account_current(view, account, backend)
                and public_posts_enabled(backend))


def posts_dialog_button(view, window, before, query, pady):
    """Keep the original tab order and query when Premium changes in an open dialog."""
    account, backend = view.ui_account, view.service.backend

    def open_posts():
        if account_current(view, account, backend) and posts_available(view):
            show(view, 'posts', prefill=query.get().strip())

    button = ttk.Button(before.master, text=title('posts'), command=open_posts)

    def refresh():
        if account_current(view, account, backend) and posts_available(view):
            button.pack(fill='x', pady=pady, before=before)
        else:
            button.pack_forget()

    window._refresh_posts = refresh
    refresh()


def refresh_posts_sidebar(view):
    button = getattr(view, '_public_posts', None)
    if button is not None and button.winfo_exists():
        if view.search.get().strip() and posts_available(view):
            button.pack(fill='x', before=view.chat_list.master, pady=3)
        else:
            button.pack_forget()


def refresh_posts_access(view):
    """The account or plan changed. Never re-run a user's search."""
    refresh_posts_sidebar(view)
    for window in getattr(view, 'popups', ()):
        if hasattr(window, '_refresh_posts') and window.winfo_exists():
            window._refresh_posts()
    cached = getattr(view, '_cloud_return', None)
    if cached and cached[0][0] in POST_PAGES:
        del view._cloud_return
    panel = getattr(view, '_cloud_panel', None)
    if panel and not panel.closed:
        if not panel.valid() and panel.searching_posts():
            panel.window.destroy()
        elif panel.stack and not panel.busy and panel.stack[-1].request['page'] == 'home':
            panel.invoke(panel.stack[-1].request, mode='reload')


def direct_button(parent, app, page, peer=0, topic=None, *, valid=None, **options):
    def open_page():
        if valid is None or valid():
            show(app, page, peer, topic)
    return ttk.Button(parent, text=title(page), command=open_page, **options)


def show(view, page, peer=0, topic=None, *, prefill='', scoped=False, initial=None, draft=None):
    from .secret_chats import is_secret_peer
    app = getattr(view, 'app', view)
    if (getattr(view, 'demo', False) or getattr(view, 'busy', False) or is_locked(app)
            or page in POST_PAGES and not posts_available(view)
            or not view.ui_account or not account_current(view, view.ui_account, view.service.backend)
            or peer and is_secret_peer(peer) or scoped and view.active != peer):
        return
    current = getattr(view, '_cloud_panel', None)
    if current and not current.closed:
        if current.valid() and (current.busy or current.scope == (page, peer, topic) and
                                current.initial == (initial or {}) and current.prefill == prefill and current.scoped == scoped):
            current.window.deiconify()
            current.window.lift()
            return current
        current.window.destroy()
    panel = CloudPanel(view, page, peer, topic, scoped)
    view._cloud_panel = panel
    panel.draft = draft
    panel.start(prefill, initial or {})
    return panel


@dataclass
class Entry:
    request: dict
    data: dict
    edits: dict = field(default_factory=dict)
    y: float = 0
    first: int = 0
    selected: str = ''


def summary(row):
    parts = ['✓' if row.get('selected') else '', row.get('emoji'), row['title']]
    if row.get('value') is not None:
        fraction = min(1., max(0., row['value']))
        parts.append('▰' * round(fraction * 10) + '▱' * (10 - round(fraction * 10)))
    name = ' '.join(x for x in parts if x).replace('\n', ' ')
    detail = ' '.join((row.get('detail') or '').split())
    return name + ('\n' + detail if detail else '')


def thumbnail(row, size, master):
    """The service supplies small previews. Never fetch full media here."""
    from PIL import Image, ImageTk
    from .default_avatar import render
    raw = row.get('thumb', '')
    try:
        if raw and raw.startswith('data:image/') and len(raw) < 1024 * 1024:
            with Image.open(io.BytesIO(base64.b64decode(raw.split(',', 1)[1], validate=True))) as image:
                if image.width * image.height <= 2_000_000:
                    image.thumbnail((size, size))
                    return ImageTk.PhotoImage(image, master=master)
        if row.get('avatar'):
            with render(row['avatar'], row['title'], size) as image:
                return ImageTk.PhotoImage(image, master=master)
    except (ValueError, IndexError, OSError, Image.DecompressionBombError):
        return None


def contact_search_key(text):
    folded = unicodedata.normalize('NFKD', text.casefold())
    return ' '.join(''.join(c for c in folded if not unicodedata.combining(c)).split())


class FriendsPicker(ttk.Frame):
    """Keep the contact IDs independent of which names match the local search."""
    def __init__(self, parent, data):
        super().__init__(parent)
        fields = data.get('fields', ())
        self.names = {f['key']: ' '.join(f['label'].split()) for f in fields}
        self.index = {key: contact_search_key(name) for key, name in self.names.items()}
        self.selected = {f['key'] for f in fields if f['value'] is True}
        if data.get('info'):
            info = ttk.Label(self, text=data['info'], wraplength=560, style='Muted.TLabel')
            info.pack(fill='x', pady=(0, 6))
            self.bind('<Configure>', lambda event: info.configure(wraplength=max(80, event.width-12)))
        bar = ttk.Frame(self)
        bar.pack(fill='x')
        ttk.Label(bar, text=tr('Search')).pack(side='left', padx=(0, 8))
        self.query = tk.StringVar(self)
        self.search = ttk.Entry(bar, textvariable=self.query)
        self.search.pack(fill='x', expand=True)
        actions = FlowFrame(self)
        actions.pack(fill='x', pady=6)
        self.bulk = ttk.Button(actions, text=tr('Select all'), command=lambda: self.toggle_all(True), width=-4)
        self.bulk.pack(side='left')
        self.clear = ttk.Button(actions, text=tr('Deselect all'), command=lambda: self.toggle_all(False), width=-4)
        self.clear.pack(side='left')
        self.count = ttk.Label(actions, style='Muted.TLabel')
        self.count.pack(side='right')
        self.empty = ttk.Label(self, text=tr('No results.'), anchor='center')
        self.rows = ttk.Frame(self)
        self.listing = ttk.Treeview(self.rows, show='tree', selectmode='none')
        self.listing.column('#0', minwidth=40, stretch=True)
        scroll = ttk.Scrollbar(self.rows, command=self.listing.yview)
        scroll.pack(side='right', fill='y')
        self.listing.configure(yscrollcommand=scroll.set)
        self.listing.pack(fill='both', expand=True)
        # A single native list uses the same checkbox marks as CheckList, without
        # allocating an individual Tk control per contact in large address books.
        for key in self.names:
            self.listing.insert('', 'end', iid=key, text=self.row_text(key))
        self.listing.bind('<Button-1>', self.toggle)
        self.listing.bind('<space>', self.toggle)
        self.listing.bind('<Return>', self.toggle)
        self.trace = self.query.trace_add('write', self.filter)
        self.filter()
        self.update_actions()
        if not self.names:
            self.bulk.state(['disabled'])
            self.clear.state(['disabled'])

    def destroy(self):
        self.query.trace_remove('write', self.trace)
        super().destroy()

    def values(self):
        return [key for key in self.names if key in self.selected]

    def filter(self, *_):
        needle = contact_search_key(self.query.get())
        keys = [key for key, name in self.index.items() if needle in name]
        self.listing.set_children('', *keys)
        if keys:
            self.empty.pack_forget()
            self.rows.pack(fill='both', expand=True)
            self.listing.focus(keys[0])
            self.listing.yview_moveto(0)
        else:
            self.rows.pack_forget()
            self.empty.pack(fill='both', expand=True)

    def row_text(self, key):
        return ('☑  ' if key in self.selected else '☐  ') + self.names[key]

    def update_actions(self):
        total, count = len(self.names), len(self.selected)
        self.count.configure(text=f'{count} / {total}')

    def toggle(self, event):
        key = self.listing.identify_row(event.y) if event.num == 1 else self.listing.focus()
        if key and self.listing.bbox(key) and not self.listing.instate(['disabled']):
            self.listing.focus_set()
            self.listing.focus(key)
            self.selected.symmetric_difference_update((key,))
            self.listing.item(key, text=self.row_text(key))
            self.update_actions()
        return 'break'

    def toggle_all(self, checked):
        previous = self.selected
        self.selected = set(self.names) if checked else set()
        for key in previous ^ self.selected:
            self.listing.item(key, text=self.row_text(key))
        self.update_actions()


class CloudPanel:
    """Only explicit actions supplied by the account's own service are dispatched."""
    def __init__(self, view, page, peer, topic, scoped):
        self.view, self.app = view, getattr(view, 'app', view)
        self.scope, self.scoped = (page, peer, topic), scoped
        self.account, self.backend = view.ui_account, view.service.backend
        self.stack = []
        self.busy = self.closed = False
        self.images, self.inputs = {}, {}
        self.tree = self.image_job = self.restore_job = None
        self.window, self.frame = view.dialog(title(page), '680x720')
        self.window.bind('<Escape>', self.back)
        self.window.bind('<Alt-Left>', self.back)
        self.window.bind('<Destroy>', self.close, add='+')
        self.friends = self.save_friends = None
        self.window.protocol('WM_DELETE_WINDOW', lambda: self.back() if self.friends else self.window.destroy())
        header = ttk.Frame(self.frame)
        header.pack(fill='x', pady=(0, 6))
        self.previous = ttk.Button(header, text='‹ ' + tr('Back'), command=self.back, width=-4)
        self.heading = ttk.Label(header, text=title(page), style='Title.TLabel', wraplength=480)
        self.heading.pack(side='left', fill='x', expand=True)
        self.heading.bind('<Configure>', lambda event: self.heading.configure(wraplength=max(80, event.width)))
        self.status = ttk.Label(self.frame, style='Muted.TLabel', wraplength=560)
        self.status.pack(fill='x', side='bottom', pady=4)
        self.content = ttk.Frame(self.frame)
        self.content.pack(fill='both', expand=True)
        self.body = scrollable(self.content)
        self.canvas = self.body._scroll_target

    def start(self, prefill, initial):
        self.prefill = prefill
        self.initial = initial
        self.saved_peer = initial.get('saved_peer')
        cached = vars(self.view).pop('_cloud_return', None)
        if (cached and cached[0] == self.scope and cached[1] == self.account
                and cached[2] is self.backend and cached[3] > time.monotonic() and not prefill
                and self.initial == cached[5]):
            self.stack = cached[4]
            self.draw()
            return
        self.invoke(dict(page=self.scope[0], args=initial), mode='first')

    def searching_posts(self):
        return (self.scope[0] in POST_PAGES
                or any(entry.request['page'] in POST_PAGES for entry in self.stack))

    def valid(self):
        return (not self.closed and not is_locked(self.app)
                and account_current(self.view, self.account, self.backend)
                and (not self.searching_posts() or public_posts_enabled(self.backend))
                and (not self.scoped or (self.view.active == self.scope[1] and
                                         getattr(self.view, 'topic_id', None) == self.scope[2])))

    def close(self, event):
        if event.widget is not self.window:
            return
        self.closed = True
        if getattr(self.view, '_cloud_panel', None) is self:
            self.view._cloud_panel = None
        self.stop_images()
        self.inputs.clear()
        self.stack = []
        self.tree = None

    def stop_images(self):
        if self.restore_job is not None:
            self.window.after_cancel(self.restore_job)
            self.restore_job = None
        if self.image_job is not None:
            self.window.after_cancel(self.image_job)
            self.image_job = None
        self.images.clear()

    def remember(self):
        if self.stack:
            entry = self.stack[-1]
            entry.edits = {k: read() for k, read in self.inputs.items()}
            entry.y = self.canvas.yview()[0]
            if self.tree:
                entry.selected = next(iter(self.tree.selection()), '')
                entry.first = int(self.tree.yview()[0]*len(entry.data['rows']) + .5)

    def back(self, event=None):
        if not self.valid() and not self.closed:
            self.window.destroy()
        elif not self.busy:
            if len(self.stack) > 1:
                self.stack.pop()
                self.draw()
            else:
                self.window.destroy()
        return 'break'

    def lock(self, busy):
        self.busy = busy
        if busy:
            self.status.configure(text=tr('Loading...'))
            self.disabled = []
            for item in self.editors:
                if isinstance(item, tk.Text):
                    item.configure(state='disabled')
                else:
                    item.state(['disabled'])
                self.disabled.append(item)
        else:
            for item in self.disabled:
                if isinstance(item, tk.Text):
                    item.configure(state='normal')
                else:
                    item.state(['!disabled'])
            self.disabled = []
            self.status.configure(text='')

    def invoke(self, action, mode='push'):
        if not action or self.busy or not self.valid():
            return
        if action['page'] in POST_PAGES and not public_posts_enabled(self.backend):
            return
        if not self.stack:
            self.editors = []
        self.remember()
        request = dict(page=action['page'], args=dict(action.get('args') or {}))
        if mode == 'submit':
            request['args'].update(self.stack[-1].edits)
        confirm = action.get('confirm')
        if confirm or action.get('danger'):
            self.busy = True
            try:
                accepted = messagebox.askyesno(action['title'], confirm or action['title'] + '?',
                                               parent=self.window, default='no')
            finally:
                self.busy = False
            if not accepted or not self.valid():
                return
        self.lock(True)

        def validate():
            if not self.valid() or request['page'] in POST_PAGES and not public_posts_enabled(self.backend):
                raise ValueError('The active account changed.')

        async def run():
            from .cloud_panel import panel
            validate()
            return await panel(self.backend, request['page'], self.scope[1], self.scope[2], request['args'],
                               validate=validate, story_row=lambda item, own: item)

        def failed(exc):
            if self.closed:
                return
            self.lock(False)
            if not self.valid():
                self.window.destroy()
                return
            from .auth import error_message
            self.status.configure(text=error_message(exc))
            if mode == 'first':
                for child in self.body.winfo_children():
                    child.destroy()
                ttk.Button(self.body, text=tr('Retry'), command=lambda: self.invoke(action, 'first')).pack(fill='x')

        def loaded(reply):
            if self.closed:
                return
            self.lock(False)
            if self.valid() and (request['page'] not in POST_PAGES or public_posts_enabled(self.backend)):
                self.accept(reply, action, request, mode)
            else:
                self.window.destroy()
        self.view.worker.submit(run(), loaded, failed)

    def accept(self, data, action, request, mode):
        if data.get('notice'):
            self.view.status.set(data['notice'])
        if 'sender_id' in data or request['page'] == 'identity':
            refresh_senders(self.view)
        if isinstance(data.get('forum_as_messages'), bool) or isinstance(data.get('protected'), bool) or 'member_tag' in data:
            update_peer(self.app, self.scope[1], self.account, self.backend, data)
            if self.closed:
                return
        if data.get('sent'):
            from .desktop_composition import sent
            sent(self.view, self.draft)
            refresh_senders(self.view)
            self.window.destroy()
            if hasattr(self.view, 'refresh_open_history'):
                self.view.refresh_open_history(self.account, self.scope[1])
            elif hasattr(self.view, 'refresh'):
                self.view.refresh()
            return
        if data.get('done') and self.scope[0] == 'gif':
            refresh = getattr(self.view, '_refresh_gifs', None)
            if refresh:
                refresh()
        if data.get('open'):
            if self.scope[0] in ('posts', 'calendar', 'albums', 'stories'):
                self.view._cloud_return = (self.scope, self.account, self.backend, time.monotonic()+300,
                                           self.stack, self.initial)
            self.window.destroy()
            navigate(self.view, data['open'])
            return
        if data.get('done') or action.get('refresh'):
            if not action.get('refresh') and self.stack:
                self.stack.pop()
            if not self.stack:
                self.window.destroy()
                return
            self.draw()
            # Editing the audience does not invalidate the unsent story. A fresh
            # story_editor request here would replace the user's draft fields.
            if request['page'] == 'friends_set':
                return
            # Search consumes a quota, and paid search requires a fresh confirmation.
            if self.stack[-1].request['page'] not in ('post_paid', 'post_results', 'compose', 'inline_search', 'inline_more'):
                self.invoke(self.stack[-1].request, mode='reload')
            return
        data.setdefault('rows', [])
        if mode == 'more':
            entry = self.stack[-1]
            entry.data['rows'].extend(data['rows'])
            entry.data['more'] = data.get('more')
            if data.get('info'):
                entry.data['info'] = data['info']
        elif mode == 'reload' or (action.get('replace') or data.get('replace')) and self.stack:
            previous = self.stack[-1]
            self.stack[-1] = Entry(request, data, y=previous.y, first=previous.first, selected=previous.selected)
        else:
            entry = Entry(request, data)
            if self.prefill and mode == 'first' and self.scope[0] == 'posts':
                for spec in data.get('fields', []):
                    if spec.get('kind', 'text') == 'text':
                        entry.edits[spec['key']] = self.prefill
                        break
            self.stack.append(entry)
        self.draw()
        self.status.configure(text=data.get('notice', ''))

    def draw(self):
        self.stop_images()
        self.inputs, self.editors, self.tree = {}, [], None
        for child in self.body.winfo_children():
            child.destroy()
        entry = self.stack[-1]
        data = entry.data
        if entry.request['page'] == 'home' and not public_posts_enabled(self.backend):
            # A tools page can stay below another panel while the subscription expires.
            data['rows'] = [row for row in data['rows'] if row.get('action', {}).get('page') not in POST_PAGES]
        self.status.configure(text='')
        if self.friends:
            self.friends.destroy()
            self.save_friends.destroy()
            self.friends = self.save_friends = None
            self.content.pack(fill='both', expand=True)
        picking = entry.request['page'] == 'friends'
        if len(self.stack) > 1 or picking:
            self.previous.configure(text=tr('Cancel') if picking else '‹ ' + tr('Back'))
            self.previous.pack(side='left', before=self.heading, padx=(0, 8))
        else:
            self.previous.pack_forget()
        self.window.title(data['title'])
        self.heading.configure(text=data['title'])
        if picking:
            self.content.pack_forget()
            self.friends = FriendsPicker(self.frame, data)
            self.friends.pack(fill='both', expand=True)
            self.inputs['selected'] = self.friends.values
            submit = data.get('submit') or {}
            self.save_friends = self.action_button(self.heading.master, dict(submit, title=tr('Save')), 'submit')
            self.save_friends.configure(width=-4)
            self.save_friends.pack(side='right', before=self.heading, padx=(8, 0))
            if not self.friends.names or submit.get('page') != 'friends_set' or not submit.get('args', {}).get('token'):
                self.save_friends.state(['disabled'])
            self.editors = [self.friends.search, self.friends.bulk, self.friends.clear,
                            self.friends.listing, self.save_friends]
            self.restore_job = self.window.after_idle(lambda: self.restore(entry))
            return
        if data.get('info'):
            ttk.Label(self.body, text=data['info'], wraplength=560, justify='left').pack(fill='x', pady=6)
        if data.get('animation_id') and data.get('_documents'):
            self.effect(data)
        if data.get('qr'):
            self.invite_qr(data['qr'])
        if self.scope[0] == 'protect':
            ttk.Label(self.body, wraplength=500, style='Muted.TLabel', text=caption(
                'Desktop systems cannot prevent all screen captures.',
                'El sistema de escritorio no puede impedir todas las capturas.')).pack(fill='x', pady=4)
        for spec in data.get('fields', ()):
            self.add_field(spec, entry.edits.get(spec['key'], spec.get('value', '')))
        if data.get('submit'):
            submit = data['submit']
            self.action_button(self.body, submit, 'submit').pack(fill='x', pady=5)
            if self.editors and isinstance(self.editors[0], ttk.Entry):
                self.editors[0].bind('<Return>', lambda _: self.invoke(submit, 'submit'))
        if data.get('buttons'):
            buttons = FlowFrame(self.body)
            buttons.pack(fill='x', pady=5)
            for item in data['buttons']:
                self.action_button(buttons, item)
        if data.get('month'):
            self.calendar(data)
        if data['rows']:
            self.table(entry)
        if data.get('more'):
            self.action_button(self.body, data['more'], 'more').pack(fill='x', pady=4)
        if not any(data.get(k) for k in ('rows', 'submit', 'buttons', 'info', 'month')):
            ttk.Label(self.body, text=tr('No results.')).pack(fill='x', pady=8)
        self.restore_job = self.window.after_idle(lambda: self.restore(entry))

    def restore(self, entry):
        self.restore_job = None
        if self.closed or not self.stack or self.stack[-1] is not entry:
            return
        self.canvas.yview_moveto(entry.y)
        if self.tree:
            self.tree.yview_moveto(entry.first/max(1, len(entry.data['rows'])))
            self.queue_images()
        if self.editors:
            self.editors[0].focus_set()
        elif self.tree:
            self.tree.focus_set()

    def action_button(self, parent, action, mode='push'):
        entry = self.stack[-1]
        def perform():
            if self.stack and self.stack[-1] is entry:
                self.invoke(action, mode)
        return ttk.Button(parent, text=action['title'], command=perform)

    def effect(self, data):
        from .animation import emoji_file
        document = next((doc for doc in data['_documents'] if str(doc.id) == data['animation_id']), None)
        if document is None:
            return
        label = ttk.Label(self.body, anchor='center', text=data.get('emoji',''))
        label.pack(fill='x', pady=8)
        entry = self.stack[-1]
        def current():
            return self.valid() and self.stack and self.stack[-1] is entry and label.winfo_exists()
        def fetched(path):
            if path and current():
                def painted(image):
                    if image is not None and current():
                        label.image = image
                        label.configure(image=image)
                self.app.request_photo(path, (176,176), painted, owner=label, valid=current)
        self.view.worker.submit(emoji_file(self.app, document, self.account, self.backend, side=192), fetched, lambda _: None)

    def invite_qr(self, url):
        if not isinstance(url, str) or not url.startswith(('https://t.me/', 'https://telegram.me/')) or len(url)>512:
            return
        # Invite links are credentials. Keep generation and rendering local.
        import qrcode
        from PIL import ImageTk
        image = qrcode.QRCode(box_size=4, border=4)
        image.add_data(url)
        picture = image.make_image().convert('RGB')
        label = ttk.Label(self.body, anchor='center')
        label.image = ImageTk.PhotoImage(picture, master=self.window)
        label.configure(image=label.image)
        label.pack(fill='x', pady=5)
        def copy():
            if self.valid():
                self.window.clipboard_clear()
                self.window.clipboard_append(url)
        ttk.Button(self.body, text=tr('Copy link'), command=copy).pack(fill='x', pady=4)

    def add_field(self, spec, value):
        kind = spec.get('kind', 'text')
        label = spec['label']
        if kind == 'toggle':
            widget = ttk.Checkbutton(self.body, text=label)
            widget.state(['selected'] if value is True else ['!selected'])
            getter = lambda: widget.instate(['selected'])
        else:
            ttk.Label(self.body, text=label, wraplength=530).pack(fill='x', pady=(6, 2))
            if kind == 'choice':
                choices = spec['options']
                widget = Choice(self.body, [item['title'] for item in choices])
                chosen = next((i for i, option in enumerate(choices) if option['value'] == value), 0)
                if choices:
                    widget.current(chosen)
                getter = lambda: choices[widget.current()]['value'] if choices else ''
            elif kind == 'multiline':
                widget = tk.Text(self.body, width=20, height=4, wrap='word', undo=True)
                widget.insert('1.0', value)
                getter = lambda: widget.get('1.0', 'end-1c')
            else:
                widget = ttk.Entry(self.body)
                widget.insert(0, value)
                getter = widget.get
        widget.pack(fill='x', pady=3)
        self.inputs[spec['key']] = getter
        self.editors.append(widget)

    def calendar(self, data):
        month = data['month']
        year, number = map(int, month.split('-'))
        start, days = calendar.monthrange(year, number)
        ttk.Label(self.body, text=month, anchor='center', style='Title.TLabel').pack(fill='x', pady=(6, 0))
        grid = ttk.Frame(self.body)
        grid.pack(fill='x', pady=8)
        names = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
        by_day = {row['day']: row for row in data['rows'] if row.get('day')}
        for index, name in enumerate(names):
            grid.columnconfigure(index, weight=1, uniform='day')
            ttk.Label(grid, anchor='center', text=tr(name)[:2]).grid(row=0, column=index, sticky='ew')
        cells = {}
        for day in range(1, days+1):
            week, col = divmod(start + day - 1, 7)
            row = by_day.get(day)
            if row and row.get('action'):
                cell = self.action_button(grid, row['action'])
                cell.configure(text=str(day), width=2, compound='top')
                cells[day] = cell
                if row.get('thumb'):
                    photo = self.photo(row, 32)
                    if photo:
                        cell.configure(image=photo)
                cell.bind('<FocusIn>', lambda _, row=row: self.status.configure(text=summary(row)))
            else:
                cell = ttk.Label(grid, text=str(day), anchor='center', style='Muted.TLabel')
            cell.grid(row=week + 1, column=col, pady=2, sticky='nsew')

        def move(day, delta):
            while 1 <= (day := day+delta) <= days:
                if day in cells:
                    cells[day].focus_set()
                    break
            return 'break'
        for day, cell in cells.items():
            for arrow, delta in [('Up', -7), ('Down', 7), ('Left', -1), ('Right', 1)]:
                cell.bind('<'+arrow+'>', lambda _, day=day, delta=delta: move(day, delta))

    def table(self, entry):
        rows = entry.data['rows']
        box = ttk.Frame(self.body)
        box.pack(fill='both', expand=True, pady=4)
        style = ttk.Style(self.window)
        height = max(48, 2 * nametofont('TkDefaultFont', self.window).metrics('linespace') + 10)
        style.configure('Cloud.Treeview', rowheight=height)
        tree = self.tree = ttk.Treeview(box, show='tree', selectmode='browse',
                                        style='Cloud.Treeview', height=min(len(rows), 8))
        tree.column('#0', minwidth=80)
        scroll = ttk.Scrollbar(box, command=tree.yview)
        scroll.pack(side='right', fill='y')
        tree.pack(fill='both', expand=True)
        def scrolled(first, last):
            scroll.set(first, last)
            self.queue_images()
        tree.configure(yscrollcommand=scrolled)
        tree.bind('<Map>', self.queue_images)
        for i, row in enumerate(rows):
            tree.insert('', 'end', iid=str(i), text=summary(row))
        detail = ttk.Label(self.body, wraplength=560, justify='left')
        detail.pack(fill='x', pady=(3, 0))
        graph = ttk.Progressbar(self.body, maximum=1)
        controls = FlowFrame(self.body)
        controls.pack(fill='x', pady=(4, 0))

        def selected():
            if self.tree is tree and tree.selection():
                return rows[int(tree.selection()[0])]
            return {}

        def activate(event):
            if event.type == tk.EventType.ButtonPress and not tree.identify_row(event.y):
                return
            row = selected()
            if row.get('action'):
                self.invoke(row['action'])
            elif row.get('actions'):
                menu()
            return 'break'

        def menu(event=None):
            if self.tree is not tree:
                return
            if event is not None and event.type == tk.EventType.ButtonPress:
                ident = tree.identify_row(event.y)
                if not ident:
                    return
                tree.selection_set(ident)
            row = selected()
            actions = ([row['action']] if row.get('action') else []) + list(row.get('actions') or ())
            if actions:
                popup_menu(self.window, [(item['title'], lambda item=item:
                    self.invoke(item) if self.tree is tree else None) for item in actions], anchor=tree, event=event)
            return 'break'

        def change(_):
            row = selected()
            if not row:
                return
            for child in controls.winfo_children():
                child.destroy()
            detail.configure(text='\n'.join(x for x in (row['title'], row.get('detail')) if x))
            if row.get('value') is not None:
                graph.configure(value=row['value'])
                graph.pack(fill='x', before=controls)
            else:
                graph.pack_forget()
            if row.get('action'):
                self.action_button(controls, row['action'])
            if row.get('actions'):
                ttk.Button(controls, text=tr('More')+' ⋯', command=menu)
            controls.arrange()

        tree.bind('<<TreeviewSelect>>', change)
        tree.bind('<Double-Button-1>', activate)
        tree.bind('<Return>', activate)
        for sequence in ('<Button-3>', '<Button-2>', '<Control-Button-1>', '<Shift-F10>'):
            tree.bind(sequence, menu)
        if entry.selected and tree.exists(entry.selected):
            tree.selection_set(entry.selected)
            tree.focus(entry.selected)
        else:
            index = next((i for i, row in enumerate(rows) if row.get('selected')), 0)
            tree.selection_set(str(index))
            tree.focus(str(index))
            if index:
                entry.first = max(0, index-3)

    def photo(self, row, size):
        key = (id(row), size)
        if key not in self.images:
            cache = getattr(self.app, 'avatar_images', {})
            cached = cache.get((self.account, row.get('avatar'), 'avatar')) if not row.get('thumb') else None
            self.images[key] = cached or thumbnail(row, size, self.window)
        return self.images[key]

    def queue_images(self, event=None):
        if self.tree and not self.closed and self.image_job is None:
            self.image_job = self.window.after(20, self.load_images)

    def load_images(self):
        self.image_job = None
        if not self.tree or not self.valid():
            return
        rows = self.stack[-1].data['rows']
        # Only retain photos close to the visible range. This bounds Tk image
        # storage even if the user paginates through thousands of results.
        ids = visible_tree_rows(self.tree, overscan=3)
        visible = {id(rows[int(i)]) for i in ids}
        stale = [item for item in self.images if item[1] == 38 and item[0] not in visible]
        for key in stale:
            self.images.pop(key)
        amount = 0
        for ident in ids:
            row = rows[int(ident)]
            if (not row.get('avatar') and not row.get('thumb')) or (id(row), 38) in self.images:
                continue
            photo = self.photo(row, 38)
            if photo:
                self.tree.item(ident, image=photo)
            amount += 1
            if amount >= 3:
                self.queue_images()
                break


def update_peer(app, peer, account, backend, data):
    if not peer:
        return
    root = getattr(app,'_linked_owner',None) or app
    for owner in (root, *getattr(root, '_app_windows', ())):
        if not account_current(owner, account, backend):
            continue
        chat = getattr(owner, '_chat_by_id', {}).get(peer)
        if isinstance(data.get('protected'), bool):
            if chat is not None and hasattr(chat, 'protected'):
                chat.protected = data['protected']
            if data['protected']:
                from .desktop_media_lifetime import revoke
                revoke(owner, account, peer)
                for popup in tuple(getattr(owner, 'popups', ())):
                    if getattr(popup,'_message_scope', None) == (account, peer) and popup.winfo_exists():
                        popup.destroy()
        if 'member_tag' in data and data.get('user_id'):
            for view in (owner, *getattr(owner, '_chat_windows', ())):
                if view.active != peer or view.ui_account != account or getattr(view, 'closed', False):
                    continue
                changed = False
                for item in view.messages:
                    if item.sender_id == data['user_id']:
                        item.member_tag = data['member_tag']
                        changed = True
                if changed:
                    if hasattr(view, 'request_message_render'):
                        view.request_message_render(False)
                    else:
                        view.request_render()
        if isinstance(data.get('forum_as_messages'), bool):
            enabled = data['forum_as_messages']
            if chat is not None and hasattr(chat, 'forum_as_messages'):
                chat.forum_as_messages = enabled
            if owner.active == peer:
                from .desktop_forums import forum_pane
                pane = forum_pane(owner)
                if pane and enabled and pane.current(peer):
                    pane.view_as_messages()
                elif pane and not enabled and not pane.shown():
                    pane.show(peer)


def navigate(view, destination):
    """Reuse the normal profile, story, topic and message viewers."""
    peer = destination['peer']
    ident = destination.get('id')
    topic = destination.get('topic_id')
    if destination.get('profile'):
        view.show_contact_profile(peer)
    elif destination.get('story'):
        from .story_actions import story_item
        from .desktop_saved import identity
        account, backend = view.ui_account, view.service.backend
        def fetched(story):
            if not account_current(view, account, backend) or is_locked(view):
                return
            from telethon import types
            kind = 'image' if isinstance(story.media, types.MessageMediaPhoto) else 'video'
            size = getattr(getattr(story.media, 'document', None), 'size', 0) or 0
            seen = None if destination.get('own') or peer == identity(view) else SimpleNamespace(peer=peer, id=story.id)
            view.media_dialog(story.media, tr('Historia'), kind, story.caption or '', size,
                              story=seen, peer=peer, message=story, story_name=destination.get('name') or '')
        item = destination.get('story_info')
        if item is not None and item.id == destination['story']:
            fetched(item)
        else:
            view.call(story_item(backend.client, peer, destination['story']), fetched, tr('Loading...'))
    elif topic and getattr(view, 'topic_id', None) != topic and not hasattr(view, 'topic_id'):
        from .desktop_forums import open_in_topic
        if not open_in_topic(view, peer, ident, topic):
            view.jump_message(ident, peer)
    elif ident:
        if hasattr(view, 'notebook'):
            view.notebook.select(view.chat_page)
        view.jump_message(ident, peer)
    else:
        account, backend = view.ui_account, view.service.backend
        def loaded(chat):
            if account_current(view, account, backend) and not is_locked(view):
                view.open_resolved(chat)
        view.call(backend.resolve_chat(peer), loaded, tr('Loading...'))


def capabilities(view, peer):
    from .chat_capabilities import chat_capabilities
    owner = getattr(view, 'app', view)
    chat = getattr(owner, '_chat_by_id', {}).get(peer) if owner.ui_account == view.ui_account else None
    return chat_capabilities(view, peer, chat=chat)


def manages(view, peer):
    if not peer or peer >= 0:
        return False
    caps = capabilities(view, peer)
    return bool(caps.creator or getattr(caps.entity, 'admin_rights', None))


def can_choose_sender(view, peer):
    from telethon import types, utils
    return bool(peer and utils.resolve_id(peer)[1] is types.PeerChannel and capabilities(view, peer).writable)


def can_use_shortcuts(view, peer):
    return bool(peer and peer > 0 and not view.demo and not getattr(view, 'thread_id', None)
                and (caps := capabilities(view, peer)).kind == 'user' and caps.allows('send_text')
                and caps.premium)


def entries(view, *, composer=False):
    from .secret_chats import is_secret_peer
    peer, topic = view.active, getattr(view, 'topic_id', None)
    if not peer or view.demo or is_secret_peer(peer) or getattr(view, 'thread_id', None):
        return []
    account, backend = view.ui_account, view.service.backend

    def open_tool(page):
        if view.active == peer and account_current(view, account, backend):
            show(view, page, peer, topic, scoped=True)

    pages = []
    if can_choose_sender(view, peer):
        pages.append('identity')
    if can_use_shortcuts(view, peer):
        pages.append('shortcuts')
    if composer:
        from .desktop_composition import composer_entries
        extras = composer_entries(view, capabilities(view, peer))
    else:
        extras = []
        pages.append('calendar')
        caps = capabilities(view, peer)
        if caps.kind == 'group':
            pages.append('tags')
            if getattr(caps.entity, 'forum', False):
                pages.append('forum_view')
        if caps.kind == 'user' or manages(view, peer):
            pages.append('protect')
        if manages(view, peer):
            pages.extend(('admin', 'invites', 'moderation'))
        from .capability_cache import cached_stats
        if cached_stats(backend, peer):
            pages.append('stats')
        pages.append('tools')
    return [(action_text(page, title(page)), lambda page=page: open_tool(page)) for page in pages] + extras


def install_composer(view):
    if not view.demo and isinstance(getattr(view, 'history', None), tk.Text):
        from .desktop_composition import guard_history
        guard_history(view)
    if view.demo or getattr(view, 'thread_id', None) or not isinstance(view.editor, tk.Text):
        return
    toolbar = getattr(view, 'media_controls', None)
    if toolbar is None:
        if not hasattr(view, 'composer_controls'):
            return
        # A detached topic already has five commands across its title bar.
        # Keep the new controls at the editor and wrap on narrow screens.
        toolbar = FlowFrame(view.editor.master)
        toolbar.pack(fill='x', before=view.editor, padx=6)
        def menu():
            from .desktop_composition import composer_entries
            popup_menu(view.root, entries(view) + composer_entries(view, capabilities(view, view.active)), anchor=tools)
        tools = ttk.Button(toolbar, text='⋯', width=3, command=menu)
        tools.pack(side='left')
    from .desktop_composition import install
    install(view, toolbar)
    button = view._sender_button = ttk.Button(toolbar)
    button.flow_hidden = True
    def slash(event):
        # Intercept the trigger before Tk inserts it, leaving the draft untouched.
        if (event.char == '/' and not view.editor.get('1.0', 'end-1c')
                and can_use_shortcuts(view, view.active) and show(view, 'shortcuts', view.active, scoped=True)):
            return 'break'
    view.editor.bind('<KeyPress-slash>', slash, add='+')
    sync_sender(view)


def sync_sender(view):
    hint = getattr(view, '_composition_hint', None)
    if hint:
        hint()
    button = getattr(view, '_sender_button', None)
    if button is None or not button.winfo_exists():
        return
    peer = view.active
    if not can_choose_sender(view, peer):
        if not button.flow_hidden:
            button.flow_hidden = True
            button._context = button.image = None
            if isinstance(button.master, FlowFrame):
                button.master.arrange()
            else:
                button.pack_forget()
        return
    from .send_as import selection
    account, backend = view.ui_account, view.service.backend
    sender, name = selection(backend, peer)
    context = account, peer, sender, name
    if getattr(button, '_context', None) == context:
        return
    button._context = context
    button.flow_hidden = False
    button.image = thumbnail(dict(avatar=sender, title=name or str(sender)), 24, button) if sender else None
    def choose():
        if view.active == peer and account_current(view, account, backend):
            show(view, 'identity', peer, getattr(view, 'topic_id', None), scoped=True)
    button.configure(text=(name[:18] + '…' if len(name) > 19 else name or title('identity')) + ' ▾',
                     command=choose, image=button.image or '', compound='left')
    if isinstance(button.master, FlowFrame):
        button.master.arrange()
    else:
        button.pack(side='left')


def refresh_senders(view):
    if not getattr(view, 'ui_account', None):
        return
    owner = getattr(view, 'app', view)
    root = getattr(owner, '_linked_owner', None) or owner
    for app in (root, *getattr(root, '_app_windows', ())):
        for candidate in (app, *getattr(app, '_chat_windows', ())):
            if getattr(candidate, 'ui_account', None) == view.ui_account and not getattr(candidate, 'closed', False):
                sync_sender(candidate)


def direct_sender(backend, peer):
    """Capture a non-queued send at the click, not when a worker eventually starts."""
    from . import send_as
    author = send_as.selection(backend, peer)[0]
    async def deliver(method, *args, **kwargs):
        # Create the inner coroutine only when running. The linked window can
        # cancel this job before the worker has had a chance to start it.
        from . import outbox
        above = kwargs.pop('caption_above', False)
        token = None
        if above:
            outbox.install()
            token = outbox._ABOVE.set(True)
        try:
            if author is None:
                return await method(*args, **kwargs)
            result = await send_as.deliver(backend, peer, author, method(*args, **kwargs))
            send_as.consume(backend, peer, author)
            return result
        finally:
            if token is not None:
                outbox._ABOVE.reset(token)
    def send(method, *args, **kwargs):
        if author is None and not kwargs.get('caption_above'):
            return method(*args, **kwargs)
        return deliver(method, *args, **kwargs)
    return send
