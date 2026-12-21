"""Navigate unread mentions independently of history, reactions and voice playback."""
import asyncio
from telethon import functions as f, types as t, utils
from .peer_tools import is_secret_peer


def listenable(message):
    doc = getattr(getattr(message, 'media', None), 'document', None)
    return any(getattr(a, 'voice', False) or getattr(a, 'round_message', False)
               for a in getattr(doc, 'attributes', ()))


def topic_of(message):
    reply = getattr(message, 'reply_to', None)
    if getattr(reply, 'forum_topic', False):
        return getattr(reply, 'reply_to_top_id', None) or reply.reply_to_msg_id or 1
    return 1


async def action(backend, peer, action='next', ids=(), topic_id=None, count=0, *,
                 include_message=False, validate=None, allowed=None):
    if (action not in ('next', 'seen', 'all') or type(peer) is not int or not peer or is_secret_peer(peer)
            or topic_id is not None and (type(topic_id) is not int or not 0 < topic_id < 2**31)):
        raise ValueError('Invalid mention scope.')
    if (not isinstance(ids, (list, tuple)) or len(ids) > 100 or (ids and action != 'seen')
            or any(type(i) is not int or not 0 < i < 2**31 for i in ids)):
        raise ValueError('Invalid message IDs.')
    count = max(0, int(count))
    ids = list(dict.fromkeys(ids))
    check = validate or (lambda: None)
    client = backend.client
    check()
    if action == 'seen' and not ids:
        return dict(id=None, count=count)
    async with asyncio.timeout(30):
        dest = await client.get_input_entity(peer)
        check()
        if utils.get_peer_id(dest) != peer:
            raise ValueError('Chat changed.')
        if action == 'all':
            for _ in range(64):
                result = await client(f.messages.ReadMentionsRequest(dest, top_msg_id=topic_id))
                check()
                if not getattr(result, 'offset', 0):
                    return dict(id=None, count=0)
            raise RuntimeError('Incomplete mention history.')
        if action == 'seen':
            request = (f.channels.ReadMessageContentsRequest(dest, ids) if isinstance(dest, t.InputPeerChannel)
                       else f.messages.ReadMessageContentsRequest(ids))
            if await client(request) is False:
                raise ValueError('Telegram did not acknowledge the mentions.')
            check()
            return dict(id=None, count=max(0, count-len(ids)))
        # Jump directly near the oldest result. Correct a stale dialog count once.
        for attempt in range(2):
            offset = max(0, count-1)
            page = await client(f.messages.GetUnreadMentionsRequest(dest, 0, offset, 1, 0, 0, top_msg_id=topic_id))
            check()
            rows = [m for m in page.messages if isinstance(m, t.Message) and m.id > 0 and m.peer_id
                    and utils.get_peer_id(m.peer_id) == peer and (topic_id is None or topic_of(m) == topic_id)]
            actual = getattr(page, 'count', None)
            count = max(0, int(actual if actual is not None else offset + len(rows) if rows else 0))
            if not count:
                return dict(id=None, count=0)
            if not attempt and offset != count-1:
                continue
            if not rows:
                raise ValueError('Mention unavailable.')
            raw = min(rows, key=lambda x:x.id)
            entities = {utils.get_peer_id(r):r for k in ('users', 'chats') for r in getattr(page,k,()) or ()}
            if peer in entities:
                raw._chat = entities[peer]
            if raw.from_id and utils.get_peer_id(raw.from_id) in entities:
                raw._sender = entities[utils.get_peer_id(raw.from_id)]
            if allowed and not allowed(raw):
                raise PermissionError('Message unavailable.')
            result = dict(id=raw.id, count=count, needs_playback=listenable(raw))
            if include_message:
                result['message'] = backend.message(raw)
            return result
