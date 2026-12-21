"""Scoped Telegram join requests, moderation history and channel statistics."""
from datetime import datetime
import json
import math
import re

from telethon import errors, functions as f, types as t, utils
from .cloud_panel import act, choices, done, field, people, required, row, s, stamp, title_of, view


def _text(args, key):
    value = args.get(key, '')
    return required(value, 256) if not isinstance(value, str) or value.strip() else ''


def _denied():
    return PermissionError(s('Permission denied.', 'Permiso denegado.'))


async def admin(c, page):
    peer = await c.resolve()
    channel = isinstance(peer, t.InputPeerChannel)
    if not channel and not isinstance(peer, t.InputPeerChat):
        raise _denied()
    if not channel and page not in ('admin', 'requests', 'resolve_join'):
        raise _denied()
    # Read from Telegram, never from the profile or a previous account's cache.
    data = await c.rpc(f.channels.GetFullChannelRequest(peer) if channel else
                       f.messages.GetFullChatRequest(peer.chat_id))
    entity = people(data).get(c.peer)
    full = data.full_chat
    if not entity or full.id != utils.resolve_id(c.peer)[0]:
        raise _denied()
    if page in ('stats', 'graph', 'post_stats'):
        if not getattr(full, 'can_view_stats', False) or not getattr(full, 'stats_dc', None):
            raise _denied()
        return await _stats(c, page, peer, full.stats_dc, bool(entity.megagroup))
    creator = getattr(entity, 'creator', False)
    rights = getattr(entity, 'admin_rights', None)
    if not creator and not rights:
        raise _denied()
    can_invite = creator or getattr(rights, 'invite_users', False)
    if page == 'admin':
        rows = []
        if can_invite:
            name = s('Join requests', 'Solicitudes de acceso')
            rows.append(row(name, str(getattr(full, 'requests_pending', 0) or 0), act(name, 'requests')))
        if channel:
            log = s('Recent actions', 'Acciones recientes')
            rows.append(row(log, action=act(log, 'log')))
        if not rows:
            raise _denied()
        return view(s('Requests and recent actions', 'Solicitudes y acciones recientes'), rows)
    if page == 'log':
        return await _log(c, peer)
    if not can_invite:
        raise _denied()
    if page == 'requests':
        return await _requests(c, peer)
    if page != 'resolve_join':
        raise ValueError('Unknown screen.')
    ticket, approved = c.take('resolve_join', once=True)
    if not ticket:
        raise ValueError(s('Open this screen again.', 'Vuelve a abrir esta pantalla.'))
    # Both buttons share a single use, including if two windows race each other.
    user = ticket.pop()
    try:
        await c.rpc(f.messages.HideChatJoinRequestRequest(peer, user, approved=approved))
    except errors.HideRequesterMissingError:
        c.check()
        return dict(done=True, notice=s('Request already handled.', 'Solicitud ya resuelta.'))
    return done()


async def _requests(c, peer):
    if 'cursor' in c.args:
        query, link, when, offset, seen = c.take('join_cursor', key='cursor')
    else:
        query, link = _text(c.args, 'query'), _text(c.args, 'link')
        if query and link:
            raise ValueError(s('Search by name or by invite link.', 'Busca por nombre o por enlace de invitación.'))
        when, offset, seen = None, t.InputUserEmpty(), 0
    data = await c.rpc(f.messages.GetChatInviteImportersRequest(
        peer, when, offset, c.size, requested=True, link=link or None, q=query or None))
    users = people(data)
    rows = []
    last = None
    for item in data.importers:
        if not item.requested:
            continue
        person = users.get(item.user_id)
        name = title_of(person) if person else str(item.user_id)
        detail = ' · '.join(filter(None, (stamp(item.date), item.about)))
        try:
            target = utils.get_input_user(person)
        except TypeError:
            target = None
        if not isinstance(target, t.InputUser):
            target = t.InputUser(item.user_id, 0)
        last = (item.date, target)
        if c.restricted(None, person, item.user_id):
            continue
        actions = []
        if isinstance(person, t.User) and not person.deleted:
            ticket = [target]
            for approved, label in ((True, s('Approve', 'Aceptar')), (False, s('Decline', 'Rechazar'))):
                actions.append(act(label, 'resolve_join', dict(token=c.token('resolve_join', (ticket, approved))),
                                   confirm=f'{label} · {name}?', refresh=True, danger=not approved))
        profile = (act(s('Profile','Perfil'), 'request_profile',
                       {'token':c.token('request_profile',(item.user_id,name))}) if actions else None)
        rows.append(row(name, detail, profile, actions=actions, avatar=item.user_id))
    result = view(s('Join requests', 'Solicitudes de acceso'), rows, info=str(data.count),
                  fields=[field('query', s('Name', 'Nombre'), query),
                          field('link', s('Invite link', 'Enlace de invitación'), link)],
                  submit=act(s('Search', 'Buscar'), 'requests', replace=True))
    seen += len(data.importers)
    if (last and all(last) and seen < data.count and
            (when, getattr(offset, 'user_id', None)) != (last[0], getattr(last[1], 'user_id', None))):
        token = c.token('join_cursor', (query, link, *last, seen))
        result['more'] = act(s('Load more', 'Cargar más'), 'requests', dict(cursor=token))
    return result


def _filters():
    return {
        '': s('All actions', 'Todas las acciones'),
        'join leave invite': s('Membership', 'Altas y bajas'),
        'ban unban kick unkick': s('Restrictions', 'Restricciones'),
        'promote demote edit_rank': s('Administrators', 'Administradores'),
        'info settings': s('Settings', 'Ajustes'),
        'pinned': s('Pinned messages', 'Mensajes fijados'),
        'edit': s('Edited messages', 'Mensajes editados'),
        'delete': s('Deleted messages', 'Mensajes eliminados'),
        'send': s('New messages', 'Mensajes nuevos'),
        'group_call': s('Group calls', 'Llamadas de grupo'),
        'invites': s('Invite links', 'Enlaces de invitación'),
        'forums': s('Topics', 'Temas'),
        'sub_extend': s('Subscriptions', 'Suscripciones'),
    }


def _label(name):
    return re.sub(r'(?<!^)(?=[A-Z])', ' ', name).replace('_', ' ').capitalize()


def _describe(value, users, level=0):
    # Render only content fields. Raw TL objects also carry access hashes and file references.
    if value is None or value == '':
        return '—'
    if isinstance(value, bool):
        return s('Yes', 'Sí') if value else s('No', 'No')
    if isinstance(value, datetime):
        return stamp(value)
    if isinstance(value, (str, int, float)):
        return str(value)[:4096]
    if level >= 3:
        return '…'
    if isinstance(value, (tuple, list)):
        return ', '.join(_describe(x, users, level+1) for x in value[:32]) or '—'
    if isinstance(value, (t.ChatAdminRights, t.ChatBannedRights)):
        flags = [_label(k) for k, v in vars(value).items() if v is True]
        until = stamp(getattr(value, 'until_date', None))
        return ', '.join(flags + ([until] if until else [])) or '—'
    if isinstance(value, (t.Message, t.MessageService)):
        return getattr(value, 'message', None) or f'#{value.id}'
    if isinstance(value, (t.PeerUser, t.PeerChat, t.PeerChannel)):
        ident = utils.get_peer_id(value)
        return title_of(users[ident]) if ident in users else str(ident)
    parts = []
    for key in ('title', 'user_id', 'peer', 'rank', 'admin_rights', 'banned_rights', 'subscription_until_date',
                'link', 'expire_date', 'usage_limit', 'request_needed', 'revoked', 'color', 'background_emoji_id',
                'document_id', 'emoticon', 'reactions', 'address', 'volume', 'closed', 'hidden', 'icon_emoji_id'):
        val = getattr(value, key, None)
        if val is not None:
            if key == 'user_id' and val in users:
                val = title_of(users[val])
            parts.append(f'{_label(key)} · {_describe(val, users, level+1)}')
    return ', '.join(parts) or (_label(type(value).__name__) + (f' #{value.id}' if hasattr(value, 'id') else ''))


def _event_name(kind):
    if kind == 'ChangeAbout':
        return s('Description changed', 'Descripción cambiada')
    if kind == 'ChangeAvailableReactions':
        return s('Available reactions', 'Reacciones disponibles')
    if kind == 'ChangeEmojiStatus':
        return s('Emoji status', 'Estado de emoji')
    if kind == 'ChangeEmojiStickerSet':
        return s('Emoji pack', 'Pack de emojis')
    if kind == 'ChangeHistoryTTL':
        return s('Auto-delete', 'Autoeliminación')
    if kind == 'ChangeLinkedChat':
        return s('Linked chat', 'Chat vinculado')
    if kind == 'ChangeLocation':
        return s('Location', 'Ubicación')
    if kind == 'ChangePeerColor':
        return s('Name color', 'Color del nombre')
    if kind == 'ChangePhoto':
        return s('Photo changed', 'Foto cambiada')
    if kind == 'ChangeProfilePeerColor':
        return s('Profile color', 'Color del perfil')
    if kind == 'ChangeStickerSet':
        return s('Sticker pack', 'Pack de stickers')
    if kind == 'ChangeTheme':
        return s('Theme', 'Tema')
    if kind == 'ChangeTitle':
        return s('Title changed', 'Título cambiado')
    if kind == 'ChangeUsername':
        return s('Username changed', 'Nombre de usuario cambiado')
    if kind == 'ChangeUsernames':
        return s('Usernames', 'Nombres de usuario')
    if kind == 'ChangeWallpaper':
        return s('Wallpaper', 'Fondo de pantalla')
    if kind == 'CreateTopic':
        return s('Topic created', 'Tema creado')
    if kind == 'DefaultBannedRights':
        return s('Default permissions', 'Permisos predeterminados')
    if kind == 'DeleteMessage':
        return s('Message deleted', 'Mensaje eliminado')
    if kind == 'DeleteTopic':
        return s('Topic deleted', 'Tema eliminado')
    if kind == 'DiscardGroupCall':
        return s('Group call ended', 'Llamada de grupo terminada')
    if kind == 'EditMessage':
        return s('Message edited', 'Mensaje editado')
    if kind == 'EditTopic':
        return s('Topic edited', 'Tema editado')
    if kind == 'ExportedInviteDelete':
        return s('Invite link deleted', 'Enlace de invitación eliminado')
    if kind == 'ExportedInviteEdit':
        return s('Invite link edited', 'Enlace de invitación editado')
    if kind == 'ExportedInviteRevoke':
        return s('Invite link revoked', 'Enlace de invitación revocado')
    if kind == 'ParticipantEditRank':
        return s('Member tag', 'Etiqueta de miembro')
    if kind == 'ParticipantInvite':
        return s('Member invited', 'Miembro invitado')
    if kind == 'ParticipantJoin':
        return s('Joined', 'Se unió')
    if kind == 'ParticipantJoinByInvite':
        return s('Joined by invite', 'Se unió por invitación')
    if kind == 'ParticipantJoinByRequest':
        return s('Join request approved', 'Solicitud de acceso aceptada')
    if kind == 'ParticipantLeave':
        return s('Left the chat', 'Salió del chat')
    if kind == 'ParticipantMute':
        return s('Member muted', 'Miembro silenciado')
    if kind == 'ParticipantSubExtend':
        return s('Subscription extended', 'Suscripción ampliada')
    if kind == 'ParticipantToggleAdmin':
        return s('Administrator permissions', 'Permisos de administrador')
    if kind == 'ParticipantToggleBan':
        return s('Member restrictions', 'Restricciones de miembro')
    if kind == 'ParticipantUnmute':
        return s('Member unmuted', 'Miembro reactivado')
    if kind == 'ParticipantVolume':
        return s('Participant volume', 'Volumen del participante')
    if kind == 'PinTopic':
        return s('Pinned topic', 'Tema fijado')
    if kind == 'SendMessage':
        return s('Message sent', 'Mensaje enviado')
    if kind == 'StartGroupCall':
        return s('Group call started', 'Llamada de grupo iniciada')
    if kind == 'StopPoll':
        return s('Poll closed', 'Encuesta cerrada')
    if kind == 'ToggleAntiSpam':
        return s('Anti-spam', 'Antispam')
    if kind == 'ToggleAutotranslation':
        return s('Automatic translation', 'Traducción automática')
    if kind == 'ToggleForum':
        return s('Topics', 'Temas')
    if kind == 'ToggleGroupCallSetting':
        return s('Mute new participants', 'Silenciar participantes nuevos')
    if kind == 'ToggleInvites':
        return s('Invitations', 'Invitaciones')
    if kind == 'ToggleNoForwards':
        return s('Content protection', 'Protección de contenido')
    if kind == 'TogglePreHistoryHidden':
        return s('Hidden history', 'Historial oculto')
    if kind == 'ToggleSignatureProfiles':
        return s('Author profiles', 'Perfiles de autores')
    if kind == 'ToggleSignatures':
        return s('Signatures', 'Firmas')
    if kind == 'ToggleSlowMode':
        return s('Slow mode', 'Modo lento')
    if kind == 'UpdatePinned':
        return s('Pinned message', 'Mensaje fijado')
    return _label(kind)


def _event(item, users):
    author = users.get(item.user_id)
    action = item.action
    kind = type(action).__name__.removeprefix('ChannelAdminLogEventAction')
    label = _event_name(kind)
    detail = [stamp(item.date)]
    for key, value in vars(action).items():
        if key.startswith('prev_'):
            prefix = s('Before', 'Antes')
        elif key.startswith('new_'):
            prefix = s('After', 'Después')
        else:
            prefix = _label(key)
        rendered = title_of(users[value]) if key in ('approved_by', 'user_id') and value in users else _describe(value, users)
        detail.append(f'{prefix} · {rendered}')
    return row(f'{title_of(author) if author else item.user_id} · {label}', '\n'.join(detail), avatar=item.user_id)


async def _log(c, peer):
    filters = _filters()
    if 'cursor' in c.args:
        query, kind, admin, maximum, who = c.take('log_cursor', key='cursor')
    else:
        query, kind, admin = (_text(c.args, key) for key in ('query', 'filter', 'admin'))
        if kind not in filters:
            raise ValueError('Invalid filter.')
        maximum, who = 0, None
        if admin:
            if not re.fullmatch(r'@?[a-zA-Z0-9_]{1,32}', admin):
                raise ValueError(s('Invalid username.', 'Nombre de usuario no válido.'))
            person = await c.client.get_input_entity(int(admin) if admin.isdecimal() else '@'+admin.lstrip('@'))
            c.check()
            if not isinstance(person, (t.InputPeerUser, t.InputPeerSelf)):
                raise ValueError(s('Invalid username.', 'Nombre de usuario no válido.'))
            who = utils.get_input_user(person)
    mask = t.ChannelAdminLogEventsFilter(**dict.fromkeys(kind.split(), True)) if kind else None
    data = await c.rpc(f.channels.GetAdminLogRequest(peer, query, maximum, 0, c.size, events_filter=mask,
                                                     admins=[who] if who else None))
    users = people(data)
    events = [event for event in data.events if not maximum or event.id < maximum]
    rows = []
    for event in events:
        if c.restricted(None, users.get(event.user_id), event.user_id):
            continue
        if any(isinstance(msg, t.Message) and c.restricted(msg, users.get(c.peer), c.peer)
               for msg in vars(event.action).values()):
            continue
        rows.append(_event(event, users))
    result = view(s('Recent actions', 'Acciones recientes'), rows,
                  fields=[field('query', s('Search', 'Buscar'), query),
                          choices('filter', s('Filter', 'Filtro'), filters.items(), kind),
                          field('admin', s('Administrator (@username)', 'Administrador (@usuario)'), admin)],
                  submit=act(s('Filter', 'Filtrar'), 'log', replace=True))
    if events and len(data.events) >= c.size:
        cursor = min(event.id for event in data.events)
        token = c.token('log_cursor', (query, kind, admin, cursor, who))
        result['more'] = act(s('Load more', 'Cargar más'), 'log', dict(cursor=token))
    return result


async def _stats_rpc(c, dc, request):
    if dc == c.client.session.dc_id:
        return await c.rpc(request)
    c.check()
    sender = await c.client._borrow_exported_sender(dc)
    try:
        c.check()
        data = await c.client._call(sender, request)
    finally:
        await c.client._return_exported_sender(sender)
    c.check()
    return data


def _metrics():
    return {
        'followers': s('Followers', 'Seguidores'),
        'views_per_post': s('Views per post', 'Vistas por publicación'),
        'shares_per_post': s('Shares per post', 'Veces compartida por publicación'),
        'reactions_per_post': s('Reactions per post', 'Reacciones por publicación'),
        'views_per_story': s('Views per story', 'Vistas por historia'),
        'shares_per_story': s('Shares per story', 'Veces compartida por historia'),
        'reactions_per_story': s('Reactions per story', 'Reacciones por historia'),
        'enabled_notifications': s('Notifications enabled', 'Notificaciones activadas'),
        'members': s('Members', 'Miembros'),
        'messages': s('Messages', 'Mensajes'),
        'viewers': s('Viewers', 'Espectadores'),
        'posters': s('Authors', 'Autores'),
        'growth': s('Growth', 'Crecimiento'),
        'mute': s('Notifications', 'Notificaciones'),
        'top_hours': s('Peak hours', 'Horas de mayor actividad'),
        'interactions': s('Interactions', 'Interacciones'),
        'iv_interactions': s('Instant View interactions', 'Interacciones en vista rápida'),
        'views': s('Views', 'Vistas'),
        'views_by_source': s('Views by source', 'Vistas por origen'),
        'new_followers_by_source': s('New followers by source', 'Seguidores nuevos por origen'),
        'new_members_by_source': s('New members by source', 'Miembros nuevos por origen'),
        'languages': s('Languages', 'Idiomas'),
        'reactions_by_emotion': s('Reactions', 'Reacciones'),
        'story_interactions': s('Story interactions', 'Interacciones en historias'),
        'story_reactions_by_emotion': s('Story reactions', 'Reacciones en historias'),
        'actions': s('Actions', 'Acciones'),
        'weekdays': s('Days of the week', 'Días de la semana'),
    }


def _number(value):
    return f'{value:,.2f}'.rstrip('0').rstrip('.')


def _axis(value):
    if 946684800000 <= value < 32503680000000:
        return stamp(datetime.fromtimestamp(value/1000))
    return str(value)


def _points(graph):
    raw = graph.json.data
    if not isinstance(raw, str) or len(raw) > 1024*1024:
        raise ValueError()
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError()
    columns = obj.get('columns')
    names, kinds = obj.get('names', {}), obj.get('types', {})
    if not (isinstance(columns, list) and isinstance(names, dict) and isinstance(kinds, dict)):
        raise ValueError()
    values = {a[0]: a[1:] for a in columns[:64] if isinstance(a, list) and len(a)>1 and isinstance(a[0], str)}
    xkey = next((k for k in values if kinds.get(k) == 'x'), 'x')
    axis = values.pop(xkey, [])
    def numeric(n):
        return type(n) in (int, float) and abs(n) <= 2**63-1 and math.isfinite(n)
    if not all(numeric(x) for x in axis):
        raise ValueError()
    series = []
    for key, counts in values.items():
        if len(counts) != len(axis) or not all(numeric(n) for n in counts):
            continue
        name = names.get(key)
        series.append(((name if isinstance(name, str) else key)[:100], counts, max(map(abs, counts)) or 1))
    if not axis or not series:
        raise ValueError()
    return axis, series, graph.zoom_token


def _unavailable():
    return s('Graph unavailable.', 'Gráfica no disponible.')


async def _graph(c, dc):
    if 'cursor' in c.args:
        name, points, start = c.take('points', key='cursor')
    else:
        name, graph, x = c.take('graph')
        if isinstance(graph, t.StatsGraphAsync):
            graph = await _stats_rpc(c, dc, f.stats.LoadAsyncGraphRequest(graph.token, x=x))
        if not isinstance(graph, t.StatsGraph):
            return view(name, info=_unavailable())
        try:
            points = _points(graph)
        except (ValueError, TypeError, RecursionError, AttributeError):
            return view(name, info=_unavailable())
        start = 0
    axis, series, zoom = points
    rows = []
    total = len(axis) * len(series)
    stop = min(start + c.size, total)
    for pos in range(start, stop):
        index, component = divmod(pos, len(series))
        x = axis[index]
        label, counts, maximum = series[component]
        target = None
        if zoom and type(x) is int and component == 0:
            token = c.token('graph', (f'{name} · {_axis(x)}', t.StatsGraphAsync(zoom), x))
            target = act(s('Details', 'Detalles'), 'graph', dict(token=token))
        rows.append(row(f'{label} · {_axis(x)}', _number(counts[index]), target,
                        value=abs(counts[index])/maximum))
    summary = [f'{_axis(axis[0])} – {_axis(axis[-1])}']
    for label, counts, _ in series:
        summary.append(f'{label} · {_number(counts[0])} → {_number(counts[-1])}')
    result = view(name, rows, info='\n'.join(summary))
    if stop < total:
        token = c.token('points', (name, points, stop))
        result['more'] = act(s('Load more', 'Cargar más'), 'graph', dict(cursor=token))
    return result


def _leaders(c, data):
    users = people(data)
    for key, label, fields in [
        ('top_posters', s('Authors', 'Autores'), [('messages', s('Messages', 'Mensajes')),
                                                   ('avg_chars', s('Average length', 'Longitud media'))]),
        ('top_admins', s('Administrators', 'Administradores'), [('deleted', s('Deleted', 'Eliminados')),
                                                                ('kicked', s('Removed', 'Expulsados')),
                                                                ('banned', s('Banned', 'Bloqueados'))]),
        ('top_inviters', s('Invitations', 'Invitaciones'), [('invitations', s('Invitations', 'Invitaciones'))]),
    ]:
        for record in getattr(data, key, ()) or ():
            who = users.get(record.user_id)
            if c.restricted(None, who, record.user_id):
                continue
            title = title_of(who) if who else str(record.user_id)
            detail = ' · '.join(f'{name} {getattr(record, field)}' for field, name in fields)
            yield row(f'{label} · {title}', detail, avatar=record.user_id)


async def _stats(c, page, peer, dc, group):
    if page == 'graph':
        return await _graph(c, dc)
    title = s('Statistics', 'Estadísticas')
    if page == 'post_stats':
        story, ident = c.take('post_stats')
        request = f.stats.GetStoryStatsRequest(peer, ident) if story else f.stats.GetMessageStatsRequest(peer, ident)
        title += f' · #{ident}'
    else:
        request = f.stats.GetMegagroupStatsRequest(peer) if group else f.stats.GetBroadcastStatsRequest(peer)
    data = await _stats_rpc(c, dc, request)
    dates = getattr(data, 'period', None)
    period = f'{stamp(dates.min_date)} – {stamp(dates.max_date)}' if dates else ''
    labels = _metrics()
    rows = []
    for key, label in labels.items():
        val = getattr(data, key, None)
        if isinstance(val, t.StatsAbsValueAndPrev):
            recent, previous = val.current, val.previous
            change = _number(recent-previous)
            sign = '+' if recent>previous else ''
            rows.append(row(label, f'{_number(previous)} → {_number(recent)} ({sign}{change})'))
        if isinstance(val, t.StatsPercentValue):
            percent = max(0., min(1., val.part/val.total)) if val.total else 0
            rows.append(row(label, f'{_number(percent*100)}% · {_number(val.part)}/{_number(val.total)}', value=percent))
    for key, label in labels.items():
        graph = getattr(data, key+'_graph', None)
        if isinstance(graph, t.StatsGraphError):
            rows.append(row(label, _unavailable()))
        elif isinstance(graph, (t.StatsGraph, t.StatsGraphAsync)):
            token = c.token('graph', (label, graph, None))
            rows.append(row(label, action=act(label, 'graph', dict(token=token))))
    rows.extend(_leaders(c, data))
    for post in getattr(data, 'recent_posts_interactions', ()) or ():
        story = isinstance(post, t.PostInteractionCountersStory)
        ident = post.story_id if story else post.msg_id
        name = s('Story', 'Historia') if story else s('Post', 'Publicación')
        detail = ' · '.join([f"{labels['views']} {post.views}", s('Forwards', 'Reenvíos')+f' {post.forwards}',
                             f"{labels['reactions_by_emotion']} {post.reactions}"])
        token = c.token('post_stats', (story, ident))
        rows.append(row(f'{name} #{ident}', detail, act(title, 'post_stats', dict(token=token))))
    return view(title, rows, info=period)
