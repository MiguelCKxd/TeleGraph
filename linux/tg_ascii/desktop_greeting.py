"""Telegram's empty-dialog introduction, shared by the main and linked chat windows."""
import asyncio
import secrets
import time
import tkinter as tk
from tkinter import ttk

from telethon import errors, functions, types, utils

from .contact_profile import ProfileRequests
from .i18n import tr
from .text_layout import cluster_ends

# Telegram-iOS BusinessIntroSetupScreen and https://core.telegram.org/api/stickers#greeting-stickers
TITLE_LIMIT = 32
DESCRIPTION_LIMIT = 70


async def greeting(backend, peer):
    """Pick only after confirming an empty private history. A Business sticker takes precedence."""
    if peer <= 0 or peer == getattr(backend.client, '_self_id', None):
        return None
    data = await asyncio.wait_for(backend.profile(peer), 15)
    user = data.get('entity')
    if (not isinstance(user, types.User) or user.id != peer or user.bot or user.is_self or user.deleted
            or user.support or user.scam or data.get('blocked')):
        return None
    intro = data.get('business_intro')
    if not intro and getattr(user, 'send_paid_messages_stars', None):
        return None
    if getattr(user, 'contact_require_premium', False) and not getattr(getattr(backend, 'account_profile', None), 'premium', False):
        return None
    title = getattr(intro, 'title', '') or ''
    description = getattr(intro, 'description', '') or ''
    sticker = getattr(intro, 'sticker', None)
    if isinstance(sticker, types.Document):
        return title, description, sticker
    # A title or description without a custom sticker still gets a random greeting.
    now = time.monotonic()
    known = getattr(backend, '_greeting_pack', None)
    if not known or known[0] <= now:
        try:
            result = await asyncio.wait_for(backend.client(functions.messages.GetStickersRequest('👋⭐️', hash=0)), 15)
        except (OSError, asyncio.TimeoutError, errors.RPCError):
            return title, description, None
        docs = [doc for doc in getattr(result, 'stickers', ()) if isinstance(doc, types.Document)]
        if not docs:
            return title, description, None
        backend._greeting_pack = known = now + 1800, docs
    docs = known[1]
    previous = getattr(backend, '_last_greeting_id', None)
    chosen = secrets.choice([d for d in docs if d.id != previous] or docs)
    backend._last_greeting_id = chosen.id
    return title, description, chosen


def intro_input(title, description, document):
    title, description = title.strip(), description.strip()
    if len(cluster_ends(title)) > TITLE_LIMIT or len(cluster_ends(description)) > DESCRIPTION_LIMIT:
        raise ValueError(tr('Value out of range.'))
    sticker = None
    if document is not None:
        if not any(isinstance(a, types.DocumentAttributeSticker) for a in getattr(document, 'attributes', ())):
            raise ValueError(tr('Unavailable'))
        sticker = utils.get_input_document(document)
    return types.InputBusinessIntro(title, description, sticker=sticker) if title or description or sticker else None


async def update_intro(backend, intro):
    if not await backend.client(functions.account.UpdateBusinessIntroRequest(intro=intro)):
        raise ValueError(tr('Unavailable'))


def paint_sticker(jobs, app, widget, document, side, valid):
    from .animation import emoji_file
    from .telegram_extras import sticker_alt
    widget.configure(text=sticker_alt(document) or '👋')

    def painted(photo):
        if valid() and photo:
            widget.image = photo
            widget.configure(image=photo, text='')

    def loaded(path):
        if path and valid():
            app.request_photo(path, (side, side), painted, owner=widget, valid=valid)

    jobs.submit('art', emoji_file(app, document, jobs.account, jobs.backend, side=min(512, side * 2)), loaded, timeout=60)


def sync_greeting(view, *, confirmed=False):
    """A new visit gets one choice. Resizing, redrawing and refreshing a chat keep the current one."""
    previous = getattr(view, '_greeting_card', None)
    if previous is not None:
        if previous.current():
            previous.frame.lift()
            return
        previous.close()
    if not confirmed or getattr(view, 'messages', None) or getattr(view, 'demo', True):
        return
    peer = getattr(view, 'active', None)
    if (type(peer) is not int or peer <= 0 or getattr(view, 'thread', None) or getattr(view, 'topic_id', None)
            or getattr(view, '_preview_only', False)):
        return
    parent = getattr(view, 'history_canvas', None)
    if parent is None:
        parent = getattr(view, 'body', None)
    if not isinstance(parent, tk.Misc) or not parent.winfo_exists():
        return
    backend = view.service.backend
    if not callable(getattr(backend, 'profile', None)) or peer == getattr(getattr(backend, 'client', None), '_self_id', None):
        return
    view._greeting_card = card = GreetingCard(view, parent)
    card.jobs.submit('greeting', greeting(backend, peer), card.show, lambda _: card.close(), timeout=35)


class GreetingCard:
    def __init__(self, view, parent):
        self.view = view
        self.peer = view.active
        self.frame = ttk.Frame(parent, padding=12)
        self.jobs = ProfileRequests(view, self.frame, view.ui_account, view.service.backend)
        self.frame.bind('<Destroy>', self.destroyed, add='+')
        self.linked = hasattr(view, 'thread_id') and hasattr(view, 'app')

    def current(self):
        view = self.view
        return (not getattr(view, 'closed', False) and not getattr(view, 'closing', False)
                and getattr(view, '_greeting_card', None) is self and view.active == self.peer
                and not view.messages and not getattr(view, '_history_loading', None)
                and (not self.linked or view.valid()) and self.jobs.valid())

    def close(self):
        self.jobs.close()
        if self.frame.winfo_exists():
            self.frame.destroy()

    def destroyed(self, event):
        if event.widget is self.frame:
            self.jobs.close()
            if getattr(self.view, '_greeting_card', None) is self:
                self.view._greeting_card = None

    def show(self, result):
        if not self.current() or result is None:
            self.close()
            return
        title, description, sticker = result
        width = max(125, min(320, self.frame.master.winfo_width() - 64))
        ttk.Label(self.frame, text=title or tr('No messages yet'), style='Title.TLabel',
                  justify='center', wraplength=width).pack(pady=(0, 4))
        if description or sticker:
            ttk.Label(self.frame, text=description or tr('Send a message or tap the sticker'), justify='center',
                      wraplength=width).pack(pady=(0, 5))
        if sticker:
            from .sticker_picker import document_send_allowed
            button = ttk.Button(self.frame, command=lambda: self.send(sticker, button))
            if not document_send_allowed(self.view, self.peer, sticker):
                button.state(['disabled'])
            button.pack()
            side = max(64, min(160, width, self.frame.master.winfo_height() - 125))
            paint_sticker(self.jobs, self.view, button, sticker, side, self.current)
        self.frame.place(relx=.5, rely=.5, anchor='center')

    def send(self, sticker, button):
        from .sticker_picker import document_send_allowed
        view, account, peer = self.view, self.jobs.account, self.peer
        if not self.current() or view.busy or button.instate(['disabled']) or not document_send_allowed(view, peer, sticker):
            return
        button.state(['disabled'])
        reply = view.reply_to if self.linked else getattr(view, 'reply_drafts', {}).get((account, peer))

        def sent(message):
            if self.linked:
                if view.reply_to == reply:
                    view.reply(None)
                view.app.account_event((account, peer, message))
            else:
                view.clear_sent_reply(account, peer, reply)
                view.account_event((account, peer, message))
            if self.frame.winfo_exists():
                self.close()

        def failed(error):
            if self.current():
                button.state(['!disabled'])
                view.show_error(error)

        view.call(self.jobs.backend.send_sticker(peer, sticker, reply_to=reply), sent, tr('Enviando...'), failure=failed)


def edit_intro(app, profile, account, backend):
    """Choose, remove or replace a Telegram sticker without sending it from the picker."""
    if (app.demo or app.busy or account != app.ui_account or backend is not app.service.backend
            or not profile.get('is_self') or not profile.get('premium')):
        return
    from .sticker_picker import open_picker
    from .app_dialogs import scrollable
    window, outer = app.dialog('Business introduction', '490x580')
    content = scrollable(outer)
    jobs = ProfileRequests(app, window, account, backend)
    window.bind('<Destroy>', lambda e: jobs.close() if e.widget is window else None, add='+')
    original = profile.get('business_intro')
    title = app.field(content, 'Title', getattr(original, 'title', '') or '')
    ttk.Label(content, text=tr('Description')).pack(anchor='w')
    description = tk.Text(content, height=4, wrap='word')
    description.insert('1.0', getattr(original, 'description', '') or '')
    description.pack(fill='x', pady=4)
    remaining = ttk.Label(content, style='Muted.TLabel')
    remaining.pack(anchor='w')
    preview = ttk.Label(content)
    preview.pack(pady=5)
    selected = None

    def counts(*_):
        a, b = len(cluster_ends(title.get().strip())), len(cluster_ends(description.get('1.0', 'end-1c').strip()))
        remaining.configure(text=f"{tr('Title')} {a}/{TITLE_LIMIT}  ·  {tr('Description')} {b}/{DESCRIPTION_LIMIT}")
        confirm.configure(state='normal' if a <= TITLE_LIMIT and b <= DESCRIPTION_LIMIT else 'disabled')

    def choose(document):
        nonlocal selected
        if not jobs.valid():
            return
        selected = document
        preview.configure(text='', image='')
        remove.configure(state='normal' if document else 'disabled')
        if document:
            paint_sticker(jobs, app, preview, document, 100, lambda: jobs.valid() and selected is document)

    def save():
        if app.busy or not jobs.valid():
            return
        try:
            request = intro_input(title.get(), description.get('1.0', 'end-1c'), selected)
        except ValueError as exc:
            app.show_error(exc)
            return
        sticker = selected

        def done(_):
            if jobs.valid():
                profile['business_intro'] = types.BusinessIntro(request.title, request.description, sticker=sticker) if request else None
                window.destroy()
                app.status.set(tr('Perfil actualizado.'))

        app.call(update_intro(backend, request), done, tr('Guardando...'), grace=False)

    def reset():
        title.set('')
        description.delete('1.0', 'end')
        choose(None)
        counts()

    ttk.Button(content, text=tr('Stickers'), command=lambda: open_picker(app, on_choose=choose) if jobs.valid() else None).pack(fill='x')
    remove = ttk.Button(content, text=tr('Remove'), command=lambda: choose(None))
    remove.pack(fill='x', pady=4)
    ttk.Button(content, text=tr('Restore default'), command=reset).pack(fill='x')
    confirm = ttk.Button(outer, text=tr('Guardar'), command=save)
    confirm.pack(side='bottom', fill='x', pady=6)
    for field in (title.entry, description):
        field.bind('<KeyRelease>', counts, add='+')
        field.bind('<<Paste>>', lambda _: window.after_idle(counts), add='+')
    choose(getattr(original, 'sticker', None))
    counts()
