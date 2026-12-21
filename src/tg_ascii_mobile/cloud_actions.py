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
