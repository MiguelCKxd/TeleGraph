"""Server managed shortcuts, automated replies and business chat links."""
import re
import secrets
from datetime import datetime
from telethon import functions as f, types as t, utils
from .cloud_panel import act, choices, done, field, integer, required, row, s, title_of, view


def label():
    return s('Quick replies','Respuestas rápidas')


def save(page, args=None):
    return act(s('Save','Guardar'), page, args)


def remove(page, args, title):
    return act(s('Delete','Eliminar'),page,args,danger=True,refresh=True,
               confirm=s('Delete permanently?','¿Eliminar definitivamente?')+' '+title)


def name(value):
    text=required(value,32).lstrip('/')
    if not re.fullmatch(r'\w{1,32}',text):
        raise ValueError(s('Use letters, numbers or underscores.','Usa letras, números o guiones bajos.'))
    return text


def formatted(value, old=None):
    from telethon.extensions import markdown
    if old and value==display(old):
        return old.message,old.entities
    return markdown.parse(required(value,4096))


def display(msg):
    from telethon.extensions import markdown
    return markdown.unparse(msg.message or '',msg.entities or [])


async def shortcut_list(c):
    data=await c.rpc(f.messages.GetQuickRepliesRequest(0))
    return list(data.quick_replies),{m.id:m for m in data.messages if isinstance(m,t.Message)}


async def private(c):
    if c.topic or c.peer<=0 or c.peer==c.me:
        raise ValueError(s('Choose a private chat.','Elige un chat privado.'))
    person=await c.client.get_entity(c.peer)
    c.check()
    if (not isinstance(person,t.User) or person.id!=c.peer or person.bot or person.deleted
            or person.is_self or c.restricted(None,person,c.peer)):
        raise ValueError(s('Choose a private chat.','Elige un chat privado.'))
    return person


def preview(msg):
    return ('📎 ' if msg.media else '')+(msg.message or '')[:350]


def fingerprint(messages):
    return [(m.id, m.edit_date, m.message, getattr(getattr(m.media,'document',None),'id',None),
             getattr(getattr(m.media,'photo',None),'id',None),[bytes(e) for e in m.entities or []]) for m in messages]


async def quick_messages(c, ident):
    data=await c.rpc(f.messages.GetQuickReplyMessagesRequest(ident,0))
    items=sorted((m for m in data.messages if isinstance(m,t.Message)),key=lambda m:m.id)
    if len(items)!=len(data.messages) or any(c.restricted(m,None,c.me) for m in items):
        raise PermissionError('Unavailable message.')
    return items


async def shortcuts(c,page):
    a=c.args
    if c.peer and page in ('shortcuts','shortcut','quick_send'):
        person=await private(c)
    if c.compact and not c.peer:
        raise PermissionError('Private chat required.')
    if page=='shortcuts':
        items,top=await shortcut_list(c)
        rows=[]
        order=[q.shortcut_id for q in items]
        for i,item in enumerate(items):
            msg=top.get(item.top_message)
            if (msg and c.restricted(msg,None,c.me)) or c.compact and (item.count!=1 or not msg or msg.media or len(msg.message or '')>500):
                continue
            args={'id':item.shortcut_id}
            buttons=[]
            if not c.compact:
                for delta,arrow in ((-1,'↑'),(1,'↓')):
                    if 0<=i+delta<len(order):
                        buttons.append(act(arrow,'quick_order',{'token':c.token('order',(order,i,i+delta))},refresh=True))
                buttons.append(remove('quick_delete',{'token':c.token('delete',item.shortcut_id)},'/'+item.shortcut))
            rows.append(row('/'+item.shortcut, str(item.count)+' · '+(preview(msg) if msg else ''),
                            act(s('Preview','Vista previa'),'shortcut',args),actions=buttons))
        return view(label(),rows,buttons=[] if c.compact else [act(s('New reply','Nueva respuesta'),'quick_create')])
    if page=='quick_order':
        order,i,j=c.take('order',once=True)
        if order!=[q.shortcut_id for q in (await shortcut_list(c))[0]]:
            raise ValueError('List changed.')
        order=list(order)
        order[i],order[j]=order[j],order[i]
        await c.rpc(f.messages.ReorderQuickRepliesRequest(order))
        return done()
    if page=='quick_delete':
        await c.rpc(f.messages.DeleteQuickReplyShortcutRequest(c.take('delete',once=True)))
        return done()
    if page=='quick_send':
        ident,snapshot=c.take('send',once=True)
        messages=await quick_messages(c,ident)
        if (not messages or fingerprint(messages)!=snapshot or c.compact and
                (len(messages)!=1 or messages[0].media or len(messages[0].message or '')>500)):
            raise ValueError(s('Preview the updated reply first.','Revisa antes la respuesta actualizada.'))
        dest=utils.get_input_peer(person)
        await c.rpc(f.messages.SendQuickReplyMessagesRequest(dest,ident,[m.id for m in messages],
                                                            [secrets.randbits(63) for m in messages]))
        return dict(done=True,notice=s('Sent.','Enviado.'))
    if page=='quick_remove':
        ident,mid=c.take('remove',once=True)
        await c.rpc(f.messages.DeleteQuickReplyMessagesRequest(ident,[mid]))
        return done()
    if page=='quick_name':
        await c.rpc(f.messages.EditQuickReplyShortcutRequest(c.take('rename',once=True),name(a.get('name'))))
        return done()
    if page=='quick_save':
        ident,old=c.take('edit')
        saved=str(a.get('attachment','')).strip()
        text=a.get('body','')
        body,entities=formatted(text,old) if not saved or text.strip() else ('',None)
        media=None
        if saved:
            source=await c.client.get_messages('me',ids=integer(saved))
            c.check()
            if (not isinstance(source,t.Message) or source.noforwards or not source.peer_id
                    or utils.get_peer_id(source.peer_id)!=c.me or c.restricted(source,None,c.me)
                    or not isinstance(source.media,(t.MessageMediaDocument,t.MessageMediaPhoto))
                    or getattr(source.media,'ttl_seconds',None)):
                raise ValueError('Unavailable attachment.')
            media=utils.get_input_media(source.media)
        dest=t.InputPeerSelf()
        if old:
            req=f.messages.EditMessageRequest(dest,old.id,message=body,media=media,entities=entities,
                                               quick_reply_shortcut_id=ident)
        else:
            shortcut=t.InputQuickReplyShortcutId(ident) if ident else t.InputQuickReplyShortcut(name(a.get('name')))
            params=dict(message=body,entities=entities,quick_reply_shortcut=shortcut)
            req=(f.messages.SendMediaRequest(dest,media,**params) if media else f.messages.SendMessageRequest(dest,**params))
        # Keep the form usable after validation errors, but only one submit may write.
        c.take('edit',once=True)
        await c.rpc(req)
        return done()
    if page in ('quick_create','quick_add','quick_edit'):
        ident=None if page=='quick_create' else integer(a.get('id'))
        old=c.take('original') if page=='quick_edit' else None
        if old:
            ident,old=old
        fields=[] if ident else [field('name',s('Shortcut','Atajo'))]
        fields.extend([field('body',s('Message · Markdown','Mensaje · Markdown'),display(old) if old else '','multiline'),
                       field('attachment',s('Optional file from Saved Messages · Message ID',
                                            'Archivo opcional de Mensajes guardados · ID del mensaje'),'','number')])
        return view(label(),fields=fields,submit=save('quick_save',{'token':c.token('edit',(ident,old))}))
    ident=integer(a.get('id'))
    items,_=await shortcut_list(c)
    item=next((x for x in items if x.shortcut_id==ident),None)
    if not item:
        raise ValueError('Shortcut unavailable.')
    messages=await quick_messages(c,ident)
    if len(messages)!=item.count or c.compact and (len(messages)!=1 or messages[0].media or len(messages[0].message or '')>500):
        raise ValueError('Review on phone.')
    rows=[]
    for msg in messages:
        action=act(s('Edit','Editar'),'quick_edit',{'id':ident,'token':c.token('original',(ident,msg))}) if not c.compact else None
        rows.append(row(str(msg.id),('📎 ' if msg.media else '')+(msg.message or ''),action,
                        actions=[] if c.compact else [remove('quick_remove',{'token':c.token('remove',(ident,msg.id))},preview(msg))]))
    reply=view('/'+item.shortcut,rows,buttons=[])
    if c.peer and messages:
        reply['buttons'].append(act(s('Send','Enviar'),'quick_send',{'token':c.token('send',(ident,fingerprint(messages)))},
                                    confirm=s('Send to','Enviar a')+' '+title_of(person)+' · /'+item.shortcut+'?'))
    if not c.compact:
        reply['buttons'].append(act(s('Add message','Añadir mensaje'),'quick_add',{'id':ident}))
        reply.update(fields=[field('name',s('Shortcut','Atajo'),item.shortcut)],
                     submit=act(s('Rename','Renombrar'),'quick_name',{'token':c.token('rename',ident)},refresh=True))
    return reply


async def links(c,page):
    title=s('Chat links','Enlaces de chat')
    if page=='link_delete':
        await c.rpc(f.account.DeleteBusinessChatLinkRequest(c.take('delete_link',once=True)))
        return done()
    if page=='link_save':
        old=c.take('link_edit')
        body,entities=formatted(c.args.get('message'),old)
        value=t.InputBusinessChatLink(body,entities,str(c.args.get('title','')).strip()[:128] or None)
        req=(f.account.EditBusinessChatLinkRequest(old.link.rsplit('/',1)[-1],value) if old
             else f.account.CreateBusinessChatLinkRequest(value))
        c.take('link_edit',once=True)
        link=await c.rpc(req)
        return dict(done=True,notice=link.link)
    if page=='link':
        old=c.take('link') if 'token' in c.args else None
        return view(title,info=old.link if old else '',fields=[
            field('title',s('Title','Título'),old.title or '' if old else ''),
            field('message',s('Suggested message · Markdown','Mensaje sugerido · Markdown'),
                  display(old) if old else '','multiline')],submit=save('link_save',{'token':c.token('link_edit',old)}))
    data=await c.rpc(f.account.GetBusinessChatLinksRequest())
    return view(title,[row(link.title or link.link,link.link+' · '+str(link.views)+'\n'+link.message,
                           act(s('Edit','Editar'),'link',{'token':c.token('link',link)}),
                           actions=[remove('link_delete',{'token':c.token('delete_link',link.link.rsplit('/',1)[-1])},link.link)])
                       for link in data.links], buttons=[act(s('Create link','Crear enlace'),'link')])


def categories():
    return [('existing_chats',s('Existing chats','Chats existentes')),('new_chats',s('New chats','Chats nuevos')),
            ('contacts',s('Contacts','Contactos')),('non_contacts',s('Non-contacts','Otros usuarios'))]


def local(value):
    if not value:
        return ''
    if type(value) is int:
        value=datetime.fromtimestamp(value)
    return value.astimezone().strftime('%Y-%m-%d %H:%M')


async def rules(c,page):
    a=c.args
    if page=='business_rule' and 'approval' in a:
        request,snapshot=c.take('approval',once=True,key='approval')
        if snapshot is not None:
            current=await quick_messages(c,request.message.shortcut_id)
            if snapshot!=fingerprint(current):
                raise ValueError(s('Preview the updated reply first.','Revisa antes la respuesta actualizada.'))
        await c.rpc(request)
        return done()
    if page=='business_rule':
        away=c.take('rule')
        update=f.account.UpdateBusinessAwayMessageRequest if away else f.account.UpdateBusinessGreetingMessageRequest
        summary=[]
        message=snapshot=None
        if a.get('on') is True:
            ident=integer(a.get('shortcut'))
            items,_=await shortcut_list(c)
            item=next((x for x in items if x.shortcut_id==ident),None)
            if not item:
                raise ValueError(s('Choose a reply first.','Elige primero una respuesta.'))
            messages=await quick_messages(c,ident)
            if not messages or len(messages)!=item.count:
                raise ValueError(s('Preview the updated reply first.','Revisa antes la respuesta actualizada.'))
            snapshot=fingerprint(messages)
            for index,msg in enumerate(messages,1):
                summary.append(row('/'+item.shortcut+f' · {index}/{item.count}',
                                   ('📎 ' if msg.media else '')+(msg.message or '')))
            flags={k:a.get(k) is True for k,_ in categories()}
            names=[v for k,v in categories() if flags[k]]
            users=[]
            user_ids=list(dict.fromkeys(x.strip() for x in str(a.get('users','')).split(',') if x.strip()))
            if len(user_ids)>100:
                raise ValueError('Too many recipients.')
            for uid in user_ids:
                target=uid if re.fullmatch(r'@[a-zA-Z0-9_]{1,32}',uid) else integer(uid,maximum=2**52)
                user=await c.client.get_entity(target)
                c.check()
                if not isinstance(user,t.User) or user.is_self or user.bot or c.restricted(None,user,user.id):
                    raise ValueError('Invalid recipient.')
                users.append(utils.get_input_user(user))
                names.append(title_of(user))
            exclude=a.get('exclude') is True
            if not names and not exclude:
                raise ValueError(s('Choose recipients.','Selecciona destinatarios.'))
            recipients=t.InputBusinessRecipients(**flags,users=users or None,exclude_selected=exclude)
            summary.append(row(s('Everyone except','Todos excepto') if exclude else s('Only','Solo'),
                               ', '.join(names) or s('No exceptions','Sin excepciones')))
            if away:
                mode=a.get('mode')
                if mode=='custom':
                    start,end=[datetime.strptime(required(a.get(k),16),'%Y-%m-%d %H:%M').astimezone() for k in ('start','end')]
                    if end<=start:
                        raise ValueError('Invalid interval.')
                    schedule=t.BusinessAwayMessageScheduleCustom(start,end)
                    interval=local(start)+' – '+local(end)
                elif mode=='outside':
                    schedule=t.BusinessAwayMessageScheduleOutsideWorkHours()
                    interval=s('Outside business hours','Fuera del horario comercial')
                elif mode=='always':
                    schedule=t.BusinessAwayMessageScheduleAlways()
                    interval=s('Always','Siempre')
                else:
                    raise ValueError('Invalid schedule.')
                offline=a.get('offline') is True
                summary.append(row(interval,s('Only when offline','Solo sin conexión') if offline else ''))
                message=t.InputBusinessAwayMessage(ident,schedule,recipients,offline_only=offline)
            else:
                days=integer(a.get('days'))
                if days not in (7,14,21,28):
                    raise ValueError('Invalid interval.')
                summary.append(row(str(days)+' '+s('days','días')))
                message=t.InputBusinessGreetingMessage(ident,recipients,days)
        title=s('Away message','Mensaje de ausencia') if away else s('Greeting message','Mensaje de bienvenida')
        confirm=s('Activate','Activar') if message else s('Disable','Desactivar')
        return view(title,summary,buttons=[act(confirm,'business_rule',{'approval':c.token('approval',(update(message),snapshot))},
                                               confirm=confirm+' · '+title+'?')])
    away=page=='away'
    info=await c.rpc(f.users.GetFullUserRequest(t.InputUserSelf()))
    current=getattr(info.full_user,'business_'+page+'_message',None)
    rec=getattr(current,'recipients',None)
    items,_=await shortcut_list(c)
    options=[(q.shortcut_id,'/'+q.shortcut) for q in items]
    if not items and not current:
        return view(label(),info=s('Create a reply first.','Crea primero una respuesta.'),
                    buttons=[act(label(),'shortcuts')])
    fields=[field('on',s('Enabled','Activado'),bool(current),'toggle'),
            choices('shortcut',label(),options,getattr(current,'shortcut_id',options[0][0] if options else ''))]
    if away:
        plan=getattr(current,'schedule',None)
        mode=('custom' if isinstance(plan,t.BusinessAwayMessageScheduleCustom) else
              'outside' if isinstance(plan,t.BusinessAwayMessageScheduleOutsideWorkHours) else 'always')
        fields.extend([choices('mode',s('Schedule','Horario'),[('always',s('Always','Siempre')),
                 ('outside',s('Outside business hours','Fuera del horario comercial')),('custom',s('Custom','Personalizado'))],mode),
                 field('start',s('From','Desde')+' · YYYY-MM-DD HH:MM',local(getattr(plan,'start_date',None))),
                 field('end',s('Until','Hasta')+' · YYYY-MM-DD HH:MM',local(getattr(plan,'end_date',None))),
                 field('offline',s('Only when offline','Solo sin conexión'),bool(getattr(current,'offline_only',False)),'toggle')])
    else:
        fields.append(choices('days',s('Days of inactivity','Días de inactividad'),[(i,i) for i in [7,14,21,28]],
                              getattr(current,'no_activity_days',7)))
    fields.extend(field(k,v,bool(getattr(rec,k,False)),'toggle') for k,v in categories())
    fields.extend([field('users',s('User IDs separated by commas','ID de usuarios separados por comas')+' · @username',
                         ', '.join(map(str,getattr(rec,'users',None) or []))),
                   field('exclude',s('Everyone except selected','Todos excepto los seleccionados'),
                         bool(getattr(rec,'exclude_selected',False)),'toggle')])
    return view(s('Away message','Mensaje de ausencia') if away else s('Greeting message','Mensaje de bienvenida'),
                fields=fields,submit=act(s('Preview','Vista previa'),'business_rule',{'token':c.token('rule',away)}))


async def business(c,page):
    if callable(getattr(type(c.backend),'premium_enabled',None)):
        allowed=await c.backend.premium_enabled()
        c.check()
        if not allowed:
            raise PermissionError(s('Telegram Business is unavailable for this account.',
                                    'Telegram Business no está disponible para esta cuenta.'))
    if page=='business':
        items=[('shortcuts',label()), ('greeting',s('Greeting message','Mensaje de bienvenida')),
               ('away',s('Away message','Mensaje de ausencia')), ('links',s('Chat links','Enlaces de chat'))]
        return view('Telegram Business',[row(title,action=act(title,key)) for key,title in items])
    if page.startswith('quick_') or page in ('shortcuts','shortcut'):
        return await shortcuts(c,page)
    if page.startswith('link'):
        return await links(c,page)
    return await rules(c,page)
