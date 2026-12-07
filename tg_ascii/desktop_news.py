"""The news reader shares the account and navigation of the main notebook."""
import io
import tkinter as tk
from tkinter import messagebox, ttk

from .i18n import tr
from .news_feed import news_ad_event, news_page
from .preferences import shows_preview


class NewsTab:
    def __init__(self, app):
        self.app = app
        self.notebook = app.notebook
        self.page = ttk.Frame(self.notebook, padding=8)
        self.notebook.insert(1, self.page, text=tr('Noticias'))
        self.account = app.ui_account
        self.backend = app.service.backend
        self.section = 'added'
        self.request = None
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
        for section, label in [('added', 'Añadidos'), ('for_you', 'Para ti')]:
            ttk.Button(toolbar, text=tr(label), command=lambda s=section: self.choose(s)).pack(side='left')
        ttk.Button(toolbar, text='↻ ' + tr('Actualizar'), command=self.refresh).pack(side='right')
        self.status = ttk.Label(self.page, wraplength=420)
        self.status.pack(fill='x', pady=4)
        frame = ttk.Frame(self.page)
        frame.pack(fill='both', expand=True)
        self.listing = tk.Listbox(frame, exportselection=False)
        self.listing.pack(side='left', fill='both', expand=True)
        scroll = ttk.Scrollbar(frame, command=self.listing.yview)
        scroll.pack(side='right', fill='y')

        def scrolled(first, last):
            scroll.set(first, last)
            if self.ad_rows and self.visible():
                self.page.after_idle(self.impressions)

        self.listing.configure(yscrollcommand=scrolled)
        self.detail = tk.Text(self.page, height=4, wrap='word', state='disabled')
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

    def visible(self):
        return (self.page.winfo_exists() and self.notebook.select() == str(self.page)
                and self.account == self.app.ui_account and self.backend is self.app.service.backend
                and self.app.stage == 'ready' and not self.app.closing)

    def reset(self):
        self.generation += 1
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
                self.active = True
                if self.listing is None:
                    self.build()
                self.load()
        elif self.active and self.page.winfo_exists():
            self.active = False
            self.reset()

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

        def failed(_error):
            if self.visible() and self.generation == generation:
                self.request = None
                self.more.configure(state='normal')
                self.status.configure(text=tr('No se pudieron cargar las noticias.'))

        def loaded(page):
            if not self.visible() or self.generation != generation:
                return
            self.request = None
            if page['status'] != 'ok':
                labels = {'premium_required': 'Noticias requiere Telegram Premium.',
                          'unsupported': 'Esta versión no admite Noticias de Telegram.'}
                self.status.configure(text=tr(labels.get(page['status'], 'Noticias no está disponible en esta cuenta.')))
                return
            if self.first:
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
            if self.ad_rows:
                self.page.after_idle(self.impressions)

        self.request = self.app.worker.submit(news_page(client, self.section, self.cursor, first=self.first, embedded_previews=True), loaded, failed)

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
        if self.ad_rows and self.visible():
            self.page.after_idle(self.impressions)

    def impressions(self):
        if not self.visible() or not self.detail.winfo_viewable():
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
        self.detail.configure(state='disabled')
        self.schedule_impression()

    def open(self, _event=None):
        row = self.selected_row()
        if not self.visible() or not row:
            return
        if 'peer' in row:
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
