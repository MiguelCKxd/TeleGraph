"""3.5 (11): stories on the watches. The phone bridge (Apple Watch companion mode, Wear OS) and the
Apple Watch's own connection (tgwatch, which ships a copy of this file and of story_actions) answer
the same small requests, so both watch apps draw the same screens.

Requests: ``stories`` (the grouped list and the account it belongs to, which later requests
carry), ``story_preview`` (a small image of one story),
``story_seen``, ``story_react`` and ``story_reply``. Telegram decides what each account may do."""
import base64

try:
    from . import story_actions as actions
except ImportError:  # pragma: no cover - tgwatch packs both files side by side
    import story_actions as actions

OPS = ('stories', 'story_preview', 'story_seen', 'story_react', 'story_reply')
GROUPS = 30        # accounts listed on the watch
CAPTION = 200      # caption characters sent to the watch
PREVIEW = 40000    # bytes of one preview image (the watch link carries small messages only)


def _thumb_size(size):
    sizes = getattr(size, 'sizes', None)
    if sizes:
        return max(sizes)
    return getattr(size, 'size', None) or len(getattr(size, 'bytes', b'') or b'')


def preview_thumb(media):
    """The largest thumbnail Telegram keeps for this story that fits a watch message."""
    from telethon import types
    if isinstance(media, types.MessageMediaPhoto):
        sizes = getattr(media.photo, 'sizes', None) or []
    else:
        sizes = getattr(getattr(media, 'document', None), 'thumbs', None) or []
    usable = [s for s in sizes if isinstance(s, (types.PhotoSize, types.PhotoSizeProgressive, types.PhotoCachedSize))]
    fitting = [s for s in usable if 0 < _thumb_size(s) <= PREVIEW]
    if fitting:
        return max(fitting, key=_thumb_size)
    return min(usable, key=_thumb_size) if usable else None


def compact(groups, text=str):
    rows = []
    for group in groups[:GROUPS]:
        rows.append({'peer': group['peer'], 'name': text(group['name']), 'own': group['own'], 'kind': group['kind'],
                     'unread': group['unread'], 'read_max': group['read_max'],
                     'stories': [{'id': s['id'], 'kind': s['kind'], 'caption': text(s['caption'])[:CAPTION],
                                  'date': s['date'], 'reaction': s['reaction'], 'views': s['views']}
                                 for s in group['stories']]})
    return rows


async def watch_stories_request(client, request, text=str, account=None):
    op = request.get('op')
    if op == 'stories':
        return {'account': account, 'groups': compact(await actions.list_stories(client), text)}
    peer, ident = int(request['peer']), int(request['id'])
    if op == 'story_preview':
        try:
            item = await actions.story_item(client, peer, ident)
        except LookupError:
            return {}
        thumb = preview_thumb(item.media)
        if thumb is None:
            return {'caption': text(item.caption or '')[:CAPTION]}
        data = await client.download_media(item.media, bytes, thumb=thumb)
        if not data or len(data) > PREVIEW:
            return {'caption': text(item.caption or '')[:CAPTION]}
        return {'image': base64.b64encode(data).decode('ascii'), 'caption': text(item.caption or '')[:CAPTION]}
    if op == 'story_seen':
        return {'ok': await actions.mark_seen(client, peer, ident)}
    if op == 'story_react':
        emoji = request.get('emoji') or None
        if emoji is not None and emoji not in actions.QUICK_REACTIONS:
            raise ValueError('Invalid reaction')
        return await actions.react(client, peer, ident, emoji)
    if op == 'story_reply':
        await actions.reply(client, peer, ident, str(request.get('text') or '')[:4096])
        return {'ok': True}
    raise ValueError('op')
