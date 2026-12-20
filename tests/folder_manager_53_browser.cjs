const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const snapshot = {account:'qa', stage:'ready', language:'en', rtl:false, locked:false, connection:'online',
  accounts:[], appearance:{presentation:{},native:{folder_tags:false}}, lock:{}, settings:{font_size:12, bubbles:true, reduce_animations:true}};
const calls = [];
const chat = {id:-101, name:'Group', kind:'group'};
const archived = {id:99, name:'Archived', kind:'user'};
const emoji = ['5212133333999888811', '⭐'];
let folders = [{id:2, title:'Work ⭐', color:2, chats:[chat.id], emojis:[emoji]}, {id:3,title:'Shared', shared:true, chats:[chat.id]}];
const link = 'https://t.me/addlist/fixture';
let links = [];
function reply(name, args) {
  switch (name) {
    case 'state': return snapshot;
    case 'strings': return {};
    case 'folders': return folders;
    case 'archived': return [archived];
    case 'folder_overview': return {folders, all_chats:0, suggested:[], tags:false};
    case 'folder_details': {
      const current = folders.find(item => item.id === args.folder);
      return {id:args.folder,title:'',icon:'',color:null,include:current ? [chat] : [],exclude:[],rules:{},icons:['💬','🎮'],
        shared:false,emojis:[],title_limit:12,peer_limit:100,...current};
    }
    case 'reorder_folders': return folders = args.order.map(id => folders.find(f => f.id === id));
    case 'set_folder_tags': return args.enabled;
    case 'appearance': snapshot.appearance.native = args.values.native; return snapshot.appearance;
    case 'save_folder': {
      const id = args.folder || 4;
      const item = {id, title:args.title, emojis:args.emojis, color:args.color, chats:args.include};
      if (args.folder) folders = folders.map(f => f.id === id ? item : f); else folders.push(item);
      return {id, folders};
    }
    case 'folder_links': return {links, shareable:[chat]};
    case 'save_folder_link': return {links:links = [{title:args.title,peers:args.peers,url:link}],shareable:[chat]};
    case 'delete_folder_link': return {links:links = [],shareable:[chat]};
    case 'folder_leave_suggestions': return [chat];
    case 'delete_folder': return folders = folders.filter(f => f.id !== args.folder);
    case 'folder_link_preview': return {title:'Join', peers:[chat], folder:null};
    case 'join_folder_link': return folders;
    default: return [];
  }
}
const server = http.createServer(async (req, res) => {
  const route = new URL(req.url, 'http://localhost').pathname;
  if (route === '/events') {res.writeHead(200, {'Content-Type':'text/event-stream'}); res.write(': ready\n\n'); return;}
  if (route.startsWith('/api/')) {
    let body = ''; for await (const chunk of req) body += chunk;
    const name = route.slice(5), args = body ? JSON.parse(body) : {};
    calls.push([name, args]);
    const result = reply(name, args);
    res.writeHead(200, {'Content-Type':'application/json'});
    if (name === 'set_folder_tags' && !args.enabled) res.end(JSON.stringify({ok:false, error:'Rejected'}));
    else res.end(JSON.stringify({ok:true, result}));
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
    await page.goto('http://127.0.0.1:' + server.address().port + '/?t=qa&platform=iOS');
    await page.waitForFunction(() => state.stage === 'ready' && state.started);
    await page.evaluate(chat => { state.chats = [chat]; chatsMenu(); }, chat);
    const panel = page.locator('#sheet-layer');
    const click = text => panel.getByText(text, {exact:true}).click();
    const ready = async () => page.waitForFunction(() => document.querySelector('.folder-manager')?.getAttribute('aria-busy') === null);
    await click('Edit folders');
    await click('Create a folder');
    await panel.getByLabel('Folder name').fill('Friends');
    await click('Add chats');
    await click('Archived');
    await click('Done');
    await click('Save');
    await click('Friends');
    assert.deepEqual(matches('save_folder')[0].include, [99]);
    await click('Eliminar carpeta');
    assert.equal(matches('delete_folder').length, 0);
    await click('Back');
    await click('Eliminar carpeta');
    await click('Confirm');
    await panel.getByLabel('Move down · Work ⭐').click();
    await ready();
    assert.deepEqual(matches('reorder_folders').at(-1).order, [3,2]);
    await click('Show folder tags (Premium)');
    await ready();
    assert.equal(matches('set_folder_tags').at(-1).enabled, true);
    await click('Folder tags in the chat list');
    await ready();
    assert.deepEqual(matches('appearance').at(-1).values, {native:{folder_tags:true}});
    await panel.locator('.folder-open').last().click();
    await panel.getByLabel('Folder name').fill('New ⭐');
    await click('Groups');
    await panel.getByLabel('Folder color').selectOption('4');
    await click('Save');
    await ready();
    assert.deepEqual(matches('save_folder')[1].emojis, [emoji]);
    assert.equal(matches('save_folder')[1].rules.groups, true);
    assert.equal(matches('save_folder')[1].color, 4);
    await click('Shared');
    assert.equal(await panel.getByText('Groups', {exact:true}).count(), 0);
    await click('Share folder');
    await click('Create an invite link');
    await panel.getByLabel('Link name').fill('Fixture');
    await click('Group');
    await click('Save');
    await click('Fixture');
    assert.deepEqual(matches('save_folder_link')[0].peers, [chat.id]);
    await click('Delete link');
    assert.equal(matches('delete_folder_link').length, 0);
    await click('Confirm');
    await ready();
    await click('Back');
    await click('Leave folder');
    await click('Leave folder, keep the chats');
    await click('Confirm');
    await ready();
    assert.deepEqual(matches('delete_folder').at(-1).leave, []);
    await click('Join folder link');
    await panel.getByLabel('Invite link').fill(link);
    await click('Open');
    await click('Group');
    await click('Add folder');
    await ready();
    assert.deepEqual(matches('join_folder_link')[0].peers, [chat.id]);
    await page.setViewportSize({width:640,height:320});
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const inside = await panel.locator('.folder-manager').evaluate(el => el.scrollWidth <= el.clientWidth &&
      el.querySelector('.actions').getBoundingClientRect().bottom <= innerHeight + 1);
    assert.ok(inside);
    await click('Show folder tags (Premium)');
    await panel.getByText('Rejected').waitFor();
    assert.ok(await panel.getByLabel('Show folder tags (Premium)').isChecked());
    await panel.locator('.folder-open').first().click();
    await click('Eliminar carpeta');
    await page.evaluate(() => { state.accountRevision++; });
    await click('Confirm');
    await page.evaluate(async () => await api('barrier'));
    assert.equal(matches('delete_folder').length, 2);
    assert.deepEqual(errors, []);
    console.log('Folder CRUD, ordering, two tag settings, archived chats, emoji titles, links, restrictions and small screens OK');
  } catch (error) {
    console.error(await page.locator('#sheet-layer').innerText());
    throw error;
  } finally { await browser.close(); server.closeAllConnections(); server.close(); }
})().catch(error => { console.error(error); process.exit(1); });
