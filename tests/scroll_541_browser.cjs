const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
const rows = Array.from({length:18},(_,i)=>({id:i+1,peer:-1001,channel:'Desk',date:1700000000-i,text:'Item '+(i+1)+' text '.repeat(15)}));
function response(name) {
  if(name==='news_settings')return {section:'added',expanded:false};
  if(name==='news_kept')return {rows};
  if(name==='news_page')return {rows:[{...rows[0],id:33,text:'New'},...rows],status:'ok',more:false};
  return [];
}
verify(response,async({page,controls})=>{
  const result=await page.evaluate(async()=>{
    closeSheet(true);
    state.view=state.list='chats';state.folder=null;
    state.chats=Array.from({length:600},(_,id)=>({id:id+1,name:'Chat '+(id+1),kind:'user',preview:'Text'}));
    render();drawChatList();
    const frame=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    await frame();
    const list=document.getElementById('chatlist'), offset=list.parentElement;
    const target=chatRows.rows.get(50);
    offset.scrollTop=target.offsetTop-163;
    await frame();
    const y=()=>target.getBoundingClientRect().top;
    const start=y();
    EVENTS.chat({...state.chats.at(-1),preview:'Moved'});
    await frame();
    const moved=y();
    EVENTS.chat({...state.chats[4],archived:true});
    await frame();
    const removed=y();
    let drift=0;
    for (let i=0;i<15;i++) {
      EVENTS.chat({...state.chats.at(-1),preview:'Moved '+i});
      await frame();
      drift=Math.max(drift,Math.abs(y()-start));
    }
    let visits=0;
    for(const node of chatRows.rows.values()){
      const update=node.updateChat;
      node.updateChat=(...args)=>{visits++;return update(...args);};
    }
    EVENTS.typing({peer:50,status:'typing'});
    await frame();
    const activity=target.querySelector('.activity')?.textContent;
    EVENTS.typing({peer:50,status:''});
    await frame();
    return {start,moved,removed,drift,visits,activity,cleared:!target.querySelector('.activity')};
  });
  controls.delay='news_page';
  await page.evaluate(()=>tgNews.open());
  await page.waitForFunction(()=>document.querySelectorAll('.news-rail').length===18);
  const position=()=>page.locator('.news-rail').filter({hasText:'Item 8 '}).first().evaluate(node=>node.getBoundingClientRect().top);
  await page.evaluate(()=>{document.querySelector('.news-scroll').scrollTop=document.querySelectorAll('.news-rail')[7].offsetTop-155;});
  const news=await position();
  assert.ok(controls.resume);
  controls.resume();
  await page.waitForFunction(()=>document.querySelectorAll('.news-rail').length===19);
  const actual=await position();
  console.log(JSON.stringify({...result,news,actual}));
  assert.ok(result.start>0 && result.start<640 && news>0 && news<640);
  assert.ok(Math.abs(result.moved-result.start)<=1 && Math.abs(result.removed-result.start)<=1);
  assert.ok(result.drift<=1);
  assert.ok(result.visits<=2 && result.cleared);
  assert.equal(result.activity,'···');
  assert.ok(Math.abs(news-actual)<=1);
}).catch(error=>{console.error(error);process.exitCode=1;});
