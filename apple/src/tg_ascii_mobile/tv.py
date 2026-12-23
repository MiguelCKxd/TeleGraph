"""Share the conversation and optional contact details selected on the unlocked phone."""
import base64
import hashlib
import json
import time
from dataclasses import dataclass
from uuid import UUID, uuid4


async def _public_card(client, entity):
    """Only for the contact card explicitly requested on the unlocked phone."""
    import asyncio
    from datetime import date, timedelta
    from telethon import functions as f, types as t
    from tg_ascii.i18n import tr
    if not callable(client):
        return []
    try:
        answer = await asyncio.wait_for(client(f.users.GetFullUserRequest(entity)), 4)
        user = answer.full_user
        if user.id != entity.id:
            return []
        rows = []
        birthday = getattr(user, 'birthday', None)
        if isinstance(birthday, t.Birthday):
            today = date.today()
            labels = {(d.month, d.day): tr(label) for i, label in enumerate(('Yesterday', 'Today', 'Tomorrow'))
                      for d in [today + timedelta(days=i - 1)]}
            value = labels.get((birthday.month, birthday.day), f'{birthday.day:02}/{birthday.month:02}')
            rows.append(f"{tr('Birthday')} · {value}")
        place = getattr(user, 'business_location', None)
        if place and place.address:
            rows.append(f"{tr('Business location')} · {place.address[:96]}")
        hours = getattr(user, 'business_work_hours', None)
        if hours and hours.weekly_open:
            weekdays = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
            def render(minutes):
                return f'{tr(weekdays[minutes // 1440 % 7])} {minutes // 60 % 24:02}:{minutes % 60:02}'
            intervals = [f'{render(slot.start_minute)} – {render(slot.end_minute)}' for slot in hours.weekly_open[:14]]
            if len(hours.weekly_open) > len(intervals):
                intervals.append('…')
            rows.append(f"{tr('Business hours')} · {hours.timezone_id}\n" + '\n'.join(intervals))
        return rows
    except Exception:
        # Optional profile details must never prevent an otherwise valid share.
        return []


def _concealed(message):
    # The TV has no reveal gesture or paid-media viewer. Filter before indexing.
    from telethon import types
    return (getattr(message.media, 'spoiler', False)
            or isinstance(message.media, types.MessageMediaPaidMedia)
            or any(isinstance(item, types.MessageEntitySpoiler) for item in getattr(message, 'entities', None) or ()))


async def share_chat(core, peer, account, topic_id=None, *, allow_replies=False, include_contact_card=False):
    from tg_ascii.secret_chats import is_secret_peer
    peer = int(peer)
    link = getattr(core, 'tv_link', None)
    connection = link.connectionID() if link is not None else None
    if connection is None:
        raise ValueError('Conecta primero este teléfono desde TeleGraph en el Apple TV.')
    backend = core.backend
    if (core.stage != 'ready' or core.account != account or backend is None or core.locked
            or core.in_background or is_secret_peer(peer)):
        raise ValueError('Este chat no está disponible para compartir.')
    if topic_id is not None and (type(topic_id) is not int or not 0 < topic_id <= 0x7fffffff):
        raise ValueError('Selecciona un tema del foro.')
    chat = next((item for item in core.chats if item.id == peer), None)
    if chat is None:
        raise ValueError('El chat ya no está disponible.')

    # A slow history or contact card must not restore older consent. Keep only
    # in-flight intents on Core's loop. Other topics and connections are independent.
    active = core.__dict__.setdefault('_tv_shares', {})
    key = (str(connection), account, peer, topic_id)
    active[key] = intent = object()

    def available():
        return (active.get(key) is intent and core.stage == 'ready' and core.account == account
                and core.backend is backend and core.tv_link is link and not core.locked and not core.in_background)

    try:
        return await _share_chat(core, chat, peer, account, topic_id, allow_replies, include_contact_card,
                                 backend, link, str(connection), available)
    finally:
        if active.get(key) is intent:
            del active[key]


async def _share_chat(core, chat, peer, account, topic_id, allow_replies, include_contact_card,
                      backend, link, connection, available):
    def require_current():
        if not available():
            raise ValueError('La cuenta, el bloqueo o la solicitud ha cambiado.')

    entity = await backend.client.get_entity(peer)
    require_current()
    restrict = getattr(core, 'restriction', None)
    if (any(getattr(item, 'noforwards', False) or getattr(item, 'protected', False)
            for item in (entity, chat, getattr(chat, 'entity', None)))
            or (restrict and restrict(entity, getattr(chat, 'entity', None)) is not None)):
        raise ValueError('Este chat protege su contenido.')
    is_forum = bool(getattr(entity, 'forum', False))
    title = core.text(chat.name)
    stream = {'limit': 50}
    if topic_id is not None:
        if not is_forum:
            raise ValueError('Selecciona un tema del foro.')
        selected = await backend.forum_topic(peer, topic_id)
        require_current()
        title += ' · ' + core.text(selected['title'])
        # Resolve General and named topics through the same validated history as
        # the chat. Fetch the raw rows by those IDs to inspect Telegram's TTL and
        # content-protection flags, including deletions since the history load.
        history = await backend.forum_history(peer, topic_id, limit=50)
        require_current()
        stream = {'ids': [row.id for row in reversed(history)]}
    messages = []
    mentions, days = [], {}
    labels = {}
    if is_forum:
        from tg_ascii.forum_topics import message_topic
    from .shared_poll import shared_poll
    async for message in backend.client.iter_messages(entity, **stream):
        require_current()
        origin = (message, getattr(message, 'sender', None), getattr(message, 'chat', None))
        if (message is not None and not getattr(message, 'action', None)
                and not any(getattr(item, 'noforwards', False) or getattr(item, 'protected', False) for item in origin)
                and not getattr(message, 'ttl_period', None) and not getattr(message, 'expires_at', None)
                and not getattr(message.media, 'ttl_seconds', None) and not _concealed(message)
                and (not restrict or restrict(message, getattr(message, 'chat', None)) is None)):
            topic = message_topic(message, True) if is_forum else None
            if topic_id is None or topic == topic_id:
                question = shared_poll(message, show_pending=True)
                text = question or message.raw_text
                if text:
                    pending = bool(question and getattr(message.media.results, 'has_unread_votes', False))
                    # Only index rows already shared. Never fetch extra items or
                    # send attachment IDs, media, sender IDs or precise times.
                    index = len(messages)
                    if (getattr(message, 'mentioned', False) and getattr(message, 'media_unread', False)
                            and not getattr(message, 'out', False)):
                        mentions.append(index)
                    if ((getattr(message, 'photo', None) or getattr(message, 'video', None))
                            and getattr(message, 'date', None)):
                        days[index] = message.date.astimezone().date().isoformat()
                    messages.append((topic, text[:1000], pending))
    if is_forum and topic_id is None and messages:
        from telethon import functions, types, utils
        roots = sorted({topic for topic, _, _ in messages})
        result = await backend.client(functions.messages.GetForumTopicsByIDRequest(entity, roots))
        require_current()
        labels = {row.id: core.text(row.title) for row in result.topics if isinstance(row, types.ForumTopic)
                  and utils.get_peer_id(row.peer) == peer}
    lines = [text if topic is None or topic_id is not None else f"{labels.get(topic) or '#' + str(topic)} · {text}"
             for topic, text, _ in reversed(messages)]
    packet = {'id': peer, 'title': title, 'messages': lines}
    pending = [index for index, (_, _, unread) in enumerate(reversed(messages)) if unread]
    if pending:
        packet['pending_polls'] = pending
    if mentions:
        packet['pending_mentions'] = sorted(len(messages)-1-index for index in mentions)
    if days:
        packet['media_days'] = [days.get(index) for index in reversed(range(len(messages)))]
    if include_contact_card is True and available() and topic_id is None:
        from tg_ascii.contact_facts import contact_facts, display_rows
        from tg_ascii.i18n import tr
        from telethon import types
        if isinstance(entity, types.User) and not (entity.is_self or entity.bot or entity.deleted):
            facts = await contact_facts(backend.client, peer, user=entity)
            rows = [f'{label} · {value}' for label, value in display_rows(facts)]
            if available():
                rows.extend(await _public_card(backend.client, entity))
            if rows:
                packet['contact_card'] = {'title': tr('Contact card'), 'rows': rows}
    require_current()
    if topic_id is not None:
        packet['topic_id'] = topic_id
    # The TV gets an opaque reference only for this shared chat and connection.
    # Its requests never supply an account, peer, path or archive destination.
    token = str(uuid4())
    packet['export_token'] = token
    context = getattr(core, '_tv_export_context', None)
    same = context and context[:2] == (connection, account) and context[2] is backend
    grants = core._tv_export_grants if same else {}
    previous = next((key for key, value in grants.items() if value == (peer, topic_id)), None)
    if previous is None and len(grants) >= 24:
        # The TV also keeps news and preserves the open page. Its eviction
        # order need not match ours. Retire actions even on a retained page.
        previous = next(iter(grants))
        packet['revoked_token'] = previous
    result = _send_packet(core, link, connection, packet)
    if not same:
        core._tv_export_context = (connection, account, backend)
        core._tv_export_grants = grants
        core._tv_reply_chats = set()
        core._tv_notices = {}
    if previous is not None:
        del grants[previous]
        core._tv_reply_chats.discard(previous)
        core._tv_notices = {key: n for key, n in core._tv_notices.items() if n.chat_token != previous}
    grants[token] = (peer, topic_id)
    if allow_replies is True and not getattr(entity, 'broadcast', False):
        core._tv_reply_chats.add(token)
    return result


async def share_news(core, account, peer, ident):
    """Send only the individually selected, shareable channel post."""
    from telethon import types, utils

    link = getattr(core, 'tv_link', None)
    connection = link.connectionID() if link is not None else None
    if connection is None:
        raise ValueError('Conecta primero este teléfono desde TeleGraph en el Apple TV.')
    backend = core.backend

    def available():
        return (core.stage == 'ready' and not core.locked and not core.in_background
                and core.account == account and backend is not None and core.backend is backend)

    if not available() or type(peer) is not int or type(ident) is not int or not 0 < ident <= 0x7fffffff:
        raise ValueError('Publicación no disponible.')
    entity = await backend.client.get_entity(peer)
    restrict = getattr(core, 'restriction', None)
    if (not available() or not isinstance(entity, types.Channel) or not entity.broadcast
            or entity.noforwards or utils.get_peer_id(entity) != peer
            or (restrict and restrict(entity) is not None)):
        raise ValueError('Esta publicación no se puede compartir.')
    message = await backend.client.get_messages(entity, ids=ident)
    if (not available() or not isinstance(message, types.Message) or message.id != ident
            or utils.get_peer_id(message.peer_id) != peer or message.noforwards
            or message.ttl_period or getattr(message.media, 'ttl_seconds', None)
            or _concealed(message) or (restrict and restrict(entity, message) is not None)
            or not message.raw_text):
        raise ValueError('Esta publicación no se puede compartir.')
    return _send_packet(core, link, connection, {
        'id': peer, 'news_id': ident, 'title': core.text(entity.title),
        'messages': [message.raw_text[:4096]]
    })


def _send_packet(core, link, connection, packet):
    look = core.watch_appearance()
    from tg_ascii.logos import png_bytes
    mark = look['brand_logo']
    image = png_bytes(mark['variant'], mark['theme'], 128, color=mark['color'])
    appearance = {key: look[key] for key in ('name', 'bg', 'text', 'strong', 'font', 'scale')}
    appearance['large_emoji'] = look.get('large_emoji') is not False
    appearance['reduce_animations'] = look.get('reduce_animations') is True
    # TV is a text reader, without sender metadata. Its navigation bar can follow the accent.
    if accent := look.get('gradients', {}).get('accent'):
        appearance['accent_gradient'] = [accent['start'], accent['end']]
    appearance['logo'] = base64.b64encode(image).decode('ascii')
    packet['appearance'] = appearance
    payload = json.dumps(packet, ensure_ascii=False, separators=(',', ':'))
    if len(payload.encode('utf-8')) > 262144:
        raise ValueError('El contenido supera el límite de 256 KiB del Apple TV.')
    if not link.share_connection_(payload, str(connection)):
        raise ValueError('El Apple TV se ha desconectado.')
    return True


async def answer_tv_request(core, connection, grant, request_id, text=''):
    from .companion_export import offer
    link = getattr(core, 'tv_link', None)
    if link is None or str(link.connectionID()) != connection:
        return
    try:
        grant = str(UUID(grant))
        request_id = str(UUID(request_id))
    except (TypeError, ValueError, AttributeError):
        return
    if text:
        status = await _reply_to_notice(core, link, connection, grant, text)
        if str(link.connectionID()) == connection:
            link.share_connection_(json.dumps({'reply_result': request_id, 'status': status}), connection)
        return
    accepted = False
    context = getattr(core, '_tv_export_context', None)
    selected = getattr(core, '_tv_export_grants', {}).get(grant)
    if context and selected:
        bound_connection, owner, backend = context
        def authorized():
            return (bound_connection == connection == str(link.connectionID()) and core.backend is backend and
                    getattr(core, '_tv_export_grants', {}).get(grant) == selected)
        try:
            reply = await offer(core, owner, selected[0], 'apple_tv', request_id, authorized)
            accepted = reply['accepted']
        except Exception:
            # The TV does not receive session, chat or identity details on rejection.
            pass
    if str(link.connectionID()) == connection:
        link.share_connection_(json.dumps({'export_reply': request_id, 'accepted': accepted}), connection)

@dataclass
class _Notice:
    chat_token: str
    peer: int
    message_id: int
    user_id: int
    expires: float
    submitted: bytes | None = None


def notify_shared_chat(core, account, backend, peer, message):
    """The opted-in TV receives only two opaque capabilities, never the incoming content."""
    context = getattr(core, '_tv_export_context', None)
    if (not context or context[1] != account or context[2] is not backend or core.backend is not backend
            or core.account != account or core.in_background or core.locked or core.stage != 'ready'):
        return
    link = core.tv_link
    if str(link.connectionID()) != context[0]:
        return
    user_id = core.accounts.identities.get(account)
    ident = getattr(message, 'id', None)
    if (type(user_id) is not int or user_id <= 0 or type(ident) is not int or not 0 < ident <= 0x7fffffff
            or message.outgoing or message.service or getattr(message, 'protected', False)
            or getattr(message, 'ttl_period', 0) or getattr(message.media, 'ttl_seconds', None)):
        return
    topic_id, _ = core.message_scope(peer, message)
    chat_token = next((token for token, (target, topic) in reversed(core._tv_export_grants.items())
                       if token in core._tv_reply_chats and target == peer
                       and (topic is None or topic == topic_id)), None)
    if chat_token is None:
        return
    now = time.monotonic()
    notices = core._tv_notices
    for token in list(notices):
        if notices[token].expires <= now or notices[token].chat_token not in core._tv_reply_chats:
            del notices[token]
    if any(n.peer == peer and n.message_id == ident for n in notices.values()):
        return
    token = str(uuid4())
    if not link.share_connection_(json.dumps({'notice': token, 'chat_token': chat_token}), context[0]):
        return
    if len(notices) >= 24:
        del notices[next(iter(notices))]
    notices[token] = _Notice(chat_token, peer, ident, user_id, now + 300)


async def _reply_to_notice(core, link, connection, grant, text):
    from .notification_reply import account_allows
    notice = getattr(core, '_tv_notices', {}).get(grant)
    if notice is None or not isinstance(text, str) or not text.strip() or len(text.encode('utf-16-le')) > 8192:
        return 'unavailable'
    context = core._tv_export_context
    def authorized():
        return bool(context and core._tv_export_context is context and context[0] == connection == str(link.connectionID())
                    and core.account == context[1] and core.backend is context[2] and core.stage == 'ready'
                    and not core.locked and not core.in_background and core.lock_record() is None
                    and account_allows(core, 'notifications', context[1])
                    and account_allows(core, 'notify_preview', context[1])
                    and core.accounts.identities.get(context[1]) == notice.user_id
                    and core._tv_notices.get(grant) is notice and notice.chat_token in core._tv_reply_chats
                    and time.monotonic() < notice.expires)
    try:
        if not authorized():
            return 'unavailable'
        policy = await context[2].notification_policy(notice.peer, platform='iOS')
        if not authorized() or not policy.get('enabled') or not policy.get('preview'):
            return 'unavailable'
        digest = hashlib.sha256(text.encode('utf-8')).digest()
        if notice.submitted is not None and digest != notice.submitted:
            return 'unavailable'
        notice.submitted = digest
        # The capability is also the stable idempotency key, including ambiguous delivery.
        return await core.reply_from_notification(notice.user_id, notice.peer, notice.message_id,
                                                  text, 'tv:' + grant, still_authorized=authorized)
    except Exception:
        return 'unavailable'
