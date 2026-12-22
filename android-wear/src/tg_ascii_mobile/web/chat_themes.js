// Telegram themes are account data. A conversation has one shared choice with two
// variants. The account-wide choices for day and night can be different themes.
window.tgChatThemes = (() => {
  const valid = value => /^#[0-9a-f]{6}$/i.test(value);
  const colors = values => Array.isArray(values) ? values.filter(valid).slice(0,4) : [];
  const mode = () => document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
  function background(theme) {
    const stops = colors(theme?.colors);
    if (!stops.length) return '';
    if (stops.length === 1) stops.push(stops[0]);
    const angle = Number(theme.rotation) || 0;
    return 'linear-gradient(' + (180 + angle) + 'deg,' + stops.join(',') + ')';
  }
  function luminance(hex) {
    const rgb = hex.slice(1).match(/../g).map(c => parseInt(c,16) / 255)
      .map(c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4);
    return .2126 * rgb[0] + .7152 * rgb[1] + .0722 * rgb[2];
  }
  function bubble(stops, accent, animated = false) {
    const light = stops.map(luminance);
    for (let i=1;i<stops.length;i++) light.push(luminance(blend(stops[i-1],stops[i],.5)));
    const lo = Math.min(...light), hi = Math.max(...light);
    const black = (lo + .05) / .05 > 1.05 / (hi + .05);
    const ink = black ? '#000000' : '#ffffff';
    let value = stops.length === 1 ? stops[0] :
      'linear-gradient(' + (animated ? 135 : 180) + 'deg,' + stops.join(',') + ')';
    // Avoid unreadable text across a dark-to-light transition. Never change the stored theme.
    const mixed = black ? lo < .175 : hi > .183;
    if (mixed && stops.length > 1) {
      const veil = black ? 'rgba(255,255,255,.46)' : 'rgba(0,0,0,.54)';
      value = 'linear-gradient(' + veil + ',' + veil + '),' + value;
    }
    const a = valid(accent) ? luminance(accent) : lo;
    const readable = valid(accent) && !mixed && (a < lo ? (lo+.05)/(a+.05) : (a+.05)/(hi+.05)) >= 4.5;
    return {value, ink, accent:readable ? accent : ink};
  }
  function customIncoming(palette) {
    if (typeof palette?.incoming_custom === 'boolean') return palette.incoming_custom;
    return colors(palette?.incoming_colors).length > 0 ||
      (valid(palette?.incoming) && !['#182533','#25354a'].includes(palette.incoming.toLowerCase()));
  }
  // Match Telegram's tinted night preset while the accent picker is being dragged.
  function tintedIncoming(accent) {
    const hex = accent.toLowerCase() === '#0088ff' ? '#2ea6ff' : accent;
    const [r,g,b] = hex.slice(1).match(/../g).map(c=>parseInt(c,16)/255);
    const high = Math.max(r,g,b), delta = high - Math.min(r,g,b);
    const hue = !delta ? 0 : high === r ? (g-b)/delta : high === g ? 2+(b-r)/delta : 4+(r-g)/delta;
    const h = Math.min(6,(hue < 0 ? hue + 6 : hue) * 1.024);
    const s = high ? delta/high * .585 : 0, v = Math.max(.18, high) * .25;
    return '#' + [5,3,1].map(n=>{
      const k = (n+h)%6, channel = v * (1-s*Math.max(0,Math.min(k,4-k,1)));
      return Math.round(channel*255).toString(16).padStart(2,'0');
    }).join('');
  }
  // Resolve only the painted colour. The user's stored stops remain untouched.
  function adaptiveStyle(peer, palette, slot, theme) {
    if (!adaptiveIncoming(peer,theme,slot)) return null;
    const source = incomingChoice('incoming_source', peer, theme, slot);
    if (source === 'telegraph') return null;
    if (source !== 'telegram') {
      const gradient = state.settings?.color_gradients?.[slot]?.bubble_in;
      if (gradient && [gradient.start,gradient.end,gradient.ink].every(valid)) {
        return {value:'linear-gradient(135deg, ' + gradient.start + ', ' + gradient.end + ')', ink:gradient.ink, accent:gradient.ink};
      }
      if (customIncoming(palette)) return null;
      const manual = state.settings?.bubble_in_color;
      if (valid(manual)) return bubble([manual], palette?.accent);
    }
    const tinted = palette?.incoming_tinted ?? (valid(palette?.incoming) && palette.incoming.toLowerCase() === '#25354a');
    const official = valid(palette?.incoming_telegram) ? palette.incoming_telegram :
      tinted && valid(palette?.accent) ? tintedIncoming(palette.accent) : '#1d1d1d';
    return {...bubble([official], palette?.accent), official};
  }
  function paint(node, peer) {
    const themes = state.appearance?.chat_themes;
    const palette = themes?.[String(peer)]?.[mode()] || themes?.all?.[mode()];
    const incoming = state.settings?.bubbles !== false && adaptiveStyle(peer,palette,mode());
    if (!palette && !incoming && !node.hasAttribute('data-chat-theme') && !node.hasAttribute('data-theme-in')) return;
    const root = document.documentElement;
    const effect = (key, value) => value ? node.style.setProperty(key, value) : node.style.removeProperty(key);
    node.toggleAttribute('data-chat-theme', !!palette);
    for (const key of ['text','metadata']) {
      const ink = state.appearance?.presentation?.['incoming_' + key + '_color'];
      let replacement = '';
      if (incoming?.official && valid(ink)) {
        const a = luminance(ink), b = luminance(incoming.official);
        if ((Math.max(a,b)+.05) / (Math.min(a,b)+.05) < 4.5) replacement = incoming.ink;
      }
      effect('--ui-incoming-' + key, replacement);
    }
    const custom = root.hasAttribute('data-accent-gradient');
    const accent = !custom && valid(palette?.accent) ? palette.accent : '';
    effect('--accent', accent);
    const accents=colors(palette?.accent_colors);
    effect('--chat-accent-fill',!custom && accents.length>1 ? 'linear-gradient(120deg,'+accents.join(',')+')' : '');
    effect('--strong', accent);
    const animated = palette?.animated && !state.settings?.reduce_animations;
    for (const [direction, stops, accent] of [['in', colors(palette?.incoming_colors || [palette?.incoming]), palette?.accent],
                                            ['out', colors(palette?.outgoing), palette?.outbox]]) {
      const prefix = 'bubble-' + direction;
      // As on native, only a deliberate local gradient takes precedence over a Telegram palette.
      const style = direction === 'in' && incoming ? incoming :
        stops.length && !root.hasAttribute('data-' + prefix + '-gradient') ? bubble(stops, accent, animated) : null;
      node.toggleAttribute('data-theme-' + direction, !!style);
      if (direction === 'out') node.toggleAttribute('data-moving-bubbles', !!style && !!animated && stops.length > 1);
      effect('--' + prefix, style?.value);
      effect('--' + prefix + '-ink', style?.ink);
      effect('--' + prefix + '-accent', style?.accent);
    }
  }

  function open(chat) {
    if (chat && (chat.kind === 'secret' || chat.self || !Number.isSafeInteger(chat.id))) return;
    const target = chat ? String(chat.id) : 'all', general = !chat;
    const title = t('Telegram chat themes');
    const editor = tgAccountOptions.editor('chat_themes', title);
    if (!editor) return;
    const {owner:account, revision, reads, active, run, show, ask, item, choice} = editor;
    let slot = mode(), list = [], gallery;
    const installed = () => state.appearance?.chat_themes?.[target];
    const current = () => installed()?.[slot]?.id || installed()?.id || '';
    const read = theme_id => api('chat_themes', {account, target, theme_id}, reads.signal);
    function done(look) {
      closeSheet();
      updateWallpapers(look, revision);
      toast(t('Saved.'));
    }
    function apply(id, back) {
      const submit = () => run(() => api('apply_chat_theme', {account,target,theme_id:id,dark:slot === 'dark'}), done);
      if (general) submit();
      else ask(chat.name + ' · ' + t('Visible to everyone in this chat.'), submit, back);
    }
    const themeTitle = row => row ? [...new Set([row.emoticon,row.name].filter(Boolean))].join(' ') : t('Default');
    function adaptation(row, box, surface) {
      box.updateIncoming?.(row || {});
      paintIncomingField(box, adaptiveIncoming(target, row || {}, slot), surface || {background:box.style.backgroundImage});
    }
    function preview(palette, large = false) {
      const box = h('div', {class:'theme-sample' + (large ? ' large' : ''), 'aria-hidden':'true'});
      box.style.backgroundImage = background(palette);
      for (const [stops, accent, label] of [[colors(palette?.incoming_colors || [palette?.incoming]),palette?.accent,t('Reply to your message')],
                                           [colors(palette?.outgoing),palette?.outbox,t('Messages')]]) {
        const sample = h('span', {}, large ? label : '');
        const base = stops.length ? bubble(stops, accent) : null;
        const fill = style => {
          sample.style.background = style?.value || '';
          sample.style.color = style?.ink || '';
          sample.style.borderInlineStartColor = style?.accent || '';
        };
        fill(base);
        if (large && !box.firstChild) box.updateIncoming = theme => fill(adaptiveStyle(target,palette,slot,theme) || base);
        box.append(sample);
      }
      return box;
    }
    function variant(switchTo) {
      return choice(t('Preview'), [['light',t('Light')],['dark',t('Dark')]], slot, el => {
        slot = el.value;
        switchTo();
      })[0];
    }
    function catalog() {
      const saved = general ? list.filter(theme => theme.saved) : [];
      const shared = list.filter(theme => (!general || !theme.saved) && theme[slot]);
      const grid = entries => h('div', {class:'theme-grid'}, entries.map(theme => {
        const selected = (theme?.id || '') === current();
        const label = themeTitle(theme);
        return h('button', {class:'btn', 'aria-label':label, 'aria-pressed':String(selected), onclick:() => select(theme)},
          preview(theme?.[slot] || theme?.[slot === 'dark' ? 'light' : 'dark']),
          h('span', {}, (selected ? '✓ ' : '') + (theme?.document ? '☁ ↓ ' : '') + label));
      }));
      show(title, [variant(catalog), general ? button(t('New theme'), () => edit(null)) :
        h('p', {class:'muted'}, chat.name + ' · ' + t('Visible to everyone in this chat.')),
        saved.length && h('h4', {}, t('My themes')), saved.length && grid(saved),
        saved.length && h('h4', {}, title), grid([null,...shared])]);
    }
    function select(row) {
      if (row?.document) {
        run(() => read(row.id).then(result => {
          const resolved = result.find(theme => theme.id === row.id && !theme.document);
          if (!resolved) throw new Error(t('Error'));
          return resolved;
        }), resolved => {
          list = list.map(theme => theme.id === resolved.id ? resolved : theme);
          select(resolved);
        });
        return;
      }
      if (row && !row[slot]) slot = slot === 'dark' ? 'light' : 'dark';
      function detail() {
        const link = /^https:\/\/t\.me\/addtheme\/[a-zA-Z0-9_-]+$/.test(row?.link || '') ? row.link : null;
        const palette = row?.[slot], id = palette?.id || row?.id;
        const box = preview(palette, true);
        const file = palette?.file || (id && id === current() && installed()?.[slot]?.file);
        const surface = file && wallpaperSurface(file);
        if (surface) box.style.backgroundImage = surface.background;
        const update = () => adaptation(row, box, surface);
        show(themeTitle(row), [
          variant(detail), box,
          id && palette && adaptiveIncomingControl('theme', id, update),
          !general && h('p', {class:'muted'}, t('Visible to everyone in this chat.')),
          (!row || row[slot]) && button(t('Apply'), () => apply(row?.id || '', detail), 'primary'),
          general && row && button(t(row.creator ? 'Edit theme' : 'Edit a copy'), () => edit(row)),
          general && link && button(t('Share'), async () => {
            try { if (navigator.share) await navigator.share({url:link}); else await copy(link); }
            catch (err) { if (active() && err.name !== 'AbortError') await copy(link); }
          })
        ], catalog);
        update();
      }
      detail();
    }

    async function patterns() {
      if (!gallery) gallery = (await api('wallpaper_gallery', {account}, reads.signal)).filter(item => item.has_file || item.pattern);
      return gallery;
    }
    function edit(row) {
      const dark = slot === 'dark', original = row?.[slot], source = original || row?.[dark ? 'light' : 'dark'];
      const initialColors = colors(source?.colors);
      const initialOutgoing = colors(source?.outgoing);
      const draft = {
        incoming_tinted:source?.incoming_tinted,
        accent:source?.accent || (dark ? '#78bdff' : '#1884cb'),
        outbox:source?.outbox || (dark ? '#dfedff' : '#166141'),
        incoming:original?.incoming || (dark ? '#182533' : '#ffffff'),
        outgoing:initialOutgoing.length ? initialOutgoing : (dark ? ['#4057ad','#754abb'] : ['#95e19d','#a9e3ca']),
        colors:initialColors.length ? initialColors : (dark ? ['#18293e','#353150'] : ['#b6d59f','#e7e5b7']),
        rotation:source?.rotation || 0, intensity:source?.intensity ?? (dark ? -50 : 50),
        pattern:source?.pattern || '', photo:source?.photo || '', animated:!!source?.animated,
        incoming_colors:colors(source?.incoming_colors || [source?.incoming || (dark?'#182533':'#ffffff')]),
        accent_colors:colors(source?.accent_colors || [source?.accent || (dark?'#78bdff':'#1884cb')])
      };
      const before = draft.colors.slice();
      const beforeIncoming = draft.incoming_colors.join();
      const name = h('input', {type:'text', maxlength:128, required:true, value:row?.name || ''});
      name.oninput = () => name.setCustomValidity('');
      const canvas = h('div', {});
      let renderedSurface;
      function rendered(file) {
        renderedSurface = wallpaperSurface(file,true);
        canvas.firstChild.style.backgroundImage = renderedSurface.background;
        adaptation(row, canvas.firstChild, renderedSurface);
      }
      const angle = h('input', {type:'range', min:0, max:315, step:45, value:draft.rotation});
      const strength = h('input', {type:'range', min:0, max:100, step:1, value:Math.abs(draft.intensity)});
      const [silhouetteRow, silhouettes] = check(t('Colored silhouettes'), draft.intensity < 0);
      const [animatedRow, animated] = check(t('Animated'), draft.animated);
      const patternRow = h('div', {class:'theme-pattern'});
      const [motionRow,motion]=check(t('Motion'),!!source?.motion);
      const [blurRow,blur]=check(t('Blur'),!!source?.blur);
      const dim=h('input',{type:'range',min:0,max:100,value:draft.photo?Math.max(0,draft.intensity):0});
      const photoRow=h('div',{class:'theme-pattern'});
      const photoControls=()=>{
        photoRow.replaceChildren(button(t('Image')+(draft.photo?' ✓':''),()=>run(patterns,list=>{
          const photos=list.filter(x=>x.has_file&&!x.pattern);
          const [choose]=choice(t('Image'),[['',t('Remove')],...photos.map(x=>[x.id,x.name])],draft.photo,el=>{
            draft.photo=el.value;
            if(draft.photo) draft.pattern='';
            drawPattern();photoControls();sample();
          });
          photoRow.replaceChildren(choose);
        })));
        if(draft.photo)photoRow.append(blurRow,labelled(t('Dimming'),dim),button(t('Preview'),()=>{
          run(async()=>{await patterns();if(active())return api('apply_chat_wallpaper',{account,target,source:'gallery',
            catalog_id:draft.photo,preview:true,options:{blur:blur.checked,motion:motion.checked,dimming:Number(dim.value)}},reads.signal);
          },result=>{if(result?.file)rendered(result.file);});
        }));
      };
      const reduced = () => state.settings?.reduce_animations || matchMedia('(prefers-reduced-motion: reduce)').matches;
      const play = button(t('Play gradient'), () => {
        if (reduced() || draft.colors.length < 2) return;
        const box = canvas.firstChild;
        if (!box || box.querySelector('.theme-motion')) return;
        const overlay = h('div', {class:'theme-motion', 'aria-hidden':'true'});
        overlay.style.backgroundImage = background(draft);
        box.append(overlay);
        const turn = overlay.animate([{transform:'rotate(0)',opacity:0},{opacity:1,offset:.12},
          {opacity:1,offset:.88},{transform:'rotate(360deg)',opacity:0}], {duration:1800,easing:'ease-in-out'});
        turn.onfinish = turn.oncancel = () => overlay.remove();
      });
      const sample = () => {
        play.disabled = draft.colors.length < 2 || reduced() || !Element.prototype.animate;
        animated.disabled = draft.outgoing.length < 2;
        draft.accent=draft.accent_colors[0];
        draft.incoming_telegram = source?.accent === draft.accent ? source?.incoming_telegram : undefined;
        draft.incoming_custom = customIncoming(source) || draft.incoming_colors.join() !== beforeIncoming;
        canvas.replaceChildren(preview(draft,true));
        renderedSurface = undefined;
        adaptation(row, canvas.firstChild);
      };
      angle.oninput = () => { draft.rotation = Number(angle.value); sample(); };
      silhouettes.onchange = () => {
        if (!Number(strength.value)) strength.value = '50';
        strength.oninput();
      };
      strength.oninput = () => { draft.intensity = Number(strength.value) * (silhouettes.checked ? -1 : 1); sample(); };
      const color = (label, value, update) => h('input', {type:'color', value, 'aria-label':label,
        oninput:e => { update(e.target.value); sample(); }});
      function stops(key, label) {
        const group = h('div', {class:'theme-stops'});
        const values = draft[key];
        function draw() {
          group.replaceChildren();
          values.forEach((value,i) => {
            const tag = key==='accent_colors' && i===0 ? t('Accent') : label + ' ' + (i+1);
            group.append(h('div', {}, color(tag, value, next => {values[i] = next;}),
              values.length > 1 && h('button', {class:'btn', 'aria-label':t('Remove') + ' · ' + tag,
                onclick:() => {values.splice(i,1); draw();}}, '−')));
          });
          if (values.length < 4) group.append(h('button', {class:'btn', 'aria-label':t('Add') + ' · ' + label,
            onclick:() => {values.push(['#41a7e8','#9658d7','#f79a78','#83caa2'][values.length]);draw();}}, '+'));
          sample();
        }
        draw();
        return h('div', {}, h('h4', {}, label),group);
      }
      function drawPattern() {
        patternRow.replaceChildren(button(t('Pattern') + (draft.pattern ? ' ✓' : ''), () =>
          run(patterns, list => {
            const options = [['',t('Remove')], ...list.filter(p=>p.pattern).map(p => [p.id,p.name])];
            if (draft.pattern && !list.some(p => p.id === draft.pattern)) options.push([draft.pattern, draft.pattern]);
            const [picker] = choice(t('Pattern'), options, draft.pattern, el => {
              draft.pattern = el.value;
              if(draft.pattern) {draft.photo='';photoControls();}
              if (draft.pattern && !draft.intensity) {
                strength.value = '50'; silhouettes.checked = dark; strength.oninput();
              }
              drawPattern(); sample();
            });
            patternRow.replaceChildren(list.length ? picker : h('p', {class:'muted'}, t('No backgrounds available')));
            if (draft.pattern) patternControls();
          })));
        if (draft.pattern) patternControls();
      }
      function patternControls() {
        patternRow.append(silhouetteRow, labelled(t('Intensity'), strength), button(t('Preview'), () => {
          run(async () => {
            await patterns();
            if (!active()) return;
            return api('apply_chat_wallpaper', {account,target,source:'gallery',catalog_id:draft.pattern,preview:true,
              options:{colors:draft.colors,rotation:draft.rotation,intensity:draft.intensity}}, reads.signal);
          }, result => {
            if (result?.file) rendered(result.file);
          });
        }));
      }
      function save() {
        if (!name.value.trim()) name.setCustomValidity(t('Theme name'));
        if (!name.reportValidity()) return;
        const keep = !!original && before.join() === draft.colors.join() && original.rotation === draft.rotation &&
          !!original.motion===motion.checked && !!original.blur===blur.checked && (original.photo||'')===draft.photo &&
          original.intensity === (draft.photo?Number(dim.value):draft.intensity) && original.pattern === draft.pattern.split('-d')[0];
        const settings = {keep_background:keep, colors:draft.colors, rotation:draft.rotation,
          intensity:draft.photo?Number(dim.value):draft.intensity, pattern:draft.pattern,photo:draft.photo, outgoing:draft.outgoing,
          motion:motion.checked,blur:blur.checked,accent_colors:draft.accent_colors,
          ...(draft.incoming_custom ? {incoming_colors:draft.incoming_colors} : {}),
          accent:draft.accent, outbox:draft.outbox, animated:animated.checked && draft.outgoing.length > 1,
          source_id:row && !row.creator ? row.id : ''};
        run(async () => {
          if (!keep && (draft.pattern || draft.photo)) await patterns();
          if (!active()) return;
          return api('save_chat_theme', {account,theme_id:row?.creator ? row.id : '',name:name.value.trim(),dark,settings});
        }, done);
      }
      drawPattern();photoControls();
      show(t(!row ? 'New theme' : row.creator ? 'Edit theme' : 'Edit a copy'), [
        h('div', {class:'muted'}, t(dark ? 'Dark' : 'Light')), labelled(t('Theme name'), name), canvas,
        stops('colors', t('Background')), labelled(t('Rotation'), angle), play, patternRow,photoRow,motionRow,
        h('div', {class:'theme-stops'}, stops('accent_colors',t('Accent colors')+' · '+t('Only on this device')),
          labelled(t('Messages'),color(t('Messages'),draft.outbox,c => {draft.outbox=c;}))),
        stops('incoming_colors',t('Incoming messages')+' · '+t('Only on this device')),
        row?.creator && adaptiveIncomingControl('theme', original?.id || row.id,
          () => adaptation(row, canvas.firstChild, renderedSurface)),
        stops('outgoing', t('Messages')), animatedRow, button(t('Save to Telegram'), save, 'primary')
      ], catalog);
    }

    function start() {
      show(title, [h('div', {class:'empty spinner', role:'status'}, t('Cargando...'))]);
      run(() => read(), rows => { list = rows; catalog(); }, () => show(title, [button(t('Reintentar'), start)]));
    }
    start();
  }
  return {open, paint, background};
})();
