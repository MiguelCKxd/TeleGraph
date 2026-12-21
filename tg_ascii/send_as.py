"""Chat-scoped author selection and immutable outbox identities."""
import contextvars
from telethon import functions as f, types as t, utils

_delivery = contextvars.ContextVar('telegraph_delivery_author', default=None)


def selection(backend, peer):
    state = getattr(backend, '__dict__', {})
    cached = state.get('_send_authors', {}).get(peer)
    if cached:
        return cached
    full = state.get('_capability_full', {}).get(peer)
    server = getattr(full, 'default_send_as', None)
    if not isinstance(server, (t.PeerUser, t.PeerChannel, t.PeerChat)):
        return None, ''
    ident = utils.get_peer_id(server)
    entity = state.get('_capability_entities', {}).get(ident)
    name = utils.get_display_name(entity) if entity else state.get('names', {}).get(ident, '')
    return ident, name or str(ident)


def choose(backend, peer, sender, name, *, once=False):
    backend.__dict__.setdefault('_send_authors', {})[peer] = (sender, name)
    overrides = backend.__dict__.setdefault('_single_authors', set())
    (overrides.add if once else overrides.discard)(peer)


def consume(backend, peer, sender):
    once = getattr(backend, '_single_authors', set())
    if peer in once and selection(backend, peer)[0] == sender:
        once.discard(peer)
        backend._send_authors[peer] = backend.__dict__.get('_default_authors', {}).get(peer, (None, ''))


async def options(backend, peer):
    if type(peer) is not int or utils.resolve_id(peer)[1] != t.PeerChannel:
        raise ValueError('Choose a group or channel.')
    client = backend.client
    dest = await client.get_input_entity(peer)
    data = await client(f.channels.GetSendAsRequest(dest))
    people = {utils.get_peer_id(x): x for x in (*data.users, *data.chats)}
    authors = {}
    me = getattr(client, '_self_id', None)
    own = people.get(me)
    if getattr(own, 'min', False) or own is None:
        own = getattr(backend, 'account_profile', None)
    for entry in data.peers:
        ident = utils.get_peer_id(entry.peer)
        person = people.get(ident)
        if not person or getattr(person, 'deleted', False):
            continue
        if entry.premium_required and getattr(own, 'premium', None) is not True:
            continue
        authors[ident] = person
    return dest, authors


def attach(request):
    context = _delivery.get()
    if context is None:
        return
    peer, sender = context
    dest = getattr(request, 'to_peer', None) or request.peer
    if isinstance(dest, int):
        actual = dest
    else:
        actual = utils.get_peer_id(dest)
    if actual != peer:
        raise ValueError('Destination changed before delivery.')
    request.send_as = sender


async def deliver(backend, peer, sender, operation, random_ids=None, *, valid=None):
    async def execute():
        if random_ids is not None:
            from .outbox import with_random_ids
            return await with_random_ids(random_ids, operation)
        return await operation
    if sender is None:
        return await execute()
    try:
        # Video and album adapters delegate to the same connection.
        if not hasattr(backend, 'client') and hasattr(backend, 'backend'):
            backend = backend.backend
        _, authors = await options(backend, peer)
        if valid is not None and not valid():
            raise ValueError('This delivery is no longer active.')
        if sender not in authors:
            raise PermissionError('This sender is no longer available.')
        value = utils.get_input_peer(authors[sender])
    except BaseException:
        if hasattr(operation, 'close'):
            operation.close()
        raise
    from .outbox import install
    install()
    token = _delivery.set((peer, value))
    try:
        return await execute()
    finally:
        _delivery.reset(token)
