"""Read the chat palette in Telegram's .attheme and .tgios-theme documents.

Theme links and embedded wallpaper bytes are never followed or decoded. Import only
the colour fields we can display, leaving unrelated client preferences untouched.
"""
import re

_CHUNK = 64 * 1024
_LIMIT = 4 * _CHUNK


async def read_palette(client, document):
    data = bytearray()
    async with client.iter_download(document, request_size=_CHUNK, limit=_LIMIT // _CHUNK) as stream:
        async for part in stream:
            data.extend(part[:_LIMIT - len(data)])
            if b'\nWPS' in data or len(data) >= _LIMIT:
                break
    return parse_palette(bytes(data))


def _rgb(value, decimal=False):
    if decimal and re.fullmatch(r'-?[0-9]{1,10}', value):
        return int(value) & 0xffffff
    if re.fullmatch(r'#?(?:[a-fA-F0-9]{2})?[a-fA-F0-9]{6}', value):
        return int(value[-6:], 16)


def _dark(background):
    if background is None:
        return False
    r, g, b = background >> 16, background >> 8 & 255, background & 255
    return r * 299 + g * 587 + b * 114 < 128000


def _android(text):
    fields = {}
    for line in text.splitlines():
        key, sep, value = line.partition('=')
        if sep:
            fields[key.strip()] = value.strip()

    def first(*keys):
        for key in keys:
            color = _rgb(fields.get(key, ''), decimal=True)
            if color is not None:
                return color

    # ThemeColors.java stores the first gradient without a number, and two wallpaper
    # keys with a literal "key_" prefix. Also accept themes exported by older clients.
    outgoing = [first('chat_outBubble'), first('chat_outBubbleGradient', 'chat_outBubbleGradient1'),
                first('chat_outBubbleGradient2'), first('chat_outBubbleGradient3')]
    colors = [first('chat_wallpaper'), first('chat_wallpaper_gradient_to', 'chat_wallpaper_gradient_to1'),
              first('key_chat_wallpaper_gradient_to2', 'chat_wallpaper_gradient_to2'),
              first('key_chat_wallpaper_gradient_to3', 'chat_wallpaper_gradient_to3')]
    rotation = fields.get('chat_wallpaper_gradient_rotation', '0')
    animated = fields.get('chat_outBubbleGradientAnimated', '').lower() in ('true', '1')
    return dict(dark=_dark(first('windowBackgroundWhite', 'chat_inBubble', 'chat_wallpaper')),
                accent=first('windowBackgroundWhiteBlueText', 'chat_inReplyNameText', 'chat_messageLinkIn',
                             'actionBarDefault', 'chats_actionBackground'),
                outbox=first('chat_outReplyNameText', 'chat_messageLinkOut', 'chat_outSentCheck'),
                incoming=first('chat_inBubble'), outgoing=outgoing, colors=colors,
                rotation=int(rotation) % 360 if re.fullmatch(r'-?[0-9]{1,4}', rotation) else 0,
                animated=animated)


def _ios(text):
    # Telegram uses indented key: value records, with numbered children for colour lists.
    fields, stack = {}, []
    for line in text.splitlines():
        key, sep, value = line.strip().partition(':')
        if not sep or not re.fullmatch(r'[A-Za-z0-9_]{1,48}', key):
            continue
        indent = len(line) - len(line.lstrip())
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if len(stack) >= 8:
            continue
        if not value.strip():
            stack.append((indent, key))
        else:
            fields['.'.join([s[1] for s in stack] + [key])] = value.strip()

    def color(key):
        return _rgb(fields.get(key, ''))

    def bubble(direction):
        for variant in ('withWp', 'withoutWp'):
            prefix = f'chat.message.{direction}.bubble.{variant}.'
            colors = [color(prefix + 'bgList.' + str(i)) for i in range(4)]
            if any(c is not None for c in colors):
                return colors
            bg, gradient = color(prefix + 'bg'), color(prefix + 'gradientBg')
            if bg is not None:
                return [bg] if gradient in (None, bg) else [bg, gradient]
        return []

    base = fields.get('basedOn', '').lower()
    dark = fields.get('dark', '').lower() == 'true' or base in ('night', 'nighttinted')
    wallpaper = fields.get('chat.defaultWallpaper', '').split()
    colors = [c for value in wallpaper if (c := _rgb(value)) is not None]
    numbers = [int(v) for v in wallpaper if re.fullmatch(r'-?[0-9]{1,3}', v)]
    if wallpaper and len(wallpaper[0]) > 8:
        numbers = numbers[1:]  # The first number of a pattern is its intensity.
    rotation = numbers[-1] % 360 if numbers else 0
    accent = color('root.navBar.button')
    return dict(dark=dark, base=base, accent=accent if accent is not None else color('chat.message.incoming.accentText'),
                outbox=color('chat.message.outgoing.accentText'), incoming=next(iter(bubble('incoming')), None),
                outgoing=bubble('outgoing'), colors=colors, rotation=rotation, motion='motion' in wallpaper,
                animated=fields.get('chat.animateMessageColors', '').lower() == 'true')


def parse_palette(data):
    from telethon import types
    from .wallpapers import COLOR_FIELDS

    data = data[:_LIMIT].partition(b'\nWPS')[0]
    if b'\0' in data:
        raise ValueError('Invalid theme document')
    text = data.decode('utf-8-sig')
    entries = _android(text) if re.search(r'(?m)^[ \t]*\w{1,80}[ \t]*=', text) else _ios(text)
    outgoing = [v for v in entries['outgoing'] if v is not None]
    colors = [v for v in entries['colors'] if v is not None]
    if not outgoing and not colors and all(entries[key] is None for key in ('incoming', 'accent', 'outbox')):
        raise ValueError('Unsupported theme document')
    wall = None
    if colors:
        settings = types.WallPaperSettings(motion=entries.get('motion', False), **dict(zip(COLOR_FIELDS, colors)))
        if len(colors) > 1:
            settings.rotation = entries['rotation']
        wall = types.WallPaperNoFile(0, settings=settings)
    if entries['dark']:
        base = types.BaseThemeTinted() if entries.get('base') == 'nighttinted' else types.BaseThemeNight()
    else:
        base = types.BaseThemeClassic() if entries.get('base') == 'classic' else types.BaseThemeDay()
    accent = entries['accent']
    item = types.ThemeSettings(base, accent if accent is not None else (0x78bdff if entries['dark'] else 0x1884cb),
                               message_colors=outgoing or None, message_colors_animated=entries['animated'],
                               outbox_accent_color=entries['outbox'], wallpaper=wall)
    # Incoming bubble colours are local to platform files, not a TL ThemeSettings field.
    item.file_incoming = entries['incoming']
    return item
