"""Send plain text from a user-confirmed system action, on the owning account."""
import asyncio
import hashlib



def account_allows(core, name, key):
    """4.3 (punto 23): `name` (notifications, notify_preview) as it applies to `key`'s account; a core without
    per-account settings follows the app-wide switch."""
    own = getattr(core, 'notify_pref', None)
    return own(name, key) if own else core.prefs.values.get(name, True) is not False

def offer_banner_reply(core, key, owner, peer, message_id):
    import secrets
    import time
    actions = core.__dict__.setdefault('_notice_replies', {})
    now = time.monotonic()
    while actions:
        first = next(iter(actions))
        if now < actions[first][0] and len(actions) < 16:
            break
        del actions[first]
    token = secrets.token_urlsafe(18)
    actions[token] = (now + 300, key, owner, peer, message_id, core.account)
    return token


def revoke_deleted_banners(core, key, peer, message_ids):
    actions = getattr(core, '_notice_replies', None)
    if not actions:
        return
    from telethon import types, utils
    removed = set(message_ids)
    tokens = []
    for token, (_, account, _, target, message_id, _) in list(actions.items()):
        if account != key or message_id not in removed:
            continue
        if target != peer and (peer is not None or utils.resolve_id(target)[1] is types.PeerChannel):
            continue
        del actions[token]
        tokens.append(token)
    if tokens:
        core.emit('notice_revoked', tokens)


async def reply_to_banner(core, token, text):
    import time
    actions = getattr(core, '_notice_replies', {})
    entry = actions.get(token) if isinstance(token, str) else None
    if not entry:
        return 'unavailable'
    expires, key, owner, peer, message_id, active = entry
    def allowed():
        return (getattr(core, '_notice_replies', {}).get(token) == entry and time.monotonic() < expires
                and core.account == active and core.accounts and core.accounts.identities.get(key) == owner
                and core.prefs and account_allows(core, 'notify_preview', key))
    if core.locked or not allowed():
        return 'locked' if core.locked else 'unavailable'
    result = await core.reply_from_notification(owner, peer, message_id, text, token, still_authorized=allowed)
    if result in ('sent', 'unavailable'):
        actions.pop(token, None)
    return result


async def send_reply(core, user_id, peer, message_id, text, action_id, *, still_authorized=None):
    if (type(user_id) is not int or not 0 < user_id < 2**53
            or type(peer) is not int or not 0 < abs(peer) < 2**53
            or type(message_id) is not int or not 0 < message_id <= 2**31 - 1
            or not isinstance(action_id, str) or not 0 < len(action_id) <= 192
            or not isinstance(text, str) or not text.strip() or len(text) > 4096):
        return 'invalid'
    from telethon import errors, functions, types, utils

    # Telegram deduplicates sends by random_id even when a previous reply was
    # accepted but its acknowledgement or the whole app process was lost.
    action = f'TeleGraph/reply/v1/{user_id}/{peer}/{message_id}/{action_id}'.encode()
    random_id = int.from_bytes(hashlib.sha256(action).digest()[:8], 'big', signed=True) or 1
    try:
        async with asyncio.timeout(18):
            if core.stage == 'loading':
                await core._push_ready.wait()
            if core.locked:
                return 'locked'
            if not core.accounts or not core.prefs or not core.prefs.values.get('notifications', True):
                return 'unavailable'
            users = core.accounts
            keys = [key for key, uid in users.identities.items() if uid == user_id]
            if len(keys) != 1 or keys[0] in core._push_logging_out:
                return 'unavailable'
            owner = keys[0]
            service = getattr(users, 'services', {}).get(owner)
            if core.stage == 'error':
                session_path = getattr(service, 'session_path', None)
                return 'offline' if session_path and session_path.with_suffix('.session').is_file() else 'unavailable'
            if core.stage not in ('ready', 'choose_account'):
                return 'unavailable'
            if still_authorized and not still_authorized():
                return 'unavailable'
            if core.stage == 'choose_account':
                await core.connect_saved_push_account(owner)
            client = core.push_clients().get(owner)
            if core.accounts is not users:
                return 'unavailable'
            if client is None:
                service = getattr(users, 'services', {}).get(owner)
                from tg_ascii.i18n import tr
                retry = (getattr(service, 'offline_start', False)
                         or getattr(users, 'failures', {}).get(owner) == tr('Sin conexion'))
                return 'offline' if retry else 'unavailable'

            def allowed():
                return (core.accounts is users and users.identities.get(owner) == user_id
                        and core.push_clients().get(owner) is client
                        and core.prefs and account_allows(core, 'notifications', owner)
                        and (still_authorized is None or still_authorized()))

            if core.locked or not allowed():
                return 'locked' if core.locked else 'unavailable'
            # Resolve the original under this session. Non-channel message IDs
            # alone do not identify their conversation in get_messages(ids=…).
            me = await client.get_me()
            if getattr(me, 'id', None) != user_id:
                return 'unavailable'
            entity = await client.get_entity(peer)
            if (utils.get_peer_id(entity) != peer or getattr(entity, 'broadcast', False)
                    or getattr(entity, 'deleted', False) or getattr(entity, 'left', False)):
                return 'unavailable'
            original = await client.get_messages(entity, ids=message_id)
            if (not isinstance(original, types.Message) or original.id != message_id
                    or original.peer_id is None or utils.get_peer_id(original.peer_id) != peer or original.out):
                return 'unavailable'
            target = await client.get_input_entity(entity)
            if core.locked or not allowed():
                return 'locked' if core.locked else 'unavailable'
            await client(functions.messages.SendMessageRequest(
                target, text, reply_to=types.InputReplyToMessage(message_id), random_id=random_id))
            return 'sent'
    except errors.RandomIdDuplicateError:
        return 'sent'
    except (TimeoutError, OSError, errors.ServerError, errors.FloodWaitError):
        return 'offline'
    except (errors.RPCError, ValueError, TypeError):
        return 'unavailable'
