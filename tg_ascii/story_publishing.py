"""Story settings shared by the composer and live stories. No cached account identifiers."""
import asyncio
import math
import secrets
from urllib.parse import urlsplit

from telethon import functions as f, types as t, utils
from .advanced_messaging import config_values, limit
from .transfers import transfer_timeout, tracked_transfer

BAD = 'Check your story settings.'
PERIODS = (21600, 43200, 86400, 172800)


def integer(value, low=0, high=2**31 - 1):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(BAD)
    return value


def number(value, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(BAD)
    return float(value)


def boolean(values, key, default=False):
    value = values.get(key, default)
    if type(value) is not bool:
        raise ValueError(BAD)
    return value


def ids(options, key, size=200, high=2**63-1):
    values = options.get(key, [])
    if not isinstance(values, list) or len(values) > size:
        raise ValueError(BAD)
    return list(dict.fromkeys(integer(i, 1, high) for i in values))


async def target(client, peer):
    integer(peer, -(2**63-1), 0)
    if peer == 0:
        return t.InputPeerSelf()
    channel = await client.get_input_entity(peer)
    if not isinstance(channel, t.InputPeerChannel) or utils.get_peer_id(channel) != peer:
        raise ValueError(BAD)
    return channel


async def limits(backend, channel=False):
    premium = bool(await backend.premium_enabled())
    config = config_values(await backend.app_config())
    suffix = '_premium' if premium else '_default'

    def field(name, basic, paid):
        return limit(config, name + suffix, paid if premium else basic)

    posting = config.get('stories_posting', 'enabled')
    entities = config.get('stories_entities', 'premium')
    return dict(premium=premium, periods=list(PERIODS) if premium else [86400],
                active_limit=field('story_expiring_limit', 1, 100),
                weekly=field('stories_sent_weekly_limit', 3, 700),
                monthly=field('stories_sent_monthly_limit', 10, 3000),
                caption_limit=field('story_caption_length_limit', 200, 2048),
                reactions=field('stories_suggested_reactions_limit', 1, 5),
                entities=entities == 'enabled' or (entities == 'premium' and premium),
                links=premium, allowed=channel or posting == 'enabled' or (posting == 'premium' and premium))


def posting_error(exc):
    code = (str(getattr(exc, 'message', '')) + type(exc).__name__).upper().replace('_', '')
    for name, message in [('PREMIUMACCOUNTREQUIRED', 'Story posting requires Telegram Premium.'),
                          ('STORIESTOOMUCH', 'Story limit reached.'),
                          ('STORYSENDFLOODWEEKLY', 'Your weekly story limit has been reached.'),
                          ('STORYSENDFLOODMONTHLY', 'Your monthly story limit has been reached.'),
                          ('STORYLIVEALREADY', 'A live story is already active.')]:
        if name in code:
            return message
    return ''


async def slots(client, destination):
    try:
        result = await client(f.stories.CanSendStoryRequest(destination))
    except Exception as exc:
        problem = posting_error(exc)
        if problem:
            raise ValueError(problem) from exc
        raise
    count = getattr(result, 'count_remains', -1)
    if count == 0:
        raise ValueError('Story limit reached.')
    return count if type(count) is int else -1


async def privacy(client, audience, options):
    allowed = ids(options, 'include')
    excluded = ids(options, 'exclude')
    if set(allowed).intersection(excluded):
        raise ValueError(BAD)
    default = {'everyone': t.InputPrivacyValueAllowAll, 'contacts': t.InputPrivacyValueAllowContacts,
               'close': t.InputPrivacyValueAllowCloseFriends, 'selected': t.InputPrivacyValueDisallowAll}
    if audience not in default or (audience == 'selected' and not allowed):
        raise ValueError(BAD)
    rules = []
    # Specific exceptions must precede the rule that matches the whole audience.
    for peers, kind in [(excluded, t.InputPrivacyValueDisallowUsers), (allowed, t.InputPrivacyValueAllowUsers)]:
        if peers:
            users = []
            for ident in peers:
                entity = await client.get_input_entity(ident)
                if not isinstance(entity, t.InputPeerUser) or entity.user_id != ident:
                    raise ValueError(BAD)
                users.append(utils.get_input_user(entity))
            rules.append(kind(users))
    rules.append(default[audience]())
    return rules


def web_url(value):
    if not isinstance(value, str) or not value or len(value) > 2048 or any(c.isspace() for c in value):
        raise ValueError(BAD)
    url = urlsplit(value)
    if url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password:
        raise ValueError(BAD)
    return value


def entities(caption, options, policy):
    if not isinstance(caption, str) or len(caption) > policy['caption_limit']:
        raise ValueError(BAD)
    values = options.get('entities', [])
    if not isinstance(values, list) or len(values) > 100 or (values and not policy['entities']):
        raise ValueError(BAD)
    factories = {'bold': t.MessageEntityBold, 'italic': t.MessageEntityItalic, 'underline': t.MessageEntityUnderline,
                 'strike': t.MessageEntityStrike, 'strikethrough': t.MessageEntityStrike, 'spoiler': t.MessageEntitySpoiler,
                 'code': t.MessageEntityCode, 'quote': t.MessageEntityBlockquote}
    data = caption.encode('utf-16-le')
    result = []
    for item in values:
        kind = item.get('type')
        start = integer(item.get('offset'))
        size = integer(item.get('length'), 1)
        if start + size > len(data)//2:
            raise ValueError(BAD)
        data[2*start:2*(start+size)].decode('utf-16-le')
        if kind in ('link', 'text_url'):
            result.append(t.MessageEntityTextUrl(start, size, web_url(item.get('url'))))
        elif kind in factories:
            result.append(factories[kind](start, size))
        else:
            raise ValueError(BAD)
    return sorted(result, key=lambda x: (x.offset, -x.length)) or None


def areas(options, policy):
    values = options.get('areas', [])
    if not isinstance(values, list) or len(values) > 32:
        raise ValueError(BAD)
    result = []
    reactions = 0
    for item in values:
        point = t.MediaAreaCoordinates(*(number(item.get(k), 0 if k in ('x', 'y') else 0.01, 100)
                                         for k in ('x', 'y', 'w', 'h')), number(item.get('rotation', 0), -360, 360))
        kind = item.get('type')
        emoji = item.get('emoji', '')
        if not isinstance(emoji, str) or len(emoji) > 32:
            raise ValueError(BAD)
        if kind == 'link' and policy['links']:
            result.append(t.MediaAreaUrl(point, web_url(item.get('url'))))
        elif kind == 'reaction' and emoji and reactions < policy['reactions']:
            reactions += 1
            result.append(t.MediaAreaSuggestedReaction(point, t.ReactionEmoji(emoji),
                          dark=boolean(item,'dark'), flipped=boolean(item,'flipped')))
        elif kind == 'location':
            result.append(t.MediaAreaGeoPoint(point, t.GeoPoint(number(item.get('lon'), -180, 180),
                                                               number(item.get('lat'), -90, 90), 0)))
        elif kind == 'weather' and emoji:
            color = integer(item.get('color', 0xffffff), -2**31, 2**32-1)
            result.append(t.MediaAreaWeather(point, emoji, number(item.get('temperature'), -150, 150),
                                             color if color < 2**31 else color - 2**32))
        else:
            raise ValueError(BAD)
    return result or None


@tracked_transfer
async def send(backend, path, destination, policy, caption, audience, options, check, restriction=None):
    """Validate before opening the upload, then recheck ownership before publishing it."""
    from .backend import attachment_path
    from .video_metadata import mp4_metadata
    path = attachment_path(path)
    period = integer(options.get('period', 86400))
    if period not in policy['periods'] or not policy['allowed']:
        raise ValueError(BAD)
    rules = await privacy(backend.client, audience, options)
    fields = dict(pinned=boolean(options, 'pinned'), noforwards=boolean(options, 'noforwards'),
                  caption=caption or None, entities=entities(caption, options, policy), period=period,
                  media_areas=areas(options, policy), albums=ids(options,'albums',100,2**31-1) or None)
    if options.get('music'):
        from .peer_tools import profile_music_source
        song = options['music']
        doc = await profile_music_source(backend, integer(song.get('peer'), -2**63, 2**63-1),
                                         integer(song.get('id'), 1), song.get('expected'), restriction)
        fields['music'] = utils.get_input_document(doc)
    video = path.suffix.lower() == '.mp4'
    if video:
        duration, width, height = await asyncio.to_thread(mp4_metadata, path)
        cover = number(options.get('cover', 0), 0, duration)
        muted = boolean(options,'muted')
        attr = t.DocumentAttributeVideo(duration, width, height, supports_streaming=True,
                                        video_start_ts=cover or None, nosound=muted)
    elif path.suffix.lower() not in ('.jpg','.jpeg','.png'):
        raise ValueError('Choose a JPEG, PNG or MP4 file.')
    check()
    await slots(backend.client, destination)
    check()
    with path.open('rb') as stream:
        async with transfer_timeout() as report:
            uploaded = await backend.client.upload_file(stream, progress_callback=report)
            check()
            media = (t.InputMediaUploadedDocument(uploaded,'video/mp4',[attr],nosound_video=muted)
                     if video else t.InputMediaUploadedPhoto(uploaded))
            request = f.stories.SendStoryRequest(destination, media, rules, random_id=secrets.randbits(63), **fields)
            try:
                return await backend.client(request)
            except Exception as exc:
                problem = posting_error(exc)
                if problem:
                    raise ValueError(problem) from exc
                raise
