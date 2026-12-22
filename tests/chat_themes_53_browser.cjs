const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
const id = '9172685900029159637', saved = '9172685900029159666', file = '9885544433322211236';
const palette = {accent:'#4082ab',outbox:'#226655',incoming:'#111133',outgoing:['#ffffff','#eef1ff'],
  animated:true,colors:['#cccccc','#ddeeff'],pattern:'',rotation:0,intensity:0};
const shared = {name:'Blue',id,light:palette,dark:palette,link:'https://t.me/addtheme/blue'};
const own = {name:'Mine',id:saved,creator:true,saved:true,dark:{...palette,pattern:'9',intensity:-35}};
const download = {name:'File',id:file,saved:true,document:true};
const wallpaper = {file:'global.jpg'};
function fixture(name, args) {
  switch(name) {
    case 'chat_themes':return args.theme_id ? [{...download,document:false,light:palette}] :
      args.target==='all' ? [shared,own,download] : [shared];
    case 'wallpaper_gallery':return [{name:'Dots',id:'8-d1',pattern:true},{name:'Photo',id:'2',pattern:false}];
    case 'apply_chat_wallpaper':assert.equal(args.preview,true);return {file:'sample.svg'};
    case 'apply_chat_theme':
    case 'save_chat_theme':return {chat_themes:args.theme_id ? {[args.target||'all']:shared} : {}};
    case 'remote_chat_wallpaper':return {file:'remote.jpg'};
  }
}
verify(fixture,async ({page,panel,controls,open,sheetReady,tap,section,fits,last,calls,btn})=>{
  const click=async name=>{await tap(name);await sheetReady();};
  const count=method=>calls.filter(row=>row.name===method).length;
  const global=async()=>{await page.evaluate(()=>tgChatThemes.open(null));await sheetReady();};
  await section('customization');assert.equal(last('chat_themes'),undefined);
  await open('Telegram chat themes');await fits();
  assert.equal(count('chat_themes'),1);assert.equal(count('wallpaper_gallery'),0);
  await click('File');
  assert.equal(last('chat_themes').theme_id,file);
  assert.equal(await panel.getByRole('combobox',{name:'Preview'}).inputValue(),'light');
  await click('Apply');
  assert.deepEqual(last('apply_chat_theme'),{account:'a',target:'all',theme_id:file,dark:false});
  await global();await click('Mine');await click('Edit theme');await fits();
  assert.equal(await panel.getByLabel('Theme name').inputValue(),'Mine');
  await panel.getByLabel('Accent',{exact:true}).fill('#0055ff');await click('Save to Telegram');
  let savedTheme=last('save_chat_theme');
  assert.equal(savedTheme.theme_id,saved);assert.equal(savedTheme.settings.keep_background,true);
  assert.equal(savedTheme.settings.accent,'#0055ff');assert.equal(count('wallpaper_gallery'),0);
  await global();await click('Blue');await click('Edit a copy');await fits();
  await panel.getByLabel('Theme name').fill('Copy');
  await tap('Add · Messages');await tap('Add · Messages');assert.equal(await btn('Add · Messages').count(),0);
  await panel.getByLabel('Messages 4',{exact:true}).fill('#000022');await tap('Remove · Messages 3');
  await click('Pattern');assert.equal(await panel.locator('option[value="2"]').count(),0);
  await panel.getByLabel('Pattern').selectOption('8-d1');
  await panel.getByLabel('Colored silhouettes').check();await panel.getByLabel('Intensity').fill('65');
  await click('Preview');assert.equal(last('apply_chat_wallpaper').options.intensity,-65);
  assert.ok(await panel.locator('.theme-sample').evaluate(node=>node.style.backgroundImage.includes('sample.svg')));
  controls.fail='save_chat_theme';await click('Save to Telegram');
  assert.equal(await panel.getByRole('alert').innerText(),'Synthetic failure');
  assert.equal(await panel.getByLabel('Theme name').inputValue(),'Copy');
  controls.fail=null;await click('Save to Telegram');savedTheme=last('save_chat_theme');
  assert.equal(savedTheme.theme_id,'');assert.equal(savedTheme.settings.source_id,id);assert.equal(savedTheme.settings.pattern,'8-d1');
  assert.equal(savedTheme.settings.keep_background,false);
  assert.deepEqual(savedTheme.settings.outgoing,['#ffffff','#eef1ff','#000022']);
  assert.equal(count('wallpaper_gallery'),1);
  await global();await click('New theme');await tap('Save to Telegram');
  assert.equal(await panel.getByLabel('Theme name').evaluate(node=>node.checkValidity()),false);
  await panel.getByLabel('Theme name').fill('New');await click('Save to Telegram');
  assert.equal(last('save_chat_theme').settings.source_id,'');
  await global();await tap('Default');await click('Apply');assert.equal(last('apply_chat_theme').theme_id,'');
  await page.evaluate(()=>openWallpaperMenu(state.chats[0]));await click('Telegram chat themes');
  assert.equal(await btn('New theme').count(),0);assert.equal(last('chat_themes').target,'14');
  await tap('Blue');await tap('Apply');await tap('Cancelar');assert.equal(count('apply_chat_theme'),2);
  await tap('Apply');await click('Confirm');assert.equal(last('apply_chat_theme').target,'14');
  await page.evaluate(()=>{tgChatThemes.open(state.chats[3]);tgChatThemes.open({id:42,kind:'secret'});});
  await panel.waitFor({state:'hidden'});

  const info=await page.evaluate(({shared,palette,wallpaper})=>{
    const make=peer=>{
      const msg=h('div',{class:'msg out'},h('div',{class:'text'},'hello'));
      const node=h('div',{class:'bubbles'},msg);document.body.append(node);
      paintChatWallpaper(node,peer);return node;
    };
    const installed={...shared,dark:{...palette,file:'peer.jpg'}};
    state.appearance={chat_themes:{14:installed,all:{dark:{...palette,file:'theme.jpg'}}},chat_wallpapers:{all:wallpaper}};
    const node=make(14),other=make(15);
    const info={peer:node.style.backgroundImage,other:other.style.backgroundImage,
      ink:getComputedStyle(node.querySelector('.text')).color,fill:getComputedStyle(node.querySelector('.msg')).backgroundImage,
      accent:node.style.getPropertyValue('--accent')};
    state.appearance.chat_wallpapers[14]={file:'my.jpg'};paintChatWallpaper(node,14);
    info.localPhoto=node.style.backgroundImage;
    state.settings.color_gradients={dark:{bubble_out:{start:'#004599',end:'#880033',ink:'#ffffff'}}};
    applySettings();paintChatWallpaper(node,14);
    info.gradient=getComputedStyle(node.querySelector('.msg')).backgroundImage;
    state.settings.color_gradients={};state.appearance.chat_themes={};applySettings();paintChatWallpaper(node,14);
    info.restored=!node.hasAttribute('data-chat-theme') && !node.hasAttribute('data-theme-out') &&
      !node.style.getPropertyValue('--bubble-out') && !node.style.getPropertyValue('--accent');
    state.appearance.chat_wallpapers={_follow:true};state.connection='online';
    paintChatWallpaper(node,14);paintChatWallpaper(node,14);
    return info;
  },{shared,palette,wallpaper});
  assert.match(info.peer,/peer.jpg/);assert.match(info.other,/global.jpg/);assert.match(info.localPhoto,/my.jpg/);
  assert.equal(info.ink,'rgb(0, 0, 0)');assert.match(info.fill,/linear-gradient/);assert.equal(info.accent,'#4082ab');
  assert.match(info.gradient,/rgb\(0, 69, 153\)/);assert.equal(info.restored,true);
  await page.waitForFunction(()=>document.querySelector('[data-wallpaper-peer="14"]').style.backgroundImage.includes('remote.jpg'));
  assert.equal(count('remote_chat_wallpaper'),1);assert.equal(last('remote_chat_wallpaper').themes,true);
  assert.ok(await page.evaluate(()=>{state.connection='offline';return resolveChatBackdrop(14).background.includes('remote.jpg');}));
  controls.delay='chat_themes';await page.evaluate(()=>tgChatThemes.open(null));
  for (let i=0;!controls.resume && i<300;i++) await new Promise(resolve=>setTimeout(resolve,10));
  assert.ok(controls.resume);await page.evaluate(()=>{state.account='b';state.accountRevision++;});
  controls.resume();await panel.waitFor({state:'hidden'});
}).catch(err=>{console.error(err);process.exitCode=1;});
