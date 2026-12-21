"""Per-window chat-list title and account badge, sourced from the signed-in profile."""
from datetime import datetime, timezone
import time
import tkinter as tk
from tkinter import font, ttk

from .app_lock import is_locked
from .desktop_features import account_label
from .i18n import tr
from .startup_look import display_name


def account_user(app, account):
    service = getattr(app.service, 'services', {}).get(account)
    backend = getattr(service, 'backend', None)
    if backend is None and account == app.ui_account:
        backend = getattr(app.service, 'backend', None)
    user = getattr(getattr(backend, 'account_profile', None), 'user', None)
    identity = getattr(app.service, 'entries', {}).get(account, {}).get('user_id')
    if user and identity and user.id == identity:
        return user, backend
    return None, None


def status_changed(app, account, peer, status):
    user, _ = account_user(app, account)
    if user is not None and peer == user.id:
        user.emoji_status = status
        heading = getattr(app, 'list_heading', None)
        if heading and account == app.ui_account:
            heading.refresh()


def heading_info(app):
    prefs = app.preferences.values
    title = display_name(prefs)
    current = app.ui_account
    locked = is_locked(app) or app.stage != 'ready'
    mode = prefs.get('list_title_mode', 'app')
    if mode == 'chats':
        title = tr('Chats')
    elif mode == 'account' and not locked:
        title = account_label(app, current, title) or title
    elif mode == 'custom':
        title = prefs.get('list_title') or title
    if locked or prefs.get('ascii_text') or not prefs.get('list_status', True):
        return title, None, None, None
    me, backend = account_user(app, current)
    status = getattr(me, 'emoji_status', None)
    document = getattr(status, 'document_id', None)
    until = getattr(status, 'until', None)
    if isinstance(until, datetime):
        until = (until if until.tzinfo else until.replace(tzinfo=timezone.utc)).timestamp()
    if not document or (until is not None and until <= time.time()):
        return title, None, None, None
    return title, document, until, backend


class ListHeading:
    """Reserve space for the badge and search hint before fitting long custom titles."""

    def __init__(self, app, sidebar):
        self.app = app
        self.row = ttk.Frame(sidebar)
        self.row.pack(fill='x', pady=(0, 3))
        self.label = ttk.Label(self.row)
        self.face = font.Font(root=sidebar, font=ttk.Style(sidebar).lookup('TLabel', 'font') or 'TkDefaultFont')
        self.face.configure(weight='bold')
        self.label.configure(font=self.face)
        self.hint = ttk.Label(self.row, text=tr('Buscar chats'), style='Muted.TLabel')
        self.badge = ttk.Label(self.row)
        self.row.configure(height=max(self.face.metrics('linespace'), self.hint.winfo_reqheight(), 22))
        self.row.bind('<Configure>', self.layout)
        self.row.bind('<Destroy>', self.cancel, add='+')
        self.timer = self.key = None
        self.title = ''
        self.document = None
        self.refresh()

    def cancel(self, _=None):
        if self.timer is not None:
            self.row.after_cancel(self.timer)
            self.timer = None

    def refresh(self):
        if not self.row.winfo_exists():
            return
        title, document, until, backend = heading_info(self.app)
        from .appearance import app_palette
        accent = app_palette(self.app.preferences.values)['strong']
        key = self.app.ui_account, title, document, until, id(backend), accent
        if self.key == key:
            return
        self.key = key
        self.cancel()
        self.title, self.document = title, document
        self.badge._emoji_request = object()
        self.badge.configure(image='', text='★' if document else '', foreground=accent)
        self.badge._status_badge = True
        self.badge.image = None
        if document:
            self.app.label_emoji(self.badge, document, self.app.ui_account, backend)
            if until is not None:
                def expired():
                    self.timer = self.key = None
                    self.refresh()
                self.timer = self.row.after(max(1, min(2147483647, int((until-time.time())*1000)+1)), expired)
        self.layout()

    def layout(self, _=None):
        width = self.row.winfo_width()
        if width < 2:
            return
        hint = self.hint.winfo_reqwidth()
        if width >= hint + 132:
            self.hint.place(relx=1, rely=0.5, anchor='e')
            width -= hint + 8
        else:
            self.hint.place_forget()
        room = max(0, width - (26 if self.document else 0))
        title = self.title
        if self.face.measure(title) + 4 > room:
            lo, hi = 0, len(title)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if self.face.measure(title[:mid] + '…') + 4 <= room:
                    lo = mid
                else:
                    hi = mid-1
            title = title[:lo] + '…'
        label_width = min(room, self.face.measure(title) + 4)
        self.label.configure(text=title)
        self.label.place(x=0, rely=0.5, anchor='w', width=label_width)
        if self.document:
            self.badge.place(x=label_width+3, rely=0.5, anchor='w', width=22)
        else:
            self.badge.place_forget()


def chat_gradient(app, header):
    """Reuse the theme's layouts. Only the frame and label backgrounds change,
    leaving the actual title, avatar, controls, bindings and metrics intact."""
    if not app.preferences.values.get('chat_top_gradient'):
        return
    from .appearance import app_palette, blend
    palette = app_palette(app.preferences.values)
    style = ttk.Style(header)
    # A Tk theme owns its elements for the lifetime of the interpreter. Reuse
    # their tiny image strips across settings rebuilds and linked windows.
    owner = header._root()
    if not hasattr(owner, '_heading_strips'):
        owner._heading_strips = {}
    strips = owner._heading_strips
    start, end = palette['panel'], palette['bg']
    layout = []

    def prepare(widget):
        if not isinstance(widget, (ttk.Frame, ttk.Label)):
            return
        base = widget.cget('style') or widget.winfo_class()
        original = style.layout(base)
        if len(original) != 1 or not original[0][0].endswith('.border'):
            return
        name = f'TGHeader{len(layout)}.{base}'
        key = style.theme_use(), name
        if key not in strips:
            image = tk.PhotoImage(master=header, width=1, height=1)
            element = name + '.gradient'
            style.element_create(element, 'image', image, width=1, height=1, sticky='nswe')
            style.layout(name, [(element, original[0][1])])
            strips[key] = image
        widget.configure(style=name)
        layout.append((widget, strips[key]))
        for child in widget.winfo_children():
            prepare(child)

    prepare(header)
    previous = {}

    pending = False

    def paint():
        nonlocal pending
        pending = False
        height = header.winfo_height()
        if height < 2:
            return
        top = header.winfo_rooty()
        for widget, image in layout:
            if not widget.winfo_exists():
                continue
            offset, size = widget.winfo_rooty() - top, widget.winfo_height()
            if previous.get(widget) == (offset, size, height):
                continue
            previous[widget] = (offset, size, height)
            image.configure(height=size)
            image.put(' '.join('{' + blend(start, end, min(1, max(0, (offset+i)/(height-1)))) + '}'
                               for i in range(size)))

    def schedule(_=None):
        nonlocal pending
        if not pending:
            pending = True
            header.after_idle(paint)

    for widget, _ in layout:
        widget.bind('<Configure>', schedule, add='+')
    schedule()
