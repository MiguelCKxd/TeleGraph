"""Profile data fetched only when its tab is selected; no polling or bulk artwork."""
import tkinter as tk
from tkinter import ttk
from telethon import types, utils
from .i18n import tr
from .app_dialogs import messagebox
from .advanced_features import profile_feature_enabled
from .scrolling import FlowFrame
from .peer_tools import profile_music_search, profile_music_source


def choose_profile_music(app, owner, backend, valid, changed=None):
    """Select an existing, shareable Telegram audio message, including on an empty profile."""
    from .contact_profile import ProfileRequests
    if not valid() or app.demo or app.busy or not profile_feature_enabled(app, 'profile_music'):
        return
    window, frame = app.dialog('Add music', '540x420')
    requests = ProfileRequests(app, window, owner, backend)
    window.bind('<Destroy>', lambda event: requests.close() if event.widget is window else None, add='+')
    ttk.Label(frame, text=tr('Search music in your chats')).pack(anchor='w', pady=4)
    header = ttk.Frame(frame)
    header.pack(fill='x')
    query = ttk.Entry(header)
    query.pack(side='left', fill='x', expand=True)
    songs = []
    listing = tk.Listbox(frame, exportselection=False)
    status = ttk.Label(frame, wraplength=420)
    status.pack(side='bottom', fill='x', pady=6)

    def current():
        return requests.valid() and valid() and profile_feature_enabled(app, 'profile_music')

    def failed(error):
        status.configure(text=str(error))
        add.configure(state='normal' if songs else 'disabled')

    def search():
        if not current() or 'save' in requests.jobs:
            return
        text = query.get().strip()[:160]
        if 'search' in requests.jobs and text == getattr(query, 'previous', None):
            return
        query.previous = text
        songs.clear()
        listing.delete(0, 'end')
        status.configure(text=tr('Cargando...'))
        add.configure(state='disabled')

        def loaded(rows):
            if not current():
                return
            songs.extend(rows)
            for row in rows:
                name = ' – '.join(s for s in (row['performer'], row['title']) if s) or tr('Audio')
                listing.insert('end', app.text_display(name, True))
            status.configure(text=str(len(songs)) if songs else tr('No results.'))
            if songs:
                add.configure(state='normal')
        requests.submit('search', profile_music_search(backend.client, text), loaded, failed, timeout=20)

    def save():
        choice = listing.curselection()
        if not current() or not choice or 'save' in requests.jobs or app.busy:
            return
        row = songs[choice[0]]
        if not messagebox.askyesno(tr('Add to profile'), tr('Añadir al perfil') + '?', parent=window):
            return
        if not current() or row not in songs:
            return
        add.configure(state='disabled')
        status.configure(text=tr('Guardando...'))

        async def submit():
            doc = await profile_music_source(backend, row['peer'], row['message'], row['id'])
            if app.ui_account != owner or app.service.backend is not backend:
                return False
            return await backend.save_profile_music(doc)

        def saved(ok):
            if not ok:
                failed(tr('Error'))
                return
            window.destroy()
            app.status.set(tr('Saved.'))
            if changed and valid():
                changed()
        requests.submit('save', submit(), saved, failed)

    ttk.Button(header, text=tr('Search'), command=search).pack(side='right')
    query.bind('<Return>', lambda _: search())
    add = ttk.Button(frame, text=tr('Add to profile'), command=save)
    add.pack(side='bottom', fill='x', pady=6)
    scroll = ttk.Scrollbar(frame, command=listing.yview)
    scroll.pack(side='right', fill='y')
    listing.configure(yscrollcommand=scroll.set)
    listing.pack(fill='both', expand=True, pady=4)
    listing.bind('<Double-Button-1>', lambda _: save())
    listing.bind('<Return>', lambda _: save())
    query.focus_set()
    search()


class ProfileTabPane:
    def __init__(self, view, kind):
        self.view, self.app, self.kind = view, view.app, kind
        self.rows, self.cursor, self.more, self.loaded = [], '' if kind == 'gifts' else 0, True, False
        parent = view.pages[kind]
        content=ttk.Frame(parent);content.pack(fill='both',expand=True)
        self.listing = tk.Listbox(content, exportselection=False)
        self.listing.pack(side='left', fill='both', expand=True)
        scrollbar=ttk.Scrollbar(content,command=self.listing.yview);scrollbar.pack(side='right',fill='y')
        self.listing.configure(yscrollcommand=scrollbar.set)
        self.listing.bind('<Double-Button-1>', lambda _: self.open())
        self.listing.bind('<Return>', lambda _: self.open())
        if kind == 'profile_music':
            from .profile_player import ProfilePlayer
            self.player = ProfilePlayer(self, parent)
        self.status = ttk.Label(parent); self.status.pack(fill='x')
        buttons = FlowFrame(parent) if kind == 'profile_music' else ttk.Frame(parent)
        buttons.pack(fill='x', pady=8)
        ttk.Button(buttons, text=tr('Open'), command=self.open).pack(side='left')
        self.more_button=ttk.Button(buttons, text=tr('More'), command=lambda: self.fetch(True));self.more_button.pack(side='left')
        ttk.Button(buttons, text=tr('Actualizar'), command=self.fetch).pack(side='left')
        if view.profile.get('is_self') and kind in ('posts', 'profile_music'):
            ttk.Button(buttons, text=tr('Quitar del perfil'), command=self.remove).pack(side='right')
        if view.profile.get('is_self') and kind == 'profile_music':
            ttk.Button(buttons, text=tr('Add music'), command=lambda: choose_profile_music(
                self.app, view.account, view.backend, view.valid, view.refresh)).pack(side='left')
        if not view.profile.get('is_self') and kind == 'profile_music':
            ttk.Button(buttons, text=tr('Añadir al perfil'), command=self.add_music).pack(side='right')
        if view.profile.get('is_self') and kind == 'posts':
            ttk.Button(buttons, text=tr('Publish story'), command=self.app.new_story).pack(side='right')

    def fetch(self, more=False):
        view = self.view
        if not view.valid() or not profile_feature_enabled(self.app,self.kind) or self.app.demo or more and not self.more:
            return
        key = 'profile-tab:' + self.kind
        if key in view.requests.jobs:
            return
        self.status.configure(text=tr('Cargando...'))
        self.more_button.configure(state='disabled')
        cursor = self.cursor if more else ('' if self.kind == 'gifts' else 0)
        async def request():
            if self.kind == 'posts': return await view.backend.profile_posts(view.peer, cursor)
            if self.kind == 'profile_music': return await view.backend.profile_music(view.peer, cursor)
            if self.kind == 'similar':
                return {'items': await view.backend.similar_channels(view.peer), 'next': 0, 'more': False}
            result = await view.backend.profile_gifts(view.peer, cursor, include_hidden=bool(view.profile.get('is_self')))
            next_offset = getattr(result, 'next_offset', '') or ''
            return {'items': result.gifts, 'next': next_offset, 'more': bool(next_offset) and next_offset != cursor}
        def loaded(result):
            if not view.valid() or not profile_feature_enabled(self.app,self.kind):return
            if not more:
                if self.kind == 'profile_music':
                    self.player.stop()
                self.rows.clear(); self.listing.delete(0, 'end')
            def identity(item):
                if self.kind=='gifts':return (getattr(item,'saved_id',None),getattr(item,'msg_id',None),getattr(item,'date',None),item.gift.id)
                return item.id
            seen={identity(item) for item in self.rows}
            for item in result['items']:
                ident=identity(item)
                if ident not in seen:self.rows.append(item);seen.add(ident)
            self.cursor, self.more, self.loaded = result['next'], result['more'] and result['next']!=cursor, True
            self.more_button.configure(state='normal' if self.more else 'disabled')
            self.listing.delete(0, 'end')
            for item in self.rows:
                if self.kind == 'posts':
                    date = getattr(item, 'date', None)
                    label = (date.astimezone().strftime('%d/%m/%Y') + ' · ' if date else '') + (getattr(item, 'caption', '') or tr('Historia'))
                elif self.kind == 'similar': label = item.name
                elif self.kind == 'profile_music':
                    audio = next((a for a in item.attributes if isinstance(a, types.DocumentAttributeAudio)), None)
                    label = ' · '.join(v for v in (getattr(audio, 'performer', None), getattr(audio, 'title', None)) if v) or tr('Audio')
                else:
                    gift = item.gift
                    label = getattr(gift, 'title', None) or tr('Regalo') + ' #' + str(gift.id)
                    if getattr(gift, 'num', None): label += ' #' + str(gift.num)
                    if getattr(item, 'unsaved', False): label += ' · ' + tr('Oculto')
                self.listing.insert('end', self.app.text_display(label, True))
            self.status.configure(text=str(len(self.rows)) if self.rows else tr('No results.'))
        def failed(error):
            self.status.configure(text=str(error));self.more_button.configure(state='normal' if self.more else 'disabled')
        view.requests.submit(key, request(), loaded, failed)

    def selected(self):
        selection = self.listing.curselection()
        return self.rows[selection[0]] if selection and self.view.valid() and profile_feature_enabled(self.app,self.kind) else None

    def open(self):
        item = self.selected()
        if item is None or self.app.busy:
            return
        view = self.view
        if self.kind == 'similar':
            view.requests.submit('open-similar', view.backend.resolve_chat(item.id),
                                 lambda chat: self.app.open_resolved(chat) if not self.app.busy else None, self.app.show_error)
        elif self.kind == 'gifts':
            self.app.open_saved_gift(item, view.peer, own=bool(view.profile.get('is_self')))
        elif self.kind == 'profile_music':
            self.player.play(self.listing.curselection()[0])
        else:
            media = getattr(item, 'media', None)
            if media is None:
                self.status.configure(text=tr('Esta publicación ya no está disponible.')); return
            from .telegram_features import Story
            story = Story(utils.get_peer(view.peer), item.id, view.profile['name'], getattr(item, 'caption', '') or '', media)
            kind = 'image' if isinstance(media, types.MessageMediaPhoto) else 'video'
            self.app.media_dialog(media, tr('Historia'), kind, story.caption,
                                  getattr(getattr(media, 'document', None), 'size', 0) or 0, story=story,
                                  peer=view.peer, story_name=story.name)

    def add_music(self):
        item = self.selected()
        if item is None or self.kind != 'profile_music' or self.app.busy:
            return
        view = self.view
        if not messagebox.askyesno(tr('Añadir al perfil'), tr('Añadir al perfil') + '?', parent=view.window):
            return
        if view.valid() and not self.app.busy and 'profile-save-music' not in view.requests.jobs:
            view.requests.submit('profile-save-music', view.backend.save_profile_music(item),
                                 lambda ok: self.status.configure(text=tr('Saved.') if ok else tr('No se pudo completar la operacion ({error}).').format(error=tr('Música del perfil'))),
                                 self.app.show_error)

    def remove(self):
        item = self.selected()
        view = self.view
        if item is None or self.app.busy or not view.profile.get('is_self'):
            return
        if not messagebox.askyesno(tr('Quitar del perfil'), tr('¿Quitar este elemento del perfil?'), parent=view.window):
            return
        if not view.valid() or not profile_feature_enabled(self.app,self.kind) or self.app.busy:
            return
        async def operation():
            if self.kind == 'profile_music': return await view.backend.save_profile_music(item, remove=True)
            from telethon import functions
            return await view.backend.client(functions.stories.TogglePinnedRequest(
                await view.backend.client.get_input_entity(view.peer), [item.id], False))
        def removed(ok):
            if self.kind == 'profile_music':
                if ok:
                    view.refresh()
                else:
                    self.status.configure(text=tr('Error'))
            else:
                self.fetch()
        if 'profile-remove:' + self.kind not in view.requests.jobs:
            view.requests.submit('profile-remove:' + self.kind, operation(), removed, self.app.show_error)
