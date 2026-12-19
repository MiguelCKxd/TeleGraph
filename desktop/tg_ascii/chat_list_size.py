"""5.1.1: «Tamaño de los chats», the size of the chat list rows (it replaces «Lista de chats compacta»).

A percentage from 70 to 150 in steps of 5, as in the mobile apps, sets the photo and the space of a
row; 100 is the row of Telegram Desktop: 62 px, a 46 px photo with 8 px above and below. 5.1.1 (2):
«Tamaño de las fotos» (``list_avatar_size``, 70–150 %, 100 by default) makes the photo bigger or
smaller at the chosen chat size; a bigger photo makes the row taller instead of overflowing it. The
lines under the name are chosen apart («Preview lines», 1–4, two by default); with folder tags on, as
in Telegram, the tags take the last of those lines (one line of message is always kept). The text of
the row (name, last message, counters) grows or shrinks so the name, the message lines and the tags
fit the row; at its limits the row grows instead. Every row of a setting is as tall as the others:
it reserves its lines even for a short message or a chat without tags. No I/O and no Tk here.
"""

MINIMUM, MAXIMUM, STEP, DEFAULT = 70, 150, 5, 100
# Settings written while the size had five names.
LEGACY = {'smallest': 70, 'smaller': 85, 'default': 100, 'larger': 120, 'largest': 140}
COMPACT = 85  # «Lista de chats compacta» on, before 5.1.1.
TELEGRAM = {'avatar': 46, 'padding': 8}  # Telegram Desktop's row at 100 %: 46 + 2 × 8 = 62 px
PHOTO_DEFAULT = 100  # «Tamaño de las fotos» at Telegram's photo
PREVIEW_LINES = (1, 4)
DEFAULT_PREVIEW_LINES = 2
TEXT_SCALE = (0.6, 1.6)  # the text of a row never goes beyond these factors of its usual size
PREVIEW_LIMIT = 300  # characters kept of a last message; a row shows at most a few lines of it.


def percent(value):
    """A stored size as a percentage: names of earlier builds are converted, numbers are kept within
    70–150 in steps of 5, and anything else is 100. None when there is no size at all."""
    if isinstance(value, str) and value in LEGACY:
        return LEGACY[value]
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value == value:
        if value in (float('inf'), float('-inf')):
            return MAXIMUM if value > 0 else MINIMUM
        snapped = STEP * round(float(value) / STEP)
        return int(min(MAXIMUM, max(MINIMUM, snapped)))
    return None


def list_size(values):
    """The chosen size in percent; a list kept compact before 5.1.1 is 85 %."""
    values = values if isinstance(values, dict) else {}
    size = percent(values.get('list_size'))
    if size is not None:
        return size
    if values.get('compact') is True or values.get('compact_list') is True:
        return COMPACT
    return DEFAULT


def photo_size(values):
    """5.1.1 (2): «Tamaño de las fotos» in percent (``list_avatar_size``), within 70–150 in steps of 5;
    100 when there is no valid choice."""
    value = values.get('list_avatar_size') if isinstance(values, dict) else None
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value == value:
        return percent(value)
    return PHOTO_DEFAULT


def message_lines(lines, folder_tags=False):
    """The lines of last message a row shows: the folder tags, when shown, take the last of the lines
    under the name, as in Telegram, but one line of message always stays."""
    return max(1, lines - 1) if folder_tags else lines


def chosen_preview_lines(values):
    """The lines of the last message (``preview_lines``, 1–4); two when there is no valid choice."""
    lines = values.get('preview_lines') if isinstance(values, dict) else None
    low, high = PREVIEW_LINES
    return lines if type(lines) is int and low <= lines <= high else DEFAULT_PREVIEW_LINES


def text_scale(size, lines, folder_tags=False):
    """Factor for every text of a row, as in the mobile apps:
    k = clamp(size × 3.15 / (1.15 + message lines + 0.9 with folder tags), 0.6, 1.6); 1 at 100 % with
    two lines. With tags on, ``lines`` counts them as the last line (see message_lines)."""
    low, high = TEXT_SCALE
    k = (size / 100) * 3.15 / (1.15 + message_lines(lines, folder_tags) + (0.9 if folder_tags else 0))
    return min(high, max(low, k))


def metrics(values, folder_tags=False):
    """Photo side, padding, lines of the last message and text factor of the chosen setting.
    ``lines`` are the lines of message, ``text_lines`` every line of a row: the name, the message and
    the folder tags when shown. The photo follows both percentages, the space only the chat size."""
    size = list_size(values)
    photo = photo_size(values)
    chosen = chosen_preview_lines(values)
    tags = bool(folder_tags)
    lines = message_lines(chosen, tags)
    return {'size': size,
            'photo': photo,
            'avatar': max(1, round(TELEGRAM['avatar'] * size * photo / 10000)),
            'padding': max(1, round(TELEGRAM['padding'] * size / 100)),
            'lines': lines,
            'folder_tags': tags,
            'text_lines': 1 + lines + tags,
            'scale': text_scale(size, chosen, tags)}


def migrate(raw):
    """Settings written before: a named size or «Lista de chats compacta» becomes a percentage, the old
    switch is left off, and a file from before «Tamaño de los chats» (no list_size) with one preview
    line, the old default, gets the new default of two. From then on a chosen one line is kept."""
    if not isinstance(raw, dict):
        return {}
    result = {'list_size': list_size(raw), 'compact': False}
    if 'list_size' not in raw:
        lines = raw.get('preview_lines')
        result['preview_lines'] = DEFAULT_PREVIEW_LINES if lines in (None, 1) or type(lines) is not int else chosen_preview_lines(raw)
    return result


def scaled_font_size(base, k):
    """A Tk font size (points when positive, pixels when negative) times ``k``, never below 1."""
    try:
        base = int(base)
    except (TypeError, ValueError):
        base = 10
    sign = -1 if base < 0 else 1
    return sign * max(1, round(abs(base or 10) * k))


def row_height(values, linespace, folder_tags=False):
    """Row height in pixels for text lines of ``linespace`` pixels (already scaled): the photo with its
    space, or every reserved text line with the same space when they need more; never lower than
    «chat_row_height»."""
    size = metrics(values, folder_tags)
    custom = values.get('chat_row_height') if isinstance(values, dict) else 0
    text = size['text_lines'] * max(0, int(linespace)) + 2 * size['padding']
    photo = size['avatar'] + 2 * size['padding']
    return max(text, photo, custom if type(custom) is int else 0)


def known_previews(backend, create=False):
    """The account's last-message lines ({chat id: text}) kept by its backend; {} (or None to create) if none."""
    store = vars(backend) if hasattr(backend, '__dict__') else {}
    previews = store.get('chat_previews')
    if isinstance(previews, dict):
        return previews
    if create and hasattr(backend, '__dict__'):
        previews = backend.chat_previews = {}
        return previews
    return None if create else {}


def clean(text):
    """One line of plain text, without control characters, at most PREVIEW_LIMIT characters."""
    text = ' '.join(str(text or '').split())
    return ''.join(c for c in text if ord(c) >= 32)[:PREVIEW_LIMIT]


MEDIA_LABELS = {'image': 'Photo', 'video': 'Video', 'sticker': 'Sticker', 'audio': 'Audio', 'file': 'File'}


def message_preview(message, *, group=False, you='You'):
    """The last-message line of a chat from a converted ``backend.Message``.

    A file shows its kind and name, a caption follows; in groups an incoming message starts with its
    author («Ana: …») and an own message with ``you``, as Telegram does."""
    from .i18n import tr
    if message is None:
        return ''
    text = getattr(message, 'text', '') or ''
    kind = getattr(message, 'media_kind', '') or ''
    if kind in MEDIA_LABELS and getattr(message, 'media', None) is not None:
        label = tr(MEDIA_LABELS[kind])
        filename = getattr(message, 'filename', '') or ''
        if kind == 'file' and filename:
            label += ' ' + filename
        caption = getattr(message, 'raw_text', None)
        caption = text if caption is None else caption
        if caption.strip() == filename.strip():
            caption = ''
        text = f'[{label}] {caption}'
    author = ''
    if group and not getattr(message, 'service', False):
        author = you if getattr(message, 'outgoing', False) else (getattr(message, 'sender', '') or '')
    text = clean(text)
    return clean(f'{author}: {text}') if author and text else text


def raw_preview(message, *, group=False, you='You'):
    """The same line from Telegram's own message of a dialog, without converting it (fast)."""
    from .i18n import tr
    if message is None or type(getattr(message, 'action', None)).__name__ == 'MessageActionHistoryClear':
        return ''
    text = getattr(message, 'message', '') or ''
    media = getattr(message, 'media', None)
    if media is not None:
        name = type(media).__name__
        label = ('Photo' if 'Photo' in name else 'Poll' if 'Poll' in name else 'Location' if 'Geo' in name
                 else 'Contact' if 'Contact' in name else '')
        document = getattr(media, 'document', None)
        if document is not None:
            label = 'File'
            for attribute in getattr(document, 'attributes', ()) or ():
                kind = type(attribute).__name__
                if kind == 'DocumentAttributeSticker':
                    label = 'Sticker'
                    break
                if kind == 'DocumentAttributeAudio':
                    label = 'Voice message' if getattr(attribute, 'voice', False) else 'Audio'
                    break
                if kind == 'DocumentAttributeVideo':
                    label = 'Video'
                    break
                if kind == 'DocumentAttributeFilename' and getattr(attribute, 'file_name', ''):
                    label = 'File'
        if label:
            text = f'[{tr(label)}] {text}'
    author = ''
    if group and getattr(message, 'action', None) is None:
        if getattr(message, 'out', False):
            author = you
        else:
            sender = getattr(message, 'sender', None)
            author = (getattr(sender, 'first_name', None) or getattr(sender, 'title', None) or '') if sender else ''
    text = clean(text)
    return clean(f'{author}: {text}') if author and text else text
