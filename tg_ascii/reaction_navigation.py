"""Reaction navigation for the desktop chat and its separately owned windows."""
from .desktop_gestures import option
import time
import tkinter as tk

from .i18n import tr
from .read_visibility import visible_message_ids


def visible_pending(view, visible):
    """Only unread reactions in actually drawn rows. Never infer a read range."""
    eligible = set(visible)
    canvas = getattr(view, 'bubble_view', None) if getattr(view, '_canvas_chat_view', False) else None
    ids = []
    for msg in view.messages:
        if msg.id not in eligible or not getattr(msg, 'unseen_reaction', False):
            continue
        if canvas is not None:
            bounds = canvas.bbox(f'reaction:{msg.id}')
            if bounds:
                center = (bounds[1] + bounds[3]) / 2
                if not canvas.canvasy(0) <= center <= canvas.canvasy(canvas.winfo_height()):
                    continue
        ids.append(msg.id)
        if len(ids) == 100:
            break
    return tuple(ids)


def update_count(view, chat, previous, remaining, action, ids):
    """Update just the current topic and the corresponding portion of the forum badge."""
    topic = getattr(view, 'topic', None)
    if topic is not None:
        topic['unread_reactions'] = remaining
        if chat is not None:
            chat.unread_reactions = max(0, getattr(chat, 'unread_reactions', 0) - previous + remaining)
    elif chat is not None:
        chat.unread_reactions = remaining
    if action != 'next':
        seen = set(ids)
        for msg in view.messages:
            if (action == 'all' or msg.id in seen) and getattr(msg, 'unseen_reaction', False):
                msg.unseen_reaction = False


def center_reaction(view, ident):
    """Keep the reaction itself in view even for a message taller than the viewport."""
    if getattr(view, '_canvas_chat_view', False):
        canvas = view.bubble_view
        bounds = canvas.bbox(f'reaction:{ident}') or canvas.bbox(f'message:{ident}')
        if not bounds:
            return False
        height = canvas.winfo_height()
        region = canvas.cget('scrollregion').split()
        if not region:
            return False
        extent = max(1, float(region[-1]))
        canvas.yview_moveto(max(0, (bounds[1] + bounds[3] - height) / 2) / extent)
    else:
        text = view.history
        spans = text.tag_ranges(f'msg_{ident}')
        if not spans:
            return False
        text.see(spans[-1])
        pos = text.dlineinfo(spans[-1])
        if pos:
            lines = round((pos[1] - text.winfo_height() / 2) / max(1, pos[3]))
            text.yview_scroll(lines, 'units')
    return True


class ReactionNavigator:
    symbol = '♡'

    def __init__(self, view, parent):
        self.view, self.parent = view, parent
        self.key = self.busy = self.target = self.timer = self.hold = self.expiry = None
        self.count = 0
        self.blocked = None
        self.button = tk.Canvas(parent, width=48, height=54, borderwidth=0, highlightthickness=0,
                                takefocus=True, cursor='hand2')
        self.button.bind('<ButtonPress-1>', self.press)
        self.button.bind('<ButtonRelease-1>', self.release)
        self.button.bind('<Leave>', self.cancel_hold)
        self.button.bind('<Button-3>', self.menu)
        self.button.bind('<Button-2>', self.menu)
        self.button.bind('<Control-Button-1>', self.menu)
        self.button.bind('<Shift-F10>', self.menu)
        self.button.bind('<Return>', lambda _: self.request('next'))
        self.button.bind('<space>', lambda _: self.request('next'))
        self.button.bind('<FocusIn>', lambda _: self.button.configure(highlightthickness=1))
        self.button.bind('<FocusOut>', lambda _: self.button.configure(highlightthickness=0))
        parent.bind('<Map>', self.sync, add='+')
        parent.bind('<Destroy>', self.destroy, add='+')

    def cancel(self, name):
        job = getattr(self, name)
        if job is not None:
            try:
                self.parent.after_cancel(job)
            except tk.TclError:
                pass
            setattr(self, name, None)

    def destroy(self, event):
        if event.widget is self.parent:
            self.key = None
            for name in ('timer', 'hold', 'expiry'):
                self.cancel(name)

    def press(self, event):
        self.cancel('hold')
        self.hold = self.parent.after(option(self.parent, 'long_press_ms', 510), self.menu)

    def release(self, event):
        if self.hold is not None:
            self.cancel('hold')
            self.request('next')

    def cancel_hold(self, event):
        self.cancel('hold')

    def menu(self, event=None):
        self.cancel('hold')
        if self.busy or not self.focused():
            return
        from .app_dialogs import popup_menu
        key = self.key
        popup_menu(self.view.root, [(tr('Mark all reactions as read'),
                                    lambda: self.request('all') if self.key == key else None)], anchor=self.button)
        return 'break'

    def draw(self):
        from .appearance import app_palette
        colors = app_palette(self.view.preferences.values)
        button = self.button
        button.configure(bg=colors['bg'], highlightbackground=colors['strong'], highlightcolor=colors['strong'])
        button.delete('all')
        button.create_oval(3, 10, 45, 52, fill=colors['panel'], outline=colors['muted'])
        button.create_text(24, 32, text=self.symbol, font=('', 20), fill=colors['text'])
        width = 10 if self.count < 10 else 14 if self.count < 100 else 21
        button.create_oval(24-width, 0, 24+width, 19, fill='#287edc', outline='')
        button.create_text(24, 9, text=str(self.count) if self.count <= 999 else '999+', fill='white', font=('', 10, 'bold'))

    def context(self):
        view = self.view
        backend = view.service.backend if view.active and view.ui_account and not view.demo else None
        return view.ui_account, view.active, getattr(view, 'topic_id', None), backend

    def chat(self):
        view = self.view
        owner = getattr(view, 'app', view)
        if getattr(owner, 'ui_account', None) != view.ui_account or not view.active:
            return None
        known = getattr(owner, '_chat_by_id', None)
        if known is not None:
            return known.get(view.active)
        return next((chat for chat in getattr(owner, 'chats', ()) if chat.id == view.active), None)

    def focused(self):
        view = self.view
        if self.key is None or self.key != self.context() or not self.count or getattr(view, 'closed', False):
            return False
        try:
            if (not view.chat_visible() or getattr(view, 'loading', False) or not self.parent.winfo_viewable()
                    or getattr(view, 'stage', 'ready') != 'ready' or getattr(view, 'closing', False)):
                return False
            focused = view.root.focus_displayof()
            return focused is not None and focused.winfo_toplevel() == view.root.winfo_toplevel()
        except tk.TclError:
            return False

    def sync(self, event=None):
        view = self.view
        key = self.context()
        if self.key != key:
            for name in ('timer', 'hold', 'expiry'):
                self.cancel(name)
            self.key = key
            self.count = 0
            self.busy = self.target = self.blocked = None
        topic = getattr(view, 'topic', None)
        count = (topic.get('unread_reactions', 0) if topic is not None else getattr(self.chat(), 'unread_reactions', 0))
        if (not count or not key[-1] or view.demo or getattr(view, '_preview_only', False)
                or getattr(view, 'thread_id', None) or getattr(view, 'closed', False)):
            self.count = 0
            if self.button.winfo_manager():
                self.button.place_forget()
            return
        if self.count != count:
            self.count = count
            self.draw()
        down = getattr(view, 'down_button', None)
        bottom = -18 - down.winfo_reqheight() if down is not None and down.winfo_manager() else -12
        self.button.place(relx=1, rely=1, x=-27, y=bottom, anchor='se')
        self.button.tk.call('raise', self.button._w)
        self.schedule()

    def schedule(self):
        if self.busy is None and self.count:
            self.cancel('timer')
            self.timer = self.parent.after(260, self.check)

    def check(self):
        self.timer = None
        if not self.focused() or self.busy or time.monotonic() < getattr(self.view, '_read_hold_until', 0):
            return
        visible = visible_message_ids(self.view)
        if self.target is not None:
            if self.target in visible:
                ids = (self.target,)
                self.target = None
                self.cancel('expiry')
            else:
                return
        else:
            ids = visible_pending(self.view, visible)
        if not ids:
            self.blocked = None
        elif ids != self.blocked:
            self.request('seen', ids)

    def jump(self, ident):
        view = self.view
        self.target = ident
        self.cancel('expiry')

        def timeout():
            self.expiry = self.target = None
        self.expiry = self.parent.after(35000, timeout)
        if not center_reaction(view, ident):
            view.jump_message(ident, view.active)
            return
        self.revealed(ident)

    def revealed(self, ident):
        if self.target == ident and self.focused():
            center_reaction(self.view, ident)
            self.schedule()

    def request(self, action, ids=()):
        if self.busy or not self.focused() or action != 'seen' and self.target is not None:
            return
        from .unread_reactions import action as perform
        view, key, previous = self.view, self.key, self.count
        account, peer, topic, backend = key
        ticket = self.busy = object()

        def current():
            return self.busy is ticket and self.key == key and self.context() == key and not getattr(view, 'closed', False)

        def failed(error):
            if current():
                self.busy = None
                if action == 'seen':
                    self.blocked = ids
                else:
                    view.status.set(str(error))

        def loaded(response):
            if not current():
                return
            self.busy = None
            remaining = response['count']
            update_count(view, self.chat(), previous, remaining, action, ids)
            self.blocked = None
            if previous != remaining:
                owner = getattr(view, 'app', view)
                if owner.ui_account == account and hasattr(owner, 'render_chats'):
                    owner.render_chats()
            self.sync()
            if action == 'next' and response.get('id') and remaining and self.focused():
                self.jump(response['id'])
            elif action == 'seen' and ids and self.key == key:
                from .transitions import flash_message
                if view.chat_visible() and ids[0] in visible_message_ids(view):
                    flash_message(view, ids[0], reaction=True)

        view.worker.submit(perform(backend, peer, action=action, ids=ids, topic_id=topic, count=previous), loaded, failed)
