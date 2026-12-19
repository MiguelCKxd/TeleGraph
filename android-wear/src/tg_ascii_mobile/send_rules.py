"""5.1: whether the account may write in a chat, as Telegram decides it, so the chat screen shows what the
official apps show in place of a composer that would only fail: Mute/Unmute in a channel one only reads,
«Sending messages is not allowed» in a restricted group, and the slow mode countdown.

Presentation only: Telegram still checks every message. Everything comes from the chat's entity, already in
memory; only a group's slow mode needs its full record (``needs_full``), read once per opening."""
from datetime import UTC, datetime

from telethon import types as t


# Keys of the app's translations (translations_mobile_51_send.py); the apps show them through store.t.
CHANNEL = 'Only admins can post in this channel.'
GROUP = 'Sending messages is not allowed in this group.'
RESTRICTED = 'The admins of this group restricted you from writing here.'
UNAVAILABLE = 'You cannot send messages to this chat.'
KEYS = (CHANNEL, GROUP, RESTRICTED, UNAVAILABLE)


def _true(value, name):
    return getattr(value, name, None) is True


def _admin(entity):
    return _true(entity, 'creator') or getattr(entity, 'admin_rights', None) is not None


def _banned(entity, now):
    rights = getattr(entity, 'banned_rights', None)
    until = getattr(rights, 'until_date', None)
    if isinstance(until, datetime) and until.timestamp() < now and until.year > 1970:
        return False  # an expired restriction
    return _true(rights, 'send_messages')


def needs_full(entity):
    """Only a group in slow mode, for someone it applies to, has seconds to read (ChannelFull)."""
    return (isinstance(entity, t.Channel) and not _true(entity, 'broadcast') and _true(entity, 'slowmode_enabled')
            and not _admin(entity))


def rules(entity, full=None, now=None):
    """{'can_send': bool, 'send_restriction': translation key or '', 'slow_mode': seconds,
    'slow_mode_until': epoch seconds of the next allowed message or 0}. Unknown chats can write: the
    composer is never taken away for lack of a fact."""
    now = datetime.now(UTC).timestamp() if now is None else now
    result = {'can_send': True, 'send_restriction': '', 'slow_mode': 0, 'slow_mode_until': 0}

    def refuse(key=''):
        result.update(can_send=False, send_restriction=key)
        return result
    if isinstance(entity, (t.ChatForbidden, t.ChannelForbidden, t.UserEmpty)):
        return refuse(UNAVAILABLE)
    if isinstance(entity, t.User):
        return refuse(UNAVAILABLE) if _true(entity, 'deleted') else result
    if isinstance(entity, t.Chat):
        if _true(entity, 'deactivated') or getattr(entity, 'migrated_to', None) is not None or _true(entity, 'kicked'):
            return refuse(UNAVAILABLE)
        if _true(entity, 'left'):
            return refuse()
    elif isinstance(entity, t.Channel):
        if _true(entity, 'left'):
            return refuse()  # «Join» takes the composer's place (the header's can_join)
        if _true(entity, 'broadcast'):
            return result if _true(entity, 'creator') or _true(getattr(entity, 'admin_rights', None), 'post_messages') \
                else refuse(CHANNEL)
        if _true(entity, 'gigagroup') and not _admin(entity):
            return refuse(GROUP)
    else:
        return result
    if _admin(entity):
        return result  # admins are above the group's restrictions and its slow mode
    if _banned(entity, now):
        return refuse(RESTRICTED)
    if _true(getattr(entity, 'default_banned_rights', None), 'send_messages'):
        return refuse(GROUP)
    seconds = getattr(full, 'slowmode_seconds', None)
    if type(seconds) is int and seconds > 0 and needs_full(entity):
        result['slow_mode'] = seconds
        until = getattr(full, 'slowmode_next_send_date', None)
        if isinstance(until, datetime) and until.timestamp() > now:
            result['slow_mode_until'] = int(until.timestamp())
    return result
