"""4.3, point 10: who reacted to a message, as Telegram shows it on a long press of a reaction.

One page of people for one reaction (or for all), each with the reaction, its date and the person's
name, from messages.getMessageReactionsList. The apps draw the photos through /avatar and the date
in the user's language."""
import asyncio

from telethon import functions, utils

from tg_ascii.messaging_features import reaction_id, reaction_value

PAGE = 50
LIMIT = 100
TIMEOUT = 20


def wanted(value):
    """The reaction to list (a custom emoji travels as its document id in digits), or None for all."""
    if value in (None, ''):
        return None
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        value = int(value)
    return reaction_value(value)


def person(peer, people):
    ident = utils.get_peer_id(peer)
    entity = people.get(ident)
    name = utils.get_display_name(entity) if entity is not None else ''
    return ident, name or str(ident)


def entries(answer):
    people = {utils.get_peer_id(entity): entity for entity in (*answer.users, *answer.chats)}
    rows = []
    for item in answer.reactions:
        ident, name = person(item.peer_id, people)
        value = reaction_id(item.reaction)
        if value is None:
            continue
        rows.append({'peer': ident, 'name': name, 'value': str(value), 'date': item.date.timestamp(),
                     'mine': bool(getattr(item, 'my', False)), 'big': bool(getattr(item, 'big', False))})
    return rows


async def reaction_list(client, peer, ident, value=None, offset='', limit=PAGE):
    """A page of who reacted (with [value], or with anything), newest first, and where the next starts."""
    entity = await client.get_input_entity(int(peer))
    answer = await asyncio.wait_for(client(functions.messages.GetMessageReactionsListRequest(
        entity, int(ident), limit=max(1, min(LIMIT, int(limit))), reaction=wanted(value),
        offset=str(offset or '') or None)), TIMEOUT)
    return {'people': entries(answer), 'total': int(getattr(answer, 'count', 0) or 0),
            'next': getattr(answer, 'next_offset', None) or None}

