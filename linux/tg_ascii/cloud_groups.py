"""Forum navigation and administrator tools with per-action rights checks."""
from copy import copy
from datetime import datetime, timezone, timedelta
from telethon import functions as f, types as t, utils
from .cloud_panel import act, choices, done, field, integer, people, required, row, s, stamp, title_of, view
from .forum_topics import message_topic

M = f.messages
C = f.channels


def denied():
    return PermissionError(s('This action is unavailable.', 'Esta acción no está disponible.'))


def action(c,label,page,data,**extra):
    return act(label,page,{'token':c.token(page,data)},**extra)


def allowed(entity,name):
    return bool(getattr(entity,'creator',False) or getattr(getattr(entity,'admin_rights',None),name,False))


async def groups(c,page):
    peer = await c.resolve()
    channel = isinstance(peer,t.InputPeerChannel)
    if not (channel or isinstance(peer,t.InputPeerChat)):
        raise denied()
    if page.startswith('forum_') and channel:
        return await forum(c,page,peer)
    result = await c.rpc(C.GetFullChannelRequest(peer) if channel else M.GetFullChatRequest(peer.chat_id))
    entity = people(result).get(c.peer)
    if not entity or result.full_chat.id != utils.resolve_id(c.peer)[0] or c.restricted(None,entity,c.peer):
        raise denied()
    if page.startswith('invite') and allowed(entity,'invite_users'):
        return await invites(c,page,peer)
    if getattr(entity,'broadcast',False):
        raise denied()
    if page.startswith('tag'):
        return await tags(c,page,peer,entity)
    if channel and page.startswith('moderation') and (entity.creator or entity.admin_rights):
        return await moderation(c,page,peer,entity,result.full_chat)
    raise denied()


async def tags(c,page,peer,entity):
    title = s('Member tags','Etiquetas de miembros')
    rights = entity.default_banned_rights
    if page == 'tag_rules':
        previous = c.take(page,once=True)
        if not rights or not allowed(entity,'ban_users') or bool(rights.edit_rank)!=previous:
            raise denied()
        updated = copy(rights)
        updated.edit_rank = not previous
        await c.rpc(M.EditChatDefaultBannedRightsRequest(peer,updated))
        return done()
    if page == 'tag_save':
        user = c.take(page,once=True)
        label = required(c.args['label'],16).strip() if c.args.get('label') else ''
        if '\n' in label or any(ord(x)<32 for x in label):
            raise ValueError('Invalid tag.')
        if user!=c.me and not allowed(entity,'manage_ranks'):
            raise denied()
        if user==c.me and getattr(rights,'edit_rank',False) and not allowed(entity,'manage_ranks'):
            raise denied()
        target = await c.resolve(user)
        await c.rpc(M.EditChatParticipantRankRequest(peer,target,label))
        return done(member_tag=label,user_id=user)
    if page != 'tags':
        raise denied()
    user = integer(c.args.get('user_id') or c.me,maximum=2**52-1)
    if user != c.me and not allowed(entity,'manage_ranks'):
        raise denied()
    rank = ''
    if isinstance(peer,t.InputPeerChannel):
        member = (await c.rpc(C.GetParticipantRequest(peer,await c.resolve(user)))).participant
        if isinstance(member,(t.ChannelParticipantAdmin,t.ChannelParticipantCreator)):
            return view(title,info=s('Edit administrator titles in Permissions.','Edita los títulos de administrador en Permisos.'),
                        buttons=tag_buttons(c,entity,rights))
        rank = getattr(member,'rank',None) or ''
    return view(title,fields=[field('label',s('Tag (empty to remove)','Etiqueta (vacía para quitar)'),rank)],
                submit=action(c,s('Save','Guardar'),'tag_save',user,confirm=title),buttons=tag_buttons(c,entity,rights))


def tag_buttons(c,entity,rights):
    if not rights or not allowed(entity,'ban_users'):
        return []
    label = s('Allow personal tags','Permitir etiquetas propias') if rights.edit_rank else s('Limit tags to admins','Reservar etiquetas a administradores')
    return [action(c,label,'tag_rules',bool(rights.edit_rank),confirm=label)]


async def forum(c,page,peer):
    title = s('View as messages','Ver como mensajes')
    if page=='forum_open':
        ident,topic = c.take(page)
        raw = await c.client.get_messages(c.peer, ids=ident)
        c.check()
        if not c.available(raw) or utils.get_peer_id(raw.peer_id)!=c.peer or raw.id!=ident or message_topic(raw,True)!=topic:
            raise denied()
        return {'open':dict(peer=c.peer,topic_id=topic,id=ident)}
    if page=='forum_timeline':
        offset = c.take(page) if 'token' in c.args else 0
        data = await c.rpc(M.GetHistoryRequest(peer,offset,None,0,c.size,0,0,0))
        sources = people(data)
        rows = []
        messages = [x for x in data.messages if c.available(x,sources) and utils.get_peer_id(x.peer_id)==c.peer]
        ids = sorted(set(message_topic(x,True) for x in messages))
        titles = {}
        if ids:
            topics = await c.rpc(M.GetForumTopicsByIDRequest(peer,ids))
            titles = {x.id:x.title for x in topics.topics if isinstance(x,t.ForumTopic)}
        for x in messages:
            topic = message_topic(x,True)
            if c.compact and (x.noforwards or x.ttl_period):
                continue
            sender = sources.get(utils.get_peer_id(x.from_id)) if x.from_id else None
            name = titles.get(topic,'#'+str(topic))
            if sender:
                name += ' · '+title_of(sender)
            rows.append(row(name,(x.message or s('Attachment','Adjunto'))[:220],
                         action(c,s('Open','Abrir'),'forum_open',(x.id,topic)),topic_id=topic))
        more = action(c,s('More','Más'),page,data.messages[-1].id) if len(data.messages)>=c.size else None
        return view(title,rows,more=more)
    data = await c.rpc(M.GetForumTopicsRequest(peer,None,0,0,100))
    entity = people(data).get(c.peer)
    if not entity or not getattr(entity,'forum',False) or c.restricted(None,entity,c.peer):
        raise denied()
    pins = [x for x in data.topics if getattr(x,'pinned',False)]
    ids = [x.id for x in pins]
    can_move = allowed(entity,'manage_topics') and not c.compact
    if page=='forum_order' and can_move:
        before = c.take(page,once=True)
        order = c.args.get('order')
        if not isinstance(order,list) or before!=ids or sorted(integer(v) for v in order)!=sorted(ids):
            raise denied()
        if order!=ids:
            await c.rpc(M.ReorderPinnedForumTopicsRequest(peer,order,force=False))
        return await forum(c,'forum_view',peer)
    if page=='forum_move' and can_move:
        before,index,step = c.take(page,once=True)
        if before!=ids:
            raise ValueError(s('Reload the topics.', 'Vuelve a cargar los temas.'))
        ids.insert(index+step,ids.pop(index))
        await c.rpc(M.ReorderPinnedForumTopicsRequest(peer,ids,force=False))
        return await forum(c,'forum_view',peer)
    known = c.backend.__dict__.setdefault('_unified_forums',{})
    if page=='forum_toggle' and not c.compact:
        enabled = c.take(page,once=True)
        await c.rpc(C.ToggleViewForumAsMessagesRequest(peer,enabled))
        known[c.peer] = enabled
        return done(forum_as_messages=enabled)
    if page!='forum_view':
        raise denied()
    if not c.compact:
        dialogs = await c.rpc(M.GetPeerDialogsRequest([t.InputDialogPeer(peer)]))
        for dialog in dialogs.dialogs:
            if utils.get_peer_id(dialog.peer)==c.peer:
                known[c.peer] = bool(dialog.view_forum_as_messages)
    enabled = known.get(c.peer,False)
    buttons = [act(s('Timeline','Cronología'),'forum_timeline')]
    if not c.compact:
        label = s('View as topics','Ver como temas') if enabled else title
        buttons.append(action(c,label,'forum_toggle',not enabled,confirm=label))
    rows = []
    for i,x in enumerate(pins):
        moves = [action(c,label,'forum_move',(ids,i,step),replace=True) for step,label in
                 ((-1,'↑'),(1,'↓')) if can_move and 0<=i+step<len(ids)]
        rows.append(row('📌 '+x.title,actions=moves,topic_id=x.id))
    return view(s('Forum view','Vista del foro'),rows,buttons=buttons,forum_as_messages=enabled,
                reorder_token=c.token('forum_order',ids) if can_move and len(ids)>1 else None)


async def invites(c,page,peer):
    title = s('Invite links','Enlaces de invitación')
    if page=='invites':
        revoked,when,link = c.take(page) if 'token' in c.args else (False,None,None)
        result = await c.rpc(M.GetExportedChatInvitesRequest(peer,t.InputUserSelf(),c.size,
                            revoked=revoked,offset_date=when,offset_link=link))
        rows = []
        for inv in result.invites:
            if not isinstance(inv,t.ChatInviteExported):
                continue
            expired = inv.expire_date and inv.expire_date<=datetime.now(timezone.utc)
            label = s('Revoked','Revocado') if inv.revoked else s('Expired','Caducado') if expired else stamp(inv.expire_date)
            rows.append(row(inv.title or inv.link,' · '.join(filter(None,[label,str(inv.usage or 0)+' / '+str(inv.usage_limit or '∞')])),
                       action(c,s('Open','Abrir'),'invite_info',inv.link)))
        buttons = [act(s('Create link','Crear enlace'),'invite_edit'),
                   action(c,s('Active','Activos') if revoked else s('Revoked','Revocados'),page,(not revoked,None,None),replace=True)]
        more = None
        if len(result.invites)>=c.size and isinstance(result.invites[-1],t.ChatInviteExported):
            last = result.invites[-1]
            more = action(c,s('More','Más'),page,(revoked,last.date,last.link))
        return view(title,rows,buttons=buttons,more=more)
    if page=='invite_users':
        link,when,user = c.take(page)
        result = await c.rpc(M.GetChatInviteImportersRequest(peer,when,user,c.size,link=link))
        users = people(result)
        rows = [row(title_of(users[x.user_id]),stamp(x.date)) for x in result.importers
                if x.user_id in users and not c.restricted(None,users[x.user_id],x.user_id)]
        more = None
        if len(result.importers)==c.size:
            last = result.importers[-1]
            if last.user_id in users:
                more = action(c,s('More','Más'),page,(link,last.date,utils.get_input_user(users[last.user_id])))
        return view(title,rows,more=more)
    link = None if page=='invite_edit' and 'token' not in c.args else c.take(page,once=page in ('invite_save','invite_revoke'))
    inv = None
    if link:
        inv = (await c.rpc(M.GetExportedChatInviteRequest(peer,link))).invite
        if not isinstance(inv,t.ChatInviteExported) or inv.link!=link or inv.admin_id!=c.me:
            raise denied()
        if page=='invite_info':
            buttons = [action(c,s('Joined','Miembros'),'invite_users',(link,None,t.InputUserEmpty()))]
            if not inv.revoked:
                if not inv.permanent and not getattr(inv,'subscription_pricing',None):
                    buttons.append(action(c,s('Edit','Editar'),'invite_edit',link))
                buttons.append(action(c,s('Revoke','Revocar'),'invite_revoke',link,confirm=s('Revoke link?','¿Revocar enlace?'),danger=True))
            return view(inv.title or title,info=link,qr='' if inv.revoked else link,buttons=buttons)
        if inv.revoked:
            raise denied()
        if page=='invite_revoke':
            await c.rpc(M.EditExportedChatInviteRequest(peer,link,revoked=True))
            return done()
    if page=='invite_edit':
        intervals = [('0',s('Never','Nunca')),('3600','1 h'),('86400','24 h'),('604800','7 d'),('2592000','30 d')]
        if inv and inv.expire_date:
            intervals.insert(0,('keep',stamp(inv.expire_date)))
        return view(title,fields=[
            field('title',s('Name','Nombre'),getattr(inv,'title',None) or ''),
            choices('expiry',s('Expires','Caduca'),intervals,intervals[0][0]),
            field('limit',s('Uses (0 = unlimited)','Usos (0 = ilimitados)'),str(getattr(inv,'usage_limit',None) or 0),'number'),
            field('approval',s('Admin approval','Aprobación previa'),bool(getattr(inv,'request_needed',False)),'toggle')],
            submit=action(c,s('Save','Guardar'),'invite_save',link,confirm=title))
    if page!='invite_save':
        raise denied()
    name = str(c.args.get('title','')).strip()
    limit = integer(c.args.get('limit','0'),minimum=0,maximum=99999)
    approval = c.args.get('approval') is True
    if len(name)>32 or approval and limit:
        raise ValueError(s('Check name, approval and usage limit.', 'Revisa el nombre, la aprobación y el límite de usos.'))
    expiry = c.args.get('expiry')
    if expiry=='keep' and inv:
        when = inv.expire_date
    else:
        seconds = integer(expiry,minimum=0,maximum=31536000)
        when = datetime.now(timezone.utc)+timedelta(seconds=seconds) if seconds else 0
    values = dict(title=name,expire_date=when,usage_limit=limit,request_needed=approval)
    if link:
        updated = (await c.rpc(M.EditExportedChatInviteRequest(peer,link,**values))).invite
    else:
        created = {k:v for k,v in values.items() if v}
        updated = await c.rpc(M.ExportChatInviteRequest(peer,**created))
    return view(title,info=updated.link,qr=updated.link,buttons=[act(title,'invites',replace=True)])


async def moderation(c,page,peer,entity,full):
    title = s('Moderation','Moderación')
    options = [
        ('join_request',s('Approve new members','Aprobar nuevos miembros'),'invite_users',entity,C.ToggleJoinRequestRequest),
        ('join_to_send',s('Join before commenting','Unirse antes de comentar'),'ban_users',entity,C.ToggleJoinToSendRequest),
        ('participants_hidden',s('Hide members','Ocultar miembros'),'ban_users',full,C.ToggleParticipantsHiddenRequest),
        ('antispam',s('Anti-spam','Antispam'),'delete_messages',full,C.ToggleAntiSpamRequest)]
    rows = []
    selection = c.take(page,once=True) if page=='moderation_set' else None
    for key,label,right,obj,request in options:
        if not allowed(entity,right):
            continue
        state = bool(getattr(obj,key,False))
        if selection == (key,state):
            await c.rpc(request(peer,not state))
            return done()
        value = s('Enabled','Activado') if state else s('Disabled','Desactivado')
        change = s('Disable','Desactivar') if state else s('Enable','Activar')
        rows.append(row(label,value,action(c,change,'moderation_set',(key,state),confirm=change+' · '+label)))
    if selection or page!='moderation':
        raise denied()
    return view(title,rows,buttons=[act(s('Recent actions','Acciones recientes'),'log')])
