'use strict';
// A sheet listens to the existing event stream only while it is visible.
function createChatExporter() {
  let active = null, serial = 0;
  const valid = view => view && view.account === state.account && view.accountRevision === state.accountRevision && !state.locked;
  function panel(title, children) {
    const layer = document.getElementById('sheet-layer');
    const body = h('div', {class:'sheet form', onclick:e => e.stopPropagation()}, h('h3', {}, title), ...children);
    layer.replaceChildren(body); activateSheet(layer); layer.onclick = closeSheet;
    return body;
  }
  function update(job) {
    const view = active;
    if (!valid(view) || !view.status || !view.body?.isConnected || view.peer !== job.peer || view.account !== job.account ||
        (view.job && (view.job.id !== job.id || view.job.revision > job.revision))) return;
    const changed = view.job?.state !== job.state;
    view.job = job;
    const error = t(job.error_label || 'No disponible');
    const retry = job.retry_after ? ' · ' + job.retry_after + ' s' : '';
    view.status.textContent = job.state === 'error' ? error + ' (' + job.error + ')' + retry : job.state === 'cancelled' ? t('Cancelado') :
      [t('Mensajes') + ' ' + job.messages, t('Archivos') + ' ' + job.files, humanSize(job.bytes), t('Omitidos') + ' ' + job.skipped].join(' · ');
    if (job.scope === 'own') view.status.textContent += ' · ' + t('En los chats públicos solo se exportan tus mensajes.');
    if (!changed) return;
    const args = {account:view.account, peer:view.peer, id:job.id};
    const run = async (method, extra = {}) => {
      if (!valid(view)) return;
      try {
        const result = await api('export_' + method, {...args, ...extra});
        if (!valid(view) || !view.body.isConnected) return;
        if (method === 'discard') { closeSheet(); active = null; }
        if (method === 'cancel') update(result);
        if (method === 'open' && !result.opened) toast(result.cancelled ? t('Cancelado') : t('No se pudo abrir el archivo. Puedes guardarlo o compartirlo.'));
      } catch (_) { if (valid(view)) toast(t('No disponible')); }
    };
    const buttons = [];
    if (job.state === 'working') buttons.push(button(t('Cancelar'), () => run('cancel')));
    else {
      if (job.state === 'ready') {
        if (PLATFORM === 'Android') buttons.push(button(t('Guardar como…'), () => run('open', {action:'choose'})));
        buttons.push(button(t('Compartir'), () => run('open', {action:'share'})));
      }
      buttons.push(button(t('Descartar'), () => run('discard')));
    }
    buttons.push(button(t('Cerrar'), closeSheet)); view.controls.replaceChildren(...buttons);
  }
  function progress(view, job) {
    if (!valid(view)) return;
    view.status = h('div', {role:'status'}); view.controls = h('div', {class:'actions'}); view.job = null;
    view.body = panel(t('Exportar chat'), [h('p', {}, view.name), view.status, view.controls]);
    active = view; update(job);
  }
  async function open(peer, source = '') {
    const request = ++serial;
    const view = {peer, account:state.account, accountRevision:state.accountRevision};
    if (!valid(view)) return;
    try {
      const info = await api('export_info', {peer, account:view.account});
      if (!valid(view) || request !== serial || info.account !== view.account || info.peer !== peer) return;
      view.name = info.name; active = view;
      if (info.job) { progress(view, info.job); return; }
      const format = h('select', {}, h('option', {value:'html'}, 'HTML'), h('option', {value:'json'}, 'JSON'), h('option', {value:'both'}, 'HTML + JSON'));
      const [mediaLabel, media] = check(t('Incluir archivos multimedia'));
      const max = h('input', {type:'number', value:'20', min:'1', max:'4096', step:'1', inputmode:'numeric', disabled:true});
      media.addEventListener('change', () => {max.disabled = !media.checked;});
      const start = button(t('Exportar chat'), async () => {
        if (!valid(view) || start.disabled) return;
        const limit = media.checked ? Number(max.value) : 20;
        if (!Number.isInteger(limit) || limit < 1 || limit > 4096) { max.reportValidity(); return; }
        start.disabled = true;
        try {
          const job = await api('export_start', {peer, account:view.account, format:format.value, include_media:media.checked, max_file_bytes:limit * 1048576});
          if (valid(view) && view.body.isConnected) {
            progress(view, job);
            update(await api('export_status', {peer, account:view.account, id:job.id}));
          }
        } catch (_) { if (valid(view)) toast(t('No disponible')); }
        finally { start.disabled = false; }
      }, 'primary');
      view.body = panel(t('Exportar chat'), [h('p', {}, [source, view.name].filter(Boolean).join(' · ')),
        h('p', {class:'muted small'}, t('En los chats públicos solo se exportan tus mensajes.')),
        labelled(t('Formato'), format), mediaLabel, labelled(t('Tamaño máximo por archivo (MiB)'), max),
        h('div', {class:'actions'}, start, button(t('Cancelar'), closeSheet))]);
    } catch (_) { if (valid(view)) toast(t('No disponible')); }
  }
  function companion(request) {
    if (WINDOW_CHAT !== null || !request || request.account !== state.account || state.locked ||
        !Number.isSafeInteger(request.peer) || !request.request_id) return;
    const source = request.source === 'apple_tv' ? 'Apple TV' : request.source === 'apple_watch' ? 'Apple Watch' : '';
    if (source) open(request.peer, source);
  }
  return {open, update, companion};
}
