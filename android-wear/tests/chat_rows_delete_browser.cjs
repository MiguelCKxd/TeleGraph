// Run with TELEGRAPH_WEB_ROOT pointing to an older checkout and TELEGRAPH_BASELINE=1 to compare.
const assert = require('node:assert/strict');
const path = require('node:path');
const {chromium} = require('playwright');
const web = process.env.TELEGRAPH_WEB_ROOT || path.join(__dirname, '../src/tg_ascii_mobile/web');
const baseline = process.env.TELEGRAPH_BASELINE === '1';
const chats = Array.from({length: 80}, (_, i) => ({id: i + 1, name: 'Chat ' + (i + 1), kind: 'user',
  photo: String(1000 + i), emoji_status: i === 0 ? '401' : null, preview: 'Previous message', date: null}));
const pixel = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jf5kAAAAASUVORK5CYII=', 'base64');
const messages = [{id: 209, text: 'Received', sender: 'Nora', out: false}, {id: 210, text: 'Sent', sender: 'You', out: true}];
const settings = {font_size: 16, bubbles: true, advanced_features: {chat_list_activity: true}};
(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROME, headless: true});
  try {
    const page = await browser.newPage({viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true});
    const errors = [], sent = [];
    page.on('pageerror', err => errors.push(err.message));
    await page.addInitScript(() => { window.EventSource = class {addEventListener() {} close() {}}; });
    await page.route('**/*', async route => {
      const url = new URL(route.request().url()), name = url.pathname;
      if (url.hostname !== 'test.invalid') return route.abort();
      if (name.startsWith('/api/')) {
        const method = name.slice(5);
        let result = null;
        if (method === 'state') result = {stage:'ready', account:'fixture', language:'en', connection:'online', accounts:[], settings};
        if (method === 'chats') result = chats;
        if (method === 'open') result = {chat:chats[0], messages, draft:{text:'', files:[], formats:[], custom:[], reply:null}, outbox:{items:[]}};
        if (method === 'strings') result = {};
        if (['pinned','folders','contacts','recent_searches'].includes(method)) result = [];
        if (['delete','delete_many'].includes(method)) sent.push({method, ...route.request().postDataJSON()});
        return route.fulfill({json:{ok:true,result}});
      }
      if (name === '/sticker' && url.searchParams.has('anim')) return route.fulfill({json:{
        v:'5.5.0',fr:24,ip:0,op:48,w:40,h:40,layers:[{ty:1,sw:40,sh:40,sc:'#188268',
          ip:0,op:48,st:0,ks:{o:{k:100},r:{k:0},p:{k:[20,20]},a:{k:[20,20]},s:{k:[100,100]}}}]}});
      if (name === '/avatar' || name === '/sticker') return route.fulfill({contentType:'image/png',body:pixel});
      const file = path.join(web, name === '/' ? 'index.html' : name);
      try { return await route.fulfill({path:file}); } catch { return route.fulfill({status:404}); }
    });
    await page.goto('http://test.invalid/?platform=Android&t=fixture');
    await page.waitForFunction(() => document.querySelectorAll('#chatlist .row').length === 80);
    await page.waitForSelector('#chatlist .emoji-status .animated svg');
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Performance.enable', {timeDomain:'threadTicks'});
    const cpu = async () => (await cdp.send('Performance.getMetrics')).metrics.find(m => m.name === 'ThreadTime').value;
    const before = await cpu();
    const measurements = await page.evaluate(() => {
      const list = document.getElementById('chatlist'), times = [];
      const observer = new MutationObserver(() => {});
      observer.observe(list,{childList:true});
      const initial = list.firstElementChild, photo = initial.querySelector('.avatar img');
      const badge = initial.querySelector('.emoji-status .animated svg');
      let changedPhoto = 0, changedBadge = 0, previousPhoto = photo, previousBadge = badge.parentElement;
      for (let i=0; i<180; i++) {
        state.drafts[1] = {text: i % 3 === 0 ? '' : 'Draft ' + i};
        state.listTyping = i % 2 ? {1: Date.now() + 6000} : {};
        const start = performance.now();
        drawChatList();
        times.push(performance.now()-start);
        const row = list.firstElementChild, nextPhoto = row.querySelector('.avatar img'), nextBadge = row.querySelector('.emoji-status > :first-child');
        if (nextPhoto !== previousPhoto) changedPhoto++;
        if (nextBadge !== previousBadge) changedBadge++;
        previousPhoto = nextPhoto; previousBadge = nextBadge;
      }
      const rowMutations = observer.takeRecords().length;
      observer.disconnect();
      times.sort((a,b) => a-b);
      return {draws: times.length, p50Ms: times[90], p95Ms: times[171], totalMs: times.reduce((a,b) => a+b,0),
        rowMutations, avatarReplacements:changedPhoto, badgeContentReplacements:changedBadge,
        originalPlayerConnected:badge.isConnected, originalImageConnected:photo.isConnected};
    });
    measurements.renderThreadCpuMs = ((await cpu()) - before) * 1000;
    console.log(JSON.stringify({version:await browser.version(), baseline, measurements}));
    if (baseline || process.argv.includes('--measure-only')) return;
    assert.equal(measurements.rowMutations, 0);
    assert.equal(measurements.avatarReplacements, 0);
    assert.equal(measurements.badgeContentReplacements, 0);
    assert(measurements.originalImageConnected && measurements.originalPlayerConnected);
    await checkUpdates(page);
    await checkDeletion(page, sent);
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch(err => {console.error(err); process.exitCode = 1;});

async function checkUpdates(page) {
  const visual = await page.evaluate(async () => {
    const list = document.getElementById('chatlist'), row = list.firstElementChild, chat = state.chats[0];
    const svg = row.querySelector('.emoji-status svg'), oldPhoto = row.querySelector('.avatar img');
    const changed = () => row.querySelector('.avatar img');
    const result = {};
    list.parentElement.scrollTop = 90;
    chat.photo = '54321';
    drawChatList();
    const photo = changed();
    result.photoOnly = photo !== oldPhoto && svg === row.querySelector('.emoji-status svg') &&
      (photo.dataset.src || photo.src).includes('p=54321') && list.parentElement.scrollTop === 90;
    EVENTS.emoji_status({peer:chat.id,status:'402',until:Date.now()/1000+.25});
    drawChatList();
    result.statusOnly = !svg.isConnected && photo === changed() && !!row.querySelector('.emoji-status');
    await new Promise(resolve => setTimeout(resolve,450));
    result.expired = !row.querySelector('.emoji-status') && photo === changed();
    chat.photo = '0'; drawChatList();
    result.removed = !changed() && row.querySelector('.avatar span').textContent === 'C1';
    state.drafts[1] = {text:'hello'}; drawChatList();
    result.draft = row.querySelector('.preview.draft').textContent === 'Draft: hello';
    state.drafts[1] = {text:''}; state.listTyping = {}; chat.online = true; drawChatList();
    result.online = row.querySelector('.activity').textContent === '●' && row.querySelector('.preview').textContent === 'Previous message';
    let calls = 0;
    const originalMenu = chatMenu;
    chatMenu = () => { calls++; };
    try {
      const touch = new Touch({identifier:1,target:row,clientX:80,clientY:100});
      row.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,touches:[touch]}));
      await new Promise(resolve => setTimeout(resolve,580));
      row.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true}));
      row.dispatchEvent(new TouchEvent('touchend',{bubbles:true}));
      row.querySelector('.chat-avatar-button').click();
      result.oneHold = calls === 1;
      row.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:2}));
      row.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,button:2}));
      result.rightClick = calls === 2;
    } finally { chatMenu = originalMenu; }
    const originalAccount = state.account;
    state.account = 'another'; drawChatList();
    result.accountReset = !row.isConnected && list.firstElementChild !== row;
    state.account = originalAccount; drawChatList();
    return result;
  });
  for (const [what, passed] of Object.entries(visual)) assert.equal(passed, true, what);
}

async function checkDeletion(page, sent) {
  const item = label => page.locator('#sheet-layer').getByRole('button',{name:label,exact:true});
  await page.evaluate(async () => { await openChat(1, true, state.chats[0]); });
  async function single() { await page.evaluate(() => messageMenu(state.open.messages[0])); }
  async function multi() {
    await page.evaluate(() => {
      state.selection = new Set(state.open.messages.map(message => message.id));
      selectionMenu([...state.selection], () => { state.selection = null; });
    });
  }
  await single(); await item('Eliminar para todos').click(); await item('Cancelar').click();
  assert.equal(sent.length,0);
  await single(); await item('Eliminar para todos').click(); await item('Confirm').click();
  await single(); await item('Delete for me').click(); await item('Confirm').click();
  await multi(); await item('Delete for everyone').click(); await item('Cancelar').click();
  assert.equal(sent.length,2);
  await multi(); await item('Delete for everyone').click(); await item('Confirm').click();
  await multi(); await item('Delete for me').click(); await item('Confirm').click();
  assert.deepEqual(sent, [
    {method:'delete',account:'fixture',peer:1,id:209,everyone:true},
    {method:'delete',account:'fixture',peer:1,id:209,everyone:false},
    {method:'delete_many',account:'fixture',peer:1,ids:[209,210],everyone:true},
    {method:'delete_many',account:'fixture',peer:1,ids:[209,210],everyone:false}
  ]);
  await single(); await item('Eliminar para todos').click();
  await page.evaluate(() => { state.accountRevision++; });
  await item('Confirm').click();
  assert.equal(sent.length,4,'a late confirmation cannot delete in another account');
  const menu = async (kind, admin, local, grouped) => {
    await page.evaluate(([kind,admin,local]) => Object.assign(state.open.chat,
      {kind,delete_received:admin,delete_local:local}), [kind,admin,local]);
    if (grouped) await multi(); else await single();
    const choices = {all: await item(grouped ? 'Delete for everyone':'Eliminar para todos').count(),
      local: await item('Delete for me').count()};
    await item('Cancelar').click();
    return choices;
  };
  const winPeer = 31;
  await page.evaluate(peer => {
    const win = {peer,kind:'user',account:state.account};
    state.windows.push(win);
    windowMessageMenu(win, state.open.messages[0]);
  }, winPeer);
  await item('Eliminar para todos').click();
  const posted = page.waitForResponse(response => response.url().endsWith('/api/delete'));
  await page.evaluate(() => {
    const confirm = [...document.querySelectorAll('#sheet-layer button')].find(button => button.textContent === 'Confirm');
    confirm.click(); confirm.click();
  });
  await posted;
  assert.equal(sent.length, 5);
  assert.deepEqual(sent[4],{method:'delete',account:'fixture',peer:winPeer,id:209,everyone:true});
  for (const grouped of [false,true]) {
    assert.deepEqual(await menu('group',false,true,grouped), {all:0, local:1});
    assert.deepEqual(await menu('group',true,true,grouped), {all:1, local:1});
    assert.deepEqual(await menu('channel',false,false,grouped), {all:0, local:0});
    assert.deepEqual(await menu('channel',true,false,grouped), {all:1, local:0});
    assert.deepEqual(await menu('secret',false,true,grouped), {all:1, local:1});
    assert.deepEqual(await menu(undefined,false,true,grouped), {all:1, local:1});
  }
}
