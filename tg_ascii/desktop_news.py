"""The news reader shares the account and navigation of the main notebook."""
import asyncio
import io
import time
import tkinter as tk
from tkinter import messagebox, ttk

from .i18n import tr
from .news_feed import news_ad_event, news_page
from .preferences import shows_preview


def translation_controls(parent, values, previous, change):
    """News has a server-side switch. Never send a change just for displaying a target."""
    from .desktop_tools import configured_target
    from .i18n import LANGUAGES
    from .message_translation import watch_language
    selected = configured_target(values)
    enabled = tk.BooleanVar(parent, value=bool(previous))
    label = tr('Traducir')
    if previous:
        label += ' · ' + LANGUAGES.get(previous, previous)
    toggle = ttk.Checkbutton(parent, text=label, variable=enabled)
    toggle.pack(anchor='w', pady=(8, 0))

    if selected:
        target = watch_language(selected)
        ttk.Label(parent, text=tr('Translation language') + ' · ' + LANGUAGES.get(target, LANGUAGES[selected]),
                  wraplength=390).pack(anchor='w')
        def read():
            return target
    else:
        # Keep support for manually entered Telegram language codes outside
        # the list of desktop interface translations.
        codes = list(LANGUAGES)
        choice = ttk.Combobox(parent, values=list(LANGUAGES.values()))
        default = previous or values.get('language', 'en')
        if default in LANGUAGES:
            choice.current(codes.index(default))
        else:
            choice.set(default)
        choice.pack(fill='x')
        def active():
            choice.configure(state='normal' if enabled.get() else 'disabled')
        toggle.configure(command=active)
        active()
        def read():
            index = choice.current()
            return watch_language(codes[index]) if index >= 0 else choice.get().strip()

    def save():
        value = read() if enabled.get() else ''
        if value != previous:
            change({'translate_to': value})
    ttk.Button(parent, text=tr('Guardar'), command=save).pack(pady=5)


class NewsTab:
    # Preserve the current viewport across short tab switches, never on disk.
    REUSE_SECONDS = 30
    MAX_WARM_ROWS = 100

    def __init__(self, app):
        self.app = app
        self.notebook = app.notebook
        self.page = ttk.Frame(self.notebook, padding=8)
        self.notebook.insert(1, self.page, text=tr('Noticias'))
        self.account = app.ui_account
        self.backend = app.service.backend
        self.section = 'added'
        self.request = None
        self.loaded_at = None
        self.loaded_client = None
        self.impression_job = None
        self.expiry_job = None
        self.generation = 0
        self.active = False
        self.rows = []
        self.seen = set()
        self.ad_rows = {}
        self.ad_views = set()
        self.ads = []
        self.next_ad = 0
        self.ad_gap = 1
        self.thumbnail = None
        self.cursor = None
        self.first = True
        self.finished = False
        self.listing = None
        self.notebook.bind('<<NotebookTabChanged>>', self.selected, add='+')

    def build(self):
        toolbar = ttk.Frame(self.page)
        toolbar.pack(fill='x')
        ttk.Button(toolbar, text='⚙ ' + tr('Ajustes'), command=self.settings).pack(side='left', padx=(0, 5))
        for section, label in [('added', 'Añadidos'), ('for_you', 'Para ti')]:
            ttk.Button(toolbar, text=tr(label), command=lambda s=section: self.choose(s)).pack(side='left')
        ttk.Button(toolbar, text='↻ ' + tr('Actualizar'), command=self.refresh).pack(side='right')
        self.status = ttk.Label(self.page, wraplength=420)
        self.status.pack(fill='x', pady=4)
        frame = ttk.Frame(self.page)
        frame.pack(fill='both', expand=True)
        from .desktop_alignment import explicit
        alignment = explicit(getattr(getattr(self.app, 'preferences', None), 'values', {}), 'align_news')
        self.listing = tk.Listbox(frame, exportselection=False)
        if alignment and 'justify' in self.listing.keys():
            self.listing._tg_fixed_anchor = True
            self.listing.configure(justify=alignment)
        self.listing.pack(side='left', fill='both', expand=True)
        scroll = ttk.Scrollbar(frame, command=self.listing.yview)
        scroll.pack(side='right', fill='y')

        def scrolled(first, last):
            scroll.set(first, last)
            self.schedule_impression()

        self.listing.configure(yscrollcommand=scrolled)
        self.detail = tk.Text(self.page, height=4, wrap='word', state='disabled')
        self.detail._tg_alignment = alignment
        self.detail.configure(yscrollcommand=lambda *_: self.schedule_impression())
        self.detail.pack(fill='x', pady=4)
        self.listing.bind('<<ListboxSelect>>', self.describe)
        self.listing.bind('<Return>', self.open)
        self.listing.bind('<Double-Button-1>', self.open)
        actions = ttk.Frame(self.page)
        actions.pack(fill='x')
        self.open_button = ttk.Button(actions, text=tr('Abrir publicación'), command=self.open)
        self.open_button.pack(side='left')
        self.more = ttk.Button(actions, text=tr('Cargar más'), command=self.load)
        self.more.pack(side='right')

    def same_session(self):
        from .app_lock import is_locked
        return (self.account == self.app.ui_account and self.backend is self.app.service.backend
                and self.app.stage == 'ready' and not self.app.closing and not is_locked(self.app))

    def visible(self):
        return (self.page.winfo_exists() and self.notebook.select() == str(self.page)
                and self.same_session())

    def warm(self):
        return (self.loaded_at is not None and self.same_session()
                and self.loaded_client is getattr(self.backend, 'client', None)
                and 0 < len(self.rows) <= self.MAX_WARM_ROWS
                and self.request is None and time.monotonic() - self.loaded_at < self.REUSE_SECONDS)

    def cancel_expiry(self):
        if self.expiry_job is not None:
            self.page.after_cancel(self.expiry_job)
            self.expiry_job = None

    def expire(self):
        self.expiry_job = None
        if not self.active and self.page.winfo_exists():
            self.reset()

    def reset(self):
        self.cancel_expiry()
        self.generation += 1
        self.loaded_at = self.loaded_client = None
        if self.impression_job is not None:
            self.page.after_cancel(self.impression_job)
            self.impression_job = None
        if self.request:
            self.request.cancel()
        self.request = None
        self.first, self.finished, self.cursor = True, False, None
        self.rows.clear()
        self.seen.clear()
        self.ad_rows.clear()
        self.ad_views.clear()
        self.ads.clear()
        self.listing.delete(0, 'end')
        self.describe()

    def selected(self, _event):
        if self.visible():
            if not self.active:
                self.cancel_expiry()
                self.active = True
                if self.listing is None:
                    self.build()
                if self.warm():
                    self.schedule_impression()
                    return
                if self.loaded_at is not None:
                    self.reset()
                self.load()
        elif self.page.winfo_exists() and (self.active or self.loaded_at is not None):
            self.active = False
            if not self.warm():
                self.reset()
            elif self.expiry_job is None:
                seconds = self.REUSE_SECONDS - (time.monotonic() - self.loaded_at)
                self.expiry_job = self.page.after(max(1, int(seconds * 1000)), self.expire)

    def settings(self):
        from .app_lock import is_locked
        from .news_feed import _read
        from .news_settings import change_request, feed, settings_json, news_interests
        if not self.visible() or is_locked(self.app) or feed is None:
            return
        client = self.backend.client
        window, frame = self.app.dialog('Noticias', '460x510')
        status = ttk.Label(frame, text=tr('Cargando...'), wraplength=390)
        status.pack(fill='x', pady=6)
        body = ttk.Frame(frame)
        body.pack(fill='both', expand=True)
        saving = False

        def current():
            return window.winfo_exists() and self.visible() and not is_locked(self.app) and self.backend.client is client

        def failed(error):
            nonlocal saving
            saving = False
            if current():
                status.configure(text=str(error))

        def show(settings):
            nonlocal saving
            saving = False
            if not current():
                return
            status.configure(text='')
            for child in body.winfo_children():
                child.destroy()

            def change(values):
                nonlocal saving
                if saving or not current():
                    return
                saving = True
                status.configure(text=tr('Cargando...'))
                async def apply():
                    result = await asyncio.wait_for(client(change_request(settings, values)), 25)
                    if 'selected' in values:
                        if result is not True:
                            raise ValueError(tr('No se pudieron cargar las noticias.'))
                        return settings
                    return settings_json(getattr(result, 'settings', result))
                def done(updated):
                    if current():
                        if 'section' in values:
                            self.section = updated['section']
                        self.refresh()
                        show(updated)
                self.app.worker.submit(apply(), done, failed)

            for key, label in [('include_archived', 'Incluir archivados'), ('expanded', 'Vista ampliada')]:
                value = tk.BooleanVar(master=window, value=settings[key])
                widget = ttk.Checkbutton(body, text=tr(label), variable=value,
                                         command=lambda k=key, v=value: change({k: v.get()}))
                widget.pack(anchor='w', pady=5)
            ttk.Label(body, text=tr('Noticias')).pack(anchor='w', pady=(8, 0))
            section = tk.StringVar(master=window, value=settings['section'])
            for key, label in [('added', 'Añadidos'), ('for_you', 'Para ti')]:
                ttk.Radiobutton(body, text=tr(label), variable=section, value=key,
                                command=lambda: change({'section': section.get()})).pack(anchor='w')
            translation_controls(body, self.app.preferences.values, settings['translate_to'], change)

            def interests(data):
                if not current():
                    return
                for child in body.winfo_children():
                    child.destroy()
                box = tk.Listbox(body, selectmode='multiple', exportselection=False)
                keys = []
                for item in data['categories']:
                    keys.append(item['id'])
                    box.insert('end', item['emoji'] + ' ' + item['title'])
                    if item['id'] in data['selected']:
                        box.selection_set(len(keys) - 1)
                box.pack(fill='both', expand=True)
                ttk.Button(body, text=tr('Guardar'),
                           command=lambda: change({'selected': [keys[i] for i in box.curselection()]})).pack(pady=5)
                ttk.Button(body, text=tr('Volver'), command=lambda: show(settings)).pack()
            ttk.Button(body, text=tr('Intereses'), command=lambda: self.app.worker.submit(
                news_interests(client), interests, failed) if current() and not saving else None).pack(pady=5)
        self.app.worker.submit(_read(client, feed.GetSettingsRequest()), lambda value: show(settings_json(value)), failed)

    def refresh(self, _event=None):
        """Start the current section again from the newest posts."""
        if self.visible():
            self.reset()
            self.load()

    def choose(self, section):
        if self.section != section:
            self.reset()
            self.section = section
            self.load()

    def load(self):
        if not self.visible() or self.request or self.finished:
            return
        client = getattr(self.backend, 'client', None)
        if client is None:
            self.status.configure(text=tr('Noticias no está disponible en esta cuenta.'))
            return
        generation = self.generation
        self.status.configure(text=tr('Cargando...'))
        self.more.configure(state='disabled')

        def current():
            if self.generation != generation or not self.page.winfo_exists():
                return False
            if not self.visible() or getattr(self.backend, 'client', None) is not client:
                self.reset()
                self.active = False
                return False
            return True

        def failed(_error):
            if current():
                self.request = None
                self.more.configure(state='normal')
                self.status.configure(text=tr('No se pudieron cargar las noticias.'))

        def loaded(page):
            if not current():
                return
            self.request = None
            if page['status'] != 'ok':
                labels = {'premium_required': 'Noticias requiere Telegram Premium.',
                          'unsupported': 'Esta versión no admite Noticias de Telegram.'}
                self.status.configure(text=tr(labels.get(page['status'], 'Noticias no está disponible en esta cuenta.')))
                return
            if self.first:
                self.loaded_at = time.monotonic()
                self.loaded_client = client
                policy = page['ad_policy']
                self.ads = list(page['sponsored'])
                self.next_ad = max(0, policy.get('first_after_posts') or 0)
                self.ad_gap = max(1, policy.get('posts_between') or 1)
            self.add_due_ad()
            for row in page['rows']:
                key = (row['peer'], row['id'])
                if key in self.seen:
                    continue
                self.seen.add(key)
                self.append(row, row['channel'], row['text'] or row['media'])
                self.add_due_ad()
            self.first = False
            self.cursor = page['cursor']
            self.finished = not page['more']
            self.more.configure(state='disabled' if self.finished else 'normal')
            self.status.configure(text=tr('Añadidos' if self.section == 'added' else 'Para ti')
                                  if self.rows else tr('No hay publicaciones.'))
            self.schedule_impression()

        async def read(section, cursor, first):
            try:
                return await news_page(client, section, cursor, first=first, embedded_previews=True, sponsored_timeout=.35)
            except TimeoutError:
                if not first:
                    raise
                return await news_page(client, section, cursor, limit=8, first=first, embedded_previews=True, sponsored_timeout=.35)
        self.request = self.app.worker.submit(read(self.section, self.cursor, self.first), loaded, failed)

    def append(self, row, title, text):
        self.rows.append(row)
        self.listing.insert('end', title + ' · ' + ' '.join(text.split())[:180])

    def add_due_ad(self):
        if self.ads and len(self.seen) >= self.next_ad:
            ad = self.ads.pop(0)
            self.ad_rows[len(self.rows)] = ad
            label = tr('Recomendado' if ad.get('recommended') else 'Patrocinado')
            self.append(ad, label + ' · ' + ad['title'], ad['text'])
            self.next_ad = len(self.seen) + self.ad_gap

    def schedule_impression(self):
        if self.ad_rows and self.impression_job is None and self.visible():
            self.impression_job = self.page.after_idle(self.impressions)

    def impressions(self):
        self.impression_job = None
        if (not self.visible() or not self.detail.winfo_viewable()
                or self.loaded_client is not getattr(self.backend, 'client', None)):
            return
        ad = self.selected_row()
        if not ad or 'peer' in ad or ad['id'] in self.ad_views:
            return
        # The one-line list can truncate the creative. Only report an
        # impression when the full sponsored title and text are displayed.
        if self.detail.bbox('1.0') and self.detail.bbox('creative_end - 1 chars'):
            self.ad_views.add(ad['id'])
            self.app.worker.submit(news_ad_event(self.backend.client, ad['id']), lambda _: None, lambda _: None)

    def selected_row(self):
        index = self.listing.curselection()
        return self.rows[index[0]] if index and index[0] < len(self.rows) else None

    def describe(self, _event=None):
        row = self.selected_row()
        self.detail.configure(state='normal')
        self.detail.delete('1.0', 'end')
        self.thumbnail = None
        label = tr('Abrir publicación')
        if row:
            self.detail.insert('end', (row.get('channel') or row.get('title') or '') + '\n' + row['text'])
            self.detail.mark_set('creative_end', 'end-1c')
            self.detail.mark_gravity('creative_end', 'left')
            for field in ('media', 'info', 'additional_info'):
                if row.get(field):
                    self.detail.insert('end', '\n' + row[field])
            prefs = getattr(getattr(self.app, 'preferences', None), 'values', {})
            if row.get('preview_safe') and row.get('thumbnail') and shows_preview(prefs, 'image'):
                from PIL import Image, ImageTk
                try:
                    with Image.open(io.BytesIO(row['thumbnail'])) as picture:
                        picture.thumbnail((160, 96))
                        self.thumbnail = ImageTk.PhotoImage(picture, master=self.detail)
                    self.detail.image_create('1.0', image=self.thumbnail)
                except (OSError, ValueError):
                    pass
            if 'peer' not in row:
                label = row.get('button') or tr('Abrir enlace externo')
        self.open_button.configure(text=label, state='normal' if row else 'disabled')
        if getattr(self.detail, '_tg_alignment', None):
            from .rtl_ui import align_text
            align_text(self.detail)
        self.detail.configure(state='disabled')
        self.schedule_impression()

    def open(self, _event=None):
        row = self.selected_row()
        if not self.visible() or not row:
            return
        if 'peer' in row:
            # Opening the actual post can change its read or membership state.
            self.reset()
            self.notebook.select(self.app.chat_page)
            self.app.jump_message(row['id'], row['peer'])
        else:
            from .links import browser_url
            import webbrowser
            try:
                url = browser_url(row['url'])
            except (TypeError, ValueError):
                return
            if (url.lower().startswith('https://') and messagebox.askyesno(tr('Abrir enlace externo'), url, parent=self.page)
                    and self.visible() and self.selected_row() is row and webbrowser.open(url, new=2)):
                self.app.worker.submit(news_ad_event(self.backend.client, row['id'], clicked=True), lambda _: None, lambda _: None)
