"""Desktop-only choices for received bubble fills. A chat wins over a theme."""
from tkinter import ttk, BooleanVar, StringVar
import colorsys
import re
from .app_dialogs import Choice
from .customization_sync import overrides
from .i18n import tr
from .themes import resolve_theme


def active_theme(app):
    if not hasattr(app.preferences, 'path'):
        return {}
    current = overrides(app).get(app.ui_account, app.active)
    if current is None:
        selected = getattr(app, '_active_chat_theme', None)
        if isinstance(selected, tuple) and selected[0] == (app.ui_account, app.active):
            current = selected[1]
    return current if isinstance(current, dict) else {}


def _get(app, scope, target):
    value = overrides(app).get(app.ui_account, f'incoming:{scope}:{target}') or {}
    return value.get('enabled') if type(value.get('enabled')) is bool else None


def _set(app, scope, target, enabled):
    value = None if enabled is None else dict(local_only=True, enabled=enabled)
    overrides(app).save(app.ui_account, f'incoming:{scope}:{target}', value)


def enabled(app):
    values = app.preferences.values
    if not values.get('bubbles', True) or resolve_theme(values.get('theme')) != 'dark':
        return False
    if hasattr(app.preferences, 'path'):
        chat = _get(app, 'chat', app.active)
        if chat is not None:
            return chat
        name = active_theme(app).get('emoticon')
        if name:
            theme = _get(app, 'theme', name)
            if theme is not None:
                return theme
    return values.get('adaptive_incoming') is True


SOURCES = ('telegraph', 'auto', 'telegram')


def _source(app, scope, target):
    record = overrides(app).get(app.ui_account, f'incoming_source_{scope}s') or {}
    choices = record.get('sources')
    value = choices.get(str(target)) if isinstance(choices, dict) else None
    return value if value in SOURCES else None


def _save_source(app, scope, target, source):
    if source is not None and source not in SOURCES:
        raise ValueError('Invalid bubble source')
    store = overrides(app)
    key = f'incoming_source_{scope}s'
    previous = (store.get(app.ui_account, key) or {}).get('sources')
    sources = previous.copy() if isinstance(previous, dict) else {}
    if source is None:
        sources.pop(str(target), None)
    else:
        sources[str(target)] = source
    store.save(app.ui_account, key, dict(local_only=True, sources=sources) if sources else None)


def source_for(app):
    """The source and the switch inherit independently, including while disabled."""
    if hasattr(app.preferences, 'path'):
        chat = _source(app, 'chat', app.active)
        if chat:
            return chat
        name = active_theme(app).get('emoticon')
        if name and (source := _source(app, 'theme', name)):
            return source
    source = app.preferences.values.get('incoming_source')
    return source if source in SOURCES else 'auto'


def original_color(theme):
    """Night and Tinted Night, based on Telegram-iOS DefaultDarkTintedPresentationTheme."""
    accent = theme.get('tinted_accent')
    if not isinstance(accent, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', accent):
        return '#1d1d1d'
    if accent.lower() == '#0088ff':
        accent = '#2ea6ff'
    rgb = (int(accent[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(*rgb)
    red, green, blue = colorsys.hsv_to_rgb(min(h * 1.024, 1), s * .585, max(.18, v) * .25)
    return '#%02x%02x%02x' % tuple(round(c * 255) for c in (red, green, blue))


def incoming_style(app, panel):
    values = app.preferences.values
    source = source_for(app)
    manual = values.get('bubble_in_color') or values.get('bubble_in_end_color')
    if source == 'telegram' or source == 'auto' and not manual:
        return original_color(active_theme(app)), True
    return values.get('bubble_in_color') or panel, False


def _refresh(app, account=None):
    owner = getattr(app, '_linked_owner', None) or app
    for view in (owner, *tuple(getattr(owner, '_app_windows', ())), *tuple(getattr(owner, '_chat_windows', ()))):
        if (not getattr(view, 'closed', False) and getattr(view, 'stage', 'ready') == 'ready'
                and (account is None or view.ui_account == account) and getattr(view, 'active', None) is not None):
            # Applying a local colour must not acknowledge unread messages or
            # schedule a new remote history load through render_messages().
            canvas = getattr(view, 'bubble_view', None)
            if canvas is not None and canvas.winfo_exists():
                canvas.render(canvas.messages, False)


def _source_picker(parent, initial, changed, inherit):
    row = ttk.Frame(parent)
    ttk.Label(row, text=tr('Incoming bubble color source'), wraplength=410).pack(fill='x')
    sources = ([None] if inherit else []) + list(SOURCES)
    labels = ([tr('Default')] if inherit else []) + ['TeleGraph', tr('Automatic'), tr('Original Telegram')]
    box = Choice(row, values=labels)
    box.current(sources.index(initial))
    box.pack(fill='x', pady=(1, 4))
    def select(_):
        if box.current() >= 0:
            changed(sources[box.current()])
    box.bind('<<ComboboxSelected>>', select)
    return row, box


def switch(app, parent, *, deferred=False):
    """Appearance saves with the other settings. The background dialog applies immediately."""
    group = ttk.Frame(parent)
    group.pack(fill='x', pady=(5, 0))
    selected = BooleanVar(group, value=app.preferences.values.get('adaptive_incoming', False))
    source = StringVar(group, value=app.preferences.values.get('incoming_source', 'auto'))
    selected.source = source
    def save():
        if deferred:
            return
        try:
            app.preferences.save({'adaptive_incoming': selected.get(), 'incoming_source': source.get()})
        except OSError as exc:
            selected.set(app.preferences.values.get('adaptive_incoming', False))
            source.set(app.preferences.values.get('incoming_source', 'auto'))
            app.show_error(exc)
            return
        other = getattr(app, '_incoming_choice', None)
        if other is not None:
            other.set(selected.get())
            other.source.set(source.get())
        _refresh(app)
    ttk.Checkbutton(group, text=tr('Adapt incoming bubbles to wallpaper'), variable=selected,
                    style='Settings.TCheckbutton', command=save).pack(fill='x')
    notice(group)
    def change_source(value):
        source.set(value)
        save()
    row, box = _source_picker(group, source.get(), change_source, False)
    def show(*_):
        if row.winfo_exists():
            if selected.get():
                row.pack(fill='x')
            else:
                row.pack_forget()
            box.current(SOURCES.index(source.get()))
    toggle_trace = selected.trace_add('write', show)
    source_trace = source.trace_add('write', show)
    def cleanup(event):
        if event.widget is group:
            selected.trace_remove('write', toggle_trace)
            source.trace_remove('write', source_trace)
            if getattr(app, '_incoming_choice', None) is selected:
                del app._incoming_choice
    group.bind('<Destroy>', cleanup, add='+')
    show()
    if deferred:
        app._incoming_choice = selected
    return selected


def notice(parent):
    ttk.Label(parent, text=tr('Light themes keep incoming bubbles opaque.'),
              style='Muted.TLabel', wraplength=420).pack(fill='x', pady=(0, 5))


def choice(app, parent, scope, target, *, source_parent=None):
    account = app.ui_account
    states = (None, True, False)
    picker = Choice(parent, values=[tr('Default'), tr('Enabled'), tr('Disabled')], width=14)
    def change_source(source):
        if account != app.ui_account:
            return
        try:
            _save_source(app, scope, target, source)
        except OSError as exc:
            box.current((None, *SOURCES).index(_source(app, scope, target)))
            app.show_error(exc)
            return
        _refresh(app, account)
    row, box = _source_picker(source_parent or parent, _source(app, scope, target), change_source, True)
    def show():
        selected = _get(app, scope, target)
        picker.current(states.index(selected))
        if selected is False:
            row.pack_forget()
        else:
            row.pack(fill='x')
    def changed(_):
        if account != app.ui_account or picker.current() < 0:
            return
        try:
            _set(app, scope, target, states[picker.current()])
        except OSError as exc:
            app.show_error(exc)
        show()
        _refresh(app, account)
    picker.bind('<<ComboboxSelected>>', changed)
    show()
    return picker
