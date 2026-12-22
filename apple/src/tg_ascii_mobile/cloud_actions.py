"""Client context, content visibility and ownership for Telegram tools."""
import asyncio
from . import message_extras
from .forums import remember_topic_count


def visibility(core):
    known={chat.id:getattr(chat,'entity',None) for chat in core.chats}
    def restricted(raw,entity,peer):
        if core.restriction(raw,entity,known.get(peer),getattr(raw,'_chat',None)) is not None:
            return True
        if hasattr(core,'_play_chat_hidden') and core._play_chat_hidden(peer):
            return True
        ident=getattr(raw,'id',None)
        return bool(ident and hasattr(core,'_play_local_visibility') and
                    core._play_local_visibility(peer,[ident]).get(ident) is False)
    return restricted


async def composer_identity(core, backend, peer, topic, args, check, restricted):
    """Read available authors only for a visible composer. A tap always rechecks permissions."""
    import time
    from telethon import functions as f, types as t, utils
    from tg_ascii import send_as
    from tg_ascii.cloud_panel import Context, act, row, s, title_of, view
    from tg_ascii.peer_tools import is_secret_peer

    empty = view(s('Send as', 'Enviar como'))
    if (type(peer) is not int or is_secret_peer(peer) or utils.resolve_id(peer)[1] != t.PeerChannel
            or topic is not None and (type(topic) is not int or not 0 < topic < 2**31)
            or set(args) not in ({'picker'}, {'picker', 'token'}) or restricted(None, None, peer)):
        raise ValueError('Invalid context.')
    chat = next((item for item in core.chats if item.id == peer), None)
    if core.open_send_rules(peer, chat).get('can_send') is False:
        return empty
    ctx = Context(backend, peer, topic, args, check, restricted)
    choosing = 'token' in args
    selected = ctx.take('composer_author', once=True) if choosing else None
    # Short-lived, session-local cache. No tokens or selections are shared across chats or topics.
    cache = backend.__dict__.setdefault('_composer_authors', {})
    now = time.monotonic()
    record = cache.get(peer)
    if choosing or not record or record[0] <= now:
        target, authors = await send_as.options(backend, peer)
        check()
        if utils.get_peer_id(target) != peer:
            raise ValueError('Chat changed.')
        if len(cache) >= 24 and peer not in cache:
            cache.pop(next(iter(cache)))
        cache[peer] = (now + 30, authors)
    else:
        authors = record[1]
    allowed = {key: obj for key, obj in authors.items() if not restricted(None, obj, key)}
    if choosing:
        # Membership, account restrictions or write rights can change during GetSendAs.
        current = next((item for item in core.chats if item.id == peer), None)
        if (selected not in allowed or len(allowed) < 2
                or core.open_send_rules(peer, current).get('can_send') is False
                or restricted(None, getattr(current, 'entity', None), peer)):
            raise PermissionError('Sender unavailable.')
        name = title_of(allowed[selected])
        await ctx.rpc(f.messages.SaveDefaultSendAsRequest(target, utils.get_input_peer(allowed[selected])))
        backend.__dict__.setdefault('_default_authors', {})[peer] = (selected, name)
        send_as.choose(backend, peer, selected, name)
        core.patch_chat(peer)
    elif len(allowed) < 2:
        return empty
    else:
        # A read must never set an explicit sender or consume a one-off choice.
        selected = send_as.selection(backend, peer)[0]
        if selected not in allowed:
            full = getattr(backend, '_capability_full', {}).get(peer)
            if full is None:
                # The history/header request may already have populated full_chat.
                from_cache = record and record[0] > now and len(record) > 2
                if from_cache:
                    selected = record[2]
                else:
                    if record and record[0] > now:
                        target = await ctx.resolve()
                    full = (await ctx.rpc(f.channels.GetFullChannelRequest(target))).full_chat
            if full is not None:
                default = getattr(full, 'default_send_as', None)
                selected = utils.get_peer_id(default) if default else None
            if selected is None:
                channel = getattr(chat, 'kind', '') == 'channel' or getattr(allowed.get(peer), 'broadcast', False)
                selected = peer if channel or ctx.me not in allowed else ctx.me
            if selected not in allowed:
                return empty
            cache[peer] = (cache[peer][0], authors, selected)
    rows = []
    for ident, person in allowed.items():
        count = getattr(person, 'participants_count', None)
        if ident > 0:
            detail = s('Personal account', 'Cuenta personal')
        elif getattr(person, 'broadcast', False):
            detail = s('Channel', 'Canal')
            if type(count) is int and count >= 0:
                unit = s('subscriber', 'suscriptor') if count == 1 else s('subscribers', 'suscriptores')
                detail = f'{count} {unit}' if unit not in ('subscriber', 'subscribers') else f'{detail} · {count}'
        else:
            detail = s('Linked discussion group', 'Grupo de conversación') if ident == peer else s('Group', 'Grupo')
        token = ctx.token('composer_author', ident)
        rows.append(row(title_of(person), detail, avatar=ident, selected=ident == selected,
                        action=act(s('Send as', 'Enviar como'), 'identity', {'picker': True, 'token': token})))
    return view(empty['title'], rows, done=choosing, sender_id=selected, sender_name=title_of(allowed[selected]))


async def show_panel(core,account,page,peer,topic_id,args):
    from tg_ascii.cloud_panel import panel
    from .story_actions import story_row
    backend=core._tools_context(account)
    restricted=visibility(core)
    def check():
        core.check_backend_context(account,backend)
        if getattr(core,'in_background',False):
            raise PermissionError('Inactive')
    check()
    if page == 'identity' and isinstance(args, dict) and args.get('picker') is True:
        async with asyncio.timeout(12):
            return await composer_identity(core, backend, peer, topic_id, args, check, restricted)
    if page == 'account_emoji':
        doc_id = (args or {}).get('id') if isinstance(args,dict) else None
        if not isinstance(doc_id,str) or not doc_id.isdecimal() or len(doc_id)>20 or not any(
                entry.get('emoji_status') == doc_id for entry in core.account_list()):
            return {'emoji':''}
        documents = await asyncio.wait_for(backend.custom_emoji_documents([int(doc_id)]),10)
        check()
        for doc in documents:
            if str(doc.id) == doc_id:
                core.remember_documents([doc])
                for attribute in getattr(doc,'attributes',()) or ():
                    if type(attribute).__name__=='DocumentAttributeCustomEmoji':
                        return {'emoji':(attribute.alt or '')[:32]}
        return {'emoji':''}
    if page in ('chat_preview', 'chat_preview_pin'):
        pin_only = page == 'chat_preview_pin'
        header, before = False, 0
        if topic_id is not None or (args is not None and not isinstance(args, dict)):
            raise ValueError('Invalid context.')
        if args:
            if not pin_only and set(args) == {'header'} and args['header'] is True:
                header = True
            elif (not pin_only and set(args) == {'before'} and type(args['before']) is int
                  and 0 < args['before'] <= 2**31 - 1):
                before = args['before']
            else:
                raise ValueError('Invalid context.')
        return await chat_preview(core, account, backend, peer, check, restricted,
                                  header=header, pin_only=pin_only, before=before)
    result=await panel(backend,page,peer,topic_id,args,validate=check,restricted=restricted,story_row=story_row,
                       documents=getattr(core,'sticker_store',{}))
    check()
    if result.get('qr'):
        from .qr_card import qr_code_matrix
        result['matrix']=qr_code_matrix(result['qr'])
    docs=result.pop('_documents',None)
    if docs:
        core.remember_documents(docs)
    if 'protected' in result or 'forum_as_messages' in result:
        for chat in core.chats:
            if chat.id==peer:
                if 'protected' in result:
                    chat.protected=result['protected']
                    if hasattr(chat.entity,'noforwards'):
                        chat.entity.noforwards=chat.protected
                if 'forum_as_messages' in result:
                    chat.forum_as_messages=result['forum_as_messages']
        core.patch_chat(peer)
    if page=='identity':
        core.patch_chat(peer)
    target=result.get('open',{})
    if target.get('id') and (args or {}).get('compact') is True:
        raw=await backend.checked_message(peer,target['id'])
        check()
        if restricted(raw,None,peer):
            raise PermissionError('Unavailable message.')
        target['message']=core._cloud_message(peer,backend.message(raw),core._restricted_results((peer,)))
    return result


async def mentions(core,account,peer,action,ids,topic_id,window_peer,include_message):
    from tg_ascii.mentions import action as apply
    backend=core._tools_context(account)
    scope=peer,topic_id
    def active():
        core.check_backend_context(account,backend)
        if getattr(core,'in_background',False):
            raise PermissionError('Inactive')
        if window_peer is not None and (window_peer!=peer or peer not in core.window_peers and peer not in getattr(core,'floating_peers',())):
            raise ValueError('Window closed')
        if topic_id is not None:
            context,cache=core.discussion_view(window_peer)
            if context!=(account,peer,topic_id) or not core.is_forum_chat(peer):
                raise ValueError('Topic changed')
            return cache.values()
        if core.is_forum_chat(peer) or window_peer is None and (core.open_peer!=peer or core.preview):
            raise ValueError('Chat changed')
        return core.histories.get(peer) or ()
    async with backend.__dict__.setdefault('_mention_gate',asyncio.Lock()):
        cached={msg.id:msg for msg in active()}
        blocked=visibility(core)
        if blocked(None,None,peer):
            raise PermissionError('Unavailable chat.')
        total=core.dialog_badges().get(peer,(0,0))[0]
        counts=backend.__dict__.setdefault('_topic_mentions',{})
        count=total if topic_id is None else counts.get(scope,0)
        targets=backend.__dict__.setdefault('_mention_targets',{})
        if action=='seen':
            if not isinstance(ids,(tuple,list)) or len(ids)>100 or any(type(i) is not int for i in ids):
                raise ValueError('Invalid IDs.')
            ids=[i for i in dict.fromkeys(ids) if
                 (i in cached and getattr(cached[i],'unseen_mention',False) or targets.get(scope)==(i,False))
                 and not (i in cached and (message_extras.of(cached[i]).get('media_unread') or
                     blocked(cached[i],None,peer))) and targets.get(scope)!=(i,True)]
        result=await apply(backend,peer,action,ids,topic_id,count,include_message=include_message is True,
                           validate=active,allowed=lambda raw:not blocked(raw,None,peer))
        active()
        if result['id'] is not None:
            if len(targets)>=64:
                targets.pop(next(iter(targets)))
            targets[scope]=(result['id'],result['needs_playback'])
        if 'message' in result:
            result['message']=core._cloud_message(peer,result['message'],core._restricted_results((peer,)))
        if not result['count'] or action=='all' or action=='seen' and targets.get(scope,(None,))[0] in ids:
            targets.pop(scope,None)
        if action in ('seen','all'):
            state=getattr(backend.client,'__dict__',{}).get('_tgwatch_tools')
            exposed=getattr(state,'exposed',{})
            if action=='all' or exposed.get(scope,(None,))[0] in ids:
                exposed.pop(scope,None)
            for msg in cached.values():
                if action=='all' or msg.id in ids:
                    msg.unseen_mention=False
        now=core.dialog_badges().get(peer,(0,0))[0]
        if topic_id is None:
            result['count']=max(0,result['count']+max(0,now-total))
            core._mention_count(peer,result['count'])
        else:
            delta=result['count']-count
            result['count']=max(0,result['count']+max(0,counts.get(scope,0)-count))
            counts[scope]=result['count']
            remember_topic_count(backend,scope,'mentions',result['count'])
            core._mention_count(peer,max(0,now+delta))
    return result


def _cached_preview(local, latest, before, limit):
    """Only reuse an unbroken range. A jump or an incoming message can leave holes in history."""
    if not local or (not before and (not latest or local[-1].id != latest)):
        return []
    cursor = before or latest + 1
    page = []
    for msg in reversed(local):
        if msg.id >= cursor:
            continue
        if msg.id != cursor - 1 or msg.id <= 0:
            # Private chats also have naturally sparse IDs. Ask for the authoritative
            # page if a local window could skip messages.
            return []
        page.append(msg)
        cursor = msg.id
        if len(page) == limit or cursor == 1:
            break
    return page[::-1]


def _partial_preview(core, peer, before, limit):
    """Re-read the live cache after a transport failure, never an old snapshot."""
    latest = (core.previews.get(peer) or {}).get('id')
    stop = before or (latest + 1 if type(latest) is int and latest > 0 else 2**31)
    rows = {m.id: m for m in core.histories.get(peer) or () if 0 < m.id < stop}
    return [rows[ident] for ident in sorted(rows)[-limit:]]


def _retryable_preview(error):
    import errno
    import socket
    from telethon import errors
    from tg_ascii.flood_control import FLOOD_ERRORS

    # In particular, PermissionError is also an OSError. A refusal, account
    # error or missing peer must never grant access to previously cached rows.
    if isinstance(error, (TimeoutError, ConnectionError, socket.gaierror, errors.ServerError,
                          errors.TimedOutError, *FLOOD_ERRORS)):
        return True
    return isinstance(error, OSError) and error.errno in (
        errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENETRESET,
        errno.ENOTCONN, errno.ETIMEDOUT)


async def chat_preview(core, account, backend, peer, check, restricted, *, header=False, pin_only=False, before=0):
    """Peek at a dialog without entering a chat, changing drafts, read cursors or view counts."""
    from tg_ascii.secret_chats import is_secret_peer
    from .media_lifetime import transient, expiry_date

    def available():
        chat = next((row for row in core.chats if row.id == peer), None)
        if (type(peer) is not int or not peer or chat is None or is_secret_peer(peer)
                or getattr(chat, 'protected', False) or getattr(chat.entity, 'noforwards', False)
                or restricted(None, chat.entity, peer)):
            return None
        return chat

    def hidden(message):
        return (transient(message, chat) or expiry_date(message) or restricted(message, chat.entity, peer)
                or getattr(getattr(message, 'media', None), 'spoiler', False))

    paged = header or bool(before)
    refused = {'messages': [], 'next_before': 0, 'unavailable': True} if paged else {'messages': []}
    chat = available()
    if chat is None:
        return refused
    if before == 1:
        return {'messages': [], 'next_before': 0}
    limit = 12
    latest = (core.previews.get(peer) or {}).get('id')
    local = core.histories.get(peer) or []
    pinned_ids = set()
    next_before = 0
    partial_error = None
    items = []
    if paged:
        items = _cached_preview(local, latest, before, limit)
    elif not pin_only and local and latest and local[-1].id == latest:
        items = local[-limit:]
    if items:
        if paged and items[0].id > 1:
            next_before = items[0].id
    else:
        # Only simultaneous holds share a request. Keeping stale previews after
        # deletion, revocation or account changes would violate the read boundary.
        jobs = core.__dict__.setdefault('_peek_jobs', {})
        key = (account, id(backend), peer, pin_only, before)
        task = jobs.get(key)
        if task is None:
            async def fetch():
                check()
                # A freshly restored dialog can have a valid access hash while
                # Telethon's separate integer-to-peer cache is still cold. Use
                # the checked entity of this account instead of resolving twice.
                target = peer
                if paged or pin_only:
                    from telethon import utils
                    try:
                        if utils.get_peer_id(chat.entity) == peer:
                            target = utils.get_input_peer(chat.entity)
                    except (TypeError, ValueError, AttributeError):
                        pass  # min or cached entity without access hash
                if pin_only:
                    from telethon.types import InputMessagesFilterPinned
                    return await asyncio.wait_for(backend.client.get_messages(
                        target, limit=1, filter=InputMessagesFilterPinned()), 6)
                options = {'offset_id': before} if before else {}
                return await asyncio.wait_for(backend.client.get_messages(target, limit=limit, **options), 10)
            task = asyncio.create_task(fetch())
            jobs[key] = task
            def finished(done):
                if jobs.get(key) is done:
                    jobs.pop(key, None)
                if not done.cancelled():
                    done.exception()
            task.add_done_callback(finished)

        async def convert():
            nonlocal chat, next_before, partial_error
            try:
                raw = await asyncio.shield(task)
            except Exception as error:
                if not paged or not _retryable_preview(error):
                    raise
                partial_error = error
            check()
            # Re-evaluate the current row, including a change to protected content.
            chat = available()
            if chat is None:
                return []
            if partial_error is not None:
                # history_page still folds live edits/deletions into this page.
                # A gap is ordinary in private chats and is not a paging cursor.
                return _partial_preview(core, peer, before, limit)
            if paged:
                # The cursor follows the oldest *examined* message, including
                # filtered rows. Never repeat a page or cross the exclusive offset.
                by_id = {m.id: m for m in raw if m and 0 < m.id < (before or 2**31)}
                ids = sorted(by_id)
                complete = not before and getattr(raw, 'total', None) == len(raw)
                if ids and ids[0] > 1 and len(raw) >= limit and not complete:
                    next_before = ids[0]
                rows = (by_id[i] for i in ids)
            else:
                rows = reversed(raw)
            result = []
            for m in rows:
                if not m or hidden(m):
                    continue
                if header and getattr(m, 'pinned', False):
                    pinned_ids.add(m.id)
                result.append(backend.message(m))
            return result

        # Fold edits and deletions received during a read without opening the
        # conversation, adding to its history or moving the actual read cursor.
        items = await core.history_page(peer, convert()) if paged else await convert()
        if chat is None:
            return refused
    check()
    messages, pins = [], []
    for msg in items:
        if hidden(msg):
            continue
        row = core.message_json(msg)
        if not row:
            continue
        # No interactive keyboards, inline bots, remote link embeds or deferred playback.
        for key in ('keyboard','reply_keyboard','webpage','buttons','edit_text','edit_formats','edit_custom'):
            row.pop(key, None)
        if row.get('visual'):
            core._remember_list_media(peer,msg)
        if pin_only or msg.id in pinned_ids:
            from .core import preview_details
            # The pinned caption is a plain label. Never reveal a spoiler or
            # leave an actionable URL in its accessibility representation.
            pins = [dict(row, preview_text=core.text(preview_details(msg)['text']))]
        messages.append(row)
    if partial_error is not None:
        if not messages:
            raise partial_error
        # Retry exactly this page. In particular do not look up a pin or move
        # to a different offset until Telegram confirms the missing range.
        return {'messages': messages, 'partial': True, 'next_before': before}
    if pin_only:
        return {'pinned': pins}
    if before:
        return {'messages': messages, 'next_before': next_before}
    if not header:
        return {'messages': messages}
    from tg_ascii.i18n import get_language, tr
    count = getattr(chat.entity, 'participants_count', None)
    if chat.kind in ('channel', 'group') and type(count) is int and count > 0:
        label = tr('Subscribers' if chat.kind == 'channel' else 'Members')
        language = get_language().split('-')[0]
        if language in ('es', 'ca', 'it', 'pt', 'de'):
            amount = format(count, ',').replace(',', '.')
        else:
            amount = format(count, ',')
        status = f'{amount} {label.lower() if language in ("es", "ca", "en") else label}'
    else:
        status = core.header_fallback(peer)['status']
    return {'messages': messages, 'status': status, 'pinned': pins, 'next_before': next_before,
            'check_pin': bool(messages and not pins and core.backend is not None)}
