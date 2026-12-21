"""Read the reactions of one account and one conversation, independently of message history."""
import asyncio

from telethon import functions, types, utils


async def action(backend, peer, action='next', ids=(), topic_id=None, count=0, *, validate=None):
    from .secret_chats import is_secret_peer
    if action not in ('next', 'seen', 'all') or is_secret_peer(peer):
        raise ValueError('Invalid reaction action')
    if topic_id is not None and (type(topic_id) is not int or topic_id < 1):
        raise ValueError('Invalid topic')
    count = max(0, int(count))
    if action == 'seen':
        ids = list(dict.fromkeys(ids))
        if len(ids) > 100 or any(type(i) is not int or not 0 < i < 2**31 for i in ids):
            raise ValueError('Invalid message IDs')
        if not ids:
            return dict(count=count, id=None)
    async with asyncio.timeout(30):
        client = backend.client
        channel = utils.resolve_id(peer)[1] is types.PeerChannel
        if action == 'seen':
            if channel:
                entity = await client.get_input_entity(peer)
                if validate is not None:
                    validate()
                if await client(functions.channels.ReadMessageContentsRequest(entity, ids)) is False:
                    raise ValueError('Telegram did not acknowledge the reactions.')
            else:
                await client(functions.messages.ReadMessageContentsRequest(ids))
            return dict(count=max(0, count - len(ids)), id=None)
        entity = await client.get_input_entity(peer)
        if validate is not None:
            validate()
        if action == 'all':
            request = functions.messages.ReadReactionsRequest(entity, top_msg_id=topic_id)
            # The server may apply a long history in several batches.
            for _ in range(64):
                result = await client(request)
                if validate is not None:
                    validate()
                if not getattr(result, 'offset', 0):
                    return dict(count=0, id=None)
            raise RuntimeError('Incomplete reaction history')
        # The API lists newest first. Seek to its last row without downloading
        # the intervening history. Correct a stale dialog count once.
        for attempt in range(2):
            offset = max(0, count - 1)
            result = await client(functions.messages.GetUnreadReactionsRequest(
                entity, offset_id=0, add_offset=offset, limit=1, max_id=0, min_id=0, top_msg_id=topic_id))
            if validate is not None:
                validate()
            rows = [m.id for m in result.messages if getattr(m, 'id', 0) > 0 and not isinstance(m, types.MessageEmpty)]
            actual = getattr(result, 'count', None)
            if actual is None:
                actual = len(rows) + (offset if rows else 0)
            count = max(0, int(actual))
            if count == 0:
                return dict(count=0, id=None)
            if (offset == count - 1 or attempt) and rows:
                return dict(count=count, id=min(rows))
        raise RuntimeError('Reaction unavailable')
