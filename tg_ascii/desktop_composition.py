"""Desktop bindings for contextual Telegram composition. No network on keystrokes."""
from .action_menus import action_text
import re
import tkinter as tk
from tkinter import ttk

from .app_dialogs import popup_menu
from .desktop_discovery import account_current
from .desktop_media_lifetime import export_blocked
from .interface_layout import telegram_caption as caption
from .message_window import message_text

BOT = re.compile(r'^@(gif|pic|vid|wiki|bing|imdb|youtube|[a-z0-9_]{1,29}bot) ', re.I)
LINK = re.compile(r'https?://\S+', re.I)


def scope(view):
    return view.ui_account, view.active, getattr(view, 'topic_id', None), view.service.backend


def current(view, saved):
    from .app_lock import is_locked
    return (saved == scope(view) and account_current(view, saved[0], saved[-1])
            and not is_locked(getattr(view, 'app', view)))


def blocked(view, message, peer=None):
    """Include the current chat, even for messages fetched before protection."""
    peer = view.active if peer is None else peer
    return export_blocked(message, view, peer)


def guard_history(view):
    history = view.history
    # X11 PRIMARY otherwise exports even a disabled Text's selection on drag.
    history.configure(exportselection=False)
    def guard(_):
        marks = history.tag_ranges('sel')
        if not marks:
            return
        start, end = marks
        initial = set(history.tag_names(start))
        for message in getattr(view, 'messages', ()):
            if f'msg_{message.id}' in initial or history.tag_nextrange(f'msg_{message.id}', start, end):
                if blocked(view, message):
                    return 'break'
    history.bind('<<Copy>>', guard, add='+')
    history.bind('<<Cut>>', guard, add='+')


def snapshot(view):
    editor = view.editor
    reply = getattr(view, 'reply_to', None) or getattr(view, 'reply_drafts', {}).get((view.ui_account, view.active))
    custom = getattr(view, 'snapshot_custom', None) or editor.snapshot_custom
    return dict(text=editor.get('1.0', 'end-1c'), spans=list(view.snapshot_formats()),
                custom=list(custom()), reply_to=reply)


def sent(view, saved):
    """A dialog can outlive an edit, another send, a new reply or an attachment."""
    if not saved or not (saved.get('text') or saved.get('reply_to')) or getattr(view, 'attachment', None) or snapshot(view) != saved:
        return
    editor = view.editor
    editor.delete('1.0', 'end')
    editor.edit_modified(False)
    editor.edit_reset()
    view.format_tags = {}
    view.custom_tags = {}
    if hasattr(view, 'persist_draft'):
        view.reply(None)
        view.persist_draft()
        return
    key = view.ui_account, view.active
    for name in ('format_drafts', 'rich_drafts', 'reply_drafts'):
        getattr(view, name, {}).pop(key, None)
    getattr(view, 'drafts', {}).pop(view.active, None)
    if hasattr(view, 'stop_typing'):
        view.stop_typing()
    if hasattr(view, 'update_reply'):
        view.update_reply()
    if hasattr(view, 'draft_manager'):
        view.draft_manager.sent(*key)


def compose(view, mode, *, username='', **extras):
    from .desktop_cloud import show
    if getattr(view, 'attachment', None):
        view.status.set(caption('Finish the attachment first.', 'Termina primero el adjunto.'))
        return
    saved = snapshot(view)
    request = dict(saved, mode=mode, **extras)
    if username:
        request.update(text='@' + username.lstrip('@') + ' ', spans=[], custom=[], reply_to=None)
        saved = None  # The bot shortcut must not overwrite an existing draft.
    elif mode == 'bot' and not saved['text'].startswith('@'):
        saved = None  # The query does not contain this draft.
    return show(view, 'compose', view.active, getattr(view, 'topic_id', None), scoped=True,
                initial=request, draft=saved)


def composer_entries(view, caps):
    if not caps.allows('send_text') or getattr(view, 'attachment', None):
        return []
    saved = scope(view)
    def item(mode, en, es):
        return caption(en, es), lambda: compose(view, mode) if current(view, saved) else None
    entries = [item('preview', 'Link preview', 'Vista previa del enlace'),
               item('bot', 'Inline bot', 'Bot integrado')]
    if caps.kind == 'user':
        entries.insert(0, item('effects', 'Send with effect', 'Enviar con efecto'))
    return entries


def install(view, toolbar):
    """Offer the relevant action with a single local hint, never a remote lookup."""
    from .desktop_cloud import entries
    from .secret_chats import is_secret_peer
    button = ttk.Button(toolbar)
    button.flow_hidden = True
    def hint(_=None):
        peer = view.active
        text = view.editor.get('1.0', 'end-1c') if peer and not is_secret_peer(peer) else ''
        mode = 'bot' if BOT.match(text) else 'preview' if LINK.search(text) else ''
        if getattr(view, 'attachment', None):
            mode = ''
        key = (scope(view), mode)
        if key == getattr(button, '_hint', None):
            return
        button._hint = key
        button.flow_hidden = not mode
        if mode:
            label = (caption('Ask bot…', 'Consultar bot…') if mode == 'bot'
                     else caption('Link preview…', 'Vista previa del enlace…'))
            button.configure(text=label, command=lambda: compose(view, mode) if current(view, key[0]) else None)
        toolbar.arrange()
    view._composition_hint = hint
    view.editor.bind('<<Modified>>', hint, add='+')
    hint()
    def options(event):
        actions = view.composer_tool_actions() if hasattr(view, 'composer_tool_actions') and not hasattr(view, 'topic_id') else entries(view, composer=True)
        if actions:
            popup_menu(view.root, actions, anchor=event.widget, event=event)
        return 'break'
    send = getattr(view, 'send_button', None)
    if send is not None:
        for event in ('<Button-3>', '<Button-2>', '<Control-Button-1>', '<Shift-F10>'):
            send.bind(event, options, add='+')


def fragment(text, before, selected):
    if selected.strip() and text.startswith(before + selected):
        return dict(quote=selected, quote_offset=len(before.encode('utf-16-le')) // 2)
    return None


def history_fragment(view, message):
    """Only trust a selection mapped exactly to the unmodified source body."""
    if getattr(view, '_canvas_chat_view', False):
        return
    history = getattr(view, 'history', None)
    if not isinstance(history, tk.Text):
        return
    marks = history.tag_ranges('sel')
    bounds = history.tag_ranges(f'msg_{message.id}')
    if not marks or not bounds:
        return
    start, end = marks
    if history.compare(start, '<', bounds[0]) or history.compare(end, '>', bounds[-1]):
        return
    text = message_text(message)
    visible = history.get(bounds[0], bounds[-1])
    pos = visible.find(text)
    if pos < 0 or visible.find(text, pos + 1) >= 0:
        return
    prefix = history.get(bounds[0], start)
    if len(prefix) >= pos:
        return fragment(text, prefix[pos:], history.get(start, end))


def quote(view, message, *, selected=None, highlight=False):
    """Canvas bubbles also get an accessible, exact selection in a read-only Text."""
    text = message_text(message)
    if not text or blocked(view, message):
        return
    if selected:
        return compose(view, 'quote', message_id=message.id, **selected)
    saved = scope(view)
    label = caption('Quote fragment', 'Citar fragmento')
    top, frame = view.dialog(label, '520x370')
    top._message_scope = saved[:2]
    chooser = tk.Text(frame, wrap='word', height=8, width=20, exportselection=False)
    chooser.insert('1.0', text)
    chooser.configure(state='disabled')
    bar = ttk.Scrollbar(frame, command=chooser.yview)
    chooser.configure(yscrollcommand=bar.set)
    if highlight:
        offset, value = highlight
        prefix = text.encode('utf-16-le')[:2 * offset].decode('utf-16-le', 'ignore')
        if text.startswith(prefix + value):
            # Tcl 8 and 9 count surrogate pairs differently. Use actual Tk indices.
            chooser.configure(state='normal')
            chooser.delete('1.0', 'end')
            chooser.insert('end', prefix)
            start = chooser.index('end-1c')
            chooser.insert('end', value)
            chooser.tag_add('sel', start, 'end-1c')
            chooser.insert('end', text[len(prefix)+len(value):], ())
            chooser.configure(state='disabled')
            chooser.see(start)
    def submit(*_):
        if not current(view, saved) or blocked(view, message):
            top.destroy()
            return
        selection = chooser.tag_ranges('sel')
        if selection:
            start, end = selection
            fields = fragment(text, chooser.get('1.0', start), chooser.get(start, end))
            if fields:
                top.destroy()
                compose(view, 'quote', message_id=message.id, **fields)
                return 'break'
        top.bell()
        return 'break'
    ttk.Label(frame, text=caption('Select part of the message.', 'Selecciona parte del mensaje.')).pack(anchor='w')
    ttk.Button(frame, text=label, command=submit).pack(side='bottom', fill='x', pady=6)
    bar.pack(side='right', fill='y')
    chooser.pack(fill='both', expand=True)
    chooser.bind('<Return>', submit)
    chooser.bind('<Escape>', lambda _: top.destroy())
    chooser.focus_set()


def original(view, message, by_id):
    ident = message.reply_to_id
    if not ident or getattr(message, 'quote_peer', None) not in (0, None, view.active):
        return None
    return by_id.get(ident) or getattr(view, 'reply_cache', {}).get((view.ui_account, view.active, ident))


def open_quote(view, message):
    target = getattr(message, 'quote_peer', None) or view.active
    ident = message.reply_to_id
    source = next((row for row in view.messages if row.id == ident), None) if target == view.active else None
    owner = getattr(view, 'app', view) if target != view.active else view
    owner.jump_message(ident, target)
    text = getattr(message, 'quote_text', '')
    if text and source:
        quote(view, source, highlight=(getattr(message, 'quote_offset', 0) or 0, text))


def author(message):
    parts = [message.sender]
    if tag := getattr(message, 'member_tag', ''):
        parts.append('‹' + ' '.join(tag.split()) + '›')
    if bot := getattr(message, 'via_username', ''):
        parts.append('via @' + bot.lstrip('@'))
    if getattr(message, 'effect_id', ''):
        parts.append(getattr(message, 'effect_emoji', '') or '✨')
    return ' · '.join(parts)


def gif(message):
    from telethon import types
    document = getattr(getattr(message, 'media', None), 'document', None)
    return (getattr(message, 'gif', False) or getattr(message, 'media_kind', '') == 'gif' or getattr(document, 'mime_type', '') == 'image/gif'
            or any(isinstance(a, types.DocumentAttributeAnimated) for a in getattr(document, 'attributes', ())))


def guard_row(entries, view, message, valid):
    """An action on a displayed message cannot outlive its row or permissions."""
    from .app_lock import is_locked
    def guard(action):
        def invoke(*args, **kwargs):
            if (valid() and not is_locked(getattr(view, 'app', view))
                    and any(row is message for row in view.messages)):
                return action(*args, **kwargs)
        return invoke
    return [(entry[0], guard(entry[1]), *entry[2:]) if entry and callable(entry[1]) else entry
            for entry in entries]


def message_entries(view, message, caps):
    from .desktop_cloud import show, title
    if caps.kind == 'secret' or getattr(view, 'thread_id', None):
        return []
    saved = scope(view)
    items = []
    def action(page, **args):
        return action_text(page, title(page)), lambda: show(view, page, saved[1], saved[2], initial=args, scoped=True) if current(view, saved) else None
    if not blocked(view, message) and caps.allows_message('forward', message):
        if caps.allows_message('reply', message) and message_text(message):
            selected = history_fragment(view, message)
            items.append((action_text('quote', caption('Quote selection', 'Citar selección') if selected else
                          caption('Quote fragment…', 'Citar fragmento…')),
                          lambda: quote(view, message, selected=selected) if current(view, saved) else None))
        if gif(message):
            items.append(action('gif', message_id=message.id))
    if getattr(message, 'effect_id', ''):
        items.append(action('effects', message_id=message.id))
    if (bot := getattr(message, 'via_username', '')) and caps.allows('send_text'):
        items.append((action_text('via', '@' + bot.lstrip('@')), lambda: compose(view, 'bot', username=bot) if current(view, saved) else None))
    if caps.kind == 'group' and (user := getattr(message, 'sender_id', 0)) and user > 0:
        items.append(action('tags', user_id=user))
    return items


def web_preview(message):
    """Render Telegram's metadata only, without contacting the linked site."""
    page = getattr(message, 'webpage', None)
    if not page:
        return
    url = getattr(page, 'url', None)
    if not isinstance(url, str) or not re.fullmatch(r'https?://[^\s\x00-\x1f]{2,2048}', url, re.I):
        return
    fields = [' '.join((getattr(page, key, '') or '').split()) for key in ('site_name','title','description')]
    size = getattr(message, 'preview_size', 'auto')
    heading = ' · '.join(dict.fromkeys(field[:100] for field in fields[:2] if field))
    body = fields[2][:(330 if size == 'large' else 120)] if size != 'small' else ''
    return ('↗ ' + (heading or url[:90]) + ('\n' + body if body else ''), url)


def text_preview(view, message, tag=''):
    from .ui_work import bind_text_action
    from .advanced_features import feature_enabled
    app = getattr(view, 'app', view)
    preview = web_preview(message)
    if not preview or not feature_enabled(app, 'links'):
        return
    text, url = preview
    link = f'link_{message.id}_preview'
    view.history.insert('end', ('\n' if tag else '') + app.text_display(text) + '\n', (tag,link) if tag else (link,))
    view.history.tag_configure(link, underline=True)
    bind_text_action(view.history,link,'<Button-1>',lambda _, target=url: app.open_link(target))


def media_first(message):
    return bool(message.media and message.media_kind in ('image', 'gif', 'video')
                and not getattr(message, 'caption_above', False))


def update_caption(view, paths):
    from .media_quality import is_media_path
    from .secret_chats import is_secret_peer
    bar = getattr(view, 'attachment_bar', None)
    if bar is None or getattr(view, 'demo', False):
        return
    key = view.ui_account, view.active, getattr(view, 'topic_id', None), getattr(view, 'thread_id', None)
    choices = vars(view).setdefault('_caption_choices', {})
    control = getattr(view, '_caption_toggle', None)
    if not paths or not all(map(is_media_path, paths)) or is_secret_peer(view.active):
        choices.pop(key, None)
        if control is not None:
            control.flow_hidden = True
            control.pack_forget()
    else:
        if control is None:
            control = view._caption_toggle = ttk.Checkbutton(bar, text=caption('Caption above', 'Pie arriba'))
        from .attachments import photo_quality_for
        quality = getattr(view, '_photo_quality_control', None)
        def sync(_=None):
            original = photo_quality_for(view, control._paths) == 'original'
            control.state(['disabled'] if original else ['!disabled'])
            control.state(['selected'] if not original and choices.get(control._key) else ['!selected'])
        if quality is not None and not hasattr(quality, '_caption_bound'):
            quality.bind('<<ComboboxSelected>>', sync, add='+')
            quality._caption_bound = True
        control._paths, control._key = paths, key
        control.flow_hidden = False
        sync()
        control.configure(command=lambda: choices.__setitem__(key, control.instate(['selected'])))
        control.pack(side='left', padx=4)
    if hasattr(bar, 'arrange'):
        bar.arrange()
    if hasattr(view, '_composition_hint'):
        view._composition_hint()


def caption_options(view, paths):
    from .attachments import photo_quality_for
    from .media_quality import is_media_path
    if not paths or not getattr(view, '_caption_choices', {}):
        return {}
    key = view.ui_account, view.active, getattr(view, 'topic_id', None), getattr(view, 'thread_id', None)
    if view._caption_choices.get(key) and all(map(is_media_path, paths)) and photo_quality_for(view, paths) != 'original':
        return dict(caption_above=True)
    return {}


def manage_picker_gif(view, window, document, valid, refresh):
    """Check membership freshly. Save/remove the exact id after an explicit choice."""
    from telethon import functions, utils
    from .app_dialogs import messagebox
    from .sticker_search import invalidate
    saved = scope(view)
    backend = saved[-1]
    if not valid() or view.busy:
        return
    async def lookup():
        result = await backend.client(functions.messages.GetSavedGifsRequest(hash=0))
        return next((d for d in result.gifs if d.id == document.id), None)
    def loaded(existing):
        if not current(view, saved) or not valid():
            return
        label = caption('Remove from my GIFs', 'Quitar de mis GIF') if existing else caption('Save GIF', 'Guardar GIF')
        if not messagebox.askyesno(label, label + '?', parent=window, default='no') or not current(view, saved) or not valid():
            return
        async def change():
            if not current(view, saved):
                return
            accepted = await backend.client(functions.messages.SaveGifRequest(
                id=utils.get_input_document(existing or document), unsave=existing is not None))
            if not accepted:
                raise ValueError(caption('GIF change failed.', 'No se pudo actualizar el GIF.'))
            invalidate(backend)
        def done(_):
            if current(view, saved) and valid():
                refresh()
        view.call(change(), done, label)
    view.call(lookup(), loaded, 'GIF')
