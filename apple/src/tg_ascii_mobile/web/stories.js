// Stories (3.5 build 11). Active stories are fetched only when the section is opened. Accounts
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
  try { feed.groups = await api('stories', { account: state.account, hidden }); }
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
      refreshStories(state.storyFeed?.hidden || false);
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
      if (!current() || !media.isConnected || seen.has(identity)) return;
      seen.add(identity);
      if (!group.own && story.id > group.read_max) {
        group.read_max = story.id;
        group.unread = group.stories.some(item => item.id > story.id);
      }
      if (!video) schedule(STORY_PHOTO_SECONDS);
      attempt(() => api('story_read', {account, peer: group.peer, id: story.id}));
    };
    const media = video ? h('video', { src: url, controls: true, playsinline: true, autoplay: true, onplaying: read,
      onended: () => !paused && move(1) })
      : h('img', { src: url, alt: story.caption || group.name, onload: read });
    release = () => {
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
          group.stories.splice(group.stories.indexOf(story), 1);
          if (!group.stories.length || !current()) { layer.close(); refreshStories(); }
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
        toast(t('Story published.'));
        if (state.view === 'stories') refreshStories();
      }
      return panel === currentSheetPanel;
    });
    panel = currentSheetPanel;
    panel.onDismiss = () => { if (!submitting) api('discard_files', {keys: [file.key]}).catch(() => {}); };
  }});
}
