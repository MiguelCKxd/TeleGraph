// Only loopback fixtures. No Telegram requests, device data or persisted settings.
const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
const label = 'Adapt incoming bubbles to wallpaper';
const color = 'Incoming bubble color source';
const theme = {id:'1234567890123456789',name:'Night',dark:{colors:['#ff0000','#0000ff'],incoming:'#202020',incoming_telegram:'#323232'}};
const tinted = {id:'567',name:'Tinted',creator:true,saved:true,dark:{
  incoming:'#25354a',incoming_tinted:true,accent:'#123456',colors:['#123456','#abcdef']}};
const look = {adaptive_incoming_chats:{},adaptive_incoming_themes:{},incoming_source_chats:{},incoming_source_themes:{}};
function fixture(method,args) {
  if (method === 'designs') return {designs:[]};
  if (method === 'chat_themes') return [theme,tinted];
  if (method === 'save_chat_theme') return look;
  if (method === 'apply_chat_wallpaper') return {file:'sample.svg'};
  if (method !== 'appearance') return;
  assert.equal(args.account,'a');
  for (const [key,value] of Object.entries(args.values)) {
    if (key === 'adaptive_incoming' || key === 'incoming_source') look[key] = value;
    else {
      const option = key.startsWith('incoming_source') ? value.source : value.enabled;
      if (option === null) delete look[key+'s'][value.target];
      else look[key+'s'][value.target] = option;
    }
  }
  return look;
}

verify(fixture,async ({page,section,open,tap,sheetReady,panel,fits,last,calls,controls}) => {
  const requests = [];
  await page.route(/\/(chat-wallpaper|background)\?/,route=>{
    const url = new URL(route.request().url());
    const clean = url.searchParams.get('bubble')==='1';
    if (clean) requests.push(url);
    const fill = clean?'red':'green';
    route.fulfill({contentType:'image/svg+xml', headers:{'Cache-Control':'no-store'},
      body:'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="200"><rect width="100" height="200" fill="'+fill+'"/><rect y="100" width="100" height="100" fill="blue"/></svg>'});
  });
  const saved = () => page.evaluate(() => appearanceWrites);
  const choose = async value => {
    await panel.getByLabel(label).selectOption(value);
    await saved();
  };
  await section('appearance');
  const general = page.getByRole('switch',{name:label});
  const globalSource = page.getByLabel(color);
  const source = panel.getByLabel(color);
  assert.equal(await general.getAttribute('aria-checked'),'false');
  assert(await globalSource.isHidden());
  await general.click();
  await saved();
  assert.deepEqual(last('appearance'),{account:'a',values:{adaptive_incoming:true}});
  assert.equal(await globalSource.inputValue(),'auto');
  await globalSource.selectOption('telegraph'); await saved();
  assert.deepEqual(last('appearance').values,{incoming_source:'telegraph'});
  await section('customization');
  await open('Chat background');
  await tap(label);
  assert.equal(await panel.getByRole('switch',{name:label}).getAttribute('aria-checked'),'true');
  assert.equal(await source.inputValue(),'telegraph');
  await page.evaluate(()=>openWallpaperMenu(state.chats[0]));
  await tap('Color / gradient');
  await page.waitForFunction(()=>document.querySelector('.wallpaper-swatch')?.style.getPropertyValue('--field-image'));
  const swatch = panel.locator('.wallpaper-swatch');
  assert(await swatch.evaluate(n=>{
    const image=n.querySelector('img').getBoundingClientRect(), message=n.querySelector('.msg').getBoundingClientRect();
    return image.height>100 && message.top>=image.top && message.bottom<=image.bottom;
  }));
  assert.equal(requests.at(-1).searchParams.get('preview'),'1');
  assert.equal(await source.inputValue(),'');
  await source.selectOption('auto'); await saved();
  assert.deepEqual(last('appearance').values,{incoming_source_chat:{target:'14',source:'auto'}});
  await choose('false');
  assert(await source.isHidden());
  assert(await swatch.locator('.msg').isHidden());
  await fits();
  assert.deepEqual(last('appearance').values,{adaptive_incoming_chat:{target:'14',enabled:false}});
  await page.evaluate(()=>tgChatThemes.open(null));
  await sheetReady(); await tap('Night'); await fits();
  const sample = panel.locator('.theme-sample');
  assert.equal(await sample.evaluate(n=>n.hasAttribute('data-adaptive-in')),true);
  const sampleColor = ()=>sample.evaluate(n=>getComputedStyle(n.firstChild).backgroundColor);
  assert.equal(await sampleColor(),'rgb(32, 32, 32)');
  await source.selectOption('telegram'); await saved();
  assert.deepEqual(last('appearance').values,{incoming_source_theme:{target:theme.id,source:'telegram'}});
  assert.equal(await sampleColor(),'rgb(50, 50, 50)');
  await choose('false');
  assert.equal(await sampleColor(),'rgb(32, 32, 32)');
  assert.deepEqual(last('appearance').values,{adaptive_incoming_theme:{target:theme.id,enabled:false}});
  assert.equal(await sample.evaluate(n=>n.hasAttribute('data-adaptive-in')),false);
  controls.fail = 'appearance';
  await choose('true');
  assert.equal(await panel.getByLabel(label).inputValue(),'false');
  controls.fail = null;
  await page.evaluate(()=>openWallpaperMenu(state.chats[0]));
  await tap(label); await choose('true');
  assert.equal(await source.inputValue(),'auto');
  await source.selectOption(''); await saved();
  assert.deepEqual(last('appearance').values,{incoming_source_chat:{target:'14',source:null}});
  assert.deepEqual(await page.evaluate(theme=>{
    state.appearance.chat_themes = {all:theme,15:{id:'other',dark:{id:theme.id}}};
    return [adaptiveIncoming('14'),adaptiveIncoming('15'),adaptiveIncoming('16'),adaptiveIncoming('14',theme,'light')];
  },theme),[true,false,false,false]);
  await choose('');
  assert.deepEqual(last('appearance').values,{adaptive_incoming_chat:{target:'14',enabled:null}});
  assert(!calls.some(({name})=>name==='save_chat_theme' || name==='apply_chat_theme'));
  const paints = await page.evaluate(()=>{
    const palette = {id:'different',incoming:'#182533',incoming_telegram:'#254049'};
    state.appearance={adaptive_incoming:true,chat_themes:{all:{id:'base',dark:palette}},
      presentation:{incoming_text_color:'#254049',incoming_metadata_color:'#254049'}};
    const look=state.appearance;
    const node=h('div',{class:'bubbles'});
    const paint = () => {tgChatThemes.paint(node,14);return node.style.getPropertyValue('--bubble-in');};
    const values=[paint(),node.style.getPropertyValue('--ui-incoming-text'),node.style.getPropertyValue('--ui-incoming-metadata')];
    look.incoming_source='telegraph'; values.push(paint());
    look.incoming_source_themes={different:'telegram'}; values.push(paint());
    look.incoming_source_chats={14:'auto'}; palette.incoming='#999999'; values.push(paint());
    palette.incoming_custom=false; values.push(paint());
    const gradient={start:'#123456', end:'#456789', ink:'#ffffff'};
    state.settings.color_gradients={dark:{bubble_in:gradient}};
    values.push(paint());
    look.incoming_source_chats[14]='telegram';values.push(paint());
    look.adaptive_incoming=false; delete look.chat_themes;
    values.push(paint(),gradient.start);
    state.settings.color_gradients={};
    return values;
  });
  assert.deepEqual(paints,['#254049','#ffffff','#ffffff','#182533','#254049','#999999','#254049',
    'linear-gradient(135deg, #123456, #456789)','#254049','','#123456']);
  await page.evaluate(()=>tgChatThemes.open(null));
  await sheetReady(); await tap('Tinted'); await tap('Edit theme');
  await source.selectOption('auto'); await saved();
  const accent = panel.getByLabel('Accent',{exact:true});
  await accent.fill('#0088ff');
  assert.equal(await sampleColor(),'rgb(33, 48, 64)');
  await accent.fill('#007aff');
  assert.equal(await sampleColor(),'rgb(26, 41, 64)');
  await tap('Save to Telegram'); await sheetReady();
  assert.equal('incoming_colors' in last('save_chat_theme').settings,false);
  await page.evaluate(()=>tgChatThemes.open(null));
  await sheetReady(); await tap('Tinted'); await tap('Edit theme');
  await panel.getByLabel('Incoming messages · Only on this device 1',{exact:true}).fill('#feffaa');
  await source.selectOption('telegram'); await saved();
  await tap('Save to Telegram'); await sheetReady();
  assert.deepEqual(last('save_chat_theme').settings.incoming_colors,['#feffaa']);

  requests.length=0;
  const surface = page.locator('#probe');
  await page.evaluate(()=>{
    closeSheet(true);
    state.settings.bubbles = true;
    state.appearance = {chat_wallpapers:{all:{file:'panel.svg'}}};
    const probe = h('div',{class:'chat-scroll bubbles',id:'probe',
      style:'position:fixed;left:40px;top:110px;width:200px;height:200px;overflow:auto;z-index:99999'});
    for (const kind of ['', ' out', ' service', ' bare-art', ...Array(24).fill('')]) {
      probe.append(h('article',{class:'msg'+kind,style:'height:32px;margin:0;padding:0;border:0;width:150px;box-sizing:border-box'}));
    }
    document.body.append(probe);
    paintChatWallpaper(probe,14);
  });
  const turn = async (enabled,theme='dark') => surface.evaluate((n,[enabled,theme])=>{
    document.documentElement.dataset.theme = theme;
    state.appearance.adaptive_incoming = enabled;
    paintChatWallpaper(n,14);
  },[enabled,theme]);
  assert.equal(await surface.getAttribute('data-adaptive-in'),null);
  assert.equal(requests.length,0);
  await turn(true,'light');
  assert.equal(await surface.getAttribute('data-adaptive-in'),null);
  assert.equal(requests.length,0);
  await turn(true); await turn(true);
  await page.waitForFunction(()=>document.querySelector('#probe').style.getPropertyValue('--field-image').includes('blob:'));
  const pixel = async (x,y) => page.evaluate(async ([data,x,y])=>{
    const photo = new Image();
    photo.src='data:image/png;base64,'+data;
    await photo.decode();
    const context=document.createElement('canvas').getContext('2d');
    context.drawImage(photo,-x,-y);
    return [...context.getImageData(0,0,1,1).data].slice(0,3);
  },[(await page.screenshot()).toString('base64'),x,y]);
  const first = await pixel(55,125), below = await pixel(55,255);
  // Telegram Night #1D1D1D blended at 90% with the clean image, not its green pattern.
  assert(first[0]>=50 && first[0]<=53 && first[1]===26 && first[2]===26,first.join(','));
  assert.deepEqual(below,[26,26,first[0]]);
  assert.deepEqual(await surface.evaluate(n=>[...n.children].slice(1,4).map(el=>getComputedStyle(el,'::before').content)),
    ['none','none','none']);
  await surface.evaluate(n=>{n.scrollTop=128;});
  assert.deepEqual(await pixel(55,125),first);
  assert.equal(requests.length,1);
  await surface.evaluate(n=>{
    state.appearance.chat_wallpapers.all.file='photo.jpg';
    n.style.width='140px';
    paintChatWallpaper(n,14);
  });
  await page.waitForFunction(()=>document.querySelector('#probe').style.getPropertyValue('--field-size')==='140px 280px');
  assert.equal(requests.length,2);
  const objectUrl = await surface.evaluate(n=>incomingFields.get(n).objectUrl);
  await turn(false);
  assert.equal(await surface.evaluate(n=>n.style.getPropertyValue('--field-image')),'');
  assert.equal(await surface.getAttribute('data-adaptive-in'),null);
  assert.equal(await page.evaluate(url=>fetch(url).then(()=>true,()=>false),objectUrl),false);
  const manual = await surface.evaluate(n=>{
    state.appearance={adaptive_incoming:true};
    state.settings.color_gradients={dark:{bubble_in:{start:'#123456', end:'#456789', ink:'#ffffff'}}};
    applySettings();
    paintChatWallpaper(n,14);
    const fill=()=>getComputedStyle(n.firstChild).backgroundImage;
    const active=fill();
    state.appearance.adaptive_incoming=false;
    paintChatWallpaper(n,14);
    return [active,fill()];
  });
  assert.equal(manual[0],manual[1]);
  assert.match(manual[0],/linear-gradient/);
  assert.equal(requests.length,2);
  await surface.evaluate(n=>{
    state.appearance={adaptive_incoming:true,chats:{14:'interface'},background:'own.jpg',dim:50};
    paintChatWallpaper(n,14);
  });
  await page.waitForFunction(()=>document.querySelector('#probe').style.getPropertyValue('--field-image').includes('linear-gradient'));
  assert.equal(requests.at(-1).pathname,'/background');
  assert.equal(requests.at(-1).searchParams.get('name'),'own.jpg');
  assert.equal(requests.length,3);
  await surface.evaluate(n=>{state.settings.bubbles=false;paintChatWallpaper(n,14);});
  assert.equal(await surface.getAttribute('data-adaptive-in'),null);
}).catch(error=>{console.error(error);process.exitCode=1;});
