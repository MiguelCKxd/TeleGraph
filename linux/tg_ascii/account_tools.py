"""Telegram cloud settings and discovery. Caches live only on the owning connection."""
import asyncio
import base64
import math
import secrets
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from telethon import functions as f, types as t, utils
from .sticker_search import cached, invalidate


def search_request(query, kind, scope, start, end, archived, rate, peer, ident):
    filters = {'all': t.InputMessagesFilterEmpty, 'photos': t.InputMessagesFilterPhotos,
               'video': t.InputMessagesFilterVideo, 'files': t.InputMessagesFilterDocument,
               'music': t.InputMessagesFilterMusic, 'voice': t.InputMessagesFilterVoice,
               'round': t.InputMessagesFilterRoundVideo, 'links': t.InputMessagesFilterUrl,
               'gifs': t.InputMessagesFilterGif, 'polls': t.InputMessagesFilterPoll}
    if (kind not in filters or scope not in ('all', 'users', 'groups', 'channels')
            or type(archived) is not bool or not isinstance(query, str) or len(query) > 1024
            or any(type(v) is not int or not 0 <= v < 2**31 for v in (start, end))
            or end and start > end):
        raise ValueError('Invalid search filters.')
    def stamp(value):
        return datetime.fromtimestamp(value, timezone.utc) if value else None
    return f.messages.SearchGlobalRequest(query.strip(), filters[kind](), stamp(start), stamp(end),
        rate, peer, ident, 50, users_only=scope == 'users', groups_only=scope == 'groups',
        broadcasts_only=scope == 'channels', folder_id=1 if archived else None)


def encode_cursor(backend, cursor, filters):
    if not cursor:
        return ''
    # Keep InputPeer access hashes and offsets entirely inside the backend.
    entries = backend.__dict__.setdefault('_global_pages', {})
    for key, entry in entries.items():
        if entry == (filters, cursor):
            return key
    while len(entries) >= 64:
        del entries[next(iter(entries))]
    token = secrets.token_urlsafe(18)
    entries[token] = filters, cursor
    return token


async def decode_cursor(backend, token, filters):
    if not token:
        return None
    page = getattr(backend, '_global_pages', {}).get(token)
    if not page or page[0] != filters:
        raise ValueError('Invalid search cursor.')
    return page[1]


def _cache(backend, key):
    return backend.__dict__.setdefault(key, SimpleNamespace())


async def birthdays(backend):
    data = await cached(_cache(backend, '_birthdays_cache'), 'contacts',
                        lambda: backend.client(f.contacts.GetBirthdaysRequest()), ttl=6*3600)
    # Recompute the calendar day even if we crossed midnight inside the cache window.
    today = date.today()
    nearby = {(day.month, day.day): delta for delta in (-1, 0, 1)
              for day in (today + timedelta(days=delta),)}
    users = {u.id: u for u in data.users if isinstance(u, t.User) and not u.deleted and not u.is_self}
    rows = {}
    for item in data.contacts:
        user = users.get(item.contact_id)
        b = item.birthday
        if not user or (b.month, b.day) not in nearby:
            continue
        name = utils.get_display_name(user) or user.username or str(user.id)
        backend.cache_name(user.id, name)
        rows[user.id] = dict(id=user.id, name=name, day=b.day, month=b.month, year=b.year,
                             when=nearby[b.month, b.day])
    return sorted(rows.values(), key=lambda row: (row['when'] % 3, row['name'].casefold()))


def invalidate_tones(backend):
    invalidate(_cache(backend, '_tone_cache'))


async def _tones(backend):
    cache = _cache(backend, '_tone_cache')
    async def load():
        return (await backend.client(f.account.GetSavedRingtonesRequest(hash=0))).ringtones
    return await cached(cache, 'documents', load, ttl=90)


def _tone_name(doc):
    attrs = getattr(doc, 'attributes', ()) or ()
    name = next((a.file_name for a in attrs if isinstance(a, t.DocumentAttributeFilename)), '')
    title = next((a.title for a in attrs if isinstance(a, t.DocumentAttributeAudio) and a.title), '')
    return (title or name or str(doc.id))[:60]


async def tone_items(backend):
    docs = await _tones(backend)
    return [dict(id=f'ringtone:{d.id}', title=_tone_name(d)) for d in docs if isinstance(d, t.Document)]


async def tone_library(backend):
    from .advanced_messaging import config_values, limit
    items = await tone_items(backend)
    try:
        values = config_values(await backend.app_config())
    except (TimeoutError, ConnectionError):
        values = {}
    return dict(items=items,
                max_size=limit(values, 'ringtone_size_max', 307200),
                max_count=limit(values, 'ringtone_saved_count_max', 100),
                max_duration=limit(values, 'ringtone_duration_max', 5))


async def _tone(backend, tone):
    for doc in await _tones(backend):
        if isinstance(doc, t.Document) and tone == f'ringtone:{doc.id}':
            return doc
    raise ValueError('Unknown notification sound.')


async def tone_preview(backend, tone):
    doc = await _tone(backend, tone)
    async def fetch():
        if not 0 < doc.size <= 1_000_000:
            raise ValueError('Invalid sound size.')
        data = await backend.client.download_media(doc, file=bytes)
        if not data or len(data) > 1_000_000:
            raise ValueError('Invalid audio.')
        return dict(base64=base64.b64encode(data).decode('ascii'), mime=doc.mime_type,
                    filename=f'{doc.id}.ogg' if 'ogg' in doc.mime_type else f'{doc.id}.mp3')
    # A separate, small LRU avoids a download per incoming message.
    cache = _cache(backend, '_tone_cache')
    result = await cached(cache, ('preview', doc.id), fetch, ttl=3600)
    while len(cache._sticker_catalogue) > 9:
        cache._sticker_catalogue.popitem(last=False)
    return result


async def tone_change(backend, action, tone='', peer=0, message_id=0, filename='', data='', allow_message=None, *, validate=None):
    from .secret_chats import is_secret_peer
    async with backend.__dict__.setdefault('_tone_lock', asyncio.Lock()):
        if validate is not None:
            validate()
        if action == 'remove':
            doc = await _tone(backend, tone)
            request = f.account.SaveRingtoneRequest(utils.get_input_document(doc), unsave=True)
        elif action in ('save', 'upload'):
            limits = await tone_library(backend)
            if validate is not None:
                validate()
            if len(limits['items']) >= limits['max_count']:
                raise ValueError('Sound limit reached.')
            if action == 'save':
                if type(peer) is not int or not peer or is_secret_peer(peer) or type(message_id) is not int or message_id < 1:
                    raise ValueError('Invalid message.')
                msg = await backend.checked_message(peer, message_id)
                # The document may have changed since the selection in the UI.
                # Apply the distribution's policy to this exact response.
                if allow_message is not None and not allow_message(msg):
                    raise PermissionError('Message unavailable')
                doc = getattr(msg, 'document', None)
                audio = next((a for a in getattr(doc, 'attributes', ()) if isinstance(a, t.DocumentAttributeAudio)), None)
                if (not audio or getattr(msg, 'ttl_period', None) or msg.noforwards or getattr(getattr(msg, 'chat', None), 'noforwards', False)
                        or getattr(msg.media, 'ttl_seconds', None)
                        or not 0 < doc.size <= limits['max_size'] or audio.duration > limits['max_duration']):
                    raise ValueError('Choose a shorter or smaller audio file.')
                request = f.account.SaveRingtoneRequest(utils.get_input_document(doc), unsave=False)
            else:
                filename = str(filename).replace(chr(92), '/').rsplit('/', 1)[-1].strip()
                mime = {'mp3': 'audio/mpeg', 'ogg': 'audio/ogg', 'oga': 'audio/ogg', 'opus': 'audio/ogg',
                        'm4a': 'audio/mp4', 'wav': 'audio/wav'}.get(filename.rsplit('.', 1)[-1].lower())
                if (not mime or not filename.isprintable() or len(filename) > 255 or not isinstance(data, str)
                        or len(data) > (limits['max_size']+2)//3*4):
                    raise ValueError('Invalid sound.')
                raw = base64.b64decode(data, validate=True)
                if not 0 < len(raw) <= limits['max_size']:
                    raise ValueError('Choose a shorter or smaller audio file.')
                # Telegram validates actual codec and duration, including variable bitrate audio.
                upload = await backend.client.upload_file(raw, file_name=filename)
                request = f.account.UploadRingtoneRequest(upload, filename, mime)
        else:
            raise ValueError('Unknown ringtone operation.')
        if validate is not None:
            validate()
        result = await backend.client(request)
        if result is False:
            raise ValueError('Failed to save notification sound.')
        invalidate_tones(backend)
        backend.invalidate_notification_policy()
        return True


async def tone_settings(backend, target, tone=None):
    from .telegram_extras import CATEGORIES
    from .secret_chats import is_secret_peer
    if target == 'users':
        target = 'private'
    if target not in CATEGORIES and (type(target) is not int or not target or is_secret_peer(target)):
        raise ValueError('Invalid notification category.')
    if tone is not None:
        if tone in ('none', 'default'):
            sound = t.NotificationSoundNone() if tone == 'none' else t.NotificationSoundDefault()
        else:
            sound = t.NotificationSoundRingtone((await _tone(backend, tone)).id)
        await backend.save_notification_settings(target, {'sound': sound})
        return tone
    where = CATEGORIES[target]() if target in CATEGORIES else t.InputNotifyPeer(await backend.client.get_input_entity(target))
    sound = (await backend.client(f.account.GetNotifySettingsRequest(where))).other_sound
    if isinstance(sound, t.NotificationSoundRingtone):
        return f'ringtone:{sound.id}'
    return 'none' if isinstance(sound, t.NotificationSoundNone) else 'default'


async def _zones(backend):
    async def load():
        data = await backend.client(f.help.GetTimezonesListRequest(0))
        return [dict(id=z.id, name=z.name, offset=z.utc_offset) for z in data.timezones]
    return await cached(_cache(backend, '_business_cache'), 'zones', load, ttl=86400)


async def business_info(backend):
    data = await backend.client(f.users.GetFullUserRequest(t.InputUserSelf()))
    user = next((u for u in data.users if u.id == data.full_user.id), None)
    allowed = bool(getattr(user, 'premium', False))
    hours = getattr(data.full_user, 'business_work_hours', None)
    place = getattr(data.full_user, 'business_location', None)
    pin = getattr(place, 'geo_point', None)
    return dict(allowed=allowed, timezone=getattr(hours, 'timezone_id', ''), zones=await _zones(backend) if allowed else [],
                hours=[[v.start_minute, v.end_minute] for v in getattr(hours, 'weekly_open', ())],
                address=getattr(place, 'address', ''), lat=getattr(pin, 'lat', None), lon=getattr(pin, 'long', None))


def intervals(hours):
    """Merge touching shifts, including the Sunday-to-Monday wrap in Telegram Business."""
    if not isinstance(hours, (list, tuple)) or len(hours) > 10080:
        raise ValueError('Invalid intervals.')
    week, day = 10080, 1440
    pieces = []
    for start, end in hours:
        if not (type(start) is type(end) is int and 0 <= start <= week and start < end <= week + day):
            raise ValueError('Invalid business hours.')
        if start < week:
            pieces.append([start, min(end, week)])
        if end > week:
            pieces.append([0, end-week])
    merged = []
    for start, end in sorted(pieces):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(end, merged[-1][1])
        else:
            merged.append([start, end])
    if len(merged) > 1 and merged[0][0] == 0 and merged[-1][1] == week and merged[0][1] < day:
        merged[-1][1] += merged.pop(0)[1]
    return merged


async def _apply_business(backend, request):
    if not await backend.premium_enabled():
        raise PermissionError('Telegram Business is unavailable for this account.')
    if not await backend.client(request):
        raise ValueError('Telegram rejected the business settings.')
    return True


async def business_hours(backend, timezone, hours):
    values = intervals(hours)
    if values and timezone not in {z['id'] for z in await _zones(backend)}:
        raise ValueError('Invalid time zone.')
    schedule = t.BusinessWorkHours(timezone, [t.BusinessWeeklyOpen(*pair) for pair in values]) if values else None
    return await _apply_business(backend, f.account.UpdateBusinessWorkHoursRequest(schedule))


async def business_location(backend, address, lat=None, lon=None):
    if not isinstance(address, str) or len(address.strip()) > 96:
        raise ValueError('Invalid address.')
    address = address.strip()
    point = None
    if lat is not None or lon is not None:
        if (not address or type(lat) not in (int, float) or type(lon) not in (int, float) or
                not math.isfinite(lat) or not math.isfinite(lon) or abs(lat) > 90 or abs(lon) > 180):
            raise ValueError('Invalid coordinates.')
        point = t.InputGeoPoint(lat, lon)
    return await _apply_business(backend, f.account.UpdateBusinessLocationRequest(point, address or None))
