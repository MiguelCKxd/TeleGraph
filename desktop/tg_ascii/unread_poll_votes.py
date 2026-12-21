"""Navigate pending polls independently of history and reaction read receipts."""
import asyncio

from telethon import functions as f, types as t, utils
from .peer_tools import is_secret_peer


async def action(backend, peer, action='next', ids=(), topic_id=None, count=0, *, include_message=False, validate=None):
    if (action not in ('next', 'all') or ids or type(peer) is not int or not peer or is_secret_peer(peer)
            or topic_id is not None and (type(topic_id) is not int or not 0 < topic_id < 2**31)):
        raise ValueError('Invalid poll action.')
    owner = (peer, topic_id)
    offsets = backend.__dict__.setdefault('_poll_offsets', {})
    async with asyncio.timeout(30):
        entity = await backend.client.get_input_entity(peer)
        if validate is not None:
            validate()
        if action == 'all':
            request = f.messages.ReadPollVotesRequest(entity, top_msg_id=topic_id)
            for _ in range(64):
                result = await backend.client(request)
                if validate is not None:
                    validate()
                if not getattr(result, 'offset', 0):
                    offsets.pop(owner, None)
                    return dict(id=None, count=0)
            raise RuntimeError('Incomplete poll history.')
        # Votes and distinct polls have separate counts. Move using the last
        # message ID and wrap only after reaching the end of the pending list.
        offset = offsets.get(owner, 0)
        for anchor in ([offset, 0] if offset else [0]):
            page = await backend.client(f.messages.GetUnreadPollVotesRequest(
                entity, offset_id=anchor, add_offset=0, limit=2, max_id=0, min_id=0, top_msg_id=topic_id))
            if validate is not None:
                validate()
            items = [m for m in page.messages if isinstance(m, t.Message) and m.id > 0
                     and m.peer_id and utils.get_peer_id(m.peer_id) == peer]
            if items:
                message = items[0]
                payload = {}
                if include_message:
                    # Reuse the authorized result, without replacing the open
                    # history or marking it read in another device or window.
                    entities = {utils.get_peer_id(row): row for key in ('users', 'chats')
                                for row in (getattr(page, key, None) or ())}
                    if peer in entities:
                        message._chat = entities[peer]
                    if message.from_id and utils.get_peer_id(message.from_id) in entities:
                        message._sender = entities[utils.get_peer_id(message.from_id)]
                    if topic_id is not None and backend.forum_message_topic(message) != topic_id:
                        raise ValueError('Topic changed')
                    payload['message'] = backend.message(message)
                if len(offsets) >= 128:
                    offsets.pop(next(iter(offsets)))
                offsets[owner] = message.id
                return dict(id=message.id, last=len(items) == 1,
                            count=max(len(items), count, getattr(page, 'count', 0) or 0), **payload)
        offsets.pop(owner, None)
        return dict(id=None, count=0)
