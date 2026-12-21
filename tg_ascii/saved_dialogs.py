"""Telegram Saved Messages. An origin filters the self chat, never the source chat."""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import datetime, timezone

from telethon import functions, types as t, utils

from .i18n import tr
from .messaging_features import reaction_id, reaction_value
from .sticker_search import cached

rpc = functions.messages
HIDDEN = 2666000
PAGE = 40
PREMIUM = 'Saved message tags require Telegram Premium.'
LEGACY = 'Remove the old reactions from this message before adding tags.'


def changed(backend):
    backend._saved_revision = getattr(backend, '_saved_revision', 0) + 1
    if getattr(backend, 'on_change', None):
        backend.on_change('saved_changed', None)


def update(backend, event):
    """No network reads on updates. Only invalidate the session receiving this event."""
    if isinstance(event, (t.UpdateSavedReactionTags, t.UpdateSavedDialogPinned, t.UpdatePinnedSavedDialogs)):
        changed(backend)
        return
    me = getattr(getattr(backend, 'account_profile', None), 'user_id', None)
    if not me:
        return
    if isinstance(event, t.UpdateShortMessage):
        if event.user_id == me:
            changed(backend)
        return
    if isinstance(event, (t.UpdateNewMessage, t.UpdateEditMessage)):
        peer = getattr(event.message, 'peer_id', None)
    elif isinstance(event, t.UpdateMessageReactions):
        peer = event.peer
    elif isinstance(event, t.UpdateDeleteMessages):
        known = getattr(backend, '_saved_seen', {})
        if any(mid in known for mid in event.messages):
            changed(backend)
        return
    else:
        return
    if isinstance(peer, t.PeerUser) and peer.user_id == me:
        changed(backend)


def _track(backend, mid):
    known = backend.__dict__.setdefault('_saved_seen', OrderedDict())
    known[mid] = None
    known.move_to_end(mid)
    if len(known) > 1024:
        known.popitem(last=False)


async def _identity(backend, *, require_premium=False):
    user = await backend.account_profile.ensure()
    if not user:
        raise ValueError(tr('The active account changed.'))
    premium = bool(user.premium)
    if require_premium and not premium:
        raise ValueError(tr(PREMIUM))
    return user.id, premium


def _peer_id(value):
    from .secret_chats import is_secret_peer
    if type(value) is not int or not value or abs(value) >= 2**53 or is_secret_peer(value):
        raise ValueError('Invalid saved origin')
    return value


async def _peer(backend, peer, me):
    if _peer_id(peer) == me:
        return t.InputPeerSelf()
    if peer == HIDDEN:
        return t.InputPeerUser(HIDDEN, 0)
    return await backend.client.get_input_entity(peer)


def _emoji(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 32:
        raise ValueError('Invalid reaction')
    if value.isascii() and value.isdecimal():
        if not 0 < int(value) < 2**63:
            raise ValueError('Invalid emoji ID')
        return reaction_value(int(value))
    return reaction_value(value)


def _value(reaction):
    value = reaction_id(reaction)
    return str(value) if value is not None else ''


def _entities(answer):
    return {utils.get_peer_id(x): x for x in (*answer.users, *answer.chats)}


def _message(backend, message, entities, me):
    if not isinstance(message, (t.Message, t.MessageService)) or message.date is None:
        return None
    if not isinstance(message.peer_id, t.PeerUser) or message.peer_id.user_id != me:
        return None
    # Raw TL results lack the entity/attachment initialization of iter_messages.
    message._finish_init(backend.client, entities, t.InputPeerSelf())
    _track(backend, message.id)
    return backend.message(message)


def _dialogs(backend, answer, me, pinned):
    entities = _entities(answer)
    messages = {m.id: m for m in answer.messages}
    for dialog in answer.dialogs:
        peer = utils.get_peer_id(dialog.peer)
        entity = entities.get(peer)
        name = utils.get_display_name(entity) if entity and peer not in (me, HIDDEN) else ''
        message = _message(backend, messages.get(dialog.top_message), entities, me)
        yield {'id': peer, 'name': name or ('' if peer in (me, HIDDEN) else str(peer)),
               'self': peer == me, 'anonymous': peer == HIDDEN, 'pinned': pinned or bool(dialog.pinned),
               'preview': ' '.join((message.text or '').split())[:180] if message else '',
               'date': int(message.date.timestamp()) if message else 0}


async def saved_dialogs(backend, offset=''):
    me, premium = await _identity(backend)
    when, mid, origin = None, 0, t.InputPeerEmpty()
    if offset:
        if not isinstance(offset, str) or len(offset) > 80:
            raise ValueError('Invalid saved offset')
        stamp, mid, key = map(int, offset.split(':'))
        if not 0 <= stamp < 2**31 or not 0 < mid < 2**31:
            raise ValueError('Invalid saved offset')
        when = datetime.fromtimestamp(stamp, timezone.utc) if stamp else None
        origin = await _peer(backend, key, me)
    request = rpc.GetSavedDialogsRequest(when, mid, origin, PAGE, 0, exclude_pinned=True)
    if offset:
        answer = await backend.client(request)
        rows = {}
    else:
        # A separate pinned page means even a long pin list cannot swallow the cursor.
        pins, answer = await asyncio.gather(backend.client(rpc.GetPinnedSavedDialogsRequest()), backend.client(request))
        rows = {r['id']: r for r in _dialogs(backend, pins, me, True)}
    cursor = ''
    for dialog, item in zip(answer.dialogs, _dialogs(backend, answer, me, False)):
        rows.setdefault(item['id'], item)
        if isinstance(answer, t.messages.SavedDialogsSlice):
            cursor = f"{item['date']}:{dialog.top_message}:{item['id']}"
    if (cursor == offset or (answer.dialogs and answer.dialogs[-1].top_message == 1)
            or (not offset and getattr(answer, 'count', None) == len(answer.dialogs))):
        cursor = ''
    return {'me': me, 'premium': premium, 'dialogs': list(rows.values()), 'next': cursor}


def tag_state(raw):
    """Never infer tags from old reactions or from the forwarding attribution."""
    reactions = getattr(raw, 'reactions', None)
    rows = getattr(reactions, 'results', ()) or ()
    tagged = bool(getattr(reactions, 'reactions_as_tags', False))
    tags = [_value(r.reaction) for r in rows] if tagged else []
    return {'saved_tags': [v for v in tags if v], 'legacy_reactions': bool(rows and not tagged)}


async def saved_history(backend, peer=None, offset=0, query='', tags=()):
    if not isinstance(tags, (list, tuple)) or len(tags) > 100 or not isinstance(query, str) or len(query) > 4096:
        raise ValueError('Invalid saved search')
    if type(offset) is not int or not 0 <= offset < 2**31:
        raise ValueError('Invalid saved offset')
    me, premium = await _identity(backend, require_premium=bool(tags))
    origin = await _peer(backend, peer, me) if peer is not None else None
    options = dict(offset_id=offset, add_offset=0, limit=PAGE, max_id=0, min_id=0, hash=0)
    if query.strip() or tags:
        request = rpc.SearchRequest(t.InputPeerSelf(), query.strip(), t.InputMessagesFilterEmpty(), None, None,
                                    saved_peer_id=origin, saved_reaction=[_emoji(v) for v in dict.fromkeys(tags)] or None,
                                    **options)
    elif origin is not None:
        request = rpc.GetSavedHistoryRequest(origin, offset_date=None, **options)
    else:
        request = rpc.GetHistoryRequest(t.InputPeerSelf(), offset_date=None, **options)
    answer = await backend.client(request)
    entities = _entities(answer)
    rows, seen = [], set()
    for raw in answer.messages:
        if raw.id <= 0 or raw.id in seen or (offset and raw.id >= offset):
            continue
        seen.add(raw.id)
        message = _message(backend, raw, entities, me)
        if message:
            rows.append({'message': message, **tag_state(raw)})
    cursor = min(seen) if seen and not isinstance(answer, t.messages.Messages) else 0
    position = getattr(answer, 'offset_id_offset', None) if offset else 0
    count = getattr(answer, 'count', None)
    if cursor == 1 or (position is not None and count is not None and not getattr(answer, 'inexact', False)
                       and position + len(answer.messages) >= count):
        cursor = 0
    return {'me': me, 'premium': premium, 'messages': rows, 'next': cursor}


async def _change(backend, request):
    if not await backend.client(request):
        raise ValueError(tr('Could not save changes.'))
    changed(backend)
    return True


async def saved_pin(backend, peer, pinned):
    if type(pinned) is not bool:
        raise ValueError('Invalid pin')
    me, _ = await _identity(backend)
    target = t.InputDialogPeer(await _peer(backend, peer, me))
    return await _change(backend, rpc.ToggleSavedDialogPinRequest(target, pinned=pinned))


async def saved_order(backend, peers):
    if not isinstance(peers, (tuple, list)) or not 1 <= len(peers) <= 100 or len(set(peers)) != len(peers):
        raise ValueError('Invalid pin order')
    me, _ = await _identity(backend)
    targets = [t.InputDialogPeer(await _peer(backend, p, me)) for p in peers]
    # Do not silently drop pins newly made by another client.
    return await _change(backend, rpc.ReorderPinnedSavedDialogsRequest(targets, force=False))


async def saved_tags(backend, peer=None):
    me, premium = await _identity(backend)
    if not premium:
        return {'premium': False, 'tags': [], 'defaults': []}
    target = await _peer(backend, peer, me) if peer is not None else None
    key = ('saved-tags', getattr(backend, '_saved_revision', 0), peer)
    tags, defaults = await asyncio.gather(
        cached(backend, key, lambda: backend.client(rpc.GetSavedReactionTagsRequest(0, peer=target)), ttl=45),
        cached(backend, ('saved-default-tags',), lambda: backend.client(rpc.GetDefaultTagReactionsRequest(0)), ttl=3600),
        return_exceptions=True)
    if isinstance(tags, BaseException):
        raise tags
    rows = [{'value': value, 'title': tag.title or '', 'count': tag.count}
            for tag in tags.tags if (value := _value(tag.reaction))]
    rows.sort(key=lambda tag: tag['count'], reverse=True)
    known = {tag['value'] for tag in rows}
    suggested = dict.fromkeys(v for r in getattr(defaults, 'reactions', ())
                              if (v := _value(r)) and v not in known)
    return {'premium': True, 'tags': rows, 'defaults': list(suggested)}


async def saved_tag_title(backend, value, title=''):
    await _identity(backend, require_premium=True)
    if not isinstance(title, str) or len(title.strip()) > 12 or any(ord(c) < 32 for c in title):
        raise ValueError(tr('Tag names can have up to 12 characters.'))
    return await _change(backend, rpc.UpdateSavedReactionTagRequest(_emoji(value), title=title.strip() or None))


async def _original(backend, me, ident):
    if type(ident) is not int or not 0 < ident < 2**31:
        raise ValueError('Invalid saved message')
    original = await backend.checked_message(me, ident)
    if original.id != ident or utils.get_peer_id(original.peer_id) != me:
        raise ValueError(tr('This message is no longer available in this chat.'))
    return original


async def saved_message_tags(backend, id):
    me, _ = await _identity(backend)
    return tag_state(await _original(backend, me, id))


async def saved_tag(backend, id, value, enabled):
    if type(enabled) is not bool:
        raise ValueError('Invalid tag state')
    me, _ = await _identity(backend, require_premium=True)
    raw = await _set_tag(backend, me, id, value, enabled)
    if getattr(backend, 'on_change', None):
        # Share the confirmed server copy with the chronological chat, without another fetch.
        backend.on_change('edit', (me, backend.message(raw)))
    return {'saved_tags': tag_state(raw)['saved_tags']}


async def toggle_tag(backend, me, ident, value):
    """Normal reaction gestures in Saved Messages must preserve the other tags."""
    return await _set_tag(backend, me, ident, str(value), None)


async def _set_tag(backend, me, ident, value, enabled):
    _emoji(value)
    lock = getattr(backend, '_saved_tag_lock', None)
    if lock is None:
        lock = backend._saved_tag_lock = asyncio.Lock()
    async with lock:
        original = await _original(backend, me, ident)
        state = tag_state(original)
        if state['legacy_reactions']:
            # A normal tap can remove a previous reaction, never replace one.
            selected = [_value(r.reaction) for r in original.reactions.results]
            if enabled is not None or value not in selected:
                raise ValueError(tr(LEGACY))
        else:
            selected = state['saved_tags']
        if enabled is not None and (value in selected) == enabled:
            return original
        if value in selected:
            selected.remove(value)
        else:
            selected.append(value)
        await _change(backend, rpc.SendReactionRequest(t.InputPeerSelf(), ident, reaction=[_emoji(v) for v in selected]))
        backend._reaction_epoch = getattr(backend, '_reaction_epoch', 0) + 1
        return await _original(backend, me, ident)
