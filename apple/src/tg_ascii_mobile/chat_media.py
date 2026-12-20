"""Chat editing and Telegram's document catalogues. Never resolve a user or bot per row."""
import asyncio
import random
import time

from telethon import functions as f, types as t
from tg_ascii.sticker_search import cached, emoji_query
from .send_rules import rules


def edit_policy(backend, message, peer=None, *, now=None):
    """Match ChatMessageEditing.swift for text, links and captions. Attached files can have no caption."""
    denied = {'edit_text': None, 'edit_media': None, 'edit_until': None}
    kind = message.media_kind
    if (message.service or message.forwarded or message.via_bot_id or message.id <= 0
            or kind not in ('', None, 'webpage', 'image', 'photo', 'video', 'audio', 'file', 'gif')
            or getattr(message, '_uneditable', False)):
        return denied
    media = message.media
    if media is not None and not isinstance(media, (t.MessageMediaPhoto, t.MessageMediaDocument, t.MessageMediaWebPage)):
        return denied
    if media is None and not message.raw_text:
        return denied
    if getattr(media, 'ttl_seconds', None):
        return denied
    document = getattr(media, 'document', None)
    if any(isinstance(a, t.DocumentAttributeSticker) or getattr(a, 'round_message', False)
           for a in getattr(document, 'attributes', ())):
        return denied
    peer = peer or getattr(message, '_edit_peer', None)
    entity = (getattr(backend, '_capability_entities', None) or {}).get(peer)
    client = getattr(backend, 'client', None)
    saved = bool(peer and (peer == getattr(client, '_self_id', None) or getattr(entity, 'is_self', False)))
    channel = isinstance(entity, t.Channel)
    broadcast = channel and entity.broadcast
    admin = getattr(entity, 'admin_rights', None)
    creator = getattr(entity, 'creator', False)
    if not message.outgoing and not (broadcast and (creator or getattr(admin, 'edit_messages', None))):
        return denied
    if not rules(entity)['can_send'] and not (broadcast and getattr(admin, 'edit_messages', None)):
        return denied
    until = None
    if not (saved or broadcast or channel and (creator or getattr(admin, 'pin_messages', False))):
        interval = getattr(getattr(client, '_config', None), 'edit_time_limit', None)
        if not isinstance(interval, int):
            interval = (getattr(backend, '_capability_config', None) or {}).get('edit_time_limit', 172800)
        if not message.date:
            return denied
        until = int(message.date.timestamp()) + interval
        if until <= (time.time() if now is None else now):
            return denied
    replace = 'all'
    if any(getattr(a, 'voice', False) for a in getattr(document, 'attributes', ())):
        replace = None
    elif message.grouped_id is not None:
        replace = 'audio' if kind == 'audio' else 'file' if kind == 'file' else 'visual'
    return {'edit_text': message.raw_text or '', 'edit_media': replace, 'edit_until': until}


def premium_thumb(document):
    return next((thumb for thumb in getattr(document, 'video_thumbs', None) or ()
                 if getattr(thumb, 'type', None) == 'f' and 0 < thumb.size <= 4 * 1024 * 1024), None)


async def gifs(core, query=None, offset=None):
    """Only Telegram-hosted documents. Search uses the configured bot and an empty peer."""
    account, backend = core.account, core.backend
    if query is None:
        saved = await cached(backend, ('saved-gifs',),
                             lambda: backend.client(f.messages.GetSavedGifsRequest(hash=0)), ttl=5)
        core.check_backend_context(account, backend)
        documents = getattr(saved, 'gifs', None) or []
        if documents:
            return core.remember_documents(documents)
        return (await gifs(core, ''))['documents']
    query = str(query).strip()[:100]
    offset = str(offset or '')[:256]

    async def fetch():
        config = getattr(backend.client, '_config', None)
        if config is None:
            config = await cached(backend, ('telegram-gif-config',),
                                  lambda: backend.client(f.help.GetConfigRequest()), ttl=3600)
        username = getattr(config, 'gif_search_username', None)
        if not username:
            return [], None
        core.check_backend_context(account, backend)
        results = await backend.client.inline_query(username, query, offset=offset)
        return ([row.document for row in results if row.type in ('gif', 'mpeg4_gif')
                 and isinstance(row.document, t.Document)], results.next_offset or None)

    documents, after = await cached(backend, ('mobile-gifs', query, offset), fetch, ttl=60)
    core.check_backend_context(account, backend)
    return {'documents': core.remember_documents(documents), 'packs': [], 'next': after}


async def packs(core, ids):
    """One metadata batch followed by one request per distinct set, in first occurrence order."""
    account, backend = core.account, core.backend
    store = core.__dict__.get('sticker_store', {})
    ordered = list(dict.fromkeys(int(ident) for ident in ids[:200]))
    known = {ident: store[ident] for ident in ordered if ident in store}
    missing = [ident for ident in ordered if ident not in known]
    if missing:
        known.update((doc.id, doc) for doc in await backend.custom_emoji_documents(missing))
        core.check_backend_context(account, backend)
    distinct = {}
    for ident in ordered:
        document = known.get(ident)
        for attribute in getattr(document, 'attributes', ()):
            if isinstance(attribute, (t.DocumentAttributeCustomEmoji, t.DocumentAttributeSticker)):
                pack = attribute.stickerset
                if isinstance(pack, (t.InputStickerSetID, t.InputStickerSetShortName)):
                    distinct.setdefault((getattr(pack, 'id', None), getattr(pack, 'short_name', None)), document)
                break
    groups = list(distinct.values())
    result = []
    seen = set()
    for start in range(0, len(groups), 4):
        page = await asyncio.gather(*(backend.document_pack(doc) for doc in groups[start:start + 4]),
                                    return_exceptions=True)
        core.check_backend_context(account, backend)
        for item in page:
            if isinstance(item, BaseException) or item.set.id in seen:
                continue
            seen.add(item.set.id)
            result.append({'pack': core.pack_json([item.set])[0], 'installed': bool(item.set.installed_date),
                           'documents': core.remember_documents(item.documents)})
    return result


async def effect(core, emoji, sticker):
    """Return a locally renderable Telegram effect without synthesizing or sending any interaction."""
    if sticker is not None:
        ident = int(sticker)
        document = core.__dict__.get('sticker_store', {}).get(ident)
        if ident > 0 and premium_thumb(document):
            # Private negative namespace reserved for the file's 'f' video thumb.
            return {'id': str(-ident)}
        return None
    value = str(emoji).replace('\ufe0f', '')
    if len(value) > 24 or not emoji_query(value):
        return None
    if value in ('🧡', '💛', '💚', '💙', '💜', '🖤', '🤍', '🤎'):
        value = '❤'
    account, backend = core.account, core.backend

    async def catalogue():
        data = await backend.client(f.messages.GetStickerSetRequest(t.InputStickerSetAnimatedEmojiAnimations(), hash=0))
        documents = {doc.id: doc for doc in data.documents}
        return {entry.emoticon.replace('\ufe0f', ''): [documents[key] for key in entry.documents if key in documents]
                for entry in data.packs}

    available = await cached(backend, ('mobile-emoji-effects',), catalogue, ttl=3600)
    core.check_backend_context(account, backend)
    # Only the effect lookup falls back to the base emoji. Keep the sender's glyph and tone.
    options = available.get(value) or available.get(value.translate(dict.fromkeys(range(0x1F3FB, 0x1F400))))
    return core.remember_documents([random.choice(options)])[0] if options else None
