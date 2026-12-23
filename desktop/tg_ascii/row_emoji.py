"""Custom emoji inside chat-list rows (1.5.0.1).

A Tk Treeview draws one picture per row (the avatar) and plain text. Folder
names may contain Telegram custom emoji, so the row text keeps a gap of the
right width (PLACEHOLDER) where each one goes and a small picture with the
real custom emoji is placed over that gap. Overlays follow scrolling (both
directions), resizing, wrapped rows (compact list) and selection colours, and
are only created for rows on screen. Clicks on an overlay go to the row.
"""
import tkinter as tk
from tkinter import ttk

PLACEHOLDER = '  '  # Two figure spaces: never split by word wrapping.


def paint_pins(tree, current, preferences):
    """Update just the rows that changed. Keep existing tags, selection, photos and scroll."""
    from .appearance import app_palette
    ink = app_palette(preferences)['text']
    rgb = [int(ink[i:i+2], 16) for i in (1, 3, 5)]
    fill = '#1c1c1d' if sum(c * w for c, w in zip(rgb, (.299, .587, .114))) > 127 else '#f7f7f7'
    if fill != getattr(tree, '_tg_pin_fill', None):
        tree.tag_configure('tg_pinned', background=fill)
        tree._tg_pin_fill = fill
    for row in current ^ getattr(tree, '_tg_pins', set()):
        if not tree.exists(row):
            continue
        tags = [tag for tag in tree.item(row, 'tags') if tag != 'tg_pinned']
        if row in current:
            tags.insert(0, 'tg_pinned')
        tree.item(row, tags=tags)
    tree._tg_pins = current


class RowEmoji:
    def __init__(self, app, tree):
        self.app, self.tree = app, tree
        self.docs = {}          # row id -> [document ids, in text order]
        self.labels = {}        # (row, index) -> tk.Label
        self.photos = {}        # (account, document, size) -> PhotoImage
        self.pending = set()
        self.offsets = {}
        self.job = None
        self.apps = {}
        self.buttons = {}
        self.previews = {}
        self.app_width = 0
        tree._row_overlay = self

    # -- data --------------------------------------------------------------
    def set_rows(self, docs):
        self.docs = {row: list(ids) for row, ids in docs.items() if ids}
        self.refresh()

    def set_apps(self, entities, width):
        from tkinter import font as tkfont
        from .i18n import tr
        self.apps = entities
        self.app_account = self.app.ui_account
        face = tkfont.nametofont('TkDefaultFont', root=self.tree)
        self.app_label = tr('Open')
        self.app_width = face.measure(self.app_label) + 32
        if width < self.app_width + 50:
            self.app_label = '↗'
            self.app_width = 32
        return self.app_width + 6

    def open_app(self, row):
        entity = self.apps.get(row)
        if entity is not None and self.app_account == self.app.ui_account:
            from .bot_apps import open_bot_app
            open_bot_app(self.app, entity)

    def place_app(self, row, bbox):
        button = self.buttons.get(row)
        if button is None or not button.winfo_exists():
            button = ttk.Button(self.tree, width=1, command=lambda: self.open_app(row))
            self.buttons[row] = button
        button.configure(text=self.app_label)
        x = bbox[0] + bbox[2] - self.app_width - 3
        button.place(x=x, y=bbox[1] + bbox[3] // 2, width=self.app_width, anchor='w')

    # -- layout ------------------------------------------------------------
    def refresh(self, _=None):
        if self.job is not None:
            return
        try:
            self.job = self.tree.after_idle(self.place)
        except tk.TclError:
            self.job = None

    def text_offset(self, row, bbox):
        """Pixels from the cell's left edge to where the row text starts."""
        image = self.tree.item(row, 'image')
        has_image = bool(image)
        width = getattr(self.tree, '_avatar_px', 30)
        if has_image:
            # A status glyph can make the composite wider than a plain avatar.
            try:
                name = image[0] if isinstance(image, (tuple, list)) else image
                width = int(self.tree.tk.call('image', 'width', name))
            except (tk.TclError, AttributeError, ValueError):
                pass
        key = (has_image, width)
        if key in self.offsets:
            return self.offsets[key]
        y = bbox[1] + bbox[3] // 2
        offset = None
        for dx in range(0, min(bbox[2], 200), 2):
            element = str(self.tree.identify_element(bbox[0] + dx, y))
            if element.endswith('text'):
                offset = dx
                break
        if offset is None:
            return 10 + key[1] if has_image else 24
        self.offsets[key] = offset
        return offset

    def colors(self):
        from .appearance import app_palette
        colors = app_palette(self.app.preferences.values)
        return colors['panel'], colors['selected']

    def place(self):
        self.job = None
        tree = self.tree
        try:
            if not tree.winfo_exists():
                return
        except tk.TclError:
            return
        from .tree_fit import _measure
        from .ui_work import visible_tree_rows
        face = _measure(tree)['font']
        gap = face.measure(PLACEHOLDER)
        line = face.metrics('linespace')
        size = max(10, min(gap, line) - 1)
        background, selected = self.colors()
        chosen = set(tree.selection())
        width = tree.winfo_width()
        used = set()
        buttons = set()
        from .chat_list_size import metrics
        from .desktop_list_preview import RowPreview
        from .appearance import app_palette
        prefs = self.app.preferences.values
        backend = getattr(getattr(self.app, 'service', None), 'backend', None)
        details = getattr(backend, 'chat_fragments', None)
        if prefs.get('ascii_text') or not isinstance(details, dict):
            details = {}
        lines_count = metrics(prefs, bool(getattr(backend, 'folder_tags_enabled', False)))['lines']
        color = app_palette(prefs)['text']
        visible_previews = set()
        for row in visible_tree_rows(tree, overscan=0):
            docs = self.docs.get(row)
            detail = details.get(int(row)) if details and row.lstrip('-').isdigit() else None
            if (not docs and row not in self.apps and not detail) or not tree.exists(row):
                continue
            bbox = tree.bbox(row, '#0')
            if not bbox:
                continue
            if row in self.apps and self.app_account == self.app.ui_account:
                self.place_app(row, bbox)
                buttons.add(row)
            if not docs and not detail:
                continue
            text = tree.item(row, 'text')
            lines = text.split('\n')
            left = bbox[0] + self.text_offset(row, bbox)
            top = bbox[1] + (bbox[3] - len(lines) * line) // 2
            if detail:
                fill = tree._tg_pin_fill if row in getattr(tree, '_tg_pins', ()) else background
                fill = selected if row in chosen else fill
                right = min(width, bbox[0]+bbox[2]) - (self.app_width+6 if row in buttons else 4)
                preview = self.previews.get(row)
                if preview and (preview.detail != detail or preview.face != face):
                    preview.destroy()
                    preview = None
                if not preview:
                    self.previews[row] = preview = RowPreview(self, row, detail, face, fill, color, max(8, line-3))
                elif preview.cget('bg') != fill:
                    preview.configure(bg=fill)
                preview.place(x=left, y=top+line, width=max(1, right-left), height=line*lines_count)
                visible_previews.add(row)
            if not docs:
                continue
            index = 0
            for number, part in enumerate(lines):
                start = 0
                while index < len(docs):
                    found = part.find(PLACEHOLDER, start)
                    if found < 0:
                        break
                    x = left + face.measure(part[:found]) + (gap - size) // 2
                    y = top + number * line + (line - size) // 2
                    start = found + len(PLACEHOLDER)
                    key = (row, index)
                    document = docs[index]
                    index += 1
                    if x + size < 0 or x > width:
                        continue
                    label = self.labels.get(key)
                    if label is None or not label.winfo_exists():
                        label = tk.Label(tree, bd=0, highlightthickness=0, padx=0, pady=0)
                        # ContextGesture must see the whole gesture, including
                        # release to cancel its hold timer, just as on RowPreview.
                        for sequence in ('<ButtonPress-1>', '<ButtonRelease-1>', '<B1-Motion>',
                                         '<Button-2>', '<Button-3>', '<Control-Button-1>'):
                            label.bind(sequence, lambda event, row=row, sequence=sequence: self.forward(event, row, sequence))
                        self.labels[key] = label
                    fill = tree._tg_pin_fill if row in getattr(tree, '_tg_pins', ()) else background
                    label.configure(bg=selected if row in chosen else fill)
                    label._document = document
                    self.paint(label, document, size)
                    label.place(x=x, y=y, width=size, height=size)
                    used.add(key)
        for row in self.buttons.keys() - buttons:
            self.buttons.pop(row).destroy()
        for row in self.previews.keys() - visible_previews:
            self.previews.pop(row).destroy()
        for key, label in list(self.labels.items()):
            if key not in used:
                try:
                    label.destroy()
                except tk.TclError:
                    pass
                self.labels.pop(key, None)

    def paint(self, label, document, size):
        photo = self.photos.get((self.app.ui_account, document, size))
        if photo is not None:
            if label.cget('image') != str(photo):
                label.configure(image=photo)
            label.image = photo
            return
        # A row/index can now belong to another document, even at the same size.
        if getattr(label, 'image', None) is not None:
            label.configure(image='')
            label.image = None
        self.load(document, size)

    def load(self, document, size, ready_callback=None):
        """Fetch one custom emoji picture; ready_callback(photo) when it exists."""
        app = self.app
        if app.demo:
            return
        account = app.ui_account
        cache_key = (account, document, size)
        if ready_callback is not None:
            self.__dict__.setdefault('waiters', {}).setdefault(cache_key, []).append(ready_callback)
        if cache_key in self.pending:
            return
        self.pending.add(cache_key)
        backend = app.service.backend

        def valid():
            try:
                return account == app.ui_account and self.tree.winfo_exists()
            except tk.TclError:
                return False

        def ready(path):
            if not path or not valid():
                self.pending.discard(cache_key)
                self.__dict__.get('waiters', {}).pop(cache_key, None)
                return

            def painted(picture):
                self.pending.discard(cache_key)
                if picture is None or not valid():
                    self.__dict__.get('waiters', {}).pop(cache_key, None)
                    return
                self.photos[cache_key] = picture
                while len(self.photos) > 256:
                    self.photos.pop(next(iter(self.photos)))
                for waiter in self.__dict__.get('waiters', {}).pop(cache_key, []):
                    try:
                        waiter(picture)
                    except tk.TclError:
                        pass
                self.refresh()
            app.request_photo(path, (size, size), painted, owner=self.tree,
                              tint=app.emoji_tint(document, account), valid=valid)
        app.emoji_art(document, account, backend, ready, valid=valid)

    def forward(self, event, row, sequence):
        """An overlay is part of its row: select it / open its menu."""
        tree = self.tree
        x = event.widget.winfo_x() + event.x
        y = event.widget.winfo_y() + event.y
        try:
            tree.focus_set()
            tree.event_generate(sequence, x=x, y=y)
        except tk.TclError:
            pass
        return 'break'


def photo_for(overlay, document, size):
    """An already loaded custom emoji picture, or None."""
    if overlay is None or document is None:
        return None
    return overlay.photos.get((overlay.app.ui_account, document, size))
