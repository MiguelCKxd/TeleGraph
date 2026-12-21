// Stories (3.5 build 11). The chat list shares the active story metadata. Accounts
// are grouped with what is new first, as Telegram shows them; every action Telegram allows on a
// story (reactions, reply, share, link, hide, report, and on your own: viewers, profile, delete)
// is in the viewer.
const STORY_REACTIONS = ['❤️', '👍', '🔥', '😂', '😮', '😢', '👏', '🎉'];
const STORY_PHOTO_SECONDS = 6;

function openStories() {
  go('stories');
  refreshStories();
}

async function refreshStories(hidden = state.storyFeed?.hidden || false) {
  const revision = state.accountRevision;
  const feed = state.storyFeed = { revision, hidden, groups: null };
  render();
  try { feed.groups = hidden ? await api('stories', { account: state.account, hidden }) : await chatStories.request(); }
  catch (error) { feed.error = error.message; }
  if (state.view === 'stories' && state.storyFeed === feed && state.accountRevision === revision) render();
}

function storyAgo(timestamp) {
  if (!timestamp) return '';
  const minutes = Math.max(0, Math.floor((Date.now() / 1000 - timestamp) / 60));
  if (minutes < 1) return t('just now');
  if (minutes < 60) return t('{count} min ago').replace('{count}', minutes);
  return t('{count} h ago').replace('{count}', Math.floor(minutes / 60));
}

function storyCount(count) {
  return count === 1 ? t('1 story') : t('{count} stories').replace('{count}', count);
}

function storyGroupRow(feed, index) {
  const group = feed.groups[index];
  const newest = Math.max(...group.stories.map(story => story.date || 0));
  const unseen = group.own ? 0 : group.stories.filter(story => story.id > group.read_max).length;
  const ring = h('span', { class: 'story-ring' + (group.unread ? ' unread' : ''), 'aria-hidden': 'true' },
    avatar(group.peer, group.name));
  const subtitle = [storyCount(group.stories.length), storyAgo(newest)];
  if (unseen) subtitle.unshift(unseen === 1 ? t('1 new') : t('{count} new').replace('{count}', unseen));
  const reacted = group.stories.find(story => story.reaction)?.reaction;
  const row = h('button', { class: 'row story-row' + (group.unread ? ' unread' : ''),
    'aria-label': (group.own ? t('Your stories') : group.name) + ', ' + subtitle.join(', '),
    onclick: () => storyViewer(feed.groups, index) },
    ring, h('div', { class: 'body' },
      h('div', { class: 'name' }, group.own ? t('Your stories') : group.name, reacted ? h('span', { class: 'story-reacted' }, ' ' + reacted) : null),
      h('div', { class: 'preview' }, subtitle.filter(Boolean).join(' · '))));
  const more = group.own ? null : h('button', { class: 'btn story-more', 'aria-label': t('More'),
    onclick: (event) => { event.stopPropagation(); storyGroupActions(group); } }, '⋯');
  return h('div', { class: 'story-line' }, row, more);
}

function storiesView() {
  const feed = state.storyFeed?.revision === state.accountRevision ? state.storyFeed : null;
  const list = h('div', { class: 'scroll stories' });
  if (feed?.error) list.append(h('div', { class: 'empty error' }, feed.error), button(t('Reintentar'), () => refreshStories(feed.hidden)));
  else if (!feed?.groups) list.append(h('div', { class: 'empty spinner' }, t('Cargando...')));
  else if (!feed.groups.length) list.append(h('div', { class: 'empty' }, feed.hidden ? t('No hidden stories.') : t('No active stories.')));
  else {
    let heading = null;
    feed.groups.forEach((group, index) => {
      const section = group.own ? 'own' : feed.hidden ? 'hidden' : group.unread ? 'new' : 'seen';
      if (section !== heading && section !== 'own') {
        heading = section;
        list.append(h('div', { class: 'section-title' },
          t(section === 'new' ? 'New' : section === 'seen' ? 'Seen' : 'Hidden stories')));
      } else heading = section;
      list.append(storyGroupRow(feed, index));
    });
  }
  const hidden = !!feed?.hidden;
  const toggle = button(hidden ? t('Stories') : t('Hidden stories'), () => refreshStories(!hidden));
  toggle.setAttribute('aria-pressed', String(hidden));
  return [h('div', { class: 'bar' }, backButton(), h('div', { class: 'title' }, hidden ? t('Hidden stories') : t('Stories')),
    button('↻', () => refreshStories(hidden))),
    h('div', { class: 'story-tools' }, button(t('Publish story'), composeStory, 'primary'), toggle), list];
}

function storyGroupActions(group) {
  const account = state.account, revision = state.accountRevision;
  const items = [[t('Open chat'), () => openChat(group.peer, true, { id: group.peer, name: group.name, kind: group.kind })]];
  items.push([group.hidden ? t('Show stories') : t('Hide stories'), () => {
    const run = () => attempt(() => api('story_hide', { account, peer: group.peer, hidden: !group.hidden }), () => {
      if (revision !== state.accountRevision) return;
      toast(group.hidden ? t('Stories shown again.') : t('Stories hidden.'));
      chatStories.invalidate();
      if (state.view === 'stories') refreshStories(state.storyFeed?.hidden || false);
    });
    if (group.hidden) run();
    else confirmThen(t('Hide stories from {name}? You can see them again under Hidden stories.').replace('{name}', group.name), run, '');
  }]);
  sheet(group.name, items);
}

function storyViewer(groups, groupIndex, storyIndex = null) {
  const account = state.account, revision = state.accountRevision;
  const layer = mediaDialog(t('Story'));
  layer.classList.add('story-viewer');
  const seen = new Set();
  let release = () => {}, timer = null, paused = false;
  const current = () => layer.open && !state.locked && revision === state.accountRevision && state.account === account;
  layer.addEventListener('close', () => { clearTimeout(timer); release(); if (state.view === 'stories' && seen.size) render(); }, {once: true});
  let group = groups[groupIndex];
  // Start at the first story not seen yet, as Telegram does.
  let index = storyIndex ?? Math.max(0, group.own ? 0 : group.stories.findIndex(story => story.id > group.read_max));

  function move(step) {
    clearTimeout(timer);
    index += step;
    if (index >= group.stories.length) {
      if (groupIndex + 1 >= groups.length) { layer.close(); return; }
      group = groups[++groupIndex]; index = 0;
    } else if (index < 0) {
      if (groupIndex === 0) { index = 0; return; }
      group = groups[--groupIndex]; index = group.stories.length - 1;
    }
    show();
  }
  function schedule(seconds) {
    clearTimeout(timer);
    if (!paused) timer = setTimeout(() => current() && move(1), seconds * 1000);
  }
  function show() {
    release();
    if (!current()) { layer.close(); return; }
    const story = group.stories[index];
    const identity = group.peer + '/' + story.id;
    const video = story.kind === 'video';
    const url = '/story?' + resourceAuth() + '&' + new URLSearchParams({ account, peer: group.peer, id: story.id, view: crypto.getRandomValues(new Uint32Array(4)).join('-') });
    const read = () => {
      if (!current() || !media.isConnected) return;
      if (document.hidden) {
        document.addEventListener('visibilitychange', read, {once:true});
        return;
      }
      if (!video) schedule(STORY_PHOTO_SECONDS);
      if (group.own || seen.has(identity)) return;
      seen.add(identity);
      const viewed = group;
      attempt(() => api('story_read', {account, peer:viewed.peer, id:story.id}), result => {
        if (result === false || state.locked || account !== state.account || revision !== state.accountRevision) return;
        viewed.read_max = Math.max(viewed.read_max || 0, story.id);
        viewed.unread = viewed.stories.some(item => item.id > viewed.read_max);
        chatStories.seen(viewed.peer, story.id);
        if (!layer.open && state.view === 'stories') render();
      });
    };
    const media = video ? h('video', { src: url, controls: true, playsinline: true, autoplay: true, onplaying: read,
      onended: () => !paused && move(1) })
      : h('img', { src: url, alt: story.caption || group.name, onload: read });
    release = () => {
      document.removeEventListener('visibilitychange', read);
      if (video) media.pause();
      media.removeAttribute('src');
      if (video) media.load();
    };
    media.addEventListener('error', () => media.replaceWith(h('div', {class: 'error'}, t('Media unavailable.'))));
    const progress = h('div', { class: 'story-progress', 'aria-hidden': 'true' }, group.stories.map((item, at) =>
      h('span', { class: at < index ? 'done' : at === index ? 'current' : '' })));
    const stage = h('div', { class: 'stage story-stage' }, media,
      h('button', { class: 'story-tap previous', 'aria-label': t('Previous'), onclick: () => move(-1) }),
      h('button', { class: 'story-tap next', 'aria-label': t('Next'), onclick: () => move(1) }));
    const pause = button(paused ? '▶' : '❚❚', () => {
      paused = !paused;
      if (paused) { clearTimeout(timer); if (video) media.pause(); }
      else if (video) media.play().catch(() => {}); else schedule(STORY_PHOTO_SECONDS);
      pause.textContent = paused ? '▶' : '❚❚';
    });
    pause.setAttribute('aria-label', t('Pause'));
    const previous = button(t('Previous'), () => move(-1));
    const next = button(t('Next'), () => move(1));
    previous.disabled = groupIndex === 0 && index === 0;
    const details = [storyAgo(story.date), story.edited ? t('edited') : '', story.pinned ? '📌' : ''].filter(Boolean).join(' · ');
    const footer = h('div', { class: 'story-footer' });
    if (story.caption) footer.append(h('div', { class: 'story-caption', dir: 'auto' }, story.caption));
    if (group.own) {
      const stats = story.views == null ? '' : t('{count} views').replace('{count}', story.views) +
        story.reactions.slice(0, 4).map(item => '  ' + item.emoji + ' ' + item.count).join('');
      footer.append(h('div', { class: 'story-stats muted' }, stats));
    } else {
      footer.append(h('div', { class: 'story-reactions', role: 'group', 'aria-label': t('React') }, STORY_REACTIONS.map(emoji => {
        const chosen = story.reaction === emoji;
        const node = button(emoji, () => storyReact(story, group, chosen ? null : emoji, show));
        node.setAttribute('aria-pressed', String(chosen));
        node.classList.add('story-reaction');
        return node;
      })));
      if (group.kind === 'user') {
        const field = h('input', { type: 'text', maxlength: 4096, placeholder: t('Reply privately…'), autocomplete: 'off',
          onfocus: () => { paused = true; clearTimeout(timer); if (video) media.pause(); } });
        const send = () => {
          const text = field.value.trim();
          if (!text || !current()) return;
          attempt(() => api('story_reply', {account, peer: group.peer, id: story.id, text}), () => {
            if (!current()) return;
            field.value = '';
            toast(t('Reply sent.'));
          });
        };
        field.addEventListener('keydown', (event) => { if (event.key === 'Enter') { event.preventDefault(); send(); } });
        footer.append(h('div', { class: 'story-reply' }, field, button(t('Send'), send, 'primary')));
      }
    }
    const more = symbolButton('⋯', t('More'), () => {
      paused = true;
      clearTimeout(timer);
      if (video) media.pause();
      pause.textContent = '▶';
      storyActions(story, group, show, () => move(0));
    });
    const head = h('div', { class: 'bar story-head' },
      h('div', { class: 'title with-avatar' }, avatar(group.peer, group.name),
        h('div', { class: 'names' },
          h('span', { class: 'name' }, group.own ? t('Your stories') : group.name),
          details ? h('span', { class: 'sub' }, details) : null)),
      pause, more, symbolButton('×', t('Cerrar'), () => layer.close()));
    layer.replaceChildren(progress, head, stage, footer,
      h('div', { class: 'story-nav' }, previous, h('span', { class: 'muted small' }, (index + 1) + ' / ' + group.stories.length), next));
  }
  function storyActions(story, group, redraw, reload) {
    const items = [];
    if (!story.noforwards) items.push([t('Share'), () => {
      layer.close();
      chooseForwardTarget({ story: { peer: group.peer, id: story.id } });
    }]);
    if (group.own || group.username) items.push([t('Copy link'), () => attempt(() => api('story_link', {account, peer: group.peer, id: story.id}),
      (result) => current() && copy(result.link))]);
    if (group.own) {
      items.push([t('Edit story'),()=>telegramTools('story_editor',0,null,{story_id:story.id})]);
      items.push([t('Viewers'), () => storyViewers(story)]);
      items.push([story.pinned ? t('Remove from profile') : t('Keep on profile'), () => attempt(
        () => api('story_pin', {account, id: story.id, pinned: !story.pinned}), (result) => {
          story.pinned = result.pinned;
          toast(result.pinned ? t('Kept on your profile.') : t('Removed from your profile.'));
          if (current()) redraw();
        })]);
      items.push([t('Delete story'), () => confirmThen(t('Delete this story for everyone?'), () => attempt(
        () => api('story_delete', {account, id: story.id}), () => {
          toast(t('Story deleted.'));
          chatStories.invalidate();
          group.stories.splice(group.stories.indexOf(story), 1);
          if (!group.stories.length || !current()) { layer.close(); if (state.view === 'stories') refreshStories(); }
          else { index = Math.min(index, group.stories.length - 1); reload(); }
        })), 'danger']);
    } else {
      items.push([t('Open chat'), () => { layer.close(); openChat(group.peer, true, { id: group.peer, name: group.name, kind: group.kind }); }]);
      items.push([group.hidden ? t('Show stories') : t('Hide stories'), () => { layer.close(); storyGroupActions(group); }]);
      items.push([t('Report'), () => storyReport(story, group), 'danger']);
    }
    sheet(group.own ? t('Your stories') : group.name, items);
  }
  layer.addEventListener('keydown', (event) => {
    if (event.target.matches?.('input, textarea')) return;
    if (event.key === 'ArrowRight') move(1);
    else if (event.key === 'ArrowLeft') move(-1);
  });
  openMediaDialog(layer);
  show();
}

function storyReact(story, group, emoji, redraw) {
  const account = state.account, revision = state.accountRevision;
  attempt(() => api('story_react', {account, peer: group.peer, id: story.id, emoji}), (result) => {
    if (revision !== state.accountRevision) return;
    story.reaction = result.reaction;
    toast(emoji ? t('Reaction sent.') : t('Reaction removed.'));
    redraw();
  });
}

function storyViewers(story) {
  const account = state.account;
  attempt(() => api('story_viewers', {account, id: story.id}), (result) => {
    if (account !== state.account) return;
    const rows = result.rows.map(row => h('div', { class: 'row' }, avatar(row.peer, row.name),
      h('div', { class: 'body' }, h('div', { class: 'name' }, row.name), h('div', { class: 'preview' }, storyAgo(row.date))),
      row.reaction ? h('span', { class: 'story-reacted' }, row.reaction) : null));
    formSheet(t('Viewers'), [h('div', { class: 'muted' }, t('{views} views · {reactions} reactions · {forwards} shares')
      .replace('{views}', result.views).replace('{reactions}', result.reactions).replace('{forwards}', result.forwards)),
      ...(rows.length ? rows : [h('div', { class: 'empty' }, t('Nobody has seen this story yet.'))])], t('Cerrar'), () => true);
  });
}

function storyReport(story, group, option = '', message = '') {
  const account = state.account;
  attempt(() => api('story_report', {account, peer: group.peer, id: story.id, option, message}), (result) => {
    if (account !== state.account) return;
    if (result.status === 'done') toast(t('Report sent. Thank you.'));
    else if (result.status === 'choose') sheet(result.title, result.options.map(choice =>
      [choice.text, () => storyReport(story, group, choice.option)]));
    else promptThen(t('Report'), { note: t('Add a comment for Telegram') + (result.optional ? '' : ' *'), maxlength: 512 }, (text) => {
      if (!result.optional && !text.trim()) return false;
      storyReport(story, group, result.option, text);
    });
  });
}

function composeStory(camera = false) {
  const account = state.account, revision = state.accountRevision, origin = state.view;
  chooseFiles(camera === true ? 'camera' : 'media', {limit: 1, accept: 'image/jpeg,image/png,video/mp4', receive: ([file]) => {
    if (!file) return;
    if (state.accountRevision !== revision || state.view !== origin) {
      api('discard_files', {keys: [file.key]}).catch(() => {});
      return;
    }
    const caption = h('textarea', { rows: 2 });
    const audience = h('select', {}, h('option', {value: 'contacts'}, t('Contacts only')),
      h('option', {value: 'close'}, t('Close friends')), h('option', {value: 'everyone'}, t('Everyone')));
    let submitting = false, panel;
    formSheet(t('Publish story'), [h('div', {}, file.name), labelled(t('Caption'), caption),
      labelled(t('Audience'), audience), h('div', {class: 'muted'}, t('Visible for 24 hours. Telegram applies your account’s posting limits.'))],
    t('Publish story'), async () => {
      if (submitting || revision !== state.accountRevision || state.locked) return false;
      submitting = true;
      try {
        await api('publish_story', {account, key: file.key, caption: caption.value, audience: audience.value});
      } catch (error) {
        toast(error.message, 'error');
        submitting = false;
        if (!panel.isConnected) api('discard_files', {keys: [file.key]}).catch(() => {});
        return false;
      }
      if (revision === state.accountRevision && state.view === origin) {
        chatStories.invalidate();
        toast(t('Story published.'));
        if (state.view === 'stories') refreshStories();
      }
      return panel === currentSheetPanel;
    });
    panel = currentSheetPanel;
    panel.onDismiss = () => { if (!submitting) api('discard_files', {keys: [file.key]}).catch(() => {}); };
  }});
}

// The chat list and active stories share one account-bound request. It returns
// metadata only. The viewer remains the only consumer of /story and story_read.
const chatStories = (() => {
  let index;
  const allowed = () => state.account && !state.locked && state.stage === 'ready' && feature('stories');
  const current = entry => !!entry && index === entry && entry?.account === state.account &&
    entry.revision === state.accountRevision && allowed();

  function context() {
    if (!current(index)) index = {account:state.account, revision:state.accountRevision,
      groups:[], peers:new Map(), expires:0, refresh:0};
    return index;
  }

  function replace(entry, groups) {
    const now = Date.now(), peers = new Map(), active = [];
    let expires = 0;
    for (const group of groups) {
      if (!group || group.hidden || !Array.isArray(group.stories) || peers.has(group.peer)) continue;
      const stories = group.stories.filter(story => {
        if (!story.expires) return true;
        const expiry = story.expires * 1000;
        if (expiry <= now) return false;
        if (!expires || expiry < expires) expires = expiry;
        return true;
      });
      if (!stories.length) continue;
      // An older request may finish after a receipt from the open viewer.
      const read_max = Math.max(group.read_max || 0, entry.peers.get(group.peer)?.read_max || 0);
      const item = {...group, stories, read_max, unread:!group.own && stories.some(story => story.id > read_max)};
      peers.set(item.peer, item);
      active.push(item);
    }
    Object.assign(entry, {expires, groups:active, peers});
  }

  function request() {
    const entry = context();
    if (entry.pending) return entry.pending;
    entry.pending = api('stories', {account:entry.account, hidden:false}).then(groups => {
      if (!current(entry)) return [];
      replace(entry, Array.isArray(groups) ? groups : []);
      entry.refresh = Date.now() + 180000;
      return entry.groups;
    }).finally(() => {
      if (!current(entry)) return;
      entry.pending = null;
      if (entry.refresh <= Date.now()) entry.refresh = Date.now() + 45000;
      if (document.getElementById('chatlist')) queueChatList();
    });
    return entry.pending;
  }

  function snapshot(mode) {
    if (!allowed()) { index = null; return null; }
    const p = state.appearance?.presentation || {};
    if (mode === 'forward' || (p.list_avatars === false && !p.header_stories)) return null;
    const entry = context(), now = Date.now();
    if (entry.expires && now >= entry.expires) replace(entry, entry.groups);
    const visible = !document.hidden && state.connection !== 'offline' && (state.chats.length || p.header_stories);
    if (visible && now >= entry.refresh && !entry.pending) request().catch(() => {});
    const next = visible && !entry.pending ? entry.refresh : 0;
    entry.wake = next && entry.expires ? Math.min(next, entry.expires) : next || entry.expires;
    return entry;
  }

  function show(entry, peer) {
    if (!current(entry)) return;
    if (entry.expires && Date.now() >= entry.expires) { replace(entry, entry.groups); queueChatList(); }
    const i = entry.groups.findIndex(group => group.peer === peer);
    if (i !== -1) storyViewer(entry.groups, i);
  }

  function seen(peer, id) {
    if (!index || !current(index)) return;
    const group = index.peers.get(peer);
    if (!group) return;
    group.read_max = Math.max(group.read_max || 0, id);
    group.unread = group.stories.some(story => story.id > group.read_max);
    index.changed = true;
    if (document.getElementById('chatlist')) queueChatList();
  }

  function invalidate() {
    index = null;
    if (document.getElementById('chatlist')) queueChatList();
  }
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && document.getElementById('chatlist')) queueChatList();
  });

  // Keep the search, shelf, tabs and pinned rows in one scrolling surface. The
  // miniature button also works with a mouse or keyboard and stays in the title.
  function install(scroll, title) {
    const strip = h('div', {class:'chat-story-strip chat-list-header', id:'chat-story-strip',
      'aria-label':t('Stories'), 'aria-hidden':'true', role:'group'});
    const toggle = h('button', {class:'story-stack', type:'button', 'aria-controls':strip.id,
      'aria-label':t('Stories'), 'aria-expanded':'false', onclick:() => expand(!expanded || scroll.scrollTop > strip.offsetHeight)});
    scroll.prepend(strip);
    let entry, expanded = false, rendered, previous, origin;
    const face = (group, small) => h('span', {class:'story-ring' + (group.unread ? ' unread' : '')},
      avatar(group.peer, group.name, small ? 'small' : 'big', group.own ? state.account : null));
    const fill = () => {
      if (rendered === entry.groups) return;
      rendered = entry.groups;
      const left = strip.scrollLeft;
      strip.replaceChildren(...entry.groups.map(group => {
        const name = group.own ? t('Your stories') : group.name;
        return h('button', {class:'chat-story-item', type:'button',
          'aria-label':[name, storyCount(group.stories.length), group.unread ? t('New') : t('Seen')].join(', '),
          onclick:() => show(entry, group.peer)}, face(group, false), h('span',{dir:'auto'}, name));
      }));
      strip.scrollLeft = left;
      watchImages(strip);
    };
    function expand(on) {
      if (on && (!entry || !current(entry) || !entry.groups.length || !toggle.isConnected)) return;
      if (on) { fill(); scroll.scrollTop = 0; }
      expanded = on;
      strip.classList.toggle('expanded', on);
      strip.setAttribute('aria-hidden', String(!on));
      toggle.setAttribute('aria-expanded', String(on));
      for (const child of strip.children) child.tabIndex = on ? 0 : -1;
    }
    const begin = point => {
      origin = scroll.scrollTop <= 0 && toggle.isConnected ? {x:point.clientX, y:point.clientY} : null;
    };
    const drag = point => {
      if (!origin) return;
      const dy = point.clientY - origin.y;
      if (Math.abs(point.clientX - origin.x) > 24 || dy < -8) origin = null;
      else if (dy > 46) { origin = null; if (!expanded) expand(true); }
    };
    scroll.addEventListener('touchstart', event => {
      if (event.touches.length === 1) begin(event.touches[0]); else origin = null;
    }, {passive:true});
    scroll.addEventListener('touchmove', event => {
      if (event.touches.length === 1) drag(event.touches[0]); else origin = null;
    }, {passive:true});
    scroll.addEventListener('wheel', event => {
      if (!expanded && scroll.scrollTop <= 0 && event.deltaY < -12 && !event.ctrlKey) expand(true);
    }, {passive:true});
    scroll.addEventListener('scroll', () => {
      if (!expanded || !strip.offsetHeight || scroll.scrollTop < strip.offsetHeight) return;
      // The strip has scrolled out completely. Collapse it offscreen without
      // changing the position of the first row or the sticky folder buttons.
      const offset = scroll.scrollTop - strip.offsetHeight;
      strip.classList.add('instant');
      expand(false);
      // A same-frame class toggle can otherwise animate from the old height.
      scroll.scrollTop = offset;
      requestAnimationFrame(() => strip.classList.remove('instant'));
    }, {passive:true});
    strip.addEventListener('keydown', event => {
      if (event.key === 'Escape') { expand(false); toggle.focus({preventScroll:true}); }
    });
    const observer = new ResizeObserver(items => {
      for (const item of items) {
        if (item.target !== title) continue;
        toggle.classList.toggle('narrow', item.contentRect.width < 136);
        toggle.classList.toggle('short', item.contentRect.width < 75);
      }
    });
    observer.observe(title);
    function draw(next) {
      entry = next;
      if (!entry?.groups.length || !state.appearance?.presentation?.header_stories || state.search.trim() || state.chatSelection) {
        if (expanded) expand(false);
        if (previous) { strip.replaceChildren(); toggle.replaceChildren(); rendered = previous = null; }
        title.classList.remove('with-story-stack');
        toggle.remove();
        return;
      }
      if (!toggle.isConnected) { title.classList.add('with-story-stack'); title.prepend(toggle); }
      if (previous === entry.groups && !entry.changed) return;
      previous = entry.groups;
      entry.changed = false;
      toggle.replaceChildren(...entry.groups.slice(0,3).map(group => face(group, true)));
      watchImages(toggle);
      rendered = null;
      if (expanded) fill();
    }
    return {strip, draw};
  }
  return {install, snapshot, show, seen, invalidate, request};
})();
