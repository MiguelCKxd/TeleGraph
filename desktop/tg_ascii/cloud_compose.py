"""Explicit, account-bound Telegram composer actions. No paid sends or automatic bot lookups."""
from copy import copy
import re
from telethon import functions as f, types as t, utils
from .cloud_panel import s, act, row, field, choices, view, done, integer, required
from .sticker_search import cached
from .message_tools import formatted_entities
from .peer_tools import is_secret_peer

M = f.messages
# EmojiStatusComponent in Telegram-iOS also tints these pre-template packs.
TEMPLATE_PACKS = (773947703670341676, 2964141614563343)


def adaptive(document):
    return any(isinstance(a, t.DocumentAttributeCustomEmoji) and
               (a.text_color or getattr(a.stickerset, 'id', None) in TEMPLATE_PACKS)
               for a in getattr(document, 'attributes', ()) or ())


def quote_parts(msg, fragment, offset):
    """Telegram offsets count UTF-16 code units, including repeated substrings."""
    fragment = required(fragment, 1024) if not isinstance(fragment, str) or not fragment.strip() else fragment
    raw = (msg.message or '').encode('utf-16-le')
    sub = fragment.encode('utf-16-le')
    if len(sub) > 2048:
        raise ValueError(s('Shorten the quote.', 'Acorta la cita.'))
    if offset is None:
        start = raw.find(sub)
        if start < 0 or start % 2 or raw.find(sub, start+2) >= 0:
            raise ValueError(s('Select the exact occurrence again.', 'Vuelve a seleccionar el fragmento exacto.'))
        offset = start // 2
    offset = integer(offset, minimum=0, maximum=len(raw)//2)
    if raw[offset*2:offset*2+len(sub)] != sub:
        raise ValueError(s('The source has changed.', 'El mensaje original ha cambiado.'))
    end = offset + len(sub)//2
    entities = []
    for original in msg.entities or ():
        a, b = max(original.offset, offset), min(original.offset+original.length, end)
        if a >= b:
            continue
        if isinstance(original, t.MessageEntityCustomEmoji) and b-a != original.length:
            raise ValueError(s('Select the complete emoji.', 'Selecciona el emoji completo.'))
        if isinstance(original, (t.MessageEntityBold, t.MessageEntityItalic, t.MessageEntityUnderline,
                                 t.MessageEntityStrike, t.MessageEntitySpoiler, t.MessageEntityCustomEmoji,
                                 t.MessageEntityCode, t.MessageEntityPre, t.MessageEntityTextUrl)):
            entity = copy(original)
            entity.offset, entity.length = a-offset, b-a
            entities.append(entity)
    return dict(quote_text=fragment, quote_offset=offset, quote_entities=entities or None)


async def original(c, ident):
    from .forum_topics import message_topic
    ident = integer(ident)
    c.check()
    raw = await c.client.get_messages(c.peer, ids=ident)
    c.check()
    if (not c.available(raw) or raw.id != ident or utils.get_peer_id(raw.peer_id) != c.peer
            or c.topic and message_topic(raw, True) != c.topic):
        raise PermissionError('Message unavailable.')
    return raw


async def protected(c, raw):
    if raw.noforwards or getattr(raw, 'ttl_period', None) or getattr(raw.media, 'ttl_seconds', None):
        return True
    if c.peer == c.me:
        return False
    target = await c.resolve()
    if c.peer > 0:
        full = (await c.rpc(f.users.GetFullUserRequest(target))).full_user
        return full.noforwards_my_enabled or full.noforwards_peer_enabled
    entity = await c.client.get_entity(target)
    c.check()
    return utils.get_peer_id(entity) != c.peer or bool(getattr(entity,'noforwards',False))


def is_gif(doc):
    return isinstance(doc,t.Document) and (doc.mime_type == 'image/gif' or
        doc.mime_type == 'video/mp4' and any(isinstance(x,t.DocumentAttributeAnimated) for x in doc.attributes))


async def gif(c, page, library):
    if page == 'gif':
        mid = c.args.get('message_id')
        did = None if mid else integer(c.args.get('document_id'),maximum=2**63-1)
    else:
        mid, did, remove = c.take('gif',once=True)
    if mid:
        raw = await original(c,mid)
        if await protected(c,raw):
            raise PermissionError('Protected media.')
        doc = getattr(raw.media,'document',None)
    else:
        if c.compact:
            raise PermissionError('Open the message first.')
        doc = library.get(did)
    if not is_gif(doc) or did and doc.id != did or c.restricted(doc,None,c.peer):
        raise PermissionError('GIF unavailable.')
    if page == 'gif':
        saved = await cached(c.backend, ('saved-gifs',), lambda:c.rpc(M.GetSavedGifsRequest(0)), ttl=5)
        remove = any(x.id == doc.id for x in saved.gifs)
        label = s('Remove from GIFs','Quitar de GIF guardados') if remove else s('Save GIF','Guardar GIF')
        return view(label, buttons=[act(label,'gif_apply',{'token':c.token('gif',(mid,doc.id,remove))},
                                         confirm=label+' · Telegram', danger=remove)])
    await c.rpc(M.SaveGifRequest(utils.get_input_document(doc),unsave=remove))
    from .sticker_search import invalidate
    invalidate(c.backend)
    return done(gif_saved=not remove)


async def effects(c):
    data = await cached(c.backend, ('effects',), lambda:c.rpc(M.GetAvailableEffectsRequest(0)), ttl=3600)
    c.backend._effect_names = {x.id:x.emoticon for x in data.effects}
    return data


def links(text, entities):
    urls = [m.group().rstrip('.,!?:;)»]') for m in re.finditer(r'https?://[^\s<>"\x00-\x1f]+',text,re.I)]
    urls.extend(x.url for x in entities if isinstance(x,t.MessageEntityTextUrl) and x.url.startswith(('http://','https://')))
    return list(dict.fromkeys(url for url in urls if 8 < len(url) <= 2048))


def message_entities(text, base):
    if base.get('text') != text:
        if base.get('spans') or base.get('custom'):
            raise ValueError(s('Edit formatted text in the composer.', 'Edita el texto con formato en la barra de escritura.'))
        return []
    spans = [(int(v[0]),int(v[1]),v[2],v[3] if len(v)>3 else '') for v in base.get('spans') or ()]
    custom = [(int(a),int(b),int(doc),alt) for a,b,doc,alt in base.get('custom') or ()]
    return formatted_entities(text,spans,custom)


async def destination(c, name):
    if not name:
        return c.peer, await c.resolve(), ''
    if re.fullmatch(r'-?[0-9]{1,16}',name):
        key = int(name)
        if is_secret_peer(key):
            raise PermissionError('Secret chat.')
    elif re.fullmatch(r'@[a-zA-Z0-9_]{3,32}',name):
        key = name
    else:
        raise ValueError(s('Enter a username or chat ID.', 'Introduce un usuario o identificador de chat.'))
    entity = await c.client.get_entity(key)
    c.check()
    peer = utils.get_peer_id(entity)
    if (isinstance(key,int) and peer!=key or c.restricted(None,entity,peer) or getattr(entity,'left',False)
            or getattr(entity,'forum',False) and peer!=c.peer):
        raise PermissionError('Destination unavailable.')
    return peer,utils.get_input_peer(entity),utils.get_display_name(entity)


async def inline(c, page):
    if page == 'inline_search':
        data = c.take('compose')
        query = required(c.args.get('query'),512)
        username, _, query = query.partition(' ')
        if not re.fullmatch(r'@[a-zA-Z0-9_]{3,32}',username):
            raise ValueError('@bot …')
        bot = await c.client.get_entity(username)
        c.check()
        if not isinstance(bot,t.User) or not bot.bot or bot.bot_inline_placeholder is None or c.restricted(None,bot,bot.id):
            raise PermissionError('Inline bot unavailable.')
        offset = ''
    elif page == 'inline_more':
        data,bot,query,offset = c.take('inline_more')
    else:
        data, bot, qid, result = c.take('inline_send', once=True)
        if c.restricted(result,bot,bot.id) or c.restricted(result,None,c.peer):
            raise PermissionError('Unavailable.')
        reply = data.get('reply_to') or c.topic
        if reply:
            await original(c, reply)
        await c.rpc(M.SendInlineBotResultRequest(await c.resolve(),qid,result.id,
            reply_to=t.InputReplyToMessage(integer(reply),top_msg_id=c.topic) if reply else None))
        return done(sent=True,peer=c.peer)
    result = await c.rpc(M.GetInlineBotResultsRequest(utils.get_input_user(bot),await c.resolve(),query,offset))
    rows = []
    for item in result.results:
        if c.restricted(item,bot,bot.id) or c.restricted(item,None,c.peer):
            continue
        title = item.title or getattr(item.send_message,'message','') or item.type
        action = act(s('Send','Enviar'),'inline_send',{'token':c.token('inline_send',(data,bot,result.query_id,item))},
                     confirm=s('Send this result?','¿Enviar este resultado?')+'\n'+title[:150])
        rows.append(row(title[:150],(item.description or item.type)[:220],action))
    more = act(s('More','Más'),'inline_more',{'token':c.token('inline_more',(data,bot,query,result.next_offset))}) if result.next_offset else None
    return view('@'+bot.username,rows,more=more)


async def compose(c,page,library):
    a = c.args
    if page == 'status_style':
        from .emoji_documents import documents
        did = integer(a.get('document_id'),maximum=2**63-1)
        docs = [library[did]] if did in library else await documents(c.backend,[did])
        return {'tint':any(d.id==did and adaptive(d) for d in docs)}
    if page=="gif" and not c.peer and a.get("document_id") or page=="gif_apply" and not c.peer:
        return await gif(c,page,library)
    if not c.peer:
        raise ValueError('Open a chat.')
    if page.startswith('gif'):
        return await gif(c,page,library)
    if page.startswith('inline_'):
        return await inline(c,page)
    if page=='effects':
        msg = await original(c,a.get('message_id'))
        data = await effects(c)
        effect = next((x for x in data.effects if x.id==msg.effect),None)
        if not effect:
            raise ValueError('Effect unavailable.')
        did = effect.effect_animation_id or effect.effect_sticker_id
        doc = next((d for d in data.documents if d.id==did),None)
        return view(effect.emoticon,[row(effect.emoticon)],emoji=effect.emoticon,
                    animation_id=str(did) if doc else '',_documents=[doc] if doc else [])
    send = s('Send','Enviar')
    if page=='compose':
        mode = a.get('mode')
        text = a.get('text') or ''
        fields = [field('text',s('Message','Mensaje'),text,'multiline')]
        base = {k:a[k] for k in ('mode','text','spans','custom','reply_to','message_id') if k in a}
        if mode=='bot':
            return view(s('Inline bot','Bot integrado'),info=s('The bot will receive your query. No location is shared.',
                        'El bot recibirá tu consulta. No se envía la ubicación.'),
                        fields=[field('query','@bot',text if text.startswith('@') else '@')],
                        submit=act(s('Search with bot','Buscar con el bot'),'inline_search',{'token':c.token('compose',base)}))
        if mode=='quote':
            title = s('Quote','Citar')
            msg = await original(c,a.get('message_id'))
            fragment = a.get('quote') or a.get('quote_text') or msg.message
            base['offset'] = a.get('quote_offset')
            base['fragment'] = fragment
            base['source_text'] = msg.message
            fields.insert(0,field('fragment',title,fragment,'multiline'))
            if not await protected(c,msg):
                fields.append(field('destination',s('Other chat (optional @username or ID)','Otro chat (@usuario o ID opcional)')))
        elif mode=='preview':
            title = s('Link preview','Vista previa del enlace')
            urls = links(text,message_entities(text,base))
            fields.extend([choices('url',s('Link','Enlace'),[(x,x) for x in urls]+[('',s('No preview','Sin vista previa'))],urls[0] if urls else ''),
                           choices('size',s('Size','Tamaño'),[('auto','Auto'),('small',s('Small','Pequeña')),('large',s('Large','Grande'))],'auto'),
                           field('above',s('Above text','Encima del texto'),False,'toggle')])
        elif mode=='effects':
            if c.peer<0 or c.me==c.peer:
                raise PermissionError('Private chat required.')
            title = s('Message effects','Efectos de mensaje')
            data = await effects(c)
            user = await c.client.get_me()
            c.check()
            options = [(str(x.id),x.emoticon+(' · Premium' if x.premium_required else '')) for x in data.effects
                       if not x.premium_required or user.premium]
            if not options:
                raise ValueError('No effects available.')
            fields.append(choices('effect',title,options,options[0][0]))
        else:
            raise ValueError('Invalid mode.')
        return view(title,fields=fields,submit=act(s('Review','Revisar'),'compose_review',{'token':c.token('compose',base)}))
    review = page=='compose_review'
    if review:
        base = c.take('compose')
        form = {k:a.get(k) for k in ('text','destination','fragment','url','size','above','effect')}
    else:
        base,form = c.take('compose_send',once=True)
    text = form['text']
    required(text,4096)
    parts = message_entities(text,base)
    mode = base['mode']
    target,peer,name = await destination(c,(form.get('destination') or '').strip() if mode=='quote' else '')
    params = dict(peer=peer,message=text,entities=parts or None)
    title = name or s('This chat','Este chat')
    info = ''
    if mode=='quote':
        msg = await original(c,base['message_id'])
        if msg.message!=base['source_text'] or target!=c.peer and await protected(c,msg):
            raise PermissionError(s('Review the original message again.', 'Revisa de nuevo el mensaje original.'))
        frag = form['fragment']
        quote = quote_parts(msg,frag,base['offset'] if frag==base['fragment'] else None)
        params['reply_to'] = t.InputReplyToMessage(msg.id,top_msg_id=c.topic if c.peer==target else None,
                            reply_to_peer_id=await c.resolve() if c.peer!=target else None,**quote)
        info = '❯ '+frag
    elif base.get('reply_to') or c.topic:
        reply = integer(base.get('reply_to') or c.topic)
        if base.get('reply_to'):
            await original(c,reply)
        params['reply_to'] = t.InputReplyToMessage(reply,top_msg_id=c.topic)
    if mode=='preview':
        url = form['url']
        if url:
            if url not in links(text,parts):
                raise ValueError('Invalid link.')
            params.update(media=t.InputMediaWebPage(url,force_small_media=form['size']=='small',
                          force_large_media=form['size']=='large'),invert_media=form['above'] is True)
            if review:
                preview = await c.rpc(M.GetWebPagePreviewRequest(url))
                webpage = getattr(preview.media,'webpage',None)
                info = '\n'.join(filter(None,[url,getattr(webpage,'title',None),getattr(webpage,'description',None)]))[:700]
        else:
            params['no_webpage']=True
    if mode=='effects':
        data = await effects(c)
        effect = next((x for x in data.effects if str(x.id)==str(form['effect'])),None)
        if not effect or effect.premium_required and not (await c.client.get_me()).premium:
            raise PermissionError('Effect unavailable.')
        info = effect.emoticon
        params['effect'] = effect.id
    if review:
        form['destination'] = str(target) if target!=c.peer else ''
        rows = [row(text)]
        if info:
            rows.insert(1 if mode=='preview' and not form['above'] else 0,row(info))
        return view(title,rows,buttons=[act(send,'compose_send',{'token':c.token('compose_send',(base,form))},confirm=send+' · '+title)])
    await c.rpc((M.SendMediaRequest if 'media' in params else M.SendMessageRequest)(**params))
    return done(sent=True,peer=target)
