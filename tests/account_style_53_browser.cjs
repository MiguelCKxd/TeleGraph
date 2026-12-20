const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
const icon = '9172685900029159637', gift = '8572685900029159635';
const me = {first:'A',last:'B',personal_channel:null,birthday:{day:29,month:2,year:null},photo:false,
  name_style:{color:7, background_emoji_id:icon}, profile_style:{},
  privacy:{about:{base:'Everyone',exceptions:true},birthday:{base:'Nobody'}}};
function fixture(name, args) {
  switch(name) {
    case 'my_profile':
    case 'account_details': return me;
    case 'premium_settings':return {premium:true,profile_colors:[{id:2,colors:['#444444','#663377']}],
      name_colors:[{id:0,colors:['#112233']},{id:7,colors:['#004477']}]};
    case 'style_icons':
    case 'emoji_photo_emoji': return [{id:icon,emoji:'⭐'}];
    case 'emoji_photo_options':return {backgrounds:[['#333333'],['#111111','#222222']]};
    case 'style_gifts': return [{id:gift,title:'Alpha',num:1,colors:['#0b1139']}];
    case 'my_channels': return [{id:'-1000600111222',name:'Channel A'}];
    case 'set_personal_channel':me.personal_channel=args.peer?{id:args.peer,name:'Channel A'}:null; return me;
    case 'set_birthday':me.birthday=args.day ? args : null; return me;
    case 'set_profile_privacy':me.privacy[args.field].base=args.base;return me;
    case 'delete_my_photo':me.photo=false;return me;
    case 'set_my_photo':
    case 'set_emoji_photo':me.photo=true;return me;
    case 'set_style':me[args.field==='name_color'?'name_style':'profile_style']={color:args.color,
      collectible:args.collectible,background_emoji_id:args.background_emoji};return me;
  }
}
verify(fixture,async ({page,panel,controls,open,sheetReady,tap,section,fits,last,btn})=>{
  const click=async name=>{await tap(name);await sheetReady();};
  await section('account');
  const first=page.locator('input[data-key=first]');
  await first.fill('New draft');
  assert.equal(last('account_details'),undefined);
  await open('Edit profile');await fits();
  assert.equal(last('my_channels'),undefined);
  assert.equal(last('style_icons'),undefined);
  await panel.getByRole('button',{name:/Birthday/}).click();
  assert.equal(await panel.locator('[type=date]').inputValue(),'2000-02-29');
  await click('Save');
  assert.deepEqual(last('set_birthday'),{account:'a',year:null,month:2,day:29});
  await panel.getByRole('button',{name:/Birthday/}).click();
  await panel.getByLabel('Show the year').check();
  await panel.locator('[type=date]').fill('1999-02-28');await click('Save');
  assert.equal(last('set_birthday').year,1999);
  await panel.getByLabel(/Bio · Privacy/).selectOption('Contacts only');await sheetReady();
  assert.deepEqual(last('set_profile_privacy'),{account:'a',base:'Contacts only',field:'about'});
  await panel.getByRole('button',{name:/Personal channel/}).click();
  await tap('Channel A');assert.equal(last('set_personal_channel'),undefined);
  await click('Confirm');assert.equal(last('set_personal_channel').peer,'-1000600111222');
  await tap('Change photo');await click('Use an emoji');
  await panel.locator('.style-icons button').first().click();await sheetReady();
  await panel.locator('.swatch').nth(1).click();await click('Set');
  assert.deepEqual(last('set_emoji_photo'),{account:'a',background:['#111111','#222222'],emoji:icon,sticker:false});
  await tap('Change photo');await tap('Remove photo');await click('Confirm');
  assert.deepEqual(last('delete_my_photo'),{account:'a'});
  await page.evaluate(()=>{pickImage=async()=> 'fake-key';});
  await tap('Change photo');await click('Choose photo');await click('Volver');
  assert.equal(last('set_my_photo'),undefined);
  await click('Choose photo');await click('Set');
  assert.deepEqual(last('set_my_photo'),{account:'a',key:'fake-key'});
  assert.deepEqual(last('discard_files'),{keys:['fake-key']});
  await click('Diseño del perfil');await click('Name color');await fits();
  await panel.locator('.swatch').first().click();
  assert.equal(last('set_style'),undefined);
  controls.fail='set_style';await click('Apply style');
  assert.equal(await panel.getByRole('alert').innerText(),'Synthetic failure');
  controls.fail=null;await click('Apply style');
  assert.deepEqual(last('set_style'),{field:'name_color',color:0,background_emoji:icon,account:'a',collectible:null});
  await click('Profile color');await click('Add icons to profile');await panel.locator('.style-icons button').click();
  await panel.locator('.swatch').first().click();await click('Apply style');
  assert.deepEqual(last('set_style'),{field:'profile_color',color:2,background_emoji:icon,account:'a',collectible:null});
  await click('Profile color');await click('Use a gift');await click('Alpha #1');await click('Apply style');
  assert.deepEqual(last('set_style'),{field:'profile_color',color:null,background_emoji:null,account:'a',collectible:gift});
  await click('Profile color');await tap('Reset profile color');await click('Apply style');
  assert.equal(last('set_style').collectible,null);
  await tap('Cerrar');assert.equal(await first.inputValue(),'New draft');
  await section('premium');
  await page.locator('#settings-scroll [title="Name color · 7"]').click();await sheetReady();
  await click('Apply style');assert.equal(last('set_style').background_emoji,icon);
  await tap('Cerrar');await section('account');
  controls.delay='account_details';
  await btn('Edit profile',page.locator('#settings-scroll')).click();
  for (let i=0;!controls.resume && i<300;i++) await new Promise(resolve=>setTimeout(resolve,10));
  assert.ok(controls.resume);
  await page.evaluate(()=>{state.account='b';state.accountRevision++;});
  controls.resume(); await panel.waitFor({state:'hidden'});
}).catch(err=>{console.error(err);process.exitCode=1;});
