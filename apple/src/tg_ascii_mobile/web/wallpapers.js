// The interface background and the message surface are independent.
const remoteWallpapers = new Map();
function wallpaperUrl(file, preview = false) {
  return '/chat-wallpaper?' + resourceAuth() + '&' + new URLSearchParams({
    account: state.account, name: file, preview: preview ? '1' : '0'
  });
}

function resolveChatBackdrop(peer) {
  const look = state.appearance || {}, choices = look.chat_wallpapers || {};
  const key = String(peer), local = choices[key];
  const legacy = look.chats?.[key];
  let chosen = local;
  const follow = local ? !!local.sync : !legacy && choices._follow;
  if (follow && state.account) {
    const account = state.account, cacheKey = account + '/' + key;
    let entry = remoteWallpapers.get(cacheKey);
    if (state.connection === 'online' && (!entry || entry.until < Date.now())) {
      entry = {until: Date.now() + 60000, result: entry?.result};
      remoteWallpapers.set(cacheKey, entry);
      const revision = state.accountRevision;
      api('remote_chat_wallpaper', {account, peer, themes:true}).then(result => {
        if (state.accountRevision !== revision) return;
        if (state.account !== account || state.locked || remoteWallpapers.get(cacheKey) !== entry) return;
        entry.result = result;
        for (const node of document.querySelectorAll('[data-wallpaper-peer]')) {
          if (node.dataset.wallpaperPeer === key) paintChatWallpaper(node, peer);
        }
      }).catch(() => { entry.until = Date.now() + 10000; });
    }
    // Retain Telegram's last rendered wallpaper while offline or reconnecting.
    if (entry?.result !== undefined) chosen = entry.result;
  }
  if (!local && legacy) return {background: backdrop(legacy === 'interface' ? look.background : legacy)};
  if (chosen?.interface) return {background: backdrop(look.background)};
  const mode = document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
  const theme = look.chat_themes?.[key]?.[mode], all = look.chat_themes?.all?.[mode];
  if (!chosen?.file) {
    // Match the native precedence: photo > peer theme > global photo > global theme.
    chosen = [theme, choices.all, all, (!theme && !all) ? choices.fallback : null].find(item => item?.file);
  }
  if (!chosen?.file) return {background:tgChatThemes.background(theme || all)};
  const url = wallpaperUrl(chosen.file);
  return {background: 'url("' + url + '")', motion: chosen.motion};
}

function paintChatWallpaper(node, peer) {
  const look = resolveChatBackdrop(peer);
  node.dataset.wallpaperPeer = String(peer);
  node.style.backgroundImage = look.background;
  tgChatThemes.paint(node, peer);
  node.classList.toggle('moving-wallpaper', !!look.motion && !state.settings?.reduce_animations);
  if (!node.dataset.wallpaperAttached) {
    node.dataset.wallpaperAttached = '1';
    node.addEventListener('pointermove', event => {
      if (!node.classList.contains('moving-wallpaper') || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
      const box = node.getBoundingClientRect();
      node.style.setProperty('--wall-x', (40 + 20 * (event.clientX - box.left) / box.width) + '%');
      node.style.setProperty('--wall-y', (40 + 20 * (event.clientY - box.top) / box.height) + '%');
    }, {passive: true});
  }
}

function updateWallpapers(look, revision) {
  if (state.accountRevision !== revision || state.locked) return;
  remoteWallpapers.clear();
  state.appearance = look;
  applySettings();
  if (state.view === 'settings') render();
}
function setWallpaperFollowing(enabled) {
  const revision = state.accountRevision;
  attempt(() => api('follow_chat_wallpapers', {account: state.account, enabled}), look => updateWallpapers(look, revision));
}

function openWallpaperMenu(chat) {
  const target = chat ? String(chat.id) : 'all';
  const account = state.account, revision = state.accountRevision;
  const alive = () => revision === state.accountRevision && !state.locked;
  const choices = state.appearance?.chat_wallpapers || {};
  const current = choices[target] || (chat && state.appearance?.chats?.[target]);
  const edit = (source, params = {}, record = {}) => {
    if (alive()) editWallpaper(chat, {account, target, source, ...params}, record);
  };
  const gallery = async () => {
    const records = await attempt(() => api('wallpaper_gallery', {account}));
    if (!records || !alive()) return;
    if (!records.length) return toast(t('No backgrounds available'));
    const grid=h('div',{class:'wall-gallery'}), search=h('input',{type:'search',placeholder:t('Buscar')});
    const mode=h('select',{},['','light','dark'].map((v,i)=>h('option',{value:v},t(['All','Light','Dark'][i]))));
    const type=h('select',{},['','pattern','photo','fill'].map((v,i)=>h('option',{value:v},t(['All','Pattern','Image','Color / gradient'][i]))));
    const panel=cloudPanel(t('Telegram backgrounds'),h('div',{},search,h('div',{class:'actions'},mode,type),grid));
    const usable=()=>alive() && currentSheetPanel===panel;
    let pending=[],active=0;
    async function run(){
      while(active<3 && pending.length && usable()){
        const img=pending.shift();
        if(!img.isConnected) continue;
        active++;
        api('wallpaper_preview',{account,id:img.dataset.id}).then(file=>{
          if(file && usable() && img.isConnected) img.src=wallpaperUrl(file,true);
        }).catch(()=>{}).finally(()=>{active--;run();});
      }
    }
    const observer=new IntersectionObserver(items=>{
      for(const entry of items) if(entry.isIntersecting) {
        observer.unobserve(entry.target);pending.push(entry.target);
      }
      run();
    },{root:panel,rootMargin:'100px'});
    function draw(){
      if(!usable()) return;
      observer.disconnect();pending=[];grid.replaceChildren();
      for(const record of records){
        if(mode.value && record.dark!==(mode.value==='dark') || type.value && type.value!==(record.pattern?'pattern':record.has_file?'photo':'fill') ||
            !record.name.toLocaleLowerCase().includes(search.value.trim().toLocaleLowerCase())) continue;
        const img=h('img',{alt:'',decoding:'async'});img.dataset.id=record.id;
        img.style.background=record.colors?.length>1 ? 'linear-gradient('+record.colors.join(',')+')' : record.colors?.[0]||'';
        grid.append(h('button',{class:'btn',title:record.name,onclick:()=>{if(usable())edit('gallery',{catalog_id:record.id},record);}},
            img,h('span',{},record.name)));
        observer.observe(img);
      }
    }
    panel.onDismiss=()=>{observer.disconnect();pending=[];};
    mode.onchange=type.onchange=search.oninput=draw;draw();
  };
  const reset = (sync) => attempt(() => api('apply_chat_wallpaper', {account, target, source: 'reset', sync}),
    look => updateWallpapers(look, revision));
  const actions = [
    [t('Image'), async () => {
      const key = await attempt(pickImage);
      if (key && alive()) edit('image', {key});
    }],
    [t('Color / gradient'), () => edit('fill')],
    [t('Telegram backgrounds'), gallery],
  ];
  if (!chat || (!chat.self && chat.kind !== 'secret')) {
    actions.push([t('Telegram chat themes'), () => { if (alive()) tgChatThemes.open(chat); }]);
  }
  if (current?.source) actions.unshift([t('Preview and edit'), async () => {
    let record = {};
    if (current.source === 'gallery') {
      const rows = await attempt(() => api('wallpaper_gallery', {account}));
      record = rows?.find(row => row.id === current.catalog_id);
      if (!record) return toast(t('No backgrounds available'));
    }
    edit(current.source, {catalog_id:current.catalog_id}, {...record, ...current.options, sync:current.sync});
  }]);
  if (!chat && current?.telegram_link?.startsWith('https://t.me/bg/')) {
    actions.push([t('Open link') + ' · Telegram', () => { if (alive()) openUrl(current.telegram_link); }]);
  }
  if (chat && state.appearance?.background) actions.push([t('Use the interface background'), () =>
    attempt(() => api('apply_chat_wallpaper', {account, target, source: 'interface'}),
      look => updateWallpapers(look, revision))]);
  if (current) actions.push([t('Restore default'), () => current.sync ?
    sheet(t('Restore default'), [[t('Only on this device'), () => reset('')],
      [t('Also in Telegram'), () => reset(current.sync)]]) : reset('')]);
  sheet(chat?.name || t('All chats in this app'), actions);
}

function editWallpaper(chat, request, record) {
  const revision = state.accountRevision;
  const editableColors = request.source === 'fill' || record.pattern || record.colors?.length;
  const colors = (record.colors?.length ? record.colors : ['#d6e2d1']).map(value => h('input', {type:'color', value}));
  const colorList = h('div', {class: 'wallpaper-colors'});
  const redraw = () => colorList.replaceChildren(...colors,
    colors.length < 4 ? button('+', () => { colors.push(h('input', {type:'color',value:'#79a9ba'})); redraw(); if (record.pattern) showPreview(); }) : '',
    colors.length > 1 ? button('−', () => { colors.pop(); redraw(); if (record.pattern) showPreview(); }) : '');
  redraw();
  const angle = h('input', {type:'range', min:0, max:315, step:45, value:record.rotation || 0});
  const intensity = h('input', {type:'range', min:-100, max:100, value:record.intensity ?? 50});
  const [silhouetteRow, silhouettes] = check(t('Colored silhouettes'), Number(intensity.value) < 0);
  silhouettes.onchange = () => {
    const current = Number(intensity.value);
    intensity.value = (silhouettes.checked ? -1 : 1) * (Math.abs(current) || 50);
    intensity.dispatchEvent(new Event('change'));
  };
  intensity.oninput = () => { silhouettes.checked = Number(intensity.value) < 0; };
  const photo=request.source==='image' || record.has_file && !record.pattern;
  const dim=h('input',{type:'range',min:0,max:100,value:record.dimming??0});
  const inks=(record.pattern_colors||[]).map(value=>h('input',{type:'color',value}));
  const inkList=h('div',{class:'wallpaper-colors'});
  function drawInk(){
    inkList.replaceChildren(...inks,inks.length<4 ? button('+',()=>{
      inks.push(h('input',{type:'color',value:['#a256bf','#9144ff','#007aff','#ffacaa'][inks.length]}));
      drawInk();showPreview();
    }):'',inks.length ? button('−',()=>{inks.pop();drawInk();showPreview();}):'');
    silhouettes.disabled=!!inks.length;
  }
  drawInk();
  const [moveRow, motion] = check(t('Motion'), !!record.motion);
  const [blurRow, blur] = check(t('Blur'), !!record.blur);
  const sync = h('select', {}, h('option', {value:''}, t('Only on this device')),
    (chat || !(request.source === 'fill' || (request.source === 'gallery' && !record.has_file))) && (!chat || (chat.kind !== 'secret' && !chat.self))
      ? h('option', {value:'devices'}, chat ? t('On all my devices (Telegram)') : t('Save to my Telegram backgrounds')) : null,
    chat?.kind === 'user' && !chat.self ? h('option', {value:'both'}, t('Also for {name}').replace('{name}',chat.name) + ' · Telegram Premium') : null);
  if (record.sync && [...sync.options].some(option => option.value === record.sync)) sync.value = record.sync;
  const options = () => ({motion: motion.checked, blur: blur.checked,
    ...(editableColors ? {colors:colors.map(node=>node.value),rotation:Number(angle.value)} : {}),
    ...(photo?{dimming:Number(dim.value)}:{}),
    ...(record.pattern ? {intensity:Number(intensity.value),pattern_colors:inks.map(x=>x.value)} : {})});
  const preview = h('img', {class:'wallpaper-preview', alt:t('Preview'), hidden:true});
  let busy = false, panel;
  let serial = 0;
  const showPreview = async () => {
    const requestId = ++serial;
    const result = await attempt(() => api('apply_chat_wallpaper', {...request, options:options(), preview:true}));
    if (result && requestId === serial && panel?.isConnected && revision === state.accountRevision) {
      preview.src = wallpaperUrl(result.file, true); preview.hidden = false;
    }
  };
  formSheet(t('Preview and edit'), [preview,
    editableColors ? colorList : null, editableColors ? labelled(t('Rotation'),angle) : null,
    record.pattern ? silhouetteRow : null, record.pattern ? labelled(t('Intensity'),intensity) : null,
    record.pattern ? labelled(t('Pattern colors')+' · '+t('Only on this device'),inkList) : null,
    moveRow, photo ? blurRow : null, photo ? labelled(t('Dimming'),dim) : null,
    labelled(t('Apply to'),sync), button(t('Preview'),showPreview)].filter(Boolean), t('Apply'), async () => {
      if (busy || revision !== state.accountRevision) return false;
      busy = true;
      try {
        const look = await api('apply_chat_wallpaper', {...request, options:options(), sync:sync.value});
        updateWallpapers(look, revision);
        return currentSheetPanel === panel;
      } catch (error) { toast(error.message,'error'); busy = false; return false; }
    });
  panel = currentSheetPanel;
  if(photo) dim.onchange=blur.onchange=showPreview;
  if (record.pattern) {
    inkList.onchange=showPreview;
    intensity.onchange = showPreview;
    colorList.onchange = showPreview;
    angle.onchange = showPreview;
  }
  panel.onDismiss = () => {
    if (!busy && request.key) api('discard_files', {keys:[request.key]}).catch(()=>{});
  };
  showPreview();
}
