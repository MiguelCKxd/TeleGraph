// Synthetic accounts and packs, with the actual web UI and the Apple glass acknowledgement protocol.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const requests = [], errors = [];
const packs = (custom, count = 110) => Array.from({length: count}, (_, i) => ({
  id: String(9007199254740993n + BigInt(i)), emoji: custom, title: 'Moon ' + i,
  count: 40, cover: 'pack_' + (4000 + i) + '_-1', short_name: 'Moon_' + i,
}));
const docs = count => Array.from({length: count}, (_, i) => ({id: String(5800 + i), emoji: '🌙'}));
const snapshot = {account: 'a', stage: 'ready', language: 'en', rtl: false, locked: false,
  connection: 'online', accounts: [], appearance: {presentation: {}}, lock: {},
  settings: {font_size: 15, advanced_features: {native_liquid_glass: true}}};
function respond(name, payload) {
  switch (name) {
    case 'state': return snapshot;
    case 'strings': return {};
    case 'sticker_packs': return packs(payload.custom);
    case 'sticker_documents': return payload.pack === 'recent_emoji' ?
      [{id: null, standard: true, emoji: '🌙'}, ...docs(39)] : docs(40);
    case 'sticker_search': return {packs: [], documents: docs(5), next: payload.offset ? null : '5'};
    case 'sticker_suggestions': return docs(2);
    case 'sticker_library':
      if (payload.section === 'settings') return {current: '🌙'};
      if (payload.section === 'featured') return {packs: packs(false, 2).map(pack =>
        ({...pack, previews: docs(5), unread: true})), count: 2, unread: 2, next: null};
      return {packs: packs(payload.custom, 5), count: 5, next: null};
    case 'sticker_manage': return {ok: true};
    case 'appearance':
      Object.assign(snapshot.appearance.presentation, payload.values.presentation_changes);
      return snapshot.appearance;
    default: return [];
  }
}
const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, 'http://localhost').pathname;
  if (pathname === '/events') {
    res.writeHead(200, {'Content-Type': 'text/event-stream'}); res.write(': ready\n\n'); return;
  }
  if (pathname.startsWith('/api/')) {
    let body = '';
    req.on('data', chunk => body += chunk);
    req.on('end', () => {
      const name = pathname.slice(5), data = JSON.parse(body || '{}');
      requests.push({name, data});
      res.writeHead(200, {'Content-Type': 'application/json'});
      const finish = () => res.end(JSON.stringify({ok: true, result: respond(name, data)}));
      if (name === 'sticker_documents' && String(data.pack) === packs(false)[83].id) setTimeout(finish, 580);
      else if (name === 'sticker_documents' && String(data.pack) === packs(false)[48].id) setTimeout(finish, 205);
      else finish();
    });
    return;
  }
  if (pathname === '/sticker') {
    res.writeHead(200, {'Content-Type': 'image/svg+xml'});
    res.end('<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72"><circle cx="36" cy="36" r="30" fill="#ffce6b"/><circle cx="25" cy="30" r="4"/><circle cx="47" cy="30" r="4"/><path d="M22,45Q36,59 50,45" fill="none" stroke="black" stroke-width="3"/></svg>');
    return;
  }
  const file = path.join(web, pathname === '/' ? 'index.html' : pathname);
  fs.readFile(file, (error, data) => {
    if (error) {res.writeHead(404); res.end(); return;}
    res.writeHead(200, {'Content-Type': file.endsWith('.js') ? 'text/javascript' : file.endsWith('.css') ? 'text/css' : 'text/html'});
    res.end(data);
  });
});

(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await chromium.launch({headless: true, executablePath: process.env.CHROME || undefined});
  const page = await browser.newPage({viewport: {width: 402, height: 874}});
  page.setDefaultTimeout(5000);
  page.on('pageerror', err => errors.push(err.message));
  const shot = name => process.env.TG_PICKER_SCREENSHOTS ? page.screenshot({path: path.join(process.env.TG_PICKER_SCREENSHOTS, name + '.png')}) : null;
  try {
    await page.addInitScript(() => {
      window.packets = [];
      window.webkit = {messageHandlers: {tgNativeGlass: {postMessage(payload) {
        window.packets.push(payload);
        queueMicrotask(() => window.tgNativeGlass.acknowledge(payload.revision,
          payload.enabled ? payload.controls.map(control => control.id) : [], payload.session));
      }}}};
    });
    await page.goto('http://127.0.0.1:' + server.address().port + '/?platform=iOS&t=fixture');
    await page.waitForFunction(() => state.started);
    await page.evaluate(() => {
      source.close();
      state.open = {peer: 123, messages: [], chat: {id: 123}};
      document.getElementById('app').replaceChildren(composer());
      stickerPicker(true);
    });
    await page.waitForSelector('.picker-tabs.native-picker-mirror');
    await page.waitForSelector('.pack-jump img[src*="pack_4000_-1"]');
    await page.waitForSelector('.picker-feed .sticker-cell');
    assert.equal(await page.locator('.picker-feed .sticker-grid').first().evaluate(node => getComputedStyle(node).gridTemplateColumns.split(' ').length), 8);
    assert(requests.filter(req => req.name === 'sticker_documents').length <= 5, 'does not fetch entire library on open');
    const mirror = await page.evaluate(() => packets.at(-1));
    assert.deepEqual(mirror.controls.map(control => control.text), ['GIF', 'Stickers', 'Emojis']);
    assert(mirror.controls.every(control => control.showsText));
    assert(mirror.controls[2].selected);
    await page.evaluate(() => {
      const packet = packets.at(-1);
      tgNativeGlass.activate(packet.controls[1].id, packet.revision, packet.session);
    });
    await page.waitForSelector('.create-sticker');
    await page.evaluate(() => { state.settings.advanced_features.native_liquid_glass = false; tgNativeGlass.refresh(); });
    await page.waitForFunction(() => !document.querySelector('.native-glass-control'));
    await shot('web-open');
    const before = await page.locator('.sticker-panel').evaluate(node => node.clientHeight);
    await page.click('.picker-resize');
    await page.waitForFunction(height => document.querySelector('.sticker-panel').clientHeight > height + 200, before);
    await page.locator('.pack-jump[title="Moon 83"]').click();
    await page.waitForSelector('.picker-section:nth-child(86) [aria-busy="true"]');
    await page.locator('.pack-jump[title="Moon 48"]').click();
    await page.waitForSelector('.pack-jump[title="Moon 48"][aria-current]');
    await page.waitForFunction(() => document.querySelectorAll('.picker-section')[50].querySelector('.sticker-cell img[src]'));
    await page.waitForFunction(() => !document.querySelector('.picker-section:nth-child(86) [aria-busy="true"]'));
    assert.equal(await page.locator('.pack-jump[aria-current]').getAttribute('title'), 'Moon 48');
    assert(await page.evaluate(() => Math.abs(document.querySelector('.picker-scroll').scrollTop -
      document.querySelectorAll('.picker-section')[50].offsetTop) < 3));
    assert.equal(await page.locator('.picker-feed .sticker-grid').first().evaluate(node => getComputedStyle(node).gridTemplateColumns.split(' ').length), 5);
    await page.evaluate(() => { document.querySelector('.picker-scroll').scrollTop += 700; });
    await page.waitForFunction(() => Number(document.querySelector('.pack-jump[aria-current]').title.split(' ')[1]) > 48);
    assert(await page.locator('.picker-feed .sticker-cell').count() < 350, 'keeps only nearby art mounted');
    await shot('web-scroll');
    await page.fill('.picker-search input', 'moon');
    await page.waitForSelector('.picker-scroll > .btn:visible');
    await page.click('.picker-scroll > .btn');
    await page.waitForFunction(() => document.querySelectorAll('.picker-feed .sticker-cell').length === 10);
    await page.click('.picker-gear');
    await page.waitForSelector('.library-list .library-row');
    await page.waitForFunction(() => document.querySelector('.library-badge')?.textContent === '2');
    await shot('web-settings');
    await page.click('.library-row input');
    await page.click('.library-actions button:nth-child(2)');
    await page.click('.picker-confirm .danger');
    await page.waitForFunction(() => document.querySelectorAll('.library-row').length === 4);
    assert(requests.some(req => req.data.action === 'archive' && req.data.ids[0] === '9007199254740993' && req.data.account === 'a'));
    await page.click('.library-option');
    await page.waitForSelector('.library-samples img');
    await page.click('.library-row .primary');
    await page.waitForSelector('.library-row .primary:disabled');
    assert(requests.some(req => req.data.action === 'install'));
    await page.click('.library-back');
    await page.click('.library-back');
    await page.waitForSelector('.create-sticker');
    await page.click('.picker-tabs button:nth-child(3)');
    await page.click('.standard-emoji');
    await page.waitForSelector('.suggested-emoji');
    await page.click('.suggested-emoji');
    assert.deepEqual(await page.evaluate(() => [document.getElementById('field').value, state.customEmoji[123]?.[0]]),
      ['🌙', ['5800', '🌙', 0]]);
    await page.evaluate(() => {state.appearance.presentation.large_emoji = false;});
    assert.equal(await page.evaluate(() => bigEmoji({text: '🌙'})), null);
    assert(!requests.some(req => ['send', 'send_sticker', 'sticker_create'].includes(req.name)));
    assert.deepEqual(errors, []);
    console.log('Sticker picker. Apple bridge, lazy sections, search, archive, install and suggestions OK.');
  } catch (error) {
    console.error(errors);
    await shot('web-error');
    throw error;
  } finally { await browser.close(); server.closeAllConnections(); server.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
