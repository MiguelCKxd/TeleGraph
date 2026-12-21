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
const defaults = {enabled:true, photos:{contacts:true}, videos:{private:true,max_size:10485760}, files:{max_size:1048576}};
let downloads = structuredClone(defaults);
const save = {users:{},chats:{},broadcasts:{},exceptions:[{peer:15,name:'Existing',photos:true}]};
const rules = [{key:'Phone number',base:'Contacts only',allow:[],deny:[],allow_chats:1,deny_chats:0},
  {key:'Find me by phone',base:'Everyone',allow:[],deny:[],allow_chats:0,deny_chats:0,everyone_or_contacts:true}];
const notices = [{id:15, name:'Existing', kind:'private', muted:true},{id:16,name:'Group',kind:'groups'}];
const calls = [];
let delayed, hold = false, fail = false;
function result(name, args) {
  switch(name) {
    case 'state': return snapshot;
    case 'strings': return {};
    case 'cache_size': return '0 MB';
    case 'auto_download': return downloads;
    case 'set_auto_download':
      (args.media ? downloads[args.media] : downloads)[args.name] = args.value;
      return downloads;
    case 'reset_auto_download': downloads = structuredClone(defaults); return downloads;
    case 'auto_save': return save;
    case 'set_auto_save': save[args.kind] = args; return save;
    case 'set_auto_save_exception': save.exceptions.push({...args, name:'New'}); return save;
    case 'remove_auto_save_exception': save.exceptions = save.exceptions.filter(row=>row.peer !== args.peer); return save;
    case 'clear_auto_save_exceptions': save.exceptions = []; return save;
    case 'privacy_rules': return rules;
    case 'set_privacy_rule': return {...rules[0],base:args.base,allow:args.allow.map(id=>({id,name:'New'}))};
    case 'account_notifications': return accounts;
    case 'set_account_notifications': accounts.find(a=>a.key===args.account)[args.name]=args.value; return accounts;
    case 'notify_preferences': return {private:{},groups:{},channels:{}};
    case 'notify_exceptions': return notices;
    case 'remove_notify_exception': return true;
    case 'clear_notify_exceptions': return 1;
    case 'save_notify_preferences': return true;
    default: return [];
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
      const problem=fail && name === 'set_auto_download';
      res.writeHead(200,{'Content-Type':'application/json'});
      res.end(JSON.stringify(problem ? {ok:false,error:'Synthetic failure'} : {ok:true,result:result(name,args)}));
    }
    if (hold && name==='privacy_rules') delayed=deliver; else deliver();
    return;
  }
  fs.readFile(path.join(web,route==='/'?'index.html':route),(err,data)=>{
    res.writeHead(err?404:200,{'Content-Type':route.endsWith('.js')?'text/javascript':route.endsWith('.css')?'text/css':'text/html'});
    res.end(err?'':data);
  });
});
(async()=>{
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
    await section('data');
    assert.equal(last('auto_download'),undefined);
    assert.equal(last('auto_save'),undefined);
    await open('Automatic media download');
    await fits();
    await panel.locator('[data-media=photos]').getByRole('switch',{name:'Contactos'}).click();await sheetReady();
    assert.deepEqual(last('set_auto_download'),{account:'a',name:'contacts',media:'photos',value:false});
    fail=true;
    await panel.getByLabel('Maximum video size').selectOption('1048576');await sheetReady();
    assert.equal(await panel.getByLabel('Maximum video size').inputValue(),'10485760');
    assert.equal(await panel.getByRole('alert').innerText(),'Synthetic failure');
    fail=false;
    await panel.getByLabel('Maximum file size').selectOption('4294967296');await sheetReady();
    assert.equal(last('set_auto_download').value,4294967296);
    await panel.getByRole('switch',{name:'Automatic media download'}).click();await sheetReady();
    assert.equal(await panel.locator('[data-media]').count(),0);
    await tap('Restablecer'); await tap('Confirm');await sheetReady();
    assert.equal(await panel.locator('[data-media]').count(),3);
    await tap('Cerrar');
    await open('Save to Photos');await fits();
    await panel.locator('.item').filter({hasText:'Groups'}).click();
    await panel.getByLabel('Videos').check();
    await panel.getByLabel('Maximum video size').selectOption('5242880');
    await tap('Guardar'); await sheetReady();
    assert.deepEqual(last('set_auto_save'),{account:'a',kind:'chats',photos:false,videos:true,video_max_size:5242880});
    await tap('Add exception');
    assert.equal(await btn('Existing').count(),0);
    await panel.getByRole('searchbox').fill('Ne');
    await tap('New'); await tap('Guardar'); await sheetReady();
    assert.equal(last('set_auto_save_exception').peer,14);
    await panel.locator('.item').filter({hasText:'New'}).click();await tap('Remove · New');await tap('Confirm');await sheetReady();
    assert.deepEqual(last('remove_auto_save_exception'),{peer:14,account:'a'});
    // A status message used to capture taps on the sheet during its 3.2 s lifetime.
    assert.equal(await page.evaluate(() => {
      toast('Saved.');
      const status = document.getElementById('toast'), rect = status.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0 && status.getAttribute('role') === 'status' &&
        document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2) !== status;
    }), true);
    await tap('Delete all exceptions');await tap('Cancelar');
    assert.equal(last('clear_auto_save_exceptions'),undefined);
    await tap('Delete all exceptions');await tap('Confirm');await sheetReady();
    assert.deepEqual(last('clear_auto_save_exceptions'),{account:'a'});
    await section('account');
    assert.equal(last('privacy_rules'),undefined);
    await open('Privacy');await fits();
    await panel.locator('.item').filter({hasText:'Find me by phone'}).click();
    assert.equal(await panel.locator('option[value=Nobody]').count(),0);
    await tap('Volver');
    await panel.locator('.item').filter({hasText:'Phone number'}).click();
    await btn('Add exception').last().click();
    assert.equal(await btn('Self').count(),0);
    assert.equal(await btn('Group').count(),0);
    await tap('New');
    await btn('Add exception').first().click();
    assert.equal(await btn('New').count(),0);
    await tap('Volver'); await tap('Guardar'); await sheetReady();
    assert.deepEqual(last('set_privacy_rule'),{account:'a',key:'Phone number',base:'Contacts only',allow:[14],deny:[]});
    await section('notifications');await open('Cuentas');await fits();
    await panel.getByRole('switch',{name:'Preview'}).last().click();await sheetReady();
    assert.equal(last('set_account_notifications').account,'b');
    await tap('Cerrar');await open('Telegram settings (synchronized)'); await tap('Exceptions');await sheetReady();await fits();
    await tap('Remove · Existing');await tap('Confirm');await sheetReady();
    assert.deepEqual(last('remove_notify_exception'),{peer:15,account:'a'});
    await panel.getByRole('combobox',{name:'Exceptions'}).selectOption('groups');
    await tap('Delete all exceptions');await tap('Confirm');await sheetReady();
    assert.deepEqual(last('clear_notify_exceptions'),{account:'a',kind:'groups'});
    await tap('Add exception');await tap('New');
    await panel.getByRole('checkbox').first().click();
    await tap('Guardar');await panel.waitFor({state:'hidden'});
    assert.equal(last('save_notify_preferences').target,14);
    await section('account');
    hold=true;await btn('Privacy',page.locator('#settings-scroll')).click();
    await panel.getByRole('status').waitFor();
    await page.evaluate(()=>{state.account='b';state.accountRevision++;});
    delayed();
    await panel.waitFor({state:'hidden'});
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({passed:true,methods:[...new Set(calls.map(row=>row.name))]}));
  } finally {await browser?.close();server.closeAllConnections();await new Promise(resolve=>server.close(resolve));}
})().catch(err=>{console.error(err);process.exitCode=1;});
