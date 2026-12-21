'use strict';
// Each open panel belongs to one account and one visit to its unlocked interface.
function cloudContext() {
  const account = state.account, revision = state.accountRevision;
  return {account, current: () => account === state.account && revision === state.accountRevision && !state.locked};
}

function globalFilters() {
  return state.filters?.current() ? state.filters.params : {};
}

function filterSearch() {
  const owner = cloudContext(), current = globalFilters();
  function choice(key, options) {
    return h('select', {}, options.map(([value, name]) =>
      h('option', {value, selected: value === current[key]}, t(name))));
  }
  const media = choice('kind', [['all','All'],['photos','Photos'],['video','Videos'],['files','Files'],
    ['music','Music'],['voice','Voice messages'],['round','Video messages'],['links','Links'],['gifs','GIF'],['polls','Encuestas']]);
  const scope = choice('scope', [['all','All'],['users','Private chats'],['groups','Groups'],['channels','Channels']]);
  function day(seconds) {
    const d = new Date(seconds * 1000);
    return h('input', {type:'date', value:seconds ? [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),
      String(d.getDate()).padStart(2,'0')].join('-') : '', max:'2038-01-18'});
  }
  const first = day(current.min_date), last = day(current.max_date);
  const [archived, box] = check(t('Archived chats only'), current.archived);
  function apply(params) {
    if (!owner.current()) return;
    state.filters = params ? {...owner, params} : null;
    clearTimeout(globalTimer);
    state.global = null;
    document.getElementById('cloud-filter')?.setAttribute('aria-pressed',String(!!params));
    closeSheet();
    drawChatList();
  }
  formSheet(t('Search filters'), [labelled(t('Media type'),media),labelled(t('Chat type'),scope),
    labelled(t('From date'),first),labelled(t('To date'),last),archived,button(t('Reset'),()=>apply(null))], t('Buscar'), () => {
    const date = (field,time) => field.value ? Math.floor(new Date(field.value+'T'+time).getTime()/1000) : 0;
    const min_date=date(first,'00:00:00'),max_date=date(last,'23:59:59');
    if (!first.checkValidity() || !last.checkValidity() || min_date < 0 || max_date < 0 || max_date && max_date < min_date) {
      toast(t('Check the date range.'),'error'); return false;
    }
    const kind=media.value;
    if (kind==='all' && state.search.trim().length<2) {
      toast(t('Type at least two characters or choose a media type.')); return false;
    }
    apply(kind==='all' && scope.value==='all' && !box.checked && !min_date && !max_date ? null :
      {kind,scope:scope.value,min_date,max_date,archived:box.checked});
  });
}

async function globalJump(item) {
  const owner = cloudContext();
  const chat = state.chats.find(row=>row.id === item.peer) || {id:item.peer,name:item.name};
  const topic = item.message.topic_id || (chat.forum ? 1 : null);
  if (topic) await openForumTopic(chat, {id:topic});
  else await openChat(chat.id, true, chat, false, null, true);
  if (owner.current() && state.open?.peer === item.peer && !state.open.forumList &&
      (!topic || topic === state.open.topic?.id)) await jumpTo(item.message.id);
}

function globalSection(query) {
  const owner=cloudContext(), filters=globalFilters();
  const scope = JSON.stringify([state.account,state.accountRevision,query,filters]);
  const existing=document.getElementById('global');
  if (existing?.dataset.scope === scope) return existing;
  const section=h('div',{class:'global',id:'global','data-scope':scope},h('div',{class:'section-title'},t('Search in Telegram')));
  const current=()=>owner.current() && listMode()==='chats' && state.search.trim().toLowerCase()===query &&
    JSON.stringify(globalFilters())===JSON.stringify(filters);
  const activeSection=()=>document.getElementById('global')?.dataset.scope===scope ? document.getElementById('global') : section;
  const cached=state.global?.scope===scope ? state.global : null;
  const model=state.global=cached || {scope,query,chats:[],messages:[],next:'',busy:false,loaded:false};
  function renderResults(target, append=false, from=0) {
    if (!current() || state.global!==model) return;
    if (!append) target.replaceChildren(target.firstChild);
    target.querySelector('.more-global')?.remove();
    const rows=document.createDocumentFragment();
    if (!append) for (const chat of model.chats) rows.append(peerControl({class:'row peer-control',onclick:()=>openChat(chat.id,true,chat)},
      avatar(chat.id,chat.name),h('div',{class:'body'},h('div',{class:'top'},nameWithStatus(chat.name,chat.emoji_status,true)))));
    for (const {peer,name,message} of model.messages.slice(from)) rows.append(peerControl({
      class:'row peer-control',onclick:()=>globalJump({peer,name,message})},avatar(peer,name),
      h('div',{class:'body'},h('div',{class:'top'},nameWithStatus(name,null,true),h('span',{class:'when'},shortTime(message.date))),
        h('div',{class:'bottom'},h('span',{class:'preview'},message.text || message.caption || message.filename || message.media_label || '…')))));
    if (!model.chats.length && !model.messages.length) rows.append(h('div',{class:'empty'},t('Sin resultados.')));
    if (model.next) rows.append(button(t('Cargar más'),()=>load(model.next),'more-global'));
    target.append(rows);
  }
  async function load(offset='') {
    if (model.busy || state.global!==model || !current()) return;
    model.busy=true;
    const more=activeSection().querySelector('.more-global');
    if (more) more.disabled=true;
    try {
      const data=await api('global_page',{query,account:owner.account,offset,...filters});
      if (!current() || state.global!==model) return;
      if (!offset) {
        model.chats=data.chats || [];
        model.messages=[];
      }
      const from=model.messages.length;
      const seen=new Set(model.messages.map(m=>m.peer+'/'+m.message.id));
      for (const row of data.messages) {
        const key=row.peer+'/'+row.message.id;
        if (!seen.has(key)) { seen.add(key); model.messages.push(row); }
      }
      model.loaded=true;
      model.next=data.next && data.next!==offset ? data.next : '';
      renderResults(activeSection(),!!offset,from);
    } catch (error) {
      if (!current() || state.global!==model) return;
      const target=activeSection();
      target.querySelector('.more-global')?.remove();
      target.querySelector('.spinner')?.remove();
      const expired=offset && error.message.includes('Invalid search cursor.');
      target.append(button(error.message+' · '+t('Reintentar'),()=>load(expired ? '' : offset),'more-global'));
    } finally { model.busy=false; }
  }
  clearTimeout(globalTimer);
  if (model.loaded) renderResults(section);
  else {
    section.append(h('div',{class:'empty spinner'}));
    if (!model.busy) globalTimer=setTimeout(()=>load(),450);
  }
  return section;
}

function pollButton(open) {
  const title=t('Next poll');
  const menu=holdContextMenu(()=>{
    if (open !== state.open || !reactionSource(open)?.poll_votes) return;
    sheet(t('Unread poll votes'),[[t('Mark all poll votes as read'),()=>visitPoll(open,'all')]]);
  },480);
  return h('button',{class:'btn down unread-reaction',id:'next-poll',hidden:true,title,'aria-label':title,
    ...menu.events,onclick:()=>{if(!menu.fired)visitPoll(open,'next');}},
    h('span',{'aria-hidden':'true'},'▥'),h('span',{class:'badge'}));
}

function syncPollButton(open) {
  const control=document.getElementById('next-poll');
  if (!control) return;
  const count=reactionSource(open)?.poll_votes || 0;
  control.hidden=count<1;
  control.lastElementChild.textContent=String(count);
  control.setAttribute('aria-label', t('Unread poll votes')+' · '+count);
}

async function visitPoll(open, action) {
  const owner=cloudContext();
  const current=()=>owner.current() && open===state.open && state.view==='chat' && !document.hidden && reactionSource(open);
  if (!current() || open.pollBusy) return;
  open.pollBusy=true;
  try {
    const page=await api('poll_votes',{account:owner.account,peer:open.peer,action,topic_id:open.topic?.id,window_peer:WINDOW_CHAT});
    if (!current()) return;
    reactionSource(open).poll_votes=page.count;
    syncPollButton(open);
    if (action==='next' && page.id) {
      await jumpTo(page.id);
      if (page.last && current() && !currentSheetPanel && visibleReaction(open,page.id)) {
        confirmThen(t('Mark all poll votes as read'),()=>{if(current()) visitPoll(open,'all');},'primary');
      }
    }
  } catch(error) { if(current()) toast(error.message,'error'); }
  finally { open.pollBusy=false; }
}

function loadBirthdays() {
  const owner=cloudContext();
  if (state.birthdays?.current() && Date.now()<state.birthdays.until) return;
  const request=state.birthdays={...owner,until:Date.now()+60000,items:[]};
  api('birthdays',{account:owner.account}).then(items=>{
    if (!owner.current() || state.birthdays!==request) return;
    const now=new Date();
    request.until=Math.min(+now+6*3600000,+new Date(now.getFullYear(),now.getMonth(),now.getDate()+1));
    request.items=items;
    drawContacts();
  }).catch(()=>{});
}

function birthdayRows() {
  if (!state.birthdays?.current() || !state.birthdays.items.length) return [];
  const nodes=[h('div',{class:'section-title'},t('Birthdays'))];
  for (const row of state.birthdays.items) nodes.push(peerControl({class:'row peer-control',
    onclick:()=>openProfile({id:row.id,name:row.name,kind:'user'})},avatar(row.id,row.name),
    h('span',{class:'body'},nameWithStatus(row.name,null,true),
      h('span',{class:'bottom'},'🎂 ',row.when===0?t('Hoy'):row.when===1?t('Tomorrow'):t('Ayer')))));
  nodes.push(h('div',{class:'section-title'},t('Contactos')));
  return nodes;
}

function soundAction(message, peer) {
  const owner=cloudContext();
  return [t('Save for notifications'),async()=>{
    if (!owner.current()) return;
    const saved=await attempt(()=>api('tone_change',{account:owner.account,action:'save',peer,message_id:message.id}));
    if (saved && owner.current()) toast(t('Sound saved.'));
  }];
}

function cloudPanel(title,body) {
  const layer=document.getElementById('sheet-layer');
  const panel=h('div',{class:'sheet form cloud-form',onclick:event=>event.stopPropagation()},
    h('h3',{},title),body,button(t('Cerrar'),closeSheet));
  layer.replaceChildren(panel);
  activateSheet(layer);
  layer.onclick=closeSheet;
  return panel;
}

async function toneLibrary() {
  const {account,current}=cloudContext();
  const data=await attempt(()=>api('tone_library',{account}));
  if (!data || !current()) return;
  const body=h('div'), panel=cloudPanel(t('Telegram sounds'),body);
  panel.classList.add('tone-library');
  const live=()=>current() && currentSheetPanel===panel;
  let playing=null, busy=false, ticket=0;
  function stop() {
    ++ticket;
    if (playing) {
      playing.audio.pause(); playing.audio.removeAttribute('src'); playing.audio.load();
      playing.button.textContent=t('Play sound'); playing=null;
    }
  }
  panel.onDismiss=stop;
  async function play(item,node) {
    const same=playing?.button===node;
    stop();
    if (same) return;
    const key=ticket;
    const data=await attempt(()=>api('tone_preview',{account,tone:item.id}));
    if (!live() || ticket!==key || !data) return;
    const audio=new Audio('data:'+data.mime+';base64,'+data.base64);
    playing={audio,button:node}; node.textContent=t('Stop playback');
    audio.onended=()=>{if (ticket===key) stop();};
    try { await audio.play(); }
    catch(_) { if (live() && ticket===key) { stop(); toast(t('Could not play this sound.'),'error'); } }
  }
  async function modify(params) {
    if (busy || !current()) return;
    busy=true; stop();
    try {
      await api('tone_change',{account,...params});
      if (live()) await toneLibrary();
    } catch (e) { if(live())toast(e.message,'error'); }
    finally { busy=false; }
  }
  const input=h('input',{type:'file',accept:'audio/*,.ogg,.opus',hidden:true});
  input.onchange=()=>{
    const file=input.files[0]; input.value='';
    if (!file || !live()) return;
    if (file.size>data.max_size) return toast(t('This audio file is too large.'),'error');
    const reader=new FileReader();
    reader.onload=()=>{if(live())modify({action:'upload',filename:file.name,data:reader.result.split(',')[1]});};
    reader.onerror=()=>{if(live())toast(t('Error'),'error');};
    reader.readAsDataURL(file);
  };
  const upload=button(t('Add sound'),()=>{keepUnlocked();input.click();},'primary');
  upload.disabled=data.items.length>=data.max_count;
  body.append(h('p',{class:'muted'},t('Maximum duration')+' '+data.max_duration+' s · '+t('Maximum size')+' '+
    Math.floor(data.max_size/1024)+' KB · '+data.items.length+'/'+data.max_count),
    h('p',{class:'muted'},t('Your system may use its own sound for some notifications.')),input,upload);
  if (!data.items.length) body.append(h('p',{},t('No notification sounds yet.')));
  for (const item of data.items) {
    const preview=button(t('Play sound'),e=>play(item,e.currentTarget));
    const remove=button(t('Remove sound'),()=>{
      stop();
      const confirmation=h('div',{class:'actions'},button(t('Confirm'),()=>modify({action:'remove',tone:item.id}),'danger'),
        button(t('Cancelar'),()=>{question.remove();remove.hidden=false;}));
      const question=h('div',{},t('Remove this sound from your account?'),confirmation);
      remove.hidden=true;remove.parentElement.append(question);
    },'danger');
    body.append(h('div',{class:'cloud-tone'},h('strong',{},item.title),preview,remove));
  }
}

async function businessPanel(which) {
  const {account,current}=cloudContext();
  const info=await attempt(()=>api('business_info',{account}));
  if (!info || !current()) return;
  if (!info.allowed) return toast(t('Telegram Business is unavailable for this account.'));
  const location=which==='location', content=h('div');
  const panel=cloudPanel(t(location?'Business location':'Business hours'),content);
  const live=()=>current() && currentSheetPanel===panel;
  const reset=button(t(location?'Remove business location':'Remove business hours'),()=>{
    reset.hidden=true;
    const prompt=h('div',{class:'actions'},button(t('Confirm'),()=>save(true),'danger'),
      button(t('Cancelar'),()=>{reset.hidden=false;prompt.remove();}));
    reset.parentElement.append(prompt);
  },'danger');
  const submit=button(t('Guardar'),()=>save(false),'primary');
  let payload;
  async function save(clear) {
    if (!live() || submit.disabled) return;
    const value=payload(clear);
    if (!value) return;
    submit.disabled=true;
    try {
      if (location) await api('business_location',{account,...value});
      else await api('business_hours',{account,...value});
      if (live()) { closeSheet(); toast(t('Saved.')); }
    } catch(e) { if (live()) toast(e.message,'error'); }
    finally {submit.disabled=false;}
  }
  if (location) {
    const address=h('input',{value:info.address,maxlength:96});
    const lat=h('input',{type:'number',step:'any',min:-90,max:90,value:info.lat});
    const lon=h('input',{type:'number',step:'any',min:-180,max:180,value:info.lon});
    content.append(labelled(t('Address'),address),h('p',{class:'muted'},t('Use both coordinates or leave both blank.')),
      labelled(t('Latitude'),lat),labelled(t('Longitude'),lon));
    reset.hidden=!info.address;
    payload=clear=>{
      if (clear) return {address:''};
      if (!address.value.trim()) { address.focus(); return; }
      if (!lat.checkValidity() || !lon.checkValidity() || !!lat.value!==!!lon.value) {
        toast(t('Enter valid coordinates.'),'error'); return;
      }
      return {address:address.value.trim(),lat:lat.value?+lat.value:null,lon:lon.value?+lon.value:null};
    };
  } else {
    reset.hidden=!info.hours.length;
    const local=Intl.DateTimeFormat().resolvedOptions().timeZone;
    const zone=h('select',{},info.zones.map(z=>h('option',{value:z.id,selected:z.id===(info.timezone||local)},z.name+' · '+z.id)));
    content.append(labelled(t('Time zone'),zone));
    const shifts=new Set();
    function clock(m) {return String(Math.floor(m%1440/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0');}
    const minute=input=>{const [h,m]=input.value.split(':').map(Number);return h*60+m;};
    ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].forEach((day,i)=>{
      const rows=h('div');
      function add(s=540,e=1020) {
        const start=h('input',{type:'time',value:clock(s),'aria-label':t('Opening time'),required:true});
        const end=h('input',{type:'time',value:clock(e),'aria-label':t('Closing time'),required:true});
        const shift={i,start,end}; shifts.add(shift);
        const row=h('div',{class:'cloud-shift'},start,end,button(t('Remove interval'),()=>{shifts.delete(shift);row.remove();}));
        rows.append(row);
      }
      for(const [a,b] of info.hours) for (const base of [i*1440,(i+7)*1440]) {
        const from=Math.max(base,a),to=Math.min(base+1440,b);
        if(to>from)add(from-base,to-base);
      }
      content.append(h('div',{class:'cloud-weekday'},h('strong',{},t(day)),rows,
        button(t('Add interval'),()=>add()),button(t('Open 24 hours'),()=>add(0,1440))));
    });
    payload=clear=>{
      const hours=[];
      if (!clear) for (const {i,start,end} of shifts) {
        const a=minute(start),b=minute(end);
        if (!start.checkValidity() || !end.checkValidity() || b===a && a!==0) {
          toast(t('Check the opening and closing times.'),'error'); return;
        }
        hours.push([i*1440+a,i*1440+b+(b<=a?1440:0)]);
      }
      if (!clear && (!hours.length || !zone.value)) {
        toast(t('Check the opening and closing times.'),'error');return;
      }
      return {hours,timezone:zone.value};
    };
  }
  content.append(h('div',{class:'actions'},submit,reset));
}
