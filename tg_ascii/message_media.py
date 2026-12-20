"""Geometry and one-shot Telegram effects shared by both desktop chat renderers."""
import asyncio
import random
import tempfile
import time
import tkinter as tk
from pathlib import Path

from .preferences import animated_emoji_enabled
from .text_layout import iter_cluster_ends


def large_emoji(message):
    """Count extended grapheme clusters, not UTF-16 code units or individual skin tones."""
    from .sticker_search import emoji_query
    if (getattr(message, 'media', None) or getattr(message, 'service', False)
            or any(type(e).__name__ != 'MessageEntityCustomEmoji' for e in getattr(message, 'entities', ()))):
        return None
    text = getattr(message, 'raw_text', None)
    if text is None:
        text = message.text
    rows = widest = column = count = start = 0
    last = ''
    for end in iter_cluster_ends(text):
        glyph, start = text[start:end], end
        if glyph == '\n':
            rows += 1
            column = 0
        elif not glyph.isspace():
            if not emoji_query(glyph):
                return None
            count += 1
            column += 1
            widest = max(widest, column)
            last = glyph
    if not count:
        return None
    scale = (1, .84, .69, .53, .46, .38, .32, .27, .24, .21)
    size = int(94 * scale[min(10, max(rows + 1, widest)) - 1])
    return size, widest, last if count == 1 else ''


def media_ratio(message):
    media = message.media
    values = getattr(getattr(media, 'photo', None), 'sizes', ()) or getattr(
        getattr(media, 'document', None), 'attributes', ())
    sizes = [(item.w, item.h) for item in values if getattr(item, 'w', 0) > 0 and getattr(item, 'h', 0) > 0]
    if not sizes:
        return 1 if message.media_kind == 'sticker' else 4 / 3
    width, height = max(sizes, key=lambda pair: pair[0] * pair[1])
    return width / height


def media_bounds(message, available, caption=False):
    ratio = media_ratio(message)
    if message.media_kind == 'sticker':
        side = min(180, max(1, available))
        return int(side * min(1, ratio)), int(side * min(1, 1 / ratio))
    height = (250 if ratio >= 1 else 360) if message.media_kind == 'video' else 440
    proposed = 440 if caption else max(170, height * ratio)
    width = max(1, int(min(available, 440, proposed)))
    return width, int(min(height, max(74, width / ratio)))


def fitted_thumbnail(path, bounds):
    """Keep the original visible; extend a blurred copy only when the image needs it."""
    from PIL import Image, ImageFilter, ImageOps
    with Image.open(path) as source:
        if source.width * source.height > 30_000_000:
            raise ValueError('Photo thumbnail is too large')
        source.draft('RGB', bounds)
        image = ImageOps.exif_transpose(source).convert('RGB')
        fitted = ImageOps.contain(image, bounds)
        if max(bounds[0] - fitted.width, bounds[1] - fitted.height) <= 4:
            return ImageOps.fit(image, bounds)
        backdrop = ImageOps.fit(image, bounds).filter(ImageFilter.GaussianBlur(radius=12))
        backdrop.paste(fitted, ((bounds[0] - fitted.width) // 2, (bounds[1] - fitted.height) // 2))
        return backdrop


def premium_thumb(message):
    if getattr(message, 'media_kind', '') != 'sticker':
        return None
    document = getattr(message.media, 'document', None)
    return next((thumb for thumb in getattr(document, 'video_thumbs', None) or ()
                 if getattr(thumb, 'type', None) == 'f' and 0 < thumb.size <= 4 * 1024 * 1024), None)


async def effect_frames(app, backend, account, message, emoji):
    from telethon import functions, types
    from .animation import decode_frames, emoji_file, render_animation
    from .sticker_search import cached
    if emoji:
        async def catalogue():
            response = await backend.client(functions.messages.GetStickerSetRequest(
                types.InputStickerSetAnimatedEmojiAnimations(), hash=0))
            docs = {doc.id: doc for doc in response.documents}
            return {pack.emoticon.replace('\ufe0f', ''): [docs[key] for key in pack.documents if key in docs]
                    for pack in response.packs}
        index = await cached(backend, ('desktop-emoji-effects',), catalogue, ttl=3600)
        key = emoji.replace('\ufe0f', '')
        if key in ('🧡', '💛', '💚', '💙', '💜', '🖤', '🤍', '🤎'):
            key = '❤'
        # Only the effect lookup falls back to the base emoji. Keep the sender's glyph and tone.
        choices = index.get(key) or index.get(key.translate(dict.fromkeys(range(0x1F3FB, 0x1F400))))
        if not choices:
            return None
        path = await emoji_file(app, random.choice(choices), account, backend, side=192)
        if path:
            return await asyncio.to_thread(decode_frames, path, (192, 192))
        return None
    thumb = premium_thumb(message)
    if not thumb:
        return None
    document = message.media.document
    from .decode_pool import run
    with tempfile.TemporaryDirectory() as directory:
        source, target = Path(directory) / 'effect.tgs', Path(directory) / 'effect.webp'
        location = types.InputDocumentFileLocation(document.id, document.access_hash, document.file_reference, 'f')
        await backend.client.download_file(location, file=str(source), file_size=thumb.size, dc_id=document.dc_id)
        await run(render_animation, str(source), str(target), 'application/x-tgsticker', True, 192)
        return await asyncio.to_thread(decode_frames, target, (192, 192))


def effect_trigger(app, widget, anchor, message, emoji='', *, canvas=False):
    """Single visible effect per chat with automatic cleanup on scroll, switch, redraw or lock."""
    if (getattr(app, 'demo', True) or not animated_emoji_enabled(app.preferences.values)
            or not (emoji or premium_thumb(message))):
        return None
    account, backend, peer = app.ui_account, app.service.backend, app.active
    epoch = widget.generation if canvas else app.preview_generation

    def position():
        if (not widget.winfo_exists() or not widget.winfo_viewable() or app.ui_account != account
                or app.active != peer or app.service.backend is not backend or getattr(app, 'locked', False)
                or not animated_emoji_enabled(app.preferences.values)):
            return None
        if canvas:
            if epoch != widget.generation:
                return None
            coords = widget.coords(anchor)
            if not coords or not -160 <= coords[1] - widget.canvasy(0) <= widget.winfo_height():
                return None
            return coords[0] + (30 if message.outgoing else 80), coords[1] + (50 if emoji else 85)
        if epoch != app.preview_generation:
            return None
        box = widget.bbox(anchor)
        if not box:
            return None
        return min(widget.winfo_width() - 130, box[0] + box[2] + 4), box[1]

    def play(*_):
        if not position():
            return
        token = widget._message_effect = object()

        def show(result):
            if not result or widget._message_effect is not token or not position():
                return
            from PIL import ImageTk
            frames, durations = result
            if len(frames) < 2:
                return
            photo = ImageTk.PhotoImage(frames[0], master=widget)
            if canvas:
                effect = widget.create_image(*position(), image=photo, state='disabled', tags=('message-effect',))
            else:
                effect = tk.Label(widget, image=photo, bg=widget.cget('background'), borderwidth=0)
            started = time.monotonic()

            def draw(index=0, deadline=0):
                if not widget.winfo_exists():
                    return
                point = position()
                now = (time.monotonic() - started) * 1000
                while index < len(frames) and now >= deadline + durations[index]:
                    deadline += durations[index]
                    index += 1
                if widget._message_effect is not token or not point or index >= len(frames):
                    if canvas:
                        widget.delete(effect)
                    else:
                        effect.destroy()
                    return
                if canvas:
                    widget.coords(effect, *point)
                else:
                    effect.place(x=point[0], y=point[1])
                photo.paste(frames[index])
                widget.after(max(8, int(deadline + durations[index] - now)), draw, index, deadline)
            draw()
        app.worker.submit(effect_frames(app, backend, account, message, emoji), show, lambda _: None)
    widget.after_idle(play)
    return play
