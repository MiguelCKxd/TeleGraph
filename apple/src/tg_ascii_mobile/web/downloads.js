// Explicit downloads survive navigation; only this account's rows are rendered.
// The controller is created by app.js after its plumbing has been initialized.
function createDownloadController() {
  let owner = null, accountRevision = -1, revision = -1, panel = null, timer = null;
  let list = null, notice = null, polling = false, indicator = null, focusId = null;
  const items = new Map(), rows = new Map(), pendingActions = new Map(), starting = new Map();
  const errors = {
    permission: 'Este archivo está protegido o la cuenta ya no está disponible.',
    timeout: 'La descarga se interrumpió por falta de respuesta. Puedes reintentarla.',
    network: 'La descarga se interrumpió. Comprueba la conexión y vuelve a intentarlo.',
    storage_full: 'No hay espacio suficiente para guardar el archivo.',
    rate_limited: 'Telegram ha limitado temporalmente las descargas. Espera antes de volver a intentarlo.',
    unavailable: 'El archivo ya no está disponible.',
    unexpected: 'No se pudo completar la descarga. Puedes reintentarla.',
    open_failed: 'No se pudo abrir el archivo. Puedes guardarlo o compartirlo.',
  };
  const labels = {queued: 'En cola', downloading: 'Descargando…', pausing: 'Pausando…', paused: 'Pausada', ready: 'Descarga completada',
    failed: 'Descarga fallida', cancelling: 'Cancelando…', cancelled: 'Descarga cancelada', opening: 'Abriendo…'};
  const isGalleryMedia = name => /\.(jpe?g|png|webp|gif|heic|mp4|mov|m4v|webm|mkv)$/i.test(String(name || ''));
  const live = () => panel && currentSheetPanel === panel && panel.isConnected && !state.locked &&
    state.account === owner && state.accountRevision === accountRevision;
  const context = () => !state.locked && state.stage === 'ready' && !unavailableWindow() &&
    state.account === owner && state.accountRevision === accountRevision;
  function announce(message) {
    if (notice) {notice.textContent = message; notice.hidden = !message;}
  }
  function reset() {
    clearTimeout(timer); timer = null; polling = false;
    starting.clear(); pendingActions.clear(); items.clear(); rows.clear(); revision = -1;
    owner = state.account; accountRevision = state.accountRevision;
    if (panel && currentSheetPanel === panel) closeSheet(true);
    panel = list = notice = null;
    indicator?.remove();
    indicator = null;
  }
  function ensureContext() {
    if (!context()) reset();
  }
  function mountIndicator() {
    let latest = null;
    if (context()) {
      for (const item of items.values()) {
        if (['queued', 'downloading', 'cancelling'].includes(item.state) &&
            (!latest || item.started_revision > latest.started_revision)) latest = item;
      }
    }
    if (!latest) {
      indicator?.remove();
      indicator = null;
      return;
    }
    if (!indicator) {
      indicator = h('button', {class: 'download-indicator', type: 'button', 'aria-haspopup': 'dialog',
        'aria-live': 'off', onclick: show}, h('span', {class: 'download-indicator-name', dir: 'auto'}),
        h('span', {class: 'download-bytes'}));
    }
    const name = latest.name || t('File');
    const progress = Number.isFinite(latest.percent) ? latest.percent + '%' : formatProgress(latest);
    if (indicator.firstElementChild.textContent !== name) indicator.firstElementChild.textContent = name;
    if (indicator.lastElementChild.textContent !== progress) indicator.lastElementChild.textContent = progress;
    const label = [t('Descargas'), name, progress].join(' · ');
    if (indicator.getAttribute('aria-label') !== label) indicator.setAttribute('aria-label', label);
    if (!indicator.isConnected) {
      const pane = root.querySelector(':scope > .pane.main') || root;
      const bar = pane.querySelector(':scope > .bar, :scope > .winbar');
      if (bar) bar.after(indicator); else pane.prepend(indicator);
    }
  }
  function accept(item) {
    if (!item || item.account !== owner || typeof item.id !== 'string') return;
    const previous = items.get(item.id);
    if (previous && Number(item.revision || 0) < Number(previous.revision || 0)) return;
    revision = Math.max(revision, Number(item.revision || 0));
    items.set(item.id, item);
  }
  function update(payload) {
    ensureContext();
    if (!context() || !payload || payload.account !== owner || !Array.isArray(payload.items)) return;
    const incoming = Number(payload.revision || 0);
    if (incoming < revision) return;
    revision = incoming;
    const present = new Set(payload.items.map(item => item.id));
    for (const id of items.keys()) if (!present.has(id)) {items.delete(id); pendingActions.delete(id);}
    for (const item of payload.items) accept(item);
    draw();
  }
  function formatProgress(item) {
    const bytes = Number.isFinite(item.bytes) && item.bytes >= 0 ? item.bytes : 0;
    return Number.isFinite(item.total) && item.total > 0
      ? humanSize(bytes) + ' / ' + humanSize(item.total) +
        (Number.isFinite(item.percent) ? ' · ' + item.percent + '%' : '')
      : humanSize(bytes);
  }
  function row(item) {
    const name = h('strong', {class: 'download-name'});
    const status = h('span', {class: 'muted small'});
    const amount = h('span', {class: 'small download-bytes'});
    const progress = h('progress', {max: 100, 'aria-label': t('Progreso de descarga')});
    const error = h('p', {class: 'error small', hidden: true});
    const pause = button(t('Pausar'), () => control(item.id, 'pause'));
    const resume = button(t('Reanudar'), () => control(item.id, 'resume'));
    const cancel = button(t('Cancelar'), () => control(item.id, 'cancel'));
    const retry = button(t('Reintentar desde el principio'), () => control(item.id, 'retry'));
    const open = button(t('Open'), () => openResult(item.id, 'file'));
    const save = button(t('Save'), () => {
      if (['iOS', 'Android'].includes(PLATFORM) && isGalleryMedia(item.name)) {
        sheet(t('Save'), [
          [t('Guardar en archivos'), () => openResult(item.id, 'save')],
          [t('Guardar en galería'), () => openResult(item.id, 'save_gallery')],
        ]);
      } else {
        openResult(item.id, 'save');
      }
    });
    const share = button(t('Share'), () => openResult(item.id, 'share'));
    const remove = button(t('Quitar'), () => control(item.id, 'dismiss'));
    const del = button(t('Eliminar archivo'), () => confirmDelete(item.id), 'danger');
    const node = h('article', {class: 'download-row', 'data-download': item.id, tabindex: -1}, name, status,
      progress, amount, error, h('div', {class: 'actions'}, pause, resume, cancel, retry, open, save, share, remove, del));
    return {node, name, status, amount, progress, error, pause, resume, cancel, retry, open, save, share, remove, del};
  }
  function draw() {
    mountIndicator();
    if (!live()) return;
    for (const [id, entry] of rows) if (!items.has(id)) {entry.node.remove(); rows.delete(id);}
    for (const item of items.values()) {
      let entry = rows.get(item.id);
      if (!entry) {entry = row(item); rows.set(item.id, entry); list.prepend(entry.node);}
      entry.name.textContent = item.name || t('File');
      entry.status.textContent = t(item.state === 'opening' && (item.action === 'save' || item.action === 'save_gallery') ? 'Guardando…'
        : item.state === 'opening' && item.action === 'share' ? 'Preparando para compartir…'
        : labels[item.state] || 'En cola');
      entry.amount.textContent = formatProgress(item);
      entry.progress.hidden = !['queued', 'downloading', 'pausing', 'paused'].includes(item.state);
      if (Number.isFinite(item.percent)) entry.progress.value = Math.min(99, Math.max(0, item.percent));
      else entry.progress.removeAttribute('value');
      entry.progress.setAttribute('aria-valuetext', entry.amount.textContent);
      entry.pause.hidden = !['queued', 'downloading'].includes(item.state);
      entry.resume.hidden = item.state !== 'paused';
      entry.cancel.hidden = !['queued', 'downloading', 'paused'].includes(item.state);
      entry.retry.hidden = !['failed', 'cancelled'].includes(item.state);
      entry.open.hidden = entry.save.hidden = entry.share.hidden = item.state !== 'ready';
      entry.remove.hidden = ['queued', 'downloading', 'cancelling', 'pausing', 'opening'].includes(item.state);
      entry.del.hidden = !['ready', 'paused'].includes(item.state);
      entry.error.hidden = !item.error;
      entry.error.textContent = item.error ? t(errors[item.error] || errors.unexpected) : '';
      if (item.state === 'ready' && pendingActions.has(item.id)) {
        const pending = pendingActions.get(item.id); pendingActions.delete(item.id);
        if (pending.attempt === item.attempt) openResult(item.id, pending.action);
      }
    }
    list.hidden = !items.size;
    if (!items.size) announce(t('No hay descargas.'));
    else if (notice.textContent === t('No hay descargas.')) announce('');
    reveal();
  }
  // 3.5.1: «Go to download» in the history opens this panel on that download.
  function reveal() {
    const entry = focusId && rows.get(focusId);
    if (!entry || !live()) return;
    focusId = null;
    for (const other of rows.values()) other.node.classList.remove('download-focus');
    entry.node.classList.add('download-focus');
    entry.node.scrollIntoView({block: 'center'});
    entry.node.focus({preventScroll: true});
  }
  function focus(id) {
    focusId = id;
    show();
  }
  async function poll() {
    clearTimeout(timer); timer = null;
    if (!live() || polling) return;
    const account = owner, generation = accountRevision, target = panel;
    polling = true;
    try {
      const result = await api('download_status', {account});
      if (target === panel && live() && account === owner && generation === accountRevision) update(result);
    } catch (_) {
      if (target === panel && live()) announce(t('No se pudo consultar la descarga. Vuelve a intentarlo.'));
    } finally {
      if (target === panel && live() && account === owner && generation === accountRevision) {
        polling = false;
        timer = setTimeout(poll, 1000);
      }
    }
  }
  function show() {
    ensureContext();
    if (!context()) return;
    if (live()) {draw(); return;}
    const layer = document.getElementById('sheet-layer');
    list = h('div', {class: 'download-list'});
    notice = h('p', {class: 'muted small', role: 'status', hidden: true});
    rows.clear(); polling = false;
    panel = h('div', {class: 'sheet form downloads-sheet', onclick: event => event.stopPropagation()},
      h('h3', {}, t('Descargas')), notice, list,
      h('p', {class: 'muted small'}, t('Puedes cerrar este panel. Las descargas continuarán mientras la app esté activa.')),
      h('div', {class: 'actions'}, button(t('Actualizar'), poll), button(t('Close'), closeSheet)));
    panel.onDismiss = () => {
      clearTimeout(timer); timer = null;
      starting.clear(); pendingActions.clear(); rows.clear();
      panel = list = notice = null;
    };
    layer.replaceChildren(panel); activateSheet(layer); layer.onclick = closeSheet;
    draw(); poll();
  }
  async function start(message, peer, action = 'file') {
    ensureContext(); show();
    if (!live()) return false;
    const account = owner, generation = accountRevision, target = panel;
    const key = peer + ':' + message.id, request = Symbol();
    starting.set(key, request);
    try {
      const item = await api('download_start', {peer, id: message.id, account, name: message.filename});
      if (!context() || generation !== accountRevision || item.account !== owner) return false;
      accept(item);
      const current = items.get(item.id);
      if (starting.get(key) === request && target === panel && live() &&
          current.attempt === item.attempt && ['queued', 'downloading', 'ready'].includes(current.state))
        pendingActions.set(item.id, {action, attempt:item.attempt});
      draw();
      return true;
    } catch (_) {
      if (target === panel && live() && generation === accountRevision)
        announce(t('No se pudo iniciar la descarga. Comprueba la conexión y vuelve a intentarlo.'));
      return false;
    } finally {
      if (starting.get(key) === request) starting.delete(key);
    }
  }
  // A finished download is the user's file: ask before deleting it. The
  // fallback confirmation sheet replaces this panel, so reopen it afterwards.
  function confirmDelete(id) {
    const item = items.get(id);
    if (!item || !live()) return;
    if (item.state !== 'ready') return control(id, 'delete');  // Only a partial file.
    const account = owner, generation = accountRevision, attempt = item.attempt;
    confirmThen(t('¿Eliminar el archivo descargado? No se puede deshacer.'), async () => {
      const current = () => context() && account === owner && generation === accountRevision;
      if (!current()) return;
      const previous = currentSheetPanel;
      try {
        await api('download_delete', {id, account, attempt});
        if (!current()) return;
        items.delete(id);
        if (currentSheetPanel !== previous) { draw(); return; }
      } catch (_) {
        if (!current() || currentSheetPanel !== previous) return;
        show();
        announce(t('No se pudo completar esta acción. Vuelve a intentarlo.'));
        return;
      }
      show();
    });
  }
  async function control(id, action) {
    if (!live() || !items.has(id)) return;
    const account = owner, generation = accountRevision;
    const item = items.get(id), attempt = item.attempt;
    starting.delete(item.peer + ':' + item.message_id);
    pendingActions.delete(id);
    try {
      const result = await api('download_' + action, {id, account, attempt});
      if (!context() || generation !== accountRevision) return;
      if (action === 'delete' || action === 'dismiss') {
        items.delete(id);
        draw();
        return;
      }
      accept(result); draw();
    } catch (_) {
      if (live() && generation === accountRevision) announce(t('No se pudo completar esta acción. Vuelve a intentarlo.'));
    }
  }
  async function openResult(id, action) {
    if (!live()) return;
    const account = owner, generation = accountRevision;
    keepUnlocked(120);
    try {
      const attempt = items.get(id)?.attempt;
      if (!items.has(id)) return;
      const result = await api('download_open', {id, action, account, attempt});
      if (items.get(id)?.attempt !== attempt) return;
      if (!context() || generation !== accountRevision || !live()) return;
      if (result.cancelled) return;  // The user closed the system file picker.
      if (!result.opened) announce(t(errors.open_failed));
      else if (action === 'save_gallery') announce(t('Guardado en la galería.'));
      else if (action === 'save') announce(t('Archivo guardado.'));
      poll();
    } catch (_) {
      if (live() && generation === accountRevision) announce(t('No se pudo completar esta acción. Vuelve a intentarlo.'));
    }
  }
  return {start, show, focus, update, reset, mountIndicator};
}
