"""One real conversation editor, shared between desktop sections."""
import tkinter as tk
from tkinter import ttk

from .app_lock import is_locked
from .i18n import tr
from .pane_memory import hidden_pane
from .rtl_ui import pane_order
from .preferences import SPLIT_SECTIONS as SECTIONS, normalize_split as normalize


def settings(parent, values):
    current = normalize(values.get('split_sections'))
    frame = ttk.LabelFrame(parent, text=tr('Double view by section'), padding=8)
    frame.pack(fill='x', pady=8)
    all_sections = tk.BooleanVar(frame, not current)
    widgets = {}
    def update():
        for key, (widget, _) in widgets.items():
            disabled = key == 'chats' or all_sections.get()
            widget.configure(state='disabled' if disabled else 'normal')
    for key, text in ((True, 'All sections'), (False, 'Choose sections')):
        ttk.Radiobutton(frame, text=tr(text), variable=all_sections,
                        value=key, command=update).pack(anchor='w')
    for key, text in SECTIONS.items():
        var = tk.BooleanVar(frame, not current or key in current.split(','))
        widget = ttk.Checkbutton(frame, text=tr(text), variable=var)
        widget.pack(anchor='w', padx=16)
        widgets[key] = (widget, var)
    ttk.Label(frame, text=tr('Chats always uses double view when it is on.'),
              wraplength=320).pack(fill='x', pady=4)
    update()
    def read():
        value = '' if all_sections.get() else ','.join(k for k, (_, v) in widgets.items() if v.get())
        return {'split_sections': normalize(value)}
    return read


class SplitSections:
    def __init__(self, app):
        self.app = app
        self.outer = ttk.Panedwindow(app.container, orient='horizontal')
        self.outer.pack(fill='both', expand=True)
        self.book = ttk.Notebook(self.outer)
        self.outer.add(self.book, weight=1)
        self.moving = False
        self.ready = False
        self.contacts = set()
        self.pending = None
        self.share = 0.47

    def start(self):
        self.ready = True
        self.book.bind('<<NotebookTabChanged>>', self.refresh, add='+')
        self.outer.bind('<Configure>', self.schedule, add='+')
        self.outer.bind('<Map>', self.schedule, add='+')
        self.outer.bind('<ButtonRelease-1>', self.remember, add='+')
        self.schedule()

    def schedule(self, event=None, delay=0):
        if self.pending is None and self.outer.winfo_exists():
            def follow():
                self.pending = None
                self.refresh()
            self.pending = (self.outer.after(delay, follow) if delay
                            else self.outer.after_idle(follow))

    def section(self):
        selected = self.book.select()
        for key in ('chats', 'news', 'stories', 'calls', 'settings'):
            name = {'chats': 'chat', 'stories': 'story', 'calls': 'call'}.get(key, key)
            if selected == str(getattr(self.app, name + '_page', None)):
                return key
        return None

    def allowed(self, key):
        selected = normalize(self.app.preferences.values.get('split_sections'))
        return key in SECTIONS and (not selected or key in selected.split(','))

    def contact_window(self, window):
        # Contacts stays a separate dialog. A manually selected destination
        # cancels restoration before the dialog's Destroy event runs.
        if self.allowed('contacts'):
            return
        self.contacts.add(window)
        def done(event):
            if event.widget is window:
                self.contacts.discard(window)
                self.schedule()
        window.bind('<Destroy>', done, add='+')
        self.refresh()

    def wide(self):
        return self.outer.winfo_width() >= 760 and not hidden_pane(self.app)

    def visible(self):
        if (not self.ready or self.contacts or self.moving or is_locked(self.app)
                or not self.app.chat_conversation.winfo_viewable()):
            return False
        key = self.section()
        if key == 'chats':
            return str(self.app.chat_conversation) in self.app.chat_panes.panes()
        return (self.allowed(key) and self.wide()
                and str(self.app.chat_conversation) in self.outer.panes())

    def remember(self, _):
        if len(self.outer.panes()) == 2:
            width = max(1, self.outer.winfo_width())
            position = self.outer.sashpos(0)
            if self.outer.panes()[0] != str(self.book):
                position = width - position
            self.share = position / width
            self.position()

    def position(self):
        if len(self.outer.panes()) != 2:
            return
        width = self.outer.winfo_width()
        position = min(width - 320, max(420, int(width * self.share)))
        self.outer.sashpos(0, position if self.outer.panes()[0] == str(self.book) else width - position)

    def detach(self):
        chat = self.app.chat_conversation
        for panes in (self.outer, self.app.chat_panes):
            if str(chat) in panes.panes():
                panes.forget(chat)

    def show_secondary(self):
        chat = self.app.chat_conversation
        if str(chat) not in self.outer.panes():
            self.detach()
            if pane_order(self.book, chat)[0] is chat:
                self.outer.insert(0, chat, weight=1)
            else:
                self.outer.add(chat, weight=1)
            # Tk initially uses the width of the previous parent (often the
            # entire notebook). Set the split again after it maps the pane.
            self.outer.after(30, self.position)
        self.position()

    def suspend(self):
        app = self.app
        if app.active is not None:
            app._split_return = (app.ui_account, app.service.backend, app.active)
            app.close_active_chat(_suspend=True)

    def refresh(self, event=None):
        app = self.app
        if (not self.ready or self.moving or self is not app._split
                or not self.outer.winfo_exists() or not self.outer.winfo_viewable()
                or self.outer.winfo_width() < 2 or not self.book.select()
                or app.stage != 'ready' or app.closing or app.closed
                or getattr(app, '_switching_account', False) or is_locked(app)):
            return
        self.moving = True
        try:
            target = getattr(app, '_split_return', None)
            if target and (app.active is not None or target[0] != app.ui_account
                           or target[1] is not app.service.backend):
                target = app._split_return = None
            section = self.section()
            wide = self.wide()
            show = not self.contacts and self.allowed(section) and (
                wide or (section == 'chats' and app.compact_conversation))
            if not show:
                self.suspend()
            if section == 'chats':
                if str(app.chat_conversation) in self.outer.panes():
                    self.outer.forget(app.chat_conversation)
                app.adapt_chat_layout()
            elif show and (app.active is not None or target):
                self.show_secondary()
            else:
                self.detach()
            if show and app.active is not None and event is not None:
                from .read_visibility import schedule
                schedule(app, 120)
            if not show or not target:
                return
            # Reopen only when the destination pane is really on screen.
            if (app.busy or not app.chat_conversation.winfo_viewable()
                    or app.chat_conversation.winfo_width() < 2):
                self.schedule(delay=100)
                return
            if (getattr(app, 'selection_kind', None) == 'chats'
                    or not any(c.id == target[2] for c in app.chats)):
                app._split_return = None
                self.schedule()
                return
            app._split_return = None
            app.choose_chat(_resume_peer=target[2])
        finally:
            self.moving = False
