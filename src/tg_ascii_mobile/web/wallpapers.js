// The interface background and the message surface are independent.
const remoteWallpapers = new Map();
function wallpaperUrl(file, preview = false) {
  return '/chat-wallpaper?' + resourceAuth() + '&' + new URLSearchParams({
    account: state.account, name: file, preview: preview ? '1' : '0'
  });
}
function wallpaperSurface(file, preview = false) {
  const url = wallpaperUrl(file, preview);
  return {background:'url("' + url + '")', url, stretch:file.endsWith('.svg')};
}

// An explicit false overrides both inherited values. Theme ids belong to the
// selected variant (the same account can install different day/night themes).
function incomingChoice(key, peer, theme, slot) {
  const look = state.appearance || {};
  const chosen = theme ?? (look.chat_themes?.[peer]?.[slot] ? look.chat_themes[peer] : look.chat_themes?.all);
  const id = chosen?.[slot]?.id || chosen?.id;
  return look[key + '_chats']?.[peer] ?? (id ? look[key + '_themes']?.[id] : undefined) ?? look[key];
}

function adaptiveIncoming(peer, theme, slot = document.documentElement.dataset.theme) {
  return slot === 'dark' && !state.locked && incomingChoice('adaptive_incoming', peer, theme, slot) === true;
}

function adaptiveIncomingControl(scope = '', id = '', changed) {
  const label = t('Adapt incoming bubbles to wallpaper');
  const account = state.account, revision = state.accountRevision;
  const suffix = scope ? '_' + scope : '';
  const key = 'adaptive_incoming' + suffix, colorKey = 'incoming_source' + suffix;
  const current = () => scope ? (state.appearance?.[key + 's']?.[id] ?? '') : !!state.appearance?.adaptive_incoming;
  const select = scope && h('select', {'aria-label':label},
    h('option', {value:''}, t('Default')), h('option', {value:'true'}, t('Always')), h('option', {value:'false'}, t('Never')));
  const row = scope ? labelled(label, select) : switchSetting(label, current(), () => write(key, 'enabled', !current()));
  const input = select || row.querySelector('button');
  const sourceLabel = t('Incoming bubble color source');
  const source = h('select', {'aria-label':sourceLabel},
    scope ? h('option', {value:''}, t('Default')) : null,
    h('option', {value:'telegraph'}, 'TeleGraph'),
    h('option', {value:'auto'}, t('Automatic')),
    h('option', {value:'telegram'}, t('Original Telegram')));
  const sourceRow = labelled(sourceLabel, source);
  function refresh() {
    sourceRow.hidden = scope ? current() === false : !current();
    source.value = scope ? (state.appearance?.[colorKey + 's']?.[id] ?? '') : (state.appearance?.incoming_source ?? 'auto');
    if (select) select.value = String(current());
    else {
      input.setAttribute('aria-checked', String(current()));
      input.textContent = current() ? 'x' : ' ';
    }
  }
  async function write(name, field, value) {
    if (account !== state.account || revision !== state.accountRevision || state.locked) return;
    input.disabled = source.disabled = true;
    await saveLook({[name]:scope ? {target:String(id), [field]:value} : value});
    if (account !== state.account || revision !== state.accountRevision || state.locked || !row.isConnected) return;
    input.disabled = source.disabled = false;
    refresh();
    changed?.();
  }
  if (select) select.onchange = () => write(key, 'enabled', select.value === '' ? null : select.value === 'true');
  source.onchange = () => write(colorKey, 'source', source.value || null);
  refresh();
  return h('div', {class:'adaptive-control'}, row, sourceRow, h('div', {class:'muted small'}, t('Light themes keep incoming bubbles opaque.')));
}

// Keep one clean field for the whole viewport. Scrolling moves the rounded
// bubble masks over it, with no history traversal, canvas or JS scroll handler.
const incomingFields = new WeakMap();
function paintIncomingField(node, enabled, look) {
  const previous = incomingFields.get(node);
  if (!previous && !enabled) return;
  const source = look.url ? look.url + '&bubble=1' : '';
  const account = state.account, revision = state.accountRevision;
  const moving = node.classList.contains('moving-wallpaper') && !matchMedia('(prefers-reduced-motion: reduce)').matches;
  const identity = [source || look.background,look.veil,moving,look.stretch,account,revision].join('|');
  if (enabled && previous?.identity === identity) return;
  if (previous) {
    previous.resize?.disconnect();
    previous.panel?.removeEventListener('scroll', previous.align);
    previous.request?.abort();
    if (previous.objectUrl) URL.revokeObjectURL(previous.objectUrl);
    incomingFields.delete(node);
    for (const key of ['image','size','position']) node.style.removeProperty('--field-' + key);
    node.removeAttribute('data-adaptive-in');
  }
  if (!enabled) return;
  node.setAttribute('data-adaptive-in','');
  const entry = {identity};
  incomingFields.set(node,entry);
  if (!source && !look.background) return; // CSS uses the effective background colour.
  const current = () => incomingFields.get(node) === entry && !state.locked && account === state.account && revision === state.accountRevision;
  const set = (key, value) => node.style.setProperty('--field-' + key, value);
  function ready() {
    if (!current()) return;
    entry.place = (fx = .5, fy = .5) => {
      const rect = node.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      let width = rect.width, height = rect.height;
      if (source && !look.stretch) {
        const ratio = entry.image.naturalWidth / entry.image.naturalHeight;
        height = moving ? height * 1.15 : Math.max(height, width / ratio);
        width = height * ratio;
      }
      set('size', width + 'px ' + height + 'px');
      set('position', (rect.left + (rect.width - width) * fx) + 'px ' + (rect.top + (rect.height - height) * fy) + 'px');
    };
    entry.place();
    set('image', (look.veil || '') + (entry.objectUrl ? 'url("' + entry.objectUrl + '")' : look.background));
  }
  // The protected endpoint is no-store. Reusing the HTTP URL for each
  // background could fetch it again as messages come into view.
  async function load() {
    entry.request = new AbortController();
    try {
      const response = await fetch(source, {signal:entry.request.signal});
      if (!response.ok) return;
      const blob = await response.blob();
      if (!node.isConnected || !current()) return;
      entry.objectUrl = URL.createObjectURL(blob);
      entry.image = new Image();
      entry.image.onload = ready;
      entry.image.src = entry.objectUrl;
    } catch (_) { /* Keep the fallback tint when the wallpaper is unavailable. */ }
  }
  entry.resize = new ResizeObserver(() => {
    if (incomingFields.get(node) !== entry) return;
    if (!node.isConnected || !current()) return paintIncomingField(node,false,{});
    if (!entry.align) {
      // Only a preview inside a sheet can move independently of its viewport.
      entry.align = () => entry.place?.();
      entry.panel = node.closest('.sheet, #settings-scroll');
      entry.panel?.addEventListener('scroll', entry.align, {passive:true});
      const surface = entry.panel || node.closest('.chatwin') || node;
      for (const animation of surface.getAnimations?.() || []) animation.finished.then(entry.align, entry.align);
    }
    if (entry.place) entry.place();
    else if (!entry.request) load();
  });
  entry.resize.observe(node);
  if (!source) ready();
}

function resolveChatBackdrop(peer, allowRemote = true) {
  const look = state.appearance || {}, choices = look.chat_wallpapers || {};
  const key = String(peer), local = choices[key];
  const legacy = look.chats?.[key];
  let chosen = local;
  const follow = local ? !!local.sync : !legacy && choices._follow;
  if (follow && key !== 'all' && state.account) {
    const account = state.account, cacheKey = account + '/' + key;
    let entry = remoteWallpapers.get(cacheKey);
    if (allowRemote && state.connection === 'online' && (!entry || entry.until < Date.now())) {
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
  function interfacePhoto(file) {
    return {background:backdrop(file), url:file ? backgroundUrl(file) : '', veil:backdropVeil()};
  }
  if (!local && legacy) return interfacePhoto(legacy === 'interface' ? look.background : legacy);
  if (chosen?.interface) return interfacePhoto(look.background);
  const mode = document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
  const theme = look.chat_themes?.[key]?.[mode], all = look.chat_themes?.all?.[mode];
  if (!chosen?.file) {
    // Match the native precedence: photo > peer theme > global photo > global theme.
    chosen = [theme, choices.all, all, (!theme && !all) ? choices.fallback : null].find(item => item?.file);
  }
  if (!chosen?.file) return {background:tgChatThemes.background(theme || all)};
  return {...wallpaperSurface(chosen.file), motion:chosen.motion};
}

function paintChatWallpaper(node, peer) {
  const look = resolveChatBackdrop(peer, !node.classList.contains('chat-peek'));
  node.dataset.wallpaperPeer = String(peer);
  node.style.backgroundImage = look.background;
  tgChatThemes.paint(node, peer);
  node.classList.toggle('moving-wallpaper', !!look.motion && !state.settings?.reduce_animations);
  paintIncomingField(node, adaptiveIncoming(peer) && state.settings?.bubbles !== false, look);
  if (!node.dataset.wallpaperAttached) {
    node.dataset.wallpaperAttached = '1';
    node.addEventListener('pointermove', event => {
      if (!node.classList.contains('moving-wallpaper') || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
      const box = node.getBoundingClientRect();
      const x = .4 + .2 * (event.clientX - box.left) / box.width;
      const y = .4 + .2 * (event.clientY - box.top) / box.height;
      node.style.setProperty('--wall-x', (x * 100) + '%');
      node.style.setProperty('--wall-y', (y * 100) + '%');
      incomingFields.get(node)?.place?.(x, y);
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
    [t('Adapt incoming bubbles to wallpaper'), () => {
      if (alive()) cloudPanel(t('Chat background'), adaptiveIncomingControl(chat ? 'chat' : '', target));
    }],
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
  const incoming = h('div', {class:'msg', hidden:true}, t('Reply to your message'));
  const swatch = h('div', {class:'wallpaper-swatch bubbles'}, preview, incoming);
  let previewSurface;
  function updateSample() {
    if (!previewSurface) return;
    incoming.hidden = !adaptiveIncoming(request.target) || state.settings?.bubbles === false;
    tgChatThemes.paint(swatch, request.target);
    paintIncomingField(swatch, !incoming.hidden, previewSurface);
  }
  let busy = false, panel;
  let serial = 0;
  const showPreview = async () => {
    const requestId = ++serial;
    const result = await attempt(() => api('apply_chat_wallpaper', {...request, options:options(), preview:true}));
    if (result && requestId === serial && panel?.isConnected && revision === state.accountRevision) {
      previewSurface = wallpaperSurface(result.file, true);
      preview.src = previewSurface.url; preview.hidden = false;
      updateSample();
    }
  };
  formSheet(t('Preview and edit'), [swatch,
    adaptiveIncomingControl(chat ? 'chat' : '', request.target, updateSample),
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
