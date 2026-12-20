"""Small, account-scoped chat operations shared by a paired and an independent Apple Watch."""
import base64
import time
from copy import copy
from telethon import types as t, utils


def can_edit(item, peer, client):
    if (not getattr(item, 'out', False) or getattr(item, 'noforwards', False)
            or getattr(getattr(item, 'chat', None), 'noforwards', False)
            or getattr(item, 'via_bot_id', None) or getattr(item, 'fwd_from', None)
            or getattr(item, 'action', None) or getattr(item, 'rich_message', None)):
        return False
    media = getattr(item, 'media', None)
    if media is not None and not isinstance(media, (t.MessageMediaPhoto, t.MessageMediaDocument, t.MessageMediaWebPage)):
        return False
    if getattr(media, 'ttl_seconds', None) or getattr(item, 'ttl_period', None):
        return False
    document = getattr(media, 'document', None)
    if any(isinstance(a, t.DocumentAttributeSticker) or getattr(a, 'round_message', False)
           for a in getattr(document, 'attributes', ())):
        return False
    if not getattr(item, 'message', '') and not isinstance(media, (t.MessageMediaPhoto, t.MessageMediaDocument)):
        return False
    chat = getattr(item, 'chat', None)
    if peer == getattr(client, '_self_id', None) or getattr(chat, 'is_self', False):
        return True
    if isinstance(chat, t.Channel) and (chat.broadcast or chat.creator or getattr(chat.admin_rights, 'pin_messages', False)):
        return True
    date = getattr(item, 'date', None)
    limit = getattr(getattr(client, '_config', None), 'edit_time_limit', None) or 172800
    return bool(date and date.timestamp() + limit > time.time())


def preview_kind(item):
    if (getattr(item, 'noforwards', False) or getattr(item, 'ttl_period', None)
            or getattr(getattr(item, 'chat', None), 'noforwards', False)):
        return None
    media = getattr(item, 'media', None)
    if getattr(media, 'ttl_seconds', None):
        return None
    if isinstance(media, t.MessageMediaPhoto):
        return 'image'
    if isinstance(media, t.MessageMediaDocument):
        if any(isinstance(a, t.DocumentAttributeSticker) for a in getattr(media.document, 'attributes', ())):
            return 'sticker'
        if any(isinstance(a, t.DocumentAttributeVideo) for a in getattr(media.document, 'attributes', ())):
            return 'video'
    return None


def metadata(item, peer, client):
    editable = can_edit(item, peer, client)
    caption = isinstance(getattr(item, 'media', None), (t.MessageMediaPhoto, t.MessageMediaDocument))
    result = {'editable': editable, 'preview_kind': preview_kind(item)}
    if editable and (caption or isinstance(getattr(item, 'media', None), t.MessageMediaWebPage)):
        result['edit_caption'] = item.message or ''
    if item.media or any(not isinstance(e, t.MessageEntityCustomEmoji) for e in getattr(item, 'entities', None) or ()):
        result['ordinary_text'] = True
    return result


def edited_entities(before, after, entities):
    """Maintain UTF-16 ranges on either side of the edit, including adjacent duplicate custom glyphs."""
    start, left, right = 0, len(before), len(after)
    while start < min(left, right) and before[start] == after[start]:
        start += 1
    while left > start and right > start and before[left - 1] == after[right - 1]:
        left -= 1
        right -= 1
    def units(text):
        return len(text.encode('utf-16-le')) // 2
    prefix, old, new = units(before[:start]), units(before[:left]), units(after[:right])
    result = []
    for original in entities or ():
        entity = copy(original)
        a, b = entity.offset, entity.offset + entity.length
        if a >= old:
            entity.offset += new - old
        elif b > prefix:
            if isinstance(entity, t.MessageEntityCustomEmoji):
                continue
            begin = min(a, prefix)
            end = b + new - old if b >= old else new
            if end <= begin:
                continue
            entity.offset, entity.length = begin, end - begin
        result.append(entity)
    return result


async def perform(client, body, valid, restricted):
    """Fetch one verified row. Only a small Telegram thumbnail can leave the phone."""
    peer, ident = body.get('peer'), body.get('id')
    if type(peer) is not int or peer < -2_000_000_000_000 or type(ident) is not int or not 0 < ident <= 0x7fffffff:
        raise ValueError('Invalid message.')
    valid()
    row = await client.get_messages(peer, ids=ident)
    valid()
    if (not row or row.id != ident or utils.get_peer_id(row.peer_id) != peer or restricted(row)
            or getattr(getattr(row, 'chat', None), 'noforwards', False)):
        raise ValueError('Invalid message.')
    if body['op'] == 'message_thumbnail':
        if not preview_kind(row):
            return {}
        media = row.media
        source = getattr(media, 'photo', None) or getattr(media, 'document', None)
        sizes = getattr(source, 'sizes', None) or getattr(source, 'thumbs', None) or ()
        options = [size for size in sizes if isinstance(size, (t.PhotoSize, t.PhotoCachedSize))
                   and 0 < (getattr(size, 'size', None) or len(getattr(size, 'bytes', b''))) <= 32000]
        if not options:
            return {}
        thumb = max(options, key=lambda size: size.w * size.h)
        data = await client.download_media(row, file=bytes, thumb=thumb)
        valid()
        return {'image': base64.b64encode(data).decode('ascii')} if data and len(data) <= 32000 else {}
    new = body.get('text')
    before = row.message or ''
    if (body['op'] != 'message_edit' or not can_edit(row, peer, client) or before != body.get('original')
            or not isinstance(new, str) or len(new) > 4096 or not new.strip() and
            not isinstance(row.media, (t.MessageMediaPhoto, t.MessageMediaDocument))):
        raise ValueError('Invalid message.')
    if before != new:
        entities = edited_entities(before, new, getattr(row, 'entities', ()))
        await client.edit_message(peer, ident, new, formatting_entities=entities, parse_mode=None)
        valid()
    return {'ok': True}


def bot_summary(user):
    """Public metadata only. Never transfer browser credentials or a signed URL."""
    if not isinstance(user, t.User) or not user.bot or user.deleted:
        return {}
    count = user.bot_active_users
    return {'bot_active_users': count if type(count) is int and count > 0 else None,
            'bot_has_main_app': bool(user.bot_has_main_app)}


async def bot_link(client, peer, valid, restricted):
    """Resolve the public alias at tap time, not from a possibly outdated watch cache."""
    import re
    valid()
    if type(peer) is not int or peer <= 0:
        return {}
    user = await client.get_entity(t.PeerUser(peer))
    valid()
    if not bot_summary(user).get('bot_has_main_app') or user.id != peer or restricted(user):
        return {}
    names = [user.username, *(u.username for u in user.usernames or () if u.active)]
    for name in names:
        if re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,31}', name or ''):
            return {'username': name}
    return {}


async def greeting(client, body, valid, restricted, *, send=None, preview=True):
    """A single-use, short-lived choice bound to this client, account and empty private dialog."""
    import asyncio
    import secrets
    from telethon import errors, functions

    peer, owner = body.get('peer'), body.get('account')
    valid()
    if (type(peer) is not int or peer <= 0 or peer == getattr(client, '_self_id', None)
            or not owner or body.get('topic_id') is not None):
        return {}
    sending = body['op'] == 'send_greeting'
    token = body.get('token')
    choice = getattr(client, '_watch_greeting', None)
    if sending:
        if (not choice or not isinstance(token, str) or choice[:3] != (owner, peer, token)
                or time.monotonic() > choice[3]):
            raise ValueError('Greeting unavailable')
        client._watch_greeting = None  # consume before the first await, including on ambiguous send failures
    user = await client.get_entity(t.PeerUser(peer))
    valid()
    if (not isinstance(user, t.User) or user.id != peer or user.bot or user.is_self or user.deleted
            or user.support or user.scam or restricted(user)):
        return {}
    result = await client(functions.users.GetFullUserRequest(user))
    valid()
    full = result.full_user
    user = next((u for u in result.users if isinstance(u, t.User) and u.id == peer), user)
    intro = getattr(full, 'business_intro', None)
    paid = getattr(user, 'send_paid_messages_stars', None) or getattr(full, 'send_paid_messages_stars', None)
    if (full.id != peer or getattr(full, 'blocked', False) or user.bot or user.is_self or user.deleted
            or user.support or user.scam or restricted(user) or restricted(full) or (paid and (sending or not intro))):
        return {}
    if user.contact_require_premium or getattr(full, 'contact_require_premium', False):
        premium = getattr(await client.get_me(), 'premium', False)
        valid()
        if not premium:
            return {}
    latest = await client.get_messages(peer, limit=1)
    valid()
    if latest:
        return {}
    sticker = getattr(intro, 'sticker', None)
    if sending:
        if getattr(sticker, 'id', None) != choice[5] or restricted(choice[4]):
            return {}
        if send:
            await send(peer, choice[4])
        else:
            await client.send_file(peer, choice[4], force_document=False)
        valid()
        return {'ok': True}
    answer = {'title': (getattr(intro, 'title', '') or '')[:256],
              'description': (getattr(intro, 'description', '') or '')[:512]}
    custom = getattr(sticker, 'id', None)
    if not sticker:
        cached = getattr(client, '_watch_greeting_pack', None)
        if not cached or cached[0] != owner or cached[1] < time.monotonic():
            try:
                pack = await client(functions.messages.GetStickersRequest('👋⭐️', hash=0))
            except (OSError, errors.RPCError):
                valid()
                if intro:
                    return answer
                raise
            valid()
            docs = [doc for doc in pack.stickers if isinstance(doc, t.Document) and not restricted(doc)]
            if not docs:
                return answer
            client._watch_greeting_pack = cached = owner, time.monotonic() + 1800, docs
        previous = getattr(client, '_last_watch_greeting', None)
        sticker = secrets.choice([d for d in cached[2] if d.id != previous] or cached[2])
        client._last_watch_greeting = sticker.id
    if not isinstance(sticker, t.Document) or restricted(sticker):
        return answer
    attribute = next((a for a in sticker.attributes if isinstance(a, t.DocumentAttributeSticker)), None)
    if attribute is None:
        return answer
    answer['emoji'] = (attribute.alt or '👋')[:24]
    if preview:
        thumbs = [size for size in sticker.thumbs or () if isinstance(size, (t.PhotoSize, t.PhotoCachedSize))
                  and 0 < (getattr(size, 'size', None) or len(getattr(size, 'bytes', b''))) <= 28000
                  and 0 < size.w <= 512 and 0 < size.h <= 512]
        if thumbs:
            try:
                data = await asyncio.wait_for(client.download_media(
                    sticker, file=bytes, thumb=max(thumbs, key=lambda s: s.w * s.h)), 8)
                if data and len(data) <= 28000:
                    answer['image'] = base64.b64encode(data).decode('ascii')
            except (OSError, asyncio.TimeoutError, errors.RPCError):
                pass
            valid()
    if not paid:
        answer['token'] = secrets.token_urlsafe(16)
        client._watch_greeting = owner, peer, answer['token'], time.monotonic() + 300, sticker, custom
    return answer
