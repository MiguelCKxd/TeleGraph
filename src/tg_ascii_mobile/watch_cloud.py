"""Small, account-scoped operations shared by the standalone and companion watch."""
import asyncio
import time
from types import SimpleNamespace

from telethon import functions as f, types as t, utils
from tg_ascii.forum_topics import _allowed, _topic_row, message_topic
from tg_ascii.peer_tools import is_secret_peer
from tg_ascii.unread_poll_votes import action as poll_action


def _protected(item, restricted):
    if item is None:
        return False
    return any(getattr(item, name, False) for name in ('noforwards', 'ttl_period', 'protected')) or restricted(item)


def _draft_text(draft, topic):
    """Refuse any features the watch's plain text editor cannot round-trip."""
    if draft is None or isinstance(draft, t.DraftMessageEmpty):
        return ''
    if not isinstance(draft, t.DraftMessage) or draft.entities or draft.no_webpage or draft.invert_media:
        return None
    if any(getattr(draft, name, None) is not None for name in ('media', 'effect', 'rich_message', 'suggested_post', 'ai_style')):
        return None
    reply = draft.reply_to
    if reply is not None and (not isinstance(reply, t.InputReplyToMessage)
                              or reply.reply_to_msg_id != topic or reply.top_msg_id not in (None, topic)
                              or any(getattr(reply, name, None) is not None for name in (
                                  'reply_to_peer_id', 'quote_text', 'quote_entities', 'quote_offset', 'quote_rich',
                                  'monoforum_peer_id', 'todo_item_id', 'poll_option'))):
        return None
    return draft.message or ''


async def _draft(client, entity, peer, topic, body, valid, restricted, mobile):
    # Read just this topic, both on opening and immediately before mutation.
    # A cached topics list cannot safely detect a richer draft on another device.
    scope = (peer, topic)
    backend = mobile.backend if mobile else None
    version = getattr(backend, '_draft_versions', {}).get(scope, 0)
    response = await client(f.messages.GetForumTopicsByIDRequest(entity, [topic]))
    valid()
    current = next((item for item in response.chats if isinstance(item, t.Channel)
                    and item.id == entity.id and not item.min), entity)
    row = next((item for item in response.topics if isinstance(item, t.ForumTopic)
                and item.id == topic and utils.get_peer_id(item.peer) == peer), None)
    if (row is None or row.short or _protected(current, restricted) or not _topic_row(current, row)['can_send']
            or not _allowed(current, 'send_plain')):
        raise PermissionError('This topic is unavailable.')
    text = _draft_text(row.draft, topic)
    if mobile:
        local = mobile._thread_record(peer, topic)
        store = getattr(mobile, 'draft_store', None)
        private = store and local and not store.get(f'forum:{mobile.account}:{peer}', topic)
        if (private or scope in getattr(backend, '_protected_drafts', ()) or any(
                local.get(key) for key in ('unsupported', 'formats', 'custom', 'files', 'reply', 'photo_quality'))):
            text = None
        if text is not None and (local.get('pending') or getattr(backend, '_draft_versions', {}).get(scope, 0) != version):
            return {'conflict': True}
        # A previous phone snapshot can lag a completed Telegram edit. Adopt
        # only a clean plain-text record, never a private or pending draft.
        if text is not None and local and local.get('text', '') != text:
            mobile.receive_draft(peer, {'text': text}, topic)
            local = mobile._thread_record(peer, topic)
            if local.get('text', '') != text:
                return {'conflict': True}
    if text is None:
        return {'protected': True}
    if body['action'] == 'get':
        return {'text': text}
    value = body.get('text')
    if not isinstance(value, str) or len(value) > 4096:
        raise ValueError('Invalid draft.')
    if body.get('expected') != text:
        return {'conflict': True}
    if value != text:
        valid()
        if mobile:
            # Use the same write lock and version handling as iPhone drafts.
            await backend.save_draft(peer, value, topic_id=topic)
            valid()
            if scope in getattr(backend, '_protected_drafts', ()):
                return {'protected': True}
            latest = mobile._thread_record(peer, topic)
            if latest != local and (latest.get('pending') or latest.get('text', '') != value
                                    or any(latest.get(k) for k in ('formats', 'custom', 'files', 'reply'))):
                return {'conflict': True}
            mobile.receive_draft(peer, {'text': value}, topic)
        else:
            # General (1) also needs its routing anchor when clearing a draft.
            result = await client(f.messages.SaveDraftRequest(entity, value, reply_to=t.InputReplyToMessage(topic)))
            valid()
            if result is False:
                raise ValueError('Telegram did not save the draft.')
    return {'text': value}


def _poll_card(message, restricted):
    media = getattr(message, 'media', None)
    if (not isinstance(media, t.MessageMediaPoll) or _protected(message, restricted)
            or _protected(getattr(message, 'chat', None), restricted) or getattr(media, 'ttl_seconds', None)):
        raise PermissionError('This message is unavailable.')
    poll = media.poll
    counts = {row.option: row.voters for row in media.results.results or ()}
    return {'question': poll.question.text[:4096],
            'answers': [{'text': answer.text.text[:512], 'votes': counts.get(answer.option)}
                        for answer in poll.answers[:12]],
            'total': media.results.total_voters,
            'date': message.date.timestamp() if message.date else None}


async def _polls(client, peer, topic, body, valid, restricted, mobile):
    # Separate navigation offsets and a card, never replacing the phone's
    # current conversation or marking unrelated messages read.
    class ScopedClient:
        async def get_input_entity(self, target):
            result = await client.get_input_entity(target)
            valid()
            return result

        async def __call__(self, query):
            # Mark-all can span multiple RPCs. Never continue after a switch.
            valid()
            result = await client(query)
            valid()
            return result

    adapter = SimpleNamespace(client=ScopedClient(), message=lambda raw: raw,
                              forum_message_topic=lambda raw: message_topic(raw, True),
                              _poll_offsets=client.__dict__.setdefault('_watch_poll_offsets', {}))
    count = body.get('count', 0)
    if type(count) is not int or not 0 <= count < 2**31:
        raise ValueError('Invalid count.')
    if mobile:
        chat = next((item for item in mobile.chats if item.id == peer), None)
        counts = mobile.backend.__dict__.setdefault('_topic_votes', {})
        count = getattr(chat, 'unread_poll_votes', 0) if topic is None else counts.get((peer, topic), 0)
    result = await poll_action(adapter, peer, body['action'], topic_id=topic, count=count, include_message=True)
    valid()
    if 'message' in result:
        result['poll'] = _poll_card(result.pop('message'), restricted)
    if not result['count']:
        if mobile:
            getattr(mobile.backend, '_poll_offsets', {}).pop((peer, topic), None)
            if topic is not None:
                from .forums import remember_topic_count
                counts.pop((peer, topic), None)
                remember_topic_count(mobile.backend, (peer, topic), 'poll_votes', 0)
                mobile.backend._forum_changed(peer, topic)
            if chat is not None and count:
                chat.unread_poll_votes = max(0, chat.unread_poll_votes - count)
                mobile.emit('chat_patch', mobile.chat_json(chat, listed=True))
        elif topic is not None and hasattr(client, '_tgwatch_forums'):
            client._tgwatch_forums._forum_changed(peer, topic)
    return result


def _private_message(raw, restricted):
    media = getattr(raw, 'media', None)
    return (not isinstance(raw, t.Message) or _protected(raw, restricted)
            or _protected(getattr(raw, 'chat', None), restricted)
            or _protected(getattr(raw, 'sender', None), restricted)
            or getattr(media, 'ttl_seconds', False) or getattr(media, 'spoiler', False)
            or isinstance(media, t.MessageMediaPaidMedia)
            or any(isinstance(item, t.MessageEntitySpoiler) for item in raw.entities or ()))


def _small_message(raw):
    from tg_ascii.i18n import tr
    text = raw.message or tr('[Adjunto / mensaje de servicio]')
    return {'text': text[:4096], 'member_tag':getattr(raw,'from_rank',None) or '',
            'reply_quote':getattr(getattr(raw,'reply_to',None),'quote_text',None) or '',
            'effect_id':str(getattr(raw,'effect',None) or ''),'gif':bool(getattr(raw,'gif',None)), 'date': raw.date.timestamp() if raw.date else None}


def _scope(client, body, mobile):
    # Watch tokens cannot be exchanged for those of phone windows or another
    # account. The linked and independent clients use separate lifetimes.
    owner = (getattr(client, '_self_id', None), body.get('account'), id(mobile.backend) if mobile else None)
    state = getattr(client, '_tgwatch_tools', None)
    if state is None or state.owner != owner:
        state = SimpleNamespace(client=client, message=lambda raw: raw, owner=owner, exposed={})
        client._tgwatch_tools = state
    return state


async def _watch_mentions(client, peer, topic, body, valid, restricted, mobile):
    from tg_ascii.mentions import action, listenable
    op, ids = body['action'], body.get('ids', [])
    state = _scope(client, body, mobile)
    key = (peer, topic)
    count = body.get('count', 0)
    if type(count) is not int or not 0 <= count < 2**31:
        raise ValueError('Invalid count.')
    if mobile:
        total = mobile.dialog_badges().get(peer, (count, 0))[0]
        counts = mobile.backend.__dict__.setdefault('_topic_mentions', {})
        count = total if topic is None else counts.get(key, count)
    cached = []
    if mobile:
        if topic is None:
            cached = list(getattr(mobile, 'histories', {}).get(peer) or ())
        elif hasattr(mobile, 'open_discussion') and hasattr(mobile, 'window_discussions'):
            for context, rows in mobile.active_discussions():
                if context == (body['account'], peer, topic):
                    cached.extend(rows.values())
    if op == 'seen':
        # The watch receives a single verified preview. Never accept arbitrary
        # message IDs, a different topic, duplicate receipts or unplayed audio.
        target = state.exposed.get(key)
        if not target or target[1] < time.monotonic() or ids != [target[0]]:
            raise PermissionError('Mention unavailable.')
        state.exposed.pop(key)
        # A stale cache predating "next" cannot override a fresh Telegram
        # result. Only a transition since that preview can suppress a receipt.
        if (mobile and len(target) >= 4 and target[3]
                and any(m.id == target[0] and getattr(m, 'unseen_mention', None) is False for m in cached)):
            return {'id': None, 'count': count}
        if not mobile:
            count = min(count, target[2])
    elif op == 'next':
        state.exposed.pop(key, None)
    result = await action(state, peer, op, ids=ids, topic_id=topic, count=count, include_message=True,
                          validate=valid, allowed=lambda raw: not _private_message(raw, restricted))
    valid()
    if 'message' in result:
        raw = result.pop('message')
        result.update(_small_message(raw))
        result['needs_playback'] = bool(listenable(raw))
        if not result['needs_playback']:
            if len(state.exposed) >= 48:
                state.exposed.pop(next(iter(state.exposed)))
            visible = any(m.id == raw.id and getattr(m, 'unseen_mention', False) for m in cached)
            state.exposed[key] = (raw.id, time.monotonic() + 180, result['count'], visible)
    if op == 'all' or not result['count']:
        state.exposed.pop(key, None)
    if mobile:
        # A concurrent iPhone view and its mention target must not consume
        # the same receipt when it becomes visible there.
        targets = mobile.backend.__dict__.get('_mention_targets', {})
        if op == 'all' or op == 'seen' and targets.get(key, (None,))[0] in ids:
            targets.pop(key, None)
        if op in ('all', 'seen'):
            for m in cached:
                if op == 'all' or m.id in ids:
                    m.unseen_mention = False
        now = mobile.dialog_badges().get(peer, (total, 0))[0]
        if topic is not None:
            from .forums import remember_topic_count
            remaining = max(0, now + result['count'] - count)
            result['count'] += max(0, counts.get(key, count) - count)
            counts[key] = result['count']
            remember_topic_count(mobile.backend, key, 'mentions', result['count'])
            if op != 'next':
                mobile.backend._forum_changed(peer, topic)
        else:
            remaining = result['count'] + max(0, now - total)
            result['count'] = remaining
        mobile._mention_count(peer, remaining)
    return result


async def _panel(client, entity, peer, topic, body, valid, restricted, mobile):
    from tg_ascii.cloud_panel import panel
    page, args = body['page'], body.get('args', {})
    if not isinstance(args, dict) or 'saved_peer' in args or 'choose' in args:
        raise PermissionError('Unsupported watch action.')
    if page == 'identity':
        if not isinstance(entity, t.Channel) or args:
            raise PermissionError('Read only.')
    if page in ('shortcuts', 'shortcut', 'quick_send'):
        if (not isinstance(entity, t.User) or entity.bot or entity.deleted or entity.is_self
                or peer == getattr(client, '_self_id', None) or topic is not None):
            raise PermissionError('This conversation is unavailable.')
        if page == 'quick_send' and body.get('confirmed') is not True:
            raise PermissionError('Review the reply before sending.')
    if page == 'gif_apply' and body.get('confirmed') is not True:
        raise PermissionError('Confirm first.')
    state = _scope(client, body, mobile)
    if page == 'identity' and mobile:
        for key in ('_send_authors', '_single_authors', '_default_authors'):
            if hasattr(mobile.backend, key):
                setattr(state, key, getattr(mobile.backend, key).copy())

    def unavailable(item, author, source):
        return (_protected(author, restricted) or (item is not None and _private_message(item, restricted)))

    result = await panel(state, page, peer, topic, {**args, 'compact': True},
                         validate=valid, restricted=unavailable)
    valid()
    # Do not transfer unused thumbnails across WatchConnectivity. The compact
    # list carries date and count, followed by one requested text preview.
    for row in result.get('rows', []):
        row.pop('thumb', None)
    result.pop('_documents',None)
    if 'open' in result:
        target = result['open']
        if page=='forum_open':
            topic=target.get('topic_id')
            if type(topic) is not int or topic<=0:
                raise PermissionError('Unavailable topic.')
        if (page not in ('open_media','forum_open') or target.get('peer') != peer or target.get('topic_id') != topic
                or type(target.get('id')) is not int or target['id'] <= 0):
            raise PermissionError('Message unavailable.')
        raw = await client.get_messages(entity, ids=target['id'])
        valid()
        if (_private_message(raw, restricted) or raw.id != target['id'] or not raw.peer_id
                or utils.get_peer_id(raw.peer_id) != peer
                or (topic is not None and message_topic(raw, True) != topic)):
            raise PermissionError('Message unavailable.')
        target['message'] = _small_message(raw)
    return result


async def request(client, body, valid, restricted, *, mobile=None):
    valid()
    peer, topic = body.get('peer'), body.get('topic_id')
    op = body.get('op')
    allowed = {'topic_draft': ('get', 'set'), 'poll_votes': ('next', 'all'),
               'mentions': ('next', 'seen', 'all'),
               'telegram_panel': ('calendar', 'day', 'open_media', 'identity', 'shortcuts', 'shortcut', 'quick_send',
                                  'gif','gif_apply','forum_view','forum_timeline','forum_open','effects')}
    if (type(peer) is not int or not peer or is_secret_peer(peer)
            or topic is not None and (type(topic) is not int or not 0 < topic < 2**31)
            or op == 'topic_draft' and topic is None or not isinstance(op, str)
            or body.get('page' if op == 'telegram_panel' else 'action') not in allowed.get(op, ())):
        raise ValueError('Invalid watch request.')
    async with asyncio.timeout(25), client.__dict__.setdefault('_watch_cloud_gate', asyncio.Lock()):
        valid()
        entity = await client.get_entity(peer)
        valid()
        if (utils.get_peer_id(entity) != peer or _protected(entity, restricted)
                or bool(getattr(entity, 'forum', False)) != (topic is not None or
                    op=='telegram_panel' and body.get('page') in ('forum_view','forum_timeline','forum_open'))
                or topic is not None and not (isinstance(entity, t.Channel) and entity.megagroup)):
            raise PermissionError('This chat is unavailable.')
        if op == 'telegram_panel':
            return await _panel(client, entity, peer, topic, body, valid, restricted, mobile)
        if op == 'mentions':
            if mobile:
                async with mobile.backend.__dict__.setdefault('_mention_gate', asyncio.Lock()):
                    valid()
                    return await _watch_mentions(client, peer, topic, body, valid, restricted, mobile)
            return await _watch_mentions(client, peer, topic, body, valid, restricted, mobile)
        if op == 'topic_draft':
            return await _draft(client, entity, peer, topic, body, valid, restricted, mobile)
        return await _polls(client, peer, topic, body, valid, restricted, mobile)


async def handle(mobile, body):
    from .store_restrictions import ignored_reasons, restriction
    backend, owner = mobile.backend, body.get('account')

    def valid():
        if not owner or backend is None or mobile.stage != 'ready':
            raise PermissionError('The active account changed.')
        mobile.check_backend_context(owner, backend)

    def restricted(item):
        return restriction(item, getattr(item, 'chat', None), ignored=ignored) is not None

    valid()
    ignored = ignored_reasons(getattr(backend, '_capability_config', None) or {})
    return await request(backend.client, body, valid, restricted, mobile=mobile)
