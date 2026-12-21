"""Cloud privacy controls and a story editor. Destructive changes require fresh state."""
from telethon import functions as f, types as t, utils
from .cloud_panel import act, choices, done, field, integer, people, row, s, stamp, title_of, view
from .cloud_groups import action, denied
from .cloud_stories import resolved_items, usable
from .message_tools import formatted_entities

M = f.messages


def stale():
    return ValueError(s('Settings changed. Open this screen again.', 'Los ajustes han cambiado. Vuelve a abrir la pantalla.'))


async def details(c):
    peer = await c.resolve()
    if isinstance(peer,t.InputPeerUser):
        data = await c.rpc(f.users.GetFullUserRequest(peer))
        full = data.full_user
    elif isinstance(peer,(t.InputPeerChannel,t.InputPeerChat)):
        data = await c.rpc(f.channels.GetFullChannelRequest(peer) if isinstance(peer,t.InputPeerChannel)
                           else M.GetFullChatRequest(peer.chat_id))
        full = data.full_chat
    else:
        raise denied()
    entity = people(data).get(c.peer)
    if not entity or full.id!=utils.resolve_id(c.peer)[0] or c.restricted(None,entity,c.peer):
        raise denied()
    return peer,entity,full


async def protection(c,page):
    peer,entity,full = await details(c)
    private = c.peer>0
    if private and (entity.bot or entity.deleted or c.peer==c.me):
        raise denied()
    own = bool(full.noforwards_my_enabled if private else entity.noforwards)
    other = bool(private and full.noforwards_peer_enabled)
    status = own or other
    cache = c.backend.__dict__.setdefault('_protected_peers',{})
    cache[c.peer] = status
    rights = private or entity.creator
    title = s('Content protection','Protección del contenido')
    if page=='protect_set':
        before,enabled,request = c.take(page,once=True)
        if before!=(own,other) or not rights:
            raise stale()
        if request:
            msg = await c.client.get_messages(peer,ids=request)
            c.check()
            if (not private or not msg or not msg.peer_id or utils.get_peer_id(msg.peer_id)!=c.peer or msg.out
                    or not isinstance(msg.action,t.MessageActionNoForwardsRequest) or msg.action.expired):
                raise stale()
        await c.rpc(M.ToggleNoForwardsRequest(peer,enabled,request_msg_id=request))
        cache[c.peer] = bool(enabled or other)
        return done(protected=cache[c.peer],requested=bool(other and not enabled and not request))
    if page!='protect':
        raise denied()
    info = s('Enabled','Activada') if status else s('Disabled','Desactivada')
    info += '\n'+s('Screenshots depend on your device.','El bloqueo de capturas depende del dispositivo.')
    buttons,rows = [],[]
    def change(label,value,ident=None):
        return action(c,label,'protect_set',((own,other),value,ident),confirm=label+' · '+title_of(entity))
    if private and not status and not (await c.client.get_me()).premium:
        info += '\nTelegram Premium'
    elif rights:
        label = (s('Request removal','Solicitar desactivación') if other and not own else
                 s('Disable','Desactivar') if own else s('Enable','Activar'))
        buttons.append(change(label,not status))
    if private:
        history = await c.rpc(M.GetHistoryRequest(peer,0,None,0,50,0,0,0))
        for msg in history.messages:
            item = getattr(msg,'action',None)
            if (not isinstance(item,t.MessageActionNoForwardsRequest) or not msg.peer_id
                    or utils.get_peer_id(msg.peer_id)!=c.peer or c.restricted(msg,entity,c.peer)):
                continue
            label = s('Expired or resolved','Vencida o resuelta') if item.expired else s('Pending request','Solicitud pendiente')
            actions = [] if item.expired or msg.out else [change(s('Accept','Aceptar'),False,msg.id),
                                                         change(s('Decline','Rechazar'),True,msg.id)]
            rows.append(row(label,stamp(msg.date),actions=actions))
    return view(title,rows,info=info,buttons=buttons,protected=status)


async def ttl(c,page):
    title = s('Auto-delete messages','Autoeliminar mensajes')
    if c.peer:
        peer,entity,full = await details(c)
        if c.peer<0 and not (entity.creator or getattr(entity.admin_rights,'delete_messages',False)):
            raise denied()
        if c.peer>0 and getattr(entity,'bot',False):
            raise denied()
        period = full.ttl_period or 0
        scope = title_of(entity)
    else:
        period = (await c.rpc(M.GetDefaultHistoryTTLRequest())).period or 0
        scope = s('New chats only','Solo chats nuevos')
    options = [(0,s('Off','Desactivado'))]+[(n*86400,str(n)+' '+s('Days','Días')) for n in (1,2,3,4,5,6,7,14,21,30,60,90,120,150,180,365)]
    if period not in dict(options):
        options.append((period,str(period)+' s'))
    if page=='ttl_set':
        before = c.take(page)
        value = integer(c.args.get('period'),minimum=0)
        if before!=period or value not in dict(options):
            raise stale()
        c.take(page,once=True)
        if value!=period:
            await c.rpc(M.SetHistoryTTLRequest(peer,value) if c.peer else M.SetDefaultHistoryTTLRequest(value))
        return done(ttl_period=value)
    if page!='ttl':
        raise denied()
    return view(title,info=scope+'\n'+s('Only future messages are affected. To change an existing chat, open its profile.',
                            'Solo afecta a los mensajes futuros. Para cambiar un chat existente, abre su perfil.'),
                fields=[choices('period',title,options,period)],submit=action(c,s('Save','Guardar'),'ttl_set',period,confirm=scope))


async def friends(c,page):
    title = s('Close friends','Mejores amigos')
    data = await c.rpc(f.contacts.GetContactsRequest(hash=0))
    if not isinstance(data,t.contacts.Contacts):
        raise stale()
    users = {u.id:u for u in data.users if isinstance(u,t.User) and u.id!=c.me}
    if any(x.user_id not in users and x.user_id!=c.me for x in data.contacts):
        raise stale()
    old = frozenset(u.id for u in users.values() if u.close_friend)
    if page=='friends':
        offset,chosen,before = c.take(page) if 'token' in c.args else (0,set(old),old)
    elif page=='friends_set':
        offset,chosen,before,ids = c.take(page,once=True)
        if before!=old or not set(ids)<=users.keys():
            raise stale()
        for uid in ids:
            val = c.args.get(str(uid))
            if type(val) is not bool:
                raise stale()
            chosen.add(uid) if val else chosen.discard(uid)
        if chosen!=old:
            await c.rpc(f.contacts.EditCloseFriendsRequest(sorted(chosen)))
        return done()
    else:
        raise denied()
    if before!=old:
        raise stale()
    show = [u for u in users.values() if not (u.deleted or u.bot or c.restricted(None,u,u.id))]
    show.sort(key=lambda x:(x.id not in old,title_of(x).casefold(),x.id))
    items = show[offset:offset+35]
    buttons = []
    for step,label in ((-35,s('Previous','Anterior')),(35,s('Next','Siguiente'))):
        if 0<=offset+step<len(show):
            buttons.append(action(c,label,page,(offset+step,chosen,old)))
    fields = [field(str(u.id),title_of(u),u.id in chosen,'toggle') for u in items]
    return view(title,fields=fields,buttons=buttons,info=s('Save each page before moving on.','Guarda cada página antes de pasar a la siguiente.'),
                submit=action(c,s('Save','Guardar'),'friends_set',(offset,chosen,old,[u.id for u in items]),confirm=title) if items else None)


async def story(c,page):
    peer = c.peer or c.me
    if not peer:
        raise denied()
    target = await c.resolve(peer)
    own = peer==c.me
    entity = None
    if not own:
        entity = await c.client.get_entity(target)
        c.check()
        if (not isinstance(entity,t.Channel) or utils.get_peer_id(entity)!=peer or c.restricted(None,entity,peer)
                or not (entity.creator or getattr(entity.admin_rights,'edit_stories',False))):
            raise denied()
    title = s('Edit story','Editar historia')
    if page=='story_editor' and not c.args.get('story_id'):
        offset = c.take(page) if c.args.get('token') else 0
        data = await c.rpc(f.stories.GetStoriesArchiveRequest(target,offset,c.size))
        sources = people(data)
        rows = [row(stamp(x.date),(x.caption or '')[:128],act(title,page,{'story_id':x.id}))
                for x in data.stories if usable(c,x,entity,peer,sources)]
        more = action(c,s('More','Más'),page,data.stories[-1].id) if len(data.stories)>=c.size else None
        return view(title,rows,more=more)
    if page=='story_update':
        ident,before = c.take(page)
    elif page=='story_editor':
        ident = integer(c.args.get('story_id'))
    else:
        raise denied()
    item, = await resolved_items(c,target,[ident],entity,peer)
    snapshot = (item.caption,tuple(bytes(x) for x in item.entities or []),tuple(bytes(x) for x in item.privacy or []),getattr(getattr(item.media,'document',None),'id',None),
                getattr(getattr(item.media,'photo',None),'id',None),getattr(getattr(item,'music',None),'id',None))
    if page=='story_editor':
        fields = [field('caption',s('Caption','Texto'),item.caption or '','multiline'),
                  choices('format',s('Format','Formato'),[('keep',s('Keep','Conservar')),('plain',s('Plain','Sin formato')),
                          ('bold',s('Bold','Negrita')),('italic',s('Italic','Cursiva')),('spoiler','Spoiler')],'keep'),
                  field('media',s('New photo or video · Saved message ID','Nueva foto o vídeo · ID del mensaje guardado'),'','number'),
                  field('music',s('Music · Saved message ID (0 to remove)','Música · ID del mensaje guardado (0 para quitar)'),'','number')]
        if own:
            fields.append(choices('privacy',s('Audience','Audiencia'),[('keep',s('Keep','Conservar')),
                ('contacts',s('Contacts','Contactos')),('close',s('Close friends','Mejores amigos')),('everyone',s('Everyone','Todos'))],'keep'))
        return view(title,fields=fields,buttons=[act(s('Close friends','Mejores amigos'),'friends')] if own else [],
                    submit=action(c,s('Save','Guardar'),'story_update',(ident,snapshot),confirm=title+' · '+stamp(item.date)))
    if before!=snapshot:
        raise stale()
    args,values = c.args,{}
    text = args.get('caption',item.caption or '')
    style = args.get('format','keep')
    if not isinstance(text,str) or len(text)>2048 or style not in ('keep','plain','bold','italic','spoiler'):
        raise ValueError('Invalid caption.')
    if text!=(item.caption or '') or style!='keep':
        if style=='keep' and item.entities and text!=(item.caption or ''):
            raise ValueError(s('Choose the new formatting.', 'Elige el nuevo formato.'))
        values.update(caption=text,entities=formatted_entities(text,[(0,len(text),style,'')]) if text and style not in ('keep','plain') else [])
    rules = {'contacts':t.InputPrivacyValueAllowContacts,'close':t.InputPrivacyValueAllowCloseFriends,'everyone':t.InputPrivacyValueAllowAll}
    if own and args.get('privacy','keep')!='keep':
        values['privacy_rules'] = [rules[args['privacy']]()]
    for key in ('media','music'):
        if not args.get(key):
            continue
        if key=='music' and args[key]=='0':
            values[key] = t.InputDocumentEmpty()
            continue
        mid = integer(args[key])
        raw = await c.client.get_messages(c.me,ids=mid)
        c.check()
        if (not c.available(raw) or raw.id!=mid or utils.get_peer_id(raw.peer_id)!=c.me or raw.noforwards
                or raw.ttl_period or getattr(raw.media,'ttl_seconds',None)):
            raise denied()
        doc = getattr(raw.media,'document',None)
        if key=='music' and doc and any(isinstance(v,t.DocumentAttributeAudio) and not v.voice for v in doc.attributes):
            values[key] = utils.get_input_document(doc)
        elif key=='media' and (getattr(raw.media,'photo',None) or doc and doc.mime_type=='video/mp4'):
            values[key] = utils.get_input_media(raw.media)
        else:
            raise denied()
    if values:
        c.take(page,once=True)
        await c.rpc(f.stories.EditStoryRequest(target,ident,**values))
    return done()


async def personal(c,page):
    if page.startswith('protect'):
        return await protection(c,page)
    if page.startswith('ttl'):
        return await ttl(c,page)
    if page.startswith('friends'):
        return await friends(c,page)
    return await story(c,page)
