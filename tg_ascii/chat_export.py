"""Export one account's selected Telegram dialog via the Takeout API.

https://core.telegram.org/api/takeout
"""

import asyncio
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import errno
from html import escape
import inspect
import json
import mimetypes
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from threading import Lock
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from telethon import errors, functions as F, types as T, utils

from .media_cache import has_expiry
from .peer_tools import is_secret_peer

_ACTIVE = set()
_LOCK = Lock()
_CHUNK = 128 * 1024


class ChatExportError(Exception):
    """Stable UI code. retry_after is in seconds for server-mandated delays."""

    def __init__(self, code, retry_after=None):
        self.code = code
        self.retry_after = retry_after
        super().__init__(code)


class _OwnOnly(Exception):
    pass


def _check(cancelled):
    if cancelled and cancelled():
        raise asyncio.CancelledError()


async def _progress(callback, phase, totals, cancelled):
    _check(cancelled)
    if callback:
        update = dict(totals, phase=phase)
        result = callback(update)
        if inspect.isawaitable(result):
            await result
    await asyncio.sleep(0)
    _check(cancelled)


def _peer_id(value):
    if value is None:
        return None
    return utils.get_peer_id(value)


def _public(entity):
    return bool(getattr(entity, 'username', None) or
                any(getattr(alias, 'active', False) for alias in getattr(entity, 'usernames', ()) or ()))


@dataclass
class _Source:
    peer: object
    entity: object
    own: bool
    sender: object
    sender_id: int
    migrated_to: object = None
    migrated_from: object = None
    migrated_max: int = 0


async def _source(client, peer, account):
    if isinstance(peer, T.InputPeerChannel):
        query = F.channels.GetFullChannelRequest(utils.get_input_channel(peer))
    elif isinstance(peer, T.InputPeerChat):
        query = F.messages.GetFullChatRequest(peer.chat_id)
    elif isinstance(peer, (T.InputPeerUser, T.InputPeerSelf)):
        query = F.users.GetFullUserRequest(utils.get_input_user(peer))
    else:
        raise ChatExportError('unavailable')
    result = await client(query, flood_sleep_threshold=0)
    if isinstance(query, F.users.GetFullUserRequest):
        full, entities = result.full_user, result.users
        target_id = account if isinstance(peer, T.InputPeerSelf) else _peer_id(peer)
    else:
        full, entities = result.full_chat, result.chats
        target_id = _peer_id(peer)
    entity = next((e for e in entities if _peer_id(e) == target_id), None)
    if entity is None or isinstance(entity, (T.ChannelForbidden, T.ChatForbidden, T.ChatEmpty, T.UserEmpty)):
        raise ChatExportError('access_denied')
    if (getattr(entity, 'noforwards', False) or getattr(full, 'noforwards_my_enabled', False)
            or getattr(full, 'noforwards_peer_enabled', False) or has_expiry(full)):
        raise ChatExportError('protected')
    channel = isinstance(entity, T.Channel)
    mono = getattr(entity, 'monoforum', False)
    own = bool(channel and (_public(entity) or mono or getattr(entity, 'left', False)))
    sender, sender_id = T.InputPeerSelf(), account
    if mono:
        linked = getattr(entity, 'linked_monoforum_id', None)
        if not linked:
            raise ChatExportError('access_denied')
        linked_peer = T.PeerChannel(linked)
        sender_id = _peer_id(linked_peer)
        sender = await client.get_input_entity(linked_peer)
    return _Source(peer, entity, own, sender, sender_id, getattr(entity, 'migrated_to', None),
                   getattr(full, 'migrated_from_chat_id', None), getattr(full, 'migrated_from_max_id', 0) or 0)


async def _sources(client, selected, account):
    current = await _source(client, selected, account)
    if current.migrated_to:
        newer = await _source(client, utils.get_input_peer(current.migrated_to), account)
        if newer.migrated_from and newer.migrated_from != current.entity.id:
            raise ChatExportError('history_incomplete')
        return [current, newer]
    if current.migrated_from:
        older = await _source(client, T.InputPeerChat(current.migrated_from), account)
        if older.migrated_to and older.migrated_to.channel_id != current.entity.id:
            raise ChatExportError('history_incomplete')
        return [older, current]
    return [current]


class _Takeout:
    def __init__(self, client, takeout_id):
        self.client = client
        self.id = takeout_id

    async def call(self, query, split=None, dc=None):
        if split is not None:
            query = F.InvokeWithMessagesRangeRequest(split, query)
        wrapped = F.InvokeWithTakeoutRequest(self.id, query)
        if dc is None or dc == self.client.session.dc_id:
            return await self.client(wrapped, flood_sleep_threshold=0)
        # Telethon iter_download uses _call on a borrowed sender without a takeout
        # wrapper. Use the same connection pool but wrap every upload.getFile.
        sender = await self.client._borrow_exported_sender(dc)
        try:
            return await self.client._call(sender, wrapped, flood_sleep_threshold=0)
        finally:
            await self.client._return_exported_sender(sender)


def _history(source, own, offset, limit):
    fields = dict(peer=source.peer, offset_id=offset, add_offset=0, limit=limit, max_id=0, min_id=0, hash=0)
    if own:
        return F.messages.SearchRequest(**fields, q='', filter=T.InputMessagesFilterEmpty(),
                                        min_date=None, max_date=None, from_id=source.sender)
    return F.messages.GetHistoryRequest(**fields, offset_date=None)


def _date(value):
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _permitted(message, source, own):
    if isinstance(message, T.MessageEmpty) or _peer_id(message.peer_id) != _peer_id(source.entity):
        return False
    if own:
        sender = _peer_id(message.from_id)
        if sender != source.sender_id and not (sender is None and message.out and isinstance(source.sender, T.InputPeerSelf)):
            return False
    return True


# Serialize Telegram's visible content, never transport credentials, cached payloads,
# arbitrary binary thumbnails, payment credentials, or executable markup.
def _content(obj):
    if obj is None or isinstance(obj, (str, bool, int, float)):
        return obj
    if isinstance(obj, datetime):
        return _date(obj)
    if isinstance(obj, (list, tuple)):
        return [_content(item) for item in obj if not isinstance(item, bytes)]
    result = {'type': type(obj).__name__}
    fields = ('id', 'text', 'title', 'description', 'address', 'venue_type', 'lat', 'long', 'period',
              'heading', 'proximity_notification_radius', 'first_name', 'last_name', 'phone_number',
              'user_id', 'user_ids', 'users', 'channel_id', 'chat_id', 'duration', 'currency',
              'total_amount', 'emoticon', 'value', 'question', 'answers', 'closed', 'quiz',
              'multiple_choice', 'anonymous', 'public_voters', 'poll', 'geo', 'entities', 'offset',
              'length', 'url', 'language', 'document_id', 'reply_to_msg_id', 'reply_to_top_id',
              'forum_topic', 'quote_text', 'from_name', 'from_id', 'channel_post', 'post_author',
              'date', 'topic_id', 'alt', 'mime_type', 'file_name', 'w', 'h', 'voice', 'round_message',
              'attributes', 'score', 'reason', 'video', 'peer', 'saved_from_msg_id', 'saved_from_peer',
              'number', 'ttl_period', 'flags', 'action', 'stars', 'via_bot_id', 'display_url',
              'site_name', 'author', 'webpage', 'game', 'game_id', 'story_id', 'peer_id', 'hidden',
              'results', 'count', 'reaction', 'chosen_order', 'reactions', 'reply_markup', 'rows',
              'buttons', 'caption', 'label', 'size', 'spoiler', 'live_photo', 'vcard', 'venue_id',
              'provider', 'quote_offset', 'reply_to_peer_id', 'reply_from',
              'solution', 'solution_entities', 'total_voters', 'voters', 'correct', 'chosen',
              'close_period', 'close_date', 'quantity', 'until_date', 'countries_iso2',
              'months', 'prize_description', 'winners_count', 'stars_amount', 'document_title',
              'tasks', 'list', 'others_can_append', 'others_can_complete', 'completed',
              'priority', 'completed_by', 'date_completed', 'schedule_date', 'emoji',
              'allowed_reactions', 'background_emoji_id', 'color', 'icon_emoji_id', 'icon_color')
    for key in fields:
        val = getattr(obj, key, None)
        if val is not None and not isinstance(val, bytes) and not callable(val):
            result[key] = _content(val)
    # Poll options are opaque identifiers that tie a displayed answer to its
    # vote count. No other arbitrary byte field belongs in a transcript.
    option = getattr(obj, 'option', None)
    if isinstance(option, bytes):
        result['option'] = option.hex()
    return result


def _record(message, source, names):
    sender_id = _peer_id(message.from_id)
    if sender_id is None:
        if isinstance(source.entity, T.User):
            sender_id = source.sender_id if message.out else source.entity.id
        elif getattr(message, 'post', False):
            sender_id = _peer_id(source.entity)
        elif message.out:
            sender_id = source.sender_id
    row = dict(id=message.id, source_peer=_peer_id(source.entity), date=_date(message.date),
               sender_id=sender_id, sender=names.get(sender_id, ''), text=getattr(message, 'message', '') or '')
    for name in ('edit_date', 'reply_to', 'grouped_id', 'post_author', 'fwd_from', 'action',
                 'entities', 'reactions', 'reply_markup', 'via_bot_id', 'saved_peer_id'):
        val = getattr(message, name, None)
        if val is not None:
            row[name] = _content(val)
    return row


@dataclass
class _Asset:
    item: object
    size: int
    location: object
    suffix: str
    name: str
    cached: bytes = None


def _asset(item):
    if isinstance(item, T.Document):
        name = next((attr.file_name for attr in item.attributes if isinstance(attr, T.DocumentAttributeFilename)), '')
        suffix = Path(name).suffix.lower() or mimetypes.guess_extension(item.mime_type or '') or ''
        # Active content remains a generic attachment when an HTML archive is opened locally.
        if not re.fullmatch(r'\.[a-z0-9]{1,8}', suffix) or suffix in {'.html', '.htm', '.svg', '.js', '.xml', '.xhtml'}:
            suffix = '.bin'
        return _Asset(item, item.size, T.InputDocumentFileLocation(item.id, item.access_hash,
                      item.file_reference, ''), suffix, name)
    if isinstance(item, T.Photo):
        options = []
        for thumb in item.sizes:
            if isinstance(thumb, T.PhotoSize):
                options.append((thumb.size, thumb.type, None))
            elif isinstance(thumb, T.PhotoSizeProgressive) and thumb.sizes:
                options.append((max(thumb.sizes), thumb.type, None))
            elif isinstance(thumb, T.PhotoCachedSize):
                options.append((len(thumb.bytes), thumb.type, thumb.bytes))
        if options:
            size, variant, cached = max(options, key=lambda a: a[0])
            return _Asset(item, size, T.InputPhotoFileLocation(item.id, item.access_hash,
                          item.file_reference, variant), '.jpg', '', cached)
    return None


def _items(media):
    """Files actually attached to a message. Never fetch external URLs or paid previews."""
    if isinstance(media, T.MessageMediaDocument):
        yield 'document', media.document
        if media.video_cover is not None:
            yield 'cover', media.video_cover
    elif isinstance(media, T.MessageMediaPhoto):
        yield 'photo', media.photo
        if media.video is not None:
            yield 'video', media.video
    elif isinstance(media, (T.MessageMediaWebPage, T.MessageMediaGame)):
        embedded = getattr(media, 'webpage', None) or getattr(media, 'game', None)
        for key in ('document', 'photo'):
            obj = getattr(embedded, key, None)
            if obj:
                yield key, obj
    elif isinstance(media, T.MessageMediaPoll):
        attached = getattr(media, 'attached_media', None)
        if not has_expiry(attached):
            yield from _items(attached)


def _message_files(message):
    yield from _items(getattr(message, 'media', None))
    photo = getattr(getattr(message, 'action', None), 'photo', None)
    if photo is not None:
        yield 'photo', photo


def _emojis(message):
    ids = {e.document_id for e in getattr(message, 'entities', ()) or () if isinstance(e, T.MessageEntityCustomEmoji)}
    for entry in getattr(getattr(message, 'reactions', None), 'results', ()) or ():
        if isinstance(entry.reaction, T.ReactionCustomEmoji):
            ids.add(entry.reaction.document_id)
    return sorted(ids)


class _MissingFile(Exception):
    pass


async def _download(takeout, asset, target, refresh, cancelled):
    if asset.cached is not None:
        target.write(asset.cached)
        return
    offset, dc = 0, asset.item.dc_id
    refreshed = migrated = False
    while offset < asset.size:
        _check(cancelled)
        try:
            reply = await takeout.call(F.upload.GetFileRequest(asset.location, offset, _CHUNK,
                                       cdn_supported=False), dc=dc)
        except errors.FileMigrateError as exc:
            if migrated:
                raise
            dc, migrated = exc.new_dc, True
            continue
        except errors.BadRequestError as exc:
            code = getattr(exc, 'message', '') or ''
            if isinstance(exc, (errors.FileIdInvalidError, errors.LocationInvalidError)) or code in (
                    'LOCATION_INVALID', 'LOCATION_NOT_AVAILABLE', 'VERSION_INVALID'):
                raise _MissingFile() from None
            if not isinstance(exc, (errors.FileReferenceExpiredError, errors.FileReferenceInvalidError,
                                    errors.FileReferenceEmptyError)) and not code.startswith('FILE_REFERENCE_'):
                raise
            if refreshed:
                raise _MissingFile() from None
            updated = _asset(await refresh())
            if (not updated or type(updated.item) is not type(asset.item) or updated.item.id != asset.item.id
                    or updated.size != asset.size or updated.item.file_reference == asset.item.file_reference):
                raise _MissingFile() from None
            asset, refreshed, dc = updated, True, updated.item.dc_id
            continue
        chunk = getattr(reply, 'bytes', None)
        if not chunk or len(chunk) > min(_CHUNK, asset.size - offset):
            raise _MissingFile()
        target.write(chunk)
        offset += len(chunk)
        if len(chunk) < _CHUNK and offset != asset.size:
            raise _MissingFile()
        await asyncio.sleep(0)


async def _archive_file(takeout, store, db, work, item, refresh, maximum, counts, reasons, cancelled):
    asset = _asset(item)
    if not asset:
        reasons['unavailable_media'] += 1
        return {'status': 'unavailable'}
    info = {'name': asset.name, 'bytes': asset.size, 'type': type(asset.item).__name__}
    if asset.size < 0 or asset.size > maximum:
        reasons['file_limit'] += 1
        return dict(info, status='file_limit')
    key = f'{type(asset.item).__name__.lower()}-{asset.item.id}'
    path = 'media/' + key + asset.suffix
    saved = db.execute('SELECT path FROM files WHERE id=?', (key,)).fetchone()
    if saved:
        return dict(info, path=saved[0], status='saved')
    tmp = work / 'attachment.tmp'
    try:
        with tmp.open('wb') as out:
            await _download(takeout, asset, out, refresh, cancelled)
        # Copy into the archive in bounded pieces so cancellation is also responsive
        # for a large file on local storage.
        with tmp.open('rb') as src, store.open(path, 'w', force_zip64=True) as dst:
            while chunk := src.read(_CHUNK):
                _check(cancelled)
                dst.write(chunk)
                await asyncio.sleep(0)
        db.execute('INSERT INTO files VALUES (?,?)', (key, path))
        counts['files'] += 1
        counts['bytes'] += asset.size
        return dict(info, path=path, status='saved')
    except _MissingFile:
        reasons['unavailable_media'] += 1
        return dict(info, status='unavailable')
    finally:
        tmp.unlink(missing_ok=True)


def _hidden(message):
    media = getattr(message, 'media', None)
    if has_expiry(message) or has_expiry(getattr(media, 'attached_media', None)):
        return 'expiring'
    if getattr(message, 'noforwards', False):
        return 'protected'
    return None


async def _with_media(row, message, source, split, own, takeout, store, db, work, maximum, counts, reasons, cancelled):
    media = getattr(message, 'media', None)
    if media is not None:
        row['media'] = _content(media)
    items = list(_message_files(message))
    if items:
        row.setdefault('media', {})['files'] = {key: _content(item) for key, item in items}
    if isinstance(media, (T.MessageMediaPaidMedia, T.MessageMediaStory, T.MessageMediaUnsupported)):
        row['media']['status'] = 'reference_only'
        if maximum is not None:
            reasons['reference_only'] += 1
    if maximum is None:
        return

    async def refresh(kind):
        refs = [T.InputMessageID(message.id)]
        if isinstance(source.peer, T.InputPeerChannel):
            query = F.channels.GetMessagesRequest(utils.get_input_channel(source.peer), refs)
        else:
            query = F.messages.GetMessagesRequest(refs)
        response = await takeout.call(query, None if isinstance(source.peer, T.InputPeerChannel) else split)
        for msg in response.messages:
            if msg.id == message.id and _permitted(msg, source, own) and not _hidden(msg):
                return dict(_message_files(msg)).get(kind)
        # Removal or a privacy change after reading the page invalidates the
        # cached text, too. Abort the archive instead of publishing stale data.
        raise ChatExportError('history_incomplete')

    async def save(obj, retry):
        return await _archive_file(takeout, store, db, work, obj, retry, maximum, counts, reasons, cancelled)

    for index, (kind, item) in enumerate(items):
        async def refresh_item(kind=kind):
            return await refresh(kind)
        attachment = await save(item, refresh_item)
        if index == 0:
            row['attachment'] = attachment
        else:
            row.setdefault('additional_files', []).append(attachment)

    emoji_ids = _emojis(message)
    for i in range(0, len(emoji_ids), 100):
        batch = emoji_ids[i:i + 100]
        query = F.messages.GetCustomEmojiDocumentsRequest(batch)
        try:
            docs = {d.id: d for d in await takeout.call(query)}
        except (errors.DocumentInvalidError, errors.EmoticonInvalidError):
            docs = {}
        for ident in batch:
            async def refresh_emoji(ident=ident):
                found = await takeout.call(F.messages.GetCustomEmojiDocumentsRequest([ident]))
                return next((d for d in found if d.id == ident), None)
            attachment = await save(docs.get(ident), refresh_emoji)
            row.setdefault('custom_emoji', []).append(dict(attachment, document_id=ident))


def _dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def _html_message(row):
    header = ' · '.join(escape(str(x)) for x in (row['sender'] or row['sender_id'], row['date']) if x is not None)
    items = [f'<article><header>{header}</header><p>{escape(row["text"])}</p>']
    details = {k: v for k, v in row.items() if k not in ('id', 'source_peer', 'date', 'sender', 'sender_id',
                                                          'text', 'attachment', 'additional_files', 'custom_emoji')}
    if details:
        items.append('<details><summary>⋯</summary><pre>' + escape(json.dumps(details, ensure_ascii=False, indent=2)) + '</pre></details>')
    attachments = ([row['attachment']] if 'attachment' in row else []) + row.get('additional_files', []) + row.get('custom_emoji', [])
    for item in attachments:
        label = escape(item.get('name') or item.get('path') or item['status'])
        if 'path' in item:
            items.append(f'<a download href="{escape(item["path"], quote=True)}">{label}</a> ')
        else:
            items.append(f'<span>{label} ({escape(item["status"])})</span> ')
    items.append('</article>\n')
    return ''.join(items)


async def _render(store, db, fmt, metadata, cancelled):
    if fmt == 'both':  # 3.5.1: index.html and messages.json in the same ZIP, one media copy.
        for single in ('html', 'json'):
            await _render(store, db, single, metadata, cancelled)
        return
    name = 'index.html' if fmt == 'html' else 'messages.json'
    member = ZipInfo(name)
    member.compress_type = ZIP_DEFLATED
    with store.open(member, 'w', force_zip64=True) as output:
        if fmt == 'html':
            title = escape(metadata['chat']['title'])
            output.write(('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" '
                          'content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" '
                          'content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
                          f'<title>{title}</title><style>body{{max-width:68ch;margin:2em auto;padding:0 1em;'
                          'font:1em/1.5 system-ui,sans-serif}article{padding:1em 0;border-top:1px solid #888}'
                          'p,pre{white-space:pre-wrap;overflow-wrap:anywhere}header{font-weight:bold}</style>'
                          f'</head><body><main><h1>{title}</h1>').encode())
        else:
            output.write((_dumps(metadata)[:-1] + ',"messages":[').encode())
        for index, (payload,) in enumerate(db.execute('SELECT payload FROM messages ORDER BY date,seq,id')):
            if index % 64 == 0:
                _check(cancelled)
                await asyncio.sleep(0)
            if fmt == 'html':
                output.write(_html_message(json.loads(payload)).encode())
            else:
                if index:
                    output.write(b',')
                output.write(payload.encode())
        output.write(b'</main></body></html>\n' if fmt == 'html' else b']}\n')


async def _collect(takeout, sources, ranges, work, fmt, maximum, own, progress, cancelled):
    counts = dict(format=fmt, scope='own' if own else 'all', messages=0, files=0, bytes=0, skipped=0)
    reasons = Counter()
    archive = work / 'export.zip'
    with closing(sqlite3.connect(work / 'messages.sqlite')) as db, ZipFile(archive, 'w', ZIP_STORED) as store:
        archive.chmod(0o600)
        db.execute('CREATE TABLE messages (seq INTEGER,id INTEGER,date TEXT,payload TEXT,PRIMARY KEY(seq,id))')
        db.execute('CREATE INDEX chronology ON messages (date,seq,id)')
        db.execute('CREATE TABLE files (id TEXT PRIMARY KEY,path TEXT)')
        db.execute('CREATE TABLE hidden (seq INTEGER,id INTEGER,PRIMARY KEY(seq,id))')
        for seq, source in enumerate(sources):
            for split in ranges:
                await _progress(progress, 'messages', counts, cancelled)
                probe = await _page(takeout, source, own, split, 0, 1)
                if not probe.messages or all(isinstance(m, T.MessageEmpty) for m in probe.messages):
                    continue
                offset = 0
                while True:
                    _check(cancelled)
                    page = await _page(takeout, source, own, split, offset, 100)
                    if not page.messages:
                        break
                    ids = [m.id for m in page.messages if m.id > 0]
                    if not ids or (offset and min(ids) >= offset):
                        raise ChatExportError('history_incomplete')
                    names = {_peer_id(e): utils.get_display_name(e) for e in [*page.users, *page.chats]}
                    for msg in page.messages:
                        _check(cancelled)
                        if not _permitted(msg, source, own):
                            continue
                        if len(sources) == 2 and seq == 0 and sources[1].migrated_max and msg.id > sources[1].migrated_max:
                            continue
                        key = (seq, msg.id)
                        saved = db.execute('SELECT 1 FROM messages WHERE seq=? AND id=?', key).fetchone()
                        hidden = _hidden(msg)
                        if hidden:
                            if saved:
                                raise ChatExportError('history_incomplete')
                            inserted = db.execute('INSERT OR IGNORE INTO hidden VALUES (?,?)', key)
                            reasons[hidden] += inserted.rowcount
                            continue
                        if saved or db.execute('SELECT 1 FROM hidden WHERE seq=? AND id=?', key).fetchone():
                            continue
                        row = _record(msg, source, names)
                        if maximum is not None and (any(_message_files(msg)) or _emojis(msg)):
                            await _progress(progress, 'media', counts, cancelled)
                        await _with_media(row, msg, source, split, own, takeout, store, db, work,
                                          maximum, counts, reasons, cancelled)
                        db.execute('INSERT INTO messages VALUES (?,?,?,?)', (seq, msg.id, row['date'], _dumps(row)))
                        counts['messages'] += 1
                    offset = min(ids)
                    counts['skipped'] = sum(reasons.values())
                    db.commit()
                    await _progress(progress, 'messages', counts, cancelled)
        counts['skipped_reasons'] = dict(reasons)
        chat = dict(id=_peer_id(sources[-1].entity), title=utils.get_display_name(sources[-1].entity))
        await _progress(progress, 'finalizing', counts, cancelled)
        await _render(store, db, fmt, dict(version=1, chat=chat, scope=counts['scope'],
                                           skipped_reasons=dict(reasons)), cancelled)
    return counts, archive


async def _page(takeout, source, own, split, offset, limit):
    try:
        return await takeout.call(_history(source, own, offset, limit), split)
    except errors.ChannelPrivateError:
        if own:
            raise
        raise _OwnOnly() from None


async def _account(client):
    users = await client(F.users.GetUsersRequest([T.InputUserSelf()]), flood_sleep_threshold=0)
    if not users or not isinstance(users[0], T.User) or not users[0].is_self or users[0].bot:
        raise ChatExportError('account_changed')
    return users[0].id


def _publish(archive, destination, overwrite):
    if overwrite:
        os.replace(archive, destination)
        return
    if os.name == 'nt':
        os.rename(archive, destination)  # On Windows rename never replaces.
        return
    try:
        # Atomic no-clobber, even if another task created the file after the Save
        # dialog. Some external drives have no hard links (e.g. exFAT).
        os.link(archive, destination)
        return
    except OSError as exc:
        if exc.errno not in (errno.ENOTSUP, errno.EPERM, errno.EACCES, errno.ENOSYS):
            raise
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(archive), os.fsencode(destination)
    if hasattr(libc, 'renamex_np'):              # Darwin RENAME_EXCL
        rc = libc.renamex_np(src, dst, 4)
    elif hasattr(libc, 'renameat2'):             # Linux RENAME_NOREPLACE
        rc = libc.renameat2(-100, src, -100, dst, 1)
    else:
        raise OSError(errno.ENOTSUP, 'atomic exclusive rename is unavailable')
    if rc:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


async def _export(client, peer, destination, fmt, maximum, progress, cancelled, overwrite):
    await _progress(progress, 'preparing', dict(format=fmt, messages=0, files=0, bytes=0, skipped=0), cancelled)
    account = await _account(client)
    with _LOCK:
        if account in _ACTIVE or getattr(client.session, 'takeout_id', None):
            raise ChatExportError('busy')
        _ACTIVE.add(account)
    takeout = None
    try:
        # Resolve all access hashes in this account. Never trust an input peer's
        # access_hash supplied by another account or a stale UI selection.
        key = 'me' if isinstance(peer, (T.InputPeerSelf, T.InputUserSelf)) else peer
        try:
            if not isinstance(key, (int, str)):
                key = _peer_id(key)
            selected = await client.get_input_entity(key)
        except (ValueError, TypeError):
            raise ChatExportError('unavailable') from None
        sources = await _sources(client, selected, account)
        flags = {}
        for source in sources:
            if isinstance(source.entity, T.User):
                flags['message_users'] = True
            elif isinstance(source.entity, T.Chat):
                flags.update(message_chats=True, message_megagroups=True)
            elif source.entity.broadcast:
                flags['message_channels'] = True
            else:
                flags['message_megagroups'] = True
        if maximum is not None:
            flags.update(files=True, file_max_size=maximum)
        _check(cancelled)
        session = await client(F.account.InitTakeoutSessionRequest(**flags), flood_sleep_threshold=0)
        takeout = _Takeout(client, session.id)
        ranges = await takeout.call(F.messages.GetSplitRangesRequest())
        if not ranges:
            raise ChatExportError('history_incomplete')
        own = any(s.own for s in sources)
        while True:
            _check(cancelled)
            with tempfile.TemporaryDirectory(prefix='.telegraph-export-', dir=destination.parent) as tmp:
                try:
                    totals, archive = await _collect(takeout, sources, ranges, Path(tmp), fmt, maximum, own, progress, cancelled)
                    if await _account(client) != account:
                        raise ChatExportError('account_changed')
                    latest = await _sources(client, selected, account)
                    if [(_peer_id(s.entity), s.sender_id, s.migrated_max) for s in latest] != [
                            (_peer_id(s.entity), s.sender_id, s.migrated_max) for s in sources]:
                        raise ChatExportError('history_incomplete')
                    if not own and any(s.own for s in latest):
                        raise _OwnOnly()
                except _OwnOnly:
                    if own:
                        raise ChatExportError('access_denied') from None
                    own = True
                    continue
                _check(cancelled)
                if not await takeout.call(F.account.FinishTakeoutSessionRequest(success=True)):
                    raise ChatExportError('telegram_error')
                takeout = None
                _check(cancelled)
                _publish(archive, destination, overwrite)
                return dict(totals, path=str(destination))
    finally:
        try:
            if takeout is not None:
                try:
                    await asyncio.wait_for(takeout.call(F.account.FinishTakeoutSessionRequest()), timeout=5)
                except (Exception, asyncio.CancelledError):
                    pass
        finally:
            with _LOCK:
                _ACTIVE.discard(account)


FORMATS = ('html', 'json', 'both')


async def export_chat(client, peer, destination, *, format='html', include_media=False,
                      max_file_bytes=20 * 1024 * 1024, progress=None, cancelled=None, overwrite=False):
    """Write one complete offline ZIP to a local path. No Telegram session is persisted.

    include_media with a positive max_file_bytes enables file downloads; zero disables
    them. progress(snapshot) may be async. cancelled() is a synchronous predicate;
    cancellation raises asyncio.CancelledError and preserves any existing destination.
    """
    if (format not in FORMATS or type(include_media) is not bool or type(overwrite) is not bool or
            type(max_file_bytes) is not int or not 0 <= max_file_bytes < 2**63 or
            (progress is not None and not callable(progress)) or (cancelled is not None and not callable(cancelled))):
        raise ChatExportError('invalid_options')
    if is_secret_peer(peer) or type(peer).__name__.startswith(('EncryptedChat', 'InputEncryptedChat')):
        raise ChatExportError('protected')
    if isinstance(peer, bool) or peer is None:
        raise ChatExportError('invalid_options')
    if not isinstance(destination, (str, os.PathLike)) or not isinstance(os.fspath(destination), str) or not os.fspath(destination):
        raise ChatExportError('invalid_options')
    try:
        path = Path(destination).absolute()
        if path.is_dir() or not path.parent.is_dir():
            raise ChatExportError('invalid_options')
        if not overwrite and os.path.lexists(path):
            raise ChatExportError('destination_exists')
        maximum = max_file_bytes if include_media and max_file_bytes else None
        return await _export(client, peer, path, format, maximum, progress, cancelled, overwrite)
    except errors.TakeoutInitDelayError as exc:
        raise ChatExportError('takeout_delay', exc.seconds) from None
    except errors.FloodWaitError as exc:
        raise ChatExportError('flood_wait', exc.seconds) from None
    except (errors.ChannelPrivateError, errors.ChatAdminRequiredError, errors.UserPrivacyRestrictedError):
        raise ChatExportError('access_denied') from None
    except (errors.PeerIdInvalidError, errors.ChannelInvalidError, errors.UserIdInvalidError):
        raise ChatExportError('unavailable') from None
    except errors.TakeoutInvalidError:
        raise ChatExportError('unavailable') from None
    except errors.RPCError:
        raise ChatExportError('telegram_error') from None
    except FileExistsError:
        raise ChatExportError('destination_exists') from None
    except (sqlite3.Error, OSError):
        raise ChatExportError('io_error') from None
