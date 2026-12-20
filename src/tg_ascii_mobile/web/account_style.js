// Self profile and Telegram peer colours. Drafts are local to the dialog.
// The bridge validates the account again for every write, including avatar uploads.
window.tgAccountStyle = (() => {
  function paint(colors) {
    const valid = (colors || []).filter(hex => /^#[0-9a-f]{6}$/i.test(hex)).slice(0, 4);
    return valid.length > 1 ? 'linear-gradient(135deg,' + valid.join(',') + ')' : valid[0] || 'transparent';
  }
  function swatches(options, selected, title, apply) {
    return h('div', {class:'swatches'}, options.map(({id, colors}) => {
      const current = id === selected;
      const label = title + ' · ' + (colors?.join(' ') || id);
      return h('button', {class:'swatch' + (current ? ' on' : ''), 'aria-label':label, title:label,
        'aria-pressed':String(current), style:'background:' + paint(colors), onclick:() => apply(id)}, current ? '✓' : '');
    }));
  }
  function open(mode = 'profile', seed = {}) {
    const title = mode === 'style' ? t('Diseño del perfil') : t('Edit profile');
    const controller = tgAccountOptions.editor('account_details', title);
    if (!controller) return;
    const {owner, revision, reads, active, run, show, ask, item, choice} = controller;
    const current = () => state.account === owner && state.accountRevision === revision && !state.locked && state.stage === 'ready';
    const cache = new Map();
    const read = method => api(method, ['premium_settings','emoji_photo_options'].includes(method) ? {} : {account:owner}, reads.signal);
    function load(method, done) {
      if (cache.has(method)) return done(cache.get(method));
      run(() => read(method), value => { cache.set(method, value); done(value); });
    }
    let me;
    function write(method, args, done = profile, failed) {
      run(() => api(method, {...args, account:owner}), saved => {
        me = saved;
        if (method === 'set_style') seed.onChange?.(saved);
        toast(t('Saved.'));
        done();
      }, failed);
    }

    function profile() {
      const date = me.birthday, channel = me.personal_channel;
      const privacy = field => {
        const rule = me.privacy?.[field];
        if (!rule) return null;
        const label = t(field === 'birthday' ? 'Birthday' : 'Bio') + ' · ' + t('Privacy') +
          (rule.exceptions ? ' ' + t('(with exceptions)') : '');
        const [row] = choice(label, ['Everyone','Contacts only','Nobody'].map(name => [name,t(name)]), rule.base, input =>
          write('set_profile_privacy', {field, base:input.value}, profile, () => { input.value = rule.base; }));
        return row;
      };
      show(t('Edit profile'), [
        item(t('Change photo'), photo),
        item(t('Diseño del perfil'), styles),
        item(t('Birthday'), birthday, date ? [date.day,date.month,date.year].filter(Boolean).join('/') : '—'),
        item(t('Personal channel'), () => load('my_channels', channels), channel?.name || '—'),
        privacy('birthday'), privacy('about')
      ]);
    }

    function birthday() {
      const old = me.birthday;
      const now = new Date();
      const date = h('input', {type:'date', min:'0001-01-01', value:dateValue(old?.year || (old ? 2000 : now.getFullYear() - 20),
        old?.month || now.getMonth() + 1, old?.day || now.getDate())});
      function dateValue(y, m, d) { return [String(y).padStart(4,'0'),String(m).padStart(2,'0'),String(d).padStart(2,'0')].join('-'); }
      const [row, year] = check(t('Show the year'), !old || Boolean(old.year));
      date.max = dateValue(now.getFullYear(), now.getMonth()+1, now.getDate());
      date.required = true;
      show(t('Birthday'), [labelled(t('Birthday'), date), row,
        button(t('Save'), () => {
          if (!date.reportValidity()) return;
          const [y, month, day] = date.value.split('-').map(Number);
          write('set_birthday', {day, month, year:year.checked ? y : null});
        }, 'primary'),
        old && button(t('Remove birthday'), () => ask(t('Remove birthday'), () => write('set_birthday', {}), birthday), 'danger')
      ], profile);
    }
    function channels(list) {
      const current = me.personal_channel;
      show(t('Personal channel'), [
        !list.length && h('p', {class:'muted'}, t('You have no public channels')),
        ...list.map(c => item(c.name, () => ask(c.name, () => write('set_personal_channel', {peer:c.id}), () => channels(list)),
          c.id === current?.id ? '✓' : c.username ? '@' + c.username : '')),
        current && button(t('Remove'), () => ask(t('Remove') + ' · ' + current.name,
          () => write('set_personal_channel', {peer:null}), () => channels(list)), 'danger')
      ], profile);
    }

    function photo() {
      show(t('Change photo'), [
        button(t('Choose photo'), () => run(async () => {
          const key = await pickImage();
          if (!key) return;
          if (!active()) { discard(key); return; }
          return key;
        }, key => { if (key) preview(key); })),
        button(t('Use an emoji'), () => load('emoji_photo_emoji', emojiList)),
        button(t('Stickers'), () => picker(false)),
        me.photo && button(t('Remove photo'), () => ask(t('Remove photo'), () => write('delete_my_photo', {}), photo), 'danger')
      ], profile);
    }
    function discard(key) { api('discard_files', {keys:[key]}).catch(() => {}); }
    function preview(key) {
      const cancel = () => discard(key);
      reads.signal.addEventListener('abort', cancel, {once:true});
      const release = () => reads.signal.removeEventListener('abort', cancel);
      show(t('Profile photo'), [h('img', {class:'avatar-preview', src:stagedUrl(key), alt:t('Profile photo')}),
        button(t('Set'), () => {
          release(); // set_my_photo consumes this file, including on failure.
          write('set_my_photo', {key}, profile, photo);
        }, 'primary')
      ], () => { release(); cancel(); photo(); });
    }
    function picker(custom) {
      const resume = (doc = null) => {
        if (current()) open('profile', {me, photo:true, doc, sticker:!custom});
      };
      stickerPicker(custom, resume, false, false, () => resume());
    }
    function emojiList(docs) {
      show(t('Use an emoji'), [icons(docs, doc => emojiPreview(doc, false)),
        button(t('More emoji'), () => picker(true)), button(t('Stickers'), () => picker(false))], photo);
    }
    function emojiPreview(doc, sticker, backgrounds, index = 0) {
      if (!backgrounds) return load('emoji_photo_options', options => emojiPreview(doc, sticker, options.backgrounds));
      const canvas = h('div', {class:'avatar-preview', style:'background:' + paint(backgrounds[index])},
        customEmoji(doc.id, doc.emoji || '⭐', false));
      show(t('Profile photo'), [canvas, swatches(backgrounds.map((colors,id) => ({id, colors})), index, t('Background'),
        next => emojiPreview(doc, sticker, backgrounds, next)),
        backgrounds[index] && button(t('Set'), () => write('set_emoji_photo', {emoji:doc.id, background:backgrounds[index], sticker}), 'primary')
      ], photo);
    }
    // Only attach a small page of animated documents at once.
    function icons(docs, choose) {
      if (!docs.length) return h('p', {class:'muted'}, t('No icons available.'));
      const grid = h('div', {class:'style-icons'});
      const more = button(t('More'), next);
      let offset = 0;
      function next() {
        for (const doc of docs.slice(offset, offset + 40)) {
          grid.append(h('button', {class:'btn', 'aria-label':(doc.emoji || t('Emoji')) + ' · ' + (offset + 1),
            onclick:() => choose(doc)}, customEmoji(doc.id, doc.emoji || '⭐', false)));
          offset++;
        }
        more.hidden = offset >= docs.length;
      }
      next();
      return h('div', {}, grid, more);
    }

    function styles() {
      show(t('Diseño del perfil'), [item(t('Name color'), () => style('name_color')),
        item(t('Profile color'), () => style('profile_color'))], mode === 'profile' ? profile : null);
    }
    function style(field, preset) {
      const name = field === 'name_color', label = t(name ? 'Name color' : 'Profile color');
      const original = me[name ? 'name_style' : 'profile_style'] || {};
      let color = preset === undefined ? original.color : preset;
      let icon = preset === null ? null : original.background_emoji_id;
      let gift = preset === undefined ? original.collectible : null;
      let giftColors = original.colors;
      const iconsLabel = t(name ? 'Add icons to replies' : 'Add icons to profile');
      function draw() {
        const options = cache.get('premium_settings')[name ? 'name_colors' : 'profile_colors'] || [];
        const colors = gift ? giftColors : options.find(option => option.id === color)?.colors;
        const preview = h('div', {class:'style-preview', style:'background:' + paint(colors)},
          h('span', {}, [me.first,me.last].filter(Boolean).join(' ') || label), icon && customEmoji(icon, '⭐', false));
        const iconList = docs => show(iconsLabel, [icons(docs, doc => {
          if (gift) color = null;
          gift = null; icon = doc.id; draw();
        })], draw);
        const gifts = list => show(t('My gifts'), list.length ? list.map(g =>
          h('button', {class:'item', onclick:() => {
            gift = g.id; giftColors = g.colors; icon = g.background_emoji_id; color = null; draw();
          }}, g.emoji && customEmoji(g.emoji, '⭐', false), g.title + ' #' + g.num)) :
          [h('p', {class:'muted'}, t('No gifts with a style yet.'))], draw);
        show(label, [preview, options.length ? swatches(options, gift ? null : color, label, id => {
          if (gift) icon = null;
          color = id; gift = null; draw();
        }) : h('p', {class:'muted'}, t('No colors available.')),
        button(iconsLabel, () => load('style_icons', iconList)),
        icon && !gift && button(t('Remove icon'), () => { icon = null; draw(); }),
        button(t('Use a gift'), () => load('style_gifts', gifts)),
        button(t(name ? 'Reset name color' : 'Reset profile color'), () => { color = gift = icon = null; draw(); }),
        button(t('Apply style'), () => write('set_style', {field, collectible:gift || null,
          color:gift ? null : color ?? null, background_emoji:gift ? null : icon || null}, styles), 'primary')
        ], styles);
      }
      load('premium_settings', draw);
    }

    function start() {
      show(title, [h('div', {class:'empty spinner'}, t('Cargando...'))]);
      if (seed.photo) {
        me = seed.me;
        if (seed.doc) emojiPreview(seed.doc, seed.sticker);
        else photo();
        return;
      }
      run(() => seed.field ? Promise.all([read('account_details'),read('premium_settings')]) : read('account_details'),
        data => {
          if (seed.field) { me = data[0]; cache.set('premium_settings', data[1]); style(seed.field, seed.color); }
          else { me = data; if (mode === 'style') styles(); else profile(); }
        }, () => show(title, [button(t('Reintentar'), start)]));
    }
    start();
  }
  return {open};
})();
