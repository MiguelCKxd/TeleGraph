// Native SwiftUI navigation controls. With the feature off, no DOM observers,
// polling, native view updates or glass resources are kept running.
(() => {
  const bridge = window.webkit?.messageHandlers?.tgNativeGlass;
  if (!bridge) return;
  const session = [...crypto.getRandomValues(new Uint8Array(16))].map(value => value.toString(16).padStart(2, '0')).join('');
  const nodes = new Map(), metadata = new WeakMap(), watchedBars = new Set();
  const surfaces = '.bar, .winbar, #composer-line, .app-navigation';
  let serial = 0, revision = 0, frame = 0, observing = false, lastPayload = '';
  // Only the three fixed picker tabs may be mirrored while a modal is open.
  // Never leave native controls from the chat above a preview or confirmation.
  const picker = () => {
    const layer = document.getElementById('sheet-layer');
    const panel = !layer.hidden && layer.firstElementChild;
    if (!panel || !panel.matches('.sticker-panel') || panel.querySelector(':scope > .sticker-preview')) return null;
    return panel.querySelector(':scope > .picker-bar > .picker-tabs');
  };
  const allowed = node => document.getElementById('sheet-layer').hidden ? !node.closest('#sheet-layer') : node.parentElement === picker();
  const active = () => state.settings?.advanced_features?.native_liquid_glass === true &&
    state.stage === 'ready' && !state.locked && !unavailableWindow() && !document.hidden &&
    !document.querySelector('dialog[open]') && (document.getElementById('sheet-layer').hidden || picker()) &&
    document.getElementById('call-layer').hidden && document.getElementById('group-call-layer').hidden;
  function placeholder(node) {
    const saved = metadata.get(node);
    if (saved.mirrored) return;
    saved.aria = node.getAttribute('aria-hidden');
    saved.tab = node.getAttribute('tabindex');
    saved.mirrored = true;
    node.inert = true;
    node.classList.add('native-glass-control');
    node.setAttribute('aria-hidden', 'true');
    node.setAttribute('tabindex', '-1');
  }
  const restore = node => {
    const saved = metadata.get(node);
    if (!saved?.mirrored) return;
    node.classList.remove('native-glass-control');
    node.inert = false;
    for (const [name, value] of [['aria-hidden', saved.aria], ['tabindex', saved.tab]]) {
      if (value === null) node.removeAttribute(name); else node.setAttribute(name, value);
    }
    saved.mirrored = false;
    saved.accepted = 0;
  };
  const schedule = () => { if (!frame) frame = requestAnimationFrame(() => { frame = 0; refresh(); }); };
  let watchedPicker;
  const pickerChanges = new MutationObserver(schedule);
  const pending = new WeakSet();
  const mutations = new MutationObserver(changes => {
    const toolbar = node => node.nodeType === 1 && (node.matches(surfaces + ', dialog') || node.querySelector(surfaces + ', dialog'));
    if (changes.some(change => change.target.closest?.(surfaces) || change.target.parentElement?.closest(surfaces) ||
        ['sheet-layer', 'call-layer', 'group-call-layer'].includes(change.target.id) ||
        [...change.addedNodes, ...change.removedNodes].some(toolbar))) schedule();
  }), sizes = new ResizeObserver(schedule);
  function observe(enabled) {
    if (enabled === observing) return;
    observing = enabled;
    if (enabled) {
      mutations.observe(document.getElementById('app'), {subtree: true, childList: true, characterData: true,
        attributes: true, attributeFilter: ['disabled', 'aria-label', 'aria-current', 'title', 'hidden']});
      for (const id of ['sheet-layer', 'call-layer', 'group-call-layer'])
        mutations.observe(document.getElementById(id), {attributes: true, childList: id === 'sheet-layer', attributeFilter: ['hidden']});
      mutations.observe(document.body, {childList: true});
      document.addEventListener('close', schedule, true);
      document.addEventListener('toggle', schedule, true);
      window.addEventListener('resize', schedule);
      window.visualViewport?.addEventListener('resize', schedule);
      window.visualViewport?.addEventListener('scroll', schedule);
    } else {
      pickerChanges.disconnect(); watchedPicker = null;
      mutations.disconnect(); sizes.disconnect(); watchedBars.clear();
      document.removeEventListener('close', schedule, true);
      document.removeEventListener('toggle', schedule, true);
      window.removeEventListener('resize', schedule);
      window.visualViewport?.removeEventListener('resize', schedule);
      window.visualViewport?.removeEventListener('scroll', schedule);
    }
  }
  function refresh() {
    if (typeof state === 'undefined') return;
    const enabled = state.settings?.advanced_features?.native_liquid_glass === true;
    observe(enabled);
    const panel = enabled && document.getElementById('sheet-layer').firstElementChild;
    if (enabled && watchedPicker !== panel) {
      pickerChanges.disconnect(); watchedPicker = panel;
      if (panel?.matches('.sticker-panel')) pickerChanges.observe(panel, {childList: true, attributes: true, attributeFilter: ['class']});
    }
    const tabs = enabled && picker();
    const moving = tabs && panel.getAnimations?.().filter(animation => animation.playState === 'running');
    // Read the final position after the sheet has slid in or expanded. No polling.
    if (moving?.length) for (const animation of moving) if (!pending.has(animation)) {
      pending.add(animation); animation.finished.then(schedule, schedule);
    }
    if (!active() || moving?.length) {
      // Keep placeholders inert until UIKit has removed its overlay.
      if (lastPayload !== 'disabled') bridge.postMessage({session, enabled: false, revision: ++revision, controls: []});
      lastPayload = 'disabled'; return;
    }
    const controls = [], live = new Set();
    // render() can replace a bar while its previous native buttons still sit
    // above the WebView. Keep the replacement slots hidden during the handoff.
    const replacing = Array.from(nodes.values()).some(node => metadata.get(node)?.mirrored);
    const visual = window.visualViewport;
    // WKWebView can scroll the document for a focused input while reporting
    // that same movement in offsetTop. Rects already exclude document scroll.
    // Page coordinates minus document scroll give the actual client origin in
    // both WebKit and Chromium, avoiding a second keyboard displacement.
    const viewport = {width: visual?.width || innerWidth, height: visual?.height || innerHeight,
      offsetLeft: Number.isFinite(visual?.pageLeft) ? visual.pageLeft - scrollX : visual?.offsetLeft || 0,
      offsetTop: Number.isFinite(visual?.pageTop) ? visual.pageTop - scrollY : visual?.offsetTop || 0};
    const bars = new Set(tabs ? [tabs] : document.getElementById('app').querySelectorAll(surfaces));
    for (const bar of watchedBars) if (!bars.has(bar)) { sizes.unobserve(bar); watchedBars.delete(bar); }
    // Fixed bars only. Keep hold-to-send and microphone gestures in their
    // original web control; a mirrored click must not discard touch semantics.
    for (const bar of bars) {
      if (!watchedBars.has(bar)) { sizes.observe(bar); watchedBars.add(bar); }
      for (const node of bar.querySelectorAll(':scope > button:not(.title):not(.peer-control):not(.send-button):not(.voice-button), :scope > .tab-strip > button')) {
        const rect = node.getBoundingClientRect(), style = getComputedStyle(node);
        if ((node.inert && !metadata.get(node)?.mirrored) || node.hidden || rect.width < 28 || rect.height < 28 || rect.top < viewport.offsetTop ||
            rect.bottom > viewport.offsetTop + viewport.height || rect.left < viewport.offsetLeft ||
            rect.right > viewport.offsetLeft + viewport.width || style.visibility === 'hidden' || controls.length >= 32) continue;
        let data = metadata.get(node);
        if (!data) { data = {id: ++serial}; metadata.set(node, data); }
        live.add(data.id); nodes.set(data.id, node);
        const label = (node.getAttribute('aria-label') || node.title || node.textContent).trim().slice(0, 160);
        const text = node.textContent.trim().slice(0, 40);
        const symbols = {'<': 'chevron.left', '›': 'chevron.right', '⋯': 'ellipsis', '≡': 'line.3.horizontal',
          '+': 'plus', 'x': 'xmark', '⧉': 'square.on.square', '🔒': 'lock',
          stories:'circle.dashed', news: 'newspaper', contacts: 'person.crop.circle', chats: 'bubble.left.and.bubble.right', settings: 'slider.horizontal.3', calls: 'phone'};
        const symbol = node.dataset.nativeSymbol || (bar.id === 'composer-line' && text === '+' ? 'paperclip'
          : node.matches('.sticker-button') ? 'face.smiling'
          : node.matches('.format-button') ? 'textformat' : symbols[node.dataset.uiIcon || text] || '');
        controls.push({id: data.id, label, text, symbol,
          selected: tabs ? node.getAttribute('aria-pressed') === 'true' : node.getAttribute('aria-current') === 'page',
          showsText: (tabs || bar.matches('.app-navigation')) && !!text,
          x: rect.x, y: rect.y, width: rect.width, height: rect.height, disabled: node.disabled,
          font: parseFloat(style.fontSize), family: style.fontFamily.split(',')[0].replace(/[\"']/g, '').trim(), color: style.color});
      }
    }
    for (const [id, node] of nodes) {
      // A clipped but still attached button must not reappear beneath the old
      // native surface while the next layout is in flight.
      if (!live.has(id) && (!node.isConnected || !metadata.get(node)?.mirrored)) {
        restore(node); nodes.delete(id);
      }
    }
    if (tabs && controls.length !== tabs.childElementCount) controls.length = 0;
    const payload = {enabled: true, controls, viewport, dark: document.documentElement.dataset.theme !== 'light',
      reduceMotion: !!state.settings?.reduce_animations || matchMedia('(prefers-reduced-motion: reduce)').matches};
    const encoded = JSON.stringify(payload);
    if (encoded === lastPayload) return;
    if (replacing) for (const id of live) placeholder(nodes.get(id));
    lastPayload = encoded;
    bridge.postMessage({...payload, session, revision: ++revision});
  }
  window.tgNativeGlass = {
    refresh,
    acknowledge(current, ids, owner) {
      if (current !== revision || owner !== session) return false;
      const valid = active() && ids.every(id => nodes.get(id)?.isConnected && allowed(nodes.get(id)));
      const accepted = new Set(valid ? ids : []);
      for (const [id, node] of nodes) {
        if (!accepted.has(id) || !node.isConnected) { restore(node); nodes.delete(id); continue; }
        placeholder(node);
        metadata.get(node).accepted = current;
      }
      // 3.5.1: while the native glass owns the bars, their web surface is not
      // drawn either, so no second design shows beneath the glass.
      const tabs = picker();
      document.querySelector('.native-picker-mirror')?.classList.remove('native-picker-mirror');
      if (tabs && accepted.size === tabs.childElementCount) tabs.classList.add('native-picker-mirror');
      document.documentElement.classList.toggle('native-glass-on', !tabs && accepted.size > 0);
      return valid;
    },
    activate(id, current, owner) {
      const node = nodes.get(id);
      if (owner === session && current === revision && active() && node?.isConnected && allowed(node) && metadata.get(node)?.accepted === current && !node.disabled) node.click();
    },
    environment(voiceOver) {
      window.tgNativeAccessibility = {voiceOver};
      lastPayload = ''; refresh();
    },
  };
  document.addEventListener('visibilitychange', refresh);
})();
