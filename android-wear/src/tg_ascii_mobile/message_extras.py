"""5.1: what Telegram shows around a message that the shared core's conversion leaves out.

The chat screen shows «Forwarded from <name>», a channel post's views and signature, «via @bot», the
quote a reply was made with and the dot of a voice or round message not played yet. The shared core keeps only ``forwarded`` (a boolean) and ``via_bot_id``, so
this wraps its conversion once and keeps those facts on the converted message, read from what Telegram
already sent with it: no request is made for them. ``message_json`` adds them to the message's JSON.

Only messages converted while the app runs carry them; the offline copy keeps the shared core's fields, so a
chat read from it gains them with its first refresh."""
from telethon import types, utils


ATTRIBUTE = 'chat_extras'
# 5.1: what the chat list shows of a last message: its sender's short name and whether it mentions this account.
LIST_ATTRIBUTE = 'list_facts'
QUOTE_LIMIT = 300


def _name(entity):
    try:
        return utils.get_display_name(entity) if entity is not None else ''
    except (AttributeError, TypeError):
        return ''


def forward_name(backend, msg):
    """«Forwarded from»: the original channel or person, or the name Telegram gives for a hidden sender."""
    header = getattr(msg, 'fwd_from', None)
    if header is None:
        return ''
    forward = getattr(msg, 'forward', None)
    name = _name(getattr(forward, 'chat', None)) or _name(getattr(forward, 'sender', None))
    if not name and getattr(header, 'from_id', None) is not None:
        try:
            name = (getattr(backend, 'names', None) or {}).get(utils.get_peer_id(header.from_id), '')
        except (TypeError, ValueError):
            name = ''
    return str(name or getattr(header, 'from_name', None) or '')


def extras(backend, msg):
    """Only the facts present: an absent key means Telegram did not send it (or it is not known here)."""
    result = {}
    name = forward_name(backend, msg)
    if name:
        result['forward_from'] = name
    views = getattr(msg, 'views', None)
    if type(views) is int:
        result['views'] = views
    author = getattr(msg, 'post_author', None)
    if author:
        result['post_author'] = str(author)
    if getattr(msg, 'via_bot_id', None):
        username = getattr(getattr(msg, 'via_bot', None), 'username', None)
        if username:
            result['via_bot'] = str(username)
    quote = getattr(getattr(msg, 'reply_to', None), 'quote_text', None)
    if quote:
        result['reply_quote'] = ' '.join(str(quote).split())[:QUOTE_LIMIT]
    if getattr(msg, 'media_unread', False) is True and listenable(msg):
        # Telegram also sets it on an unread mention; only a voice or round message shows the dot.
        result['media_unread'] = True
    return result


def listenable(msg):
    """A voice message or a round video message (Telegram's «unplayed» dot belongs to these)."""
    try:
        return bool(getattr(msg, 'voice', None) or getattr(msg, 'video_note', None))
    except Exception:
        return False


def mark_played(message):
    """The converted message no longer shows the dot. True when it showed it."""
    details = of(message)
    if not details.get('media_unread'):
        return False
    setattr(message, ATTRIBUTE, {key: value for key, value in details.items() if key != 'media_unread'})
    return True


def list_facts(msg):
    """The chat list's «Ana: …»: a person's first name (Telegram's short name), or the title of a channel
    writing in a group; and whether the message mentions this account (the «@» badge)."""
    sender = getattr(msg, 'sender', None)
    author = getattr(sender, 'first_name', None) or getattr(sender, 'title', None) or _name(sender)
    result = {}
    if author:
        result['author'] = str(author)
    if getattr(msg, 'mentioned', False) is True:
        result['mentioned'] = True
    return result


def install(backend_class):
    """Wrap the core's message conversion once. Installed before the App Store restrictions, so a message
    those replace (``dataclasses.replace``) loses these facts with the rest of its content."""
    if getattr(backend_class, '_chat_extras', False):
        return
    convert = backend_class.message

    def message(self, msg):
        item = convert(self, msg)
        if item is not None:
            try:
                # Keep the originating peer and whether a rich media type was flattened to plain text.
                item._edit_peer = getattr(msg, 'chat_id', None)
                media = getattr(msg, 'media', None)
                item._uneditable = media is not None and not isinstance(media, (
                    types.MessageMediaPhoto, types.MessageMediaDocument, types.MessageMediaWebPage, types.MessageMediaEmpty))
                details = extras(self, msg)
                if details:
                    setattr(item, ATTRIBUTE, details)
                facts = list_facts(msg)
                if facts:
                    setattr(item, LIST_ATTRIBUTE, facts)
            except Exception:
                pass  # never lose a message for what only decorates it
        return item

    backend_class.message = message
    backend_class._chat_extras = True


def of(message):
    return getattr(message, ATTRIBUTE, None) or {}


def facts_of(message):
    return getattr(message, LIST_ATTRIBUTE, None) or {}
