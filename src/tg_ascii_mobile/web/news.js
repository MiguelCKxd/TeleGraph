'use strict';

window.tgNews = (() => {
  const sections = {for_you: 'Para ti', added: 'Añadidos'};
  const messages = {
    premium_required: 'Noticias requiere Telegram Premium.',
    unavailable: 'Noticias no está disponible en esta cuenta.',
    unsupported: 'Esta versión no admite Noticias de Telegram.',
  };
  const labels = ['Noticias', ...Object.values(sections), ...Object.values(messages), 'Abrir publicación',
    'Cargar más', 'No hay publicaciones.', 'Patrocinado', 'Recomendado', 'Información del patrocinador',
    'Mostrar en Apple TV', '¿Mostrar esta publicación en Apple TV?', 'Publicación compartida con Apple TV.',
    'No se pudieron cargar las noticias.', 'Abrir enlace externo', 'Actualizar'];
  // Page objects, cached rows and actions belong to exactly one account visit.
  let visit = null, selected = 'added';
  let preferences = null, pendingHide = null, settingsPanel = null, writer = null, writes = Promise.resolve();
  const identity = () => ({account: state.account, revision: state.accountRevision});
  const current = owner => owner && state.account === owner.account && state.accountRevision === owner.revision &&
    state.stage === 'ready' && !state.locked && WINDOW_CHAT === null;
  const eligible = () => (state.view === 'news' || (WIDE() && !listCoversAll() && listMode() === 'news')) && current(visit);
  const live = p => eligible() && !document.hidden && visit.pages.get(selected) === p;
  const keyOf = row => row.peer + '/' + row.id;
  const blocked = (owner,row) => owner.excluded.has(row.peer) || owner.hidden.has(keyOf(row));

  function pause(p) {
    if (!p) return;
    if (pendingHide?.page === p) finishHide('less');
    if (p.request) { p.interrupted = true; p.request.abort(); p.request = null; }
    p.openRequest?.abort(); p.openRequest = null;
    clearTimeout(p.timer);
    p.cancelGesture?.();
    p.cancelLayout?.();
    p.observer?.disconnect();
    p.scroll.removeEventListener('scroll', p.inspectAds);
  }
  function close() {
    if (visit) for (const p of visit.pages.values()) pause(p);
    visit = null;
    if (!current(preferences)) preferences = null;
    selected = preferences?.section || 'added';
  }
  function sync() {
    if (writer && !current(writer)) {
      writer = null;
      writes = Promise.resolve(); // A disconnected account must not block a different account.
    }
    if (visit && !eligible()) close();
    if (!current(preferences)) preferences = null;
    if (settingsPanel && !current(settingsPanel.owner)) closeSheet(true);
  }
  function open() {
    if (WINDOW_CHAT !== null || state.locked || state.stage !== 'ready' || state.view === 'news') return;
    go('news');
  }
  function write(owner, changes) {
    // Preserve the order of quick tab/zoom changes, even when the network is slow.
    if (!current(owner)) return Promise.resolve(null);
    writer = identity();
    const queued = writes.then(async () => {
      if (!current(owner)) return null;
      NO_RETRY.add('news_update');
      const result = await api('news_update', {account: owner.account, changes});
      if (!current(owner)) return null;
      preferences = {...preferences, ...identity(), ...changes, ...result};
      return result;
    });
    writes = queued.catch(() => {});
    return queued;
  }
  function action(owner, section, kind, row = {}) {
    if (!current(owner)) return Promise.resolve(false);
    NO_RETRY.add('news_action');
    return api('news_action', {account: owner.account, section, action: kind, peer: row.peer, id: row.id});
  }
  function report(p, kind, row) {
    if (live(p)) action(p, p.section, kind, row).catch(() => {});
  }
  function problem(owner, error) {
    if (current(owner)) toast(error.message || t('Error'), 'error');
  }
  function choose(section, persist = true) {
    if (selected === section || !eligible()) return;
    const owner = visit;
    pause(visit.pages.get(selected));
    selected = section;
    render();
    visit.pages.get(section)?.tabs.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
    if (persist) {
      const intent = owner.selection = {};
      write(owner, {section}).catch(error => problem(owner, error)).finally(() => {
        if (owner.selection === intent) owner.selection = null;
      });
    }
  }
  function setStatus(p, text, action, detail) {
    p.status.textContent = text ? t(text) + (detail ? '\n' + detail : '') : '';
    p.more.hidden = !action;
    p.more.textContent = action ? t(action) : '';
  }
  function setLayout(p, enabled) {
    p.feed.classList.toggle('expanded', enabled);
    p.layout.setAttribute('aria-label', enabled ? t('Compact') : t('Expanded'));
    p.layout.title = p.layout.getAttribute('aria-label');
    p.layout.replaceChildren(glyph(enabled ? 'compact' : 'expand'));
  }
  // Measure the live nodes, including their current transforms on a quick reversal.
  // Offscreen rows only need their starting position if the new layout brings them in.
  function layoutFrames(p, frame, animate) {
    const rows = [];
    for (const node of [p.search, ...p.feed.children, p.status, p.more]) {
      if (node.hidden) continue;
      const rect = node.getBoundingClientRect();
      if (!animate && rect.top >= frame.bottom) break;
      const visible = Math.min(rect.bottom, frame.bottom) - Math.max(rect.top, frame.top);
      const parts = [];
      if (animate && visible > 0 && node.matches('.news-rail')) {
        const shared = '.avatar, .news-channel strong, time, .news-copy p, .news-media, .news-file, .news-translation, .news-tv';
        for (const part of node.querySelectorAll(shared)) {
          const box = part.getBoundingClientRect();
          if (!box.width || !box.height) continue;
          const item = {part, old:box};
          if (part.matches('p, .news-media')) {
            const style = getComputedStyle(part);
            item.style = {fontSize:style.fontSize, color:style.color};
            item.crop = part.closest('.news-sizing')?.querySelector('.news-thumb')?.getBoundingClientRect();
          }
          parts.push(item);
        }
      }
      rows.push({node, rect, visible, parts});
    }
    return rows;
  }
  function animateLayout(p, rows, frame, expanded) {
    const animations = [];
    const move = (node, from, to, easing = 'cubic-bezier(.22,.8,.25,1)') => {
      const animation = node.animate([from, to], {duration:320, easing, fill:'both'});
      animations.push(animation);
      interfaceAnimations.set(node, animation);
    };
    // Finish all reads before starting any animation. Only the rows and their parts move.
    for (const row of rows) {
      row.target = row.node.getBoundingClientRect();
      for (const item of row.parts) item.box = item.part.getBoundingClientRect();
    }
    const slots = [];
    p.feed.classList.add('news-resizing');
    for (const {node, rect, visible, target, parts} of rows) {
      if (visible <= 0 && (target.bottom <= frame.top || target.top >= frame.bottom)) continue;
      const dy = rect.top - target.top;
      if (dy) move(node, {transform:`translateY(${dy}px)`}, {transform:'none'});
      if (expanded) {
        for (const extra of node.querySelectorAll('.news-views, .news-read-more, .webpage')) {
          move(extra, {opacity:0}, {opacity:1}, 'cubic-bezier(.7,0,.7,1)');
        }
      }
      for (const {part,old,box,style,crop} of parts) {
        if (!box.width || !box.height) continue;
        const x = old.left - box.left, y = old.top - box.top - dy;
        const from = {transform:`translate(${x}px,${y}px)`}, to = {transform:'none'};
        if (part.matches('.avatar')) {
          from.transform += ` scale(${old.width / box.width})`;
        } else if (part.matches('strong, time')) {
          from.transform += ` scale(${old.height / box.height})`;
        } else if (style) {
          // Reserve the destination size without reflowing the rest of the feed
          // as text wraps and the same cropped picture grows inside its slot.
          const size = r => ({width:r.width+'px',height:r.height+'px'});
          const slot = part.parentNode;
          slots.push(slot);
          slot.classList.add('news-sizing');
          move(slot, size(box), size(box));
          Object.assign(from,style,size(old));
          Object.assign(to,size(box));
          // Interpolate the crop too. A tall portrait must not jump from cover
          // to contain when the expanded card reaches its height limit.
          const image = part.querySelector('.news-thumb');
          if (image?.naturalWidth) {
            const picture = (r, fit) => {
              const scale = (fit ? Math.min : Math.max)(r.width / image.naturalWidth, r.height / image.naturalHeight);
              return size({width:image.naturalWidth * scale, height:image.naturalHeight * scale});
            };
            move(image,crop ? size(crop) : picture(old,!expanded),picture(box,expanded));
          }
        }
        move(part, from, to);
      }
    }
    const cancel = p.cancelLayout = () => {
      for (const animation of animations) {
        const node = animation.effect.target;
        if (interfaceAnimations.get(node) === animation) interfaceAnimations.delete(node);
        animation.cancel();
      }
      for (const slot of slots) slot.classList.remove('news-sizing');
      p.feed.classList.remove('news-resizing');
      p.cancelLayout = null;
    };
    Promise.allSettled(animations.map(a => a.finished)).then(() => {
      if (p.cancelLayout === cancel) { cancel(); p.inspectAds(); }
    });
  }
  function expand(p, value, pinchY, persist = true) {
    if (!eligible() || visit.pages.get(selected) !== p || (persist && !live(p)) || visit.expanded === value) return;
    const owner = visit;
    const frame = p.scroll.getBoundingClientRect();
    const animate = p.feed.animate && !reducedMotion.matches && !state.settings?.reduce_animations && live(p);
    const rows = layoutFrames(p,frame,animate);
    const posts = rows.filter(row => row.visible > 0 && row.node.matches('.news-rail'));
    // A pinch over a gap or an ad follows the nearest post. With the button,
    // skip any sliver of the preceding story still visible above the heading.
    const distance = ({rect}) => Math.max(0,rect.top-pinchY,pinchY-rect.bottom);
    const target = pinchY == null ?
      posts.find(row => row.visible >= Math.min(44,row.rect.height / 2)) || posts[0] :
      posts.reduce((best,row) => !best || distance(row) < distance(best) ? row : best, null);
    p.cancelLayout?.();
    visit.expanded = value;
    for (const page of visit.pages.values()) setLayout(page, value);
    if (target) {
      const box = target.node.getBoundingClientRect();
      const y = target.rect.top;
      // If a tall post shrinks past the top edge, keep its compact version in view.
      p.scroll.scrollTop += box.top - (y + box.height < frame.top + Math.min(44,box.height / 2) ? frame.top : y);
    }
    if (animate && posts.length) animateLayout(p,rows,frame,value);
    else p.inspectAds();
    if (persist) write(owner, {expanded:value}).catch(error => {
      if (visit === owner && owner.expanded === value) expand(owner.pages.get(selected),!value,null,false);
      problem(owner,error);
    });
  }
  function menu(p) {
    if (!live(p)) return;
    sheet(t('Noticias'), [
      [t('Reload feed'), () => refresh(p, true, true)],
      [t('Mark all as read'), async () => {
        if (!live(p)) return;
        try {
          if (await action(p, p.section, 'read_all') && live(p)) {
            for (const page of visit.pages.values()) {
              for (const {row} of page.rows.values()) row.unread = false;
              page.feed.querySelectorAll('.news-unread').forEach(node => node.classList.remove('news-unread'));
            }
            toast('✓ '+t('Mark all as read'));
          }
        } catch (error) { problem(p, error); }
      }],
      [(visit.expanded ? '' : '✓ ') + t('Compact'), () => expand(p, false)],
      [(visit.expanded ? '✓ ' : '') + t('Expanded'), () => expand(p, true)],
    ]);
  }
  function glyph(kind) {
    const paths = {compact:'M3 9h6V3m12 12h-6v6M9 9 2 2m13 13 7 7',
      expand:'M10 14 3 21m0-7v7h7M14 10l7-7m0 7V3h-7',
      eye:'M2 12Q12 -3 22 12Q12 27 2 12M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0'};
    return h('span', {class:'news-glyph', 'aria-hidden':'true',
      html:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[kind]+'"/></svg>'});
  }
  function pinch(p) {
    const distance = touches => Math.hypot(touches[1].clientX - touches[0].clientX, touches[1].clientY - touches[0].clientY);
    let initial = 0, centerY;
    p.scroll.addEventListener('touchstart', event => {
      // The document's back gesture accepts the entire leading third on iOS. Within posts,
      // reserve only the screen edge for back, leaving ordinary swipes to the recommendation.
      if (PLATFORM !== 'Android' && event.touches.length === 1 && event.touches[0].clientX > 20 &&
          event.target.closest('.news-rail')) event.stopPropagation();
      initial = event.touches.length === 2 ? distance(event.touches) : 0;
      if (initial) {
        p.cancelGesture?.();
        const [a,b] = event.touches;
        centerY = (a.clientY+b.clientY)/2;
      }
    }, {passive:true});
    p.scroll.addEventListener('touchmove', event => {
      if (!initial || event.touches.length !== 2) return;
      if (event.cancelable) event.preventDefault();
      const ratio = distance(event.touches) / initial;
      if (ratio > 1.18 || ratio < .82) {
        initial = 0;
        expand(p, ratio > 1, centerY);
      }
    }, {passive:false});
  }
  function create(section, query = '', refresh = false) {
    const p = {...identity(), section, query, refresh, seen:new Set(), rows:new Map(), ads:[],
      adTargets:new Map(), viewed:new Set(), cursor:null, first:true, morePages:true};
    p.tabs = h('div', {class:'news-tabs', role:'group', 'aria-label':t('Noticias')},
      Object.entries(sections).map(([key,title]) => h('button', {type:'button',
        'aria-pressed':String(key===section), onclick:() => choose(key)}, t(title))));
    p.feed = h('div', {class:'news-feed'});
    p.status = h('div', {class:'news-status muted', role:'status'});
    p.more = button(t('Cargar más'), () => load(p));
    p.search = h('input', {type:'search', class:'news-search', maxlength:512, 'data-search-scope':'news:'+section,
      'aria-label':t('Buscar'), placeholder:t('Buscar'), value:query, dir:'auto'});
    p.search.oninput = () => {
      clearTimeout(p.timer);
      if (section === 'added') filterAdded(p);
      else p.timer = setTimeout(() => search(p), 300);
    };
    p.search.onsearch = () => { if (section === 'for_you') search(p); };
    p.scroll = h('div', {class:'scroll news-scroll', tabindex:'0', 'aria-label':t(sections[section])},
      p.search, p.feed, p.status, p.more);
    const hold = holdContextMenu(() => menu(p), 480);
    let timer;
    const stop = () => clearTimeout(timer);
    p.layout = h('button', {type:'button', class:'news-layout', ...hold.events,
      'aria-haspopup':'menu', onclick:() => { if (!hold.fired && live(p)) expand(p, !visit.expanded); },
      onpointerdown:event => {
        hold.events.onpointerdown(event);
        if (event.pointerType === 'mouse' && event.button === 0)
          timer = setTimeout(() => p.layout.dispatchEvent(new Event('contextmenu')),gestureValue('long_press_ms',480));
      },
      onpointerup:stop, onpointercancel:stop, onpointerleave:stop,
      onkeydown:event => {
        hold.events.onkeydown();
        if (event.key==='ContextMenu' || (event.shiftKey && event.key==='F10')) hold.events.oncontextmenu(event);
      }});
    setLayout(p, visit.expanded);
    pinch(p);
    // Keep press-and-hold in the web view even when simple bar buttons are mirrored by iOS.
    p.nodes = [h('div', {class:'bar news-bar'}, h('span', {class:'news-leading'}, backButton(),
      h('button', {class:'btn', title:t('News settings'), 'aria-label':t('News settings'), onclick:openNewsSettings}, '⚙')),
      p.tabs, h('span',{},p.layout), statusNode()), p.scroll];
    p.inspectAds = () => {
      if (p.cancelLayout || !p.adTargets.size || !live(p) || !document.getElementById('sheet-layer').hidden || window.tgNativeDialogs?.sync()) return;
      const frame = p.scroll.getBoundingClientRect();
      for (const [node, id] of p.adTargets) {
        const rect = node.getBoundingClientRect();
        if (rect.height <= 0 || rect.width <= 0 || rect.top < Math.max(frame.top, 0) ||
            rect.bottom > Math.min(frame.bottom, innerHeight) || rect.left < 0 || rect.right > innerWidth) continue;
        const x = (rect.left + rect.right) / 2;
        if (![rect.top + 1, (rect.top + rect.bottom) / 2, rect.bottom - 1].every(y =>
          node.contains(document.elementFromPoint(x, y)))) continue;
        p.adTargets.delete(node); p.observer?.unobserve(node);
        if (!p.viewed.has(id)) {
          p.viewed.add(id);
          adEvent(p, id, false).catch(() => {});
        }
      }
    };
    if (window.IntersectionObserver) p.observer = new IntersectionObserver(p.inspectAds, {root: p.scroll, threshold: 1});
    setStatus(p, '', '');
    return p;
  }
  function activate(p) {
    if (!live(p)) return;
    if (p.dirty) return refresh(p);
    if (p.section === 'for_you' && p.query !== p.search.value.trim()) return search(p);
    watchImages(p.feed);
    for (const node of p.adTargets.keys()) p.observer?.observe(node);
    p.scroll.addEventListener('scroll', p.inspectAds, {passive: true});
    if (p.first && !p.tried) load(p);
    else if (!p.request && p.interrupted) {
      p.interrupted = false;
      setStatus(p, '', 'Reintentar');
    }
    p.inspectAds();
  }
  function filterAdded(p) {
    const term = searchText(p.search.value);
    for (const {row,rail} of p.rows.values()) {
      if (pendingHide?.rail === rail || visit.excluded.has(row.peer) || visit.hidden.has(keyOf(row))) continue;
      rail.hidden = !!term && ![row.channel,row.text,row.original].some(text => searchText(text).includes(term));
    }
    if (!p.first && !p.request) pageStatus(p);
  }
  function pageStatus(p) {
    const empty = p.search.value.trim() ? 'Sin resultados.' : 'No hay publicaciones.';
    setStatus(p, p.feed.querySelector('.news-rail:not([hidden]),.news-ad,.news-interests,.news-undo') ? '' : empty,
      p.morePages ? 'Cargar más' : '');
  }

  function search(p) {
    const query = p.search.value.trim();
    if (!live(p) || p.query === query) return;
    refresh(p, false);
  }
  // Keep the post under the reader when a cached first page is replaced.
  // Never reuse an anchor for a different tab, account, query or filter.
  function keptPosition(p) {
    if (p.scroll.scrollTop <= 0 || !p.rows.size) return null;
    const frame = p.scroll.getBoundingClientRect(), anchors = [];
    for (const [key, {rail}] of p.rows) {
      if (rail.hidden) continue;
      const rect = rail.getBoundingClientRect();
      if (rect.top >= frame.bottom) break;
      if (rect.bottom > frame.top) anchors.push([key, rect.top]);
    }
    return () => {
      for (const [key, top] of anchors) {
        const node = p.rows.get(key)?.rail;
        if (!node || node.hidden) continue;
        const delta = node.getBoundingClientRect().top - top;
        if (Math.abs(delta) >= 1) p.scroll.scrollTop += delta;
        return;
      }
    };
  }
  function clearPosts(p) {
    p.cancelLayout?.();
    p.observer?.disconnect();
    p.rows.clear();
    p.seen.clear();
    p.adTargets.clear();
    p.viewed.clear();
    p.feed.replaceChildren();
  }
  function refresh(p, reload = true, keep = false) {
    if (!live(p)) return;
    pause(p);
    // Keep the current edition during a manual refresh, never across a search or a filter change.
    if (!keep || p.query !== p.search.value.trim()) clearPosts(p);
    Object.assign(p,{ads:[],cursor:null,tried:false,interrupted:false,retried:false,dirty:false,
      morePages:true,first:true,refresh:reload,query:p.search.value.trim()});
    p.scroll.scrollTop = 0;
    activate(p);
  }
  function invalidate(section) {
    const p = visit?.pages.get(section);
    if (!p) return;
    if (live(p)) refresh(p);
    else { pause(p); p.dirty = true; }
  }
  function settingsChanged(data) {
    if (!data || (data.account && data.account !== state.account) || !current(identity())) return;
    const previous = {folder_ids:[],include_archived:true,translate_to:'',skip_languages:[],...preferences};
    if (visit?.selection) data = {...data, section:selected};
    preferences = {...preferences, ...data, ...identity()};
    settingsPanel?.update(data);
    if (!eligible()) return;
    const changed = key => Object.prototype.hasOwnProperty.call(data,key) && JSON.stringify(previous?.[key]) !== JSON.stringify(data[key]);
    if (visit.loading) { visit.loading = false; enter(visit, preferences); return; }
    if (data.section in sections) choose(data.section, false);
    if (typeof data.expanded === 'boolean') expand(visit.pages.get(selected), data.expanded, null, false);
    if (changed('include_archived') || changed('folder_ids')) invalidate('added');
    if (changed('translate_to') || changed('skip_languages') || changed('selected')) invalidate('for_you');
  }
  function enter(owner, data) {
    if (visit !== owner || !eligible()) return;
    if (data) preferences = {...data,...identity()};
    selected = preferences?.section in sections ? preferences.section : 'added';
    owner.expanded = preferences?.expanded ?? true;
    owner.loading = false;
    render();
  }
  function view() {
    sync();
    if (!visit) {
      const owner = visit = {...identity(), pages:new Map(), loading:true, hidden:new Set(), excluded:new Set(), dismissing:new Set()};
      // Wait for this account's previous selection. Never request the other feed speculatively.
      writes.then(() => owner === visit && api('news_settings', {account:owner.account})).catch(() => null)
        .then(data => { if (owner.loading) enter(owner, data); });
    }
    if (visit.loading) return [h('div', {class:'bar'},backButton(),h('div',{class:'title'},t('Noticias')),statusNode()),
      h('div', {class:'center muted'}, t('Cargando...'))];
    if (!visit.pages.has(selected)) visit.pages.set(selected, create(selected));
    const p = visit.pages.get(selected);
    queueMicrotask(() => activate(p));
    return p.nodes;
  }
  async function source(p, row, channel = false) {
    if (!live(p)) return;
    if (p.openRequest) return;
    report(p, channel ? 'open_channel' : 'open_post', row);
    const request = p.openRequest = new AbortController();
    let chat;
    try {
      chat = await openChat(row.peer, true, {id: row.peer, name: row.channel, kind: 'channel'}, true,
        {active: () => live(p), signal: request.signal});
    } finally { if (p.openRequest === request) p.openRequest = null; }
    if (!channel && chat && chat === state.open && state.account === p.account && state.accountRevision === p.revision && !state.locked)
      await jumpTo(row.id);
  }
  function share(p, row) {
    if (!live(p)) return;
    const title = [t('¿Mostrar esta publicación en Apple TV?'), row.channel, row.text.slice(0, 100)].filter(Boolean).join('\n');
    confirmThen(title, async () => {
      if (!live(p)) return;
      try {
        await api('tv_share_news', {account: p.account, peer: row.peer, id: row.id});
        if (live(p)) toast(t('Publicación compartida con Apple TV.'));
      } catch (error) { if (live(p)) toast(error.message, 'error'); }
    }, '');
  }
  function mediaKind(row) {
    const mime = row.media || '';
    if (mime === 'photo' || mime.startsWith('image/')) return 'image';
    if (mime.startsWith('video/')) return 'video';
    return '';
  }
  function gallery(p, row) {
    if (!live(p) || !row.preview_safe || !mediaKind(row)) return;
    const list = [...p.rows.values()].map(item => item.row).filter(item =>
      item.peer === row.peer && item.id !== row.id && item.preview_safe && mediaKind(item) && !blocked(visit,item));
    list.push(row);
    const items = list.sort((a,b) => a.id-b.id).map(item => ({id:item.id, row:item, sender:item.channel,
      time:shortTime(item.date), kind:mediaKind(item), protected:item.protected, caption:item.text}));
    const stream = globalThis.crypto?.randomUUID?.() || Date.now().toString(36);
    presentGallery({layer:mediaDialog(row.channel), title:row.channel, items:() => items,
      selected:items.find(item => item.row === row), active:() => live(p),
      source:(item, thumb) => mediaUrl(row.peer, item.id, thumb, true, item.kind === 'video' ? stream : ''),
      olderStep:-1, hasMore:() => false, allowSystemPlayer:true,
      exportItem:(item, mode, feedback) => openFile(item, row.peer, mode, feedback),
      onSelected:item => report(p, 'open_media', item.row),
      goToMessage:(item, dismiss) => { if (dismiss()) return source(p, item.row); }});
  }
  function thumbnail(p,row,preview) {
    const kind = mediaKind(row);
    const label = t(kind === 'image' ? 'Foto' : kind === 'video' ? 'Vídeo' : row.media.startsWith('audio/') ? 'Audio' : 'Archivo');
    if (!kind || row.preview_safe !== true) return h('span', {class:'muted news-file'}, label);
    const open = () => {
      if (preview) closeSheet(true);
      gallery(p,row);
    };
    if (state.settings.photo_previews === false || state.settings.inline_media === false)
      return button(label,open,'news-file');
    const image = lazySrc(h('img', {class:'news-thumb', alt:'', decoding:'async', draggable:'false'}), mediaUrl(row.peer,row.id,true));
    const frame = h('button', {type:'button', class:'news-media', 'aria-label':label, onclick:open},
      image, kind === 'video' && h('span', {}, '▶', row.duration ? ' '+clockTime(row.duration) : ''));
    if (row.preview && /^[\w+/=]+$/.test(row.preview)) frame.style.backgroundImage = 'url(data:image/jpeg;base64,'+row.preview+')';
    image.onerror = () => { image.hidden = true; if (!row.preview) frame.append(label); };
    return h('div', {class:'news-media-slot'}, frame);
  }
  function picture(row) {
    // Older cached pages have no channel photo information. Avoid fetching an unknown avatar from them.
    return row.views != null || row.photo ? avatar(row.peer, row.channel, 'small') :
      h('span', {class:'avatar small', 'aria-hidden':'true', style:'background:'+avatarBackground(row.peer)}, initials(row.channel));
  }
  // A feed can contain both suggested channels and saved posts from before
  // palettes were included. Resolve from the current account without a lookup RPC.
  function channelColors() {
    if (state.appearance?.presentation?.news_peer_colors === false) return () => '';
    // Index cached channels lazily and once per batch, never once per post.
    let cached;
    return row => {
      const ink = peerInk(row, true);
      if (ink) return ink;
      if (!cached) {
        cached = new Map();
        for (const chats of [state.archived, state.chats])
          for (const chat of chats || []) if (chat.id < 0) cached.set(chat.id, chat);
      }
      const chat = cached.get(row.peer);
      return chat ? peerInk(chat, true) : '';
    };
  }
  function refreshColors() {
    if (!current(visit)) return;
    const channelInk = channelColors();
    for (const p of visit.pages.values()) {
      for (const {row,rail} of p.rows.values()) {
        const name = rail.querySelector('.news-channel strong');
        if (name) name.style.color = channelInk(row);
      }
    }
  }
  function article(p, row, ink, preview = false) {
    const date = new Date(row.date*1000), valid = row.date > 0 && Number.isFinite(date.getTime());
    const node = h('article', {class:'news-post news-story', 'data-peer':row.peer, 'data-message':row.id});
    const open = channel => {
      if (preview) closeSheet(true);
      source(p, row, channel);
    };
    const name = h('strong', {dir:'auto'}, row.channel || t('Channel'));
    name.style.color = ink;
    const header = h('header', {}, h('button', {class:'news-channel', type:'button', onclick:() => open(true)},
      picture(row), name),
      row.views > 0 && h('span', {class:'news-views muted small'}, glyph('eye'), Number(row.views).toLocaleString(state.language,{notation:'compact'})),
      valid && h('time', {class:'muted small', datetime:date.toISOString(), title:date.toLocaleString(state.language)}, shortTime(row.date)));
    if (row.unread) header.classList.add('news-unread');
    const text = h('p', {dir:'auto', class:row.text?.length > 250 ? 'long' : ''}, row.text || '');
    const more = h('button', {type:'button', class:'news-read-more', onclick:() => {
      text.classList.add('complete'); more.remove();
    }}, t('Show more'));
    const url = feature('links') && messageBrowserUrl(row.url);
    const card = url && webpageNode({webpage:{url, site:new URL(url).hostname,title:row.link_title, description:row.link_description}});
    const content = h('div', {class:'news-text'}, header,
      h('button', {type:'button',class:'news-open','aria-label':t('Abrir publicación'),onclick:() => open(false)}),
      row.text ? h('div', {class:'news-copy'}, text) : text, row.text?.length > 250 && more);
    if (row.original) {
      let original = false;
      const translation = button(t('Show original'), () => {
        original = !original;
        text.textContent = original ? row.original : row.text;
        const long = text.textContent.length > 250;
        text.classList.toggle('long', long);
        if (!long || text.classList.contains('complete')) more.remove();
        else content.insertBefore(more, translation);
        translation.textContent = original ? t('Show translation') : t('Show original');
      }, 'news-translation');
      content.append(translation);
    }
    node.append(content);
    if (row.media && !(card && row.media === 'attachment')) node.append(thumbnail(p,row,preview));
    if (card) node.append(card);
    if (!preview && PLATFORM === 'iOS' && row.can_share === true && row.text?.trim()) {
      node.append(button(t('Mostrar en Apple TV'), () => share(p,row), 'news-tv'));
    }
    return node;
  }
  function openPanel(title, className) {
    const layer = document.getElementById('sheet-layer');
    const panel = h('div', {class:'sheet '+className, onclick:event => event.stopPropagation()},h('h3',{},title));
    layer.replaceChildren(panel);
    activateSheet(layer);
    layer.onclick = closeSheet;
    return panel;
  }
  function preview(p, row) {
    if (!live(p) || window.tgNativeDialogs?.sync()) return;
    const panel = openPanel(row.channel || t('Channel'),'news-popover');
    const sample = h('div', {class:'news-sample expanded'});
    let interacted = false;
    for (const event of ['pointerdown','wheel','keydown']) sample.addEventListener(event,() => { interacted = true; },{passive:true});
    const draw = entries => {
      const available = new Map([[row.id,row]]);
      for (const item of entries) if (item.peer === row.peer && item.id !== row.id && !blocked(visit,item)) available.set(item.id,item);
      const posts = [...available.values()].sort((a,b) => a.id-b.id);
      const channelInk = channelColors();
      sample.replaceChildren(...posts.map(item => article(p,item,channelInk(item),true)));
      sample.scrollTop = sample.querySelector('[data-message="'+row.id+'"]').offsetTop;
    };
    const act = fn => () => { closeSheet(true); if (live(p)) fn(); };
    const [featured, regular] = orderedActions('news', [
      ['more', '👍 '+t('More like this'), act(() => like(p,row))],
      ['less', '👎 '+t('Less like this'), act(() => less(p,row))],
      (row.protected === false || (row.protected == null && (row.can_share || row.preview_safe))) &&
        ['share', t('Share'), act(() => {
          report(p,'forward',row);
          chooseForwardTarget({peer:row.peer,id:row.id});
        })],
    ]);
    panel.append(sample);
    if (featured.length) panel.append(h('div',{class:'news-votes menu-featured'},
      featured.map(([,label,action]) => button(label,action))));
    for (const [,label,action] of regular) panel.append(h('button',{class:'item',onclick:action},label));
    panel.append(button(t('Cancelar'),closeSheet,'news-cancel'));
    draw([...p.rows.values()].map(item => item.row));
    const request = new AbortController();
    panel.onDismiss = () => { request.abort(); p.inspectAds(); };
    api('news_preview',{account:p.account,peer:row.peer,id:row.id},request.signal).then(result => {
      if (live(p) && currentSheetPanel === panel && result?.rows?.length && !interacted) draw(result.rows);
    }).catch(() => {}); // The original, already visible post remains useful offline.
  }
  async function like(p,row) {
    if (!live(p)) return;
    try {
      if (await action(p,p.section,'more',row) && live(p)) toast('👍 '+t('More like this'));
    } catch (error) { problem(p,error); }
  }

  // Delay dislike until the undo window ends. A channel exclusion is a separate choice.
  function less(p,row) {
    if (!live(p)) return;
    if (pendingHide) finishHide('less');
    const rail = p.rows.get(keyOf(row))?.rail;
    if (!rail) return;
    const prompt = h('div', {class:'news-undo'},
      h('div', {}, h('span', {role:'status'}, t('Post hidden. Anything else?')), button(t('Undo'),() => finishHide('undo'))),
      h('button', {class:'item',onclick:() => finishHide('hide_channel')}, picture(row), t('Don\'t show posts from {channel}', {channel:row.channel})),
      h('button', {class:'item',onclick:() => finishHide('less')}, '👎 ', t('Don\'t show posts like this')));
    rail.hidden = true;
    rail.after(prompt);
    pendingHide = {page:p,row,rail,prompt,owner:visit,timer:setTimeout(() => finishHide('less'),5000)};
  }
  async function finishHide(kind) {
    if (!pendingHide) return;
    const {page, row, rail, prompt, owner, timer} = pendingHide;
    pendingHide = null;
    clearTimeout(timer);
    prompt.remove();
    if (kind === 'undo') {
      rail.hidden = false;
      if (page.section === 'added') filterAdded(page);
      return;
    }
    const channel = kind === 'hide_channel';
    const set = channel ? owner.excluded : owner.hidden;
    const id = channel ? row.peer : keyOf(row);
    set.add(id);
    owner.dismissing.add(id);
    for (const p of owner.pages.values()) {
      for (const item of p.rows.values()) if (blocked(owner,item.row)) item.rail.hidden = true;
    }
    try {
      if (!await action(page,page.section,kind,channel ? {peer:row.peer} : row)) throw new Error(t('Error'));
    } catch (error) {
      set.delete(id);
      problem(page,error);
    } finally {
      owner.dismissing.delete(id);
      // A late page or search can arrive while Telegram is answering. Reconcile both tabs,
      // including matches currently filtered out in Added, after success or failure.
      for (const p of owner.pages.values()) {
        for (const [key,item] of p.rows) {
          if (channel ? item.row.peer !== row.peer : key !== id) continue;
          if (set.has(id)) {
            item.rail.remove();
            p.rows.delete(key);
          } else item.rail.hidden = blocked(owner,item.row) || pendingHide?.rail === item.rail;
        }
        if (owner !== visit) continue;
        if (p.section === 'added') filterAdded(p);
        else if (!p.first && !p.request) pageStatus(p);
      }
    }
  }
  function gestures(p,row,node,rail) {
    let drag = null, timer, blocked = false;
    const reset = () => {
      clearTimeout(timer);
      if (p.cancelGesture === reset) p.cancelGesture = null;
      drag = null;
      node.style.transform = '';
      rail.removeAttribute('data-drag');
    };
    const show = () => {
      reset();
      if (blocked || !node.isConnected) return;
      blocked = true;
      preview(p,row);
    };
    rail.addEventListener('contextmenu', event => {
      event.preventDefault();
      if (event.pointerType === 'touch' && state.appearance?.presentation?.long_press_ms > 0) return;
      show();
    });
    rail.addEventListener('keydown', event => {
      blocked = false;
      if (event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10')) { event.preventDefault(); show(); }
    });
    rail.addEventListener('pointerdown', event => {
      reset();
      blocked = false;
      if (event.button !== 0 || !event.isPrimary ||
          (event.pointerType === 'touch' && PLATFORM !== 'Android' && event.clientX <= gestureValue('edge_width',20))) return;
      p.cancelGesture = reset;
      drag = {x:event.clientX,y:event.clientY,pointer:event.pointerId};
      timer = setTimeout(show,gestureValue('long_press_ms',480));
    });
    rail.addEventListener('pointermove', event => {
      if (!drag || drag.pointer !== event.pointerId) return;
      const dx = event.clientX-drag.x, dy = event.clientY-drag.y;
      if (Math.max(Math.abs(dx),Math.abs(dy)) < dragDistance(9) && !drag.moving) return;
      clearTimeout(timer);
      if (!drag.moving && Math.abs(dx) <= Math.abs(dy)*1.25) { reset(); return; }
      if (!drag.moving) rail.setPointerCapture(event.pointerId);
      drag.moving = blocked = true;
      drag.dx = dx;
      rail.dataset.drag = dx > 0 ? 'more' : 'less';
      node.style.transform = 'translateX('+Math.sign(dx)*Math.min(Math.abs(dx),rail.clientWidth*.68)+'px)';
    });
    rail.addEventListener('pointerup', event => {
      if (!drag || drag.pointer !== event.pointerId) return;
      const dx = drag.dx;
      reset();
      if (Math.abs(dx) >= swipeDistance(Math.min(86,rail.clientWidth*.24))) {
        if (dx > 0) like(p,row); else less(p,row);
      }
    });
    rail.addEventListener('pointercancel',reset);
    rail.addEventListener('touchstart', event => { if (event.touches.length>1) reset(); }, {passive:true});
    rail.addEventListener('click', event => {
      if (blocked) { event.preventDefault(); event.stopPropagation(); blocked = false; }
    },true);
  }
  function post(p,row,ink) {
    const node = article(p,row,ink);
    const rail = h('div',{class:'news-rail'},
      h('span',{class:'news-like','aria-hidden':'true'},'👍 ', t('More like this')),
      h('span',{class:'news-dislike','aria-hidden':'true'},'👎 ', t('Less like this')), node);
    p.rows.set(keyOf(row),{row,rail});
    gestures(p,row,node,rail);
    return rail;
  }
  function choices(entries, selected, save, all = null) {
    const values = new Set(selected);
    const chips = h('div', {class:'news-chips'});
    const submit = button(t('Guardar'), async () => {
      busy(true);
      try { await save([...values]); } finally { busy(false); }
    }, 'primary');
    const busy = value => {
      for (const child of chips.children) child.disabled = value;
      submit.disabled = value;
    };
    const options = all ? [{id:null,title:all}, ...entries] : entries;
    const sync = () => {
      options.forEach(({id},index) => chips.children[index].setAttribute('aria-pressed',String(id === null ? !values.size : values.has(id))));
      submit.hidden = values.size === selected.length && selected.every(id => values.has(id));
    };
    for (const item of options) {
      chips.append(h('button', {type:'button', dir:'auto',onclick:() => {
        if (item.id === null) values.clear();
        else if (values.has(item.id)) values.delete(item.id);
        else values.add(item.id);
        sync();
      }}, item.emoji_id ? customEmoji(item.emoji_id,item.emoji || '⭐',false) : item.emoji,
      h('span',{}, item.title)));
    }
    sync();
    return h('div',{class:'news-choices'},chips,submit);
  }

  function interests(p) {
    const block = h('section',{class:'news-interests',hidden:true});
    const owner = visit;
    api('news_settings',{account:p.account,details:true}).then(data => {
      if (!current(p) || owner !== visit || !p.feed.contains(block) || !data?.categories?.length) return;
      block.append(h('h3',{},t('What interests you?')),choices(data.categories,data.selected || [],async selected => {
        if (!live(p)) return;
        try {
          if (await write(owner,{selected}) && owner === visit) invalidate('for_you');
        } catch (error) { problem(owner,error); }
      }));
      block.hidden = false;
    }).catch(() => {}); // Failure to fetch optional interests never hides the feed.
    return block;
  }

  function openNewsSettings() {
    const owner = identity();
    if (!current(owner) || window.tgNativeDialogs?.sync()) return;
    const panel = openPanel(t('News settings'), 'news-settings');
    const title = panel.firstElementChild, body = h('div', {class:'news-options'});
    const back = button(t('Volver'), () => show('main'));
    panel.append(body,h('div',{class:'actions'},back,button(t('Cerrar'),closeSheet)));
    const active = () => current(owner) && currentSheetPanel === panel;
    const request = new AbortController();
    let data, screen, hidden, writing = false;
    settingsPanel = {owner, update(update) {
      if (!active() || !data) return;
      Object.assign(data,update);
      if (screen === 'main') show(screen);
    }};
    panel.onDismiss = () => {
      request.abort();
      hidden?.abort();
      settingsPanel = null;
    };
    async function save(changes) {
      if (!active() || writing) return;
      writing = body.inert = true;
      back.disabled = true;
      try {
        const result = await write(owner,changes);
        if (!current(owner)) return;
        if (!result) throw new Error(t('Error'));
        Object.assign(data,changes,result);
        if ('folder_ids' in changes || 'include_archived' in changes) invalidate('added');
        else invalidate('for_you');
        if (active()) show('main');
      } catch (error) { problem(owner,error); }
      finally { writing = body.inert = false; back.disabled = false; }
    }
    function hiddenChannels() {
      const field = h('input', {type:'search',class:'news-search',maxlength:512,'aria-label':t('Buscar'),placeholder:t('Buscar'),
        'data-search-scope':'news:hidden',dir:'auto'});
      const list = h('div',{}), status = h('div',{class:'news-status muted',role:'status'});
      body.append(field,list,status);
      const controller = hidden = new AbortController();
      let version = 0, timer;
      const valid = () => active() && !controller.signal.aborted;
      const empty = () => { status.textContent = list.childElementCount ? '' :
        (field.value.trim() ? t('Sin resultados.') : t('No hidden channels')); };
      function item(row) {
        const showChannel = button(t('Show channel'),async () => {
          if (!valid()) return;
          showChannel.disabled = true;
          try {
            if (!await action(owner,data.section,'show_channel',{peer:row.peer})) throw new Error(t('Error'));
            if (!current(owner)) return;
            visit?.excluded.delete(row.peer);
            invalidate('for_you');
            invalidate('added');
            if (valid()) { line.remove(); if (!status.querySelector('button')) empty(); }
          } catch (error) { showChannel.disabled = false; problem(owner,error); }
        });
        const line = h('div',{class:'setting'},avatar(row.peer,row.channel,'small'),h('span',{dir:'auto'},row.channel),showChannel);
        return line;
      }
      async function load(offset = '') {
        if (!valid()) return;
        const id = ++version;
        if (!offset) list.replaceChildren();
        status.textContent = t('Cargando...');
        try {
          const answer = await api('news_hidden',{account:owner.account,query:field.value.trim(),offset},controller.signal);
          if (!valid() || id !== version) return;
          list.append(...answer.channels.map(item));
          empty();
          if (answer.next && answer.next !== offset) status.append(button(t('Cargar más'),() => load(answer.next)));
        } catch (error) {
          if (valid() && id === version) status.replaceChildren(error.message,button(t('Reintentar'),() => load(offset)));
        }
      }
      field.oninput = () => { version++; clearTimeout(timer); timer = setTimeout(() => load(),300); };
      load();
    }
    function show(page) {
      if (!active()) return;
      screen = page;
      hidden?.abort();
      panel.scrollTop = 0;
      back.hidden = page === 'main';
      body.replaceChildren();
      const names = {main:t('News settings'),target:t('Translation language'),selected:t('Interests'),skip_languages:t('Do not translate posts in'),
        folder_ids:t('Channels from folders'),hidden:t('Hidden channels')};
      title.textContent = names[page];
      if (page === 'hidden') return hiddenChannels();
      const languages = new Map(TRANSLATE_LANGS);
      for (const code of [interfaceLanguage(),data.translate_to,...data.skip_languages]) {
        if (code && !languages.has(code)) languages.set(code,code.toUpperCase());
      }
      if (page === 'target') {
        body.append(...[...languages].map(([code,name]) => button(name,() => save({translate_to:code}))));
        return;
      }
      if (page !== 'main') {
        const entries = page === 'selected' ? data.categories : page === 'folder_ids' ? data.folders :
          [...languages].map(([id,title]) => ({id,title}));
        if (!entries.length && page === 'selected') body.append(t('Sin resultados.'));
        else body.append(choices(entries,data[page],value => save({[page]:value}),page==='folder_ids' ? t('All folders') : null));
        return;
      }
      function option(key, value) {
        return h('button',{class:'item',onclick:() => show(key)}, h('span',{},names[key]),
          value && h('span',{class:'muted'},value),h('span',{'aria-hidden':'true'},'›'));
      }
      const selectedNames = (entries,ids) => entries.filter(item => ids.includes(item.id)).map(item => item.title).join(', ');
      body.append(h('h4',{},t('Para ti')), option('selected',selectedNames(data.categories,data.selected)),
        switchSetting(t('Translate posts'),!!data.translate_to,() => {
          if (data.translate_to) return save({translate_to:''});
          const target = preferredTranslation();
          if (target) return save({translate_to:target});
          show('target');
        }));
      if (data.translate_to) {
        const target = h('select',{'aria-label':t('Idioma'), onchange:() => save({translate_to:target.value})},
          [...languages].map(([code,name]) => h('option',{value:code,selected:code===data.translate_to},name)));
        body.append(h('label',{class:'setting'},t('Idioma'),target),
          option('skip_languages',data.skip_languages.map(code => languages.get(code)).join(', ')));
      }
      body.append(h('h4',{},t('Añadidos')),
        switchSetting(t('Include archived channels'),data.include_archived,() => save({include_archived:!data.include_archived})),
        option('folder_ids', data.folder_ids.length ? selectedNames(data.folders,data.folder_ids) : t('All folders')),
        h('h4',{},t('Noticias')),option('hidden'));
    }
    async function loadSettings() {
      body.textContent = t('Cargando...');
      back.hidden = true;
      try {
        await writes;
        if (!active()) return;
        const result = await api('news_settings',{account:owner.account,details:true},request.signal);
        if (!active()) return;
        if (!result) throw new Error(t('Noticias no está disponible en esta cuenta.'));
        data = {selected:[],categories:[],folders:[],skip_languages:[],folder_ids:[],...result};
        show('main');
      } catch (error) {
        if (active()) body.replaceChildren(error.message,button(t('Reintentar'),loadSettings));
      }
    }
    loadSettings();
  }
  function adEvent(p, id, clicked) {
    return api('news_ad_event', {account: p.account, section: p.section, ad_id: id, clicked});
  }
  function sponsored(p, ad) {
    const creative = h('div', {class: 'news-creative'}, h('small', {}, t(ad.recommended ? 'Recomendado' : 'Patrocinado')),
      h('strong', {dir: 'auto'}, ad.title), h('p', {dir: 'auto'}, ad.text));
    const node = h('article', {class: 'news-post news-ad'}, creative);
    if (ad.info || ad.additional_info) node.append(h('details', {}, h('summary', {}, t('Información del patrocinador')),
      ...[ad.info, ad.additional_info].filter(Boolean).map(info => h('p', {dir: 'auto'}, info))));
    let url;
    try { url = new URL(ad.url); } catch { /* No external action for an invalid link. */ }
    if (url?.protocol === 'https:' && !url.username && !url.password) {
      node.append(button(ad.button || t('Open link'), () => {
        if (!live(p)) return;
        confirmThen(t('Abrir enlace externo') + '\n' + url.href, () => {
          if (!live(p)) return;
          adEvent(p, ad.id, true).catch(() => {});
          openUrl(url.href);
        }, '');
      }));
    }
    if (!p.viewed.has(ad.id)) {
      p.adTargets.set(creative, ad.id);
      p.observer?.observe(creative);
    }
    return node;
  }
  function addDueAd(p) {
    if (!p.ads.length || p.seen.size < p.nextAd) return;
    p.feed.append(sponsored(p, p.ads.shift()));
    p.nextAd = p.seen.size + p.adGap;
  }
  function appendRows(p,result) {
    const channelInk = channelColors();
    const rows = result.rows || [];
    const showInterests = p.section === 'for_you' && !p.query && result.interests_at >= 0 &&
      !p.feed.querySelector('.news-interests');
    const before = showInterests ? Math.min(rows.length,result.interests_at) : -1;
    for (let index = 0; index <= rows.length; index++) {
      if (index === before) p.feed.append(interests(p));
      if (index === rows.length) break;
      const row = rows[index], key = keyOf(row);
      if (!Number.isSafeInteger(row.peer) || !Number.isSafeInteger(row.id) || row.id <= 0 ||
          p.seen.has(key)) continue;
      const hidden = blocked(visit,row);
      if (hidden && !visit.dismissing.has(key) && !visit.dismissing.has(row.peer)) continue;
      p.seen.add(key);
      const rail = post(p,row,channelInk(row));
      rail.hidden = hidden;
      p.feed.append(rail);
      if (pendingHide?.page === p && keyOf(pendingHide.row) === key) {
        rail.hidden = true;
        pendingHide.rail = rail;
        rail.after(pendingHide.prompt);
      }
      addDueAd(p);
    }
    if (p.section === 'added' && p.search.value) filterAdded(p);
  }
  async function load(p) {
    if (!live(p) || p.request || !p.morePages) return;
    p.tried = true; p.interrupted = false;
    const request = p.request = new AbortController();
    setStatus(p, 'Cargando...', '');
    try {
      const args = {account:p.account, section:p.section, cursor:p.cursor, limit:20, first:p.first};
      if (p.query && p.section === 'for_you') args.query = p.query;
      if (p.first && p.refresh) args.refresh = true;
      if (p.first && !args.query && !args.refresh && !p.rows.size) {
        // Never allow a late cache read to replace the live page or search results.
        api('news_kept',{account:p.account,section:p.section},request.signal).then(result => {
          if (p.request === request && p.first && live(p) && result?.rows?.length) appendRows(p,result);
        }).catch(() => {});
      }
      const result = await api('news_page',args,request.signal);
      if (p.request !== request || !live(p)) return;
      p.retried = false;
      const restore = p.first && keptPosition(p);
      if (p.first && result?.cached) {
        clearPosts(p);
        appendRows(p,result);
        setStatus(p, 'Showing saved news', 'Reintentar');
        if (restore) restore();
        return;
      }
      if (p.first && p.feed.childElementCount) {
        clearPosts(p);
        if (pendingHide?.page === p) p.feed.append(pendingHide.prompt);
      }
      if (result?.status !== 'ok') {
        p.morePages = false;
        setStatus(p, messages[result?.status] || messages.unavailable, '');
        return;
      }
      if (p.first) {
        p.ads = (result.sponsored || []).slice();
        p.nextAd = Math.max(0, result.ad_policy?.first_after_posts ?? 0);
        p.adGap = Math.max(1, result.ad_policy?.posts_between ?? 1);
      }
      addDueAd(p);
      appendRows(p,result);
      p.first = false;
      p.morePages = !!result.more && (p.section === 'for_you' ||
        (Array.isArray(result.cursor) && JSON.stringify(result.cursor) !== JSON.stringify(p.cursor)));
      p.cursor = result.cursor || null;
      pageStatus(p);
      if (restore) restore();
      p.inspectAds();
    } catch (error) {
      if (p.request !== request || !live(p)) return;
      // One quiet retry covers a reconnect right after the app comes back.
      if (!p.retried && !request.signal.aborted) {
        p.retried = true;
        await new Promise(resolve => setTimeout(resolve, 1200));
        if (live(p) && p.request === request) {
          p.request = null;
          return load(p);
        }
        return;
      }
      setStatus(p, 'No se pudieron cargar las noticias.', 'Reintentar', error?.message);
    } finally { if (p.request === request) p.request = null; }
  }
  document.addEventListener('visibilitychange', () => {
    const p = visit?.pages.get(selected);
    if (!p) return;
    if (document.hidden) {
      pause(p);
    } else activate(p);
  });
  window.addEventListener('pagehide', close);
  return {labels, open, sync, view, openNewsSettings, settingsChanged, refreshColors};
})();
