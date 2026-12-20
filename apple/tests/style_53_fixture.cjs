// Synthetic accounts and a loopback-only server. No login, Telegram client, network or gallery.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const accounts = [{key:'a', label:'Account A'}, {key:'b', label:'Account B'}];
const snapshot = {account:'a', stage:'ready', language:'es', locked:false, connection:'online',
  accounts, chats:[], appearance:{}, lock:{}, settings:{font_size:12, reduce_animations:true}};
module.exports = async function verify(handler, test) {
const calls = [];
const controls = {fail:null, delay:null, resume:null};
function result(name, args) {
  switch(name) {
    case 'state': return snapshot;
    case 'strings': return {};
    case 'cache_size': return '0 MB';
    default: return handler(name,args) ?? [];
  }
}
const server = http.createServer(async(req,res)=>{
  const route = new URL(req.url,'http://127.0.0.1').pathname;
  if (route === '/events') {res.writeHead(200,{'Content-Type':'text/event-stream'});res.write(': ready\n\n');return;}
  if (route.startsWith('/api/')) {
    let body=''; for await (const chunk of req) body+=chunk;
    const name=route.slice(5), args=JSON.parse(body||'{}');
    calls.push({name,args});
    function deliver() {
      const problem=controls.fail === name;
      res.writeHead(200,{'Content-Type':'application/json'});
      res.end(JSON.stringify(problem ? {ok:false,error:'Synthetic failure'} : {ok:true,result:result(name,args)}));
    }
    if (controls.delay === name) controls.resume=deliver; else deliver();
    return;
  }
  fs.readFile(path.join(web,route==='/'?'index.html':route),(err,data)=>{
    res.writeHead(err?404:200,{'Content-Type':route.endsWith('.js')?'text/javascript':route.endsWith('.css')?'text/css':'text/html'});
    res.end(err?'':data);
  });
});

  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  let browser;
  try {
    browser=await chromium.launch({headless:true,executablePath:process.env.CHROME||undefined});
    const page=await browser.newPage({viewport:{width:320,height:640}});
    page.setDefaultTimeout(4000);
    const errors=[];
    page.on('pageerror',err=>errors.push(err.message));
    await page.goto(`http://127.0.0.1:${server.address().port}/?t=qa&platform=iOS`);
    await page.waitForFunction(()=>state.started);
    await page.evaluate(()=>{
      source.close();
      state.chats=[{id:14,name:'New',kind:'user'},{id:15,name:'Existing',kind:'user'},
        {id:16,name:'Group',kind:'group'},{id:17,name:'Self',kind:'user',self:true}];
    });
    const panel=page.locator('#sheet-layer:not([hidden])');
    const btn=(name,root=panel)=>root.getByRole('button',{name,exact:true});
    const tap=name=>btn(name).click();
    const sheetReady=()=>page.waitForFunction(()=>!document.querySelector('.account-fields[aria-busy=true]'));
    const last=name=>calls.filter(row=>row.name===name).at(-1)?.args;
    const section=key=>page.evaluate(tab=>{closeSheet(true);state.settingsTab=tab;go('settings');},key);
    const open=async name=>{await btn(name,page.locator('#settings-scroll')).click(); await sheetReady();};
    const fits=async()=>assert.equal(await panel.locator('.sheet').evaluate(node=>node.scrollWidth<=node.clientWidth),true);
    await test({page,controls,panel,btn,tap,sheetReady,last,section,open,fits,calls});
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({passed:true,methods:[...new Set(calls.map(row=>row.name))]}));
  } finally {await browser?.close();server.closeAllConnections();await new Promise(resolve=>server.close(resolve));}
}
