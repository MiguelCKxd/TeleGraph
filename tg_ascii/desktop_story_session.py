"""Story operations run on the account worker, without reading any Tk objects."""
import asyncio
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from telethon import errors, functions as f, types as t, utils
from . import story_broadcast as streaming, story_publishing as posting
from .app_lock import is_locked, lock_owner
from .accounts import external_story_path
from .preferences import read_json, write_json
from .desktop_discovery import account_current
from .desktop_story_media import prepare_part
from .i18n import tr


@dataclass
class Progress:
    done: int = 0
    pending: bool = False


def suspend_live(app, *, all_accounts=False):
    """Invalidate even short lock/unlock cycles and release only live-story media."""
    owner = lock_owner(app)
    services = getattr(owner.service, 'services', {})
    views = (owner, *getattr(owner, '_app_windows', ())) if all_accounts else (app,)
    for view in views:
        editor = getattr(view, '_story_editor', None)
        if editor and editor.capture:
            editor.capture.stop.set()
    targets = tuple(services.values()) if all_accounts else (services.get(app.ui_account),)
    for service in targets:
        backend = getattr(service, 'backend', None)
        if backend is None or not hasattr(backend, '__dict__'):
            continue
        backend._story_epoch = getattr(backend, '_story_epoch', 0) + 1
        publisher = getattr(backend, '_story_owner', None)
        manager = getattr(backend, 'group_call_manager', None)
        starting = getattr(backend, '_story_start', None)
        watching = getattr(manager, 'live_peer', None) is not None and getattr(manager, 'view_only', False)
        token = manager.snapshot.get('token') if watching else None
        if publisher or token or starting:
            owner.worker.submit(_release(publisher, manager, token, starting), lambda _: None, lambda _: None)


async def _release(publisher, manager, token, starting):
    # Cancel only the media setup of a live story. A StartLive RPC in flight
    # must return its handle so launch() can discard it on the stale epoch.
    if starting and getattr(manager, '_starting_task', None) is starting:
        starting.cancel()
    if publisher:
        await publisher.leave()
    if token and manager.snapshot.get('token') == token and manager.snapshot.get('state') not in ('idle', 'ended'):
        await manager.hangup(token=token)


class StorySession:
    def __init__(self, app):
        self.app, self.account, self.backend = app, app.ui_account, app.service.backend
        registry = getattr(app.service, 'services', {})
        self.marker = external_story_path(registry.get(self.account))
        self.epoch = getattr(self.backend, '_story_epoch', 0)
        self.closed = False
        self.live = None

    def valid(self):
        return (not self.closed and not is_locked(self.app) and self.epoch == getattr(self.backend, '_story_epoch', 0)
                and account_current(self.app, self.account, self.backend))

    def check(self):
        if not self.valid():
            raise PermissionError('Account changed')

    async def options(self, peer):
        return await asyncio.wait_for(self._options(peer), 40)

    async def _options(self, peer):
        self.check()
        client = self.backend.client
        targets = {0: tr('Personal account')}
        try:
            result = await client(f.stories.GetChatsToSendRequest())
            for chat in result.chats:
                if isinstance(chat, t.Channel):
                    targets[utils.get_peer_id(chat)] = chat.title
        except Exception:
            if peer:
                raise
        self.check()
        if peer not in targets:
            raise ValueError(posting.BAD)
        destination = await posting.target(client, peer)
        policy = await posting.limits(self.backend, bool(peer))
        self.check()
        policy.update(targets=targets, peer=peer, albums={}, remaining=-1, error='')
        try:
            if not policy['allowed']:
                raise ValueError('Story posting requires Telegram Premium.')
            policy['remaining'] = await posting.slots(client, destination)
        except Exception as exc:
            self.check()
            policy.update(allowed=False, remaining=0,
                          error=str(exc) if isinstance(exc, ValueError) else 'Story unavailable.')
        if policy['allowed']:
            try:
                result = await asyncio.wait_for(client(f.stories.GetAlbumsRequest(destination, 0)), 10)
                policy['albums'] = {a.id: a.title for a in result.albums}
            except Exception:
                pass  # Older layers can allow posting without albums.
        self.check()
        return policy

    async def contacts(self):
        self.check()
        users = await self.backend.contacts()
        self.check()
        return {u.id: utils.get_display_name(u) or str(u.id) for u in users
                if isinstance(u, t.User) and not (u.is_self or u.bot or u.deleted)}

    async def publish(self, media, parts, caption, audience, options, progress):
        """Generate one part at a time. Never replay a send with an unknown outcome."""
        self.check()
        if not parts or progress.pending or not 0 <= progress.done < len(parts):
            raise ValueError(posting.BAD)
        client = self.backend.client
        peer = options['peer']
        destination = await posting.target(client, peer)
        policy = await posting.limits(self.backend, bool(peer))
        self.check()
        if not policy['allowed']:
            raise ValueError('Story posting requires Telegram Premium.')
        remaining = await posting.slots(client, destination)
        self.check()
        if 0 <= remaining < len(parts) - progress.done:
            raise ValueError('There are not enough available stories for this video.')
        for part in parts[progress.done:]:
            self.check()
            with TemporaryDirectory(prefix='telegraph-story-') as tmp:
                path = await asyncio.to_thread(prepare_part, media, part, options, Path(tmp), self.check)
                self.check()
                settings = dict(options, cover=part.cover)
                progress.pending = True
                await posting.send(self.backend, path, destination, policy, caption, audience, settings, self.check)
                progress.pending = False
                progress.done += 1
        self.check()

    async def credentials(self, peer, revoke=False):
        self.check()
        client = self.backend.client
        destination = await posting.target(client, peer)
        self.check()
        result = await client(f.phone.GetGroupCallStreamRtmpUrlRequest(destination, revoke, live_story=True))
        self.check()
        return result.url, result.key

    async def start(self, options):
        self.check()
        backend = self.backend
        async with vars(backend).setdefault('_story_live_lock', asyncio.Lock()):
            self.check()
            session = getattr(backend, '_story_live', None)
            if (session and not session.ended) or getattr(backend, '_external_story', None):
                raise ValueError('A live story is already active.')
            manager = None
            if not options['rtmp']:
                from .calls_group import GroupCallManager
                from .calls import engine_available
                from .advanced_features import feature_enabled
                if not engine_available() or not feature_enabled(self.app, 'calls'):
                    raise ValueError(streaming.UNAVAILABLE)
                standard = getattr(backend, 'call_manager', None)
                if standard and standard.snapshot.get('state') not in ('idle', 'ended', None):
                    raise ValueError('Another call is already active')
                manager = getattr(backend, 'group_call_manager', None)
                if manager is None:
                    manager = GroupCallManager(backend.client, lambda state:
                        backend.on_change('group_call', state) if backend.on_change else None)
                    manager._selected = {k: v for k, v in getattr(standard, '_selected', {}).items()
                                         if k in ('microphone', 'speaker', 'camera')}
                    backend.group_call_manager = manager
            me = await backend.client.get_peer_id('me') if options['rtmp'] else None
            self.check()
            backend._story_start = asyncio.current_task()
            try:
                session = await streaming.launch(backend, options, manager, self.check)
            finally:
                backend._story_start = None
            session.destination, session.user_id = options.get('peer', 0), me
            if session.rtmp and self.marker:
                try:
                    # Persist before returning controls, also when the process
                    # terminates without a chance to run the window callback.
                    write_json(self.marker, dict(user=me, peer=session.destination, stream=session.call.id))
                except OSError:
                    await session.stop()
                    raise
            self._bind(session)

    def _bind(self, session):
        self.live = self.backend._story_live = session
        self.backend._story_owner = self
        # The editor can disappear via logout, lock, a back gesture or shutdown.
        # Do not rely on a Tk callback to stop a camera after the worker starts.
        self._monitor = asyncio.create_task(self._watch(session))

    def has_external(self):
        live = getattr(self.backend, '_story_live', None)
        return bool(getattr(self.backend, '_external_story', None) or (live and live.rtmp and not live.ended)
                    or (self.marker and self.marker.is_file()))

    def _forget(self):
        self.backend._external_story = None
        if self.marker:
            self.marker.unlink(missing_ok=True)

    def _saved(self):
        if not self.marker or not self.marker.is_file():
            return None
        hint = read_json(self.marker, {})
        me, peer, ident = (hint.get(key) for key in ('user', 'peer', 'stream'))
        if (type(me) is int and 0 < me < 2**52 and type(peer) is int and -2**52 < peer <= 0
                and type(ident) is int and -(2**63) <= ident < 2**63 and ident != 0):
            return me, peer, ident
        self._forget()
        return None

    async def restore(self):
        """Reacquire a handle only for this account's exact, still-live RTMP story."""
        backend = self.backend
        async with vars(backend).setdefault('_story_live_lock', asyncio.Lock()):
            self.check()
            previous = getattr(backend, '_story_owner', None)
            if previous and previous is not self:
                if previous.valid():
                    raise ValueError('A live story is already active.')
                await previous.leave()
                self.check()
            pending = getattr(backend, '_external_story', None) or self._saved()
            if not pending:
                return False
            me, peer, ident = pending
            client = backend.client
            current = await client.get_peer_id('me')
            self.check()
            if current != me:
                self._forget()
                return False
            if peer:
                allowed = await client(f.stories.GetChatsToSendRequest())
                self.check()
                if not any(isinstance(c, t.Channel) and utils.get_peer_id(c) == peer for c in allowed.chats):
                    self._forget()
                    return False
            target = await posting.target(client, peer)
            self.check()
            result = await client(f.stories.GetPeerStoriesRequest(target))
            self.check()
            media = (getattr(item, 'media', None) for item in result.stories.stories)
            handle = next((row.call for row in media if isinstance(row, t.MessageMediaVideoStream)
                           and isinstance(row.call, t.InputGroupCall) and row.call.id == ident), None)
            if not handle:
                self._forget()
                return False
            try:
                call = (await client(f.phone.GetGroupCallRequest(handle, 0))).call
            except (errors.GroupcallForbiddenError, errors.GroupcallInvalidError, errors.GroupCallInvalidError):
                # The broadcast ended between GetPeerStories and GetGroupCall.
                self.check()
                self._forget()
                return False
            self.check()
            if not isinstance(call, t.GroupCall) or call.id != ident or not call.rtmp_stream:
                self._forget()
                return False
            session = streaming.Broadcast(client, handle, bool(call.messages_enabled),
                                          call.send_paid_messages_stars or 0, True, peer or me)
            session.user_id, session.destination = me, peer
            session.viewers = max(0, call.participants_count)
            session.attach()
            self._bind(session)
            backend._external_story = None
            return True

    async def _watch(self, session):
        try:
            while self.live is session and self.valid() and not session.ended:
                manager = session.manager
                if manager:
                    state = manager.snapshot
                    if state.get('token') != session.group_token or state.get('state') in ('idle', 'ended'):
                        break
                await asyncio.sleep(.4)
        finally:
            if self.live is session:
                await self.leave()

    def _unbind(self, session):
        if self.live is session:
            self.live = None
        if getattr(self.backend, '_story_live', None) is session:
            self.backend._story_live = self.backend._story_owner = None

    async def leave(self):
        session = self.live
        if not session:
            return
        if session.rtmp:
            # Drop comments, event handler and access hash. Only three numeric
            # identifiers stay in the per-account resume hint.
            if not session.ended:
                self.backend._external_story = (session.user_id, session.destination, session.call.id)
            else:
                self._forget()
            session.detach()
            self._unbind(session)
            return
        try:
            await self.stop()
        except Exception:
            # Keep Stop available while the editor is open. The media engine
            # hangs up before Telegram receives DiscardGroupCall.
            if not self.valid():
                session.detach()
                self._unbind(session)

    async def stop(self):
        session = self.live
        if session is not None:
            await session.stop()
            if session.rtmp and self.live is session:
                self._forget()
            self._unbind(session)

    async def control(self, action, **options):
        self.check()
        session = self.live
        if session is None or session is not getattr(self.backend, '_story_live', None):
            raise ValueError('Stream ended.')
        result = await session.action(action, options)
        self.check()
        return result
