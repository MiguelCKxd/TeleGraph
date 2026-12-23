// Shared controls for the phone and tablet views.
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const interfaceAnimations = new Map();

function stopInterfaceAnimations() {
  for (const animation of interfaceAnimations.values()) animation.cancel();
}
reducedMotion.addEventListener('change', event => { if (event.matches) stopInterfaceAnimations(); });

// Move only the live surface. Input, focus and the Telegram view change immediately.
function animateSurface(node, kind, leaving = false, done) {
  // Keep the viewport, fixed controls and bar geometry stationary. Transforming
  // #app makes fixed descendants use it as their containing block mid-transition.
  if (node?.id === 'app' || node?.classList.contains('pane'))
    node = node.querySelector(':scope > .scroll, :scope > .center');
  const previous = interfaceAnimations.get(node);
  // A fast dismissal must start where the opening actually got to.
  const interrupted = leaving && previous && node.isConnected ? getComputedStyle(node) : null;
  const start = interrupted && {opacity:interrupted.opacity, transform:interrupted.transform};
  previous?.cancel();
  if (!node?.animate || reducedMotion.matches || state.settings?.reduce_animations || state.locked) {
    done?.();
    return;
  }
  const rtl = document.documentElement.dir === 'rtl' ? -1 : 1;
  const offset = kind === 'sheet' ? 'translateY(12px)' : kind === 'window' ? 'translateY(6px) scale(.985)' :
    'translateX(' + (kind === 'back' ? -10 : 10) * rtl + 'px)';
  const edge = {opacity: kind === 'sheet' || kind === 'window' ? .55 : .84, transform: offset};
  const rest = {opacity: 1, transform: 'none'};
  const animation = node.animate(leaving ? [start || rest, edge] : [edge, rest], {
    fill: leaving ? 'forwards' : 'none',
    duration: leaving ? 100 : 150, easing: leaving ? 'ease-in' : 'cubic-bezier(.2,.7,.2,1)',
  });
  interfaceAnimations.set(node, animation);
  animation.oncancel = animation.onfinish = () => {
    if (interfaceAnimations.get(node) !== animation) return;
    interfaceAnimations.delete(node);
    done?.();
  };
}
const swipeOptions = [
  ['menu', 'Menú del chat'], ['read', 'Marcar como leído o no leído'], ['archive', 'Archivar o desarchivar'],
  ['mute', 'Silenciar'], ['pin', 'Fijar o desfijar'], ['folders', 'Add to folder'], ['profile', 'Profile'], ['none', 'Sin acción'],
];

function performChatSwipe(chat, action) {
  switch (action) {
    case 'menu': return chatMenu(chat);
    case 'profile': return openProfile(chat);
    case 'folders': return folderSheet([chat.id]);
    case 'mute': return muteSheet(chat);
    case 'pin': return chat.pinFolder != null ? folderPin(chat, {pinned: !chat.pinned}) :
      attempt(() => api('pin_chat', {peer: chat.id, pinned: !chat.pinned}), queuedNote);
    case 'archive': return attempt(() => api('archive_chat', {peer: chat.id, archived: !chat.archived}), result => {
      queuedNote(result);
      if (state.view === 'archived') { state.archived = null; render(); }
    });
    case 'read': return chat.unread || chat.unread_mark ? attempt(() => api('mark_read_chat', {peer: chat.id}), queuedNote) :
      attempt(() => api('mark_unread', {peer: chat.id, unread: true}), queuedNote);
  }
}

// The list and the row arbitrate once at touch-down. Crossing an edge during
// the swipe must never change a page turn into an archive or a read receipt.
const folderStarts = new WeakSet();
const pagingSurfaces = new WeakSet();

// Use the controls the bar actually mounted (including feature gates, order
// and hidden tabs). Search is a separate button, never a page. A cancelled
// gesture must not start a feed, fetch contacts or open a story.
function sectionStrip(surface) {
  const bar = surface.parentElement?.querySelector(':scope > .app-navigation > .tab-strip');
  const beside = state.open && surface.parentElement?.matches('.pane.side') && WIDE() && !listCoversAll();
  const mode = listMode();
  if (!bar?.clientWidth || !surface.clientWidth || (state.view !== mode && !(beside && state.view === 'chat')) ||
      state.appearance?.presentation?.navigation !== 'tabs' || (state.open && !beside) || state.welcome ||
      state.openingChat || state.pendingPane || state.editing || state.open?.sending ||
      state.selection?.size || state.stage !== 'ready' || surface.closest('.pane.main, .collapsed') ||
      (mode === 'contacts' && (state.search || state.contactSelection)) ||
      surface.querySelector('.row[aria-pressed], .news-search:not(:placeholder-shown)')) return null;
  const items = [...bar.children].filter(b => b.dataset.uiIcon && !b.disabled && b.clientWidth > 0);
  const active = items.findIndex(b => b.getAttribute('aria-current') === 'page' && b.dataset.uiIcon === mode);
  return active >= 0 && items.length > 1 ? {bar, items, active} : null;
}

function childOwnsSwipe(node, surface) {
  if (node.closest('input, textarea, select, [contenteditable=true], a, video, audio, canvas, [role=slider], ' +
      '.btn, .grip, .tabs, .news-rail, .photo-album, .stage, .swatches, .gallery-strip, .chat-story-strip, .story-avatar')) return true;
  for (; node && node !== surface; node = node.parentElement) {
    if (node.scrollWidth > node.clientWidth + 1 && /auto|scroll/.test(getComputedStyle(node).overflowX)) return true;
  }
  return false;
}

// News reuses its scroll node across renders. Never stack listeners on it.
function installFolderPaging(list, tabs, scroll) {
  if (!list || pagingSurfaces.has(list)) return;
  pagingSurfaces.add(list);
  let drag = null, blockUntil = 0;
  function clean() {
    const active = drag;
    drag = null;
    if (!active) return;
    clearTimeout(active.timer);
    if (active.frame) cancelAnimationFrame(active.frame);
    active.page?.remove();
    active.highlight?.classList.remove('peeking');
    list.style.removeProperty('transition');
    list.style.removeProperty('transform');
  }
  const enabled = () => list.isConnected && !list.inert && !state.locked && !window.tgNativeAccessibility?.voiceOver &&
    !document.hidden && !document.documentElement.hasAttribute('data-keyboard') &&
    !document.activeElement?.matches('input, textarea, select, [contenteditable=true]') &&
    (!tabs || (!tabs.reordering && listMode() === 'chats' && !state.chatSelection && !state.search && !globalFilters().kind)) &&
    document.getElementById('sheet-layer').hidden && document.getElementById('call-layer').hidden &&
    document.getElementById('group-call-layer').hidden && !document.querySelector('dialog[open]');
  function valid(confirm = false) {
    return drag && enabled() && drag.revision === state.accountRevision && drag.id === state.folder &&
      drag.width === list.clientWidth && drag.view === state.view && drag.rtl === state.rtl &&
      drag.mode === state.appearance?.presentation?.chat_swipe_mode &&
      (!confirm || !tabs || drag.ids.join() === orderedTabs().map(f => f.id).join()) &&
      (!drag.section || (drag.section.isConnected && drag.strip.bar.isConnected));
  }
  list.addEventListener('touchstart', event => {
    clean();
    const mode = state.appearance?.presentation?.chat_swipe_mode || 'actions';
    const across = mode === 'folders' || mode === 'mixed';
    if ((!tabs && !across) || mode === 'actions' || event.touches.length !== 1 || !enabled() ||
        window.getSelection()?.isCollapsed === false || window.tgNativeDialogs?.sync() || childOwnsSwipe(event.target, list)) return;
    const strip = across ? sectionStrip(scroll) : null;
    if (!strip && (!tabs || (!state.folders.length && mode !== 'folders'))) return;
    const {clientX:x,clientY:y} = event.touches[0], width = list.clientWidth;
    const point = x - list.getBoundingClientRect().left;
    const edge = Math.min(80, Math.max(22, width/6));
    if (tabs && mode === 'mixed' && (point < edge || point > width - edge)) return;
    if (tabs) folderStarts.add(event);
    const reserved = gestureValue('edge_width', 28);
    const back = PLATFORM !== 'Android' && state.view !== 'chats' &&
      (state.rtl ? innerWidth - x : x) <= gestureValue('edge_width', Math.min(140, innerWidth * .36));
    if (!width || back || (!strip && !state.folders.length) || x <= reserved || x >= innerWidth - reserved) return;
    drag = {x, y, width, pointer:event.touches[0].identifier, id:state.folder, ids:tabs ? orderedTabs().map(f => f.id) : [], revision:state.accountRevision,
      view:state.view, rtl:state.rtl, mode, strip,
      android:mode === 'telegram_android', time:event.timeStamp, last:x, speed:0};
  }, {capture:true, passive:true});
  function preview(target, step) {
    drag.page?.remove();
    drag.highlight?.classList.remove('peeking');
    drag.target = target;
    drag.page = null;
    drag.section = null;
    if (target === undefined) {
      if (drag.strip) drag.section = drag.strip.items[drag.strip.active + step];
      drag.highlight = drag.section;
      drag.highlight?.classList.add('peeking');
      return;
    }
    drag.highlight = tabs.buttons.get(target);
    drag.highlight?.classList.add('peeking');
    const page = h('div', {class:'folder-peek', inert:true, 'aria-hidden':'true'});
    const folder = state.folders.find(f => f.id === target);
    const source = sourceForFolder(state.chats, folder, state.unreadOnly);
    const formats = {tags:tagsForChatList('chats'),stories:chatStories.snapshot('chats')};
    for (const chat of source.slice(0, Math.ceil(scroll.clientHeight/40)+2))
      page.append(chatRow(chat, 'chats', false, formats));
    if (!source.length) page.append(h('div', {class:'empty'}, t('No hay chats.')));
    const top = Math.max(list.offsetTop - scroll.scrollTop, tabs.offsetHeight);
    page.style.top = scroll.scrollTop + top + 'px';
    page.style.height = Math.max(0, scroll.clientHeight - top) + 'px';
    scroll.append(page);
    drag.page = page;
  }
  function position(x) {
    list.style.transform = 'translate3d(' + x + 'px,0,0)';
    if (drag.page) drag.page.style.transform = 'translate3d(' + (x - drag.sign * drag.width) + 'px,0,0)';
  }
  list.addEventListener('touchmove', event => {
    if (!drag) return;
    if (event.touches.length !== 1 || !valid()) return clean();
    const {clientX:x,clientY:y} = event.touches[0];
    const dx = x - drag.x, ax = Math.abs(dx), ay = Math.abs(y - drag.y);
    if (!drag.claimed) {
      const threshold = dragDistance(drag.android || !tabs ? 12 : 5);
      if (ay >= threshold && ay > ax) return clean();
      if (ax < threshold || (ax < ay * 2 && ax < 10)) return;
      drag.claimed = true;
    }
    const sign = dx < 0 ? -1 : 1;
    const step = -sign * (state.rtl ? -1 : 1);
    if (drag.sign !== sign) preview(drag.ids[drag.ids.indexOf(drag.id) + step], step);
    if (!tabs && event.cancelable) event.preventDefault();
    drag.sign = sign;
    drag.dx = dx;
    drag.speed = 1000 * (x - drag.last) / Math.max(1, event.timeStamp - drag.time);
    drag.time = event.timeStamp; drag.last = x;
    const moving = drag;
    if (!drag.frame) drag.frame = requestAnimationFrame(() => {
      if (drag !== moving) return;
      drag.frame = 0;
      if (!valid()) return clean();
      const distance = Math.min(Math.abs(drag.dx), drag.width);
      position(drag.sign * (drag.page ? distance : distance * (drag.section ? 0.22 : 0.10)));
    });
  }, {passive:!!tabs});
  list.addEventListener('touchcancel', clean);
  list.addEventListener('touchend', event => {
    if (!drag?.claimed || event.touches.length || !valid()) return clean();
    const released = event.changedTouches?.[0];
    if (released) {
      const dx = released.clientX - drag.x;
      // The last motion can reverse between the final move and release.
      if (released.identifier !== drag.pointer || Math.sign(dx) !== drag.sign ||
          Math.abs(dx) < dragDistance(5) || Math.abs(dx) < Math.abs(released.clientY - drag.y)) return clean();
      if (Math.abs(dx) < Math.abs(drag.dx) - 4) drag.speed = 0;
      drag.dx = dx;
    }
    blockUntil = performance.now() + 400;
    if (drag.frame) cancelAnimationFrame(drag.frame);
    const {target, width, sign, dx, android, section} = drag;
    const speed = event.timeStamp - drag.time > 90 ? 0 : drag.speed;
    const fast = Math.abs(speed) > swipeDistance(android ? 3500 : 450);
    const turn = (!!drag.page || !!section) && (fast ? Math.sign(speed) === sign && (android || Math.abs(dx) >= swipeDistance(24)) :
      Math.abs(dx) >= swipeDistance(width / (android || section ? 3 : 2)));
    const settling = drag;
    const finish = () => {
      if (drag !== settling) return;
      const commit = turn && valid(true) && !window.tgNativeDialogs?.sync();
      const current = commit && section && sectionStrip(scroll);
      const step = -sign * (state.rtl ? -1 : 1);
      clean();
      if (section) {
        if (current && current.items[current.active + step] === section) section.click();
      } else if (commit) selectChatFolder(target);
    };
    if (section && turn || state.settings.reduce_animations || reducedMotion.matches) return finish();
    const transition = 'transform 210ms cubic-bezier(.2,.82,.22,1)';
    list.style.transition = transition;
    if (drag.page) drag.page.style.transition = transition;
    position(turn ? sign * width : 0);
    drag.timer = setTimeout(finish, 215);
  });
  list.addEventListener('click', event => {
    if (performance.now() < blockUntil && event.detail) { event.stopImmediatePropagation(); event.preventDefault(); }
  }, true);
}

// A row yields to vertical scrolling, selection, and the system's edge gesture.
function swipeChatRow(row, currentChat) {
  row.classList.add('swipe-chat');
  let start = null, shift = 0, blockClickUntil = 0;
  const reset = () => {
    start = null; shift = 0;
    row.style.removeProperty('transform');
    row.classList.remove('swiping');
    row.removeAttribute('data-swipe');
  };
  row.addEventListener('touchstart', event => {
    reset();
    if (folderStarts.has(event)) return;
    const point = event.touches[0];
    if (event.touches.length === 1 && point.clientX > gestureValue('edge_width', 28) && point.clientX < innerWidth - gestureValue('edge_width', 28))
      start = {x:point.clientX, y:point.clientY, id:point.identifier, revision:state.accountRevision,
        view:state.view, folder:state.folder, right:state.appearance.swipe_right, left:state.appearance.swipe_left};
  }, {passive: true});
  row.addEventListener('touchmove', event => {
    if (!start || event.touches.length !== 1) { reset(); return; }
    const point = event.touches[0], dx = point.clientX - start.x, dy = point.clientY - start.y;
    if (Math.abs(dy) > 12 && Math.abs(dx) < Math.abs(dy) * 1.4) { reset(); return; }
    if (Math.abs(dx) < dragDistance(12) || Math.abs(dx) < Math.abs(dy) * 1.5) {
      if (shift) {
        shift = 0;
        row.style.removeProperty('transform');
        row.classList.remove('swiping');
        row.removeAttribute('data-swipe');
      }
      return;
    }
    const action = dx > 0 ? state.appearance.swipe_right : state.appearance.swipe_left;
    shift = dx;
    if (action === 'none') { reset(); return; }
    row.classList.add('swiping');
    row.dataset.swipe = t(swipeOptions.find(([key]) => key === action)?.[1] || 'Menú del chat');
    row.style.transform = 'translateX(' + Math.max(-68, Math.min(68, dx * .55)) + 'px)';
  }, {passive: true});
  row.addEventListener('touchcancel', reset);
  row.addEventListener('touchend', event => {
    const point = event.changedTouches?.[0];
    if (!start || !point || event.touches.length || start.id !== point.identifier || !row.isConnected ||
        start.revision !== state.accountRevision || start.view !== state.view || start.folder !== state.folder ||
        start.right !== state.appearance.swipe_right || start.left !== state.appearance.swipe_left ||
        state.locked || state.chatSelection || document.hidden || !document.getElementById('sheet-layer').hidden ||
        Math.abs(point.clientY - start.y) * 1.4 >= Math.abs(point.clientX - start.x)) return reset();
    const distance = point.clientX - start.x;
    if (!shift || Math.sign(distance) !== Math.sign(shift)) { reset(); return; }
    reset();
    if (Math.abs(distance) < swipeDistance(56)) return;
    blockClickUntil = performance.now() + 500;
    performChatSwipe(currentChat(), distance > 0 ? state.appearance.swipe_right : state.appearance.swipe_left);
  });
  row.addEventListener('click', event => {
    if (performance.now() < blockClickUntil) { event.stopImmediatePropagation(); event.preventDefault(); }
  }, true);
  return row;
}

function installEdgeBack() {
  if (PLATFORM === 'Android') return;
  let gesture = null, blockClickUntil = 0;
  const context = () => [state.accountRevision, state.view, state.open?.peer, state.open?.topic?.id,
    state.open?.thread?.root, state.locked].join('|');
  const available = () => !state.locked && !window.tgNativeAccessibility?.voiceOver && !unavailableWindow() &&
    (state.stage === 'qr' || (state.stage === 'ready' &&
      (!document.getElementById('sheet-layer').hidden || state.view !== 'chats'))) &&
    !(WINDOW_CHAT !== null && state.view === 'chat' && !state.open?.thread);
  const excluded = 'dialog, input, textarea, select, video, audio, canvas, [contenteditable=true], ' +
    '[role=slider], .tabs, .photo-album, .stage, .swatches, .gallery-strip, .swipe-chat, .divider, .grip';
  document.addEventListener('touchstart', event => {
    gesture = null;
    if (event.touches.length !== 1) return;
    const point = event.touches[0], target = event.target;
    // A comfortable leading area, including message text, rather than a 28 px
    // edge. Vertical scrolling, selection, horizontal widgets and row actions
    // retain their own gestures. Right to left, back starts at the right edge and goes left, as in iOS
    // (a message swiped the other way still means Reply).
    const side = state.rtl ? -1 : 1, fromEdge = state.rtl ? innerWidth - point.clientX : point.clientX;
    if (event.touches.length !== 1 || !available() || fromEdge > gestureValue('edge_width', Math.min(140, innerWidth * .36)) ||
        target.closest(excluded) || state.selection?.size || !window.getSelection()?.isCollapsed) return;
    gesture = {id: point.identifier, x: point.clientX, y: point.clientY, side,
      at: performance.now(), context: context(), claimed: false};
  }, {passive: true});
  document.addEventListener('touchmove', event => {
    if (!gesture) return;
    const point = [...event.touches].find(touch => touch.identifier === gesture.id);
    if (!point || event.touches.length !== 1 || gesture.context !== context() || !available()) {
      gesture = null; return;
    }
    const dx = (point.clientX - gesture.x) * gesture.side, dy = Math.abs(point.clientY - gesture.y);
    if (!gesture.claimed && (dx < -8 || (dy > 10 && dy > Math.abs(dx) * .75))) {
      gesture = null; return;
    }
    if (dx > dragDistance(12) && dx > dy * 1.4) gesture.claimed = true;
    if (gesture.claimed && event.cancelable) event.preventDefault();
  }, {passive: false});
  document.addEventListener('touchcancel', () => { gesture = null; });
  document.addEventListener('touchend', event => {
    const origin = gesture;
    gesture = null;
    if (!origin || event.touches.length || !available() || origin.context !== context()) return;
    const point = [...event.changedTouches].find(touch => touch.identifier === origin.id);
    if (!point) return;
    const dx = (point.clientX - origin.x) * origin.side, dy = Math.abs(point.clientY - origin.y);
    const velocity = dx / Math.max(1, performance.now() - origin.at);
    if (!origin.claimed || dx < swipeDistance(36) || dx <= dy * 1.4 || (dx < swipeDistance(64) && velocity < .35)) return;
    blockClickUntil = performance.now() + 450;
    event.preventDefault();
    window.tgBack();
  }, {passive: false});
  // Safari may synthesize a click after a completed drag. Never activate the
  // control that happens to appear underneath after navigating back.
  document.addEventListener('click', event => {
    if (performance.now() < blockClickUntil) { event.preventDefault(); event.stopImmediatePropagation(); }
  }, true);
}

function numericSlider(label, value, min, max, save, sliderMax = max) {
  const number = h('input', {type: 'number', inputmode: 'numeric', min, max, step: 1, value, 'aria-label': label});
  const slider = h('input', {type: 'range', min, max: sliderMax, step: 1, value: Math.min(value, sliderMax), 'aria-label': label});
  slider.oninput = () => { number.value = slider.value; };
  slider.onchange = () => save(Number(slider.value));
  number.onchange = () => {
    if (!number.value || !number.reportValidity()) { number.value = value; return; }
    slider.value = Math.min(number.valueAsNumber, sliderMax);
    save(number.valueAsNumber);
  };
  number.onkeydown = e => { if (e.key === 'Enter') number.blur(); };
  return h('span', {class: 'numeric-slider'}, slider, number);
}

const searchText = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase().trim();

function installSearchHistory(input) {
  let panel = null, generation = 0;
  const scope = () => input.dataset.searchScope || (input.id || (state.view + '/' + (input.placeholder || 'search'))).slice(0, 98);
  const close = () => { generation++; panel?.remove(); panel = null; };
  const remember = () => {
    if (input.value.trim() && state.account && !state.locked)
      api('recent_searches', {account: state.account, scope: scope(), query: input.value}).catch(() => {});
  };
  const show = async () => {
    close();
    if (input.value || !state.account || state.locked) return;
    const account = state.account, section = scope(), request = generation;
    const current = () => request === generation && input.isConnected && document.activeElement === input &&
      !input.value && !state.locked && account === state.account;
    const queries = await api('recent_searches', {scope: section, account}).catch(() => []);
    if (!current()) return;
    panel = h('div', {class: 'search-history', role: 'group', 'aria-label': t('Recent')});
    panel.addEventListener('pointerdown', event => { event.preventDefault(); });
    input.insertAdjacentElement('afterend', panel);
    if (queries.length) panel.append(h('strong', {}, t('Búsquedas recientes')), ...queries.map(query => button(query, () => {
      close(); input.value = query; input.dispatchEvent(new Event('input', {bubbles: true}));
      input.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); remember();
    })), button(t('Borrar búsquedas recientes'), () => {
      api('recent_searches', {scope: section, account, clear: true}).catch(() => {});
      close();
    }));
    if (section === 'chats') {
      const peers = await api('frequent_peers', {account}).catch(() => []);
      if (current() && peers.length) panel.append(h('strong', {}, t('Chats frecuentes')), ...peers.map(peer =>
        button(peer.name, () => { close(); openChat(peer.id, true, peer); })));
    }
  };
  input.addEventListener('focus', show);
  input.addEventListener('blur', () => { setTimeout(() => { if (!panel?.contains(document.activeElement)) close(); }, 0); });
  input.addEventListener('change', remember);
  input.addEventListener('keydown', event => { if (event.key === 'Enter') { remember(); close(); } else if (event.key === 'Escape') close(); });
  input.addEventListener('input', () => { if (input.value) close(); else if (document.activeElement === input) show(); });
}

function bulkButtons(select, clear) {
  return h('span', {class: 'bulk-buttons'}, button(t('Select all'), select), button(t('Desmarcar todos'), clear));
}

function bulkCheckRows(rows) {
  const available = rows.filter(row => !row.input.disabled);
  if (available.length < 2) return null;
  const choose = checked => available.forEach(row => {
    if (row.input.checked !== checked) {
      row.input.checked = checked;
      row.input.dispatchEvent(new Event('change', {bubbles: true}));
    }
  });
  return bulkButtons(() => choose(true), () => choose(false));
}

// Telegram groups by author, direction and local day for strictly less than
// ten minutes. A sticker participates in the run without painting a bubble.
function bubbleTailsEnabled() {
  return state.settings?.bubbles !== false && state.appearance?.presentation?.bubble_tails === true;
}
function joinedBubbles(a, b, saved = false) {
  if (!a || !b || a.service || b.service || a.round || b.round || a.kind === 'round' || b.kind === 'round' ||
      (Array.isArray(a.keyboard) ? a.keyboard.length : a.keyboard) ||
      (saved && (a.forwarded !== b.forwarded || a.forward_from !== b.forward_from)) ||
      !!a.out !== !!b.out || !!a.ephemeral !== !!b.ephemeral || (a.paid_stars && b.paid_stars) ||
      a.kind === 'expired' || b.kind === 'expired' || a.story_mention || b.story_mention) return false;
  if (a.sender_id != null && b.sender_id != null) {
    if (a.sender_id !== b.sender_id) return false;
  } else if (!a.out && (!a.sender || a.sender !== b.sender)) return false;
  if (!a.date || !b.date || Math.abs(b.date - a.date) >= 600) return false;
  return new Date(a.date * 1000).toDateString() === new Date(b.date * 1000).toDateString();
}

function shapeBubble(node, message, previous, next, saved = false) {
  const active = bubbleTailsEnabled() && !message.service && !message.round && !message.story_mention &&
    message.kind !== 'expired' && message.kind !== 'round' && message.kind !== 'sticker' && !node.classList.contains('bare-art');
  if (!active && !node.hasAttribute('data-bubble-run')) return;
  const before = active && joinedBubbles(previous, message, saved);
  const after = active && joinedBubbles(message, next, saved);
  if (active) {
    const run = before ? (after ? 'middle' : 'last') : (after ? 'first' : 'single');
    if (node.dataset.bubbleRun !== run) node.dataset.bubbleRun = run;
  } else delete node.dataset.bubbleRun;
  const show = !!(active && !after && !(Array.isArray(message.keyboard) ? message.keyboard.length : message.keyboard));
  if (show === node.classList.contains('has-tail')) return;
  node.classList.toggle('has-tail', show);
  if (show) node.insertBefore(h('span', {class:'tail-edge','aria-hidden':'true'}),node.querySelector(':scope > .meta:last-child'));
  else node.querySelector(':scope > .tail-edge')?.remove();
}

function joinedGroupMessages(left, right) {
  if (bubbleTailsEnabled()) return joinedBubbles(left, right);
  if (!left || !right || left.service || right.service || left.sender_id == null ||
      left.sender_id !== right.sender_id || left.out !== right.out) return false;
  if (!left.date || !right.date) return true;
  return Math.abs(right.date - left.date) <= 900 &&
    new Date(left.date * 1000).toDateString() === new Date(right.date * 1000).toDateString();
}

function groupSender(node, message, previous, next, group, saved = false) {
  shapeBubble(node, message, previous, next, saved);
  if (!group || message.service || message.out) return;
  const name = node.querySelector('.head .who');
  if (name) name.hidden = joinedGroupMessages(previous, message);
  node.classList.add('group-entry');
  const last = !joinedGroupMessages(message, next);
  const existing = node.querySelector('.sender-avatar');
  if (existing && !last) existing.remove();
  if (last && !existing) node.prepend(avatar(message.sender_id, message.sender, 'sender-avatar', null, message.color));
}

function messageClock(message) {
  if (!message.date) return message.time || '';
  const date = new Date(message.date * 1000);
  const parts = [date.getHours(), date.getMinutes()];
  if (state.settings?.show_seconds) parts.push(date.getSeconds());
  return parts.map(part => String(part).padStart(2, '0')).join(':');
}

function messageFooter(message) {
  const ticks = message.out ? message.read ? '✓✓' : '✓' : '';
  return h('div', {class: 'meta message-footer'},
    message.edited ? h('span', {}, t('editado')) : null,
    h('time', {class: 'bubble-clock'}, messageClock(message)), ticks ? h('span', {class: 'ticks'}, ticks) : null);
}

function showMessageDates(message, peer, kind, self) {
  if (state.selection?.size > 1) return;
  const panel = document.querySelector('#sheet-layer:not([hidden]) .sheet');
  if (!panel) return;
  const meta = h('div', {class: 'message-dates', 'aria-live': 'polite'});
  const formatted = seconds => new Date(seconds * 1000).toLocaleString(state.language || undefined,
    {dateStyle: 'medium', timeStyle: state.settings.show_seconds ? 'medium' : 'short'});
  if (message.edited_at) meta.append(h('div', {}, t('Editado el') + ' ' + formatted(message.edited_at)));
  panel.insertBefore(meta, panel.querySelector(':scope > .menu-featured, :scope > .item'));
  if (!message.out || message.service || self || !message.date || !['user','group'].includes(kind) ||
      Date.now() / 1000 - message.date > 7 * 86400 || (kind === 'user' && !message.read)) return;
  const revision = state.accountRevision;
  api('message_read_details', {account: state.account, peer, id: message.id, group: kind === 'group'}).then(details => {
    if (revision !== state.accountRevision || !meta.isConnected || state.locked) return;
    if (details.read) meta.prepend(h('div', {}, '✓✓ ' + t('Read time') + ' · ' + details.read));
    if (details.readers?.length) {
      const first = details.readers[0];
      meta.prepend(h('div', {}, '✓✓ ' + t('Read time') + ' · ' + formatted(first.date) + ' (' + details.readers.length + ')'));
    }
  }).catch(() => {});
}
