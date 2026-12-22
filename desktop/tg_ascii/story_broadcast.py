"""One publisher per live story. RTMP credentials are never cached or written to disk."""
import asyncio
from collections import deque
import secrets
from telethon import events, functions as f, types as t, utils
from . import story_publishing as posting

UNAVAILABLE = 'Live stream unavailable.'


def settings(options):
    enabled = posting.boolean(options, 'messages_enabled', True)
    price = posting.integer(options.get('stars', 0), 0, 1000000)
    return enabled, price if enabled else 0


def live_input(updates, owner):
    # A channel can have a regular group call and a separate live story.
    # Do not ever use the first available group call, even on a failed join.
    for update in updates:
        if isinstance(update, t.UpdateStory) and utils.get_peer_id(update.peer) == owner:
            media = getattr(update.story, 'media', None)
            if isinstance(media, t.MessageMediaVideoStream) and isinstance(media.call, t.InputGroupCall):
                return media.call
    for update in updates:
        if (isinstance(update, t.UpdateGroupCall) and update.live_story and update.peer
                and utils.get_peer_id(update.peer) == owner and isinstance(update.call, t.GroupCall)):
            return t.InputGroupCall(update.call.id, update.call.access_hash)
    raise RuntimeError(UNAVAILABLE)


class Broadcast:
    def __init__(self, client, call, enabled, price, rtmp, owner):
        self.client, self.call = client, call
        self.enabled, self.price, self.rtmp, self.owner = enabled, price, rtmp, owner
        self.manager = self.group_token = None
        self.token = secrets.token_urlsafe(24)
        self.comments = deque(maxlen=80)
        self.names = {}
        self.viewers = 0
        self.ended = False
        self._handler = None
        self._stopping = asyncio.Lock()

    def attach(self):
        async def receive(update):
            call = getattr(update, 'call', None)
            if self.ended or getattr(call, 'id', None) != self.call.id:
                return
            if isinstance(update, t.UpdateGroupCallMessage):
                message = update.message
                author = utils.get_peer_id(message.from_id)
                if any(c['id'] == message.id for c in self.comments):
                    return
                # Resolve names from the update/session cache only. Never issue an RPC
                # per comment or hold up moderation while waiting for a profile.
                name = self.names.get(author)
                if not name:
                    try:
                        name = utils.get_display_name(update._entities[author])
                    except (AttributeError, KeyError, TypeError):
                        name = ''
                    if name:
                        if len(self.names) >= 128:
                            self.names.pop(next(iter(self.names)))
                        self.names[author] = name
                    else:
                        name = str(author)
                self.comments.append(dict(id=message.id, name=name, text=message.message.text,
                                          stars=message.paid_message_stars or 0))
            elif isinstance(update, t.UpdateDeleteGroupCallMessages):
                self.forget(update.messages)
            elif isinstance(update, t.UpdateGroupCall):
                if isinstance(call, t.GroupCallDiscarded):
                    self.detach()
                elif isinstance(call, t.GroupCall):
                    self.viewers = max(0, call.participants_count - int(not self.rtmp))
                    self.enabled, self.price = bool(call.messages_enabled), call.send_paid_messages_stars or 0
        self._handler = receive
        self.client.add_event_handler(receive, events.Raw(types=(t.UpdateGroupCallMessage, t.UpdateGroupCall,
                                                                t.UpdateDeleteGroupCallMessages)))

    def forget(self, ids):
        self.comments = deque((c for c in self.comments if c['id'] not in ids), maxlen=80)

    def detach(self):
        self.ended = True
        if self._handler:
            self.client.remove_event_handler(self._handler)
            self._handler = None
        self.comments.clear()
        self.names.clear()

    async def stop(self):
        async with self._stopping:
            try:
                if self.manager and self.group_token and self.manager.snapshot.get('token') == self.group_token:
                    await self.manager.hangup(token=self.group_token)
            finally:
                if not self.ended:
                    try:
                        await asyncio.wait_for(self.client(f.phone.DiscardGroupCallRequest(self.call)), 15)
                    except Exception as exc:
                        error = (str(exc) + type(exc).__name__).replace('_', '').upper()
                        if 'GROUPCALLFORBIDDEN' not in error and 'GROUPCALLINVALID' not in error:
                            raise
                self.detach()

    async def action(self, action, options):
        if action == 'stop':
            await self.stop()
            return True
        if self.ended:
            raise ValueError('Stream ended.')
        if action == 'status':
            return dict(viewers=self.viewers, comments=list(self.comments), messages_enabled=self.enabled, stars=self.price)
        if action == 'settings':
            enabled, price = settings(options)
            await self.client(f.phone.ToggleGroupCallSettingsRequest(self.call, messages_enabled=enabled,
                                                                     send_paid_messages_stars=price))
            self.enabled, self.price = enabled, price
        elif action == 'delete_comment':
            ident = posting.integer(options.get('id'), 1)
            if not any(c['id'] == ident for c in self.comments):
                raise ValueError(posting.BAD)
            await self.client(f.phone.DeleteGroupCallMessagesRequest(self.call, [ident]))
            self.forget([ident])
        else:
            raise ValueError(posting.BAD)
        return True


async def launch(backend, options, manager, check):
    client = backend.client
    peer = options.get('peer', 0)
    destination = await posting.target(client, peer)
    owner = peer or await client.get_peer_id('me')
    rtmp, video = posting.boolean(options,'rtmp'), posting.boolean(options,'video',True)
    enabled, price = settings(options)
    policy = await posting.limits(backend, bool(peer))
    if not policy['allowed']:
        raise PermissionError('Story posting requires Telegram Premium.')
    rules = await posting.privacy(client, options.get('audience','contacts'), options)
    caption = options.get('caption', '')
    request = f.stories.StartLiveRequest(destination, rules, pinned=posting.boolean(options,'pinned'),
        noforwards=posting.boolean(options,'noforwards'), rtmp_stream=rtmp, caption=caption or None,
        entities=posting.entities(caption, options, policy), random_id=secrets.randbits(63),
        messages_enabled=enabled, send_paid_messages_stars=price or None)
    if not rtmp:
        if not manager or manager.snapshot.get('state') not in ('idle','ended',None):
            raise ValueError(UNAVAILABLE)
        await manager._media_access(video)
    check()
    current = await client(f.stories.GetPeerStoriesRequest(destination))
    if any(isinstance(getattr(s,'media',None), t.MessageMediaVideoStream) for s in current.stories.stories):
        raise ValueError('A live story is already active.')
    check()
    await posting.slots(client, destination)
    check()
    try:
        updates = await client(request)
    except Exception as exc:
        problem = posting.posting_error(exc)
        if problem:
            raise ValueError(problem) from exc
        raise
    call = live_input(updates.updates, owner)
    session = Broadcast(client, call, enabled, price, rtmp, owner)
    try:
        check()
        session.attach()
        if not rtmp:
            session.manager = manager
            result = await manager.start(peer or 'me', video=video, live_call=call)
            session.group_token = result['token']
        check()
        return session
    except BaseException:
        await session.stop()
        raise
