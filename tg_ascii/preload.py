"""Prepare everything at startup (1.5, Settings › Customization, off by default).

Startup takes longer, in exchange for a smoother session afterwards: once the
chat list is loaded, TG-ASCII prepares in the background, in order,

1. the profile photos and latest messages of the first chats, interleaved
   to avoid waiting for every avatar before warming the first conversation;
2. the custom emoji and stickers those messages use;
3. the remaining profile photos, decoded at list size.

A progress bar with "Skip" is shown at the top. Requests are sequential and
spaced, a FLOOD_WAIT stops preparation, and switching account or
closing the app cancels the rest. Nothing is sent or marked as read.
"""
import asyncio
import tkinter as tk
from tkinter import ttk

from telethon import errors

from .i18n import tr
from .preferences import animated_emoji_enabled

HISTORY_CHATS = 25
SPACING = 0.25


def enabled(app):
    return bool(app.preferences.values.get('preload_startup', False)) and not app.demo


def maybe_start(app):
    """Called once per account after its first chat list load."""
    if not enabled(app) or getattr(app, '_chat_only', False):
        return
    done = app.__dict__.setdefault('_preloaded_accounts', set())
    if app.ui_account in done:
        return
    done.add(app.ui_account)
    stop(app)
    app._preloader = Preloader(app)
    app._preloader.start()


def stop(app):
    current = getattr(app, '_preloader', None)
    if current is not None:
        current.cancel()
        app._preloader = None


class Preloader:
    def __init__(self, app):
        self.app = app
        self.account = app.ui_account
        self.backend = app.service.backend
        self.cancelled = False
        self.frame = None
        self.total = self.done = 0
        self.future = None

    # -- Tk side -----------------------------------------------------------
    def valid(self):
        app = self.app
        return (not self.cancelled and not app.closed and not app.closing
                and app.ui_account == self.account and app.service.backend is self.backend)

    def show(self):
        app = self.app
        frame = ttk.Frame(app.root, padding=(10, 4))
        try:
            frame.pack(fill='x', before=app.viewport)
        except tk.TclError:
            frame.pack(fill='x')
        self.label = ttk.Label(frame, text=tr('Preparing TG-ASCII for a smoother experience...'))
        # Reserve the action first. Long translations and larger fonts used
        # to consume the entire row before Tk could place the Skip button.
        frame.columnconfigure(0, weight=1)
        self.label.grid(row=0, column=0, sticky='ew')
        skip = ttk.Button(frame, text=tr('Skip'), command=self.cancel, width=-1)
        skip.grid(row=0, column=1, rowspan=2, sticky='e', padx=(8, 0))
        self.bar = ttk.Progressbar(frame, length=100, mode='determinate', maximum=100)
        self.bar.grid(row=1, column=0, sticky='ew')
        def fit(event):
            wrap = max(60, event.width - skip.winfo_reqwidth() - 32)
            if wrap != getattr(self, '_label_wrap', None):
                self._label_wrap = wrap
                self.label.configure(wraplength=wrap)
        frame.bind('<Configure>', fit, add='+')
        self.frame = frame

    def progress(self, _=None):
        if self.frame is None or not self.frame.winfo_exists():
            return
        value = int(self.done * 100 / self.total) if self.total else 100
        self.bar['value'] = value
        self.label.configure(text=tr('Preparing TG-ASCII for a smoother experience...') + f' {value}%')

    def finish(self, _=None):
        if self.frame is not None and self.frame.winfo_exists():
            self.frame.destroy()
        self.frame = None
        if self.valid():
            self.app.status.set(tr('TG-ASCII is ready.'))
            try:
                self.app.request_avatars()
            except Exception:
                pass

    def cancel(self):
        self.cancelled = True
        if self.future is not None:
            self.future.cancel()
        self.finish()

    def start(self):
        app = self.app
        chats = list(app.chats)
        self.total = len(chats) + min(len(chats), HISTORY_CHATS) * 2
        if not self.total:
            return
        self.show()
        self.future = app.worker.submit(self.run(chats), self.finish, lambda _: self.finish())

    def tick(self):
        self.done += 1
        self.app.worker.events.put((self.progress, None))

    # -- worker side -------------------------------------------------------
    async def run(self, chats):
        app, account, backend = self.app, self.account, self.backend
        player = getattr(app, 'animation_player', None)
        enabled = animated_emoji_enabled(app.preferences.values)
        async def avatar(chat):
            key = (account, chat.id, 'avatar')
            if key in getattr(app, '_avatar_pending', ()):
                return  # The foreground loader already owns this file.
            path = app.preview_dir / f'{account}-{chat.id}-avatar.jpg'
            if key not in app.preview_cache or not path.is_file():
                result = await asyncio.wait_for(backend.avatar(chat.id, path, entity=chat.entity), 20)
            else:
                result = path
            if result and player is not None and self.valid():
                px = getattr(app, '_avatar_px', None) or 30
                await asyncio.to_thread(player.prepare, result, (px, px), enabled)
            if result and self.valid():
                app.worker.events.put((lambda value: self.cache_avatar(key, value), result))

        async def history(chat):
            key = account, chat.id
            if chat.id == app.active or getattr(app, '_history_loading', None) == key:
                return
            messages = getattr(app, '_history_cache', {}).get(key)
            if messages is None:
                messages = await asyncio.wait_for(backend.history(chat.id), 20)
                if self.valid():
                    app.worker.events.put((self.cache_history, (chat.id, messages)))
            if self.valid():
                for message in messages:
                    for document_id, _ in getattr(message, 'custom_emojis', ()) or ():
                        if len(emoji_ids) >= 200:
                            return
                        emoji_ids.setdefault(document_id, None)

        emoji_ids = {}
        for index, chat in enumerate(chats):
            tasks = (avatar, history) if index < HISTORY_CHATS else (avatar,)
            for prepare in tasks:
                if not self.valid():
                    return
                try:
                    await prepare(chat)
                except errors.FloodWaitError:
                    # Do not continue another preparation step during a server wait.
                    return
                except Exception:
                    pass
                self.tick()
                await asyncio.sleep(SPACING if prepare is history else SPACING / 4)
            if index + 1 == min(len(chats), HISTORY_CHATS) and self.valid():
                if emoji_ids:
                    app.worker.events.put((self.warm_emoji, list(emoji_ids)))
                self.done += index + 1
                self.app.worker.events.put((self.progress, None))

    def cache_avatar(self, key, value):
        if not self.valid():
            return
        from .resources import cache_entries
        cache = self.app.preview_cache
        cache[key] = value
        while len(cache) > cache_entries(512):
            cache.pop(next(iter(cache)))

    def cache_history(self, item):
        if not self.valid():
            return
        peer, messages = item
        if peer == self.app.active:
            return  # The open chat already has fresher state.
        cache = self.app.__dict__.setdefault('_history_cache', {})
        key = self.account, peer
        if key in cache:
            return  # An empty foreground result also supersedes this preload.
        from .resources import history_chats
        limit = history_chats(40)
        if len(cache) < limit and messages:
            cache[key] = list(messages)[-200:]

    def warm_emoji(self, ids):
        if not self.valid():
            return
        for document_id in ids:
            try:
                self.app.emoji_art(document_id, self.account, self.backend, lambda _path: None)
            except Exception:
                pass
