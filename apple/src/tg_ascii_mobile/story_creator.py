"""One destination and one authorisation for each story upload."""
import asyncio
import time

from telethon import functions as f, types as t, utils
from tg_ascii import story_publishing as publishing


def require(core, account, original):
    if core.story_backend(account) is not original:
        raise PermissionError('Account changed')


async def targets(core, backend, account):
    cache = getattr(core, '_story_targets', None)
    if cache and cache[0] == account and cache[1] is backend and cache[2] > time.monotonic():
        return cache[3]
    rows = [dict(peer=0, name=core.text('Personal account'), photo=None, count=0)]
    result = await backend.client(f.stories.GetChatsToSendRequest())
    require(core, account, backend)
    for chat in result.chats:
        if not isinstance(chat, t.Channel):
            continue
        rows.append(dict(peer=utils.get_peer_id(chat), name=core.text(chat.title), count=chat.participants_count or 0,
                         photo=str(chat.photo.photo_id) if getattr(chat.photo, 'photo_id', None) else None))
    core._story_targets = account, backend, time.monotonic() + 60, rows
    return rows


async def story_options(core, account, peer):
    backend = core.story_backend(account)
    destination = await publishing.target(backend.client, peer)
    policy = await publishing.limits(backend, peer != 0)
    require(core, account, backend)
    options = dict(**policy, targets=[], remaining=-1, error='', albums=[],
                   rtmp=True, live=bool(getattr(core, 'native_group_call_manager', None)) and core.feature('calls'))
    try:
        options['targets'] = await targets(core, backend, account)
    except (OSError, asyncio.TimeoutError):
        raise
    except Exception:
        require(core, account, backend)
        if peer:
            raise
        options['targets'] = [dict(peer=0, name=core.text('Personal account'), photo=None, count=0)]
    if not any(row['peer'] == peer for row in options['targets']):
        raise PermissionError(publishing.BAD)
    try:
        if not policy['allowed']:
            raise ValueError('Story posting requires Telegram Premium.')
        options['remaining'] = await publishing.slots(backend.client, destination)
    except Exception as exc:
        require(core, account, backend)
        if isinstance(exc, (OSError, asyncio.TimeoutError)):
            raise
        options.update(allowed=False, remaining=0, error=core.text(str(exc) if isinstance(exc, ValueError)
                       else publishing.posting_error(exc) or 'Story unavailable.'))
    require(core, account, backend)
    if options['allowed']:
        try:
            albums = await asyncio.wait_for(backend.client(f.stories.GetAlbumsRequest(destination, 0)), 10)
            options['albums'] = [{'id':a.id, 'title':core.text(a.title)} for a in albums.albums]
        except Exception:
            pass  # Older layers may allow posting without exposing albums.
    require(core, account, backend)
    from .story_live import external_controls
    if token := await external_controls(core, account, backend):
        options['active_rtmp'] = token
        options['active_rtmp_peer'] = core._story_live.destination
    return options


async def publish(core, backend, account, path, caption, audience, options):
    check = lambda: require(core, account, backend)
    if options is None:
        await publishing.slots(backend.client, t.InputPeerSelf())
        check()
        await backend.publish_story(path, caption, audience)
    else:
        if not isinstance(options, dict):
            raise ValueError(publishing.BAD)
        peer = options.get('peer', 0)
        destination = await publishing.target(backend.client, peer)
        policy = await publishing.limits(backend, peer != 0)
        check()
        await publishing.send(backend, path, destination, policy, caption, audience, options, check, core.restriction)
    check()
