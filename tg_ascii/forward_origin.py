"""5.1.1 (2): «Reenviado de X» opens where a forwarded message came from, as in Telegram.

A forwarded message shows a «Forwarded from <name>» line over its text (``Message.forward_from``, read from what
Telegram sent with the message: no request is made for it). A click on that line asks ``resolve`` where to go: the chat
to open and the message to bring into view there, or the notice Telegram shows when the origin cannot be opened:

* a channel post (``fwd_from.from_id`` a channel with ``channel_post``): that channel, at that post;
* a copy kept in Saved Messages (``saved_from_peer`` and ``saved_from_msg_id``): the chat it was saved from, at that
  message. Outside Saved Messages only a channel's ids mean the same for everybody, so only those are followed;
* a person, a group or a channel without a post: that chat;
* a sender who hides their account in forwards (only ``from_name``): «The account was hidden by the user.»;
* a private channel or group this account cannot read: «This channel is private.» / «This group is private.».

The message is read again from Telegram (one request), so a copy read from the offline cache works as well. A deleted
original still opens its chat, where the message is no longer to be found. Every request has its own time limit; a
read that times out or loses the connection answers «not available», or opens the channel without the jump."""
import asyncio

from telethon import errors, types, utils

from .i18n import tr


HIDDEN = 'The account was hidden by the user.'
PRIVATE_CHANNEL = 'This channel is private.'
PRIVATE_GROUP = 'This group is private.'
UNAVAILABLE = 'The original message is not available.'
# Errors that mean «this account cannot read that chat», not a failure worth reporting as such.
PRIVATE_ERRORS = (errors.ChannelPrivateError, errors.ChannelInvalidError, errors.ChatForbiddenError,
                  errors.ChannelPublicGroupNaError, errors.PeerIdInvalidError, errors.ChatIdInvalidError)
# A read that times out or loses the connection: the header still answers, with a notice or without the jump.
NETWORK_ERRORS = (asyncio.TimeoutError, ConnectionError)
# Per request; at most five requests, so the whole answer stays under the UI's own limit (app.call, 90 s).
TIMEOUT = 15


def _name(entity):
    try:
        return utils.get_display_name(entity) if entity is not None else ''
    except (AttributeError, TypeError):
        return ''


def forward_name(msg, names=None):
    """The name of «Forwarded from»: the original channel or person (Telethon's entities of the message, or a name this
    account already knows), else the name Telegram gives for a sender who hides their account, else «Unknown account».
    '' if the message is not forwarded."""
    header = getattr(msg, 'fwd_from', None)
    if header is None:
        return ''
    forward = getattr(msg, 'forward', None)
    try:
        name = _name(getattr(forward, 'chat', None)) or _name(getattr(forward, 'sender', None))
    except Exception:  # Telethon's Forward looks entities up lazily; a missing one is only a missing name.
        name = ''
    if not name and getattr(header, 'from_id', None) is not None:
        try:
            name = (names or {}).get(utils.get_peer_id(header.from_id), '')
        except (TypeError, ValueError, AttributeError):
            name = ''
    name = ' '.join(str(name or getattr(header, 'from_name', None) or '').split())
    return name or tr('Unknown account')  # the line still shows, and still leads to the original when it can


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


def _notice(text, reason):
    return {'notice': text, 'reason': reason}


async def _read(request):
    return await asyncio.wait_for(request, TIMEOUT)


async def resolve(backend, chats, peer, ident):
    """Where the «Forwarded from» line of message ``ident`` in chat ``peer`` leads: ``{'chat': Chat, 'message': id or
    None}`` to open, or ``{'notice': key, 'reason': 'hidden' | 'private' | 'unavailable'}`` (``key`` untranslated) to
    show instead. ``chats`` are the account's chats: one already in the list opens as it is there."""
    from .peer_tools import is_secret_peer
    if backend is None or is_secret_peer(peer):
        return _notice(UNAVAILABLE, 'unavailable')
    try:
        raw = await _read(backend.checked_message(peer, ident))
    except (ValueError, errors.RPCError, *NETWORK_ERRORS):
        return _notice(UNAVAILABLE, 'unavailable')
    header = getattr(raw, 'fwd_from', None)
    self_id = getattr(getattr(backend, 'client', None), '_self_id', None)
    where, message = origin(header, peer, self_id)
    if where is None:
        hidden = header is not None and bool(getattr(header, 'from_name', None))
        return _notice(HIDDEN, 'hidden') if hidden else _notice(UNAVAILABLE, 'unavailable')
    target = utils.get_peer_id(where)
    chat = await target_chat(backend, chats, where, raw)
    if chat is None:
        if isinstance(where, types.PeerUser):
            hidden = bool(getattr(header, 'from_name', None))
            return _notice(HIDDEN, 'hidden') if hidden else _notice(UNAVAILABLE, 'unavailable')
        return _notice(private_notice(where), 'private')
    entity = getattr(chat, 'entity', None)
    if isinstance(entity, (types.ChannelForbidden, types.ChatForbidden)):
        return _notice(private_notice(where, entity), 'private')
    if message is not None and isinstance(where, types.PeerChannel):
        # A channel this account cannot read answers CHANNEL_PRIVATE here; a deleted post, «not available».
        try:
            await _read(backend.checked_message(target, message))
        except PRIVATE_ERRORS:
            return _notice(private_notice(where, entity), 'private')
        except (ValueError, errors.RPCError, *NETWORK_ERRORS):
            message = None
    return {'chat': chat, 'message': message}


async def target_chat(backend, chats, where, raw):
    """The chat to open: the list's own when this account has it, else resolved from Telegram (by its id, which the
    session knows from the message, or by the public username the forward header's entity carries)."""
    target = utils.get_peer_id(where)
    known = next((chat for chat in chats or () if chat.id == target), None)
    if known is not None:
        return known
    try:
        return await _read(backend.resolve_chat(where))
    except (ValueError, TypeError, errors.RPCError, *NETWORK_ERRORS):
        pass
    forward = getattr(raw, 'forward', None)
    for name in ('chat', 'sender'):
        try:
            entity = getattr(forward, name, None)
        except Exception:
            entity = None
        username = getattr(entity, 'username', None) or next(
            (item.username for item in getattr(entity, 'usernames', None) or () if getattr(item, 'active', False)), None)
        if entity is None or not username:
            continue
        try:
            if utils.get_peer_id(entity) != target:
                continue
            chat = await _read(backend.resolve_chat('@' + username))
        except (ValueError, TypeError, errors.RPCError, *NETWORK_ERRORS):
            chat = None
        if chat is not None and chat.id == target:
            return chat
    return None


def show_notice(app, message, text):
    from .app_dialogs import messagebox
    title = tr('Forwarded from {name}').format(name=getattr(message, 'forward_from', '') or '')
    messagebox.showinfo(title, tr(text), parent=app.root)


def open_origin(app, message):
    """The «Forwarded from» line of ``message`` was clicked: open the original chat at the message, or say why not.
    Every answer is dropped if the account, the open chat or the app changed meanwhile."""
    if not getattr(message, 'forward_from', '') or getattr(app, 'demo', False) or getattr(app, 'busy', False):
        return False
    if getattr(app, 'selection_kind', None) == 'messages':
        return False
    service = getattr(app, 'service', None)
    backend, account, peer = getattr(service, 'backend', None), app.ui_account, app.active

    def valid():
        return (account == app.ui_account and backend is getattr(app.service, 'backend', None) and peer == app.active
                and not getattr(app, 'closing', False) and not getattr(app, 'closed', False))

    def loaded(result):
        if not valid():
            return
        if 'notice' in result:
            show_notice(app, message, result['notice'])
            return
        navigate(app, result['chat'], result['message'])

    def failed(error):
        if not valid():
            return
        from .pending_actions import transport_failure
        if transport_failure(error):
            show_notice(app, message, UNAVAILABLE)
        else:
            app.show_error(error)

    app.call(resolve(backend, known_chats(app), peer, message.id), loaded, tr('Loading...'), failure=failed)
    return True


def known_chats(app):
    """The chats of the clicked message's account: the window's own list, or for a separate chat window
    (interface_windows.LinkedChatWindow) its main window's while that shows the same account."""
    chats = getattr(app, 'chats', None)
    if chats is None and not hasattr(app, 'open_resolved'):
        owner = getattr(app, 'app', None)
        if owner is not None and getattr(owner, 'ui_account', None) == app.ui_account:
            chats = getattr(owner, 'chats', None)
    return list(chats or ())


def navigate(app, chat, ident):
    """Open ``chat`` (at message ``ident`` when not None) from the window whose message was clicked."""
    if not hasattr(app, 'open_resolved'):
        # A separate chat window shows one chat: its own message opens here, anything else in the main window.
        if chat.id == app.active and ident is not None:
            app.jump_message(ident)
            return
        from types import SimpleNamespace
        from .interface_windows import navigate_from_chat_window
        source = SimpleNamespace(_linked_owner=app.app, _pinned_account=app.ui_account,
                                 closed=getattr(app, 'closed', False), closing=getattr(app, 'closing', False))
        if ident is not None:
            navigate_from_chat_window(source, peer=chat.id, message=ident)
        else:
            navigate_from_chat_window(source, chat=chat)
        return
    if not getattr(app, '_chat_only', False) and not any(c.id == chat.id for c in app.chats):
        app.chats.append(chat)  # kind and membership as Telegram gave them (a channel not joined: «Join»)
    if ident is not None:
        app.jump_message(ident, chat.id)
    else:
        app.open_resolved(chat)
