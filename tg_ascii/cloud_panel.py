"""Small typed views shared by desktop, web, native clients and compact readers."""
import asyncio
import base64
import calendar
from datetime import datetime, date, timedelta
import secrets
import time

from telethon import functions as f, types as t, utils
from .i18n import get_language, tr
from .peer_tools import is_secret_peer
from . import send_as


def s(en, es):
    return es if get_language().startswith('es') else tr(en)


def view(title, rows=(), **values):
    return dict(title=title, rows=list(rows), **values)


def act(title, page, args=None, **options):
    return dict(title=title, page=page, args=args or {}, **options)


def row(title, detail='', action=None, **values):
    return dict(title=title, detail=detail, **({'action':action} if action else {}), **values)


def field(key, label, value='', kind='text', **values):
    return dict(key=key, label=label, value=value, kind=kind, **values)


def choices(key, label, values, value=''):
    return field(key, label, str(value), 'choice',
                 options=[dict(title=str(title), value=str(code)) for code,title in values])


def done(**values):
    return dict(done=True, notice=s('Saved.', 'Guardado.'), **values)


def required(value, limit=256):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(s('Check the text and its length.', 'Revisa el texto y su longitud.'))
    return value.strip()


def integer(value, *, minimum=1, maximum=2**31-1):
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value)<=19:
        value = int(value)
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(s('Invalid value.', 'Valor no válido.'))
    return value


def stamp(value):
    return value.astimezone().strftime('%Y-%m-%d %H:%M') if isinstance(value, datetime) else ''


def title_of(person):
    return utils.get_display_name(person) or getattr(person,'username','') or str(person.id)


def people(data):
    return {utils.get_peer_id(x):x for field in ('users','chats') for x in getattr(data,field,()) or ()}


def photo(media):
    # Stripped thumbnails travel with the response. No download per row.
    doc = getattr(media,'photo',None) or getattr(media,'document',None) or media
    for size in getattr(doc,'sizes',None) or getattr(doc,'thumbs',None) or ():
        if isinstance(size,t.PhotoStrippedSize) and 3 < len(size.bytes) < 8192:
            raw = utils.stripped_photo_to_jpg(size.bytes)
            return {'thumb':'data:image/jpeg;base64,'+base64.b64encode(raw).decode('ascii')}
    return {}


class Context:
    def __init__(self, backend, peer, topic, args, validate, restricted):
        self.backend, self.client = backend, backend.client
        self.peer, self.topic, self.args = peer, topic, args
        self.check = validate or (lambda:None)
        self.restricted = restricted or (lambda *a:False)
        self.me = getattr(self.client,'_self_id',None)
        self.compact = args.get('compact') is True
        self.size = 12 if self.compact else 40

    async def resolve(self, peer=None):
        value = self.peer if peer is None else peer
        self.check()
        result = await self.client.get_input_entity(value)
        self.check()
        if isinstance(result,t.InputPeerSelf) and self.me == value:
            return result
        if utils.get_peer_id(result) != value:
            raise ValueError('Chat changed.')
        return result

    async def rpc(self, request):
        self.check()
        response = await self.client(request)
        self.check()
        if response is False:
            raise ValueError(s('Telegram refused this change.', 'Telegram rechazó el cambio.'))
        return response

    def token(self, kind, value):
        # Never pass access hashes, web session identifiers or payment authority to a view.
        cache = self.backend.__dict__.setdefault('_panel_tokens', {})
        while len(cache) >= 512:
            cache.pop(next(iter(cache)))
        key = secrets.token_urlsafe(16)
        cache[key] = (self.peer, self.topic, kind, time.monotonic()+900, value)
        return key

    def take(self, kind, *, once=False, key='token'):
        token = required(self.args.get(key),64)
        cache = self.backend.__dict__.get('_panel_tokens', {})
        entry = cache.get(token)
        if not entry or entry[:3] != (self.peer,self.topic,kind) or entry[3] < time.monotonic():
            raise ValueError(s('Open this screen again.', 'Vuelve a abrir esta pantalla.'))
        if once:
            del cache[token]
        return entry[4]

    def available(self, msg, entities=None):
        if not isinstance(msg,t.Message) or not msg.peer_id or not msg.id:
            return False
        peer = utils.get_peer_id(msg.peer_id)
        return not self.restricted(msg, (entities or {}).get(peer), peer)


def public_posts_enabled(backend):
    """Use the verified profile of this session, never another window's cached plan."""
    profile = getattr(backend, 'account_profile', None)
    if not callable(getattr(profile, 'snapshot', None)):
        return False
    info = profile.snapshot()
    owner = info.get('user_id')
    session = getattr(backend.client, '_self_id', None)
    return (info.get('verified') is True and info.get('premium') is True
            and type(owner) is int and owner > 0 and session in (None, owner))


def home(c):
    if not c.peer:
        items = [('privacy',s('Privacy','Privacidad'))]
        if public_posts_enabled(c.backend):
            items.append(('posts',s('Public posts','Publicaciones públicas')))
        items.extend([('stories',s('Story albums','Álbumes de historias')),('business','Telegram Business')])
    else:
        items = [('calendar',s('Media calendar','Calendario multimedia'))]
        entity = getattr(c.backend,'_capability_entities',{}).get(c.peer)
        channel = utils.resolve_id(c.peer)[1] == t.PeerChannel
        if c.peer>0 or channel:
            items.append(('albums',s('Story albums','Álbumes de historias')))
        if c.peer>0 and c.peer != c.me and not getattr(entity,'bot',False):
            items.append(('shortcuts',s('Quick replies','Respuestas rápidas')))
        if channel:
            items.append(('identity',s('Send as','Enviar como')))
        if c.peer<0 and (entity is None or getattr(entity,'creator',False) or getattr(entity,'admin_rights',None)):
            items.append(('admin',s('Requests and recent actions','Solicitudes y acciones recientes')))
        from .capability_cache import cached_stats
        if channel and cached_stats(c.backend,c.peer):
            items.append(('stats',s('Statistics','Estadísticas')))
    if not c.peer:
        items.extend([('ttl',s('Auto-delete messages','Autoeliminar mensajes')),
                      ('story_editor',s('Edit story','Editar historia')),('friends',s('Close friends','Mejores amigos'))])
    else:
        if c.peer!=c.me and not getattr(entity,'bot',False):
            items.extend([('ttl',s('Auto-delete messages','Autoeliminar mensajes')),('protect',s('Content protection','Protección del contenido'))])
        if c.peer<0 and not getattr(entity,'broadcast',False):
            items.append(('tags',s('Member tags','Etiquetas de miembros')))
        if getattr(entity,'forum',False) or c.topic or c.peer in getattr(c.backend,'_unified_forums',{}) and getattr(c.backend,'_unified_forums',{}).get(c.peer):
            items.append(('forum_view',s('Forum view','Vista del foro')))
        if c.peer<0 and (getattr(entity,'creator',False) or getattr(entity,'admin_rights',None)):
            items.append(('invites',s('Invite links','Enlaces de invitación')))
            if channel and not getattr(entity,'broadcast',False):
                items.append(('moderation',s('Moderation','Moderación')))
    return view(s('Telegram tools','Herramientas de Telegram'),
                [row(label,action=act(label,key)) for key,label in items])


async def privacy(c, page):
    a=c.args
    main=s('Blocked users','Usuarios bloqueados')
    hidden=s('Hide stories from','Ocultar historias a')
    sites=s('Connected websites','Sitios conectados')
    if page=='privacy':
        return view(s('Privacy','Privacidad'),[row(title,action=act(title,scope)) for title,scope in
                    [(main,'blocked'),(hidden,'excluded'),(sites,'websites')]])
    if page=='websites':
        data = await c.rpc(f.account.GetWebAuthorizationsRequest())
        users=people(data)
        rows=[]
        for auth in data.authorizations:
            bot=users.get(auth.bot_id)
            caption=' · '.join(filter(None,[title_of(bot) if bot else '',auth.browser,auth.platform,stamp(auth.date_active)]))
            quit=act(s('Log out','Cerrar sesión'),'revoke_site',{'token':c.token('revoke_site',auth.hash)},
                     confirm=s('Disconnect this site?','¿Desconectar este sitio?')+' '+auth.domain,danger=True,refresh=True)
            rows.append(row(auth.domain,caption,quit))
        return view(sites,rows)
    if page=='revoke_site':
        await c.rpc(f.account.ResetWebAuthorizationRequest(c.take(page,once=True)))
        return done()
    if page=='unblock':
        peer,stories=c.take(page,once=True)
        dest=await c.resolve(peer)
        await c.rpc(f.contacts.UnblockRequest(dest,my_stories_from=stories))
        return done()
    if page=='block':
        q=required(a.get('query'),64)
        person=await c.client.get_entity(q if not q.isdecimal() else int(q))
        c.check()
        if not isinstance(person,t.User) or person.id==c.me or c.restricted(None,person,person.id):
            raise ValueError(s('Choose another user.','Elige otro usuario.'))
        name=title_of(person)
        stories=a.get('stories') is True
        confirm=act(hidden if stories else s('Block','Bloquear'),'confirm_block',
                    {'token':c.token('confirm_block',(person.id,stories))},confirm=name+' · '+(hidden if stories else main),danger=True)
        return view(name,[row(name,avatar=person.id)],buttons=[confirm],replace=True)
    if page=='confirm_block':
        peer,stories=c.take(page,once=True)
        await c.rpc(f.contacts.BlockRequest(await c.resolve(peer),my_stories_from=stories))
        return done()
    stories=page=='excluded'
    title=hidden if stories else main
    query=str(a.get('q','')).strip()[:80]
    offset=integer(a.get('offset',0),minimum=0)
    rows=[]
    # Page even a sparse local name filter so it never downloads an entire list.
    data=await c.rpc(f.contacts.GetBlockedRequest(offset,50,my_stories_from=stories))
    people_by_id=people(data)
    for blocked in data.blocked:
        ident=utils.get_peer_id(blocked.peer_id)
        entity=people_by_id.get(ident)
        name=title_of(entity) if entity else str(ident)
        username=getattr(entity,'username','') or ''
        if query.casefold() not in (name+' '+username).casefold() or c.restricted(None,entity,ident):
            continue
        label=s('Allow stories','Permitir historias') if stories else s('Unblock','Desbloquear')
        remove=act(label,'unblock',{'token':c.token('unblock',(ident,stories))},confirm=label+' · '+name,refresh=True)
        rows.append(row(name,('@'+username if username else '')+' '+stamp(blocked.date),remove,avatar=ident))
    pos=offset+len(data.blocked)
    result=view(title,rows,fields=[field('q',s('Search','Buscar'),query)],
                submit=act(s('Search','Buscar'),page,replace=True),
                buttons=[act(s('Add','Añadir'),'block_user',{'stories':stories})])
    if data.blocked and pos<getattr(data,'count',pos):
        result['more']=act(s('Load more','Cargar más'),page,{'offset':pos,'q':query})
    return result


async def identity(c):
    target,options = await send_as.options(c.backend,c.peer)
    c.check()
    queue=getattr(c.backend,'pending_actions',None)
    if 'pending' in c.args:
        if c.compact or not queue:
            raise PermissionError('Read only')
        record,cancel=c.take('retry_author',once=True,key='pending')
        if record not in queue.records or record.error!='sender':
            raise ValueError('Item changed.')
        if cancel:
            queue.cancel(record.key)
        else:
            if record.sender_id not in options:
                raise PermissionError('Sender unavailable.')
            if queue.lock.locked() or queue.offline():
                raise ValueError('Unable to deliver.')
            record.error=''
            await queue.flush()
            c.check()
            if record in queue.records:
                record.error='sender'
                queue.save()
                raise ValueError('Unable to deliver.')
        return done()
    chosen=c.args.get('choose')
    if chosen is not None:
        if c.compact:
            raise PermissionError('Read only')
        sender,remember=c.take('sender',once=True)
        person=options.get(sender)
        if person is None or c.restricted(None,person,sender):
            raise PermissionError('Sender unavailable.')
        name=title_of(person)
        if remember:
            await c.rpc(f.messages.SaveDefaultSendAsRequest(target,utils.get_input_peer(person)))
            c.backend.__dict__.setdefault('_default_authors',{})[c.peer]=(sender,name)
        send_as.choose(c.backend,c.peer,sender,name,once=not remember)
        return done(sender_id=sender,sender_name=name)
    # Fetch the server default only when explicitly opening this selector.
    data=await c.rpc(f.channels.GetFullChannelRequest(target))
    default=getattr(data.full_chat,'default_send_as',None)
    current=utils.get_peer_id(default) if default else c.me
    if current in options:
        item=(current,title_of(options[current]))
        c.backend.__dict__.setdefault('_default_authors',{})[c.peer]=item
        if c.peer not in getattr(c.backend,'_single_authors',()):
            send_as.choose(c.backend,c.peer,*item)
    selected=send_as.selection(c.backend,c.peer)[0] or current
    rows=[]
    for ident,person in options.items():
        if c.restricted(None,person,ident):
            continue
        label=title_of(person)
        actions=[]
        if not c.compact:
            actions=[act(s('Next message','Siguiente mensaje'),'identity',
                         {'choose':True,'token':c.token('sender',(ident,False))}),
                     act(s('Remember in this chat','Recordar en este chat'),'identity',
                         {'choose':True,'token':c.token('sender',(ident,True))},
                         confirm=label+' · '+s('Also affects reactions and votes.','También afecta a reacciones y votos.'))]
        rows.append(row(label,action=actions[0] if actions else None,actions=actions[1:],avatar=ident,selected=ident==selected))
    if queue and not c.compact:
        from .pending_actions import _destination, LABELS
        for record in queue.records:
            if record.error!='sender' or _destination(record.method,record.args,record.kwargs)!=c.peer:
                continue
            name=title_of(options[record.sender_id]) if record.sender_id in options else str(record.sender_id)
            title=tr(LABELS.get(record.method,record.method))+' · '+name
            actions=[]
            for cancel,label in ((False,tr('Try to send now')),(True,tr('Cancel'))):
                if not cancel and record.sender_id not in options:
                    continue
                args={'pending':c.token('retry_author',(record,cancel))}
                actions.append(act(label,'identity',args,refresh=True,confirm=label+' · '+title+'?',danger=cancel))
            rows.append(row(title,s('Permission denied.', 'Permiso denegado.'),actions=actions))
    return view(s('Send as','Enviar como'),rows,info=s('Choose a sender for the next message or remember it in this chat.',
                'Elige un remitente para el siguiente mensaje o guárdalo para este chat.') if not c.compact else '')


async def posts(c,page):
    # Cover stale tools windows, pagination and payment confirmations too.
    if not public_posts_enabled(c.backend):
        raise PermissionError(s('Telegram Premium', 'Telegram Premium'))
    a=c.args
    title=s('Public posts','Publicaciones públicas')
    find=s('Search for free','Buscar gratis')
    if page=='posts':
        return view(title,fields=[field('query',s('Search public channels','Buscar en canales públicos'))],
                    submit=act(find,'post_results'), info=s('Only on request. No automatic charges.',
                    'Solo se busca al pulsar el botón. Sin cargos automáticos.'))
    cursor=a.get('cursor')
    rate,peer,offset=0,t.InputPeerEmpty(),0
    if cursor:
        # Telegram exempts every subsequent page, even after the last daily slot.
        # Only an account-bound cursor from an actual result may take this path.
        query,rate,peer,offset,flood=c.take('posts',key='cursor')
    elif page=='post_paid':
        query,price=c.take('post_paid',once=True)
    else:
        query=required(a.get('query'),256)
    if not cursor:
        flood=await c.rpc(f.channels.CheckSearchPostsFloodRequest(query=query))
    paid=None
    if not cursor and not flood.query_is_free and flood.remains<=0:
        amount=int(flood.stars_amount)
        if page=='post_paid' and not cursor and price==amount and amount>0:
            paid=price
        else:
            wait=stamp(flood.wait_till) if isinstance(flood.wait_till,datetime) else (
                stamp(datetime.fromtimestamp(flood.wait_till)) if flood.wait_till else '')
            label=s('Search for','Buscar por')+f' {amount} ⭐'
            buttons=[] if amount<=0 or cursor else [act(label,'post_paid',{'token':c.token('post_paid',(query,amount))},
                              confirm=label+' · '+query+'?',replace=True)]
            return view(title,info=s('No free searches left.','No quedan búsquedas gratuitas.')+' '+wait,buttons=buttons)
    if not public_posts_enabled(c.backend):
        raise PermissionError(s('Telegram Premium', 'Telegram Premium'))
    result=await c.rpc(f.channels.SearchPostsRequest(rate,peer,offset,c.size,query=query,allow_paid_stars=paid))
    entities=people(result)
    rows=[]
    for msg in result.messages:
        if not c.available(msg,entities) or not isinstance(msg.peer_id,t.PeerChannel):
            continue
        source=utils.get_peer_id(msg.peer_id)
        channel=entities.get(source)
        if not channel or not (getattr(channel,'username',None) or any(
                u.active for u in getattr(channel,'usernames',None) or [])):
            continue
        rows.append(row(title_of(channel),stamp(msg.date)+' · '+(msg.message or '')[:360],
                        act(s('Open','Abrir'),'open_post',{'token':c.token('post',(source,msg.id,title_of(channel)))}),
                        avatar=source, report=dict(peer=source,id=msg.id), **photo(msg.media)))
    quota=getattr(result,'search_flood',None) or flood
    data=view(title,rows,info=query+' · '+s('Free searches left','Búsquedas gratuitas disponibles')+f' {quota.remains}/{quota.total_daily}')
    if result.messages and getattr(result,'next_rate',None) is not None:
        last=result.messages[-1]
        entity=entities.get(utils.get_peer_id(last.peer_id)) if last.peer_id else None
        if entity and (last.id!=offset or result.next_rate!=rate or utils.get_peer_id(entity)!=utils.get_peer_id(peer)):
            value=(query,result.next_rate,utils.get_input_peer(entity,check_hash=False),last.id,quota)
            data['more']=act(s('Load more','Cargar más'),'post_results',{'cursor':c.token('posts',value)})
    return data


def month_at(value):
    first=date.today().replace(day=1) if not value else date.fromisoformat(required(value,7)+'-01')
    if first.year<2013 or first.year>date.today().year+1:
        raise ValueError('Invalid month.')
    return first


def midnight(day):
    return datetime.combine(day,datetime.min.time()).astimezone()


async def media_calendar(c,page):
    a=c.args
    dest=await c.resolve()
    name=s('Media calendar','Calendario multimedia')
    prev=s('Previous month','Mes anterior')
    nxt=s('Next month','Mes siguiente')
    if page=='month':
        a={**a,'month':date.fromisoformat(required(a.get('date'),10)).strftime('%Y-%m')}
    day=date.fromisoformat(required(a.get('date'),10)) if page=='day' else None
    first=day or month_at(a.get('month'))
    end=first+timedelta(days=1 if day else calendar.monthrange(first.year,first.month)[1])
    offset=integer(a.get('offset',0),minimum=0)
    media=t.InputMessagesFilterPhotoVideo()
    rows=[]
    source=a.get('saved_peer')
    saved=None
    if source is not None:
        if c.me!=c.peer or c.topic is not None or type(source) is not int or not source or is_secret_peer(source):
            raise ValueError('Invalid origin.')
        saved=await c.resolve(source)
    if day or c.topic is not None:
        # The calendar RPC has no topic field. Restrict on the server and verify each row too.
        data=await c.rpc(f.messages.SearchRequest(dest,'',media,midnight(first)-timedelta(seconds=1),midnight(end),
                            offset,0,c.size if day else 100,0,0,0,top_msg_id=c.topic,saved_peer_id=saved))
    else:
        data=await c.rpc(f.messages.GetSearchResultsCalendarRequest(dest,media,offset,midnight(end),saved_peer_id=saved))
    entities=people(data)
    valid=[]
    for msg in data.messages:
        if not c.available(msg,entities) or utils.get_peer_id(msg.peer_id)!=c.peer or not msg.date:
            continue
        if c.topic:
            from .mentions import topic_of
            if topic_of(msg)!=c.topic:
                continue
        if first<=msg.date.astimezone().date()<end:
            valid.append(msg)
    base={'saved_peer':source} if saved else {}
    if day:
        from .forum_topics import message_topic
        # A day in a forum-wide calendar can contain several topics, including General.
        entity=entities.get(c.peer) or getattr(c.backend,'_capability_entities',{}).get(c.peer)
        forum=bool(getattr(entity,'forum',False))
        for msg in valid:
            destination=c.topic or message_topic(msg,forum)
            title=stamp(msg.date)
            rows.append(row(title,(msg.message or '')[:160],act(s('Open','Abrir'),'open_media',
                {'token':c.token('media',(msg.id,destination))}),**photo(msg.media)))
        result=view(day.isoformat(),rows)
        if len(data.messages)>=c.size and data.messages[-1].id!=offset:
            result['more']=act(s('Load more','Cargar más'),'day',dict(base,date=day.isoformat(),offset=data.messages[-1].id))
        return result
    days={}
    for msg in valid:
        when=msg.date.astimezone().date()
        if when not in days:
            days[when]=[msg,0]
        days[when][1]+=1
    for period in getattr(data,'periods',()):
        for when,(msg,_) in days.items():
            if period.min_msg_id<=msg.id<=period.max_msg_id:
                days[when][1]=max(days[when][1],period.count)
                break
    for when,(msg,count) in sorted(days.items()):
        rows.append(row(when.isoformat(),str(count),act(when.isoformat(),'day',dict(base,date=when.isoformat())),
                        day=when.day,**photo(msg.media)))
    buttons=[]
    for label,month in [(prev,first-timedelta(days=1)),(nxt,end)]:
        if date(2013,1,1)<=month<=date.today():
            buttons.append(act(label,'calendar',dict(base,month=month.strftime('%Y-%m')),replace=True))
    result=view(name,rows,month=first.strftime('%Y-%m'),buttons=buttons,
                fields=[field('date',s('Go to date','Ir a fecha'),min(end-timedelta(days=1),date.today()).isoformat(),'date')],
                submit=act(s('Go to day','Ver día'),'day',base))
    if c.topic and len(data.messages)==100 and data.messages[-1].id!=offset:
        result['more']=act(s('Load older dates','Cargar fechas anteriores'),'calendar',
                           {'month':first.strftime('%Y-%m'),'offset':data.messages[-1].id})
    return result


async def panel(backend,page,peer=0,topic_id=None,args=None,*,validate=None,restricted=None,story_row=None,documents=None):
    if (type(peer) is not int or is_secret_peer(peer) or not isinstance(page,str) or len(page)>36
            or args is not None and (not isinstance(args,dict) or len(args)>48)
            or topic_id is not None and (type(topic_id) is not int or not 0<topic_id<2**31
                                         or utils.resolve_id(peer)[1]!=t.PeerChannel)):
        raise ValueError('Invalid context.')
    c=Context(backend,peer,topic_id,args or {},validate,restricted)
    c.check()
    if c.compact and page not in ('identity','calendar','day','open_media','shortcuts','shortcut','quick_send',
                                 'gif','gif_apply','forum_view','forum_timeline','forum_open','effects','status_style'):
        raise PermissionError('Unavailable on watch.')
    if peer and c.restricted(None,None,peer):
        raise PermissionError('Chat unavailable.')
    async with asyncio.timeout(45):
        if page in ('home','tools'):
            result=home(c)
        elif page in ('status_style','compose','compose_review','compose_send','effects','gif','gif_apply',
                      'inline_search','inline_more','inline_send'):
            from .cloud_compose import compose
            result=await compose(c,page,documents or {})
        elif page.startswith(('tag','invite','forum_','moderation')):
            from .cloud_groups import groups
            result=await groups(c,page)
        elif page in ('protect','protect_set','ttl','ttl_set','story_editor','story_update','friends','friends_set'):
            from .cloud_personal import personal
            result=await personal(c,page)
        elif page=='block_user':
            result=view(s('Add','Añadir'),fields=[field('query',s('Username','Nombre de usuario'))],
                        submit=act(s('Continue','Continuar'),'block',{'stories':c.args.get('stories') is True},replace=True))
        elif page in ('privacy','websites','revoke_site','blocked','excluded','block','confirm_block','unblock'):
            result=await privacy(c,page)
        elif page=='request_profile':
            ident,name=c.take('request_profile')
            if c.restricted(None,None,ident):
                raise PermissionError('Unavailable.')
            result={'open':dict(peer=ident,profile=True,name=name,kind='user')}
        elif page=='identity':
            result=await identity(c)
        elif page in ('posts','post_results','post_paid'):
            result=await posts(c,page)
        elif page in ('calendar','day','month') and peer:
            result=await media_calendar(c,page)
        elif page in ('open_post','open_media'):
            if page=='open_post':
                source,ident,name=c.take('post')
            else:
                source,name=peer,''
                ident,topic_id=c.take('media')
            if c.restricted(None,None,source):
                raise PermissionError('Unavailable')
            result={'open':dict(peer=source,id=ident,topic_id=topic_id)}
            if name:
                result['open'].update(name=name,kind='channel')
        elif page in ('stories','albums','album','archive','story','story_edit','story_add','story_remove',
                      'album_create','album_delete','album_order','album_rename','album_save','album_cover','album_move'):
            from .cloud_stories import stories
            result=await stories(c,page,story_row)
        elif page in ('admin','requests','resolve_join','log','stats','graph','post_stats'):
            from .cloud_admin import admin
            result=await admin(c,page)
        elif page in ('business','shortcuts','shortcut','quick_send','quick_create','quick_save','quick_name',
                      'quick_delete','quick_order','quick_remove','quick_edit','quick_add','greeting','away',
                      'business_rule','links','link','link_save','link_delete'):
            from .cloud_business import business
            result=await business(c,page)
        else:
            raise ValueError('Unknown screen.')
    c.check()
    return result
