"""Telegram layer 237 feed settings and actions. No account data is stored globally."""
import asyncio
import re
import time
from collections import OrderedDict

from telethon import functions, helpers, types, utils

from .news_feed import _read, _position, _cursor, _order

feed = getattr(functions, 'feed', None)
_LANGUAGE = re.compile(r'[a-zA-Z]{2,3}(?:[-_][a-zA-Z0-9]{2,8})*')
_SOURCE = {'folder_ids', 'include_archived'}
_TRANSLATION = {'translate_to', 'skip_languages'}


def settings_json(value):
    return dict(section='added' if value.open_added else 'for_you', expanded=bool(value.expanded_view),
                translate_to=value.for_you_translate_to_lang or '',
                skip_languages=list(value.for_you_do_not_translate_langs or ()),
                include_archived=not value.exclude_archive, folder_ids=list(value.filter_ids))


def _ids(values):
    if not isinstance(values, list) or not all(type(v) is int and 0 < v < 2 ** 31 for v in values):
        raise ValueError('Invalid news selection')
    return list(dict.fromkeys(values))


def change_request(settings, changes):
    """Build just one mutation. Passing empty vectors explicitly clears folders or exceptions."""
    if not isinstance(changes, dict) or not changes:
        raise ValueError('Invalid news settings')
    keys = set(changes)
    if keys == {'section'} and changes['section'] in ('added', 'for_you'):
        return feed.SetSelectedTabRequest(changes['section'] == 'added')
    if keys == {'expanded'} and type(changes['expanded']) is bool:
        return feed.SetExpandedViewRequest(changes['expanded'])
    if keys == {'selected'}:
        return feed.SetInterestCategoriesRequest(_ids(changes['selected']))
    if keys <= _SOURCE:
        archived = changes.get('include_archived', settings['include_archived'])
        if type(archived) is not bool:
            raise ValueError('Invalid news sources')
        folders = _ids(changes['folder_ids']) if 'folder_ids' in changes else None
        sources = types.FeedSourcesSettings(exclude_archive=not archived, filter_ids=folders)
        # Telegram saves the new source filter as part of this read and returns canonical settings.
        return feed.GetFeedRequest(filter_id=0, settings=sources, add_offset=0, limit=1, hash=0)
    if keys <= _TRANSLATION:
        language = changes.get('translate_to', settings['translate_to'])
        exceptions = changes.get('skip_languages', [])
        if (not isinstance(language, str) or language and not _LANGUAGE.fullmatch(language)
                or not isinstance(exceptions, list)
                or not all(isinstance(s, str) and _LANGUAGE.fullmatch(s) for s in exceptions)):
            raise ValueError('Invalid news language')
        excluded = list(dict.fromkeys(exceptions)) if 'skip_languages' in changes else None
        return feed.SetForYouSettingsRequest(translate_to_lang=language or None, do_not_translate_langs=excluded)
    raise ValueError('Invalid news settings')


async def news_interests(client):
    result = await _read(client, feed.GetInterestCategoriesRequest(hash=0))
    return dict(categories=[dict(id=item.id, title=item.title, emoji=item.emoji or '',
                                 emoji_id=str(item.emoji_document_id or '')) for item in result.categories],
                selected=list(result.selected))


async def hidden_channels(client, offset, query):
    if not isinstance(offset, str) or len(offset) > 1024 or not isinstance(query, str) or len(query) > 512:
        raise ValueError('Invalid news search')
    result = await _read(client, feed.GetHiddenChannelsRequest(offset=offset, limit=50, query=query.strip() or None))
    channels = {c.id: c.title for c in result.chats if isinstance(c, (types.Channel, types.ChannelForbidden))}
    return dict(channels=[dict(peer=utils.get_peer_id(item.peer), channel=channels.get(item.peer.channel_id, ''))
                          for item in result.items if isinstance(item.peer, types.PeerChannel)],
                next=result.next_offset or '')


class NewsActions:
    """Retain just enough information to identify a visible post and its recommendation."""
    def __init__(self, client):
        self.client = client
        self.posts = OrderedDict()
        self.latest = None
        self.lock = asyncio.Lock()

    def register(self, section, rows, metadata, query=''):
        highest = metadata.get('highest')
        if highest and section == 'added':
            self._remember_position(_position(highest.date, highest.peer, highest.id))
        for row in rows:
            if not row.get('peer') or not row.get('id'):
                continue
            key = row['peer'], row['id']
            if section == 'added' and row.get('date'):
                self._remember_position([row['date'], utils.resolve_id(row['peer'])[0], row['id']])
            index = (section, *key)
            if not metadata and index in self.posts:
                continue  # A cache read must not erase the server's recommendation id.
            rank = metadata.get('ranks', {}).get(key)
            recommendation = metadata.get('recommendation') if rank else None
            self.posts[index] = ('search' if query else 'feed' if section == 'for_you' else 'added',
                                 recommendation, rank, row.get('media', ''))
            self.posts.move_to_end(index)
            if len(self.posts) > 2048:
                self.posts.popitem(last=False)

    def _remember_position(self, value):
        if value and (self.latest is None or _order(value) > _order(self.latest)):
            self.latest = value

    async def read_all(self, check):
        # Ask for the actual head even if only an older cached page is currently on screen.
        head = await _read(self.client, feed.GetFeedRequest(filter_id=0, add_offset=0, limit=1, hash=0))
        highest = getattr(head, 'max_position', None)
        if highest:
            self._remember_position(_position(highest.date, highest.peer, highest.id))
        for message in getattr(head, 'messages', ()):
            if isinstance(message, types.Message):
                self._remember_position(_position(message.date, message.peer_id, message.id))
        if self.latest:
            check()
            await self.client(feed.ReadFeedRequest(filter_id=0, max_position=_cursor(self.latest)))

    async def act(self, section, action, peer, ident, *, check=lambda: None):
        if section not in ('added', 'for_you') or type(peer) is not int or type(ident) is not int:
            raise ValueError('Invalid news action')
        if action == 'read_all':
            return await self.read_all(check)
        if utils.resolve_id(peer)[1] is not types.PeerChannel:
            raise ValueError('Invalid news channel')
        if action in ('hide_channel', 'show_channel'):
            channel = utils.get_input_channel(await self.client.get_input_entity(peer))
            check()
            if not await self.client(feed.SetChannelHiddenRequest(channel, hidden=action == 'hide_channel')):
                raise ValueError('News unavailable')
            return
        meta = self.posts.get((section, peer, ident))
        if not meta or action not in ('more', 'less', 'open_post', 'open_channel', 'open_media', 'forward'):
            raise ValueError('Invalid news action')
        entity = await self.client.get_input_entity(peer)
        if action in ('more', 'less'):
            # Desktop's FeedEvents::push sends ratings separately and in order, never twice.
            request = feed.LikePostRequest if action == 'more' else feed.DislikePostRequest
            async with self.lock:
                check()
                if not await self.client(request(entity, ident)):
                    raise ValueError('News unavailable')
            return
        surface, recommendation, rank, media = meta
        kind = None
        if action == 'open_media':
            kind = 'photo' if media == 'photo' else 'video' if media.startswith('video/') else 'document'
        event = types.InputFeedEvent(entity, ident, action, surface, recommendation_id=recommendation or None,
                                     recommendation_rank=rank if recommendation else None,
                                     recommendation_role='card' if section == 'for_you' else None, kind=kind,
                                     event_time=int(time.time()), random_id=helpers.generate_random_long())
        check()
        await self.client(functions.messages.ReportFeedEventsRequest([event]))
