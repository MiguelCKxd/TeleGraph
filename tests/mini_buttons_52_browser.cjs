// Exercise the real sandbox and postMessage bridge with a synthetic bot and no Telegram account.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const snapshot = {account:'qa', stage:'ready', language:'es', rtl:false, locked:false, connection:'online',
  accounts:[], appearance:{presentation:{}}, lock:{}, settings:{font_size:12, bubbles:true, reduce_animations:true}};
const writes = [];
const server = http.createServer(async (req, res) => {
  const route = new URL(req.url, 'http://localhost').pathname;
  if (route === '/events') {res.writeHead(200, {'Content-Type':'text/event-stream'}); res.write(': ready\n\n'); return;}
  if (route.startsWith('/api/')) {
    let body = ''; for await (const chunk of req) body += chunk;
    const args = body ? JSON.parse(body) : {};
    if (route === '/api/appearance') {
      assert.equal(args.account, 'qa'); writes.push(args.values);
      snapshot.appearance = {...snapshot.appearance, ...args.values};
    }
    const result = route === '/api/mini_app_open' ? {session:'local', url:'https://mini.example.org/test'}
      : route === '/api/state' ? snapshot : route === '/api/strings' ? {}
      : route === '/api/appearance' ? snapshot.appearance : [];
    res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify({ok:true, result})); return;
  }
  fs.readFile(path.join(web, route === '/' ? 'index.html' : route), (error, data) => {
    res.writeHead(error ? 404 : 200, {'Content-Type':route.endsWith('.js') ? 'text/javascript' : route.endsWith('.css') ? 'text/css' : 'text/html'});
    res.end(error ? '' : data);
  });
});
(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await chromium.launch({headless:true, executablePath:process.env.CHROME || undefined});
  const page = await browser.newPage({viewport:{width:390, height:844}});
  const errors = [], checks = [], measured = {};
  page.on('pageerror', error => errors.push(error.message));
  try {
    page.setDefaultTimeout(7500);
    await page.route('https://mini.example.org/**', route => route.fulfill({
      contentType:'text/html', body:'<body><p>Fixture</p></body>'
    }));
    await page.goto('http://127.0.0.1:' + server.address().port + '/?t=qa&platform=iOS');
    await page.waitForFunction(() => state.stage === 'ready' && state.started);
    await page.evaluate(() => openBotApp({id:42, name:'Fixture', bot_username:'fixture_bot', bot_has_main_app:true}));
    await page.locator('#sheet-layer .primary').click();
    const frame = page.frameLocator('.bot-app iframe');
    await frame.locator('p').waitFor();
    const actions = page.locator('.bot-app .actions').last();
    const post = (type, options) => frame.locator('body').evaluate((_, args) => {
      parent.postMessage(JSON.stringify({eventType:'web_app_setup_' + args[0] + '_button',eventData:args[1]}), '*');
    }, [type, options]);
    async function labels(expected) {
      await page.waitForFunction(texts => {
        const bar = document.querySelector('.bot-app .actions:last-child');
        return bar && JSON.stringify([...bar.children].map(node => node.textContent)) === JSON.stringify(texts);
      },expected);
      assert.equal(await actions.isVisible(), expected.length > 0);
    }
    await labels([]);
    await post('main', {is_visible:false});
    await post('secondary', {is_visible:false});
    await post('main', {is_visible:true,text:'Elegir'});
    await labels(['Elegir']);
    await post('secondary', {is_visible:true,text:'Volver'});
    await labels(['Elegir','Volver']);
    await post('main', {is_visible:false,text:'Elegir'});
    await labels(['Volver']);
    await post('secondary', {is_visible:'false',text:'Volver'});
    await labels([]);
    await post('main', {is_visible:true,text:'Comprar'});
    await labels(['Comprar']);
    await post('main', {is_visible:true,text:'\u200b'});
    await labels([]);
    await post('main', {is_visible:true,text:'Detalle'});
    await labels(['Detalle']);
    await frame.locator('p').evaluate(() => { location.hash = 'in-page'; });
    await labels(['Detalle']);
    await frame.locator('p').evaluate(() => { location.href='/next'; });
    await labels([]);
    await page.locator('.bot-app .actions').first().locator('button').first().click();
    assert.equal(await page.locator('.bot-app').count(),0);
    assert.deepEqual(errors,[]);
    console.log('Mini app buttons: 0 → 1 → 2 → 1 → 0, hidden labels, fragment, new document and dismissal OK');
  } finally {await browser.close(); server.closeAllConnections(); await new Promise(resolve => server.close(resolve));}
})().catch(error => {console.error(error); process.exitCode = 1;});
