// The same account-scoped controls as the native clients. Nothing loads until the
// user opens the relevant sheet, including when searching through Settings.
window.tgAccountOptions = (() => {
  const limits = [1, 5, 10, 50, 100, 500, 1024, 2048, 4096].map(mb => mb * 1048576);
  const sizeText = n => n >= 1073741824 ? n / 1073741824 + ' GB' : n / 1048576 + ' MB';
  const saveKinds = [['users','Private chats'], ['chats','Groups'], ['broadcasts','Channels']];
  const downloadKinds = [['contacts','Contactos'], ['private','Other private chats'], ['groups','Groups'], ['channels','Channels']];
  const notifyKinds = [['','All'], ['private','Private chats'], ['groups','Groups'], ['channels','Channels']];
  const noticeKeys = [['notifications','Notificaciones'], ['notify_preview','Preview'], ['notify_sound','Play a sound'],
    ['notify_active','Notify for the open chat']];
  const titles = {auto_download:'Automatic media download', auto_save:'Save to Photos', privacy_rules:'Privacy',
    account_notifications:'Cuentas', notify_exceptions:'Exceptions'};

  function editor(method, title) {
    const owner = state.account, revision = state.accountRevision;
    if (!owner || state.locked || state.stage !== 'ready') return;
    const layer = document.getElementById('sheet-layer');
    const heading = h('h3', {}, title);
    const fields = h('fieldset', {class:'account-fields'});
    const error = h('div', {class:'error', role:'alert', hidden:true});
    const panel = h('div', {class:'sheet form account-options', 'data-options':method, onclick:e => e.stopPropagation()},
      heading, fields, error, button(t('Cerrar'), closeSheet));
    layer.replaceChildren(panel);
    activateSheet(layer);
    layer.onclick = closeSheet;
    const reads = new AbortController();
    panel.onDismiss = () => reads.abort();
    let busy = false;
    const active = () => currentSheetPanel === panel && !reads.signal.aborted && !state.locked &&
      state.stage === 'ready' && state.account === owner && state.accountRevision === revision;

    // Never reopen a sheet the user dismissed. Finish a write already accepted
    // by the bridge, but never let its result appear in another account.
    async function run(task, done, failed) {
      if (!active() || busy) return;
      const controls = 'button,select,input';
      const previous = [...fields.querySelectorAll(controls)].indexOf(document.activeElement);
      busy = true;
      fields.disabled = true;
      fields.setAttribute('aria-busy', 'true');
      error.hidden = true;
      try {
        const value = await task();
        if (active()) done(value);
      } catch (problem) {
        if (active()) {
          failed?.();
          error.textContent = problem.message || t('Error');
          error.hidden = false;
        }
      } finally {
        busy = false;
        fields.disabled = false;
        fields.removeAttribute('aria-busy');
        if (currentSheetPanel === panel && !active()) closeSheet(true);
        else if (active() && previous >= 0 && !panel.contains(document.activeElement)) {
          (fields.querySelectorAll(controls)[previous] || panel).focus({preventScroll:true});
        }
      }
    }

    function show(title, rows, back, keep = false) {
      if (!active()) return;
      const scroll = keep ? panel.scrollTop : 0;
      heading.textContent = title;
      error.hidden = true;
      fields.replaceChildren(...rows.filter(Boolean));
      if (back) fields.append(button(t('Volver'), back));
      panel.scrollTop = scroll;
    }
    function ask(question, submit, back) {
      show(question, [button(t('Confirm'), submit, 'danger'), button(t('Cancelar'), back)]);
    }
    function item(label, action, summary = '') {
      return h('button', {class:'item', onclick:action}, h('span', {}, label),
        summary && h('span', {class:'muted small'}, summary));
    }
    function remove(label, action) {
      return h('button', {class:'btn danger', 'aria-label': t('Remove') + ' · ' + label, onclick:action}, t('Remove'));
    }
    function choice(label, entries, value, change) {
      const field = h('select', {'aria-label': label}, entries.map(([key, text]) =>
        h('option', {value:String(key), selected:String(key) === String(value)}, text)));
      if (change) field.onchange = () => change(field);
      return [labelled(label, field), field];
    }
    return {owner, revision, reads, active, panel, run, show, ask, item, remove, choice};
  }

  function open(method, ringtones = []) {
    if (!Object.prototype.hasOwnProperty.call(titles, method)) return;
    const controller = editor(method, t(titles[method]));
    if (!controller) return;
    const {owner, reads, run, show, ask, item, remove, choice} = controller;
    let data;
    function limit(label, size, change) {
      return choice(t(label), limits.map(n => [n, sizeText(n)]), limits.includes(size) ? size : 100 * 1048576, change);
    }
    // Local search only. Do not retain names typed into an exception picker in search history.
    function pick(used, person, done, back) {
      const seen = new Set(used);
      const options = [];
      for (const chat of [...state.chats, ...(Array.isArray(state.archived) ? state.archived : [])]) {
        if (!Number.isSafeInteger(chat.id) || seen.has(chat.id) || chat.kind === 'secret' ||
            (person && (chat.kind !== 'user' || chat.self))) continue;
        seen.add(chat.id);
        options.push(chat);
      }
      const search = h('input', {type:'text', role:'searchbox', autocomplete:'off', 'aria-label':t('Buscar'), placeholder:t('Buscar')});
      const list = h('div', {class:'account-people'});
      function draw() {
        const term = search.value.trim().toLocaleLowerCase();
        const matches = term ? options.filter(chat => (chat.name || '').toLocaleLowerCase().includes(term)) : options;
        list.replaceChildren();
        let start = 0;
        function more() {
          const next = matches.slice(start, start + 40);
          start += next.length;
          list.append(...next.map(chat => item(chat.name || String(chat.id), () => done(chat))));
          if (start < matches.length) {
            const load = button(t('More'), () => { load.remove(); more(); });
            list.append(load);
          }
        }
        if (!matches.length) list.append(h('p', {class:'muted'}, t('Sin resultados.')));
        else more();
      }
      search.oninput = draw;
      draw();
      show(t('Add exception'), [search, list], back);
    }

    function download() {
      const update = (params, failed) => run(() => api('set_auto_download', {account:owner, ...params}), saved => {
        data = saved;
        download();
      }, failed);
      const rows = [switchSetting(t('Automatic media download'), data.enabled, () => update({name:'enabled', value:!data.enabled}))];
      if (data.enabled) for (const [media, name] of [['photos','Photos'], ['videos','Videos'], ['files','Files']]) {
        const own = data[media];
        if (!own) continue;
        const group = h('div', {'data-media':media}, h('h4', {}, t(name)));
        for (const [key, label] of downloadKinds) {
          group.append(switchSetting(t(label), own[key], () => update({media, name:key, value:!own[key]})));
        }
        if (own.max_size) {
          group.append(limit(media === 'videos' ? 'Maximum video size' : 'Maximum file size', own.max_size,
            field => update({media, name:'max_size', value:Number(field.value)}, () => { field.value = String(own.max_size); }))[0]);
        }
        rows.push(group);
      }
      rows.push(button(t('Restablecer'), () => ask(t('Restablecer') + ' · ' + t('Automatic media download'),
        () => run(() => api('reset_auto_download', {account:owner}), saved => { data = saved; download(); }), download)));
      show(t('Automatic media download'), rows, null, true);
    }

    function saveSummary(row) {
      const label = row.photos && row.videos ? 'Photos and videos' : row.photos ? 'Photos' : row.videos ? 'Videos' : 'Never';
      return t(label) + (row.videos && row.video_max_size ? ' · ' + sizeText(row.video_max_size) : '');
    }
    function saveMedia(write, args) {
      run(() => api(write, {...args, account:owner}), saved => { data = saved; saveList(); toast(t('Saved.')); });
    }
    function editSave(label, row, kind, existing) {
      const [photos, photo] = check(t('Photos'), row.photos);
      const [videos, video] = check(t('Videos'), row.videos);
      const [sizes, size] = limit('Maximum video size', row.video_max_size);
      sizes.hidden = !video.checked;
      video.onchange = () => { sizes.hidden = !video.checked; };
      const save = button(t('Guardar'), () => {
        const changes = {photos:photo.checked, videos:video.checked, video_max_size:Number(size.value)};
        if (kind) saveMedia('set_auto_save', {kind, ...changes});
        else saveMedia('set_auto_save_exception', {peer:row.peer, ...changes});
      }, 'primary');
      const del = existing && remove(label, () => ask(t('Remove') + ' · ' + label,
        () => saveMedia('remove_auto_save_exception', {peer:row.peer}), saveList));
      show(label, [photos, videos, sizes, save, del], saveList);
    }
    function saveList() {
      const exceptions = data.exceptions || [];
      const rows = saveKinds.map(([kind, label]) => item(t(label), () => editSave(t(label), data[kind], kind), saveSummary(data[kind])));
      rows.push(h('h4', {}, t('Exceptions')), button(t('Add exception'), () => pick(exceptions.map(x => x.peer), false,
        chat => editSave(chat.name, {peer:chat.id, photos:true, videos:true}), saveList)));
      for (const row of exceptions) {
        const label = row.name || String(row.peer);
        rows.push(item(label, () => editSave(label, row, null, true), saveSummary(row)));
      }
      if (exceptions.length) rows.push(button(t('Delete all exceptions'), () => ask(t('Delete all exceptions?'),
        () => saveMedia('clear_auto_save_exceptions', {}), saveList), 'danger'));
      show(t('Save to Photos'), rows);
    }

    function privacyList() {
      const rows = data.map((rule, index) => {
        const counts = [];
        const deny = rule.deny.length + rule.deny_chats, allow = rule.allow.length + rule.allow_chats;
        if (rule.base !== 'Nobody' && deny) counts.push('−' + deny);
        if (rule.base !== 'Everyone' && allow) counts.push('+' + allow);
        return item(t(rule.key), () => editRule(index), t(rule.base) + (counts.length ? ' (' + counts.join(', ') + ')' : ''));
      });
      show(t('Privacy'), rows.length ? rows : [h('p', {}, t('Sin resultados.')), button(t('Reintentar'), load)]);
    }
    function editRule(index) {
      const rule = data[index], allow = [...rule.allow], deny = [...rule.deny];
      const bases = ['Everyone','Contacts only','Nobody'].filter(key => !rule.everyone_or_contacts || key !== 'Nobody');
      let base = rule.base;
      function list(label, people, groups) {
        const rows = [h('h4', {}, t(label) + ' · ' + (people.length + groups))];
        if (groups) rows.push(h('span', {class:'muted'}, t('Groups') + ' · ' + groups));
        for (const person of people) rows.push(h('div', {class:'setting'}, h('span', {}, person.name),
          remove(person.name, () => { people.splice(people.indexOf(person), 1); form(); })));
        rows.push(button(t('Add exception'), () => pick([...allow, ...deny].map(x => x.id), true,
          chat => { people.push({id:chat.id, name:chat.name}); form(); }, form)));
        return h('div', {}, rows);
      }
      function form() {
        const [options] = choice(t(rule.key), bases.map(key => [key, t(key)]), base, select => { base = select.value; form(); });
        const rows = [options];
        if (base !== 'Nobody') rows.push(list('Never allow', deny, rule.deny_chats));
        if (base !== 'Everyone') rows.push(list('Always allow', allow, rule.allow_chats));
        rows.push(button(t('Guardar'), () => run(() => api('set_privacy_rule', {account:owner, key:rule.key, base,
          allow:base === 'Everyone' ? [] : allow.map(p => p.id), deny:base === 'Nobody' ? [] : deny.map(p => p.id)}),
          saved => { data[index] = saved; privacyList(); toast(t('Saved.')); }), 'primary'));
        show(t(rule.key), rows, privacyList);
      }
      form();
    }

    function accounts() {
      const rows = data.map(own => h('div', {}, h('h4', {}, own.label), noticeKeys.map(([name, label]) =>
        switchSetting(t(label), own[name], () => run(() => api('set_account_notifications',
          {account:own.key, name, value:!own[name]}), saved => { data = saved; accounts(); })))));
      show(t('Notificaciones') + ' · ' + t('Cuentas'), rows, null, true);
    }
    function notices(kind = '') {
      const subset = data.filter(row => !kind || row.kind === kind);
      const [filter] = choice(t('Exceptions'), notifyKinds.map(([k,label]) => [k,t(label)]), kind, input => notices(input.value));
      function edit(chat) {
        run(() => api('notify_preferences', {peer:chat.id}, reads.signal), prefs => {
          notificationForm(chat.name, chat.id, prefs, owner, ringtones);
        });
      }
      const rows = [filter, button(t('Add exception'), () => pick(data.map(chat => chat.id), false, edit, () => notices(kind)))];
      for (const chat of subset) {
        const name = chat.name || String(chat.id);
        rows.push(h('div', {class:'setting'}, item((chat.muted ? '🔕 ' : '') + name, () => edit(chat)),
          remove(name, () => ask(t('Remove') + ' · ' + name, () => run(() => api('remove_notify_exception',
            {peer:chat.id, account:owner}), () => { data = data.filter(row => row.id !== chat.id); notices(kind); }), () => notices(kind)))));
      }
      if (subset.length) rows.push(button(t('Delete all exceptions'), () => ask(t('Delete all exceptions?') +
        (kind ? ' · ' + t(notifyKinds.find(([key]) => key === kind)[1]) : ''), () => run(() => api('clear_notify_exceptions',
        {account:owner, kind:kind || null}), () => { data = kind ? data.filter(row => row.kind !== kind) : []; notices(kind); }),
        () => notices(kind)), 'danger'));
      show(t('Exceptions'), rows);
    }

    function load() {
      show(t(titles[method]), [h('p', {role:'status'}, t('Cargando...'))]);
      const args = method === 'account_notifications' || method === 'notify_exceptions' ? {} : {account:owner};
      run(() => api(method, args, reads.signal), result => {
        data = result;
        ({auto_download:download, auto_save:saveList, privacy_rules:privacyList,
          account_notifications:accounts, notify_exceptions:notices})[method]();
      }, () => show(t(titles[method]), [button(t('Reintentar'), load)]));
    }
    load();
  }
  return {open, editor};
})();
