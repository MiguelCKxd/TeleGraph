"""Read the two Telegram news feeds on demand, using the caller's account."""
import asyncio
import weakref
from datetime import datetime, timezone
from urllib.parse import urlsplit

from telethon import errors, functions, helpers, types, utils

from .flood_control import FLOOD_ERRORS, FloodGate, wait_seconds

# Clients are created with request_retries=1 and flood_sleep_threshold=0, so a
# single server hiccup, a reconnect after the app resumes or a short FLOOD_WAIT
# used to fail the whole page. Feed reads are idempotent: retry them briefly.
ATTEMPTS = 3
ATTEMPT_TIMEOUT = 10
SHORT_FLOOD = 8
TRANSIENT = (errors.ServerError, errors.TimedOutError, ConnectionError, OSError, asyncio.TimeoutError)
# One FLOOD_WAIT gate per account client and per kind of request: Telegram limits each method on its own, and a
# long wait on sponsored posts or translation must not turn away the feed itself.
_GATES = weakref.WeakKeyDictionary()


def _gate(client, kind=None):
    try:
        gates = _GATES.setdefault(client, {})
    except TypeError:
        return FloodGate()
    return gates.setdefault(kind, FloodGate())


async def _read(client, request, *, attempts=ATTEMPTS):
    shared = _gate(client, type(request))
    for attempt in range(attempts):
        await shared.passage(SHORT_FLOOD)
        try:
            return await asyncio.wait_for(client(request, flood_sleep_threshold=0), ATTEMPT_TIMEOUT)
        except FLOOD_ERRORS as exc:
            seconds = wait_seconds(exc)
            shared.hold(seconds)
            if attempt == attempts - 1 or seconds > SHORT_FLOOD:
                raise
        except TRANSIENT:
            if attempt == attempts - 1:
                raise
            await asyncio.sleep(.5 * (attempt + 1))


async def _sponsored(client, feed, section):
    """Sponsored posts for the first page. A failure here never hides the posts."""
    try:
        ads = await _read(client, feed.GetSponsoredMessagesRequest(for_you=section == 'for_you'), attempts=2)
    except (errors.RPCError, *TRANSIENT):
        return [], {}
    sponsored = []
    for ad in getattr(ads, 'messages', ()):
        sponsored.append({'title':ad.title, 'text':ad.message, 'url':ad.url, 'button':ad.button_text,
                          'recommended':bool(ad.recommended),
                          'id':ad.random_id.hex(), 'info':ad.sponsor_info or '',
                          'additional_info':ad.additional_info or ''})
    policy = {key:getattr(ads, key, None) for key in ('posts_between', 'first_after_posts', 'start_delay', 'between_delay')}
    return sponsored, policy


def _position(date, peer, ident):
    if not isinstance(peer, types.PeerChannel) or not date or not ident:
        return None
    return [int(date.timestamp()), peer.channel_id, ident]


def _order(position):
    # Within one second Telegram treats the smaller channel id as the newer item.
    date, channel, msg_id = position
    return date, -channel, msg_id


def _cursor(values):
    if (not isinstance(values, (list, tuple)) or len(values) != 3
            or any(type(n) is not int or n <= 0 for n in values)
            or values[0] > 2147483647 or values[1] >= 2**53 or values[2] > 2147483647):
        raise ValueError('Invalid news position')
    date, channel, msg_id = values
    return types.FeedPosition(datetime.fromtimestamp(date, timezone.utc), types.PeerChannel(channel), msg_id)


def _posts(messages, chats, embedded_previews=False):
    rows, seen = [], set()
    for message in messages:
        peer = getattr(message, 'peer_id', None)
        if not isinstance(peer, types.PeerChannel) or not isinstance(message, types.Message) or message.id <= 0:
            continue
        key = (peer.channel_id, message.id)
        if key in seen:
            continue
        seen.add(key)
        channel = chats.get(peer.channel_id)
        media = getattr(message, 'media', None)
        kind = ''
        if isinstance(media, types.MessageMediaPhoto):
            kind = 'photo'
        elif isinstance(media, types.MessageMediaDocument):
            kind = getattr(media.document, 'mime_type', '') or 'file'
        elif media and not isinstance(media, types.MessageMediaEmpty):
            kind = 'attachment'
        # Entity offsets count UTF-16 units. Conceal text spoilers before a
        # row leaves the account's client, including on companion displays.
        text = message.message or ''
        spoilers = [entity for entity in message.entities or () if isinstance(entity, types.MessageEntitySpoiler)]
        if spoilers:
            units = list(helpers.add_surrogate(text))
            for entity in spoilers:
                start = max(0, entity.offset)
                end = min(len(units), entity.offset + entity.length)
                if start < end:
                    units[start:end] = ['•'] * (end - start)
            text = helpers.del_surrogate(''.join(units))
        shareable = bool(channel and channel.broadcast and not channel.min and not channel.noforwards
                         and not message.noforwards and not message.ttl_period and not spoilers
                         and not getattr(media, 'ttl_seconds', None) and not getattr(media, 'spoiler', False)
                         and not isinstance(media, types.MessageMediaPaidMedia))
        rows.append({'peer':utils.get_peer_id(peer), 'id':message.id,
                     'channel':getattr(channel, 'title', '') or '',
                     'text':text, 'media':kind, 'can_share':bool(shareable and text),
                     'preview_safe':shareable and isinstance(media, (types.MessageMediaPhoto, types.MessageMediaDocument)),
                     'date':int(message.date.timestamp())})
        row = rows[-1]
        row.update(views=message.views or 0, protected=not shareable, duration=0)
        if embedded_previews:
            # Feed recommendations need not belong to the dialog list. Carry
            # just the channel name palette, never its unrelated profile colour.
            name = getattr(channel, 'color', None)
            ident = getattr(name, 'color', None)
            if type(ident) is int and ident >= 0:
                row['color'] = ident
            elif type(getattr(name, 'accent_color', None)) is int:
                light = name.accent_color
                dark = getattr(name, 'dark_accent_color', None)
                row['peer_style'] = {'light': ['#%06x' % (light & 0xFFFFFF)],
                                     'dark': ['#%06x' % ((dark if type(dark) is int else light) & 0xFFFFFF)]}
        if shareable and isinstance(media, types.MessageMediaDocument):
            video = next((a for a in getattr(media.document, 'attributes', ())
                          if isinstance(a, types.DocumentAttributeVideo)), None)
            if video:
                row['duration'] = max(0, int(video.duration))
        if shareable and isinstance(media, types.MessageMediaWebPage):
            link = getattr(media, 'webpage', None)
            if isinstance(link, types.WebPage):
                try:
                    parsed = urlsplit(link.url)
                    if parsed.scheme in ('http', 'https') and parsed.hostname and not parsed.username:
                        row.update(url=link.url, link_title=link.title or link.site_name or parsed.hostname,
                                   link_description=link.description or '')
                except ValueError:
                    pass  # A malformed preview URL must not break the rest of the feed.
        # Telegram's per-platform restrictions of the post or its channel, as
        # [platform, reason, text]. Only a store build that must honour them reads this.
        restrictions = [[reason.platform, reason.reason, reason.text] for item in (message, channel)
                        for reason in getattr(item, 'restriction_reason', None) or ()]
        if restrictions:
            rows[-1]['restrictions'] = restrictions
        if embedded_previews and rows[-1]['preview_safe']:
            source = getattr(media, 'photo', None) or getattr(media, 'document', None)
            sizes = getattr(source, 'sizes', None) or getattr(source, 'thumbs', None) or ()
            preview = next((s for s in sizes if isinstance(s, types.PhotoStrippedSize)
                            and 3 < len(s.bytes) <= 4096 and s.bytes[0] == 1), None)
            if preview:
                rows[-1]['thumbnail'] = utils.stripped_photo_to_jpg(preview.bytes)
    return rows


def _for_you(feed, limit, query, refresh):
    if not refresh:
        return feed.GetForYouRequest(limit=limit, query=query or None)
    # Pinned Telethon 2b1417ea has the right layer and constructor but lacks bit 1.
    # Telegram Desktop, mtproto/scheme/api.tl: feed.getForYou#33b8e5eb, refresh:flags.1?true.
    try:
        return feed.GetForYouRequest(limit=limit, query=query or None, refresh=True)
    except TypeError:
        class RefreshForYou(feed.GetForYouRequest):
            refresh = True

            def _bytes(self):
                raw = super()._bytes()
                if self.CONSTRUCTOR_ID != 0x33b8e5eb:
                    raise ValueError('Unsupported feed refresh')
                return raw[:4] + bytes([raw[4] | 2]) + raw[5:]

        return RefreshForYou(limit=limit, query=query or None)


async def news_page(client, section, cursor=None, limit=20, first=True, *, embedded_previews=False,
                    refresh=False, query='', metadata=None, sponsored_timeout=None, keep=None):
    """Return one page. No subscription changes, read receipts, timers or local histories."""
    if section not in ('added', 'for_you') or type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError('Invalid news page')
    feed = getattr(functions, 'feed', None)
    if feed is None:
        return {'status':'unsupported'}
    if section == 'for_you' and cursor is not None:
        raise ValueError('For You has no cursor')
    if type(refresh) is not bool or not isinstance(query, str) or len(query) > 512:
        raise ValueError('Invalid news search')
    query = query.strip() if section == 'for_you' else ''
    position = None if cursor is None else _cursor(cursor)
    ranks, interests_at, rank = {}, -1, 0
    # The feed and its sponsored posts are independent reads: ask for both at once.
    ads_task = asyncio.ensure_future(_sponsored(client, feed, section)) if first and not query else None
    try:
        if section == 'added':
            result = await _read(client, feed.GetFeedRequest(filter_id=0, add_offset=0, limit=limit,
                                                             hash=0, offset_position=position))
            messages = getattr(result, 'messages', ())
            next_pos = getattr(result, 'min_position', None)
            next_cursor = _position(next_pos.date, next_pos.peer, next_pos.id) if next_pos else None
            positions = [_position(m.date, m.peer_id, m.id) for m in messages if isinstance(m, types.Message)]
            oldest = min((value for value in positions if value), key=_order, default=None)
            if oldest is not None and (next_cursor is None or _order(next_cursor) > _order(oldest)):
                next_cursor = oldest
            more = bool(messages and next_cursor and (cursor is None or _order(next_cursor) < _order(cursor)))
        else:
            result = await _read(client, _for_you(feed, limit, query, refresh))
            messages = []
            for item in result.items:
                if isinstance(item, types.FeedItemInterestCategories):
                    if interests_at == -1:
                        interests_at = len(ranks)
                    continue
                rank += 1
                items = [item.message] if isinstance(item, types.FeedItemMessage) else getattr(item, 'messages', ())
                for message in items:
                    if isinstance(message, types.Message) and isinstance(message.peer_id, types.PeerChannel):
                        ranks.setdefault((utils.get_peer_id(message.peer_id), message.id), rank)
                        messages.append(message)
            next_cursor, more = None, bool(result.items and (not query or messages))
        sponsored, ad_policy = [], {}
        if ads_task is not None:
            # A slow companion request must not consume the watch's entire response budget.
            done, _ = await asyncio.wait({ads_task}, timeout=sponsored_timeout)
            if done and not ads_task.cancelled() and ads_task.exception() is None:
                sponsored, ad_policy = ads_task.result()
    except errors.RPCError as exc:
        if isinstance(exc, errors.PremiumAccountRequiredError):
            return {'status':'premium_required'}
        if not isinstance(exc, FLOOD_ERRORS) and exc.code in (403, 400) and (
                exc.code == 403 or getattr(exc, 'message', '') == 'METHOD_INVALID'):
            return {'status':'unavailable'}
        raise
    finally:
        if ads_task is not None:
            if not ads_task.done():
                ads_task.cancel()
            await asyncio.gather(ads_task, return_exceptions=True)
    channels = {c.id:c for c in getattr(result, 'chats', ()) if isinstance(c, types.Channel)}
    rows = _posts(messages, channels, embedded_previews)
    # 5.0.1: the caller may keep Telegram's own messages, so a post's picture is not asked for again by id.
    if keep is not None:
        keep.extend(m for m in messages if getattr(m, 'media', None) is not None)
    # Recommendation ids are signed 64-bit and never need to leave this account's client.
    if metadata is not None:
        metadata.update(ranks=ranks, recommendation=getattr(result, 'recommendation_id', None),
                        highest=getattr(result, 'max_position', None))
    if section == 'added':
        read = getattr(result, 'read_max_position', None)
        mark = _position(read.date, read.peer, read.id) if read else None
        for row in rows:
            peer, _ = utils.resolve_id(row['peer'])
            row['unread'] = mark is not None and _order([row['date'], peer, row['id']]) > _order(mark)
    page = {'status':'ok', 'rows':rows, 'cursor':next_cursor if more else None, 'more':more,
            'sponsored':sponsored, 'ad_policy':ad_policy}
    if interests_at >= 0:
        page['interests_at'] = interests_at
    return page


async def news_ad_event(client, ad_id, clicked=False):
    """Report a displayed or opened ad. Callers retain the IDs for their open account."""
    if not isinstance(ad_id, str) or not 0 < len(ad_id) <= 512 or len(ad_id) % 2:
        raise ValueError('Invalid sponsored message')
    token = bytes.fromhex(ad_id)
    if token.hex() != ad_id:
        raise ValueError('Invalid sponsored message')
    request = functions.messages.ClickSponsoredMessageRequest if clicked else functions.messages.ViewSponsoredMessageRequest
    return await client(request(random_id=token))
