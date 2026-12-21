const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
function response(name,p) {
  if(name!=='telegram_panel')return;
  const title=p.page,rows=[];
  if(title==='friends')return {title:'Mejores amigos',rows,info:'Choose who can see your stories.',
    fields:Array.from({length:206},(_,i)=>({key:i===205?'9007199254740993':String(i+10),
      kind:'toggle',value:i===0,label:i===205?'Ángel':i===1?'Example '.repeat(24):'Test '+i})),
    submit:{title:'Guardar',page:'friends_set',args:{token:'one'}}};
  if(title==='friends_set')return {done:true};
  if(title==='story_editor')return {title,rows,fields:[{key:'caption',label:'Text'}],buttons:[{title:'Friends',page:'friends'}]};
  if(title==='chat_preview')return {messages:[{id:11,text:'Hello',out:false},{id:12,text:'World',out:true}]};
  if(title==='account_emoji')return {emoji:'😺'};
  return {title,rows};
}
verify(response,async({page,calls,panel,tap,last,fits,controls})=>{
  await page.evaluate(()=>telegramTools('story_editor'));
  await panel.locator('input').fill('keep this edit');
  await tap('Friends');
  const search=panel.locator('input[inputmode=search]');
  await search.fill('angel');
  await fits();
  assert.equal(await panel.getByRole('switch').count(),1);
  await panel.getByRole('switch').check();
  await tap('Cancelar');
  assert.equal(await panel.locator('input').inputValue(),'keep this edit');
  assert.ok(!calls.some(x=>x.args.page==='friends_set'));
  await tap('Friends');
  await search.fill('angel');
  await tap('Select all');
  assert.equal(await panel.getByRole('switch').isChecked(),true);
  controls.fail='telegram_panel';
  await tap('Guardar');
  await page.waitForFunction(()=>!document.querySelector('.telegram-tools[aria-busy=true]'));
  assert.equal(last('telegram_panel').args.selected.length,206);
  assert.equal(await panel.getByRole('switch').isChecked(),true);
  controls.fail=null;
  await tap('Desmarcar todos');
  await panel.getByRole('switch').check();
  await tap('Guardar');
  await panel.locator('.tool-fields input').waitFor();
  assert.equal(await panel.locator('input').inputValue(),'keep this edit');
  assert.deepEqual(last('telegram_panel').args.selected,['9007199254740993']);
  await page.evaluate(()=>{closeSheet(true);state.list=state.view='chats';
    Object.assign(state.chats[0],{preview:'Hello',preview_formats:[[0,5,'bold','']],author:'Peer',unread:4});
    render();drawChatList();
  });
  assert.match(await page.locator('#chatlist .preview').filter({hasText:'Hello'}).first().textContent(),/Hello/);
  const from=calls.length;
  await page.evaluate(()=>chatMenu(state.chats[0]));
  await panel.locator('.chat-peek .msg.out').waitFor();
  await fits();
  assert.match(await panel.locator('.chat-peek').innerText(),/World/);
  await page.evaluate(()=>closeSheet(true));
  assert.equal(await page.evaluate(()=>state.chats[0].unread),4);
  assert.ok(!calls.slice(from).some(x=>['open_chat','mark_read_chat','read','played','story_read'].includes(x.name)));
  await page.evaluate(()=>{
    state.appearance.presentation={account_menu_status:'unicode'};
    state.accounts[0].current=true;Object.assign(state.accounts[1],{alias:'Alias',user_id:2,emoji_status:'123'});
    chatsMenu();
  });
  await panel.getByText('Alias 😺',{exact:false}).waitFor();
  assert.equal(await panel.locator('.account-menu-line .avatar').count(),1);
  await fits();
});
