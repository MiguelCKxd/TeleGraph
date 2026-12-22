"""Stories as Telegram offers them (layer 236): the active list grouped by account, and every action
the API allows on a story. Shared by the desktop, mobile and watch editions; each edition draws its
own interface. Telegram decides visibility, limits and who may reply or share."""
import base64
import datetime as _dt

QUICK_REACTIONS = ('❤️', '👍', '🔥', '😂', '😮', '😢', '👏', '🎉')


def _emoji(reaction):
    return getattr(reaction, 'emoticon', None)


def _kind(media):
    from telethon import types
    if isinstance(media, types.MessageMediaVideoStream) and isinstance(media.call, types.InputGroupCall):
        return 'live'
    if isinstance(media, types.MessageMediaPhoto):
        return 'photo'
    if isinstance(media, types.MessageMediaDocument):
        return 'video'
    return None


def _timestamp(value):
    return value.timestamp() if isinstance(value, _dt.datetime) else None


def story_row(item, own):
    """One StoryItem as plain data for an interface."""
    views = getattr(item, 'views', None)
    reactions = []
    for count in getattr(views, 'reactions', None) or ():
        emoji = _emoji(getattr(count, 'reaction', None))
        if emoji:
            reactions.append({'emoji': emoji, 'count': int(count.count)})
    return {'id': item.id, 'kind': _kind(item.media), 'caption': item.caption or '',
            'date': _timestamp(item.date), 'expires': _timestamp(item.expire_date),
            'reaction': _emoji(item.sent_reaction), 'own': bool(own),
            'pinned': bool(item.pinned), 'noforwards': bool(item.noforwards), 'public': bool(item.public),
            'close_friends': bool(item.close_friends), 'edited': bool(item.edited),
            'views': int(views.views_count) if views else None,
            'reactions_count': int(views.reactions_count or 0) if views else None,
            'reactions': reactions}


async def list_stories(client, hidden=False, pages=10, *, live=False):
    """Active stories grouped by the account or channel that posted them, newest group first.
    Each group says whether it has stories not yet seen and whether its stories are hidden."""
    from telethon import functions, types, utils
    me = await client.get_peer_id('me')
    groups, state, seen = [], None, set()
    for page in range(pages):
        response = await client(functions.stories.GetAllStoriesRequest(
            next=True if page else None, hidden=True if hidden else None, state=state))
        entities = {utils.get_peer_id(e): e for e in response.users + response.chats}
        for peer_stories in response.peer_stories:
            peer = utils.get_peer_id(peer_stories.peer)
            # 5.0.1: a peer posting while the pages load comes back on a later page; the lists key rows by peer.
            if peer in seen:
                continue
            entity = entities.get(peer)
            stories = list(peer_stories.stories)
            skipped = [s.id for s in stories if isinstance(s, types.StoryItemSkipped)]
            if skipped:
                full = await client(functions.stories.GetStoriesByIDRequest(peer_stories.peer, skipped))
                found = {s.id: s for s in full.stories if isinstance(s, types.StoryItem)}
                stories = [found.get(s.id, s) for s in stories]
            items = [story_row(s, peer == me) for s in stories
                     if isinstance(s, types.StoryItem) and _kind(s.media)
                     and (live or not isinstance(s.media, types.MessageMediaVideoStream))]
            if not items:
                continue
            read = peer_stories.max_read_id or 0
            groups.append({'peer': peer, 'name': utils.get_display_name(entity) or str(peer),
                           'own': peer == me, 'kind': 'user' if isinstance(entity, types.User) else 'channel',
                           'username': getattr(entity, 'username', None) or '',
                           'unread': any(item['id'] > read for item in items), 'read_max': read,
                           'hidden': bool(hidden), 'stories': items})
            seen.add(peer)
        if not response.has_more:
            break
        state = response.state
    # Own stories first, then those with something new, as Telegram's apps show them.
    groups.sort(key=lambda group: (not group['own'], not group['unread']))
    return groups


async def story_item(client, peer, ident):
    from telethon import functions, types
    entity = await client.get_input_entity(peer)
    result = await client(functions.stories.GetStoriesByIDRequest(entity, [ident]))
    for item in result.stories:
        if isinstance(item, types.StoryItem) and item.id == ident:
            return item
    raise LookupError('Story unavailable')


async def mark_seen(client, peer, ident, me=None):
    """Telegram records the view and the read position; a creator replaying their own story is not
    counted as a viewer. `me` skips the identity lookup when the caller already checked it."""
    from telethon import functions
    if int(peer) == (me if me is not None else await client.get_peer_id('me')):
        return False
    entity = await client.get_input_entity(peer)
    await client(functions.stories.ReadStoriesRequest(entity, max_id=int(ident)))
    await client(functions.stories.IncrementStoryViewsRequest(entity, id=[int(ident)]))
    return True


async def react(client, peer, ident, emoji):
    """Send a reaction, or remove it when emoji is empty."""
    from telethon import functions, types
    if emoji is not None and (not isinstance(emoji, str) or not emoji or len(emoji) > 16):
        raise ValueError('Invalid reaction')
    reaction = types.ReactionEmoji(emoji) if emoji else types.ReactionEmpty()
    await client(functions.stories.SendReactionRequest(await client.get_input_entity(peer), int(ident),
                                                       reaction, add_to_recent=True if emoji else None))
    return {'reaction': emoji or None}


async def reply(client, peer, ident, text):
    """A private message to the story's author that quotes the story (users only)."""
    from telethon import functions, types
    text = (text or '').strip()
    if not text or len(text) > 4096:
        raise ValueError('Invalid message')
    entity = await client.get_input_entity(peer)
    if not isinstance(entity, (types.InputPeerUser, types.InputPeerSelf)):
        raise ValueError('Only people can receive story replies')
    await client(functions.messages.SendMessageRequest(
        entity, text, reply_to=types.InputReplyToStory(entity, int(ident))))
    return True


async def share(client, peer, ident, target, caption=''):
    """Send the story to another chat, as Telegram's Share button does."""
    from telethon import functions, types
    source = await client.get_input_entity(peer)
    await client(functions.messages.SendMediaRequest(
        await client.get_input_entity(int(target)), types.InputMediaStory(source, int(ident)), caption or ''))
    return True


async def link(client, peer, ident):
    """Public link to the story, when its author has a public username."""
    from telethon import functions
    result = await client(functions.stories.ExportStoryLinkRequest(await client.get_input_entity(peer), int(ident)))
    return {'link': result.link}


async def set_hidden(client, peer, hidden):
    """Move this account's stories to (or out of) the hidden list."""
    from telethon import functions
    await client(functions.stories.TogglePeerStoriesHiddenRequest(await client.get_input_entity(peer), bool(hidden)))
    return {'hidden': bool(hidden)}


async def viewers(client, ident, offset='', limit=50):
    """Who viewed one of your stories and how they reacted (reactions first)."""
    from telethon import functions, types, utils
    result = await client(functions.stories.GetStoryViewsListRequest(
        types.InputPeerSelf(), int(ident), offset or '', min(max(int(limit), 1), 100), reactions_first=True))
    users = {u.id: u for u in result.users}
    rows = []
    for view in result.views:
        user = users.get(getattr(view, 'user_id', None))
        if user is None:
            continue
        rows.append({'peer': utils.get_peer_id(user), 'name': utils.get_display_name(user),
                     'date': _timestamp(view.date), 'reaction': _emoji(getattr(view, 'reaction', None))})
    return {'views': int(result.views_count), 'reactions': int(result.reactions_count),
            'forwards': int(result.forwards_count), 'rows': rows, 'next': result.next_offset or ''}


async def set_pinned(client, ident, pinned):
    """Keep one of your stories on your profile after it expires, or take it off."""
    from telethon import functions, types
    await client(functions.stories.TogglePinnedRequest(types.InputPeerSelf(), [int(ident)], bool(pinned)))
    return {'pinned': bool(pinned)}


async def delete(client, ident):
    from telethon import functions, types
    await client(functions.stories.DeleteStoriesRequest(types.InputPeerSelf(), [int(ident)]))
    return True


async def report(client, peer, ident, option='', message=''):
    """Telegram's report flow: it answers with the reasons to choose from, asks for an optional or
    required comment, or confirms. `option` is the reason's token as this function returned it."""
    from telethon import functions, types
    token = base64.urlsafe_b64decode(option.encode('ascii')) if option else b''
    result = await client(functions.stories.ReportRequest(
        await client.get_input_entity(peer), [int(ident)], token, (message or '')[:512]))
    if isinstance(result, types.ReportResultChooseOption):
        return {'status': 'choose', 'title': result.title,
                'options': [{'text': o.text, 'option': base64.urlsafe_b64encode(o.option).decode('ascii')}
                            for o in result.options]}
    if isinstance(result, types.ReportResultAddComment):
        return {'status': 'comment', 'optional': bool(result.optional),
                'option': base64.urlsafe_b64encode(result.option).decode('ascii')}
    return {'status': 'done'}
