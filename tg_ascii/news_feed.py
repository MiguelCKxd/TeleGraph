"""Read the two Telegram news feeds on demand, using the caller's account."""
from datetime import datetime, timezone

from telethon import errors, functions, helpers, types, utils


def _position(date, peer, ident):
    if not isinstance(peer, types.PeerChannel) or not date or not ident:
        return None
    return [int(date.timestamp()), peer.channel_id, ident]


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
        if embedded_previews and rows[-1]['preview_safe']:
            source = getattr(media, 'photo', None) or getattr(media, 'document', None)
            sizes = getattr(source, 'sizes', None) or getattr(source, 'thumbs', None) or ()
            preview = next((s for s in sizes if isinstance(s, types.PhotoStrippedSize)
                            and 3 < len(s.bytes) <= 4096 and s.bytes[0] == 1), None)
            if preview:
                rows[-1]['thumbnail'] = utils.stripped_photo_to_jpg(preview.bytes)
    return rows


async def news_page(client, section, cursor=None, limit=20, first=True, *, embedded_previews=False):
    """Return one page. No subscription changes, read receipts, timers or local histories."""
    if section not in ('added', 'for_you') or type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError('Invalid news page')
    feed = getattr(functions, 'feed', None)
    if feed is None:
        return {'status':'unsupported'}
    if section == 'for_you' and cursor is not None:
        raise ValueError('For You has no cursor')
    position = None if cursor is None else _cursor(cursor)
    try:
        if section == 'added':
            result = await client(feed.GetFeedRequest(filter_id=0, add_offset=0, limit=limit,
                                                      hash=0, offset_position=position))
            messages = getattr(result, 'messages', ())
            next_pos = getattr(result, 'min_position', None)
            next_cursor = _position(next_pos.date, next_pos.peer, next_pos.id) if next_pos else None
            positions = [_position(m.date, m.peer_id, m.id) for m in messages if isinstance(m, types.Message)]
            oldest = min((value for value in positions if value), default=None)
            if oldest is not None and (next_cursor is None or next_cursor > oldest):
                next_cursor = oldest
            more = bool(messages and next_cursor and (cursor is None or next_cursor < list(cursor)))
        else:
            result = await client(feed.GetForYouRequest(limit=limit))
            messages = []
            for item in result.items:
                if isinstance(item, types.FeedItemMessage):
                    messages.append(item.message)
                elif isinstance(item, types.FeedItemMessageGroup):
                    messages.extend(item.messages)
            next_cursor, more = None, bool(result.items)
        sponsored = []
        ad_policy = {}
        if first:
            ads = await client(feed.GetSponsoredMessagesRequest(for_you=section == 'for_you'))
            for ad in getattr(ads, 'messages', ()):
                sponsored.append({'title':ad.title, 'text':ad.message, 'url':ad.url, 'button':ad.button_text,
                                  'recommended':bool(ad.recommended),
                                  'id':ad.random_id.hex(), 'info':ad.sponsor_info or '',
                                  'additional_info':ad.additional_info or ''})
            ad_policy = {key:getattr(ads,key,None) for key in ('posts_between','first_after_posts','start_delay','between_delay')}
    except errors.RPCError as exc:
        if isinstance(exc, errors.PremiumAccountRequiredError):
            return {'status':'premium_required'}
        if exc.code in (403, 400) and (exc.code == 403 or getattr(exc,'message','') == 'METHOD_INVALID'):
            return {'status':'unavailable'}
        raise
    channels = {c.id:c for c in getattr(result, 'chats', ()) if isinstance(c, types.Channel)}
    return {'status':'ok','rows':_posts(messages, channels, embedded_previews), 'cursor':next_cursor if more else None,
            'more':more, 'sponsored':sponsored, 'ad_policy':ad_policy}


async def news_ad_event(client, ad_id, clicked=False):
    """Report a displayed or opened ad. Callers retain the IDs for their open account."""
    if not isinstance(ad_id, str) or not 0 < len(ad_id) <= 512 or len(ad_id) % 2:
        raise ValueError('Invalid sponsored message')
    token = bytes.fromhex(ad_id)
    if token.hex() != ad_id:
        raise ValueError('Invalid sponsored message')
    request = functions.messages.ClickSponsoredMessageRequest if clicked else functions.messages.ViewSponsoredMessageRequest
    return await client(request(random_id=token))
