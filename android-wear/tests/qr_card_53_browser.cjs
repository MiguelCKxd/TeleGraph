// Run with Playwright, PYTHON pointing to the project Python and PYTHONPATH including src.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const [mine, theirs] = JSON.parse(execFileSync(process.env.PYTHON || 'python3', ['-c', [
  'from tg_ascii_mobile.qr_card import qr_code_matrix, COLORS',
  'import json',
  'print(json.dumps([dict(link=link, label=link.split("/")[-1], colors=COLORS, matrix=qr_code_matrix(link))',
  ' for link in ("https://t.me/qr_fixture_self", "tg://user?id=123000")]))',
].join('\n')]));
const snapshot = {account:'qa', stage:'ready', language:'en', rtl:false, locked:false, connection:'online',
  accounts:[{key:'qa', current:true, alias:'Test'}], appearance:{presentation:{},native:{}}, lock:{},
  settings:{font_size:12, bubbles:true, reduce_animations:true}};
const chat = {id:123000, name:'Test User', kind:'user'};
const gift = {id:'1234567890123456789', title:'Example gift', colors:['#102030','#384995']};
const calls = [], staged = [];
let style = null, scan = {text:theirs.link}, rejectStyle = false;
function reply(name, args) {
  switch (name) {
    case 'state': return snapshot;
    case 'strings': return {};
    case 'profile': return chat;
    case 'qr_code': return args.peer ? {...theirs, mine:false} : {...mine, mine:true, style};
    case 'set_qr_style': return style = args.style;
    case 'qr_gifts': return [gift];
    case 'qr_export': return {opened:true};
    case 'scan_qr': return scan;
    case 'qr_person': return scan.text.startsWith('tg://user') ? {chat} : {link:scan.text};
    case 'sticker_documents': return [...['🌳','😀','💚','✨','🍀','😄','🌞'].map(emoji => ({emoji,standard:true})),
      {id:'555555555555555555',emoji:'🎂'}];
    default: return [];
  }
}
const server = http.createServer(async (req, res) => {
  const route = new URL(req.url, 'http://localhost').pathname;
  if (route === '/events') {res.writeHead(200, {'Content-Type':'text/event-stream'}); res.write(': ready\n\n'); return;}
  if (route === '/upload') {
    const body = []; for await (const chunk of req) body.push(chunk);
    staged.push(Buffer.concat(body));
    res.end(JSON.stringify({ok:true,result:{key:'local_' + staged.length}}));
    return;
  }
  if (route.startsWith('/api/')) {
    let body = ''; for await (const chunk of req) body += chunk;
    const name = route.slice(5), args = body ? JSON.parse(body) : {};
    calls.push([name, args]);
    res.writeHead(200, {'Content-Type':'application/json'});
    if (name === 'set_qr_style' && rejectStyle) {res.end(JSON.stringify({ok:false, error:'Rejected'})); return;}
    const result = reply(name, args);
    if (name === 'set_qr_style') await new Promise(resolve => setTimeout(resolve, 40));
    res.end(JSON.stringify({ok:true,result}));
    return;
  }
  fs.readFile(path.join(web, route === '/' ? 'index.html' : route), (error, data) => {
    res.writeHead(error ? 404 : 200, {'Content-Type':route.endsWith('.js') ? 'text/javascript' : route.endsWith('.css') ? 'text/css' : 'text/html'});
    res.end(error ? '' : data);
  });
});
(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await chromium.launch({headless:true, executablePath:process.env.CHROME || undefined});
  const page = await browser.newPage({viewport:{width:360,height:640}});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const matches = name => calls.filter(([call]) => call === name).map(([,args]) => args);
  try {
    page.setDefaultTimeout(4000);
    const start = async platform => {
      await page.goto('http://127.0.0.1:' + server.address().port + '/?t=qa&platform=' + platform);
      await page.waitForFunction(() => state.stage === 'ready' && state.started);
    };
    await start('iOS');
    const panel = page.locator('#sheet-layer');
    const click = label => panel.getByRole('button', {name:label, exact:true}).click();
    const card = panel.locator('.qr-card');
    const own = async () => {
      await page.evaluate(() => {
        state.me = {first:'QA'};
        document.getElementById('app').replaceChildren(myProfileSection());
      });
      await page.locator('#app').getByText('QR code', {exact:true}).click();
      await card.getByText(mine.link).waitFor();
    };
    const saved = () => page.evaluate(() => qrStyleWrite);
    const checkWidth = async () => assert.equal(await card.evaluate(node => node.scrollWidth <= node.clientWidth + 1),true);
    await own();
    await checkWidth();
    await click('Colors');
    assert.equal(await panel.locator('.qr-tile').count(), 30);
    await panel.evaluate(node => [1,2,3,7].forEach(i => node.querySelectorAll('.qr-tile')[i].click()));
    await saved();
    assert.equal(style.color, 7);
    assert.equal(matches('set_qr_style').length, 1);
    rejectStyle = true;
    await click('Colors 2');
    await card.getByText('Rejected').waitFor();
    await saved();
    assert.equal(await card.getByLabel('Colors 8', {exact:true}).getAttribute('aria-pressed'),'true');
    rejectStyle = false;
    await click('Colors');
    for (const emoji of ['🌳','😀','💚','✨','🍀','😄','🌞','🎂']) {
      await click('Emoji');
      await panel.locator('.sticker-cell[title="' + emoji + '"]').first().click();
      await card.getByText(mine.link).waitFor();
    }
    await saved();
    assert.equal(style.emojis.length,6);
    assert.equal(style.emojis.at(-1).emoji_id,'555555555555555555');
    await click('Remove emoji 🎂');
    await click('Emoji'); await page.keyboard.press('Escape');
    await card.getByText(mine.link).waitFor();
    await checkWidth();
    await click('Save');
    await card.getByText('Image saved to Photos.').waitFor();
    assert.equal(matches('qr_export')[0].action, 'save_gallery');
    assert.equal(staged[0].subarray(1,4).toString(), 'PNG');
    await click('Remove emoji'); await saved();
    assert.deepEqual(style,{kind:'color', color:7});
    await click('Gifts');
    await click(gift.title); await saved();
    assert.equal(style.gifts[0].id, gift.id);
    await click('Cerrar');
    await own();
    await click('Remove gift'); await saved();
    assert.equal(style,null);
    await click('Scan QR code'); await click('Camera');
    await page.waitForFunction(() => state.view === 'profile' && !state.profile?.loading);
    await page.locator('#app').getByText('QR code', {exact:true}).click();
    await card.getByText(theirs.link).waitFor();
    assert.equal(matches('qr_code').at(-1).peer, chat.id);
    assert.equal(await panel.getByText('Colors').count(),0);
    await page.setViewportSize({width:640,height:320});
    await checkWidth();
    const share = page.waitForResponse(response => response.url().endsWith('/api/qr_export'));
    await click('Share…'); await share;
    assert.equal(matches('qr_export')[1].action, 'share');
    if (process.env.QA_QR_DIR) staged.forEach((value,i) => fs.writeFileSync(path.join(process.env.QA_QR_DIR, 'qr' + i + '.png'), value));
    scan = {text:'tg://login?token=testing',login:true};
    await click('Scan QR code'); await click('Camera');
    await panel.getByText('Confirm', {exact:true}).waitFor();
    await page.evaluate(() => state.accountRevision++);
    await click('Confirm');
    assert.equal(matches('approve_login').length,0);
    assert.equal(matches('qr_person').length,1);
    await page.evaluate(() => {
      state.profile.card = {contact_hidden_actions:['share']};
      render();
    });
    assert.equal(await page.locator('#app').getByText('QR code', {exact:true}).count(),0);
    await start('');
    await own();
    const download = page.waitForEvent('download');
    await click('Save');
    const png = await download;
    assert.equal(png.suggestedFilename(), 'TeleGraph-QR.png');
    assert.equal(await png.failure(), null);
    await png.delete();
    assert.equal(staged.length,2);
    assert.deepEqual(errors,[]);
    console.log('Own/contact QR, colours, emoji, gifts, scanner, account guards, native export and local PNG download OK');
  } finally { await browser.close(); server.closeAllConnections(); server.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
