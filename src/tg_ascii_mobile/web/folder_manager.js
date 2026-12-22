'use strict';

// Folder lists, membership, tags and links are separate Telegram operations. A draft never writes by itself.
function folderManager(requested = null, action = 'edit') {
  const account = state.account, revision = state.accountRevision;
  if (!account || state.locked || window.tgNativeDialogs?.sync()) return;
  const layer = document.getElementById('sheet-layer');
  const panel = h('div', {class:'sheet form folder-manager', onclick:e => e.stopPropagation()});
  const title = h('h3', {}, t('Folders'));
  const note = h('div', {class:'muted small', role:'status'});
  const contents = h('div', {class:'folder-contents'});
  const controls = h('div', {class:'actions'});
  const owner = () => !state.locked && account === state.account && revision === state.accountRevision;
  const live = () => owner() && currentSheetPanel === panel && panel.isConnected;
  let busy = false, back = null, folders = [], suggested = [], tags = false, allChats = 0;
  let pages = null;
  const label = text => h('div', {class:'muted small'}, text);
  const row = (...nodes) => h('div', {class:'setting'}, ...nodes);
  const field = (name, el) => labelled(name, el);
  const command = (name, work, extra = '') => button(name, () => {
    if (live() && !busy) work();
  }, extra);
  function show() {
    if (!owner()) return;
    panel.replaceChildren(title, note, contents, controls);
    layer.replaceChildren(panel);
    activateSheet(layer);
    layer.onclick = () => {
      if (!live() || busy || !back) closeSheet(); else back();
    };
  }
  function page(heading, nodes, previous = null, primary = null) {
    if (!live()) return;
    back = previous;
    title.textContent = heading;
    note.textContent = '';
    contents.replaceChildren(...nodes.filter(Boolean));
    contents.scrollTop = 0;
    controls.replaceChildren(button(previous ? t('Back') : t('Cerrar'), () => layer.click()));
    if (primary) controls.append(primary);
    panel.focus({preventScroll:true});
  }
  async function run(work, done, failed) {
    if (!live() || busy) return;
    busy = true;
    note.textContent = t('Cargando...');
    panel.setAttribute('aria-busy', 'true');
    try {
      const result = await work();
      if (!live()) return;
      note.textContent = '';
      done(result);
    } catch (error) {
      if (!live()) return;
      failed?.();
      note.textContent = error.message || t('Error');
    } finally {
      busy = false;
      panel.removeAttribute('aria-busy');
    }
  }
  const call = (name, options = {}) => api(name, {...options, account});
  function adopt(rows) {
    if (!owner() || !Array.isArray(rows)) return;
    state.folders = folders = rows;
    state.foldersAt = Date.now();
    state.foldersLoaded = true;
    if (state.folder !== null && !rows.some(f => f.id === state.folder)) state.folder = null;
    drawFolderTabs();
    queueChatList();
  }
  function load() {
    requested=null;
    page(t('Folders'), [command(t('Retry'), load)]);
    run(() => call('folder_overview'), data => {
      adopt(data.folders);
      suggested = data.suggested || [];
      tags = !!data.tags;
      allChats = data.all_chats || 0;
      overview();
    });
  }
  function changeOrder(from, to) {
    const order = folders.map(f => f.id);
    order.splice(to, 0, order.splice(from, 1)[0]);
    const scroll = contents.scrollTop;
    run(() => call('reorder_folders', {order}), next => {
      adopt(next);
      overview();
      contents.scrollTop = scroll;
    });
  }
  function overview() {
    // When opened on an individual folder we have not fetched the overview yet.
    if (requested) {
      requested=null;
      queueMicrotask(()=>{ if (live()) load(); });
      return;
    }
    const list = folders.map((folder, index) => {
      const edit = command(folderTitle(folder), () => open(folder.id), 'folder-open');
      if (folderInks[folder.color]) edit.style.color = folderInks[folder.color];
      const up = command('↑', () => changeOrder(index, index - 1));
      const down = command('↓', () => changeOrder(index, index + 1));
      up.setAttribute('aria-label', t('Move up') + ' · ' + folder.title);
      down.setAttribute('aria-label', t('Move down') + ' · ' + folder.title);
      up.disabled = index === 0;
      down.disabled = index === folders.length - 1;
      return row(edit, up, down);
    });
    list.splice(allChats, 0, label(t('Todos los chats')));
    const [remoteRow, remote] = check(t('Show folder tags (Premium)'), tags);
    remote.onchange = () => {
      if (busy) { remote.checked = tags; return; }
      run(() => call('set_folder_tags', {enabled:remote.checked}), result => {
        remote.checked = tags = !!result;
      }, () => { remote.checked = tags; });
    };
    const [localRow, local] = check(t('Folder tags in the chat list'), !!state.appearance?.native?.folder_tags);
    local.onchange = () => {
      if (busy) { local.checked = !!state.appearance?.native?.folder_tags; return; }
      run(() => saveLook({native:{folder_tags:local.checked}}), () => {
        local.checked = !!state.appearance?.native?.folder_tags;
        queueChatList();
      });
    };
    const nodes = [command(t('Create a folder'), () => open(null), 'primary'), ...list, localRow, remoteRow,
      command(t('Join folder link'), join)];
    if (suggested.length) {
      nodes.push(h('h4', {}, t('Suggested folders')));
      for (const suggestion of suggested) {
        nodes.push(row(h('span', {}, suggestion.title, label(suggestion.description)),
          command(t('Add'), () => {
            const {title, icon, rules, include, exclude} = suggestion;
            run(() => call('save_folder', {title, icon, rules, include, exclude}), result => {
              adopt(result.folders);
              suggested = suggested.filter(s => s !== suggestion);
              overview();
            });
          })));
      }
    }
    page(t('Folders'), nodes);
  }
  function open(folder) {
    run(() => call('folder_details', {folder}), details => {
      const draft = {...details, include:new Map(details.include.map(c => [c.id, c])),
        exclude:new Map(details.exclude.map(c => [c.id, c]))};
      edit(draft);
      const initial = action;
      action = 'edit';
      // run() releases its busy flag before a nested picker can make requests.
      queueMicrotask(() => {
        if (!live()) return;
        if (initial === 'share') links(draft);
        if (initial === 'delete') remove(draft);
        if (initial === 'add') contents.querySelector('.folder-add-include')?.click();
      });
    });
  }
  // Keep the installed custom emoji in their original order when the surrounding title is edited.
  function keptEmoji(text, pairs) {
    let end = 0;
    return pairs.filter(([, alt]) => {
      const start = alt ? text.indexOf(alt, end) : -1;
      if (start < 0) return false;
      end = start + alt.length;
      return true;
    });
  }
  const included = () => [['contacts',t('Contacts')],['non_contacts',t('Non-contacts')],['groups',t('Groups')],
    ['broadcasts',t('Channels')],['bots',t('Bots')]];
  const excluded = () => [['exclude_muted',t('Exclude muted chats')],['exclude_read',t('Exclude read chats')],
    ['exclude_archived',t('Exclude archived chats')]];
  function edit(draft) {
    const refresh = () => edit(draft);
    const input = h('input', {type:'text', maxlength:draft.title_limit, value:draft.title, autocomplete:'off'});
    const preview = h('div', {class:'folder-preview'});
    function drawTitle() {
      preview.style.color = folderInks[draft.color] || '';
      preview.replaceChildren(folderTitle(draft) || '');
    }
    input.oninput = () => {
      draft.title = input.value;
      draft.emojis = keptEmoji(draft.title, draft.emojis);
      drawTitle();
    };
    drawTitle();
    const emoji = command(t('Custom emoji'), () => {
      stickerPicker(true, doc => {
        if (!owner()) return;
        const alt = doc.emoji || '⭐';
        show();
        if (draft.title.length + alt.length <= draft.title_limit) {
          draft.title += alt;
          draft.emojis.push([String(doc.id), alt]);
          refresh();
        } else {
          refresh();
          note.textContent = t('The folder name must have 1 to 12 characters.');
        }
      }, false, false, () => { if (owner()) { show(); refresh(); } });
    });
    const [stillRow, still] = check(t('Disable animations'), draft.still);
    still.onchange = () => { draft.still = still.checked; drawTitle(); };
    const icon = h('select', {onchange:event => { draft.icon = event.target.value; }},
      ['', ...draft.icons].map(value => h('option', {value, selected:value === draft.icon}, value || '—')));
    const color = h('select', {onchange:event => {
      draft.color = event.target.value === '' ? null : Number(event.target.value);
      drawTitle();
    }}, [null, -1, 0, 1, 2, 3, 4, 5, 6].map(value => h('option',
      {value:value ?? '', selected:value === draft.color, style:folderInks[value] ? 'color:' + folderInks[value] : null},
      value === null ? t('Default') : value === -1 ? t('No color') : t('Color') + ' ' + (value + 1))));
    const nodes = [field(t('Folder name'), input), row(preview, emoji), stillRow,
      field(t('Folder icon'), icon), field(t('Folder color'), color)];
    function addGroup(key, heading, rules) {
      nodes.push(h('h4', {}, heading));
      if (!draft.shared) for (const [name, title] of rules) {
        const [node, control] = check(title, draft.rules[name]);
        control.onchange = () => { draft.rules[name] = control.checked; };
        nodes.push(node);
      }
      const selected = [...draft[key].values()];
      if (selected.length) nodes.push(label(selected.map(c => c.name).join(' · ')));
      nodes.push(command(key === 'include' ? t('Add chats') : t('Add chats to exclude'), () => {
        const choose = chats => {
          const candidates = new Map([...draft[key], ...chats.filter(c => c.kind !== 'secret').map(c => [c.id, c])]);
          selectChats(heading, [...candidates.values()], new Set(draft[key].keys()), draft.peer_limit, refresh, result => {
            draft[key] = new Map(result.map(c => [c.id, c]));
            for (const id of draft[key].keys()) draft[key === 'include' ? 'exclude' : 'include'].delete(id);
            refresh();
          });
        };
        if (pages) choose(pages);
        else run(() => state.archived || api('archived'), archive => {
          pages = [...state.chats, ...(archive || [])];
          choose(pages);
        });
      }, 'folder-add-' + key));
    }
    addGroup('include', t('Included chats'), included());
    if (!draft.shared) addGroup('exclude', t('Excluded chats'), excluded());
    if (draft.id != null) {
      nodes.push(command(t('Share folder'), () => links(draft)));
      if (draft.shared) nodes.push(command(t('New chats in this folder'), () => updates(draft)));
      nodes.push(command(draft.shared ? t('Leave folder') : t('Eliminar carpeta'), () => remove(draft), 'danger'));
    }
    const save = command(t('Save'), () => {
      const title = draft.title.trim();
      if (!title || title.length > draft.title_limit) {
        note.textContent = t('The folder name must have 1 to 12 characters.');
        input.focus();
        return;
      }
      if (!draft.include.size && !included().some(([rule]) => draft.rules[rule])) {
        note.textContent = t('Add chats');
        return;
      }
      const payload = {folder:draft.id, title, icon:draft.icon, color:draft.color, still:draft.still,
        emojis:keptEmoji(title, draft.emojis), include:[...draft.include.keys()],
        exclude:draft.shared ? [] : [...draft.exclude.keys()], rules:draft.shared ? {} : draft.rules};
      run(() => call('save_folder', payload), result => { adopt(result.folders); overview(); toast(t('Saved.')); });
    }, 'primary');
    page(draft.id == null ? t('Nueva carpeta') : t('Edit folder'), nodes, requested ? load : overview, save);
  }
  function selectChats(heading, chats, chosen, limit, previous, submit, options = {}) {
    const query = h('input', {type:'search', placeholder:t('Buscar'), 'aria-label':t('Buscar')});
    const body = h('div', {class:'folder-members'});
    const selected = h('span', {class:'muted'});
    let length = 50;
    function draw() {
      const search = query.value.trim().toLocaleLowerCase();
      const matches = chats.filter(chat => !search || chat.name.toLocaleLowerCase().includes(search));
      selected.textContent = chosen.size + ' / ' + limit;
      body.replaceChildren(...matches.slice(0, length).map(chat => {
        const [node, control] = check(chat.name, chosen.has(chat.id));
        control.onchange = () => {
          if (control.checked && chosen.size >= limit) {
            control.checked = false;
            note.textContent = t('Select {count} items').replace('{count}', limit);
            return;
          }
          if (control.checked) chosen.add(chat.id); else chosen.delete(chat.id);
          note.textContent = '';
          selected.textContent = chosen.size + ' / ' + limit;
        };
        return node;
      }));
      if (!matches.length) body.append(label(t('No results.')));
      if (matches.length > length) body.append(command(t('More'), () => { length += 50; draw(); }));
    }
    query.oninput = () => { length = 50; draw(); };
    draw();
    page(heading, [...(options.before || []), row(query, selected), body, ...(options.after || [])], previous,
      command(options.action || t('Done'), () => {
        if (options.required && !chosen.size) { note.textContent = t('Add chats'); return; }
        submit(chats.filter(c => chosen.has(c.id)));
      }, 'primary'));
  }
  function confirm(heading, text, previous, action) {
    page(heading, [h('p', {}, text)], previous, command(t('Confirm'), action, 'danger'));
  }
  function remove(draft) {
    const del = leave => run(() => call('delete_folder', {folder:draft.id, leave}), result => {
      adopt(result);
      overview();
    });
    const cancel = () => edit(draft);
    if (!draft.shared) {
      confirm(t('Eliminar carpeta'), t('Eliminar esta carpeta de Telegram? Los chats se conservan.'), cancel, () => del([]));
      return;
    }
    run(() => call('folder_leave_suggestions', {folder:draft.id}), rows => {
      const names = rows.map(r => r.name).join(' · ');
      page(t('Leave folder'), [h('p', {}, draft.title),
        command(t('Leave folder, keep the chats'), () => confirm(t('Leave folder'), draft.title, cancel, () => del([]))),
        rows.length ? command(t('Leave folder and its chats'), () =>
          confirm(t('Leave folder and its chats'), names, cancel, () => del(rows.map(r => r.id))), 'danger') : null], cancel);
    });
  }
  function links(draft) {
    run(() => call('folder_links', {folder:draft.id}), data => showLinks(draft, data));
  }
  function showLinks(draft, data) {
    const previous = () => showLinks(draft, data);
    const nodes = [];
    function linkEditor(link = null) {
      const name = h('input', {type:'text', maxlength:24, value:link?.title || ''});
      const before = [field(t('Link name'), name), label(t('Anyone with this link can add the folder and join the chats you choose.'))];
      const after = [];
      if (link) {
        before.push(label(link.url));
        if (!link.revoked) before.push(row(command(t('Copy'), () => copy(link.url)),
          navigator.share ? command(t('Share'), () => navigator.share({url:link.url}).catch(error => {
            if (error.name !== 'AbortError' && live()) note.textContent = error.message;
          })) : null));
        after.push(command(t('Delete link'), () => confirm(t('Delete link'), link.url, previous,
          () => run(() => call('delete_folder_link', {folder:draft.id, url:link.url}), result => showLinks(draft, result))), 'danger'));
      }
      const candidates = new Map(data.shareable.map(c => [c.id, c]));
      for (const id of link?.peers || []) if (!candidates.has(id)) candidates.set(id, {id,name:String(id)});
      selectChats(link ? t('Invite link') : t('Create an invite link'), [...candidates.values()], new Set(link?.peers || []),
        draft.peer_limit, previous, peers => {
          run(() => call('save_folder_link', {folder:draft.id, peers:peers.map(c => c.id), title:name.value, url:link?.url || null}),
            result => {
              draft.shared = true;
              adopt(folders.map(f => f.id === draft.id ? {...f, shared:true} : f));
              showLinks(draft, result);
            });
        }, {before, after, required:true, action:t('Save')});
    }
    if (data.shareable.length) nodes.push(command(t('Create an invite link'), () => linkEditor(), 'primary'));
    else nodes.push(label(t('Only groups and channels you can invite others to can be shared.')));
    for (const link of data.links) nodes.push(command(link.title || link.url, () => linkEditor(link)));
    page(t('Share folder'), nodes, () => edit(draft));
  }
  function updates(draft) {
    run(() => call('folder_updates', {folder:draft.id}), peers => {
      selectChats(t('New chats in this folder'), peers, new Set(), draft.peer_limit, () => edit(draft), chats => {
        run(() => call('answer_folder_updates', {folder:draft.id, peers:chats.map(c => c.id)}), result => {
          adopt(result);
          overview();
        });
      }, {required:true, action:t('Join chats')});
    });
  }
  function join() {
    const input = h('input', {type:'url', placeholder:'https://t.me/addlist/…'});
    page(t('Join folder link'), [field(t('Invite link'), input)], overview, command(t('Open'), () => {
      const url = input.value.trim();
      run(() => call('folder_link_preview', {url}), data => {
        const exists = data.folder != null;
        selectChats(exists ? t('Add chats to folder') : data.title, data.peers, new Set(), 100, join, chats => {
          run(() => call('join_folder_link', {url, peers:chats.map(c => c.id)}), result => {
            adopt(result); overview();
          });
        }, {required:true, action:exists ? t('Join chats') : t('Add folder'), before:[label(exists ?
          t('Join the checked chats and add them to the folder?') : t('Add this folder and join the checked chats?'))]});
      });
    }, 'primary'));
  }
  show();
  if (Number.isSafeInteger(requested) && requested > 0) {
    folders = state.folders;
    allChats = folders[0]?.all_chats || 0;
    page(t('Folders'), [command(t('Retry'), () => open(requested))], load);
    open(requested);
  } else load();
}
