"""Share the conversation and optional contact details selected on the unlocked phone."""
import base64
import hashlib
import json
import time
from dataclasses import dataclass
from uuid import UUID, uuid4


async def share_chat(core, peer, account, topic_id=None, *, allow_replies=False, include_contact_card=False):
    from tg_ascii.secret_chats import is_secret_peer
    peer = int(peer)
    link = getattr(core, 'tv_link', None)
    connection = link.connectionID() if link is not None else None
    if connection is None:
        raise ValueError('Conecta primero este teléfono desde TeleGraph en el Apple TV.')
    backend = core.backend
    def available():
        return (core.stage == 'ready' and core.account == account and core.backend is backend
                and backend is not None and not core.locked and not core.in_background)
    if not available() or is_secret_peer(peer):
        raise ValueError('Este chat no está disponible para compartir.')
    chat = next((item for item in core.chats if item.id == peer), None)
    if chat is None:
        raise ValueError('El chat ya no está disponible.')
    entity = await backend.client.get_entity(peer)
    if getattr(entity, 'noforwards', False):
        raise ValueError('Este chat protege su contenido.')
    is_forum = bool(getattr(entity, 'forum', False))
    title = core.text(chat.name)
    stream = {'limit': 50}
    if topic_id is not None:
        if not is_forum or type(topic_id) is not int or not 0 < topic_id <= 0x7fffffff:
            raise ValueError('Selecciona un tema del foro.')
        selected = await backend.forum_topic(peer, topic_id)
        title += ' · ' + core.text(selected['title'])
        # Resolve General and named topics through the same validated history as
        # the chat. Fetch the raw rows by those IDs to inspect Telegram's TTL and
        # content-protection flags, including deletions since the history load.
        history = await backend.forum_history(peer, topic_id, limit=50)
        stream = {'ids': [row.id for row in reversed(history)]}
    messages = []
    labels = {}
    if is_forum:
        from tg_ascii.forum_topics import message_topic
    async for message in backend.client.iter_messages(entity, **stream):
        if (message is not None and message.raw_text and not getattr(message, 'action', None) and not getattr(message, 'noforwards', False)
                and not message.ttl_period and not getattr(message.media, 'ttl_seconds', None)):
            topic = message_topic(message, True) if is_forum else None
            if topic_id is None or topic == topic_id:
                messages.append((topic, message.raw_text[:1000]))
    if is_forum and topic_id is None and messages:
        from telethon import functions, types, utils
        roots = sorted({topic for topic, _ in messages})
        result = await backend.client(functions.messages.GetForumTopicsByIDRequest(entity, roots))
        labels = {row.id: core.text(row.title) for row in result.topics if isinstance(row, types.ForumTopic)
                  and utils.get_peer_id(row.peer) == peer}
    lines = [text if topic is None or topic_id is not None else f"{labels.get(topic) or '#' + str(topic)} · {text}"
             for topic, text in reversed(messages)]
    packet = {'id': peer, 'title': title, 'messages': lines}
    if include_contact_card is True and available() and topic_id is None:
        from tg_ascii.contact_facts import contact_facts, display_rows
        from tg_ascii.i18n import tr
        from telethon import types
        if isinstance(entity, types.User) and not (entity.is_self or entity.bot or entity.deleted):
            facts = await contact_facts(backend.client, peer, user=entity)
            rows = [f'{label} · {value}' for label, value in display_rows(facts)]
            if rows:
                packet['contact_card'] = {'title': tr('Contact card'), 'rows': rows}
    if not available():
        raise ValueError('La cuenta o el bloqueo ha cambiado.')
    if topic_id is not None:
        packet['topic_id'] = topic_id
    # The TV gets an opaque reference only for this shared chat and connection.
    # Its requests never supply an account, peer, path or archive destination.
    connection = str(connection)
    token = str(uuid4())
    packet['export_token'] = token
    result = _send_packet(core, link, connection, packet)
    grant_context = (connection, account, backend)
    if getattr(core, '_tv_export_context', None) != grant_context:
        core._tv_export_context = grant_context
        core._tv_export_grants = {}
        core._tv_reply_chats = set()
        core._tv_notices = {}
    grants = core._tv_export_grants
    previous = next((key for key, value in grants.items() if value == (peer, topic_id)), None)
    if previous is not None:
        del grants[previous]
        core._tv_reply_chats.discard(previous)
    grants[token] = (peer, topic_id)
    if allow_replies is True and not getattr(entity, 'broadcast', False):
        core._tv_reply_chats.add(token)
    if len(grants) > 24:
        oldest = next(iter(grants))
        del grants[oldest]
        core._tv_reply_chats.discard(oldest)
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
    if (not available() or not isinstance(entity, types.Channel) or not entity.broadcast
            or entity.noforwards or utils.get_peer_id(entity) != peer):
        raise ValueError('Esta publicación no se puede compartir.')
    message = await backend.client.get_messages(entity, ids=ident)
    if (not available() or not isinstance(message, types.Message) or message.id != ident
            or utils.get_peer_id(message.peer_id) != peer or message.noforwards
            or message.ttl_period or getattr(message.media, 'ttl_seconds', None)
            or getattr(message.media, 'spoiler', False) or isinstance(message.media, types.MessageMediaPaidMedia)
            or any(isinstance(item, types.MessageEntitySpoiler) for item in message.entities or ())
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
    # TV is a text reader, without sender metadata. Its navigation bar can follow the accent.
    if accent := look.get('gradients', {}).get('accent'):
        appearance['accent_gradient'] = [accent['start'], accent['end']]
    appearance['logo'] = base64.b64encode(image).decode('ascii')
    packet['appearance'] = appearance
    payload = json.dumps(packet, ensure_ascii=False)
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
    notice = getattr(core, '_tv_notices', {}).get(grant)
    if notice is None or not isinstance(text, str) or not text.strip() or len(text.encode('utf-16-le')) > 8192:
        return 'unavailable'
    context = core._tv_export_context
    def authorized():
        return bool(context and core._tv_export_context is context and context[0] == connection == str(link.connectionID())
                    and core.account == context[1] and core.backend is context[2] and core.stage == 'ready'
                    and not core.locked and not core.in_background and core.lock_record() is None
                    and core.prefs.values.get('notifications', True) and core.prefs.values.get('notify_preview', True)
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
