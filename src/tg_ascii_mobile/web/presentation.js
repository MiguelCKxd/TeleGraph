// User-facing appearance options. Defaults preserve the existing interface.
(() => {
  const labels = [
    'Expanded story alignment', 'Left', 'Centered', 'Right', 'Text and element alignment', 'Chat names', 'Chat previews', 'Message text', 'Message field', 'Conversation title', 'News text', 'Menu items', 'Panel titles',
    'Chat list header buttons', 'The main menu stays available. Extra buttons are grouped when space is limited.',
    'Stories in the chat list header', 'Open profile instead of chat when tapping a story author', 'Chat header gradient', 'App name', 'Account name', 'Custom text', 'Show my emoji status in the chat list header',
    'Top gradient', 'Gray background for pinned chats', 'Telegram blur', 'Show peer colors', 'Use channel colors in News',
    'Bottom bar style', 'Custom', 'Search bubble', 'Show tab labels', 'Tab color', 'Tab order',
    'Folder tags in the chat list', 'Estilo de controles', 'Entre corchetes', 'Sin corchetes', 'Iconos', 'Navegación', 'Menú',
    'Pestañas inferiores', 'Alineación de cabecera', 'Izquierda', 'Centrada', 'Separadores de chats',
    'Discontinuos', 'Continuos', 'Ninguno', 'Color de títulos', 'Color secundario', 'Color de paneles',
    'Color de separadores', 'Color de contadores', 'Color de controles', 'Decoración de títulos y menús', 'Altura mínima de chats (px)', 'Tamaño de fotos en la lista (px)',
    'Margen de separadores (px)', 'Grosor de títulos', 'Ancho máximo de burbujas (%)', 'Acción de cabecera', 'Nuevo chat',
    'Tamaño de mensajes (px)', 'Tamaño de cabecera (px)', 'Tamaño de nombres (px)', 'Tamaño de previsualización (px)',
    'Tamaño de metadatos (px)', 'Interlineado de mensajes (%)', 'Separación entre mensajes (px)',
    'Relleno horizontal de mensajes (px)', 'Relleno vertical de mensajes (px)', 'Altura mínima de botones (px)',
    'Líneas de previsualización', 'Alineación de burbujas', 'Fotos en la lista de chats', 'Horas en la lista de chats',
    'Contadores en la lista de chats', 'Texto de mensajes recibidos', 'Texto de mensajes enviados',
    'Metadatos de mensajes recibidos', 'Metadatos de mensajes enviados',
    'Formatting', 'Format bar position', 'Selection menu only', 'Above the message field', 'Below the message field',
    'Show format bar', 'Always', 'When the message field has focus', 'From the first character', 'Only when selecting text'];
  const paths = {
    '<': '<path d="m15 5-7 7 7 7"/>',
    '≡': '<path d="M5 6h14M5 12h14M5 18h14"/>',
    '⋯': '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
    '+': '<path d="m9 17 8-8a3 3 0 0 0-4-4L5 13a5 5 0 0 0 7 7l8-8"/>',
    'edit': '<path d="M5 5h14v14H5zM8 12l3 3 6-7"/>',
    'camera': '<circle cx="12" cy="12" r="9" stroke-dasharray="14 3"/><path d="M8 12h8M12 8v8"/>',
    'saved': '<path d="M6 3h12v18l-6-4-6 4z"/>',
    'archive': '<path d="M3 4h18v4H3zM5 8v12h14V8M10 12h4"/>',
    'downloads': '<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
    'stories': '<circle cx="12" cy="12" r="9" stroke-dasharray="14 3"/><path d="M10 8v8l6-4z"/>',
    'search': '<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
    'contacts': '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',
    'news': '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 8h6v5H7zM16 8h2m-2 4h2M7 16h11"/>',
    'chats': '<path d="M21 11a9 9 0 0 1-9 9H4l-3 2 1-7A9 9 0 1 1 21 11Z"/>',
    'settings': '<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',
    'calls': '<path d="m6 3 4 4-3 3a17 17 0 0 0 7 7l3-3 4 4-2 3C10 22 2 14 3 5Z"/>',
    '✎': '<path d="M13 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-8M16 3l5 5M9 15l1-5 8-8 4 4-8 8Z"/>',
  };
  const icon = key => '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + paths[key] + '</svg>';
  const options = () => state.appearance?.presentation || {};
  let headerFrame = 0;
  const headerSizes = new ResizeObserver(() => {
    if (!headerFrame) headerFrame = requestAnimationFrame(() => { headerFrame = 0; balanceHeaders(); });
  });
  function balanceHeaders() {
    const centered = options().header_alignment === 'center';
    const updates = [...root.querySelectorAll('.bar')].map(bar => {
      const children = [...bar.children], title = children.find(node => node.classList.contains('title'));
      if (!title) return null;
      const index = children.indexOf(title), gap = parseFloat(getComputedStyle(bar).columnGap) || 0;
      const width = nodes => nodes.reduce((total,node) => {
        const size = node.getBoundingClientRect().width;
        return total + (size ? size + gap : 0);
      }, 0);
      let difference = centered ? width(children.slice(index + 1)) - width(children.slice(0, index)) : 0;
      if (centered && bar.classList.contains('custom-chat-header')) {
        const spare = Math.max(0, title.getBoundingClientRect().width - 72);
        difference = Math.min(spare, Math.max(-spare, difference));
      }
      return {title, difference};
    });
    for (const entry of updates) if (entry) {
      entry.title.style.paddingInlineStart = entry.difference > 0 ? entry.difference + 'px' : '';
      entry.title.style.paddingInlineEnd = entry.difference < 0 ? -entry.difference + 'px' : '';
    }
  }
  function iconize(node, symbol) {
    if (!paths[symbol]) return node;
    node.dataset.uiIcon = symbol;
    const text = h('span', {class: 'control-text'}, node.textContent);
    node.replaceChildren(text, h('span', {class: 'control-icon', 'aria-hidden': 'true', html: icon(symbol)}));
    return node;
  }
  function apply() {
    const p = options(), html = document.documentElement, style = html.style;
    html.dataset.controls = p.controls || 'brackets';
    html.dataset.headerAlignment = p.header_alignment || 'left';
    html.dataset.storyAlignment = p.story_alignment || 'center';
    for (const target of ['list_name','list_preview','message','composer','chat_header','news','menu','sheet']) {
      const value = p['align_' + target], key = '--align-' + target.replace('_','-');
      if (['left','right','center'].includes(value)) style.setProperty(key, value);
      else style.removeProperty(key);
    }
    html.toggleAttribute('data-aligned-chat-title', !!style.getPropertyValue('--align-chat-header'));
    html.dataset.separators = p.separators || 'dashed';
    style.setProperty('--chat-separator-opacity', Math.max(0, Math.min(100, p.separator_intensity ?? 10)) / 100);
    style.setProperty('--chat-separator-base', html.dataset.theme === 'light' ? '#000000' : '#ffffff');
    html.toggleAttribute('data-hide-online', p.show_online === false);
    html.toggleAttribute('data-hide-private-senders', p.private_sender_names === false);
    html.toggleAttribute('data-no-bubble-border', p.bubble_border === false);
    html.toggleAttribute('data-plain-headings', p.text_decoration === false);
    html.toggleAttribute('data-hide-list-avatars', p.list_avatars === false);
    html.toggleAttribute('data-hide-list-times', p.list_times === false);
    html.toggleAttribute('data-hide-list-badges', p.list_badges === false);
    html.toggleAttribute('data-list-gradient', p.top_gradient === true);
    html.toggleAttribute('data-chat-gradient', p.chat_top_gradient === true);
    html.toggleAttribute('data-list-blur', p.telegram_blur === true);
    html.toggleAttribute('data-motion-off', !!state.settings?.reduce_animations);
    if (document.getElementById('chatlist')) queueChatList();
    html.toggleAttribute('data-folder-tags', state.appearance?.native?.folder_tags === true);
    // 5.1.1: «Tamaño de los chats», a percentage of Telegram's row (presentation.list_size), sets the row, the photo
    // and the room around it; the preview lines are chosen apart and the row's text grows or shrinks so they fit
    // (between 0.5 and 1.6 times; past that the row grows instead of anything spilling out of it).
    const named = {smallest:70, smaller:85, default:100, larger:120, largest:140}[p.list_size];
    const percent = Number.isFinite(p.list_size) ? p.list_size : named || (p.compact_list === true ? 85 : 100);
    const scale = Math.min(Math.max(percent, 70), 150) / 100;
    // 5.1.1 (2): «Tamaño de las fotos», a percentage of the photo at that chat size; a bigger photo makes the row
    // taller (the row is as tall as its photo) instead of spilling out of it.
    const photo = Math.min(Math.max(Number(p.list_avatar_size) || 100, 70), 150) / 100;
    const lines = Math.min(Math.max(Number(p.preview_lines) || 2, 1), 4);
    const tagged = state.appearance?.native?.folder_tags === true;
    const text = tagged ? Math.min(Math.max(scale * 3.15 / (2.05 + Math.max(1, lines - 1)), 0.5), 1.6)
      : Math.min(Math.max(scale * 3.15 / (1.15 + lines), 0.5), 1.6);
    style.setProperty('--ui-message-lines-with-tags', Math.max(1, lines - 1));
    style.setProperty('--list-text', text.toFixed(3));
    // Match the native row and photo without tying either to the tag font.
    const android = PLATFORM === 'Android';
    style.setProperty('--list-row', Math.round((android ? 76 : 56) * scale) + 'px');
    style.setProperty('--list-avatar', Math.round((android ? 54 : 49) * scale * photo) + 'px');
    html.toggleAttribute('data-message-gap', !!p.message_gap);
    html.dataset.bubbleAlignment = p.bubble_alignment || 'direction';
    for (const [key, variable] of [['missed_call_color','--ui-missed-call'], ['title_color','--ui-title'], ['secondary_color','--ui-secondary'],
      ['panel_color','--ui-panel'], ['separator_color','--chat-separator-color'], ['badge_color','--ui-badge'], ['control_color','--ui-control']]) {
      if (p[key]) style.setProperty(variable, p[key]); else style.removeProperty(variable);
    }
    for (const [key, variable] of [['row_height','--ui-row-height'], ['avatar_size','--ui-avatar-size'], ['separator_inset','--ui-separator-inset']]) {
      // 5.1.1 (2): a photo size in px from before «Tamaño de las fotos» only counts while that one is unset.
      if (p[key] && !(key === 'avatar_size' && photo !== 1)) style.setProperty(variable, p[key] + 'px'); else style.removeProperty(variable);
    }
    for (const [key, variable] of [['message_font_size','--ui-message-font'], ['header_font_size','--ui-header-font'],
      ['name_font_size','--ui-name-font'], ['preview_font_size','--ui-preview-font'], ['metadata_font_size','--ui-metadata-font'],
      ['message_gap','--ui-message-gap'], ['message_padding_x','--ui-message-padding-x'], ['message_padding_y','--ui-message-padding-y']]) {
      if (p[key]) style.setProperty(variable, p[key] + 'px'); else style.removeProperty(variable);
    }
    for (const [key, variable, attribute] of [
      ['incoming_text_color','--ui-incoming-text','data-incoming-text'],
      ['outgoing_text_color','--ui-outgoing-text','data-outgoing-text'],
      ['incoming_metadata_color','--ui-incoming-metadata','data-incoming-metadata'],
      ['outgoing_metadata_color','--ui-outgoing-metadata','data-outgoing-metadata']]) {
      html.toggleAttribute(attribute, !!p[key]);
      if (p[key]) style.setProperty(variable, p[key]); else style.removeProperty(variable);
    }
    if (p.message_line_height) style.setProperty('--ui-message-line-height', p.message_line_height / 100);
    else style.removeProperty('--ui-message-line-height');
    style.setProperty('--ui-button-height', (p.button_height || 44) + 'px');
    style.setProperty('--ui-preview-lines', lines);
    style.setProperty('--ui-title-weight', p.title_weight || 700);
    style.setProperty('--ui-bubble-width', (p.bubble_width || 88) + '%');
  }
  const tabNames = {contacts:'Contactos', calls:'Calls', chats:'Chats', news:'Noticias', settings:'Ajustes', stories:'Stories'};
  function chosenTabs(p) {
    if (p.tab_order) return p.tab_order.split(',').filter(key => Object.hasOwnProperty.call(tabNames, key));
    return p.tab_style === 'telegram' ? ['calls', 'news', 'chats', 'settings'] :
      ['contacts', 'calls', 'chats', 'news', 'settings'];
  }
  function tabEditor(p, save) {
    const order = chosenTabs(p);
    const all = [...order, ...Object.keys(tabNames).filter(key => !order.includes(key))];
    const change = value => save({tab_order:value.join(',')});
    return h('div', {class:'tab-editor'}, h('h5', {}, t('Tab order')), all.map((key, index) => {
      const shown = index < order.length;
      const title = t(tabNames[key]);
      const move = delta => {
        const next = order.slice();
        next.splice(index, 1);
        next.splice(index + delta, 0, key);
        change(next);
      };
      const toggle = switchSetting(title, shown, () => change(shown ? order.filter(item => item !== key) : [...order,key]));
      if (shown && ['chats','settings'].includes(key) && !order.some(item => item !== key && ['chats','settings'].includes(item)))
        toggle.querySelector('button').disabled = true;
      return h('div', {class:'tab-choice', 'data-presentation-key':'tab-' + key}, toggle,
        shown ? symbolButton('↑', t('Subir') + ' · ' + title, () => move(-1), index === 0) : null,
        shown ? symbolButton('↓', t('Bajar') + ' · ' + title, () => move(1), index === order.length - 1) : null);
    }), p.tab_order ? button(t('Restablecer'), () => save({tab_order:''})) : null);
  }
  // Optional actions are stored in the same order as in both native apps.
  const headerActions = {
    edit: ['Editar', '☑'], stories: ['Stories', '◌', 'stories'], camera: ['Publish story', '⊕', 'stories'],
    compose: ['Nuevo chat', '✎'], search: ['Buscar', '⌕'], saved: ['Saved Messages', '⚑'],
    archive: ['Archivados', '▤'], contacts: ['Contactos', '♙'], calls: ['Calls', '☎', 'call_history'],
    news: ['Noticias', '▥'], downloads: ['Descargas', '↓'], settings: ['Ajustes', '⚙'],
  };
  labels.push('Derecha', 'Add', 'Bajar', ...Object.values(headerActions).map(([name]) => name));
  const enabled = key => !headerActions[key][2] || feature(headerActions[key][2]);
  const headerName = key => t(headerActions[key][0]);
  function headerSides(p) {
    const seen = new Set();
    const parse = keys => (keys || '').split(',').filter(key => {
      if (!Object.hasOwnProperty.call(headerActions, key) || seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    return {left:parse(p.header_left), right:parse(p.header_right)};
  }
  function headerEditor(p, save) {
    const {left, right} = headerSides(p);
    const available = Object.keys(headerActions).filter(key => !left.includes(key) && !right.includes(key) && enabled(key));
    function side(name, label, order) {
      const field = 'header_' + name;
      const change = values => save({[field]:values.join(',')});
      return h('div', {class:'header-editor-side'}, h('h5', {}, t(label)), order.map((key, index) => {
        const title = headerName(key);
        const move = delta => {
          const next = order.slice();
          next.splice(index, 1);
          next.splice(index + delta, 0, key);
          change(next);
        };
        return h('div', {class:'tab-choice', 'data-presentation-key':field + '-' + key},
          h('span', {}, title),
          symbolButton('↑', t('Subir') + ' · ' + title, () => move(-1), index === 0),
          symbolButton('↓', t('Bajar') + ' · ' + title, () => move(1), index === order.length - 1),
          symbolButton('×', t('Quitar') + ' · ' + title, () => change(order.filter(item => key !== item))));
      }), available.length ? h('label', {class:'setting', 'data-presentation-key':field}, h('span', {}, t('Add')),
        h('select', {'aria-label':t('Add') + ' · ' + t(label), onchange:event => change([...order,event.target.value])},
          h('option', {value:'', disabled:true, selected:true}, '＋'),
          available.map(key => h('option', {value:key}, headerName(key))))) : null);
    }
    return h('div', {class:'header-editor'}, h('h5', {}, t('Chat list header buttons')),
      side('left', 'Izquierda', left), side('right', 'Derecha', right),
      button('Telegram', () => save({header_left:'edit', header_right:['camera','compose'].filter(enabled).join(',')})),
      left.length || right.length ? button(t('Restablecer'), () => save({header_left:'', header_right:''})) : null,
      h('p', {class:'muted small'}, t('The main menu stays available. Extra buttons are grouped when space is limited.')));
  }
  function listHeader(search) {
    const p = options();
    if (!p.header_left && !p.header_right) return null;
    const {left, right} = headerSides(p);
    const actions = {
      edit: () => { state.chatSelection = state.chatSelection ? null : new Set(); drawChatSelection(); drawChatList(); },
      camera: composeStory, compose: newChat, stories: openStories, search,
      saved: () => {
        const account = state.accountRevision;
        return attempt(() => api('saved_messages'), me => {
          if (account === state.accountRevision && !state.locked) openChat(me.id, true, {id:me.id, self:true, name:t('Saved Messages')});
        });
      },
      archive: () => go('archived', {archived:null, search:''}),
      contacts: () => go('contacts', {contacts:null, search:''}),
      calls: () => callsView(false), news: tgNews.open,
      downloads: () => downloads.show(), settings: () => go('settings'),
    };
    function side(order, label) {
      const keys = order.filter(enabled);
      if (!keys.length) return null;
      const group = h('div', {class:'chat-header-actions'});
      if (keys.length <= 2) for (const key of keys) {
        const control = symbolButton(headerActions[key][1], headerName(key), actions[key]);
        if (key !== 'compose') iconize(control, key);
        control.dataset.headerAction = key;
        control.title = headerName(key);
        group.append(control);
      }
      if (keys.length > 1) {
        const title = t('Chat list header buttons') + ' · ' + t(label);
        const more = symbolButton('⋯', title, () => sheet(title, keys.map(key => [headerName(key), actions[key]])));
        more.setAttribute('aria-haspopup', 'menu');
        if (keys.length === 2) group.classList.add('pair');
        group.append(more);
      }
      return group;
    }
    const leading = side(left, 'Izquierda'), trailing = side(right, 'Derecha');
    if (!leading && !trailing) return null;
    return {left:leading, right:trailing, compose:left.includes('compose') || right.includes('compose')};
  }
  function updateTabCounter() {
    const button = root.querySelector('.app-navigation button[data-ui-icon="chats"]');
    if (!button) return;
    let count = 0;
    for (const chat of state.chats || []) if (!chat.muted && (chat.unread > 0 || chat.unread_mark)) count++;
    const p = options(), ramps = state.appearance?.color_stops;
    const label = t(tabNames.chats);
    let dot = button.querySelector('.chats-tab-counter');
    if (!count) {
      dot?.remove();
      if (button.getAttribute('aria-label') !== label) button.setAttribute('aria-label', label);
      return;
    }
    if (!dot) {
      dot = h('b',{class:'chats-tab-counter','aria-hidden':'true'},h('bdi'));
      button.append(dot);
    }
    const signature = [label, count, p.tab_badge_shape, p.tab_badge_text_color, p.tab_badge_color,
      ramps?.['p:tab_badge_color'], ramps?.['p:tab_badge_text_color'],
      rampMoves('p:tab_badge_color'), rampMoves('p:tab_badge_text_color')].join('|');
    if (dot.counterSignature === signature) return;
    dot.counterSignature = signature;
    button.setAttribute('aria-label', label + ', ' + count);
    dot.dataset.shape = p.tab_badge_shape || 'auto';
    const bare = dot.dataset.shape === 'number';
    const ink = dot.firstElementChild;
    ink.textContent = count > 99 ? '99+' : String(count);
    dot.style.background = bare ? 'none' : rampPaint(ramps?.['p:tab_badge_color'],'p:tab_badge_color')
      || p.tab_badge_color || '#ff3b30';
    ink.style.color = p.tab_badge_text_color || (bare ? 'var(--strong)' : '#fff');
    const fill = rampPaint(ramps?.['p:tab_badge_text_color'],'p:tab_badge_text_color');
    ink.style.backgroundImage = fill;
    ink.classList.toggle('multicolor', !!fill);
  }
  function mount() {
    const p = options();
    headerSizes.disconnect();
    if (p.header_alignment === 'center') for (const bar of root.querySelectorAll('.bar')) {
      headerSizes.observe(bar);
      for (const node of bar.children) if (!node.classList.contains('title')) headerSizes.observe(node);
    }
    balanceHeaders();
    root.toggleAttribute('data-private-chat', (state.view === 'chat' || WIDE()) && ['user', 'secret'].includes(state.open?.chat?.kind));
    root.querySelectorAll('.app-navigation').forEach(node => node.remove());
    if (p.navigation !== 'tabs' || state.locked || state.stage !== 'ready' || WINDOW_CHAT !== null) return;
    const mode = WIDE() ? listMode() : state.view;
    if (!['chats','contacts','settings','stories','news','calls'].includes(mode)) return;
    const actions = {
      contacts: () => go('contacts', {contacts:null, search:''}),
      calls: feature('call_history') ? () => callsView(false) : null,
      chats: () => go('chats', {search:''}),
      news: tgNews.open,
      settings: () => go('settings'),
      stories: feature('stories') ? openStories : null,
    };
    const custom = p.tab_style === 'custom';
    const tabs = chosenTabs(p).filter(key => actions[key]).map(key => {
      const action = actions[key], label = tabNames[key];
      const control = h('button', {type:'button', 'data-ui-icon':key, 'aria-label':t(label),
        'aria-current':mode === key ? 'page' : null, 'aria-haspopup':key === 'stories' ? null : 'menu', onclick:action},
        h('span', {'aria-hidden':'true', html:icon(key)}), custom && p.tab_labels === false ? null : h('span', {}, t(label)));
      return key === 'stories' ? control : holdable(control, () => tabMenu(key, label, action));
    });
    const search = p.tab_search ? h('button', {type:'button', class:'tab-search', 'data-native-symbol':'magnifyingglass', 'aria-label':t('Buscar'), html:icon('search'),
      onclick:() => {
        if (listMode() !== 'chats' || !root.querySelector('[data-search-scope="chats"]')) go('chats', {search:''});
        const scroll = root.querySelector('.chat-list-scroll');
        if (scroll) scroll.scrollTop = 0;
        root.querySelector('[data-search-scope="chats"]')?.focus();
      }}) : null;
    const navigation = h('nav', {class:'app-navigation', 'data-style':p.tab_style || 'current',
      'aria-label':t('Navegación principal')}, h('div', {class:'tab-strip'}, tabs), search);
    if (custom && p.tab_color) navigation.style.setProperty('--tab-color', p.tab_color);
    const pane = root.querySelector('.pane.side') || root;
    pane.append(navigation);
    if (TOUCH && mode !== 'chats' && ['folders','mixed'].includes(p.chat_swipe_mode)) {
      const surface = pane.querySelector(':scope > .scroll');
      installFolderPaging(surface, null, surface);
    }
    updateTabCounter();
  }
  // 5.0: a tab held down (or right-clicked) opens its actions in the web's own sheet, as the native bars do:
  // the folders on «Chats», a new contact, a new call, the News settings and the accounts on «Settings».
  function tabMenu(key, label, open) {
    const mark = on => on ? '✓ ' : '';
    const items = [];
    if (key === 'chats') {
      const choose = id => () => go('chats', {search:'', folder:id});
      for (const folder of orderedTabs()) {
        if (folder.id === null) { items.push([mark(state.folder == null) + folder.title, choose(null)]); continue; }
        const peers = new Set(folder.chats || []);
        let unread = 0;
        for (const chat of state.chats || []) {
          if ((chat.unread > 0 || chat.unread_mark) && !chat.muted && peers.has(chat.id)) unread++;
        }
        items.push([mark(state.folder === folder.id) + folder.title + (unread ? ' (' + unread + ')' : ''), choose(folder.id)]);
      }
      items.push([t('Archivados'), () => go('archived', {archived:null, search:''})]);
    } else if (key === 'contacts') {
      items.push([t('Add contact'), () => { open(); contactForm(null); }]);
    } else if (key === 'calls') {
      items.push([t('New call'), () => go('contacts', {contacts:null, search:''})]);
    } else if (key === 'news') {
      items.push([t('Noticias'), open]);
      items.push([t('News settings'), () => { open(); tgNews.openNewsSettings(); }]);
    } else if (key === 'settings') {
      for (const account of state.accounts || []) {
        if (!account.label) continue;
        items.push([accountMenuLabel(account,mark(account.current) + (account.alias || account.label)), () => { if (!account.current) switchAccount(account.key); }]);
      }
      items.push([t('Añadir cuenta'), async () => { if (await flushOpenDrafts()) await attempt(() => api('account.add')); }]);
    }
    if (items.length) sheet(t(label), items);
  }
  // Held still for 450 ms: the menu; a right click (or Android's long press) opens it too. The click that a touch
  // may still send when the finger lifts lands on the sheet now over the bar, so it is swallowed once.
  let holdUp = 0;
  document.addEventListener('click', event => {
    if (Date.now() - holdUp < 700) { holdUp = 0; event.stopPropagation(); event.preventDefault(); }
  }, true);
  function holdable(button, menu) {
    let timer = null, start = null, held = false;
    const stop = () => { clearTimeout(timer); timer = null; };
    const open = () => { if (held) return; held = true; navigator.vibrate?.(10); menu(); };
    button.addEventListener('pointerdown', event => {
      if (event.button !== 0) return;
      held = false; start = [event.clientX, event.clientY]; stop();
      timer = setTimeout(() => { timer = null; open(); }, gestureValue('long_press_ms', 450));
    });
    button.addEventListener('pointermove', event => {
      if (timer && start && Math.hypot(event.clientX - start[0], event.clientY - start[1]) > dragDistance(10)) stop();
    });
    button.addEventListener('pointerup', () => { stop(); if (held) holdUp = Date.now(); });
    for (const name of ['pointercancel', 'pointerleave']) button.addEventListener(name, stop);
    button.addEventListener('contextmenu', event => { event.preventDefault();
      if (event.pointerType === 'touch' && state.appearance?.presentation?.long_press_ms > 0) return;
      stop(); open(); held = false; });
    return button;
  }
  function preview() {
    const message = (out, text) => h('article', {class: 'msg' + (out ? ' out' : '')},
      h('div', {class:'head'}, h('span', {class:'who'}, t(out ? 'Tú' : 'Ejemplo'))),
      h('div', {class:'text'}, t(text)),
      h('div', {class:'meta message-footer'}, h('time', {class:'bubble-clock'}, out ? '12:46' : '12:45'), out ? '✓✓' : ''));
    const bubbles = h('div', {class:'messages bubbles'}, message(false, 'Así se verá un mensaje recibido con tus ajustes.'),
      message(true, 'Y así se verá tu respuesta.'));
    if (bubbleTailsEnabled()) for (const msg of bubbles.children) shapeBubble(msg, {});
    if (state.settings?.bubbles !== false && adaptiveIncoming('all')) paintChatWallpaper(bubbles, 'all');
    return h('div', {class:'presentation-preview', 'aria-label':t('Vista previa del aspecto')},
      h('div', {class:'bar'}, h('div', {class:'title'}, t('Conversación de ejemplo'))),
      h('div', {class:'presentation-preview-list'}, h('div', {class:'row'},
        h('span', {class:'avatar', 'aria-hidden':'true'}, h('span', {}, 'AB')),
        h('div', {class:'body'}, h('div', {class:'top'}, h('span', {class:'name'}, t('Conversación de ejemplo')), h('span', {class:'when'}, '12:45')),
          h('div', {class:'bottom'}, h('span', {class:'preview'}, t('Esta previsualización permite comprobar el tamaño y las líneas antes de volver a tus chats.')),
            h('span', {class:'badge'}, '3'))))),
      bubbles);
  }
  let groupsContext = '', openGroups = new Set(['preview', 'type']);
  function settings() {
    const p = options(), context = state.account + ':' + state.accountRevision;
    if (groupsContext !== context) {groupsContext = context; openGroups = new Set(['preview', 'type']);}
    const save = value => {
      const focused = document.activeElement, field = focused?.closest('[data-presentation-key]');
      const key = field?.dataset.presentationKey, tag = focused?.tagName.toLowerCase(), type = focused?.type;
      if ('list_avatar_size' in value) value = {...value, avatar_size:0};
      return saveLook(current => ({presentation:{...current.presentation, ...value}})).then(() => {
        // Keyboard users can keep stepping a slider after the common settings
        // renderer replaces the controls. Never steal focus from another input.
        if (!key || state.account + ':' + state.accountRevision !== context || document.activeElement !== document.body) return;
        const target = root.querySelector('[data-presentation-key="' + key + '"] ' + tag + (type ? '[type="' + type + '"]' : ''));
        target?.focus({preventScroll:true});
      });
    };
    const group = (key, label, ...children) => h('details', {class:'presentation-group', open:!!state.settingsQuery || openGroups.has(key),
      ontoggle:event => {if (event.currentTarget.open) openGroups.add(key); else openGroups.delete(key);}},
      h('summary', {}, t(label)), ...children);
    const choose = (key, label, values, initial) => h('label', {class:'setting', 'data-presentation-key':key}, h('span', {}, t(label)),
      h('select', {'aria-label':t(label), onchange:event => save({[key]:event.target.value})}, values.map(([value,name]) =>
        h('option', {value, selected:(p[key] ?? initial) === value}, t(name)))));
    const number = (key, label, initial, min, max, nonzeroMin = min) => h('div', {class:'setting number-setting', 'data-presentation-key':key}, h('span', {}, t(label)),
      numericSlider(t(label), p[key] ?? initial, min, max, value => save({[key]:value && value < nonzeroMin ? nonzeroMin : value})));
    const fallbackColor = variable => {
      const computed = getComputedStyle(document.documentElement);
      const value = (computed.getPropertyValue(variable).trim() || computed.getPropertyValue('--text').trim());
      return /^#[0-9a-f]{3}$/i.test(value) ? '#' + [...value.slice(1)].map(letter => letter + letter).join('')
        : /^#[0-9a-f]{6}$/i.test(value) ? value : '#808080';
    };
    const color = (key, label, fallback) => h('div', {class:'setting', 'data-presentation-key':key}, h('span', {}, t(label)),
      h('input', {type:'color', 'aria-label':t(label), value:p[key] || fallbackColor(fallback), onchange:event => save({[key]:event.target.value})}),
      rampButton('p:'+key,t(label),p[key] || fallbackColor(fallback)),
      p[key] ? button(t('Restablecer'), () => save({[key]:''})) : null);
    const toggle = (key, label, initial = true) => h('div', {'data-presentation-key':key},
      switchSetting(t(label), p[key] ?? initial, () => save({[key]:!(p[key] ?? initial)})));
    const tags = !!state.appearance?.native?.folder_tags;
    return h('div', {class:'section presentation-settings'}, h('h4', {}, t('Composición de la interfaz')),
      group('preview','Vista previa', preview()),
      group('type','Texto y legibilidad',
        h('p', {class:'muted small'}, t('Cero hereda el tamaño general. Los tamaños independientes no cambian la fuente elegida.')),
        number('message_font_size','Tamaño de mensajes (px)',0,0,72,8),
        number('header_font_size','Tamaño de cabecera (px)',0,0,72,8),
        number('name_font_size','Tamaño de nombres (px)',0,0,64,8),
        number('preview_font_size','Tamaño de previsualización (px)',0,0,48,8),
        number('metadata_font_size','Tamaño de metadatos (px)',0,0,40,8),
        number('message_line_height','Interlineado de mensajes (%)',0,0,240,100),
        number('title_weight','Grosor de títulos',700,400,800)),
      group('alignment','Text and element alignment',
        ...[['list_name','Chat names'],['list_preview','Chat previews'],['message','Message text'],
          ['composer','Message field'],['chat_header','Conversation title'],['news','News text'],
          ['menu','Menu items'],['sheet','Panel titles']].map(([key,label]) =>
            choose('align_' + key, label, [['auto','Automatic'],['left','Left'],['center','Centered'],['right','Right']], 'auto'))),
      group('navigation','Navegación y controles',
        choose('controls','Estilo de controles',[['brackets','Entre corchetes'],['plain','Sin corchetes'],['icons','Iconos']], 'brackets'),
        choose('navigation','Navegación',[['menu','Menú'],['tabs','Pestañas inferiores']], 'menu'),
        p.navigation === 'tabs' ? [
          choose('tab_style', 'Bottom bar style', [['current','TeleGraph'],['telegram','Telegram'],['custom','Custom']], 'current'),
          toggle('tab_search','Search bubble',false),
          p.tab_style === 'custom' ? toggle('tab_labels','Show tab labels') : null,
          p.tab_style === 'custom' ? color('tab_color','Tab color','--strong') : null,
          group('counter', 'Chats tab counter',
            choose('tab_badge_shape','Counter shape',[['auto','Automatic'],['capsule','Pill'],
              ['rounded','Rounded square'],['square','Square'],['number','Number only']], 'auto'),
            p.tab_badge_shape === 'number' ? null : color('tab_badge_color','Counter background','--danger'),
            color('tab_badge_text_color','Counter number','--text')),
          tabEditor(p, save)] : null,
        choose('list_title_mode','Título de la lista de chats',
          [['app','App name'],['chats','Chats'],['account','Account name'],['custom','Custom text']], p.list_title ? 'custom' : 'app'),
        (p.list_title_mode ? p.list_title_mode === 'custom' : !!p.list_title) ?
          h('label', {class:'setting', 'data-presentation-key':'list_title'}, h('span', {}, t('Custom text')),
            h('input', {type:'text', maxlength:80, 'aria-label':t('Custom text'), value:p.list_title || '',
              placeholder:state.settings.app_display_name || 'TeleGraph', onchange:event => save({list_title:event.target.value})})) : null,
        choose('account_menu_status', t('Cuentas')+' · '+t('Menú'), [
          ['badge', t('Foto')+' + '+t('Emoji status')],['unicode', t('Foto')+' + '+t('Emoji')+' (Unicode)'],
          ['photo',t('Foto')]], 'badge'),
        toggle('header_stories', 'Stories in the chat list header', false),
        choose('story_alignment','Expanded story alignment',[['left','Left'],['center','Centered'],['right','Right']], 'center'),
        toggle('story_open_profile', 'Open profile instead of chat when tapping a story author', false),
        toggle('list_status', 'Show my emoji status in the chat list header'),
        choose('primary_action','Acción de cabecera',[['menu','Menú'],['compose','Nuevo chat']], 'menu'),
        headerEditor(p, save),
        choose('header_alignment','Alineación de cabecera',[['left','Izquierda'],['center','Centrada']], 'left'),
        number('button_height','Altura mínima de botones (px)',44,44,80),
        toggle('show_online','Mostrar estado en línea de la conexión'), toggle('text_decoration','Decoración de títulos y menús')),
      group('list','Lista de chats',
        // 5.1.1 (2): the three that shape a row, together and first: chat size and photo size in percent of Telegram's
        // (100 % is Telegram's), and the lines under the name; the text adapts to fit them.
        number('list_size','Chat size (%)',100,70,150), number('list_avatar_size','Photo size (%)',100,70,150),
        number('preview_lines','Líneas de previsualización',2,1,4),
        number('row_height','Altura mínima de chats (px)',0,0,160),
        toggle('top_gradient', 'Top gradient', false), toggle('telegram_blur', 'Telegram blur', false),
        toggle('pinned_background', 'Gray background for pinned chats', false), toggle('peer_colors', 'Show peer colors'),
        h('div', {'data-presentation-key':'folder_tags'}, switchSetting(t('Folder tags in the chat list'), tags,
          () => saveLook({native:{folder_tags:!tags}}))),
        choose('separators','Separadores de chats',[['dashed','Discontinuos'],['solid','Continuos'],['none','Ninguno']], 'dashed'),
        color('separator_color','Color de separadores','--chat-separator-base'),
        number('separator_intensity','Chat separator intensity (%)',10,0,100),
        number('separator_inset','Margen de separadores (px)',0,0,160),
        toggle('list_avatars','Fotos en la lista de chats'), toggle('list_times','Horas en la lista de chats'),
        toggle('list_badges','Contadores en la lista de chats'), toggle('archive_row','Archived chats in the chat list')),
      group('news','Noticias', toggle('news_peer_colors','Use channel colors in News')),
      group('messages','Mensajes y burbujas',
        toggle('chat_top_gradient', 'Chat header gradient', false),
        choose('bubble_alignment','Alineación de burbujas', [['direction','Según remitente'], ['start','Todas al inicio'],
          ['end','Todas al final'], ['center','Centradas']], 'direction'),
        number('bubble_width','Ancho máximo de burbujas (%)',88,50,100),
        number('message_gap','Separación entre mensajes (px)',0,0,48),
        number('message_padding_x','Relleno horizontal de mensajes (px)',0,0,40),
        number('message_padding_y','Relleno vertical de mensajes (px)',0,0,32),
        toggle('private_sender_names','Nombres de remitentes en chats privados'), toggle('bubble_border','Bordes de burbujas'), toggle('bubble_tails','Bubble tails',false),
        toggle('animate_color_stops','Animate custom gradients',false),
        toggle('classic_chat_search','Classic in-chat search')),
      group('formatting','Formatting',
        choose('default_photo_quality','Default photo quality',[['sd','SD · Standard'],['hd','HD · High quality'],['original','Original as file']], 'sd'),
        choose('default_video_quality','Default video quality',[['original','Original'],['480','480p'],['720','720p'],['1080','1080p']], 'original'),
        choose('format_position','Format bar position', [['menu','Selection menu only'], ['above','Above the message field'],
          ['below','Below the message field']], 'below'),
        p.format_position === 'menu' ? null : choose('format_visibility','Show format bar',
          [['always','Always'], ['keyboard','When the message field has focus'], ['typing','From the first character'],
            ['selection','Only when selecting text']], 'selection')),
      group('colors','Colores de interfaz y mensajes',
        color('title_color','Color de títulos','--strong'), color('secondary_color','Color secundario','--muted'),
        color('panel_color','Color de paneles','--panel'),
        color('missed_call_color','Missed call color','--danger'),
        color('badge_color','Color de contadores','--text'), color('control_color','Color de controles','--text'),
        color('incoming_text_color','Texto de mensajes recibidos','--bubble-in-ink'),
        color('outgoing_text_color','Texto de mensajes enviados','--bubble-out-ink'),
        color('incoming_metadata_color','Metadatos de mensajes recibidos','--muted'),
        color('outgoing_metadata_color','Metadatos de mensajes enviados','--muted'),
        h('p', {class:'muted small'}, t('Los fondos de las burbujas se cambian con los colores de Apariencia.'))),
      h('p', {class:'muted small'}, t('Cero mantiene el tamaño habitual. Estas opciones solo cambian el aspecto en este dispositivo.')),
      button(t('Restablecer composición'), () => saveLook({presentation:{}})));
  }
  window.tgPresentation = {apply, mount, updateTabCounter, settings, iconize, listHeader, labels};
})();
