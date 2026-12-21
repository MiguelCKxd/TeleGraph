const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
const tone={id:'ringtone:1765478901234556778',title:'Soft · A'};
const items=[tone];
function response(name,p) {
  switch(name) {
    case 'birthdays':return [{id:15,name:'Existing',when:0,day:20,month:12,year:null}];
    case 'contacts':return [{id:15,name:'Existing',username:''}];
    case 'global_page':return {next:p.offset?'':'second',chats:[],
      messages:(p.offset?[2,3]:[1,2]).map(id=>({peer:14,name:'New',message:{id,text:'Photo '+id,date:120}}))};
    case 'business_info':return {allowed:true,address:'Example Avenue',lat:0,lon:0,hours:[[540,840],[9700,10140]],
      timezone:'UTC',zones:[{id:'UTC',name:'UTC',offset:0}]};
    case 'business_location': case 'business_hours':return true;
    case 'tone_library':return {max_size:307200,max_duration:5,max_count:100,items};
    case 'tone_change':if (p.action==='remove') items.pop();return true;
    case 'poll_votes':return p.action==='next'?{id:5,count:7,last:true}:{id:null,count:0};
  }
}
verify(response,async({page,calls,panel,tap,last,fits})=>{
  assert.ok(await page.evaluate(()=>['tone_change','business_hours','business_location','poll_votes'].every(key=>NO_RETRY.has(key))));
  await page.evaluate(()=>{state.list=state.view='chats';render();drawChatList();});
  await page.locator('#cloud-filter').click();
  await panel.locator('select').first().selectOption('photos');
  await panel.locator('select').last().selectOption('groups');
  await panel.locator('input[type=checkbox]').check();
  await tap('Buscar');
  // A local service restart expires opaque cursors. Keep the current
  // results until a fresh first page succeeds, retaining all filters.
  await page.getByText('Photo 2',{exact:true}).waitFor();
  await page.route('**/api/global_page', route=>route.fulfill({json:{ok:false,error:'Invalid search cursor.'}}),{times:1});
  await page.locator('.more-global').click();
  const expired=page.locator('.more-global').filter({hasText:'Invalid search cursor.'});
  await expired.waitFor();
  assert.equal(await page.locator('#global .row').count(),2);
  await expired.click();
  await page.locator('.more-global').filter({hasText:'Cargar más'}).waitFor();
  assert.deepEqual([last('global_page').archived,last('global_page').scope,last('global_page').offset],[true,'groups','']);
  assert.equal(await page.locator('#global .row').count(),2);
  await page.locator('.more-global').click();
  await page.getByText('Photo 3',{exact:true}).waitFor();
  assert.equal(await page.locator('#global .row').count(),3);
  assert.deepEqual([last('global_page').archived,last('global_page').scope,last('global_page').offset],[true,'groups','second']);
  await page.evaluate(()=>{state.search='';go('contacts');});
  await page.getByText('Birthdays',{exact:true}).waitFor();
  await page.evaluate(()=>businessPanel('location'));
  await fits();
  await panel.locator('input[type=number]').nth(1).fill('-0.8');
  await tap('Guardar');
  await page.waitForFunction(()=>!currentSheetPanel);
  assert.deepEqual([last('business_location').lat,last('business_location').lon],[0,-0.8]);
  await page.setViewportSize({width:290,height:500});
  await page.evaluate(()=>{document.documentElement.dir='rtl';return businessPanel('hours');});
  await fits();
  await tap('Guardar');
  await page.waitForFunction(()=>!currentSheetPanel);
  assert.equal(last('business_hours').timezone,'UTC');
  assert.equal(last('business_hours').hours.length,3);
  await page.evaluate(()=>toneLibrary());
  await fits();
  await tap('Remove sound');
  await tap('Confirm');
  await panel.getByText('No notification sounds yet.').waitFor();
  assert.equal(last('tone_change').tone,tone.id);
  await page.evaluate(()=>{
    closeSheet(true);document.documentElement.dir='ltr';
    const open=state.open={peer:20,chat:{kind:'group',poll_votes:7},messages:[{id:5,unread_poll_votes:true}]};
    state.view='chat';
    const box=h('div',{id:'scroll',style:'overflow:auto;height:200px;width:200px'},
      h('article',{id:'m5',tabindex:0},'Poll'));
    document.getElementById('app').replaceChildren(box,reactionButton(open),pollButton(open));
    updateReactionButton();
  });
  const control=page.locator('#next-poll');
  await control.click();
  await panel.getByText('Mark all poll votes as read',{exact:true}).waitFor();
  await page.evaluate(()=>closeSheet(true));
  assert.deepEqual(calls.filter(r=>r.name==='poll_votes').map(r=>r.args.action),['next']);
  await control.click({button:'right'});
  await tap('Mark all poll votes as read');
  await control.waitFor({state:'hidden'});
  assert.deepEqual(calls.filter(r=>r.name==='poll_votes').map(r=>r.args.action),['next','all']);
}).catch(e=>{console.error(e);process.exitCode=1;});
