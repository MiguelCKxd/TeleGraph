"""Telegram entities, translation and AI. No third-party AI services or auto-send."""
from datetime import datetime, timezone
import time
from urllib.parse import urlsplit
from telethon import functions, types
from .i18n import tr
from .telegram_extras import custom_entities
from .transfers import transfer_timeout, tracked_transfer
from .media_quality import photo_paths, is_photo_path, is_video_path, is_media_path

STYLES = {'bold': types.MessageEntityBold, 'italic': types.MessageEntityItalic,
          'underline': types.MessageEntityUnderline, 'strike': types.MessageEntityStrike,
          'spoiler': types.MessageEntitySpoiler, 'code': types.MessageEntityCode,
          'date': types.MessageEntityFormattedDate, 'pre': types.MessageEntityPre,
          'link': types.MessageEntityTextUrl, 'quote': types.MessageEntityBlockquote,
          'collapsed_quote': types.MessageEntityBlockquote}


DATE_FLAGS = ('relative', 'short_time', 'long_time', 'short_date', 'long_date', 'day_of_week')


def formatted_date(offset, length, argument):
    stamp, separator, raw = str(argument).partition(':')
    if not stamp.isascii() or not stamp.isdecimal() or len(stamp) > 10 or (
            separator and (not raw.isascii() or not raw.isdecimal() or len(raw) > 2)):
        raise ValueError(tr('Invalid text formatting.'))
    flags = int(raw or 0)
    if (int(stamp) > min(2 ** 31 - 1, time.time() + 1098 * 86400) or flags > 63
            or flags & 1 and flags != 1 or flags & 6 == 6 or flags & 24 == 24
            or length > (31 if flags else 127)):
        raise ValueError(tr('Invalid text formatting.'))
    options = {name: True for bit, name in enumerate(DATE_FLAGS) if flags & (1 << bit)}
    return types.MessageEntityFormattedDate(offset, length, datetime.fromtimestamp(int(stamp), timezone.utc), **options)


def formatted_entities(text, spans=(), emojis=()):
    entities = custom_entities(text, emojis)
    ranges = []
    for start, end, style, argument in spans:
        if style not in STYLES or not 0 <= start < end <= len(text):
            raise ValueError(tr('Invalid text formatting.'))
        if style == 'link' and (urlsplit(argument).scheme not in ('http', 'https', 'tg') or any(c.isspace() for c in argument)):
            raise ValueError(tr('Use an https://, http:// or tg:// link.'))
        for a, b, previous in ranges:
            overlaps = start < b and end > a
            nested = start <= a and end >= b or a <= start and b >= end
            if overlaps and (not nested or style in ('code', 'pre', 'date') or previous in ('code', 'pre', 'date')
                             or style == previous == 'link'
                             or style in ('quote','collapsed_quote') and previous in ('quote','collapsed_quote')):
                raise ValueError(tr('Remove overlapping formatting first.'))
        if style in ('code', 'pre', 'date') and any(start < b and end > a for a, b, _, _ in emojis):
            raise ValueError(tr('Remove overlapping formatting first.'))
        offset = len(text[:start].encode('utf-16-le')) // 2
        length = len(text[start:end].encode('utf-16-le')) // 2
        if style in ('quote','collapsed_quote'):
            entities.append(types.MessageEntityBlockquote(offset,length,collapsed=style=='collapsed_quote'))
        elif style == 'date':
            entities.append(formatted_date(offset, length, argument))
        elif style == 'pre':
            language = str(argument or '').strip()
            if any(c.isspace() for c in language):
                language = ''
            entities.append(types.MessageEntityPre(offset, length, language[:32]))
        else:entities.append(STYLES[style](offset, length, argument) if style == 'link' else STYLES[style](offset, length))
        ranges.append((start, end, style))
    return sorted(entities, key=lambda e: (e.offset, -e.length))


def entity_spans(text, entities):
    """Convert Telegram UTF-16 entity ranges to Python indexes for editor tags."""
    if not entities:return [],[]
    positions, offset = {0: 0}, 0
    for index, char in enumerate(text):
        offset += 2 if ord(char)>0xffff else 1
        positions[offset] = index + 1
    spans, emojis = [], []
    for entity in entities:
        start, end = positions.get(entity.offset), positions.get(entity.offset + entity.length)
        if start is None or end is None or start >= end: continue
        if isinstance(entity, types.MessageEntityCustomEmoji):
            emojis.append((start, end, entity.document_id, text[start:end]))
        if isinstance(entity,types.MessageEntityBlockquote):
            spans.append((start,end,'collapsed_quote' if entity.collapsed else 'quote',''))
            continue
        if isinstance(entity, types.MessageEntityPre):
            spans.append((start, end, 'pre', entity.language or ''))
            continue
        if isinstance(entity, types.MessageEntityFormattedDate):
            if entity.date is not None:
                stamp = int(entity.date.timestamp()) if isinstance(entity.date, datetime) else int(entity.date)
                flags = sum(1 << bit for bit, name in enumerate(DATE_FLAGS) if getattr(entity, name, False))
                spans.append((start, end, 'date', f'{stamp}:{flags}' if flags else str(stamp)))
            continue
        for style, cls in STYLES.items():
            if isinstance(entity, cls): spans.append((start, end, style, getattr(entity, 'url', '')))
    return spans, emojis


def display_segments(message):
    """Replace custom-emoji entity ranges, never duplicate their Unicode fallback."""
    raw = message.raw_text if message.raw_text is not None else message.text
    _, emojis = entity_spans(raw, getattr(message, 'entities', ()))
    prefix = message.text[:-len(raw)] if raw and message.text.endswith(raw) else ''
    cursor = 0
    if prefix: yield prefix
    for start, end, document_id, _ in sorted(emojis):
        if start < cursor: continue
        if start > cursor: yield raw[cursor:start]
        yield document_id
        cursor = end
    if cursor < len(raw): yield raw[cursor:]
    if not raw and not prefix: yield message.text


class MessageTools:
    @tracked_transfer
    async def send_batch(self,peer,paths,text='',spans=(),emojis=(),progress=None,reply_to=None,silent=False,schedule=None,*,photo_quality=None,video_quality=None):
        from contextlib import ExitStack
        from .backend import attachment_path
        from .secret_chats import is_secret_peer
        paths=[attachment_path(path) for path in paths]
        if not 2<=len(paths)<=10:raise ValueError(tr('Choose up to 10 files for one album.'))
        photos=all(is_photo_path(path) for path in paths)
        media=photos or (photo_quality is not None and all(is_media_path(path) for path in paths))
        async with photo_paths(paths,photo_quality,photos=media,video_quality=video_quality if media else None) as paths:
            if is_secret_peer(peer):
                import secrets
                gid = secrets.randbits(62) or 1
                results = []
                async with transfer_timeout(progress) as report:
                    for idx, path in enumerate(paths):
                        msg = await self.secret_chats.send_file(
                            peer, path, progress=report,
                            caption=text if idx == 0 else '',
                            spans=spans if idx == 0 else (),
                            emojis=emojis if idx == 0 else (),
                            reply_to=reply_to, silent=silent, grouped_id=gid,
                        **({'as_photo':is_photo_path(path) and photo_quality!='original'} if photo_quality else {}),
                        )
                        results.append(msg)
                return results
            entities=formatted_entities(text,spans,emojis)
            from .emoji_usage import note
            note(self,emojis,text)
            media=media and photo_quality!='original'
            # Open every source before the request: missing/unreadable files cannot cause a partial upload batch.
            with ExitStack() as stack:
                streams=[stack.enter_context(path.open('rb')) for path in paths]
                async with transfer_timeout(progress) as report:
                    messages=await self.client.send_file(peer,streams,caption=[text]+['']*(len(paths)-1),
                        formatting_entities=[entities]+[[] for _ in paths[1:]],parse_mode=None,force_document=not media,
                        reply_to=reply_to,silent=silent,schedule=schedule,progress_callback=report)
            return [self.message(message) for message in messages]

    @tracked_transfer
    async def send_formatted(self, peer, text, spans, emojis=(), path=None, progress=None, reply_to=None, as_photo=False, silent=False, schedule=None, *, photo_quality=None, video_quality=None):
        from .backend import attachment_path
        files=[attachment_path(path)] if path else []
        async with photo_paths(files,photo_quality,photos=as_photo,video_quality=video_quality) as prepared:
            path=prepared[0] if prepared else None
            as_photo=as_photo and photo_quality!='original'
            as_video=bool(path and is_video_path(path) and photo_quality not in (None,'original'))
            from .secret_chats import is_secret_peer
            if is_secret_peer(peer):
                async with transfer_timeout(progress) as report:
                    return await self.secret_chats.send_formatted(
                        peer, text, spans, emojis, path=path, progress=report,
                        reply_to=reply_to, as_photo=as_photo, silent=silent, schedule=schedule
                    )
            entities = formatted_entities(text, spans, emojis)
            from .emoji_usage import note
            note(self, emojis, text)
            if path:
                from .backend import attachment_path
                with attachment_path(path).open('rb') as stream:
                    async with transfer_timeout(progress) as report:
                        result = await self.client.send_file(peer, stream, caption=text, formatting_entities=entities,
                                                             parse_mode=None, force_document=not (as_photo or as_video), progress_callback=report, reply_to=reply_to, silent=silent, schedule=schedule)
            else:
                result = await self.client.send_message(peer, text, formatting_entities=entities, parse_mode=None, reply_to=reply_to, silent=silent, schedule=schedule)
            return self.message(result)

    @tracked_transfer
    async def send_audio(self, peer, path, voice=False, duration=0, reply_to=None):
        from .secret_chats import is_secret_peer
        if is_secret_peer(peer):
            async with transfer_timeout() as report:
                return await self.secret_chats.send_file(
                    peer, path, progress=report, voice=voice, duration=duration, reply_to=reply_to
                )
        from .backend import attachment_path
        options = {'force_document': False, 'voice_note': voice, 'reply_to': reply_to}
        if voice:
            options.update(mime_type='audio/ogg', attributes=[types.DocumentAttributeAudio(duration=max(1, round(duration)), voice=True)])
        with attachment_path(path).open('rb') as stream:
            async with transfer_timeout() as report:
                return self.message(await self.client.send_file(peer, stream, progress_callback=report, **options))

    async def translate_messages(self, peer, ids, language, premium=False):
        if premium and not await self.premium_enabled():
            raise ValueError(tr('Automatic chat translation requires Telegram Premium.'))
        from .message_translation import translate_rows

        peer = await self.client.get_input_entity(peer)
        return await translate_rows(self.client, peer, ids, language, tr('Incomplete translation. Try again.'))

    async def compose_ai(self, text, spans=(), emojis=(), mode='proofread', language='en'):
        if mode not in ('proofread', 'emojify', 'translate'): raise ValueError('Unknown AI operation')
        result = await self.client(functions.messages.ComposeMessageWithAIRequest(
            types.TextWithEntities(text, formatted_entities(text, spans, emojis)),
            proofread=True if mode == 'proofread' else None,
            emojify=True if mode == 'emojify' else None,
            translate_to_lang=language if mode == 'translate' else None))
        return result.result_text

    async def summarize_message(self, peer, message_id, language):
        return await self.client(functions.messages.SummarizeTextRequest(
            await self.client.get_input_entity(peer), message_id, to_lang=language))

    async def transcribe_audio(self, peer, message_id):
        return await self.client(functions.messages.TranscribeAudioRequest(
            await self.client.get_input_entity(peer), message_id))
