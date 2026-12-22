'use strict';
// Each visit keeps its own stack. In particular Back never replays a paid or mutating action.
async function telegramTools(page='home',peer=0,topic_id=null,args={},resume=null,shortcutField=null) {
  const {account,current}=cloudContext(), stack=resume||[];
  const owner=state.open?.peer===peer ? state.open : null;
  const body=h('div',{class:'tool-body'}), panel=cloudPanel(t('Telegram tools'),body);
  panel.classList.add('telegram-tools');
  const live=()=>current() && currentSheetPanel===panel && (!owner || owner===state.open);
  let busy=false;
  function paint() {
    const frame=stack[stack.length-1], data=frame.data;
    const buttons=[], entries=[];
    panel.querySelector('h3').textContent=data.title;
    body.replaceChildren();
    function back() { if (busy) return; if (stack.length>1) {stack.pop();paint();} else closeSheet(); }
    panel.classList.toggle('friends-picker', frame.query.page==='friends');
    if (frame.query.page==='friends') {
      const fields=data.fields||[];
      const selected=frame.selected??=new Set(fields.filter(f=>f.value===true).map(f=>f.key));
      const save=button(data.submit?.title||t('Guardar'),()=>{
        frame.scroll=panel.scrollTop;
        if(data.submit) run(data.submit,{selected:[...selected]});
      });
      save.disabled=!data.submit;
      const title=h('div',{class:'friends-heading'},button(t('Cancelar'),back),h('strong',{},data.title),save);
      // Local search only. Never register contacts with the global search history.
      const search=h('input',{type:'text',inputmode:'search',autocomplete:'off',dir:'auto',
        placeholder:t('Buscar'),'aria-label':t('Buscar'),value:frame.filter||''});
      const rows=h('div',{class:'friends-rows'});
      const choices=fields.map(f=>[f,searchText(f.label)]);
      function drawFriends() {
        frame.filter=search.value;
        const needle=searchText(search.value);
        const visible=needle?choices.filter(([,name])=>name.includes(needle)):choices;
        let index=0;
        rows.replaceChildren();
        const batch=()=>{
          const fragment=document.createDocumentFragment(),end=Math.min(index+80,visible.length);
          for(;index<end;index++) {
            const f=visible[index][0];
            const [row,input]=check(f.label,selected.has(f.key));
            input.setAttribute('role','switch');
            input.addEventListener('change',()=>input.checked?selected.add(f.key):selected.delete(f.key));
            fragment.append(row);
          }
          if(index<visible.length) {
            const more=button(t('Más'),()=>{more.remove();batch();});
            fragment.append(more);
            if(typeof IntersectionObserver==='function') {
              observer?.disconnect();
              observer=new IntersectionObserver(entries=>{
                if(entries[0].isIntersecting&&rows.contains(more)&&live()){
                  observer.disconnect();more.remove();batch();
                }
              },{root:panel,rootMargin:'350px'});
              observer.observe(more);
            }
          }
          rows.append(fragment);
        };
        batch();
      }
      const choose=on=>{selected.clear();if(on) for(const f of fields) selected.add(f.key);drawFriends();};
      let observer;
      search.addEventListener('input',drawFriends);
      body.append(title,h('p',{dir:'auto',class:'muted'},data.info||''),search,
        bulkButtons(()=>choose(true),()=>choose(false)),rows);
      drawFriends();
      panel.scrollTop=frame.scroll||0;
      return;
    }
    if (stack.length>1) body.append(button(t('Volver'),back));
    if(data.animation_id) body.append(customEmoji(data.animation_id,data.emoji||'✨',false));
    if(data.matrix?.length && data.qr) {
      const n=data.matrix.length, code=h('canvas',{class:'invite-code',width:(n+8)*5,height:(n+8)*5,'aria-label':'QR'});
      const ctx=code.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,code.width,code.height);
      ctx.fillStyle='black';data.matrix.forEach((line,y)=>line.forEach((dark,x)=>{if(dark)ctx.fillRect((x+4)*5,(y+4)*5,5,5);}));
      body.append(code,button(t('Copy link'),()=>copy(data.qr)));
    }
    if (data.info) body.append(h('p',{dir:'auto',class:'muted'},data.info));
    const form=h('form',{class:'tool-fields',onsubmit:event=>{event.preventDefault();submit();}});
    for (const f of data.fields||[]) {
      const v=frame.values[f.key]??f.value??'';
      let control;
      if(f.kind==='toggle') {
        const [box,node]=check(f.label,v===true);
        control=node;form.append(box);
      } else {
        control=f.kind==='choice' ? h('select',{},f.options.map(x=>h('option',{value:x.value,selected:String(x.value)===String(v)},x.title))) :
          f.kind==='multiline' ? h('textarea',{dir:'auto',rows:4},v) :
          h('input',{dir:'auto',type:f.kind==='date'?'date':'text',inputmode:f.kind==='number'?'numeric':null,value:v});
        form.append(labelled(f.label,control));
      }
      entries.push([f,control]);
    }
    function capture() {
      for (const [f,input] of entries) frame.values[f.key]=f.kind==='toggle'?input.checked:input.value;
      frame.scroll=panel.scrollTop;
    }
    function submit() { if(data.submit) { capture(); run(data.submit,frame.values); } }
    function trigger(action,extra={}) { return ()=>{capture();run(action,extra);}; }
    function control(action) {return button(action.title,trigger(action),action.danger?'danger':'');}
    if(data.submit) form.append(h('button',{class:'btn primary',type:'submit'},data.submit.title));
    if(!data.month && (entries.length||data.submit)) body.append(form);
    if(data.month) {
      const month=h('input',{type:'month',value:data.month,'aria-label':data.title,
        onchange:()=>{if(month.value) trigger({page:'calendar',replace:true},{...frame.query.args,month:month.value,offset:0})();}});
      buttons.push(month);
    }
    buttons.push(...(data.buttons||[]).map(control));
    if(buttons.length) body.append(h('div',{class:'tool-actions'},buttons));
    const list=h('div',{class:data.month?'tool-calendar':'tool-rows'});
    function draw(item) {
      const open=item.action;
      const image=/^data:image\/jpeg;base64,[a-zA-Z0-9+/=]+$/.test(item.thumb||'') ?
        h('img',{src:item.thumb,alt:'',loading:'lazy',decoding:'async'}) : null;
      const node=h(open?'button':'div',{class:'tool-item',dir:'auto',title:item.title,
        onclick:open?trigger(open):null,'aria-label':item.day?item.title+' · '+item.detail:null},
        image || (!item.day&&item.avatar ? avatar(item.avatar,item.title) : null),
        h('span',{},h('strong',{},item.selected?'✓ ':'',item.day||item.title),
          item.detail?h('small',{},item.detail):null,
          Number.isFinite(item.value)?h('progress',{value:item.value,max:1,'aria-label':item.title}):null));
      if(item.day) return node;
      const actions=(item.actions||[]).map(control);
      if (item.report) actions.push(button(t('Denunciar mensaje'),()=>reportMessage(account,item.report.peer,item.report.id)));
      return h('div',{class:'tool-row'},node,actions.length?h('div',{class:'tool-actions'},actions):null);
    }
    if(data.month) {
      const [year,month]=data.month.split('-').map(Number), days=new Date(year,month,0).getDate();
      const byDay=new Map();
      for(const row of data.rows) {
        const earlier=byDay.get(row.day);
        byDay.set(row.day,earlier ? {...earlier,detail:String(Number(earlier.detail)+Number(row.detail))} : row);
      }
      const weekday=new Intl.DateTimeFormat(document.documentElement.lang||undefined,{weekday:'short'});
      for(let i=0;i<7;i++) list.append(h('small',{class:'muted'},weekday.format(new Date(2024,0,1+i))));
      for(let d=1;d<=days;d++) {
        const cell=byDay.has(d)?draw(byDay.get(d)):h('span',{class:'muted'},d);
        cell.dataset.day=String(d);
        if(d===1) cell.style.gridColumnStart=String((new Date(year,month-1,1).getDay()+6)%7+1);
        list.append(cell);
      }
    } else for(const item of data.rows||[]) list.append(draw(item));
    body.append(list);
    if(data.month) body.append(form);
    if(data.more) body.append(button(data.more.title,()=>{capture();run(data.more,{},true);}));
    if(!data.info&&!data.rows?.length&&!entries.length&&!buttons.length&&!data.more) body.append(h('p',{class:'muted'},t('Sin resultados.')));
    body.inert=false;
    panel.scrollTop=frame.scroll||0;
    const focus=data.month ? list.querySelector('button') : form.querySelector('input,textarea,select')||list.querySelector('button');
    (focus||panel).focus({preventScroll:true});
  }
  async function run(action,fields={},append=false,confirmed=false) {
    if(!live()||busy) return;
    if(action.confirm&&!confirmed) {
      const cancel=button(t('Cancelar'),paint);
      body.replaceChildren(h('p',{dir:'auto'},action.confirm),h('div',{class:'tool-actions'},cancel,
        button(action.title,()=>run(action,fields,append,true),action.danger?'danger':'primary')));
      cancel.focus();
      return;
    }
    const query={page:action.page,args:{...action.args,...fields}};
    busy=true;
    body.inert=true;panel.setAttribute('aria-busy','true');
    let follow=null;
    try {
      const data=await api('telegram_panel',{account,peer,topic_id,...query});
      if(!live()) return;
      if(data.notice) toast(data.notice);
      if(data.open) {
        const target=data.open;
        closeSheet(true);
        const chat=state.chats.find(x=>x.id===target.peer)||(state.open?.peer===target.peer && state.open.chat)||
          {id:target.peer,name:target.name||String(target.peer),kind:target.kind||'user'};
        if(target.profile) return openProfile(chat);
        if(target.story_info) return storyViewer([{peer:target.peer,own:target.own,stories:[target.story_info],name:chat.name,kind:chat.kind}],0);
        const topic=target.topic_id || (query.page==='open_media' ? topic_id : null);
        let here=state.open;
        if(topic) {
          if(here?.peer!==target.peer || here.topic?.id!==topic || state.view!=='chat')
            here=await openForumTopic(chat,{id:topic});
        } else if(here?.peer!==target.peer || here.thread || state.view!=='chat') {
          here=await openChat(target.peer,true,chat,false,null,true);
        }
        if(!current()||!here||state.open!==here||here.peer!==target.peer||state.view!=='chat') return;
        if(here.forumList) return toast(t('This message is no longer available in this chat.'),'error');
        if(here.bySource) showSaved(here,false);
        if(target.id) await jumpTo(target.id);
        if(current()&&state.open===here && query.page==='open_post') {
          document.querySelector('.return-posts')?.remove();
          const previous=button(t('Public posts'),()=>{
            previous.remove();
            if(current() && here===state.open) telegramTools(page,peer,topic_id,args,stack);
          });
          previous.classList.add('return-posts');
          document.getElementById('scroll')?.before(previous);
        }
        return;
      }
      if(data.done) {
        if(typeof data.protected==='boolean' && owner) owner.chat.protected=data.protected;
        if(typeof data.forum_as_messages==='boolean' && owner) {
          owner.chat.forum_as_messages=data.forum_as_messages;
          closeSheet();
          if(data.forum_as_messages) return telegramTools('forum_timeline',peer);
          return openForumList(owner.chat);
        }
        if(data.sent && page==='compose' && owner===state.open && data.peer===peer && shortcutField &&
           shortcutField===document.getElementById('field') && !state.editing && !state.attachments.length &&
           shortcutField.value===args.text && (state.reply?.id||null)===args.reply_to) {
          const key=composerPeer(owner), now=draftContents(key,shortcutField.value);
          if(JSON.stringify(now.formats)===JSON.stringify(args.spans) && JSON.stringify(now.custom)===JSON.stringify(args.custom)){
            state.drafts[key]=emptyDraft();restoreComposer(shortcutField,state.drafts[key]);saveDraft();drawChatList();
          }
        }
        if(data.sent) return closeSheet();
        if(data.sender_id) syncAuthor({id:peer,...data});
        // Consume only the slash which opened this picker, after a confirmed send.
        if(query.page==='quick_send' && shortcutField && shortcutField===document.getElementById('field') &&
            shortcutField.value==='/' && !state.editing) {
          shortcutField.value='';
          shortcutField.dispatchEvent(new Event('input',{bubbles:true}));
        }
        if(query.page==='identity'||query.page==='quick_send') return closeSheet();
        if(query.page==='friends_set') { stack.pop(); if(!stack.length) return closeSheet(); paint(); return; }
        if(!action.refresh) stack.pop();
        if(!stack.length) return closeSheet();
        // Refresh a read-only parent. A previous edit token must never be resubmitted.
        while(stack.length && !['privacy','blocked','excluded','websites','requests','stories','albums','album',
            'archive','shortcuts','shortcut','links','business','admin','tools','home','greeting','away'].includes(stack[stack.length-1].query.page)) stack.pop();
        if(!stack.length) return closeSheet();
        follow={...stack[stack.length-1].query,replace:true};
      } else if(append) {
        const previous=stack[stack.length-1].data;
        previous.rows.push(...data.rows); previous.more=data.more;
      } else {
        if(action.replace||data.replace) stack.pop();
        stack.push({data,query,values:{}});
      }
      if(!follow) paint();
    } catch (error) {
      if(live()) {
        if(stack.length) paint();
        else body.replaceChildren(h('p',{role:'alert'},error.message));
        toast(error.message,'error');
      }
    } finally {
      busy=false; body.inert=false; panel.removeAttribute('aria-busy');
    }
    if(follow) return run(follow);
  }
  panel.addEventListener('keydown',event=>{
    if(!live()||busy||!event.key.startsWith('Arrow')||!event.target.closest('.tool-calendar,.tool-rows')) return;
    const all=[...body.querySelectorAll('.tool-item')],i=all.indexOf(event.target);
    if(i<0) return;
    const step=event.target.closest('.tool-calendar')?7:1;
    const delta=({ArrowDown:step,ArrowUp:-step,ArrowRight:1,ArrowLeft:-1})[event.key];
    if(delta) {
      event.preventDefault();
      if(step===1) return all[i+delta]?.focus();
      const wanted=Number(event.target.dataset.day)+delta;
      const cells=delta>0?all:all.reverse();
      cells.find(cell=>delta>0?Number(cell.dataset.day)>=wanted:Number(cell.dataset.day)<=wanted)?.focus();
    }
  });
  if(resume) paint();
  else {
    body.append(h('p',{role:'status'},t('Cargando...')));
    await run({page,args});
  }
}

function canChooseAuthor(open) {
  return open === state.open && !state.locked && open?.chat?.can_send_as && !open.preview && !open.forumList &&
    !open.canJoin && open.canSend !== false && (open.topic ? open.topic.can_send : !open.thread && open.canSend === true);
}

function authorRows(data) {
  return (Array.isArray(data?.rows) ? data.rows : []).filter(row =>
    Number.isSafeInteger(row?.avatar) && row.avatar && row.title && row.action?.page === 'identity' &&
    row.action.args?.picker === true && typeof row.action.args.token === 'string' && row.action.args.token);
}

function authorSheet(open, picker) {
  if (!canChooseAuthor(open) || !picker.current() || picker.busy || state.editing) return;
  const active=()=>open.chat.sender_id || picker.rows.find(row=>row.selected)?.avatar;
  const body=h('div',{class:'tool-body author-rows'});
  const panel=cloudPanel(t('Send as'),body);
  panel.classList.add('telegram-tools');
  picker.panel=panel;
  panel.onDismiss=()=>{picker.panel=null;};
  async function choose(row) {
    if (picker.busy || !picker.current() || !canChooseAuthor(open) || currentSheetPanel!==panel ||
        !picker.rows.includes(row) || state.editing) return;
    if (active()===row.avatar) return closeSheet();
    picker.busy=true;
    body.inert=true;
    panel.setAttribute('aria-busy','true');
    try {
      // Only a tap submits the specific server-issued picker action. It also renews the single-use tokens.
      const data=await api('telegram_panel',{account:picker.account,peer:open.peer,topic_id:open.topic?.id,
        page:'identity',args:row.action.args});
      if (!picker.current() || state.open!==open) return;
      picker.rows=authorRows(data);
      if (data?.done && data.sender_id) syncAuthor({id:open.peer,sender_id:data.sender_id,sender_name:data.sender_name});
      else { picker.rows=[]; syncAuthor(open.chat); }
    } catch (error) {
      if (!picker.current() || state.open!==open) return;
      picker.rows=[];
      syncAuthor(open.chat);
      toast(error.message,'error');
    } finally {
      picker.busy=false;
      if (currentSheetPanel===panel) closeSheet();
    }
  }
  for (const row of picker.rows) {
    const selected=row.avatar===active();
    body.append(h('button',{class:'tool-item','aria-pressed':String(selected),onclick:()=>choose(row)},
      avatar(row.avatar,row.title), h('span',{},h('bdi',{},row.title),row.detail?h('small',{dir:'auto'},row.detail):null),
      h('span',{class:'author-tick','aria-hidden':'true'},'✓')));
  }
  (body.querySelector('[aria-pressed=true]') || body.firstChild)?.focus({preventScroll:true});
}

function syncAuthor(chat) {
  const open=state.open;
  if (!open?.chat || !chat || open.peer!==chat.id || (open.thread && !open.topic)) return;
  // Sender selection is scoped to the chat, including all its forum topics.
  for (const key of ['can_send_as','sender_id','sender_name']) if (key in chat) open.chat[key]=chat[key];
  const line=document.getElementById('composer-line');
  let node=document.getElementById('author-choice');
  const picker=open.authorPicker;
  if (!canChooseAuthor(open) || !line || (picker && !picker.current())) {
    if (picker?.panel && picker.panel===currentSheetPanel) closeSheet();
    if (node) {node.remove();fitPrompt();}
    return;
  }
  if (!picker) {
    // At most one asynchronous read per visit, including redraws and chat patches during the request.
    const request=open.authorPicker={...cloudContext(),rows:[]};
    api('telegram_panel',{account:request.account,peer:open.peer,topic_id:open.topic?.id,page:'identity',args:{picker:true}})
      .then(data=>{
        if (!request.current() || state.open!==open || open.authorPicker!==request) return;
        request.rows=authorRows(data);
        const chosen=request.rows.find(row=>row.selected);
        if (chosen) syncAuthor({id:open.peer,sender_id:chosen.avatar,sender_name:chosen.title});
        else syncAuthor(open.chat);
      }).catch(()=>{}); // No available identity or offline. The normal composer is still usable.
    return;
  }
  // Ordinary list patches can omit the implicit server default (no explicit send_as override).
  const sender=picker.rows.find(row=>open.chat.sender_id ? row.avatar===open.chat.sender_id : row.selected);
  if (!sender || picker.rows.length<2) {
    if (picker.panel && picker.panel===currentSheetPanel) closeSheet();
    if (node) {node.remove();fitPrompt();}
    return;
  }
  if (!node) {
    node=button('',()=>authorSheet(open,picker),'bare');
    node.id='author-choice';
    node.setAttribute('aria-haspopup','dialog');
    line.prepend(node);
  }
  if (picker.panel) picker.panel.querySelectorAll('.author-rows button').forEach((item,index)=>{
    item.setAttribute('aria-pressed',String(picker.rows[index]?.avatar===sender.avatar));
  });
  node.hidden=!!state.editing;
  const name=(open.chat.sender_id && open.chat.sender_name)||sender.title;
  const label=t('Send as')+' · '+name;
  if (node.dataset.sender===String(sender.avatar) && node.title===label) return;
  node.dataset.sender=String(sender.avatar);
  node.title=label; node.setAttribute('aria-label',label);
  node.replaceChildren(avatar(sender.avatar,name));
  fitPrompt();
}
function quickReplyShortcut(event) {
  const open=state.open;
  if(event.target.value==='/' && !event.isComposing && event.inputType==='insertText' &&
    open?.chat.kind==='user' && !open.chat.bot && !open.chat.self && !open.thread && !state.editing)
    telegramTools('shortcuts',open.peer,null,{},null,event.target);
}
function mentionButton(open) {
  const title=t('Next mention');
  const menu=holdContextMenu(()=>{
    if(open!==state.open||!reactionSource(open)?.mentions)return;
    sheet(t('Mentions'),[[t('Mark all mentions as read'),()=>confirmThen(t('Mark all mentions as read'),()=>readMentions(open,'all'))]]);
  },480);
  return h('button',{id:'next-mention',class:'btn down unread-reaction',title,hidden:true,...menu.events,
    onclick:()=>{if(!menu.fired)readMentions(open,'next');}},h('span',{'aria-hidden':'true'},'@'),h('span',{class:'badge'}));
}
function syncMentions(open) {
  const node=document.getElementById('next-mention');
  if(!node||!open) return;
  const count=reactionSource(open)?.mentions||0;
  node.hidden=!count;
  clearTimeout(open.mentionTimer);
  if(!count) return;
  if(node.lastElementChild.textContent!==String(count)) {
    node.lastElementChild.textContent=String(count);
    node.setAttribute('aria-label',t('Next mention')+' · '+count);
  }
  if(document.hidden||state.locked||open.mentionBusy) return;
  open.mentionTimer=setTimeout(()=>{
    if(open!==state.open||document.hidden||state.locked||open.mentionBusy) return;
    const ids=open.messages.filter(m=>m.unseen_mention&&!m.media_unread&&visibleReaction(open,m.id)).map(m=>m.id);
    if(ids.length) readMentions(open,'seen',ids.slice(0,100));
  },350);
}
async function readMentions(open,action,ids=[]) {
  const {account,current}=cloudContext();
  const live=()=>current()&&open===state.open&&state.view==='chat'&&!document.hidden&&reactionSource(open);
  if(!live()||open.mentionBusy)return;
  // The server can report new mentions while the read-all request is in flight.
  const pending=action==='all' ? new Set(open.messages.filter(m=>m.unseen_mention).map(m=>m.id)) : null;
  open.mentionBusy=true;
  const send=(mode,list)=>api('mentions',{account,peer:open.peer,topic_id:open.topic?.id,window_peer:WINDOW_CHAT,action:mode,ids:list});
  try {
    let data=await send(action,ids);
    if(!live()) return;
    if(action==='next'&&data.id) {
      await jumpTo(data.id);
      if(!live()) return;
      if(!data.needs_playback&&visibleReaction(open,data.id)) {
        ids=[data.id];data=await send('seen',ids);
      }
      if(!live()) return;
    }
    for(const m of open.messages) if(pending ? !data.count||pending.has(m.id) : ids.includes(m.id)) m.unseen_mention=false;
    reactionSource(open).mentions=data.count;
    syncMentions(open);
  } catch(error) {if(live()&&action!=='seen') toast(error.message,'error');}
  finally {open.mentionBusy=false;}
}
document.addEventListener('keydown',event=>{
  if(event.altKey&&event.key.toLowerCase()==='m'&&!event.repeat&&reactionSource(state.open)?.mentions&&!currentSheetPanel) {
    event.preventDefault();readMentions(state.open,'next');
  }
});

const statusTints = new Map();
const tintVisible = typeof IntersectionObserver==='undefined' ? null : new IntersectionObserver(items=>{
  for(const entry of items) if(entry.isIntersecting) {
    tintVisible.unobserve(entry.target);
    applyStatusTint(entry.target);
  }
});
function observeStatusTint(badge,id) {
  badge.dataset.emojiId=id;
  if(tintVisible) {
    tintVisible.observe(badge);
    // Header badges should not wait for a scroll observer to deliver the first frame.
    queueMicrotask(() => {
      if (!badge.isConnected || !badge.closest('#chat-list-title, .conversation-header')) return;
      tintVisible.unobserve(badge);
      applyStatusTint(badge);
    });
  }
  else queueMicrotask(()=>applyStatusTint(badge));
}
async function applyStatusTint(badge) {
  const id=badge.dataset.emojiId;
  if(!badge.isConnected || state.locked || !state.account || !/^[0-9]+$/.test(id)) return;
  const key=state.accountRevision+'-'+id;
  if(!statusTints.has(key)){
    while(statusTints.size>=256) statusTints.delete(statusTints.keys().next().value);
    statusTints.set(key,api('telegram_panel',{page:'status_style',account:state.account,args:{document_id:id}})
      .catch(()=>{statusTints.delete(key);return null;}));
  }
  const value=await statusTints.get(key);
  if(!badge.isConnected || !value?.tint || key!==state.accountRevision+'-'+id) return;
  // A single SVG filter recolors alpha without replacing or pausing the animation.
  if(!document.getElementById('status-ink')){
    const ns='http://www.w3.org/2000/svg', make=tag=>document.createElementNS(ns,tag);
    const svg=make('svg'),filter=make('filter'),ink=make('feFlood'),clip=make('feComposite');
    svg.style.cssText='position:fixed;width:0;height:0;pointer-events:none';
    svg.setAttribute('aria-hidden','true');filter.id='status-ink';
    ink.style.floodColor='var(--accent)';ink.setAttribute('result','ink');
    clip.setAttribute('in','ink');clip.setAttribute('in2','SourceAlpha');clip.setAttribute('operator','in');
    filter.append(ink,clip);svg.append(filter);document.body.append(svg);
  }
  badge.classList.add('status-tinted');
}
