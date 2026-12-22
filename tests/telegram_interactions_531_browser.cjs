// Exercise cross-screen state and delayed replies in a local browser with synthetic accounts.
const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
const group = {id:-1000000000090, name:'Group', kind:'group', can_admin:true, can_send_as:true,
  sender_id:9, sender_name:'Ada', mentions:0};
const forum = {...group,id:-1000000000091, forum:true};
const topic = {id:12, title:'Topic', can_send:true};
const saved = {id:17,name:'Saved',self:true,kind:'user'};
const user = {id:14,name:'Ana',kind:'user'};
const draft = {text:'',custom:[],reply:null,files:[],formats:[]};
const messages = [{id:7,text:'Message',out:true,reactions:[['❤',1,true]]}];

let readResult=false, selected=9, tokenGeneration=0, single=false, writable=true;
const authors=[{avatar:9,title:'Ada',detail:'Personal account'},{avatar:10,title:'Tom',detail:'Other'},
  {avatar:group.id,title:'Group',detail:'Linked discussion group'}];
function response(name,p) {
  switch(name) {
    case 'read': return readResult;
    case 'open': return {can_send:writable,chat:[group,user,saved].find(c=>c.id===p.peer),messages,draft,outbox:{items:[]}};
    case 'reaction_list': return {people:[{name:'Ada',peer:2,date:1000}],total:1};
    case 'mentions': return {count:1};
    case 'forum_topics': return {topics:[topic]};
    case 'forum_open': return {topic,messages,draft,outbox:[]};
    case 'saved_view': return true;
    case 'saved_dialogs': return {me:saved.id,premium:false,dialogs:[user],next:''};
    case 'saved_history': return {me:saved.id,premium:false,messages:p.query?[]:messages,next:0};
    case 'telegram_panel':
      switch(p.page) {
        case 'identity': {
          if (!p.args.picker) return {title:'Send as',rows:[{title:'Next message'}]};
          if (p.args.token) {
            selected=authors.find(row=>p.args.token===tokenGeneration+'/'+row.avatar).avatar;
            tokenGeneration++;
          }
          return {done:!!p.args.token,sender_id:selected,sender_name:authors.find(a=>a.avatar===selected).title,
            rows:authors.slice(0,single?1:3).map(row=>({...row,selected:row.avatar===selected,
              action:{page:'identity',args:{picker:true,token:tokenGeneration+'/'+row.avatar}}}))};
        }
        case 'shortcuts': return {title:'Shortcuts',rows:[{title:'/Shortcut',action:{page:'shortcut'}}]};
        case 'shortcut': return {title:'/Shortcut',buttons:[{title:'Send',page:'quick_send',confirm:'Send?'}]};
        case 'quick_send': return {done:true};
        case 'calendar': return {title:'December',month:'2026-12',rows:[{title:'Dec 9',day:9,detail:'1',action:{page:'day'}}]};
        case 'day': return {title:'Dec 9',rows:[{title:'Photo',action:{page:'open_media'}}]};
        case 'open_media': return {open:{peer:p.peer,id:7,topic_id:p.peer===forum.id?topic.id:null}};
      }
  }
}

verify(response, async ({page,calls,last,tap,panel,controls})=>{
  const hold = async (method,trigger)=>{
    controls.delay=method;
    controls.resume=null;
    await trigger();
    for(let i=0;i<100&&!controls.resume;i++) await new Promise(resolve=>setTimeout(resolve,20));
    assert.ok(controls.resume,'expected '+method);
    return async ()=>{
      const arrived=page.waitForResponse('**/api/'+method);
      controls.delay=null;
      controls.resume();
      await (await arrived).finished();
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    };
  };
  const author=page.locator('#author-choice');
  const picks=()=>calls.filter(c=>c.name==='telegram_panel' && c.args.page==='identity' && c.args.args.picker);
  const enter=()=>page.evaluate(id=>openChat(id),group.id);
  writable=false;
  await enter();
  writable=true;
  await page.evaluate(id=>openChat(id,true,null,true),group.id);
  assert.equal(picks().length,0);
  assert.equal(await author.count(),0);
  const readOwners=[];
  const reads=()=>calls.filter(c=>c.name==='read').map(c=>c.args.peer);
  page.on('request',req=>{
    if(req.url().endsWith('/api/read')) readOwners.push(req.headers()['x-tg-window-account']);
  });
  const mark=page.locator('#preview-bar button');
  const denied=await hold('read',()=>mark.click());
  await page.evaluate(()=>render());
  await mark.click();
  await denied();
  assert.equal(await mark.count(),1);
  assert.deepEqual(reads(),[group.id]);
  assert.equal(picks().length,0);
  readResult=true;
  const oldChat=await hold('read',()=>mark.click());
  await page.evaluate(id=>openChat(id,true,null,true),user.id);
  await oldChat();
  assert.equal(await mark.count(),1);
  readResult={queued:false};
  const accepted=await hold('read',()=>mark.click());
  await accepted();
  assert.equal(await mark.count(),0);
  assert.deepEqual(reads(),[group.id,group.id,user.id]);
  assert.deepEqual(readOwners,['a','a','a']);
  const stale=await hold('telegram_panel',enter);
  assert.equal(await author.count(),0);
  await page.evaluate(()=>render());
  await page.evaluate(id=>openChat(id),user.id);
  await stale();
  assert.equal(picks().length,1);
  assert.equal(await author.count(),0);
  single=true;
  const one=await hold('telegram_panel',enter);
  await one();
  assert.equal(await author.count(),0);
  single=false;
  const fail=await hold('telegram_panel',enter);
  controls.fail='telegram_panel';
  await fail();
  controls.fail=null;
  assert.equal(await author.count(),0);
  const start=picks().length;
  await enter();
  assert.equal(await author.getAttribute('title'),'Send as · Ada');
  assert.equal(await author.locator('.avatar').count(),1);
  await page.evaluate(()=>{render();render();EVENTS.chat_patch({...state.open.chat,sender_id:null,sender_name:''});});
  assert.equal(await author.getAttribute('title'),'Send as · Ada');
  assert.equal(picks().length,start+1);
  const typed=await page.locator('#field').elementHandle();
  await author.click();
  const options=panel.locator('.author-rows button');
  assert.equal(await options.count(),3);
  assert.equal(await options.first().getAttribute('aria-pressed'),'true');
  await options.last().click();
  await panel.waitFor({state:'hidden'});
  assert.equal(await author.getAttribute('title'),'Send as · Group');
  assert.equal(await page.locator('#field').getAttribute('placeholder'),'Send anonymously');
  assert.equal(await page.locator('.composer-prompt').textContent(),'Send anonymously');
  assert.equal(await page.locator('#field').getAttribute('aria-label'),'Send anonymously');
  assert.ok(await page.locator('.composer-prompt').evaluate(el =>
    el.scrollHeight<=el.clientHeight+1 && el.scrollWidth<=el.clientWidth+1));
  assert.deepEqual(picks().at(-1).args.args,{picker:true,token:'0/'+group.id});
  await author.click();
  assert.equal(await options.last().getAttribute('aria-pressed'),'true');
  await options.first().click();
  await panel.waitFor({state:'hidden'});
  assert.deepEqual(picks().at(-1).args.args,{picker:true,token:'1/9'});
  assert.equal(await author.getAttribute('title'),'Send as · Ada');
  assert.equal(picks().length,start+3);
  assert.equal(await page.locator('#field').getAttribute('placeholder'),'Escribe un mensaje');
  assert.ok(await typed.evaluate(n=>n===document.querySelector('#field')));
  await author.click();
  await page.evaluate(()=>EVENTS.header({peer:state.open.peer,can_send:false}));
  assert.equal(await author.count(),0);
  assert.equal(await panel.count(),0);
  await page.evaluate(()=>EVENTS.header({peer:state.open.peer,can_send:true}));
  assert.equal(await author.count(),1);
  assert.equal(picks().length,start+3);
  await page.evaluate(()=>telegramTools('identity',state.open.peer));
  await panel.getByText('Next message').waitFor();
  await page.evaluate(()=>closeSheet(true));
  await page.evaluate(()=>EVENTS.chat({...state.open.chat,sender_id:10,sender_name:'Tom'}));
  assert.equal(await author.getAttribute('title'),'Send as · Tom');
  await page.evaluate(c=>EVENTS.chats([c]),group);
  assert.equal(await author.getAttribute('title'),'Send as · Ada');
  await page.evaluate(()=>EVENTS.chat_patch({...state.open.chat,can_send_as:false}));
  assert.equal(await author.count(),0);
  await page.evaluate(c=>EVENTS.chat_patch(c),group);
  assert.equal(await author.count(),1);
  assert.deepEqual(await page.evaluate(()=>[false,true].map(can_view_stats=>
    chatTools({...state.open.chat,can_view_stats},true).some(([id,title])=>id==='stats' && title==='Statistics'))),[false,true]);

  // Avatar, attach and jump buttons must fit together. Text edits may not attach a file.
  await page.evaluate(()=>{
    state.editing={edit_text:'One'};composerMode();
  });
  assert.equal(await author.isVisible(),false);
  assert.equal(await page.locator('#attach-button').isVisible(),false);
  await page.evaluate(()=>{state.editing.edit_media=true;composerMode();});
  assert.equal(await author.isVisible(),false);
  assert.equal(await page.locator('#attach-button').isVisible(),true);
  await page.evaluate(()=>{state.editing=null;composerMode();});
  assert.equal(await author.isVisible(),true);
  for(const [width,height,size] of [[280,660,19],[320,640,28],[640,320,40],[420,720,40]]) {
    await page.setViewportSize({width,height});
    const layout=await page.evaluate(async size=>{
      state.settings.font_size=size;applySettings();
      const field=document.querySelector('#field'),line=document.querySelector('#composer-line');
      field.value='One\nTwo\nThree\nFour';resizeComposer(field);composerMode();
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      for(const jump of document.querySelectorAll('.chat-jumps button')) jump.hidden=false;
      const jumps=[...document.querySelectorAll('.chat-jumps button')].map(n=>n.getBoundingClientRect());
      const editor=document.querySelector('.composer').getBoundingClientRect();
      const header=document.querySelector('.conversation-header').getBoundingClientRect();
      return [
        line.scrollWidth<=line.clientWidth+1, field.clientWidth>=44, editor.bottom<=innerHeight+1,
        jumps.length===4 && jumps.every((r,i)=>r.width>=44 && r.left>=0 && r.right<=innerWidth &&
          r.bottom<=editor.top && r.top>=header.bottom && jumps.slice(0,i).every(s=>
            s.bottom<=r.top || s.top>=r.bottom || s.left>=r.right || s.right<=r.left))
      ];
    },size);
    assert.deepEqual(layout,[true,true,true,true],width+'×'+height+' at '+size);
  }
  await page.evaluate(()=>{
    state.settings.font_size=12;applySettings();
    const field=document.querySelector('#field');field.value='';resizeComposer(field);composerMode();
    updateDownButton();
  });

  // A slow list must not reopen a later menu after it has been cancelled.
  const reaction=page.locator('.reaction').first();
  const finish=await hold('reaction_list',()=>reaction.click({button:'right'}));
  await page.evaluate(()=>sheet('Other menu',[]));
  await tap('Cancelar');
  await finish();
  assert.equal(await panel.count(),0);
  assert.equal(await page.locator('#app').evaluate(node=>node.inert),false);
  for(const [width,height] of [[320,640],[640,320],[1024,680]]) {
    await page.setViewportSize({width,height});
    await reaction.click({button:'right'});
    await tap('Cancelar');
    await panel.waitFor({state:'hidden'});
    assert.equal(await page.locator('#app').evaluate(node=>node.inert),false);
  }
  assert.ok(!calls.some(c=>c.name==='react'));

  const acknowledged=await hold('mentions',()=>page.evaluate(()=>{
    state.open.chat.mentions=1;
    state.open.messages[0].unseen_mention=true;
    window.readAll=readMentions(state.open,'all');
  }));
  await page.evaluate(()=>{state.open.messages.push({id:9,text:'new',unseen_mention:true});});
  await acknowledged();
  await page.evaluate(()=>window.readAll);
  assert.deepEqual(await page.evaluate(()=>state.open.messages.map(m=>m.unseen_mention)),[false,true]);

  await page.setViewportSize({width:320,height:640});
  await page.evaluate(id=>openChat(id),user.id);
  const field=page.locator('#field');
  await field.press('/');
  await tap('/Shortcut'); await tap('Send'); await tap('Cancelar');
  assert.equal(await field.inputValue(),'/');
  assert.ok(!calls.some(c=>c.args.page==='quick_send'));
  await tap('Send'); await tap('Send'); await panel.waitFor({state:'hidden'});
  assert.equal(await field.inputValue(),'');
  assert.equal(calls.filter(c=>c.args.page==='quick_send').length,1);
  await field.press('/');
  await tap('/Shortcut'); await tap('Send');
  const sent=await hold('telegram_panel',()=>tap('Send'));
  await page.evaluate(()=>{document.getElementById('field').value='Keep this draft';});
  await sent();
  assert.equal(await field.inputValue(),'Keep this draft');

  async function chooseDate() {
    await tap('Media calendar');
    await panel.locator('.tool-calendar button').click();
    await tap('Photo');
    await page.locator('#m7.flash').waitFor();
  }
  await page.evaluate(chat=>openForumList(chat),forum);
  await page.locator('.topic-row button[aria-label]').click();
  await chooseDate();
  assert.equal(last('forum_open').topic_id,topic.id);
  assert.equal(last('telegram_panel').topic_id,topic.id);
  await page.evaluate(()=>openForumList(state.open.chat,false));
  await page.evaluate(()=>conversationMenu(state.open.chat));
  const before=calls.filter(c=>c.name==='forum_open').length;
  await chooseDate();
  assert.equal(calls.filter(c=>c.args.page==='open_media').at(-1).args.topic_id,null);
  assert.equal(calls.filter(c=>c.name==='forum_open').length,before+1);
  assert.equal(last('forum_open').topic_id,topic.id);

  await page.evaluate(id=>openChat(id),saved.id);
  const list=page.locator('#saved-browser');
  await list.getByText('Ana',{exact:true}).click();
  await list.getByText('Message',{exact:true}).waitFor();
  await page.evaluate(()=>conversationMenu(state.open.chat));
  await chooseDate();
  assert.equal(calls.filter(c=>c.args.page==='calendar').at(-1).args.args.saved_peer,user.id);
  assert.equal(await list.isVisible(),false);
  assert.equal(await page.evaluate(()=>state.open.peer),saved.id);
  await page.locator('.saved-switch').click();
  await list.getByText('Ana',{exact:true}).waitFor();
  await page.evaluate(()=>{
    const input=document.querySelector('#saved-browser input');
    input.value='missing';
    input.dispatchEvent(new Event('input'));
    render();
  });
  await list.getByText('No results').waitFor();
  assert.equal(await list.locator('input').inputValue(),'missing');
  assert.equal(last('saved_history').query,'missing');
});
