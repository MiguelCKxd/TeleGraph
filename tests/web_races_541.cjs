// Delayed responses through the production web handlers. No account or network required.
// node tests/web_races_541.cjs
'use strict';
const fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
const assert = require('node:assert/strict');
const dir = path.join(__dirname, '../src/tg_ascii_mobile/web');
const app = fs.readFileSync(path.join(dir, 'app.js'), 'utf8');
const stories = fs.readFileSync(path.join(dir, 'stories.js'), 'utf8');
const source = app;
const plain = value => JSON.parse(JSON.stringify(value));
function fn(name){
 const found=source.match(new RegExp('^(?:async )?function '+name+'\\([^\\n]*?\\) \\{[\\s\\S]*?^\\}', 'm'));
 assert(found, name);return found[0];
}
async function navigation() {
  function box(names,api) {
   const noop=()=>{}, t=x=>x;
   const state={account:'a',accountRevision:1,view:'chat',stage:'ready',locked:false,settings:{},chats:[],drafts:{},windows:[],connection:'online'};
   const ctx={state,api,t,unavailableWindow:()=>false,saveDraft:async()=>true,window:{},document:{getElementById:id=>id==='sheet-layer'?{hidden:true}:null},
   history:{pushState:noop},WIDE:()=>false,showsChat:()=>true,WINDOW_CHAT:null,closingPane:null,parkedChat:null,
   draftWrites:new Map(),failedDraftWrites:new Set(),draftKey:t,composerPeer:o=>o.peer,rememberChatPlace:noop,
   setTimeout,render:noop,go:noop,drawMessages:noop,updateDownButton:noop,toast:m=>{throw Error(m)}};
   vm.runInNewContext(names.map(fn).join('\n'),ctx);return ctx;
  }
  const msg=id=>({id,text:'m'+id}),chat={id:7,kind:'channel',name:'A'};
  async function preview(preview){
   const calls=[];
   const x=box(['openChat','startPaneRequest','mergePage','adoptUnread','openComments','loadComments','back'],async(m,p)=>{
    calls.push([m,p]);
    if(m==='open')return {chat,messages:[{...msg(5),comments:1}],outbox:{items:[]},draft:{}};
    if(m==='comments')return {peer:17,root_id:71,root:msg(71),messages:[msg(72)],more:false,outbox:[],draft:{}};
    throw Error(m);
   });
   await x.openChat(7,true,chat,preview);
   assert.equal(x.state.open.preview,preview);
   await x.openComments(x.state.open.messages[0]);assert.equal(x.state.open.peer,17);
   await x.back(false);await new Promise(setImmediate);assert.equal(x.state.open.peer,7);
   return {aperturas:calls.filter(([m])=>m==='open').map(([,p])=>p.read),vista_previa_final:x.state.open.preview};
  }
  async function page(secondJump){
   let deliver;
   const x=box(['loadNewer','jumpTo'],async(m,p)=>{
    if(m==='newer'){assert.equal(p.after,102);return await new Promise(resolve=>deliver=resolve)}
    if(m==='context')return [msg(9),msg(10),msg(11)];
    throw Error(m);
   });
   const o=x.state.open={peer:7,detached:true,messages:[msg(101),msg(102)]};
   x.loadNewer(); const response=o.newerRequest;
   if(secondJump)await x.jumpTo(10);
   const before=o.messages.map(i=>i.id);
   deliver({messages:[msg(103),msg(104)],more:false});await response;
   return {antes:before,despues:o.messages.map(i=>i.id),detached:o.detached};
  }
  for (const mode of [true, false]) {
    const result = await preview(mode);
    assert.deepEqual(result.aperturas, [!mode, !mode]);
    assert.equal(result.vista_previa_final, mode);
  }
  assert.deepEqual(plain(await page(true)), {antes:[9,10,11], despues:[9,10,11], detached:true});
  assert.deepEqual(plain(await page(false)), {antes:[101,102], despues:[101,102,103,104], detached:false});
}
async function events() {
  const noop=()=>{}, t=x=>x;
  const storyBody=stories.slice(stories.indexOf("const field = h('input'",stories.indexOf("if (group.kind === 'user')")),stories.indexOf("field.addEventListener('keydown'"));
  async function reply(presses,edit){
   const pending=[], requests=[];
   const ctx={t,toast:noop,h:()=>({value:'primera'}),group:{peer:7},story:{id:5},account:'a',current:()=>true,
   api:(name,p)=>{requests.push([name,p.text,p.peer,p.id]);return new Promise(resolve=>pending.push(resolve))}};
   vm.runInNewContext(fn('attempt')+'\n'+storyBody+'\nglobalThis.handler=send;globalThis.input=field;',ctx);
   for(let i=0;i<presses;i++)ctx.handler();
   if(edit){ctx.input.value='segunda';ctx.input.oninput?.();}
   pending.forEach(resolve=>resolve(true)); await new Promise(setImmediate);
   return {requests,final:ctx.input.value};
  }
  async function call(group,control=false){
   let deliver;
   const state={account:'a',accountRevision:1};
   const ctx={state,document:{querySelector:()=>null},drawNativeCall:noop,drawGroupCall:noop,toast:noop,api:async m=>{
    if(m===(group?'group_call_state':'call_state'))return new Promise(resolve=>deliver=resolve);
    return {available:true,call:null};
   }};
   vm.runInNewContext(['refreshCallState','receiveCall','receiveGroupCall'].map(fn).join('\n'),ctx);
   const r=ctx.refreshCallState();await new Promise(setImmediate);
   const event=()=>ctx[group?'receiveGroupCall':'receiveCall']({state:group?'connected':'incoming',token:'nueva'});
   const token=()=>state[group?'groupCall':'nativeCall']?.token||null;
   if(!control)event();
   const before=token(); deliver({available:true,call:null}); await r;
   if(control)event();return [before,token()];
  }
  async function retry(method){
   let posts=0;
   const ctx={state:{account:'a',accountRevision:1},t,WINDOW_ACCOUNT:null,TOKEN:'ficticio',setTimeout:f=>f(),fetch:async()=>{
     posts++;if(posts===1)throw Error('respuesta perdida');
     return {ok:true,json:async()=>({ok:true,result:true})}
   }};
   const extra=app.slice(app.indexOf('async function api(')).match(/^NO_RETRY\.add.*$/gm)||[];
   vm.runInNewContext(app.slice(app.indexOf('const NO_RETRY'),app.indexOf('async function api('))+extra.join('\n')+'\n'+fn('api'),ctx);
   try{await ctx.api(method)}catch{}
   return posts;
  }
  assert.equal((await reply(2, false)).requests.length, 1);
  assert.equal((await reply(1, true)).final, 'segunda');
  assert.equal((await reply(1, false)).final, '');
  for (const group of [false, true]) {
    assert.deepEqual(await call(group), ['nueva', 'nueva']);
    assert.deepEqual(await call(group, true), [null, 'nueva']);
  }
  for (const method of ['folder_pin', 'move_pin', 'delete_chat', 'sticker_create', 'outbox.retry',
                        'download_open', 'read', 'open', 'story_reply', 'vote', 'download_history_locate']) {
    assert.equal(await retry(method), 1, method);
  }
  assert.equal(await retry('chats'), 2);
}
async function windows() {
  const noop=()=>{}, t=x=>x;
  function setup(){
   const win={account:'a',kind:'user',peer:7,messages:[],chat:{id:7,kind:'user'},node:{querySelector:s=>s==='textarea'?field:null}};
   const field={value:'prueba',readOnly:true};
   const state={account:'a',accountRevision:1,view:'chat',chats:[],windows:[win],settings:{},drafts:{},attachments:[],connection:'online'};
   let release; const calls=[];
   const ctx={t,state,draftKey:t,drawWindow:noop,drawWindowMessages:noop,applyChatTranslation:noop,replaceMessage:noop,drawMessages:noop,
    draftWrites:new Map(),failedDraftWrites:new Set(),draftSends:new Set(),pendingPage:noop,selectedPhotoQuality:noop,writeDraft:async()=>true,
    restoreWindowDraft:(w,d)=>{w.draftReady=true;w.draft=d},drawChatList:noop,emptyDraft:()=>({files:[],formats:[],custom:[],text:''}),
    api:async(m,p)=>{calls.push(m);if(m==='window_open')return new Promise(resolve=>release=resolve);return true},
    deletionItems:()=>[],actionSheet:(kind,title,items)=>ctx.menu=items,showMessageDates:noop,copy:value=>ctx.clip=value,
    WEB_LINK:/^https:/,QUICK:[],reactionEmoji:t,isSavedChat:()=>false,toast:msg=>{throw Error(msg)}};
   const extract=(l,r)=>app.slice(app.indexOf(l),app.indexOf(r,app.indexOf(l)));
   const events=extract('  message({ peer, message }) {','  header({')+extract('  edit({ peer, message }) {','  read({ peer, max_id })');
   vm.runInNewContext('var EVENTS={'+events+'};\n'+['refreshFloatingWindow','saveWindowDraft','sendFromWindow','syncDraftReadOnly','windowMessageMenu','messageMenu'].map(fn).join('\n'),ctx);
   return {ctx,win,state,field,calls,complete:(data)=>release(data)};
  }
  async function load(event,can_send){
   const {ctx,win,field,calls,complete}=setup();
   const request=ctx.refreshFloatingWindow(win);
   if(event)ctx.EVENTS.message({peer:7,message:{id:4}});
   complete({messages:[1,2,3].map(id=>({id})),draft:ctx.emptyDraft(),can_send,chat:{id:7,name:'A',kind:'channel',can_send}});
   await request;
   ctx.syncDraftReadOnly(7);const readOnly=field.readOnly;
   if(!readOnly)await ctx.sendFromWindow(win);
   return {event,can_send,ids:win.messages.map(m=>m.id),calls};
  }
  function menu(main,change){
   const {ctx,win,state}=setup();
   const m={id:1,text:'primero',protected:change==='initial'};
   if(main){state.windows=[];state.open=win}
   win.messages=[m];
   if(main)ctx.messageMenu(m);else ctx.windowMessageMenu(win,m);
   if(change==='edit')ctx.EVENTS.edit({peer:7,message:{id:1,text:'nuevo',protected:true}});
   if(change==='delete')ctx.EVENTS.delete({peer:7,ids:[1]});
   ctx.menu.find(r=>r&&r[0]==='copy')?.[2]();
   return {main,change,clip:ctx.clip??null};
  }
  async function archive(change){
   let release;
   const x={state:{account:'a',accountRevision:1,view:'archived'},queueChatList:noop,api:()=>new Promise(resolve=>release=resolve)};
   vm.runInNewContext(fn('fetchArchived'),x);
   const old=x.fetchArchived(), first=release;
   if(change){x.state.account='b';x.state.accountRevision++}
   x.state.view='chats';x.state.view='archived';x.state.archived=null;
   const latest=x.fetchArchived();release(['nueva']);await latest;first(['anterior']);await old;
   return x.state.archived;
  }
  assert.deepEqual(plain((await load(true, true)).ids), [1,2,3,4]);
  assert.deepEqual((await load(false, false)).calls, ['window_open']);
  assert.deepEqual((await load(false, true)).calls, ['window_open','window_send']);
  for (const main of [false, true]) {
    for (const change of ['none', 'initial', 'edit', 'delete']) {
      assert.equal(menu(main, change).clip, change === 'none' ? 'primero' : null);
    }
  }
  assert.deepEqual(await archive(false), ['nueva']);
  assert.deepEqual(await archive(true), ['nueva']);
}
Promise.all([navigation(), events(), windows()]).then(() => console.log('Web race controls passed')).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
