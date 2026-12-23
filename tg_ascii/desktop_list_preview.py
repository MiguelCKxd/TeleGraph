"""Small chat-list previews from the messages already delivered with each dialog.

No peer navigation or read confirmations. Keep only the formatted fragment and a
tiny embedded JPEG, never a message, the full attachment or client references.
"""
from dataclasses import dataclass
import io
from threading import Lock
import tkinter as tk
from tkinter import ttk

from .chat_list_size import PREVIEW_LIMIT, clean, known_previews, message_preview, raw_preview
from .i18n import tr
from .media_cache import has_expiry


@dataclass(frozen=True)
class Fragment:
    text: str
    spans: tuple
    emojis: tuple
    thumbnail: bytes
    kind: str


def embedded(message):
    from telethon import types, utils
    media = getattr(message, 'media', None)
    if getattr(media, 'spoiler', False):
        return b'', ''
    item = getattr(media, 'webpage', None) or media
    photo = getattr(item, 'photo', None)
    document = getattr(item, 'document', None)
    sizes = getattr(photo, 'sizes', ()) or getattr(document, 'thumbs', ()) or ()
    for size in sizes:
        if isinstance(size, (types.PhotoStrippedSize, types.PhotoCachedSize)) and 3 < len(size.bytes or b'') <= 8192:
            raw = utils.stripped_photo_to_jpg(size.bytes) if isinstance(size, types.PhotoStrippedSize) else size.bytes
            return raw, 'image' if photo else 'video'
    return b'', ''


def fragment(message, group, *, raw=False, protected=False):
    from .message_tools import entity_spans
    if not message or has_expiry(message):
        return '', None
    render = raw_preview if raw else message_preview
    text = render(message, group=group, you=tr('Tu'))
    if not text:
        return text, None
    hidden = protected or getattr(message, 'noforwards', False) or getattr(message, 'protected', False)
    thumb, kind = (b'', '') if hidden else embedded(message)
    spans, emojis = (), ()
    entities = getattr(message, 'entities', None)
    if entities:
        body = (getattr(message, 'message', '') if raw else
                getattr(message, 'raw_text', None) or getattr(message, 'text', '')) or ''
        # The plain preview may include an author or media prefix. Map original
        # UTF-16 ranges before collapsing whitespace or cutting a long caption.
        body_text = clean(body)
        prefix = text.rfind(body_text) if body_text else -1
        if prefix == -1 and len(text) == PREVIEW_LIMIT and body_text:
            prefix = text.find(body_text[:32])
        try:
            styles, custom = entity_spans(body, entities)
        except (ValueError, AttributeError, TypeError, OverflowError):
            return '•••', None
        if prefix >= 0:
            def interval(start, end):
                before = clean(body[:start])
                gap = bool(before and start and body[start-1].isspace())
                return len(before) + prefix + gap, min(len(text), prefix + len(clean(body[:end])))
            spans = tuple((*interval(a, b), style) for a, b, style, _ in styles)
            spoilers = [(a, b) for a, b, style in spans if style == 'spoiler']
            for start, end in spoilers:
                if start < end:
                    text = text[:start] + '•' * (end-start) + text[end:]
            emojis = tuple((*interval(a, b), doc) for a, b, doc, _ in custom if a < 600
                           and not any(a < stop and b > start for start, stop, style, _ in styles if style == 'spoiler'))
        elif any(style == 'spoiler' for _, _, style, _ in styles):
            return '•••', None
    if hidden or not (thumb or spans or emojis):
        return text, None
    return text, Fragment(text, spans[:64], emojis[:24], thumb, kind)


def store(target, key, detail):
    target.pop(key, None)
    if detail is not None:
        target[key] = detail
        while len(target) > 512:
            target.pop(next(iter(target)))


# Tk delivers live events while the asyncio worker pages through dialogs.
# Serialize only the in-memory updates, never network or UI calls.
preview_lock = Lock()


def changed_during_fetch(backend, peer):
    request = vars(backend).get('_dialog_preview_request')
    if request is not None:
        request.add(peer)


def reconcile_preview(app, account, kind, payload):
    """Update shared last-message text and art once, then notify every visible list."""
    if getattr(app, '_linked_owner', None) is not None:
        return
    service = getattr(app.service, 'services', {}).get(account)
    backend = getattr(service, 'backend', None)
    if backend is None and app.ui_account == account:
        backend = getattr(app.service, 'backend', None)
    with preview_lock:
        ids = getattr(backend, 'chat_preview_ids', None)
        if not isinstance(ids, dict) or not ids:
            return
        peer, item = payload
        fragments = getattr(backend, 'chat_fragments', {})
        previews = known_previews(backend)
        views = [v for v in (app, *getattr(app, '_app_windows', ()))
                 if v.ui_account == account and not getattr(v, '_chat_only', False)
                 and not v.closed and not v.closing and v.stage == 'ready']
        if kind == 'delete':
            from telethon import types, utils
            from .secret_chats import is_secret_peer
            gone = set(item)
            peers = (peer,) if peer is not None else tuple(ids)
            affected = [key for key in peers if ids.get(key) in gone and
                        (peer is not None or (not is_secret_peer(key) and utils.resolve_id(key)[1] is not types.PeerChannel))]
            if not affected:
                return
            for key in affected:
                changed_during_fetch(backend, key)
                ids.pop(key, None)
                previews.pop(key, None)
                fragments.pop(key, None)
        elif ids.get(peer) == item.id:
            chats = views[0].chats if views else getattr(app, 'account_states', {}).get(account, {}).get('chats', ())
            chat = next((row for row in chats if row.id == peer), None)
            text, detail = fragment(item, getattr(chat, 'kind', '') == 'group',
                                    protected=getattr(chat, 'protected', True))
            changed_during_fetch(backend, peer)
            previews[peer] = text
            store(fragments, peer, detail)
        else:
            return
    for view in views:
        view.request_chat_list_render()


def picture(data, size, parent):
    from PIL import Image, ImageOps, ImageTk
    try:
        with Image.open(io.BytesIO(data)) as original:
            if original.width * original.height <= 256 * 256:
                with ImageOps.fit(original, (size, size), method=Image.Resampling.LANCZOS) as scaled:
                    return ImageTk.PhotoImage(scaled, master=parent)
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


class RowPreview(tk.Text):
    """Just the visible message lines. The Treeview retains layout, selection and gestures."""
    def __init__(self, overlay, row, detail, face, background, color, size):
        from .preferences import shows_preview
        super().__init__(overlay.tree, wrap='word', font=face, bg=background, fg=color, highlightthickness=0,
                         padx=0, pady=0, bd=0, relief='flat', cursor='', takefocus=False, exportselection=False)
        self.detail, self.face, self.images = detail, face, []
        self._scroll_target = overlay.tree
        self.bindtags(tuple(tag for tag in self.bindtags() if tag != 'Text'))
        for event in ('<ButtonPress-1>', '<ButtonRelease-1>', '<B1-Motion>', '<Button-2>', '<Button-3>', '<Control-Button-1>'):
            self.bind(event, lambda e, seq=event: overlay.forward(e, row, seq))
        if detail.thumbnail and shows_preview(overlay.app.preferences.values, detail.kind):
            thumb = picture(detail.thumbnail, size, self)
            if thumb:
                self.images.append(thumb)
                self.image_create('end', image=thumb, padx=1)
                self.insert('end', ' ')
        self.mark_set('base', 'end-1c')
        self.mark_gravity('base', 'left')
        self.insert('end', detail.text)
        from .desktop_alignment import explicit
        from .rtl_ui import align_text
        self._tg_alignment = explicit(overlay.app.preferences.values, 'align_list_preview')
        if self._tg_alignment:
            align_text(self)
        self.tag_configure('underline', underline=True)
        self.tag_configure('link', underline=True)
        self.tag_configure('strike', overstrike=True)
        self.tag_configure('date', underline=True)
        family, points = face.actual('family'), face.actual('size')
        for style in ('bold', 'italic'):
            self.tag_configure(style, font=(family, points, style))
        for style in ('code', 'pre'):
            self.tag_configure(style, font=('Courier', points))
        for style in ('quote', 'collapsed_quote'):
            self.tag_configure(style, font=(family, points, 'italic'))
        for start, stop, style in detail.spans:
            if 0 <= start < stop <= len(detail.text):
                self.tag_add(style, f'base+{start}c', f'base+{stop}c')
        self.configure(state='disabled')
        requests = []
        for i, (start, stop, doc) in enumerate(detail.emojis):
            if not 0 <= start < stop <= len(detail.text):
                continue
            tag = f'custom-{i}'
            self.tag_add(tag, f'base+{start}c', f'base+{stop}c')
            requests.append((tag, doc))
        if requests:
            # Wait until placement and a short pause in scrolling. Off-screen
            # emoji keep their Unicode text and incur no download or decoding.
            self.job = self.after(80, self.load_icons, overlay, requests, size)
            self.bind('<Destroy>', lambda _: self.after_cancel(self.job) if self.job else None)

    def load_icons(self, overlay, requests, size):
        self.job = None
        for tag, doc in requests:
            positions = self.tag_ranges(tag)
            if not positions or not self.bbox(positions[0]):
                continue
            def render(photo, tag=tag):
                if not self.winfo_exists():
                    return
                bounds = self.tag_ranges(tag)
                if len(bounds) == 2:
                    self.images.append(photo)
                    self.configure(state='normal')
                    self.delete(*bounds)
                    self.image_create(bounds[0], image=photo)
                    self.configure(state='disabled')
            photo = overlay.photos.get((overlay.app.ui_account, doc, size))
            if photo:
                render(photo)
            else:
                overlay.load(doc, size, render)


class ChatPeek:
    """Snapshot of the same account's local rows for native and app context menus."""
    def __init__(self, app, chat):
        from .desktop_media_lifetime import restricted
        self.title = clean(chat.name)[:54]
        self.lines = []
        if restricted(chat, app, chat.id):
            return
        history = (getattr(app, 'messages', ()) if app.active == chat.id else
                   getattr(app, '_history_cache', {}).get((app.ui_account, chat.id), ()))
        for item in history[-3:]:
            if restricted(item, app, chat.id):
                continue
            text, _ = fragment(item, chat.kind == 'group')
            if text:
                self.lines.append(text)
        last = known_previews(app.service.backend).get(chat.id)
        if last and (not history or not restricted(history[-1], app, chat.id)) and (not self.lines or last != self.lines[-1]):
            self.lines.append(last)
        self.lines = [app.text_display(text, True) if hasattr(app, 'text_display') else text
                      for text in self.lines[-3:]]

    def native_menu_label(self):
        return '\n'.join([self.title, *(text[:54] + ('…' if len(text) > 54 else '') for text in self.lines)])

    def build_menu(self, parent, command, enabled=False):
        frame = ttk.Frame(parent, padding=6)
        from .desktop_alignment import local_setting, physical_anchor
        alignment = local_setting(parent, 'align_menu')
        title = ttk.Label(frame, text=self.title, style='Title.TLabel', wraplength=250, justify=alignment or 'left')
        title.pack(anchor=physical_anchor(title, alignment))
        for text in self.lines:
            label = ttk.Label(frame, text=text[:106] + ('…' if len(text) > 106 else ''), wraplength=250,
                              justify=alignment or 'left')
            label.pack(anchor=physical_anchor(label, alignment), pady=2)
        return frame
