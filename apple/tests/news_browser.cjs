// The packaged web UI with an in-memory RPC fixture. All other origins are blocked.
const {chromium} = require('playwright');
const expect = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const origin = 'http://127.0.0.1:19835';
const peers = [-1000000000101, -1000000000202];
const channel = {id: peers[0], kind: 'channel', name: 'Canal de prueba'};
const post = (peer, id, options = {}) => ({peer, id, channel: peer === peers[0] ? 'Canal de prueba' : 'Segundo canal',
  text: 'Publicación de prueba ' + id, media: '', date: 1760000000, can_share: true, preview_safe: false, ...options});
const first = Array.from({length: 18}, (_, i) => post(peers[0], i + 1, {
  media: i <= 2 ? 'photo' : '', preview_safe: i === 1, can_share: i !== 0}));
first[0].text = '<img src=x onerror=alert(1)> Texto sintético';
const ads = [{id: 'aa', title: 'Patrocinador de prueba', text: 'Texto del anuncio de prueba.', button: 'Visitar',
  info: 'Información declarada', additional_info: 'Datos adicionales', url: 'https://example.invalid/prueba'},
  {id: 'bb', recommended:true, title: 'Patrocinador sin enlace', text: 'Sin acción externa.', url: 'javascript:alert(1)'}];
const cursor = [1750000000, 101, 2];
const ok = (rows, extra = {}) => ({status: 'ok', rows, more: false, sponsored: [], ad_policy: {}, cursor: null, ...extra});
const out = [];
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
async function eventually(fn, label) {
  for (let i = 0; i < 80; i++) { if (await fn()) return; await wait(25); }
  throw new Error(label);
}
async function fixture(browser, platform, viewport) {
  const page = await browser.newPage({viewport, isMobile: true, hasTouch: true});
  const calls = [], media = [], errors = [], external = [];
  const ctx = {mode: 'normal', page, calls, media, errors};
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) { external.push(url.origin); return route.abort(); }
    const name = url.pathname.substring(5);
    if (url.pathname === '/events') return route.fulfill({contentType: 'text/event-stream', body: ': fixture\n\n'});
    if (url.pathname.startsWith('/api/')) {
      const args = route.request().postDataJSON() || {};
      calls.push({name, args});
      let value = null;
      if (name === 'state') value = {account: 'test', stage: 'ready', language: 'es', connection: 'online',
        accounts: [], appearance: {presentation: {navigation: 'tabs'}}, settings: {reduce_animations: true}};
      if (name === 'chats') value = [channel];
      if (['pinned', 'folders', 'contacts'].includes(name)) value = [];
      if (name === 'strings') value = {};
      if (name === 'open') {
        if (ctx.mode === 'hold_source') await new Promise(resolve => { ctx.releaseSource = resolve; });
        value = {chat: {...channel, id: args.peer}, messages: [], outbox: {items: []}, draft: null};
      }
      if (name === 'context') value = [{id: args.id, text: 'Origen ' + args.id, date: 1760000000, time:'09:45', sender:'Canal'}];
      if (name === 'older') value = {messages: [], more: false};
      if (name === 'open_url') value = {opened: true};
      if (name === 'news_page') {
        if (ctx.mode === 'hold') {
          await new Promise(resolve => { ctx.release = resolve; });
          value = ok([post(peers[0], 91, {text:'Respuesta descartada'})]);
        } else if (ctx.mode === 'offline') {
          return route.fulfill({json: {ok:false, error:'Offline'}});
        } else if (ctx.mode !== 'normal') value = {status: ctx.mode};
        else if (args.section === 'for_you') value = ok([post(peers[1], 70)], {more: true});
        else if (args.first) value = ok(first, {more: true, cursor, sponsored: ads, ad_policy: {first_after_posts: 14, posts_between: 2}});
        else value = ok([first[1], post(peers[1], 2)]);
      }
      return route.fulfill({json: {ok:true, result:value}}).catch(() => {});
    }
    if (url.pathname === '/media') {
      media.push(Object.fromEntries(url.searchParams));
      return route.fulfill({contentType:'image/png', body: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl6vgsAAAAASUVORK5CYII=', 'base64')});
    }
    const namePart = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
    if (!/^[\w.\-/]+$/.test(namePart) || namePart.includes('..')) return route.abort();
    try { return await route.fulfill({path:path.join(web, namePart)}); }
    catch { return route.fulfill({status:404, body:''}); }
  });
  await page.goto(origin + '/?platform=' + platform + '&t=fixture');
  await page.waitForFunction(() => state.started && state.chats.length);
  ctx.all = name => calls.filter(c => c.name === name).map(c => c.args);
  ctx.open = () => page.getByRole('navigation').getByRole('button', {name:'Noticias'}).click();
  ctx.leave = () => page.getByRole('navigation').getByRole('button', {name:'Chats'}).click();
  ctx.done = async () => { expect.deepEqual(errors, []); expect.deepEqual(external, []); await page.close(); };
  return ctx;
}
(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME, headless:true});
  try {
    for (const [platform, width, height] of [['iOS',390,844], ['iOS',820,1180], ['Android',412,915]]) {
      const f = await fixture(browser, platform, {width, height}), page = f.page;
      expect.equal(f.all('news_page').length, 0);
      await f.open();
      const items = page.locator('.news-post[data-message]');
      await items.first().waitFor();
      expect.equal(await items.count(), 18);
      expect.equal(await items.first().locator('img').count(), 0);
      expect.match(await items.first().textContent(), /<img src=x/);
      expect.equal(await items.nth(1).locator('img').count(), 1);
      expect.equal(await items.nth(2).locator('img').count(), 0);
      expect.equal(await items.first().getByRole('button', {name:'Mostrar en Apple TV'}).count(), 0);
      expect.equal(await items.nth(1).getByRole('button', {name:'Mostrar en Apple TV'}).count(), platform === 'iOS' ? 1 : 0);
      expect.equal(f.all('news_ad_event').length, 0);
      if (platform === 'iOS') {
        await items.nth(1).getByRole('button', {name:'Mostrar en Apple TV'}).click();
        await page.locator('#sheet-layer [role=dialog]').waitFor();
        expect.match(await page.locator('#sheet-layer').innerText(), /Publicación de prueba 2/);
        expect.equal(f.all('tv_share_news').length, 0);
        await page.getByRole('button', {name:'Confirm', exact:true}).click();
        await eventually(() => f.all('tv_share_news').length === 1, 'Expected one TV confirmation');
        expect.deepEqual(f.all('tv_share_news')[0], {account:'test', peer:peers[0], id:2});
      }
      const ad = page.locator('.news-ad').first();
      await ad.scrollIntoViewIfNeeded();
      await eventually(() => f.all('news_ad_event').some(a => a.ad_id === 'aa' && !a.clicked), 'Expected fully visible creative');
      await ad.locator('summary').click();
      expect.match(await ad.innerText(), /Datos adicionales/);
      expect.equal(await page.locator('.news-ad').nth(1).getByRole('button').count(), 0);
      expect.match(await page.locator('.news-ad').nth(1).innerText(), /Recomendado/);
      await ad.getByRole('button', {name:'Visitar'}).click();
      expect.equal(f.all('open_url').length, 0);
      await page.getByRole('button', {name:'Confirm', exact:true}).click();
      await eventually(() => f.all('open_url').length === 1, 'Expected confirmed external URL');
      expect.deepEqual(f.all('open_url')[0], {url:ads[0].url});
      expect.equal(f.all('news_ad_event').filter(a => a.ad_id === 'aa' && a.clicked).length, 1);
      await page.getByRole('button', {name:'Cargar más'}).click();
      await eventually(async () => await items.count() === 19, 'Expected cross-peer duplicate ID');
      expect.deepEqual(f.all('news_page')[1], {account:'test', section:'added', cursor, limit:20, first:false});
      await page.getByRole('button', {name:'Para ti', exact:true}).click();
      await eventually(async () => await items.count() === 1, 'Expected one recommendation');
      await page.getByRole('button', {name:'Cargar más'}).click();
      await eventually(() => f.all('news_page').length === 4, 'Expected second recommendation page');
      expect.equal(await items.count(), 1);
      expect.equal(f.all('news_page')[3].first, false);
      await page.getByRole('button', {name:'Añadidos', exact:true}).click();
      expect.equal(await items.count(), 19);
      expect.equal(f.all('news_page').length, 4);
      await items.last().getByRole('button', {name:'Abrir publicación'}).click();
      await page.locator('#m2').waitFor();
      expect.deepEqual(f.all('open').at(-1), {peer:peers[1], read:false, window:false, account:'test'});
      expect.equal(f.all('context').at(-1).peer, peers[1]); expect.equal(f.all('context').at(-1).id, 2);
      expect.equal(f.all('news_ad_event').filter(a => a.ad_id === 'aa' && !a.clicked).length, 1);
      expect.ok(f.media.every(m => m.id === '2' && m.window_account === 'test' && m.thumb === '1'));
      expect.equal(f.all('news_page').length, 4);
      out.push({platform,width,posts:19,feedRequests:4,originMatched:true,adImpressionOnce:true,tvConfirmed:platform === 'iOS'});
      await f.done();
    }
    const f = await fixture(browser, 'Android', {width:390,height:844}), page = f.page;
    await page.evaluate(() => { state.settings.photo_previews = false; state.appearance.presentation.navigation = 'menu'; render(); });
    await page.getByRole('button', {name:'More options'}).click();
    await page.locator('#sheet-layer').getByRole('button', {name:'Noticias', exact:true}).click();
    await page.evaluate(() => { state.appearance.presentation.navigation = 'tabs'; render(); }); await page.locator('.news-post').first().waitFor();
    expect.equal(await page.locator('.news-thumb').count(), 0);
    await f.leave();
    for (const [mode, pattern] of [['premium_required',/Premium/], ['unavailable',/disponible/], ['unsupported',/versión/]]) {
      f.mode = mode; await f.open(); await page.getByRole('status').filter({hasText:pattern}).waitFor(); await f.leave();
    }
    f.mode = 'offline'; await f.open(); await page.getByRole('button', {name:'Reintentar'}).waitFor();
    f.mode = 'normal'; await page.getByRole('button', {name:'Reintentar'}).click();
    await page.locator('.news-post').first().waitFor();
    f.mode = 'hold_source';
    await page.locator('.news-post').first().getByRole('button', {name:'Abrir publicación'}).click();
    await eventually(() => f.releaseSource, 'Source request should be pending');
    await f.leave(); f.releaseSource();
    await wait(100);
    expect.equal(await page.evaluate(() => state.view), 'chats');
    expect.equal(f.all('context').length, 0);
    f.mode = 'hold'; await f.open(); await eventually(() => f.release, 'Expected pending request');
    await page.evaluate(() => { state.account = 'other'; state.accountRevision++; go('chats'); });
    f.release(); const count = f.all('news_page').length;
    await wait(350); expect.equal(f.all('news_page').length, count);
    expect.equal(await page.getByText('Respuesta descartada').count(), 0);
    expect.equal(f.all('news_page').some(args => args.account === 'other'), false);
    await f.done();
    out.push({offlineRetry:true,closedIdle:true,cancelledSourceDiscarded:true,staleAccountDiscarded:true,unavailableStates:3,previewPreference:true});
    console.log(JSON.stringify(out,null,2));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
