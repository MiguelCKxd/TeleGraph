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
  if (group.stories.some(item=>item.kind==='live')) subtitle.unshift(t('Live'));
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
    const video = story.kind === 'video', live = story.kind === 'live';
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
    const media = live ? h('div',{class:'story-live-banner'},t('Live')) : video ? h('video', { src: url, controls: true, playsinline: true, autoplay: true, onplaying: read,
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
    if (live) {
      const owner = group.peer;
      footer.append(button(t('Join call'),async e=>{
        const target=e.currentTarget;
        if (!current() || target.disabled) return;
        target.disabled=true;
        const result=await attempt(()=>api('story_live',{account,action:'watch',options:{peer:owner,id:story.id}}));
        if (state.locked || account!==state.account || revision!==state.accountRevision) return;
        if (result?.group) {
          if (!current() || !target.isConnected || group.peer!==owner || group.stories[index]!==story) {
            if (result.group.token && result.group.view_only) {
              await attempt(()=>api('group_call_action',{action:'leave',token:result.group.token}));
            }
            return;
          }
          layer.close();
          state.groupMinimised=false;
          receiveGroupCall(result.group);
        } else target.disabled=false;
      },'primary'));
    } else if (group.own) {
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
        const peer = group.peer, id = story.id;
        let sending = false, edits = 0;
        field.oninput = () => { edits++; };
        const send = async () => {
          const value = field.value, text = value.trim(), revision = edits;
          if (!text || sending || !current() || field.isConnected === false) return;
          sending = true;
          try {
            await api('story_reply', {account, peer, id, text});
            if (!current() || field.isConnected === false) return;
            if (edits === revision && field.value === value) field.value = '';
            toast(t('Reply sent.'));
          } catch (error) {
            if (current() && field.isConnected !== false) toast(error.message, 'error');
          } finally { sending = false; }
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
    const author = group;
    const profile = !!state.appearance?.presentation?.story_open_profile;
    const action = author.own ? {} : {
      type: 'button', 'aria-label': author.name + ' · ' + (profile ? t('Contact card') : t('Open chat')),
      onclick: () => {
        if (!current() || group !== author || group.stories[index] !== story) return;
        const chat = {id:author.peer, name:author.name, kind:author.kind};
        layer.close();
        if (profile) openProfile(chat);
        else openChat(chat.id, true, chat);
      }
    };
    const head = h('div', { class: 'bar story-head' },
      h(author.own ? 'div' : 'button', {class:'title with-avatar story-author', ...action},
        avatar(author.peer, author.name), h('span', {class:'names'},
          h('span', {class:'name'}, author.own ? t('Your stories') : author.name),
          details ? h('span', {class:'sub'}, details) : null)),
      live ? null : pause, live ? null : more, symbolButton('×', t('Cerrar'), () => layer.close()));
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

// Both the shelf and the Stories tab enter here. Keep the stream handle in
// memory only; neither its key nor the unfinished audience goes into storage.
let storyBroadcast;
function composeStory() {
  const account = state.account, revision = state.accountRevision;
  if (storyBroadcast && storyBroadcast.account === account && storyBroadcast.revision === revision) {
    showStoryBroadcast(storyBroadcast); return;
  }
  storyBroadcast = null;
  const pick = (kind,accept) => chooseFiles(kind,{limit:1, accept, receive:([file]) => {
    if (!file) return;
    if (account !== state.account || revision !== state.accountRevision || state.locked) {
      api('discard_files',{keys:[file.key]}).catch(()=>{}); return;
    }
    storyComposePanel(file);
  }});
  sheet(t('Publish story'),[
    [t('Photo library'),()=>pick('gallery','image/jpeg,image/png,video/mp4')],
    [t('Photo'),()=>pick('camera','image/*')],
    [t('Video'),()=>pick('camera','video/mp4')],
    [t('Collage'),storyCollage],
    [t('Live'),()=>storyComposePanel(null)],
    [t('Files'),()=>pick('any','image/jpeg,image/png,video/mp4')],
  ]);
}

// A native web view may ignore window.confirm. Keep the form and its draft intact.
function storyConfirm(panel, label) {
  if (!panel?.isConnected || panel.querySelector('[role=alertdialog]')) return Promise.resolve(false);
  return new Promise(resolve => stickerConfirm(panel, label, () => resolve(true), () => resolve(false)));
}

// Build the collage locally. No media leaves the device until the final Publish step.
function storyCollage() {
  const account=state.account, revision=state.accountRevision;
  const layouts=[[1,1],[2],[1,1,1],[1,2],[2,1],[2,2],[2,2,2]];
  const cells=[], layout=h('select',{'aria-label':t('Change layout')});
  const grid=h('div',{class:'story-collage'});
  const source=h('select',{'aria-label':t('Photo')},
    h('option',{value:'gallery'},t('Photo library')),h('option',{value:'camera'},t('Camera')),
    h('option',{value:'any'},t('Files')));
  const tools=h('div',{class:'story-fields'},labelled(t('Change layout'),layout),source,grid);
  let panel,submit,rows=layouts[0],busy=false,closed=false;
  const active=()=>!closed && !state.locked && currentSheetPanel===panel &&
    revision===state.accountRevision && account===state.account;
  const discard=key=>api('discard_files',{keys:[key]}).catch(()=>{});
  const count=()=>rows.reduce((n,x)=>n+x,0);
  const check=()=>{submit.disabled=busy || !Array.from({length:count()},(_,i)=>!!cells[i]).every(Boolean);};
  function render() {
    grid.replaceChildren();
    let at=0;
    for (const n of rows) {
      const row=h('div',{class:'story-collage-row'});
      for(let i=0;i<n;++i) {
        const id=at++;
        row.append(h('button',{type:'button','aria-label':t('Photo')+' '+(id+1), onclick:()=>pick(id)},cells[id] || '+'));
      }
      grid.append(row);
    }
    check();
  }
  async function fill(id,files) {
    if (!files.length) return;
    if (busy || !active()) {files.forEach(file=>discard(file.key));return;}
    busy=true; layout.disabled=true; check();
    try {
      for(const file of files) {
        try {
          if (!active() || id>=count()) continue;
          const image=new Image();
          image.src=stagedUrl(file.key);
          await image.decode();
          if (!active()) continue;
          const scale=Math.min(1,1920/Math.max(image.width,image.height));
          const cell=h('canvas',{width:Math.max(1,Math.round(image.width*scale)),height:Math.max(1,Math.round(image.height*scale))});
          cell.getContext('2d').drawImage(image,0,0,cell.width,cell.height);
          cells[id]=cell;
          image.removeAttribute('src');
          render();
          do {id++;} while (cells[id]);
        } catch { if(active()) toast(t('Only photos and videos can be used in a story.'),'error'); }
        finally { discard(file.key); }
      }
    } finally {busy=false; layout.disabled=false; if(active()) check();}
  }
  function pick(id) {
    if (busy || !active()) return;
    chooseFiles(source.value,{limit:1,accept:'image/*',receive:files=>fill(id,files)});
  }
  async function finish() {
    if (!active() || busy || submit.disabled) return false;
    busy=true; tools.inert=true; check();
    const canvas=h('canvas',{width:1080,height:1920});
    try {
      const ctx=canvas.getContext('2d');
      ctx.fillStyle='#000'; ctx.fillRect(0,0,1080,1920);
      const H=1920/rows.length;
      let at=0;
      rows.forEach((cols,y)=>{
        const W=1080/cols;
        for (let x=0;x<cols;x++) {
          const image=cells[at++],zoom=Math.max(W/image.width,H/image.height);
          const sw=W/zoom, sh=H/zoom;
          ctx.drawImage(image,(image.width-sw)/2,(image.height-sh)/2,sw,sh,W*x,H*y,W,H);
        }
      });
      const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.94));
      if (!active()) return false;
      if (!blob) throw new Error();
      const response=await fetch('/upload?'+resourceAuth()+'&name=Collage.jpg',
        {method:'POST',headers:{'Content-Type':'application/octet-stream'},body:blob});
      if (!response.ok) throw new Error();
      const file=(await response.json()).result;
      if (!file?.key) throw new Error();
      if (active()) storyComposePanel(file); else discard(file.key);
    } catch {if(active()) toast(t('Media unavailable.'),'error');}
    finally {canvas.width=0; busy=false;tools.inert=false;if(active()) check();}
    return false;
  }
  layouts.forEach((value,i)=>layout.append(h('option',{value:i},value.map(n=>'▣'.repeat(n)).join(' / '))));
  layout.onchange=()=>{rows=layouts[layout.selectedIndex];render();};
  formSheet(t('Collage'),[tools],t('Continuar'),finish);
  panel=currentSheetPanel;
  if (!panel) return;
  submit=panel.querySelector('.actions .primary');
  panel.onDismiss=()=>{closed=true;cells.forEach(cell=>{cell.width=0;});cells.length=0;};
  render();
}

function storyComposePanel(file) {
  const account = state.account, revision = state.accountRevision, live = !file;
  let panel, options, generation = 0, submitting = false, dismissed = false, music, parts = [], areas = [];
  const active = () => !dismissed && panel && panel === currentSheetPanel && state.account === account &&
    revision === state.accountRevision && !state.locked;
  const video = file && /\.mp4$/i.test(file.name || file.key);
  const discard = () => file && api('discard_files',{keys:[file.key]}).catch(()=>{});
  const owner = h('select',{'aria-label':t('Post as')});
  const info = h('div',{class:'small muted',role:'status'},t('Cargando...'));
  const compose = h('div',{class:'story-fields'});
  const caption = h('textarea',{rows:2,dir:'auto',placeholder:t('Caption'),oninput:()=>{parts=[]; formats.replaceChildren();}});
  const formats = h('div',{class:'story-tools'});
  const audience = h('select',{},...['contacts','close','everyone','selected'].map((value,i)=>
    h('option',{value}, t(['Contacts only','Close friends','Everyone','Selected contacts'][i]))));
  const [screens, capture] = check(t('Allow screenshots'),true), [save, pin] = check(t('Post to my profile'));
  const [messages, comments] = check(t('Allow comments'),true);
  const price = h('input',{type:'number',min:0,max:1000000,step:1,value:0});
  comments.onchange = () => {price.disabled = !comments.checked;};
  const albumIDs = new Set(), people = new Set();
  const target = () => Number(owner.value || 0);
  const peopleBox = h('details',{},h('summary',{},t('Exclude people')));
  const search = h('input',{type:'search',placeholder:t('Buscar')});
  const matches = h('div',{class:'story-matches'});
  peopleBox.append(search,matches);
  let contacts;
  function showPeople() {
    const query = search.value.toLowerCase();
    matches.replaceChildren(...(contacts || []).filter(person => person.name.toLowerCase().includes(query))
      .slice(0,100).map(person=>{
        const [row,input] = check(person.name,people.has(person.id));
        input.onchange = () => input.checked ? people.add(person.id) : people.delete(person.id);
        return row;
      }));
  }
  search.oninput = showPeople;
  peopleBox.ontoggle = async () => {
    if (!peopleBox.open || contacts) return;
    const rows = await attempt(()=>api('contacts'));
    if (!active() || !rows) return;
    contacts = [...new Map([...rows,...state.chats.filter(c=>c.kind==='user')]
      .filter(c=>c.id>0 && c.name && !c.self && !c.bot).map(c=>[c.id,c])).values()];
    showPeople();
  };
  audience.onchange = () => {
    people.clear(); showPeople();
    peopleBox.firstChild.textContent = t(audience.value === 'selected' ? 'Selected contacts' : 'Exclude people');
    peopleBox.open = audience.value === 'selected';
  };
  const art = live ? null : h(video ? 'video':'img',{src:stagedUrl(file.key),controls:video,playsinline:true,
    preload:'metadata',alt:file?.name});
  const preview = h('div',{class:'story-compose-preview'},art);
  const period = h('select');
  const cover = h('input',{type:'range',min:0,step:0.1,value:0,max:0});
  if (video) {
    art.onloadedmetadata = () => { cover.max = Math.min(60,art.duration || 0); };
    cover.oninput = () => { art.pause(); art.currentTime = Number(cover.value); };
  }
  const sources = h('select'), external = h('div',{class:'story-fields'});
  const key = h('input',{type:'password',readonly:true,autocomplete:'off',spellcheck:'false'});
  const url = h('input',{type:'text',readonly:true,autocomplete:'off'});
  const isExternal = () => live && sources.value === 'rtmp';
  function clearKey() { key.type='password'; key.value=url.value=''; external.replaceChildren(); }
  async function sourceChanged(reset=false) {
    const seq = ++generation, peer = target();
    clearKey();
    if (!isExternal()) { submit.disabled = !options?.allowed; return; }
    submit.disabled = true;
    const value = await attempt(()=>api('story_live',{account,action:reset?'reset_rtmp':'rtmp',options:{peer}}));
    if (!active() || seq !== generation || !isExternal() || peer !== target()) return;
    if (!value) { external.append(button(t('Reintentar'),()=>sourceChanged())); return; }
    url.value = value.url; key.value = value.key;
    external.append(h('p',{class:'muted'},t('Anyone with the stream key can broadcast. Keep it private.')),
      labelled(t('Stream URL'),url),labelled(t('Stream key'),key),
      button(t('Show stream key'),e=>{
        key.type = key.type === 'password' ? 'text':'password';
        e.currentTarget.textContent = t(key.type === 'text' ? 'Hide stream key':'Show stream key');
      }),button(t('Reset stream key'),async()=>{
        if (await storyConfirm(panel, t('Reset the stream key? This disconnects external encoders.')) &&
            active() && seq === generation && peer === target() && isExternal()) sourceChanged(true);
      }));
    submit.disabled = !key.value || !url.value;
  }
  sources.onchange = () => sourceChanged();
  const elements = h('div',{class:'story-fields'});
  function addArea(data,label) {
    if (areas.length >= 32 || (data.type === 'reaction' && areas.filter(a=>a.type==='reaction').length >= options.reactions)) {
      toast(t('Check your story settings.'),'error'); return;
    }
    const a = {x:50,y:22+(areas.length*12)%55,w:24,h:12,rotation:0,...data};
    areas.push(a);
    const chip = h('button',{class:'story-pin',type:'button',title:t('Move on the preview')},label);
    function place() { chip.style.left = a.x+'%'; chip.style.top = a.y+'%'; }
    chip.onpointerdown = e=>chip.setPointerCapture(e.pointerId);
    chip.onpointermove = e=>{
      if (!chip.hasPointerCapture(e.pointerId)) return;
      const r=preview.getBoundingClientRect();
      a.x=Math.min(88,Math.max(12,(e.clientX-r.left)*100/r.width));
      a.y=Math.min(94,Math.max(6,(e.clientY-r.top)*100/r.height)); place();
    };
    chip.onkeydown = e=>{
      if (!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.key)) return;
      e.preventDefault();
      a.x=Math.min(88,Math.max(12,a.x+(e.key==='ArrowRight'?2:e.key==='ArrowLeft'?-2:0)));
      a.y=Math.min(94,Math.max(6,a.y+(e.key==='ArrowDown'?2:e.key==='ArrowUp'?-2:0))); place();
    };
    place(); preview.append(chip);
    const remove = button(t('Remove')+' · '+label,()=>{areas=areas.filter(item=>item!==a);chip.remove();remove.remove();});
    elements.append(remove);
  }
  function tools() {
    const details = h('details',{},h('summary',{},t('Story elements')),h('small',{},t('Move elements by dragging them on the preview.')));
    const reaction = h('select',{},...STORY_REACTIONS.map(emoji=>h('option',{value:emoji},emoji)));
    if (options.reactions) details.append(h('div',{class:'story-tools'},reaction,button(t('Add reaction'),()=>{
      addArea({type:'reaction',emoji:reaction.value},reaction.value);
    })));
    if (options.links) {
      const link = h('input',{type:'url',placeholder:'https://'});
      details.append(h('div',{class:'story-tools'},link,button(t('Add link'),()=>{
        if (/^https?:\/\//i.test(link.value) && link.checkValidity()) addArea({type:'link',url:link.value},new URL(link.value).host);
        else toast(t('Check your story settings.'),'error');
      })));
    }
    const lat=h('input',{type:'number',min:-90,max:90,step:'any',placeholder:t('Latitude'),required:true});
    const lon=h('input',{type:'number',min:-180,max:180,step:'any',placeholder:t('Longitude'),required:true});
    const temp=h('input',{type:'number',min:-150,max:150,step:'any',placeholder:t('Temperature (°C)'),required:true});
    const weather=h('select',{},...['☀️','🌤️','☁️','🌧️','🌨️','⛈️'].map(v=>h('option',{value:v},v)));
    details.append(h('div',{class:'story-tools'},lat,lon,button(t('Add location'),()=>{
      if (lat.reportValidity() && lon.reportValidity()) addArea({type:'location',lat:lat.valueAsNumber,lon:lon.valueAsNumber},'📍');
    })), h('div',{class:'story-tools'},weather,temp,button(t('Add weather'),()=>{
      if (temp.reportValidity()) addArea({type:'weather',temperature:temp.valueAsNumber,emoji:weather.value},weather.value+' '+temp.value+'°');
    })),elements);
    const query = h('input',{type:'search',placeholder:t('Search music in your chats')}), songs=h('div',{class:'story-matches'});
    details.append(h('div',{class:'story-tools'},query,button(t('Add music'),async e=>{
      const control=e.currentTarget;
      control.disabled=true;
      const rows = await attempt(()=>api('profile_music_search',{account,query:query.value.trim()}));
      control.disabled=false;
      if (!active() || !rows || !songs.isConnected) return;
      songs.replaceChildren(...rows.map(item=>{
        const title=[item.performer,item.title].filter(Boolean).join(' – ') || t('Music');
        return button(title,()=>{
          music={peer:item.peer,id:Number(item.message),expected:item.id};
          songs.replaceChildren(button(t('Remove')+' · '+title,()=>{music=null;songs.replaceChildren();}));
        });
      }));
      if (!rows.length) songs.textContent=t('No results.');
    })),songs);
    return details;
  }
  async function loadTarget() {
    const seq = ++generation, peer=target();
    clearKey();
    submit.disabled=true; compose.replaceChildren(); info.textContent=t('Cargando...');
    albumIDs.clear(); people.clear(); parts=[]; music=null; areas=[];
    preview.querySelectorAll('.story-pin').forEach(node=>node.remove());
    elements.replaceChildren(); formats.replaceChildren();
    audience.value='contacts'; audience.onchange();
    const value = await attempt(()=>api('story_options',{account,peer}));
    if (!active() || seq !== generation) return;
    if (!value) { info.replaceChildren(button(t('Reintentar'),loadTarget)); return; }
    options=value;
    if (live && options.active_rtmp) {
      storyBroadcast={account,revision,token:options.active_rtmp,rtmp:true};
      showStoryBroadcast(storyBroadcast);
      return;
    }
    owner.replaceChildren(...options.targets.map(row=>h('option',{value:row.peer,selected:peer===row.peer},row.peer?row.name:t('Personal account'))));
    if (target()!==peer) { info.textContent=t('Check your story settings.'); return; }
    info.textContent=[(options.premium ? 'Premium' : t('Story limits')),t('Active story limit')+' '+options.active_limit,
      t('Weekly limit')+' '+options.weekly,t('Monthly limit')+' '+options.monthly,
      options.remaining>=0 ? t('Available stories')+' '+options.remaining:''].filter(Boolean).join(' · ');
    if (!options.allowed) { compose.append(h('div',{role:'alert'},t(options.error || 'Story limit reached.'))); return; }
    if (!live) {
      compose.append(preview);
      if (video) compose.append(labelled(t('Video cover'),cover));
      compose.append(tools());
    }
    caption.maxLength=options.caption_limit*2;
    const counter=h('small');
    (caption.oninput=()=>{parts=[];formats.replaceChildren();counter.textContent=[...caption.value].length+' / '+options.caption_limit;})();
    compose.append(labelled(t('Caption'),caption),counter);
    if (options.entities) {
      const bar = h('div',{class:'story-tools'});
      for (const [type,label] of [['bold','Bold'],['italic','Italic'],['underline','Underline'],['strike','Strikethrough'],['spoiler','Spoiler'],['code','Code'],['quote','Quote']]) {
        bar.append(button(t(label),()=>{
          const offset=caption.selectionStart,length=caption.selectionEnd-offset;
          if (!length || parts.length>=100) { caption.focus();return; }
          const part={type,offset,length}; parts.push(part);
          const tag=button('× '+t(label)+' · '+caption.value.slice(offset,offset+length),()=>{parts=parts.filter(p=>p!==part);tag.remove();});
          formats.append(tag);
        }));
      }
      compose.append(h('details',{},h('summary',{},t('Caption formatting')),bar),formats);
    }
    if (!peer) compose.append(labelled(t('Audience'),audience),peopleBox);
    compose.append(screens,save);
    if (live) {
      if (!options.live && !options.rtmp) {info.textContent=t('Live stream unavailable.');return;}
      if (options.live) sources.replaceChildren(h('option',{value:'camera'},t('Camera')));
      else sources.replaceChildren();
      if (options.rtmp) sources.append(h('option',{value:'rtmp'},t('Stream with another app')));
      compose.append(messages,labelled(t('Stars per comment'),price),sources,external);
      await sourceChanged();
    } else {
      period.replaceChildren(...options.periods.map(n=>h('option',{value:n,selected:n===86400},n/3600+' h')));
      compose.append(labelled(t('Story duration'),period));
      if (options.periods.length === 1 && options.periods[0] === 86400) {
        compose.append(h('small',{},t('Visible for 24 hours. Telegram applies your account’s posting limits.')));
      }
      if (options.albums?.length) {
        const albums = h('details',{},h('summary',{},t('Story albums')));
        for (const album of options.albums) {
          const [label,input]=check(album.title);
          input.onchange=()=>input.checked?albumIDs.add(album.id):albumIDs.delete(album.id);
          albums.append(label);
        }
        compose.append(albums);
      }
      submit.disabled = false;
    }
  }
  owner.onchange = loadTarget;
  const title=t(live?'Start live stream':'Publish story');
  formSheet(title,[labelled(t('Post as'),owner),info,compose],title,async()=>{
    if (!active() || submitting || submit.disabled || !options?.allowed) return false;
    const access = target() ? 'everyone' : audience.value;
    if ((access==='selected' && !people.size) || [...caption.value].length>options.caption_limit || (live && !price.checkValidity())) {
      toast(t('Check your story settings.'),'error');return false;
    }
    if (video && art.duration>60) { toast(t('A story can last up to 60 seconds.'),'error'); return false; }
    const fields = {peer:target(),pinned:pin.checked,noforwards:!capture.checked,entities:parts,
      [access==='selected'?'include':'exclude']:target()?[]:[...people]};
    const seq = generation;
    if (live && (!(await storyConfirm(panel,t('Start streaming now?'))) || !active() ||
                 seq !== generation || submitting || submit.disabled)) return false;
    submitting=submit.disabled=owner.disabled=true;compose.inert=true;
    try {
      if (live) {
        const result=await api('story_live',{account,action:'start',options:{...fields,caption:caption.value,
          audience:access,rtmp:isExternal(),messages_enabled:comments.checked,stars:Number(price.value),video:true}});
        if (revision!==state.accountRevision || state.locked) return false;
        storyBroadcast={account,revision,token:result.token,rtmp:result.rtmp};
        if (result.group) receiveGroupCall(result.group);
        if (active()) showStoryBroadcast(storyBroadcast);
        return false;
      }
      await api('publish_story',{account,key:file.key,caption:caption.value,audience:access,
        options:{...fields,period:Number(period.value),areas,albums:[...albumIDs],music,cover:Number(cover.value)}});
      if (revision === state.accountRevision && account===state.account && !state.locked) {
        chatStories.invalidate(); toast(t('Story published.'));
        if (state.view==='stories') refreshStories();
      }
      return active();
    } catch (error) {
      if (active()) toast(error.message,'error'); else discard();
      submitting=submit.disabled=owner.disabled=false;compose.inert=false;
      return false;
    }
  });
  panel = currentSheetPanel;
  const submit=panel.querySelector('.actions .primary');
  panel.onDismiss=()=>{ dismissed=true;clearKey(); if (!submitting) discard(); };
  loadTarget();
}

function showStoryBroadcast(session) {
  const {account,revision,token}=session;
  const heading=h('div',{role:'status'}), messages=h('div',{class:'story-matches'});
  const [toggle,comments]=check(t('Allow comments'),true);
  const price=h('input',{type:'number',min:0,max:1000000,step:1,value:0});
  let timer, panel, closing=false, editing=false, old='';
  const active=()=>currentSheetPanel===panel && !state.locked && storyBroadcast===session &&
    revision===state.accountRevision && state.account===account;
  const run=(action,options={})=>api('story_live',{account,action,options,token});
  const save=button(t('Guardar'),async()=>{
    if (!active() || !price.reportValidity()) return;
    save.disabled=true;
    if (await attempt(()=>run('settings',{messages_enabled:comments.checked,stars:Number(price.value)}))) editing=false;
    save.disabled=false;
  });
  comments.onchange=()=>{editing=true;price.disabled=!comments.checked;};
  price.oninput=()=>{editing=true;};
  async function poll() {
    if (!active()) return;
    if (!document.hidden && !closing) {
      try {
        const status=await run('status');
        if (!active()) return;
        heading.textContent='◉ '+status.viewers;
        if (!editing) {
          comments.checked=status.messages_enabled;price.disabled=!comments.checked;price.value=status.stars;
        }
        const stamp=JSON.stringify(status.comments);
        if (stamp!==old) {
          old=stamp;
          messages.replaceChildren(...status.comments.map(item=>h('div',{class:'setting'},
            h('span',{},item.name+' · '+item.text+(item.stars?' ⭐ '+item.stars:'')),
            symbolButton('×',t('Delete comment'),async()=>{
              if (active() && await storyConfirm(panel,t('Delete this comment?')) && active()) attempt(()=>run('delete_comment',{id:item.id}));
            }))));
        }
      } catch (error) {
        if (!active()) return;
        heading.textContent=error.message;
        if (error.message===t('Stream ended.') || error.message===t('Live stream unavailable.')) {
          storyBroadcast=null;return;
        }
      }
    }
    if (active()) timer=setTimeout(poll,document.hidden?5000:1800);
  }
  formSheet(t('Live'),[heading,toggle,labelled(t('Stars per comment'),price),save,messages],t('End live stream'),async()=>{
    if (!active() || closing || !(await storyConfirm(panel,t('End this live stream?'))) || !active()) return false;
    closing=true;
    const ok=await attempt(()=>run('stop'));
    closing=false;
    if (!ok || storyBroadcast!==session) return false;
    storyBroadcast=null;chatStories.invalidate();return true;
  });
  panel=currentSheetPanel;
  panel.onDismiss=()=>clearTimeout(timer);
  poll();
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
      !small && group.stories.some(story=>story.kind==='live') ? h('b',{class:'story-live-tag'},t('Live')) : null,
      avatar(group.peer, group.name, small ? 'small' : 'big', group.own ? state.account : null));
    const fill = () => {
      if (rendered === entry.groups) return;
      rendered = entry.groups;
      const left = strip.scrollLeft;
      const own = entry.groups.find(group=>group.own);
      const add = h('button',{class:'chat-story-create',type:'button','aria-label':t('Publish story'),onclick:composeStory},
        own ? '+' : h('span',{class:'story-ring'},avatar(0,t('My story'),'big',state.account),h('b',{},'+')),
        own ? null : h('span',{},t('My story')));
      strip.replaceChildren(add,...entry.groups.map(group => {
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
