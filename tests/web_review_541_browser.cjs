// Real browser, real EventSource, synthetic loopback RPC. Run from the mobile repository.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const http = require('node:http');
const path = require('node:path');
const {chromium} = require('playwright');
const web = path.resolve(__dirname, '../src/tg_ascii_mobile/web');
const chat = (id, name = 'Chat ' + id) => ({id, name, kind:id === 1 ? 'channel' : 'user', preview:'Original'});
const msg = (id, text = 'Mensaje ' + id) => ({id, text, date:1700000000 + id, sender:'QA', sender_id:2, kind:'text'});
const photo = id => ({...msg(id), visual:true, kind:'image', caption:'Foto ' + id, w:160, h:120});
const draft = text => ({text, formats:[], custom:[], files:[], reply:null});
const summary = n => ({total:n, chats:n, unmuted:!!n});
const job = {id:'local', account:'a', peer:2, message_id:7, name:'qa.txt', state:'ready', revision:1, attempt:1, bytes:20, total:20};
function model() {
  return {state:{account:'a', accounts:[{key:'a', label:'A'},{key:'b', label:'B'}], stage:'ready', locked:false,
    settings:{font_size:12, reduce_animations:true, bubbles:true}, connection:'online', language:'es', appearance:{}, lock:{}},
    chats:[chat(1),chat(2)], archived_unread:summary(2), strings:{}, open:({peer})=>({peer,chat:chat(peer),
      messages:peer===1?[]:[msg(1),msg(2)], draft:draft(''), outbox:{items:[]},can_send:true}),
    older:{messages:[]}, download_status:{account:'a',revision:1,items:[job]}, download_delete:true, app_hidden:true,
    app_visible:{locked:false}, take_notification_chat:null, designs:{current:'web'}, call_state:null, group_call_state:null};
}
async function run(browser,platform) {
  let data=model(), stream, packet=0;
  const calls=[], gates=new Map(), failures=[], errors=[], results={};
  let failNext=null;
  const check=(name,value,wanted)=>{
    results[name]=value;
    try {assert.deepEqual(value,wanted);} catch {failures.push(name);}
  };
  const hold=name=>{
    const reached=Promise.withResolvers(), resume=Promise.withResolvers();
    gates.set(name,{reached,resume});
    return {async wait(){
      const timeout=setTimeout(()=>reached.reject(new Error('Missing '+name)),5000);
      try {await reached.promise;} finally {clearTimeout(timeout);}
    }, release:()=>resume.resolve()};
  };
  const server=http.createServer(async(req,res)=>{
    const file=new URL(req.url,'http://127.0.0.1').pathname.slice(1)||'index.html';
    if(file==='events'){
      stream=res; res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-store'});
      res.write('retry: 150\n: online\n\n');return;
    }
    if(file.startsWith('api/')){
      const name=file.slice(4);
      let body=''; for await (const chunk of req) body+=chunk;
      const args=JSON.parse(body||'{}');
      calls.push(name);
      const value=typeof data[name]==='function'?data[name](args):data[name]===undefined?[]:data[name];
      const failed=failNext===name;
      if(failed)failNext=null;
      const response=JSON.stringify(failed?{ok:false,error:'Sin servicio QA'}:{ok:true,result:value});
      const gate=gates.get(name);
      if(gate){gates.delete(name);gate.reached.resolve();await gate.resume.promise;}
      res.writeHead(200,{'Content-Type':'application/json'}); res.end(response); return;
    }
    if(file==='media'){
      res.writeHead(200,{'Content-Type':'image/svg+xml'});
      res.end('<svg xmlns="http://www.w3.org/2000/svg" width="160" height="120"><rect width="160" height="120" fill="teal"/></svg>');return;
    }
    if(/^(vendor\/)?[\w.]+\.(js|html|css)$/.test(file)){
      const content=await fs.readFile(path.join(web,file));
      res.writeHead(200,{'Content-Type':file.endsWith('.js')?'text/javascript':file.endsWith('.css')?'text/css':'text/html'});
      res.end(content);return;
    }
    res.writeHead(404);res.end();
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const origin='http://127.0.0.1:'+server.address().port;
  const page=await browser.newPage({viewport:{width:375,height:720},hasTouch:true,isMobile:true,reducedMotion:'reduce'});
  page.setDefaultTimeout(5000);
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',route=>new URL(route.request().url()).origin===origin ? route.continue():route.abort());
  const paint=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
  const start=async()=>{
    await page.goto(origin+'/?t=qa&platform='+platform);
    await page.waitForFunction(()=>state.started&&source.readyState===1&&!resyncing);
    await page.evaluate(()=>source.addEventListener('message',e=>window.received=JSON.parse(e.data).seq));
    await paint();
  };
  async function emit(type,payload,account='a') {
    stream.write('data: '+JSON.stringify({type,data:payload,account,seq:++packet})+'\n\n');
    await page.waitForFunction(n=>window.received===n,packet);
  }
  const open=peer=>page.evaluate(async id=>{await openChat(id);},peer);
  const items=()=>page.evaluate(()=>state.open.messages.map(m=>m.text));
  const join=()=>page.evaluate(()=>[document.querySelector('#chat-status').textContent,
    !document.querySelector('#join-bar').hidden,document.querySelector('.composer').hidden]);
  const badge=()=>page.locator('.archive-row .badge').allTextContents();
  try {
    let gate=hold('chats');
    await start();await gate.wait();
    await emit('chat',{...chat(3),preview:'Nuevo'});
    await emit('chat_patch',{...chat(2),preview:'Cambio'});
    gate.release();
    await page.waitForFunction(()=>state.chats.some(c=>c.id===1));await paint();
    check('listDuringFetch',await page.evaluate(()=>state.chats.map(c=>[c.id,c.preview])),[[3,'Nuevo'],[1,'Original'],[2,'Cambio']]);
    check('archiveCold',await badge(),['2']);
    await emit('archived_unread',summary(7));
    await emit('chats',[]);
    await paint();
    check('archiveOnly',await badge(),['7']);
    await emit('chats',data.chats);
    await paint();
    data.state.account='b'; data.archived_unread=summary(0);
    gate=hold('chats');
    let transition=page.evaluate(()=>resync());await gate.wait();
    check('accountPending',await page.locator('#chatlist .peer-open').allTextContents(),[]);
    gate.release();await transition;await paint();
    check('archiveAccountB',await badge(),[]);
    data.state.account='a'; data.archived_unread=summary(4);
    await page.evaluate(()=>resync());await paint();
    check('archiveRestored',await badge(),['4']);
    gate=hold('archived_unread');
    data.archived_unread=summary(3);
    await page.evaluate(()=>resync());await paint();
    await emit('archived_unread',summary(8));
    gate.release();await paint();
    check('archiveNewerThanFetch',await badge(),['8']);
    const historySize=await page.evaluate(()=>history.length);
    await page.locator('.archive-row').press('Enter');
    await page.waitForFunction(()=>state.view==='archived');
    check('singleArchiveNavigation',await page.evaluate(()=>history.length)-historySize,1);
    await page.evaluate(()=>back(false));await paint();
    gate=hold('open');
    let task=open(1);await gate.wait();
    await emit('header',{peer:1,status:'Canal local',can_join:true,can_send:false});
    await emit('history_error',{peer:1,error:'Sin red QA'});
    gate.release();await task;
    check('earlyHeader',await join(),['Canal local',true,true]);
    check('earlyFailure',await page.locator('#messages').innerText().then(s=>s.includes('Sin red QA')&&s.includes('Reintentar')),true);
    await emit('history_error',{peer:1,error:'Sin red QA'});
    failNext='open';
    await page.locator('#messages button').click();
    await page.waitForFunction(()=>!state.openingChat);await paint();
    check('retryAfterRpcFailure',await page.locator('#messages button').allTextContents(),['Reintentar']);
    await emit('header',{peer:1,status:'Canal local',can_join:true,can_send:false});
    await page.setViewportSize({width:860,height:390});await paint();
    check('joinAfterRotation',await join(),['Canal local',true,true]);
    await page.setViewportSize({width:375,height:720});await paint();
    gate=hold('open');task=open(2);await gate.wait();
    await emit('history',{peer:2,messages:[msg(1),msg(2)]});
    await emit('message',{peer:2,message:{...msg(3),out:true}});
    await emit('read',{peer:2,max_id:3});
    await emit('delete',{peer:2,ids:[1]});
    await emit('edit',{peer:2,message:msg(2,'Editado')});
    await emit('draft',{account:'a',peer:2,record:draft('Reciente')});
    gate.release();await task;
    check('liveDuringOpen',await items(),['Editado','Mensaje 3']);
    check('readDuringOpen',await page.evaluate(()=>state.open.messages.some(m=>m.id===3&&m.read)),true);
    check('draftDuringOpen',await page.locator('#field').inputValue(),'Reciente');
    gate=hold('open');task=page.evaluate(()=>resync());await gate.wait();
    await emit('history',{peer:2,messages:[msg(4)]});
    await emit('message',{peer:2,message:msg(5)});
    await emit('draft',{account:'a',peer:2,record:draft('Remoto')});
    await emit('header',{peer:2,status:'En línea',can_join:false,can_send:false});
    gate.release();await task;
    check('liveDuringResync',await items(),['Mensaje 4','Mensaje 5']);
    check('draftDuringResync',await page.locator('#field').inputValue(),'Remoto');
    check('permissionDuringResync',await page.evaluate(()=>state.open.canSend),false);
    gate=hold('open');task=page.evaluate(()=>resync());await gate.wait();
    await page.locator('#field').fill('Texto local nuevo');
    await page.locator('#field').blur();
    await page.waitForFunction(()=>draftWrites.size===0);
    gate.release();await task;
    check('savedWhileRefreshing',await page.locator('#field').inputValue(),'Texto local nuevo');
    const beforeReconnect=calls.filter(name=>name==='state').length;
    stream.end();
    await page.waitForFunction(()=>source.readyState!==1);
    await page.waitForFunction(()=>source.readyState===1&&!resyncing);
    check('reconnectRead',calls.filter(name=>name==='state').length-beforeReconnect,1);
    await emit('message',{peer:2,message:msg(80,'Ajeno')},'b');
    check('otherAccount',await page.locator('#m80').count(),0);
    await emit('history',{peer:2,messages:[photo(10),photo(11)]});
    check('accessibleImage',await page.locator('#m10 .media').evaluate(el=>el.tabIndex===0 && el.getAttribute('role')==='button' && !!el.getAttribute('aria-label')),true);
    const media=page.locator('#m10 .media');
    if(results.accessibleImage) await media.press('Enter');
    else await media.click();
    await page.locator('.gallery-bar').waitFor();
    const gallery=[], preview=[];
    for (const [width,height,size,rtl] of [[320,568,20,false],[280,620,19,true],[390,844,24,false],[844,390,16,false],[1024,768,12,true],[375,720,12,false]]) {
      await page.setViewportSize({width,height});
      await page.evaluate(([size,rtl])=>{state.rtl=rtl;state.settings.font_size=size;state.settings.theme=rtl?'light':'dark';
        state.open.preview=true;applySettings();render();},[size,rtl]);await paint();
      const bounds=await page.evaluate(()=>{
        function overflow(el) {
          const rect=el.getBoundingClientRect();
          return Math.max(0,...[...el.querySelectorAll('button:not([hidden])')].map(button=>{
            const b=button.getBoundingClientRect();return Math.ceil(Math.max(rect.left-b.left,b.right-rect.right));
          }));
        }
        const bar=document.querySelector('.gallery-bar');
        return [overflow(bar),overflow(document.querySelector('#preview-bar')),
          Math.floor(Math.min(...[...bar.querySelectorAll('button:not([hidden])')].map(b=>b.getBoundingClientRect().width))),
          new Set([...bar.querySelectorAll('button:not([hidden])')].map(b=>Math.round(b.getBoundingClientRect().top))).size];
      });
      gallery.push(bounds[0]);preview.push(bounds[1]);
      if(bounds[2]<44)failures.push('galleryHitArea'+width);
      if(bounds[3]!==1)failures.push('galleryWrap'+width);
    }
    check('galleryOverflow',gallery,gallery.map(()=>0));
    check('previewOverflow',preview,preview.map(()=>0));
    await page.locator('.gallery-bar [aria-label="Save"]').click();
    await page.locator('#sheet-layer:not([hidden])').waitFor();
    await page.keyboard.press('Escape');await paint();
    check('escapeOneLayer',await page.evaluate(()=>[document.querySelector('#sheet-layer').hidden,
      !!document.querySelector('.media-viewer[open]'),document.querySelector('#app').inert]),[true,true,true]);
    await page.evaluate(()=>{if(!document.querySelector('.media-viewer[open]')) viewer(state.open.messages[0]);});
    await page.evaluate(()=>{
      imageViewer('/media','QA-2');
    });
    await paint();
    check('replacedViewer',await page.evaluate(()=>document.querySelector('#app').inert),true);
    await page.evaluate(()=>tgBack());await paint();
    await page.evaluate(()=>imageViewer('/media','Bloqueo QA'));
    await emit('message_notice',{account:'a',peer:2,title:'Aviso QA',body:'Texto QA'});
    await page.evaluate(()=>{
      Object.defineProperty(document,'hidden',{value:true,configurable:true});
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await page.locator('#pin').waitFor();await paint();
    check('lockWithoutStreamEvent',await page.evaluate(()=>[!!document.querySelector('.media-viewer[open]'),
      !!document.querySelector('#message-notice'),document.querySelector('#app').inert]),[false,false,false]);
    await start();
    gate=hold('download_delete');
    await page.evaluate(()=>downloads.show());
    await page.locator('.download-row .danger').click();
    await page.locator('#sheet-layer .item.danger').click();
    await gate.wait();
    data.state.account='b';data.download_status={account:'b',revision:0,items:[]};
    await page.evaluate(async()=>{await resync();sheet('Panel B',[],null,false);});
    gate.release();
    await paint();await paint();
    check('lateDelete',await page.locator('#sheet-layer h3').allTextContents(),['Panel B']);
    // Cold start: the first state RPC was already serialized when the lock arrived.
    gate=hold('state');
    await page.goto(origin+'/?t=qa&platform='+platform);
    await gate.wait();
    await page.waitForFunction(()=>source.readyState===1);
    await page.evaluate(()=>source.addEventListener('message',e=>window.received=JSON.parse(e.data).seq));
    data.state={...data.state,account:null,stage:'ready',locked:true,accounts:[]};
    await emit('lock',true,'b');
    gate.release();
    await page.waitForFunction(()=>state.started);await paint();
    check('staleStartup',await page.evaluate(()=>[state.locked,!!document.querySelector('#pin')]),[true,true]);
    check('pageErrors',errors,[]);
    results.calls=calls.length;
    console.log(JSON.stringify({platform,failures,results}));
    return failures.length;
  } finally {await page.close();server.closeAllConnections();await new Promise(r=>server.close(r));}
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME||undefined,headless:true,
    args:['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
  try {
    console.log(browser.version());
    for(const platform of process.argv.slice(2).length?process.argv.slice(2):['iOS','Android'])
      if(await run(browser,platform)) process.exitCode=1;
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
