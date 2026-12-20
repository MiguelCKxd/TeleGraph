"""Content that Telegram restricts on some platforms (``restriction_reason``).

Only the build sent to App Store review honours it (PENDIENTES-4.0.md 1.1):
tools/patch_ids.py writes ``_store.py`` next to this module when
TELEGRAPH_STORE=appstore, for the iPhone app and for the Apple Watch's own
client. Every other build (internal TestFlight, the GitHub and Telegram APKs,
Google Play, Wear OS, desktop) shows everything, as before.

As in Telegram's own iOS app, a restriction applies when its platform is
``ios`` or ``all`` and its reason is not in ``ignore_restriction_reasons``
(help.getAppConfig). The restricted content is replaced by Telegram's text.
"""
import dataclasses

try:
    from ._store import STORE
except ImportError:
    STORE = None

PLATFORMS = ('all', 'ios')


def active():
    return STORE == 'appstore'


def rows(item):
    """(platform, reason, text) of a Telethon object, or of a News row's 'restrictions'."""
    if isinstance(item, dict):
        return [tuple(row) for row in item.get('restrictions') or () if len(row) == 3]
    return [(getattr(entry, 'platform', ''), getattr(entry, 'reason', ''), getattr(entry, 'text', '') or '')
            for entry in getattr(item, 'restriction_reason', None) or ()]


def restriction(*items, ignored=frozenset()):
    """Telegram's text for the first restriction this build must honour, or None.

    The text can be empty; the caller then shows its own "unavailable" label."""
    if not active():
        return None
    for item in items:
        if item is None:
            continue
        for platform, reason, text in rows(item):
            if platform in PLATFORMS and reason not in ignored:
                return text
    return None


def ignored_reasons(config):
    """``ignore_restriction_reasons`` of help.getAppConfig: its result, or the core's values."""
    if isinstance(config, dict):
        raw = config.get('ignore_restriction_reasons')
    else:
        value = getattr(config, 'config', config)
        raw = next((getattr(entry.value, 'value', None) for entry in getattr(value, 'value', None) or ()
                    if getattr(entry, 'key', None) == 'ignore_restriction_reasons'), None)
    if not isinstance(raw, (list, tuple)):
        return frozenset()
    return frozenset(str(getattr(item, 'value', item)) for item in raw)


def hide(message, text):
    """A converted message showing only Telegram's text: no media, links, emoji or buttons."""
    hidden = dataclasses.replace(message, text=text, raw_text=text, media=None, media_kind='', filename='', size=0,
                               custom_emojis=(), entities=(), webpage=None, reply_markup=None, grouped_id=None)
    # A store notice cannot serve as editable text, even for an outgoing message.
    hidden._uneditable = True
    return hidden


def install(backend_class, unavailable):
    """Wrap the core's message conversion, so every message leaves it already replaced.

    Chat history, search, previews, notifications, Siri and the watch all read
    converted messages. ``unavailable()`` is the label when Telegram sends no text."""
    if not active() or getattr(backend_class, '_store_restrictions', False):
        return
    convert = backend_class.message

    def message(self, msg):
        item = convert(self, msg)
        ignored = ignored_reasons(getattr(self, '_capability_config', None) or {})
        text = restriction(msg, getattr(msg, 'chat', None), ignored=ignored)
        return item if text is None or item is None else hide(item, text or unavailable())

    backend_class.message = message
    backend_class._store_restrictions = True


def visible_news(rows_, ignored=frozenset()):
    """News rows without the posts this build must not show."""
    return [row for row in rows_ if restriction(row, ignored=ignored) is None]
