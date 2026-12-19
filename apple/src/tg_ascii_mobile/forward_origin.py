"""5.1.1: «Reenviado de X» opens where the message came from, as in Telegram.

A tap on a forwarded message's header asks ``api_forward_origin`` where to go. The answer is the chat to open (the
same JSON as ``api_resolve``, so a public channel this account has not joined opens as a preview with its «Join»
bar) and the message to bring into view there, or the notice Telegram shows when the origin cannot be opened:

* a channel post (``fwd_from.from_id`` a channel with ``channel_post``): that channel, at that post;
* a copy kept in Saved Messages (``saved_from_peer`` and ``saved_from_msg_id``): the chat it was saved from, at that
  message. Outside Saved Messages only a channel's ids mean the same for everybody, so only those are followed;
* a person, a group or a channel without a post: that chat;
* a sender who hides their account in forwards (only ``from_name``): «The account was hidden by the user.»;
* a private channel or group this account cannot read: «This channel is private.» / «This group is private.».

The message is read again from Telegram (one request), so the header of a copy read from the offline cache works as
well. A deleted original still opens its chat, where the message is no longer to be found."""
import asyncio

from telethon import errors, types, utils


HIDDEN = 'The account was hidden by the user.'
PRIVATE_CHANNEL = 'This channel is private.'
PRIVATE_GROUP = 'This group is private.'
UNAVAILABLE = 'No disponible'
# Errors that mean «this account cannot read that chat», not a failure worth reporting as such.
PRIVATE_ERRORS = (errors.ChannelPrivateError, errors.ChannelInvalidError, errors.ChatForbiddenError,
                  errors.ChannelPublicGroupNaError, errors.PeerIdInvalidError, errors.ChatIdInvalidError)
TIMEOUT = 30
# A read that times out or loses the connection: the header still answers, with a notice or without the jump.
NETWORK_ERRORS = (asyncio.TimeoutError, ConnectionError)


def origin(header, peer, self_id):
    """(where, message) from a ``MessageFwdHeader``: ``where`` a Telegram peer (or None) and ``message`` the id to
    show there (or None). ``peer`` is the chat the forwarded copy is in; ``self_id`` this account's id."""
    if header is None:
        return None, None
    sender, post = getattr(header, 'from_id', None), getattr(header, 'channel_post', None)
    if isinstance(sender, types.PeerChannel) and isinstance(post, int) and post > 0:
        return sender, post
    saved, saved_id = getattr(header, 'saved_from_peer', None), getattr(header, 'saved_from_msg_id', None)
    if (saved is not None and isinstance(saved_id, int) and saved_id > 0
            and (peer == self_id or isinstance(saved, types.PeerChannel))):
        return saved, saved_id
    if sender is not None:
        return sender, None
    return None, None


def private_notice(where, entity=None):
    """A channel's or a group's notice: a megagroup is a group, a broadcast or an unknown channel a channel."""
    if isinstance(where, types.PeerChat) or getattr(entity, 'megagroup', False):
        return PRIVATE_GROUP
    return PRIVATE_CHANNEL


class ForwardOrigins:
    async def api_forward_origin(self, peer, id, account=None):
        """Where a forwarded message's «Reenviado de» header leads: ``{'chat': …, 'message': id or None}`` to open, or
        ``{'notice': text, 'reason': 'hidden' | 'private' | 'unavailable'}`` to show instead."""
        from tg_ascii.i18n import tr
        from tg_ascii.secret_chats import is_secret_peer

        self.check_active_account(account)
        peer, ident = int(peer), int(id)
        owner, backend = self.account, self.backend

        def notice(text, reason):
            return {'notice': self.text(tr(text)), 'reason': reason}

        async def read(request):
            result = await asyncio.wait_for(request, TIMEOUT)
            self.check_backend_context(owner, backend)
            return result

        if backend is None or is_secret_peer(peer):
            return notice(UNAVAILABLE, 'unavailable')
        try:
            raw = await read(backend.checked_message(peer, ident))
        except (ValueError, errors.RPCError, *NETWORK_ERRORS):
            self.check_backend_context(owner, backend)
            return notice(UNAVAILABLE, 'unavailable')
        header = getattr(raw, 'fwd_from', None)
        self_id = getattr(getattr(backend, 'client', None), '_self_id', None)
        where, message = origin(header, peer, self_id)
        if where is None:
            hidden = header is not None and bool(getattr(header, 'from_name', None))
            return notice(HIDDEN, 'hidden') if hidden else notice(UNAVAILABLE, 'unavailable')
        target = utils.get_peer_id(where)
        chat = await self.forward_target(backend, owner, where, raw)
        if chat is None:
            if isinstance(where, types.PeerUser):
                return notice(HIDDEN if getattr(header, 'from_name', None) else UNAVAILABLE,
                              'hidden' if getattr(header, 'from_name', None) else 'unavailable')
            return notice(private_notice(where), 'private')
        entity = getattr(chat, 'entity', None)
        if isinstance(entity, (types.ChannelForbidden, types.ChatForbidden)):
            return notice(private_notice(where, entity), 'private')
        if message is not None and isinstance(where, types.PeerChannel):
            # A channel this account cannot read answers CHANNEL_PRIVATE here; a deleted post, «not available».
            try:
                await read(backend.checked_message(target, message))
            except PRIVATE_ERRORS:
                self.check_backend_context(owner, backend)
                return notice(private_notice(where, entity), 'private')
            except (ValueError, errors.RPCError, *NETWORK_ERRORS):
                self.check_backend_context(owner, backend)
                message = None
        return {'chat': self.chat_json(chat), 'message': message}

    async def forward_target(self, backend, owner, where, raw):
        """The chat to open: the list's own when this account has it, else resolved from Telegram (by its id, which the
        session knows from the message, or by the public username the forward header's entity carries)."""
        target = utils.get_peer_id(where)
        known = next((chat for chat in self.chats if chat.id == target), None)
        if known is not None:
            return known
        try:
            return await asyncio.wait_for(backend.resolve_chat(where), TIMEOUT)
        except (ValueError, TypeError, errors.RPCError, *NETWORK_ERRORS):
            pass
        finally:
            self.check_backend_context(owner, backend)
        forward = getattr(raw, 'forward', None)
        for entity in (getattr(forward, 'chat', None), getattr(forward, 'sender', None)):
            username = getattr(entity, 'username', None) or next(
                (item.username for item in getattr(entity, 'usernames', None) or () if getattr(item, 'active', False)), None)
            if entity is None or not username:
                continue
            try:
                if utils.get_peer_id(entity) != target:
                    continue
                chat = await asyncio.wait_for(backend.resolve_chat('@' + username), TIMEOUT)
            except (ValueError, TypeError, errors.RPCError, *NETWORK_ERRORS):
                chat = None
            self.check_backend_context(owner, backend)
            if chat is not None and chat.id == target:
                return chat
        return None
