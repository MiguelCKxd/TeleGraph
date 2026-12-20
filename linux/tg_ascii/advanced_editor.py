"""Small entity-preserving text fields used only in explicitly opened dialogs."""
import tkinter as tk
from copy import copy
from tkinter import ttk

from telethon import types as t

from .app_dialogs import popup_menu, simpledialog
from .i18n import tr


class EntityField(ttk.Frame):
    def __init__(self, parent, app, value='', *, height=2, message=False):
        super().__init__(parent)
        self.app, self.entities = app, {}
        self.editor = tk.Text(self, height=height, wrap='word', undo=True)
        self.editor.pack(fill='both', expand=True)
        self.message = message
        if message:
            from .desktop_tools import DraftFormats
            self.format_controls = DraftFormats(app, self.editor, self.apply_style, lambda selection: self.menu(selection=selection))
        else:
            self.editor.bind('<Button-3>', self.menu)
            self.editor.bind('<Control-Button-1>', self.menu)
        import sys
        modifiers = ('Control', 'Command') if sys.platform == 'darwin' else ('Control',)
        for key, kind in (('b', t.MessageEntityBold), ('i', t.MessageEntityItalic), ('u', t.MessageEntityUnderline)):
            for modifier in modifiers:
                for letter in (key, key.upper()):
                    self.editor.bind(f'<{modifier}-{letter}>', lambda _, kind=kind: (self.apply(kind), 'break')[1])
        self.set(value)

    def _index(self, offset):
        text = self.editor.get('1.0', 'end-1c')
        return '1.0 + {} chars'.format(self.editor.tk.call('string', 'length', text[:offset]))

    def set(self, value):
        self.editor.delete('1.0', 'end')
        for tag in self.entities: self.editor.tag_delete(tag)
        self.entities.clear()
        text = value.text if isinstance(value, t.TextWithEntities) else str(value)
        self.editor.insert('1.0', text)
        if self.message: self.format_controls.format_job.request()
        positions, offset = {0: 0}, 0
        for index, char in enumerate(text):
            offset += 2 if ord(char) > 0xffff else 1
            positions[offset] = index + 1
        for entity in getattr(value, 'entities', ()):
            start, end = positions.get(entity.offset), positions.get(entity.offset + entity.length)
            if start is not None and end is not None:
                self._tag(self._index(start), self._index(end), entity)

    def _tag(self, start, end, entity):
        self._entity_serial = getattr(self, '_entity_serial', 0) + 1
        tag = 'entity_' + str(self._entity_serial)
        self.entities[tag] = copy(entity)
        self.editor.tag_add(tag, start, end)
        options = {}
        if isinstance(entity, (t.MessageEntityUnderline, t.MessageEntityTextUrl, t.MessageEntityCustomEmoji, t.MessageEntityFormattedDate)):
            options['underline'] = True
        if isinstance(entity, (t.MessageEntityCode, t.MessageEntityPre)): options['font'] = 'TkFixedFont'
        if isinstance(entity, t.MessageEntityStrike): options['overstrike'] = True
        if isinstance(entity, t.MessageEntityBold): options['font'] = ('TkDefaultFont', 11, 'bold')
        if isinstance(entity, t.MessageEntityItalic): options['font'] = ('TkDefaultFont', 11, 'italic')
        if options: self.editor.tag_configure(tag, **options)

    def _remove_format(self, tag, start, end):
        self.editor.tag_remove(tag, start, end)
        if not self.editor.tag_ranges(tag):
            self.editor.tag_delete(tag)
            self.entities.pop(tag, None)

    def value(self):
        text, entities = self.editor.get('1.0', 'end-1c'), []
        for tag, original in self.entities.items():
            ranges = self.editor.tag_ranges(tag)
            for start, end in zip(ranges[::2], ranges[1::2]):
                content = self.editor.get(start, end)
                if not content: continue
                entity = copy(original)
                entity.offset = len(self.editor.get('1.0', start).encode('utf-16-le')) // 2
                entity.length = len(content.encode('utf-16-le')) // 2
                entities.append(entity)
        return t.TextWithEntities(text, sorted(entities, key=lambda item: (item.offset, -item.length)))

    def apply_style(self, style, selection=None):
        from .message_tools import STYLES
        return self.apply(STYLES.get(style), collapsed=style=='collapsed_quote', selection=selection)

    def apply(self, cls, *, collapsed=False, selection=None):
        ranges = selection or self.editor.tag_ranges('sel')
        if len(ranges) != 2: return 'break'
        start, end = ranges
        if cls is None:
            for tag in tuple(self.entities): self._remove_format(tag, start, end)
            return 'break'
        if self.message:
            exclusive = (t.MessageEntityCode, t.MessageEntityPre, t.MessageEntityFormattedDate)
            previous = None
            for tag, entity in self.entities.items():
                points = self.editor.tag_ranges(tag)
                for a, b in zip(points[::2], points[1::2]):
                    if self.editor.compare(a, '>=', end) or self.editor.compare(b, '<=', start): continue
                    if type(entity) is cls and self.editor.compare(a, '==', start) and self.editor.compare(b, '==', end):
                        if cls is t.MessageEntityFormattedDate:
                            previous = tag
                            continue
                        self._remove_format(tag, start, end)
                        return 'break'
                    if cls in exclusive or isinstance(entity, exclusive):
                        self.app.show_error(ValueError(tr('Remove overlapping formatting first.')))
                        return 'break'
            if cls is t.MessageEntityFormattedDate:
                from .desktop_modern import date_dialog
                from .message_tools import DATE_FLAGS, formatted_date
                original = self.value()
                account, peer = self.app.ui_account, self.app.active
                length = len(self.editor.get(start, end).encode('utf-16-le')) // 2
                if length > 127:
                    self.app.show_error(ValueError(tr('Select up to 127 characters for a date.')))
                    return 'break'
                argument = None
                if previous:
                    date = self.entities[previous]
                    flags = sum(1 << i for i, key in enumerate(DATE_FLAGS) if getattr(date, key, False))
                    stamp = int(date.date.timestamp()) if hasattr(date.date, 'timestamp') else int(date.date)
                    argument = str(stamp) + (':' + str(flags) if flags else '')
                def apply_date(value=''):
                    if (not self.winfo_exists() or peer != self.app.active or account != self.app.ui_account
                            or bytes(original) != bytes(self.value())): return False
                    try: entity = formatted_date(0, length, value) if value else None
                    except ValueError as exc:
                        self.app.show_error(exc)
                        return False
                    if previous: self._remove_format(previous, start, end)
                    if entity: self._tag(start, end, entity)
                    return True
                date_dialog(self.app, argument, apply_date)
                return 'break'
        if cls is t.MessageEntityTextUrl:
            url = simpledialog.askstring(tr('Link'), 'https://', parent=self.winfo_toplevel())
            if not url or not self.winfo_exists(): return 'break'
            from .links import link_target
            try: link_target(url)
            except ValueError as exc: self.app.show_error(exc); return 'break'
            entity = cls(0, 0, url)
        elif cls is t.MessageEntityPre: entity = cls(0, 0, '')
        elif cls is t.MessageEntityBlockquote: entity = cls(0, 0, collapsed=collapsed)
        else: entity = cls(0, 0)
        self._tag(start, end, entity)
        return 'break'

    def custom_emoji(self):
        account = self.app.ui_account
        def selected(document):
            if not self.winfo_exists() or account != self.app.ui_account: return
            alt = next((attribute.alt for attribute in document.attributes
                        if isinstance(attribute, t.DocumentAttributeCustomEmoji)), None)
            if not alt: return
            start = self.editor.index('insert')
            self.editor.insert('insert', alt)
            end = self.editor.index('insert')
            self._tag(start, end, t.MessageEntityCustomEmoji(0, 0, document.id))
        self.app.telegram_picker(True, selected)

    def menu(self, event=None, selection=None):
        if self.message:
            from .desktop_tools import FORMAT_ACTIONS
            selected = selection or self.editor.tag_ranges('sel')
            entries = [(tr(label), lambda s=style: self.apply_style(s, selected)) for style, label, _ in FORMAT_ACTIONS]
            entries.extend([None, (tr('Custom emoji'), self.custom_emoji)])
            popup_menu(self.winfo_toplevel(), entries, event=event, anchor=self.editor)
            return 'break'
        entries = [(tr(label), lambda cls=cls: self.apply(cls)) for label, cls in (
            ('Bold', t.MessageEntityBold), ('Italic', t.MessageEntityItalic),
            ('Underline', t.MessageEntityUnderline), ('Strikethrough', t.MessageEntityStrike),
            ('Spoiler', t.MessageEntitySpoiler), ('Monospace', t.MessageEntityCode), ('Code block', t.MessageEntityPre),
            ('Link', t.MessageEntityTextUrl), ('Clear formatting', None))]
        entries += [(tr('Cita'), lambda: self.apply(t.MessageEntityBlockquote)),
                    (tr('Texto desplegable'), lambda: self.apply(t.MessageEntityBlockquote, collapsed=True)),
                    None, (tr('Custom emoji'), self.custom_emoji)]
        popup_menu(self.winfo_toplevel(), entries, event=event, anchor=self.editor)
        return 'break'
