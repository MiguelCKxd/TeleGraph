const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
function response(name,p) {
  if(name==='mentions')return {id:null,count:0};
  if(name!=='telegram_panel')return;
  const title=p.page,rows=[];
  if(title==='posts')return {title,rows,fields:[{key:'query',label:'Search'}],submit:{page:'post_results',title:'Free'}};
  if(title==='post_results')return {title,rows,info:'0/5',buttons:[{title:'7 ⭐',page:'post_paid',args:{token:'once'},confirm:'Pay exactly 7 stars?'}]};
  if(title==='calendar')return {title,month:'2026-12',rows:[{day:12,title:'December 12',detail:'4',action:{page:'day',args:{date:'2026-12-12'}}}]};
  if(title==='day')return {title,rows:[{title:'<script>invalid</script>',detail:'test'}]};
  if(title==='away')return {title,rows,fields:[{key:'flag',kind:'toggle',label:'Enabled',value:true},
    {key:'mode',kind:'choice',label:'Schedule',value:'later',options:[{title:'Always',value:'always'},{title:'Later',value:'later'}]}],
    submit:{title:'Preview',page:'business_rule',args:{token:'x'}}};
  return {title,rows:[{title:'Test',detail:'longvalue'.repeat(50),value:0.6}],buttons:[
      {title:'More',page:'stats'},{title:'Calendar',page:'calendar'}]};
}
verify(response,async({page,calls,panel,tap,last,fits,controls})=>{
  assert.ok(await page.evaluate(()=>['telegram_panel','mentions'].every(k=>NO_RETRY.has(k))));
  await page.evaluate(()=>{state.list=state.view='chats';render();drawChatList();});
  for (const [key, premium] of [['b',false],['a',true],['b',false],['a',false],['a',true]]) {
    await page.evaluate(([key, premium])=>{
      state.account=key;
      EVENTS.accounts(['a','b'].map(k=>({key:k,current:k===key,premium:k===key?premium:!premium})));
    }, [key,premium]);
    assert.equal(await page.locator('#public-posts').count(),premium?1:0);
    assert.equal(await page.locator('#cloud-filter').count(),1);
  }
  assert.ok(!calls.some(x=>x.args.page==='posts'||x.args.page==='post_results'));
  await page.locator('#public-posts').click();
  await panel.locator('input').fill('Example topic');
  assert.equal(last('telegram_panel').page,'posts');
  await tap('Free');await tap('7 ⭐');
  assert.equal(last('telegram_panel').page,'post_results');
  assert.equal(last('telegram_panel').args.query,'Example topic');
  await page.keyboard.press('Enter');
  await panel.locator('text=0/5').waitFor();
  assert.ok(!calls.some(x=>x.args.page==='post_paid'));
  await tap('7 ⭐');await tap('7 ⭐');
  await panel.locator('progress').waitFor();
  assert.deepEqual(last('telegram_panel').args,{token:'once'});
  await fits();
  await tap('Calendar');await fits();
  await panel.locator('.tool-calendar button').click();
  await panel.locator('text=invalid').waitFor();
  assert.equal(await panel.locator('script').count(),0);
  assert.equal(last('telegram_panel').args.date,'2026-12-12');
  await page.evaluate(()=>telegramTools('away'));
  await tap('Preview');
  await panel.locator('progress').waitFor();
  assert.deepEqual(last('telegram_panel').args,{token:'x',flag:true,mode:'later'});
  await page.evaluate(()=>{closeSheet(true);state.open={peer:14,chat:{id:14,mentions:3},messages:[]};state.view='chat';});
  await page.evaluate(()=>readMentions(state.open,'next'));
  assert.equal(last('mentions').peer,14);
  assert.equal(last('mentions').action,'next');
  controls.delay='telegram_panel';
  await page.evaluate(()=>{void telegramTools('privacy');});
  while(!controls.resume) await new Promise(resolve=>setTimeout(resolve,10));
  await page.evaluate(()=>{state.accountRevision++;closeSheet(true);});
  controls.resume();
  await page.waitForTimeout(100);
  assert.equal(await panel.count(),0);
});
