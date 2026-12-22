"""Bind a live story to its creator and keep credentials out of the state stream."""
import asyncio
from telethon import functions as f, types as t
from tg_ascii import story_publishing as posting, story_broadcast as streaming
from tg_ascii.preferences import read_json, write_json
from .story_creator import require


def _marker(core, account):
    # Slot identifiers are private local names, never supplied by a media URL.
    if isinstance(account, str) and account.isascii() and account.isalnum() and len(account) <= 64:
        return core.root / 'mobile' / ('external-story-' + account + '.json')


def forget_external(core, account):
    core.__dict__.get('_external_stories', {}).pop(account, None)
    path = _marker(core, account)
    if path:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


def _remember(core, account, session):
    hint = dict(user=session.user_id, peer=session.destination, stream=session.call.id)
    core.__dict__.setdefault('_external_stories', {})[account] = hint
    path = _marker(core, account)
    if path:
        try:
            write_json(path, hint)
        except OSError:
            pass  # The live session must remain controllable even if storage is full.


def _saved(core, account):
    hint = core.__dict__.get('_external_stories', {}).get(account)
    if not hint:
        path = _marker(core, account)
        if not path or not path.is_file():
            return None
        hint = read_json(path, {})
    user, peer, stream = (hint.get(k) for k in ('user', 'peer', 'stream'))
    if (type(user) is int and 0 < user < 2**52 and type(peer) is int and -2**52 < peer <= 0
            and type(stream) is int and -(2**63) <= stream < 2**63 and stream):
        return user, peer, stream
    forget_external(core, account)
    return None


async def live_action(core, account, action, options, token):
    backend = core.story_backend(account)
    if options is None:
        options = {}
    if not isinstance(options, dict) or not account:
        raise ValueError(posting.BAD)
    epoch = getattr(core, '_story_lock_epoch', 0)

    def check():
        require(core, account, backend)
        if epoch != getattr(core, '_story_lock_epoch', 0):
            raise PermissionError(streaming.UNAVAILABLE)

    async with core.__dict__.setdefault('_story_live_lock', asyncio.Lock()):
        check()
        session = getattr(core, '_story_live', None)
        if action in ('rtmp','reset_rtmp'):
            dest = await posting.target(backend.client, options.get('peer', 0))
            check()
            result = await backend.client(f.phone.GetGroupCallStreamRtmpUrlRequest(dest, action == 'reset_rtmp',
                                                                                   live_story=True))
            check()
            return dict(url=result.url, key=result.key)
        if action == 'watch':
            from .story_actions import story_item
            peer = posting.integer(options.get('peer'), -2**52, 2**52)
            ident = posting.integer(options.get('id'), 1)
            if not peer or not core.feature('calls'):
                raise ValueError(streaming.UNAVAILABLE)
            if core.call_manager and core.call_manager.snapshot.get('state') not in ('idle','ended'):
                raise ValueError('Another call is already active')
            # Never accept a group-call reference or access hash from the UI.
            # A story can have ended or have been replaced by a recording.
            item = await story_item(backend.client, peer, ident)
            check()
            if not isinstance(item.media, t.MessageMediaVideoStream) or not isinstance(item.media.call, t.InputGroupCall):
                raise ValueError('Stream ended.')
            manager = await core.enable_group_call_manager()
            check()
            if not manager or manager.snapshot.get('state') not in ('idle', 'ended', None):
                raise ValueError(streaming.UNAVAILABLE)
            group = await manager.start(peer, video=False, live_call=item.media.call, view_only=True)
            try:
                check()
            except Exception:
                await manager.hangup(token=group['token'])
                raise
            return dict(group=core.group_call_json(group))
        if action == 'start':
            if session and not session.ended:
                raise ValueError('A live story is already active.')
            manager = None
            if not posting.boolean(options, 'rtmp'):
                if not core.feature('calls'):
                    raise ValueError(streaming.UNAVAILABLE)
                if core.call_manager and core.call_manager.snapshot.get('state') not in ('idle','ended'):
                    raise ValueError('Another call is already active')
                manager = await core.enable_group_call_manager()
                check()
            # Bind external controls to the signed-in user, not the name of the account slot.
            me = await backend.client.get_peer_id('me') if manager is None else None
            check()
            session = await streaming.launch(backend, options, manager, check)
            session.user_id = me
            session.destination = options.get('peer', 0)
            core._story_live = session
            if session.rtmp:
                _remember(core, account, session)
            group = core.group_call_json(manager.snapshot) if manager else None
            return dict(token=session.token, rtmp=session.rtmp, group=group)
        if not session or session.client is not backend.client or token != session.token:
            raise ValueError(streaming.UNAVAILABLE)
        result = await session.action(action, options)
        if action == 'stop':
            if session.rtmp:
                forget_external(core, account)
            core._story_live = None
        check()
        return result


async def leave_broadcast(core):
    session = getattr(core, '_story_live', None)
    if not session:
        return
    try:
        # Keep no credentials, client or access hash while another account is active.
        if not session.rtmp:
            await session.stop()
    finally:
        session.detach()
        if core._story_live is session:
            core._story_live = None


async def external_controls(core, account, backend):
    # No extra network requests for viewers or accounts that never broadcast.
    async with core.__dict__.setdefault('_story_live_lock', asyncio.Lock()):
        require(core, account, backend)
        active = getattr(core, '_story_live', None)
        if active and not active.ended:
            if active.client is backend.client and active.rtmp:
                return active.token
            return None
        pending = _saved(core, account)
        if not pending:
            return None
        owner, peer, ident = pending
        client = backend.client
        me = await client.get_peer_id('me')
        require(core, account, backend)
        if me != owner:
            return None
        destination = await posting.target(client, peer)
        require(core, account, backend)
        feed = await client(f.stories.GetPeerStoriesRequest(destination))
        require(core, account, backend)
        media = (getattr(item, 'media', None) for item in feed.stories.stories)
        handle = next((row.call for row in media if isinstance(row, t.MessageMediaVideoStream)
                       and isinstance(row.call, t.InputGroupCall) and row.call.id == ident), None)
        if not handle:
            forget_external(core, account)
            return None
        result = await client(f.phone.GetGroupCallRequest(handle, 0))
        require(core, account, backend)
        call = result.call
        if not isinstance(call, t.GroupCall) or call.id != ident or not call.creator:
            forget_external(core, account)
            return None
        active = streaming.Broadcast(client, handle, bool(call.messages_enabled),
                                     call.send_paid_messages_stars or 0, True, peer or me)
        active.user_id, active.destination = me, peer
        active.viewers = max(0, call.participants_count)
        active.attach()
        core._story_live = active
        return active.token


def on_lock(core):
    # Invalidate starts in flight even if the user unlocks before the RPC returns.
    core._story_lock_epoch = getattr(core, '_story_lock_epoch', 0) + 1
    stream = getattr(core, '_story_live', None)
    manager = getattr(core, 'group_call_manager', None)
    watching = getattr(manager, 'live_peer', None) is not None and manager.view_only
    token = manager.snapshot.get('token') if watching else None

    async def stop():
        if token and manager.snapshot.get('token') == token:
            try:
                await manager.hangup(token=token)
            except Exception:
                pass  # The connection may have closed while the app was locking.
        if stream and not stream.rtmp and not stream.ended:
            try:
                await stream.stop()
            except Exception:
                # The local media engine hangs up before Telegram discards the call.
                stream.detach()
            if core._story_live is stream:
                core._story_live = None

    if token or (stream and not stream.rtmp):
        core.loop.create_task(stop())
