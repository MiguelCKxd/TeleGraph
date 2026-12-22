// Changes go through the actual user controls and saveLook/API path.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const snapshot = {account:'qa', stage:'ready', language:'es', rtl:false, locked:false, connection:'online',
  accounts:[], appearance:{presentation:{}}, lock:{}, settings:{font_size:12, bubbles:true, reduce_animations:true}};
const writes = [], calls = [];
let available = true;
function designs() {
  return {current:'web',designs:[{name:'Web',id:'web',available:true},
    {name:'Moderno',id:'modern',available},{name:'Clásico',id:'classic',available:false}]};
}
const server = http.createServer(async (req, res) => {
  const route = new URL(req.url, 'http://localhost').pathname;
  if (route === '/events') {res.writeHead(200, {'Content-Type':'text/event-stream'}); res.write(': ready\n\n'); return;}
  if (route.startsWith('/api/')) {
    let body = ''; for await (const chunk of req) body += chunk;
    const args = body ? JSON.parse(body) : {};
    if (route === '/api/appearance') {
      assert.equal(args.account, 'qa'); writes.push(args.values);
      const look = snapshot.appearance;
      Object.assign(look.presentation,args.values.presentation_changes,args.values.presentation);
      if (args.values.color_stops) {
        look.color_stops = {...look.color_stops,...args.values.color_stops};
        for (const [k,v] of Object.entries(args.values.color_stops))
          if (k.startsWith('p:')) look.presentation[k.slice(2)] = v[0] || '';
      }
    }
    calls.push([route,args]);
    const result = route === '/api/designs' || route === '/api/design' ? designs()
      : route === '/api/languages' ? [['es','Español'],['sq','Shqip'],['de','Deutsch']]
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
  const page = await browser.newPage({viewport:{width:390, height:844},hasTouch:true});
  const errors = [], checks = [], measured = {};
  page.on('pageerror', error => errors.push(error.message));
  page.setDefaultTimeout(4500);
  const apiCalls = key => calls.filter(([route]) => route === '/api/'+key);
  const sheet = page.locator('#sheet-layer');
  const menu = page.locator('.bar button[aria-label="More options"]');
  const tab = key => page.evaluate(k => {state.settingsTab=k; go('settings');},key);
  const settle = () => page.evaluate(() => appearanceWrites);
  const visit = async platform => {
    await page.goto('http://127.0.0.1:'+server.address().port+'/?t=test&platform='+platform);
    await page.waitForFunction(() => state.started);
    await page.evaluate(() => source.close());
  };
  try {
    for (const platform of ['iOS','Android']) {
      const count = apiCalls('design').length;
      available = false; await visit(platform);
      await menu.click(); assert.equal(await sheet.getByText('Diseños',{exact:true}).count(),0);
      available = true; await visit(platform);
      const requests = apiCalls('designs').length;
      await menu.click(); await sheet.getByText('Diseños',{exact:true}).click();
      assert.equal(await sheet.getByText('Clásico').count(),0);
      await sheet.getByText('✓ Web').click();
      assert.equal(apiCalls('design').length,count);
      await menu.click(); await sheet.getByText('Diseños',{exact:true}).click();
      await sheet.getByText('Moderno').click();
      await page.waitForFunction(() => !document.getElementById('sheet-layer').firstElementChild);
      assert.equal(apiCalls('designs').length,requests);
      assert.equal(apiCalls('design').length,count+1);
      assert.equal(apiCalls('design').at(-1)[1].design,'modern');
    }
    await visit('iOS');
    await tab('chats');
    const choices = page.locator('select[aria-label="Translation language"]');
    assert.equal(await choices.inputValue(),'ask');
    await choices.selectOption('fixed');
    await sheet.getByText('Cancelar').click();
    assert.equal(writes.length,0);
    await choices.selectOption('fixed');
    assert.equal(await sheet.getByText('Deutsch').count(),0);
    await sheet.getByText('Shqip').click(); await settle();
    assert.equal(await page.evaluate(() => chooseLanguage('Test', code => code)),'sq');
    await choices.selectOption('auto'); await settle();
    assert.deepEqual(await page.evaluate(() => ['es-419','ca-valencia','zh-Hans','en'].map(code => {
      state.language=code;return preferredTranslation();
    })),['es','ca','zh','en']);
    await choices.selectOption('ask'); await settle();
    await page.evaluate(() => chooseLanguage('Test', v => {window.target=v;}));
    await sheet.getByText('Français').click();
    assert.equal(await page.evaluate(() => window.target),'fr');
    await tab('accessibility');
    const set = async (field,value) => {
      const input=page.locator('[data-gesture="'+field+'"] input[type=number]');
      await input.fill(String(value)); await input.dispatchEvent('change'); await settle();
    };
    assert.deepEqual(await page.evaluate(() => [gestureValue('double_tap_ms',320),swipeDistance(56),dragDistance(14)]),[320,56,14]);
    await set('double_tap_ms',610); await set('long_press_ms',225);
    await set('drag_threshold',7); await set('swipe_threshold',180); await set('edge_width',55);
    assert.deepEqual(await page.evaluate(() => [gestureValue('double_tap_ms',320),swipeDistance(60),dragDistance(14)]),[610,108,7]);
    assert.deepEqual(await page.evaluate(async () => {
      let calls=0;
      const hold = holdContextMenu(() => calls++,550);
      const node = document.body;
      const ev = {touches:[{}],currentTarget:node};
      hold.events.ontouchstart(ev);
      await new Promise(resolve=>setTimeout(resolve,300));
      hold.events.ontouchend();
      const first=calls;
      hold.events.ontouchstart(ev); hold.events.ontouchcancel();
      await new Promise(resolve=>setTimeout(resolve,300));
      return [first,calls];
    }),[1,1]);
    await page.getByText('Reset gestures',{exact:true}).click(); await settle();
    assert.equal(await page.evaluate(() => swipeDistance(60)),60);
    assert.equal(snapshot.appearance.presentation.translation_language,'sq');
    await page.setViewportSize({width:320,height:680}); await tab('appearance');
    const key='p:outgoing_text_color';
    const picker=page.locator('[data-ramp="'+key+'"]');
    await picker.evaluate(el => {el.closest('details').open=true;});
    await picker.click();
    const add=sheet.locator('button[aria-label="Add"]');
    for(let i=0;i<3;i++) await add.click();
    assert.equal(await add.count(),0);
    const stops=['#123456','#abcdef','#6789ab','#cdef12'];
    for(let i=0;i<4;i++) await sheet.locator('input[type=color]').nth(i).fill(stops[i]);
    await sheet.getByText('Guardar').click(); await settle();
    assert.deepEqual(writes.at(-1),{color_stops:{[key]:stops}});
    assert.equal(await page.evaluate(() => document.documentElement.hasAttribute('data-ramp-outgoing-text')),true);
    await picker.evaluate(el => {el.closest('details').open=true;});
    await picker.click(); assert.equal(await sheet.locator('input[type=color]').count(),4);
    await sheet.getByText('Cancelar').click(); await settle();
    assert.deepEqual(snapshot.appearance.color_stops[key],stops);
    const tails = page.locator('[data-presentation-key="bubble_tails"] [role=switch]');
    await tails.evaluate(el => {el.closest('details').open=true;});
    assert.equal(await tails.getAttribute('aria-checked'),'false');
    await tails.click(); await settle();
    assert.equal(snapshot.appearance.presentation.bubble_tails, true);
    assert.equal(await page.locator('.presentation-preview .has-tail').count(),2);
    assert.deepEqual(await page.evaluate(() => {
      const row = h('div',{class:'msg'});
      const date = +new Date(2026,1,1,12)/1000;
      const base = {id:1,sender_id:1, date, out:false, text:'Hi'};
      const cases = [{date:date+599},{date:date+600},{sender_id:2},{out:true},{service:true},{round:true},{kind:'sticker'}];
      const result = cases.map(change => {
        shapeBubble(row,base,null,{...base,id:2,...change});
        return row.classList.contains('has-tail');
      });
      const midnight = +new Date(2026,1,2,0)/1000;
      result.push(joinedBubbles({...base,date:midnight-1},{...base,date:midnight}));
      for (const change of [{kind:'sticker'},{round:true},{keyboard:[1]},{service:true},{reactions:['OK']}]) {
        shapeBubble(row,{...base,...change},base,null);
        result.push(row.classList.contains('has-tail'));
      }
      return result;
    }),[false,true,true,true,true,true,false,false,false,false,false,false,true]);
    await tails.click(); await settle();
    assert.equal(await page.locator('.presentation-preview .has-tail').count(),0);
    await tab('customization');
    const edit = name => page.locator('[data-edit-menu="'+name+'"]').click();
    const commit = async () => { await sheet.getByText('Guardar',{exact:true}).click(); await settle(); };
    const entries = sheet.locator('.edit-actions [data-action]');
    for (const name of ['chat','message','conversation','chats','message_selection','contact_selection','chat_selection','news']) {
      const mark=writes.length;
      await edit(name);
      assert.ok(await entries.count()>=3);
      await entries.first().locator('.action-name').click();
      await sheet.getByText('Cancelar',{exact:true}).click();
      assert.equal(mark,writes.length);
    }
    await edit('chats');
    await entries.first().locator('.menu-grip').scrollIntoViewIfNeeded();
    const grip=await entries.first().locator('.menu-grip').boundingBox();
    const second=await entries.nth(1).boundingBox();
    await page.mouse.move(grip.x+9,grip.y+9); await page.mouse.down();
    await page.mouse.move(grip.x+9,second.y+second.height-2,{steps:10}); await page.mouse.up();
    assert.equal(await entries.first().getAttribute('data-action'),'downloads');
    await sheet.locator('[data-action="contacts"] .action-name').click();
    assert.equal(await sheet.locator('[data-action="settings"] .action-name').isDisabled(),true);
    await page.route('**/api/appearance',r => r.fulfill({status:503,body:JSON.stringify({ok:false,error:'offline'})}),{times:1});
    await commit();
    assert.equal(await sheet.isVisible(),true);
    assert.equal(await entries.first().getAttribute('data-action'),'downloads');
    await commit();
    assert.match(snapshot.appearance.presentation.menu_chats,/^downloads,folders,-contacts,/);
    await page.evaluate(()=>chatsMenu());
    assert.equal(await sheet.locator('.item').first().textContent(),'Descargas');
    assert.equal(await sheet.getByText('Contactos',{exact:true}).count(),0);
    await sheet.getByText('Cancelar',{exact:true}).click();
    await edit('chats'); await sheet.getByText('Restablecer',{exact:true}).click(); await commit();
    assert.equal(snapshot.appearance.presentation.menu_chats,'');
    await edit('message');
    await sheet.getByText('○ Featured actions',{exact:true}).click();
    const pinned=sheet.locator('.edit-featured [data-action]');
    assert.equal(await pinned.count(),3);
    await pinned.nth(2).locator('[aria-label^="Remove highlight"]').click();
    await commit();
    assert.equal(snapshot.appearance.presentation.menu_top_message,'reply,copy');
    for (const protect of [true,false]) {
      await page.evaluate(protectedMessage=>{
        const msg={id:12, text:'qa',out:false, sender:'QA',protected:protectedMessage};
        state.open={peer:100,chat:{id:100,name:'QA',kind:'user'},messages:[msg]};
        messageMenu(msg);
      },protect);
      const top=sheet.locator('.menu-featured .item');
      assert.equal(await top.count(),protect?1:2);
      assert.equal(await sheet.getByText('Copy text',{exact:true}).count(),protect?0:1);
      const widths=await top.evaluateAll(btns=>btns.map(b=>b.getBoundingClientRect().width/b.parentNode.getBoundingClientRect().width));
      assert.ok(widths.every(v=>v>(protect ? .94 : .45)));
      await sheet.getByText('Cancelar',{exact:true}).click();
      await page.evaluate(()=>{state.open=null;});
    }
    assert.deepEqual(await page.evaluate(() => {
      const row = h('div', {}); let picked=0;
      const drag = state.appearance.presentation.drag_threshold;
      state.appearance.presentation.drag_threshold=48;
      const previous = state.appearance.swipe_right;
      state.appearance.swipe_right='archive';
      swipeChatRow(row,()=>{++picked;return {id:7};});
      function touch(el,type,x) {
        const point=new Touch({identifier:1,target:el,clientX:x,clientY:120});
        el.dispatchEvent(new TouchEvent(type,{touches:/end|cancel/.test(type)?[]:[point],changedTouches:[point]}));
      }
      touch(row,'touchstart',100); touch(row,'touchmove',167);
      const moved=!!row.style.transform;
      touch(row,'touchmove',103); touch(row,'touchend',103);
      touch(row,'touchstart',100); touch(row,'touchmove',167); touch(row,'touchend',100);
      state.appearance.presentation.drag_threshold=drag;
      state.appearance.swipe_right=previous;
      const msg={id:20,text:'QA',sender:'QA',date:456};
      state.open={peer:100,chat:{id:100,kind:'user'},messages:[msg]};
      const el=messageNode(msg);
      touch(el,'touchstart',200); touch(el,'touchmove',100);
      const ready=el.classList.contains('swipe-ready');
      touch(el,'touchcancel',100);
      state.open=null;
      return [moved,picked,ready,el.style.transform,el.style.transition,el.classList.contains('swipe-ready')];
    }),[true,0,true,'','',false]);
    await page.evaluate(()=>saveLook({presentation_changes:{
      menu_message:'-reply_photo,reply,copy,-select_album',menu_top_message:'reply_photo,copy,reply'
    }}));
    await edit('message');
    await sheet.locator('.edit-featured [aria-label^="Bajar"]').first().click();
    await commit();
    assert.equal(snapshot.appearance.presentation.menu_top_message,'reply_photo,reply,copy');
    await edit('message');
    await sheet.getByText('Restablecer',{exact:true}).click();
    await commit();
    assert.equal(snapshot.appearance.presentation.menu_message,'-reply_photo,-select_album');
    assert.equal(snapshot.appearance.presentation.menu_top_message,'reply_photo');
    assert.deepEqual(errors,[]);
    console.log('OK: Web designs, translation targets, gestures, gradients, menus, highlights and bubble tails');
  } finally {await browser.close();server.closeAllConnections();await new Promise(resolve=>server.close(resolve));}
})().catch(err=>{console.error(err);process.exitCode=1;});
