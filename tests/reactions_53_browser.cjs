// Real Web UI with synthetic metadata, isolated from Telegram and personal accounts.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const snapshot = {account:'qa', stage:'ready', language:'en', rtl:false, locked:false, connection:'online',
  accounts:[], appearance:{presentation:{}}, lock:{}, settings:{font_size:12, bubbles:true, reduce_animations:true}};
const calls = [];
const scheduled = Math.floor(Date.now()/1000) + 3600;
const server = http.createServer(async (req, res) => {
  const route = new URL(req.url, 'http://localhost').pathname;
  if (route === '/events') {res.writeHead(200, {'Content-Type':'text/event-stream'}); res.write(': ready\n\n'); return;}
  if (route.startsWith('/api/')) {
    let body = ''; for await (const chunk of req) body += chunk;
    calls.push([route.slice(5), body ? JSON.parse(body) : {}]);
    const input = calls.at(-1)[1];
    const result = route === '/api/unread_reactions' ? (input.action === 'next' ? {id: 5, count:2} : {count:input.action === 'seen' ? 1 : 0}) : route === '/api/state' ? snapshot : route === '/api/strings' ? {} :
      route === '/api/reaction_list' ? {people:[{name:'Ada',peer:55,date:1000}],total:2,next:input.offset?null:'page2'} :
      route === '/api/message_read_details' ? {readers:[{id:55,date:1000}]} :
      route === '/api/scheduled' ? [{id:5,text:'Later',words:'Later',scheduled}] : [];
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
  const page = await browser.newPage({viewport:{width:360, height:680}});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  try {
    page.setDefaultTimeout(5000);
    await page.goto('http://127.0.0.1:' + server.address().port + '/?t=qa&platform=iOS');
    await page.waitForFunction(() => state.stage === 'ready' && state.started);
    await page.evaluate(() => {
      const open = state.open = {peer:20, chat:{kind:'user',reactions:2}, messages:[{id:5,unseen_reaction:true},{id:6}]};
      state.view = 'chat';
      const box = h('div', {id:'scroll',style:'overflow:auto;height:300px;width:300px'},
        h('div',{style:'height:800px'}), h('article',{id:'m5',tabindex:0},h('div',{class:'reactions'}, 'Like')),
        h('div',{style:'height:800px'}));
      document.getElementById('app').replaceChildren(box, reactionButton(open));
      updateReactionButton();
    });
    const heart = page.locator('#next-reaction');
    await heart.click();
    await page.waitForFunction(() => state.open.chat.reactions === 1);
    assert.deepEqual(calls.filter(([n]) => n === 'unread_reactions').map(([,v]) => [v.action,v.ids]), [['next',[]],['seen',[5]]]);
    await heart.click({button:'right'});
    await page.getByText('Mark all reactions as read',{exact:true}).click();
    await heart.waitFor({state:'hidden'});
    assert.equal(calls.filter(([n])=>n==='unread_reactions').length,3);
    const item = text => page.locator('#sheet-layer:not([hidden])').getByText(text,{exact:true});
    await page.evaluate(() => {
      Object.assign(state.open.chat,{id:20,kind:'group'});
      const message = {id:5, out:true, read:true, date:Date.now()/1000, reactions:[['❤',2,false]], text:'Delivered'};
      state.open.messages = [message];
      const box = document.getElementById('app');
      box.replaceChildren(messageReactions(message,20),composer());
      document.getElementById('field').value = 'Draft';
    });
    await page.locator('.reaction').click({button:'right'});
    await item('Next page').click();
    await item('Cancelar').click();
    assert.deepEqual(calls.filter(([n]) => n === 'reaction_list').map(([,v])=>v.offset),['','page2']);
    assert(!calls.some(([n]) => n === 'react'));
    await page.locator('.reaction').click();
    await page.evaluate(()=>messageMenu(state.open.messages[0]));
    await item('Read time').click();
    await page.waitForFunction(()=>document.body.textContent.includes('Read at'));
    assert.equal(calls.find(([n])=>n==='message_read_details')[1].group,true);
    assert.equal(calls.filter(([n])=>n==='react').length,1);
    await page.evaluate(()=>scheduledList(state.open.chat));
    await page.locator('#sheet-layer .item').filter({hasText:'Later'}).click();
    await item('Editar').click();
    assert.equal(await page.locator('#field').inputValue(),'Later');
    await page.fill('#field','Updated');
    await page.evaluate(()=>send());
    assert.equal(await page.locator('#field').inputValue(),'Draft');
    assert(!calls.some(([n]) => n==='edit' || n==='send'));
    const edit = calls.find(([n])=>n==='scheduled_edit')[1];
    assert.equal(edit.text,'Updated');
    assert.equal(Date.parse(edit.schedule),scheduled*1000);
    await page.evaluate(()=>scheduledList(state.open.chat));
    await page.locator('#sheet-layer .item').filter({hasText:'Later'}).click();
    await item('Schedule message').click();
    await item('Guardar').click();
    await page.locator('#sheet-layer .item').filter({hasText:'Later'}).waitFor();
    assert.deepEqual(Object.keys(calls.filter(([n])=>n==='scheduled_edit')[1][1]).sort(),['id','peer','schedule']);
    assert.deepEqual(errors,[]);
    console.log('Reactions: centering, visibility acknowledgement, long press menu and reset OK');
  } finally { await browser.close(); server.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
