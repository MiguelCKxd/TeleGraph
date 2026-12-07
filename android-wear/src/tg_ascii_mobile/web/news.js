'use strict';

window.tgNews = (() => {
  const sections = {added: 'Añadidos', for_you: 'Para ti'};
  const messages = {
    premium_required: 'Noticias requiere Telegram Premium.',
    unavailable: 'Noticias no está disponible en esta cuenta.',
    unsupported: 'Esta versión no admite Noticias de Telegram.',
  };
  const labels = ['Noticias', ...Object.values(sections), ...Object.values(messages), 'Abrir publicación',
    'Cargar más', 'No hay publicaciones.', 'Patrocinado', 'Recomendado', 'Información del patrocinador',
    'Mostrar en Apple TV', '¿Mostrar esta publicación en Apple TV?', 'Publicación compartida con Apple TV.',
    'No se pudieron cargar las noticias.', 'Abrir enlace externo', 'Actualizar'];
  let visit = null, selected = 'added';
  const eligible = () => state.view === 'news' && state.stage === 'ready' && !state.locked && WINDOW_CHAT === null;
  const live = p => eligible() && !document.hidden && state.account === p.account &&
    state.accountRevision === p.revision && visit?.pages.get(selected) === p;

  function pause(p) {
    if (p.request) { p.interrupted = true; p.request.abort(); p.request = null; }
    p.openRequest?.abort(); p.openRequest = null;
    p.observer?.disconnect();
    p.scroll.removeEventListener('scroll', p.inspectAds);
  }
  function close() {
    if (visit) for (const p of visit.pages.values()) pause(p);
    visit = null; selected = 'added';
  }
  function sync() {
    if (visit && (!eligible() || visit.account !== state.account || visit.revision !== state.accountRevision)) close();
  }
  function open() {
    if (WINDOW_CHAT !== null || state.locked || state.stage !== 'ready' || state.view === 'news') return;
    go('news');
  }
  function choose(section) {
    if (selected === section || !eligible()) return;
    pause(visit.pages.get(selected));
    selected = section;
    render();
    visit?.pages.get(section)?.tabs.querySelector('[aria-pressed="true"]')?.focus({preventScroll: true});
  }
  function setStatus(p, text, action, detail) {
    p.status.textContent = text ? t(text) + (detail ? '\n' + detail : '') : '';
    p.more.hidden = !action;
    p.more.textContent = action ? t(action) : '';
  }
  function create(section) {
    const p = {account: state.account, revision: state.accountRevision, section, seen: new Set(), ads: [],
      adTargets: new Map(), viewed: new Set(), cursor: null, first: true, morePages: true};
    p.tabs = h('div', {class: 'news-tabs', role: 'group', 'aria-label': t('Noticias')},
      Object.entries(sections).map(([key, title]) => h('button', {class: 'btn', type: 'button',
        'aria-pressed': String(key === section), onclick: () => choose(key)}, t(title))));
    p.feed = h('div', {class: 'news-feed'});
    p.status = h('div', {class: 'news-status muted', role: 'status'});
    p.more = button(t('Cargar más'), () => load(p));
    p.scroll = h('div', {class: 'scroll news-scroll', tabindex: '0',
      'aria-label': t(sections[section])}, p.feed, p.status, p.more);
    p.refresh = button(t('Actualizar'), () => refresh(p));
    p.refresh.classList.add('news-refresh');
    p.refresh.setAttribute('aria-label', t('Actualizar'));
    p.nodes = [h('div', {class: 'bar'}, backButton(), h('div', {class: 'title'}, t('Noticias')), p.refresh, statusNode()), p.tabs, p.scroll];
    p.inspectAds = () => {
      if (!p.adTargets.size || !live(p) || !document.getElementById('sheet-layer').hidden || window.tgNativeDialogs?.sync()) return;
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
    for (const node of p.adTargets.keys()) p.observer?.observe(node);
    p.scroll.addEventListener('scroll', p.inspectAds, {passive: true});
    if (p.first && !p.tried) load(p);
    else if (!p.request && p.interrupted) {
      p.interrupted = false;
      setStatus(p, '', 'Reintentar');
    }
    p.inspectAds();
  }
  // Start the section again from the newest posts, as a pull-to-refresh would.
  function refresh(p) {
    if (!live(p)) return;
    pause(p);
    const fresh = create(p.section);
    visit.pages.set(p.section, fresh);
    render();
    fresh.scroll.scrollTop = 0;
  }
  function view() {
    sync();
    if (!visit) visit = {account: state.account, revision: state.accountRevision, pages: new Map()};
    if (!visit.pages.has(selected)) visit.pages.set(selected, create(selected));
    const p = visit.pages.get(selected);
    queueMicrotask(() => activate(p));
    return p.nodes;
  }
  async function source(p, row) {
    if (!live(p)) return;
    if (p.openRequest) return;
    const request = p.openRequest = new AbortController();
    let chat;
    try {
      chat = await openChat(row.peer, true, {id: row.peer, name: row.channel, kind: 'channel'}, true,
        {active: () => live(p), signal: request.signal});
    } finally { if (p.openRequest === request) p.openRequest = null; }
    if (chat && chat === state.open && state.account === p.account && state.accountRevision === p.revision && !state.locked)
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
  function post(p, row) {
    const date = new Date(row.date * 1000), validDate = Number.isFinite(date.getTime()) && row.date > 0;
    const node = h('article', {class: 'news-post', 'data-peer': row.peer, 'data-message': row.id},
      h('header', {}, h('strong', {dir: 'auto'}, row.channel || t('Channel')), validDate &&
        h('time', {class: 'muted small', datetime: date.toISOString()}, date.toLocaleString(document.documentElement.lang || undefined))),
      row.text && h('p', {dir: 'auto'}, row.text));
    if (row.media) {
      const photo = row.media === 'photo' || row.media.startsWith('image/'), video = row.media.startsWith('video/');
      const label = t(photo ? 'Foto' : video ? 'Vídeo' : row.media.startsWith('audio/') ? 'Audio' : 'Archivo');
      if (row.preview_safe === true && (photo || video) && state.settings.photo_previews !== false && state.settings.inline_media !== false) {
        node.append(h('img', {class: 'news-thumb', alt: label, loading: 'lazy', decoding: 'async', src: mediaUrl(row.peer, row.id, true)}));
      } else node.append(h('span', {class: 'muted'}, label));
    }
    node.append(h('div', {class: 'news-actions'}, button(t('Abrir publicación'), () => source(p, row)),
      PLATFORM === 'iOS' && row.can_share === true && row.text?.trim() &&
        button(t('Mostrar en Apple TV'), () => share(p, row))));
    return node;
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
  async function load(p) {
    if (!live(p) || p.request || !p.morePages) return;
    p.tried = true; p.interrupted = false;
    const request = p.request = new AbortController();
    setStatus(p, 'Cargando...', '');
    try {
      const result = await api('news_page', {account: p.account, section: p.section, cursor: p.cursor,
        limit: 20, first: p.first}, request.signal);
      if (p.request !== request || !live(p)) return;
      p.retried = false;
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
      for (const row of result.rows || []) {
        const key = row.peer + '/' + row.id;
        if (!Number.isSafeInteger(row.peer) || !Number.isSafeInteger(row.id) || row.id <= 0 || p.seen.has(key)) continue;
        p.seen.add(key);
        p.feed.append(post(p, row));
        addDueAd(p);
      }
      p.first = false;
      p.morePages = !!result.more && (p.section === 'for_you' ||
        (Array.isArray(result.cursor) && JSON.stringify(result.cursor) !== JSON.stringify(p.cursor)));
      p.cursor = result.cursor || null;
      setStatus(p, p.feed.childElementCount ? '' : 'No hay publicaciones.', p.morePages ? 'Cargar más' : '');
      p.inspectAds();
    } catch (error) {
      if (p.request !== request || !live(p)) return;
      // One quiet retry covers a reconnect right after the app comes back.
      if (!p.retried && !request.signal.aborted) {
        p.retried = true; p.request = null;
        await new Promise(resolve => setTimeout(resolve, 1200));
        if (live(p) && !p.request) return load(p);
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
  return {labels, open, sync, view};
})();
