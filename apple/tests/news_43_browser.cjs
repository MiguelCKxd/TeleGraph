// Real TeleGraph Web, with deterministic synthetic RPC data and no outside network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
let chromium;
try { ({chromium} = require('playwright')); } catch { process.exit(77); }
const executablePath = process.env.CHROME || chromium.executablePath();
if (!fs.existsSync(executablePath)) process.exit(77);
const before = !!process.env.NEWS_BEFORE, shots = process.env.NEWS_SHOTS;
const web = path.resolve(process.env.NEWS_BEFORE || path.join(__dirname, '../src/tg_ascii_mobile/web'));
const origin = 'http://127.0.0.1:19835';
const channels = ['Atlas de viajes', 'El observatorio', 'Ciudad abierta', 'Cultura en vivo', 'En bicicleta', 'Notas de diseño'];
const texts = [
  'Cuatro rutas junto al lago para ver el amanecer. La primera sale del refugio y sube por un camino de pinos hasta el mirador. Lleva agua y una chaqueta porque en la cima aún hace frío.',
  'La lluvia de estrellas alcanza su máximo esta noche. Consulta nuestro mapa para encontrar un cielo oscuro.',
  'La biblioteca del barrio amplía su horario hasta las diez durante los exámenes.',
  'Esta semana arranca el ciclo de jazz en los patios del centro histórico. Entrada libre hasta completar aforo.',
  'Una vuelta a la costa en 45 segundos.',
  'Cómo combinar la tipografía, el color y el espaciado para mejorar la lectura.'
];
const rows = channels.map((channel, i) => ({channel, text:texts[i], peer:-1000000000110-i, id:i+1,
  media:i===0?'video/webm':i===4?'photo':'', duration:i===0?45:0, views:2450+i*51,
  preview_safe:[0,4].includes(i), can_share:true, date:Math.floor(Date.now()/1000)-60*(8+i*12)}));
rows[0].peer_style = {dark:['#2277aa'], light:['#883311']};
rows[2].peer_style = {dark:['invalid']};
rows[3].color = 0;
const landscape = '<svg width="384" height="216" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="sky" x2="0" y2="100%"><stop stop-color="#6482c1"/><stop offset="60%" stop-color="#ffe2c7"/><stop offset="100%" stop-color="#4295a1"/></linearGradient></defs><rect width="384" height="216" fill="url(#sky)"/><circle cx="238" cy="68" r="32" fill="#ffdd9b"/><path d="M0 113 95 35 211 115 308 59 384 113V134H0" fill="#815a7a"/><path d="M0 66 138 123 0 157M384 99 263 125 384 145" fill="#253752"/><path d="M0 109 155 156 0 216M384 147 290 180 384 192" fill="#13303b"/></svg>';
(async()=>{
  const browser = await chromium.launch({executablePath, headless:true});
  try {
    const page = await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,locale:'es-ES'});
    const calls = [], errors = [], external = [];
    // A real, silent stream generated entirely in memory. No camera, microphone or network.
    const video = await page.evaluate(async () => {
      const canvas=document.createElement('canvas'), ctx=canvas.getContext('2d');
      canvas.width=160; canvas.height=90;
      const stream=canvas.captureStream(12), chunks=[];
      const recorder=new MediaRecorder(stream,{mimeType:'video/webm;codecs=vp8'});
      recorder.ondataavailable=event=>chunks.push(event.data);
      const ended=new Promise(resolve=>{recorder.onstop=resolve;});
      recorder.start();
      for(let i=0;i<8;i++){
        ctx.fillStyle=i%2?'#224477':'#113366';
        ctx.fillRect(0,0,160,90);
        await new Promise(resolve=>setTimeout(resolve,85));
      }
      recorder.stop(); await ended;
      stream.getTracks().forEach(track=>track.stop());
      return [...new Uint8Array(await new Blob(chunks).arrayBuffer())];
    });
    const shot = async name => {
      if (!shots) return;
      await page.locator('#toast').waitFor({state:'hidden'});
      await page.waitForTimeout(140);
      await page.screenshot({path:path.join(shots,name+'.png')});
    };
    page.setDefaultTimeout(5000);
    page.on('pageerror', e=>{errors.push(e.message);console.error(e.stack);});
    const state = {account:'demo',stage:'ready',language:'es',connection:'online',accounts:[],
      appearance:{font:'system',presentation:{navigation:'tabs',controls:'icons',text_decoration:false}},
      settings:{reduce_animations:true, background_color:'#101924',text_color:'#ecf2fb',accent_color:'#73c6ff',font_size:13,menu_radius:18,button_radius:12}};
    const replies = {state,chats:rows.map((r,i)=>({name:r.channel,id:r.peer,kind:'channel',photo:'0',
      peer_style:i===1?{dark:['#c15e33']}:null})),
      pinned:[],recent_searches:[],folders:[],contacts:[],languages:[['es','Español'],['en','English']],windows:[],strings:{
        'Share':'Compartir','More options':'Más opciones','Save':'Guardar','Back':'Volver','Close':'Cerrar',
        "News settings":"Ajustes de Noticias",
        "Reload feed":"Recargar feed",
        "Mark all as read":"Marcar todo como leído",
        "Compact":"Compacto",
        "Expanded":"Expandido",
        "More like this":"Más así",
        "Less like this":"Menos así",
        "Post hidden. Anything else?":"Se ocultó el post. ¿Algo más?",
        "Don't show posts from {channel}":"No mostrar posts de {channel}",
        "Don't show posts like this":"No mostrar posts como este",
        "What interests you?":"¿Qué te interesa?",
        "Interests":"Intereses",
        "Translate posts":"Traducir posts",
        "Do not translate posts in":"No traducir posts en",
        "Include archived channels":"Incluir canales archivados",
        "Channels from folders":"Canales de carpetas",
        "Hidden channels":"Canales ocultos",
        "Show channel":"Mostrar canal",
        "Show more":"Mostrar más",
        "Show translation":"Mostrar traducción",
        "All folders":"Todas las carpetas",
        "No hidden channels":"No hay canales ocultos",
        "Show original":"Mostrar original",
        "Undo":"Deshacer"
      }};
    const filters = {section:'added',expanded:false,translate_to:'es',skip_languages:['en'],include_archived:false,folder_ids:[]};
    const settings = {categories:['Viajes','Cultura','Ciencia','Música','Ciclismo','Tecnología','Deportes'].map((title,i) =>
      ({id:i+1,title,emoji:['🌏','🎨','🔭','🎧','🚴','💻','⚽'][i]})),selected:[2,5],
      folders:[{id:90,title:'Noticias locales'},{id:91,title:'Ciencias'}]};
    const recommendations = rows.map((row,i)=>({...row,unread:true,
      original:i===1?'Original language.':'',url:i===2?'https://example.invalid/biblioteca':'',link_title:'Horario de la biblioteca',
      text:i===3?row.text.repeat(5):row.text,protected:i===5}));
    const hidden = new Map(), dismissed = new Set();
    let failAction = '', reject, holdRefresh = true, releaseRefresh;
    function answer(name,args) {
      switch(name) {
      case 'news_settings':return {...filters,...(args.details?settings:{})};
      case 'news_update':
        Object.assign(args.changes.selected ? settings : filters,args.changes);
        return {...filters,...args.changes};
      case 'news_page':{
        const all=args.section==='added'?rows:recommendations;
        return {status:'ok',rows:all.filter(row=>!hidden.has(row.peer)&&!dismissed.has(row.id)&&
          (!args.query||row.text.includes(args.query))),more:false,sponsored:[],interests_at:args.section==='for_you'&&!args.query?2:-1};
      }
      case 'news_preview':return {rows:[{...rows.find(r=>r.peer===args.peer),id:25,text:'Otra publicación del canal'}]};
      case 'news_hidden':return {channels:[...hidden.values()].filter(r=>r.channel.includes(args.query)),next:''};
      case 'news_action':
        if(args.action==='hide_channel')hidden.set(args.peer,rows.find(r=>r.peer===args.peer));
        if(args.action==='show_channel')hidden.delete(args.peer);
        if(args.action==='less')dismissed.add(args.id);
        return true;
      default:return replies[name]??null;
      }
    }
    await page.route('**/*',async route=>{
      const url=new URL(route.request().url()), file=url.pathname.slice(1)||'index.html';
      if(url.origin!==origin) {external.push(url.origin);return route.abort();}
      if(file==='events') return route.fulfill({contentType:'text/event-stream',body:': demo\n\n'});
      if(file.startsWith('api/')) {
        const name=file.slice(4), args=route.request().postDataJSON()||{};
        calls.push({name,args});
        if(name==='news_page' && args.refresh && holdRefresh){
          holdRefresh=false;
          await new Promise(resolve=>{releaseRefresh=resolve;});
        }
        if(name==='news_action' && args.action===failAction){
          failAction='';
          await new Promise(resolve=>{reject=resolve;});
          return route.fulfill({json:{ok:false,error:'Sin conexión'}}).catch(()=>{});
        }
        return route.fulfill({json:{ok:true,result:await answer(name,args)}}).catch(()=>{});
      }
      if(file==='media'&&url.searchParams.get('thumb')==='0'&&url.searchParams.get('id')==='1')
        return route.fulfill({contentType:'video/webm',body:Buffer.from(video)});
      if(file==='media') return route.fulfill({contentType:'image/svg+xml',body:landscape});
      if(!/^[\w.]+$/.test(file)||!fs.existsSync(path.join(web,file)))return route.fulfill({status:404});
      return route.fulfill({path:path.join(web,file)});
    });
    await page.goto(origin+'/?platform=Android&t=fixture');
    await page.waitForFunction(()=>state.started&&state.chats.length);
    const news=page.getByRole('navigation').getByRole('button',{name:'Noticias'});
    await news.click();
    const first=page.locator('.news-post[data-message]').first();
    await first.waitFor();
    await shot(before?'01-before':'02-after');
    if(before)return;
    const requests=name=>calls.filter(c=>c.name===name).map(c=>c.args);
    const actions=kind=>requests('news_action').filter(a=>a.action===kind);
    const waitFor=async condition=>{
      for(let i=0;i<100;i++){if(await condition())return;await page.waitForTimeout(20);}
      throw new Error(condition+'\n'+errors.join('\n'));
    };
    const btn=(name,root=page)=>root.getByRole('button',{name,exact:typeof name==='string'});
    const scope=page.locator('.news-feed'), modal=page.locator('#sheet-layer');
    const layout=page.locator('.news-layout');
    const feedSearch=page.locator('.news-scroll .news-search');
    const post=id=>scope.locator('[data-message="'+id+'"]');
    const headline=id=>post(id).locator('.news-channel strong').evaluate(el=>getComputedStyle(el).color);
    assert.equal(await headline(1),'rgb(34, 119, 170)');
    assert.equal(await headline(2),'rgb(193, 94, 51)');
    assert.equal(await headline(3),'rgb(115, 198, 255)');
    assert.equal(await headline(4),'rgb(225, 80, 82)');
    await page.evaluate(()=>EVENTS.peer_palettes({styles:[{color:0,dark:['#aabbcc']}]}));
    assert.equal(await headline(4),'rgb(170, 187, 204)');
    await page.evaluate(()=>{
      state.settings.theme='light';
      state.appearance.presentation.peer_colors=false;
      applySettings();
    });
    assert.equal(await headline(1),'rgb(136, 51, 17)');
    const setting=await page.evaluate(()=>{
      const toggle=()=>tgPresentation.settings().querySelector('[data-presentation-key=news_peer_colors] [role=switch]');
      const initial=toggle().getAttribute('aria-checked');
      EVENTS.appearance({...state.appearance,presentation:{...state.appearance.presentation,news_peer_colors:false}});
      return [initial,toggle().getAttribute('aria-checked')];
    });
    assert.deepEqual(setting,['true','false']);
    assert.equal(await headline(1),'rgb(115, 198, 255)');
    await page.evaluate(()=>{
      state.settings.theme='dark';
      EVENTS.appearance({...state.appearance,presentation:{...state.appearance.presentation,news_peer_colors:true}});
    });
    assert.equal(await headline(1),'rgb(34, 119, 170)');
    assert.equal(await headline(2),'rgb(193, 94, 51)');
    const swipe=async(id,dx)=>{
      const rect=await post(id).boundingBox(), x=dx>0?75:300, y=rect.y+rect.height*.56;
      await page.mouse.move(x,y); await page.mouse.down(); await page.mouse.move(x+dx,y,{steps:10}); await page.mouse.up();
    };
    const pinch=async (spread,y=240)=>{
      await page.locator('.news-scroll').evaluate((node,{spread,y})=>{
        for(const [type,span] of [['touchstart',100],['touchmove',spread]]) {
          const touches=[-1,1].map((sign,i)=>new Touch({identifier:i,target:node,clientX:180+sign*span/2,clientY:y}));
          node.dispatchEvent(new TouchEvent(type,{bubbles:true,cancelable:true,touches}));
        }
      },{spread,y});
    };
    assert.deepEqual(requests('news_page').map(q=>q.section),['added']);
    assert.equal(await layout.getAttribute('aria-label'),'Expandido');
    await feedSearch.fill('observatorio');
    assert.equal(await page.locator('.news-rail:visible').count(),1);
    await feedSearch.clear();
    assert.equal(requests('news_page').length,1);
    await feedSearch.blur();
    await page.emulateMedia({reducedMotion:'no-preference'});
    // The lazy loader assigns src on a later frame, after the filter is cleared.
    await page.waitForFunction(()=>document.querySelector('.news-feed .news-thumb')?.naturalWidth>0);
    // Sample the real positions at a common animation time, without relying on frame rates.
    const motion=await scope.evaluate(async feed=>{
      state.settings.reduce_animations=false;
      const scroll=feed.parentElement, button=document.querySelector('.news-layout');
      const first=feed.querySelector('.news-rail'), second=first.nextElementSibling;
      const image=first.querySelector('.news-thumb');
      const rect=selector=>first.querySelector(selector).getBoundingClientRect();
      const read=()=>({
        anchor:first.getBoundingClientRect().top, next:second.getBoundingClientRect().top,
        avatar:rect('.avatar').width, name:rect('strong').left, text:rect('p').left,
        width:rect('.news-media').width, left:rect('.news-media').left, top:rect('.news-media').top,
      });
      const sample=fraction=>{
        for(const a of scroll.getAnimations({subtree:true})){
          a.pause(); a.currentTime=fraction*a.effect.getTiming().duration;
        }
        return read();
      };
      const finish=async()=>{
        const animations=scroll.getAnimations({subtree:true});
        for(const a of animations)a.finish();
        await Promise.all(animations.map(a=>a.finished));
        return read();
      };
      const small=read();
      button.click();
      const start=sample(0), expanding=sample(.25), large=await finish();
      button.click();
      const shrinking=sample(.25);
      button.click();
      const reversed=sample(0);
      await finish();
      button.click();
      const end=await finish();
      state.settings.reduce_animations=true;
      return {small,start,expanding,large,shrinking,reversed,end,
        reused:first.querySelector('.news-thumb')===image, clean:!feed.querySelector('.news-sizing')};
    });
    const {small,start,expanding,large,shrinking,reversed,end}=motion;
    assert.ok(motion.reused && motion.clean && large.width>small.width*2);
    for(const key of Object.keys(small)){
      assert.ok(Math.abs(start[key]-small[key])<1,key+' at start');
      assert.ok(Math.abs(reversed[key]-shrinking[key])<1,key+' on reversal');
      assert.ok(Math.abs(end[key]-small[key])<1,key+' at end');
      for(const mid of [expanding,shrinking]){
        if(key==='anchor')assert.ok(Math.abs(mid[key]-small[key])<1);
        else assert.ok((small[key]-mid[key])*(large[key]-mid[key])<0,key+' must move between layouts');
      }
    }
    // Pinch below the first post, then verify both independent ways of disabling motion.
    const thirdTop=async()=>(await post(3).boundingBox()).y;
    const anchored=await thirdTop();
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.evaluate(()=>{state.settings.reduce_animations=false;});
    await pinch(145,anchored+20);
    assert.ok(Math.abs(await thirdTop()-anchored)<1);
    assert.ok(await scope.evaluate(feed=>feed.matches('.expanded') && !feed.getAnimations({subtree:true}).length));
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.evaluate(()=>{state.settings.reduce_animations=true;});
    await layout.click();
    assert.ok(await scope.evaluate(feed=>!feed.matches('.expanded') && !feed.getAnimations({subtree:true}).length));
    await waitFor(()=>requests('news_update').filter(q=>'expanded' in q.changes).length===6 && !filters.expanded);
    assert.equal(requests('news_page').length,1);
    await layout.click();
    await waitFor(()=>filters.expanded);
    await shot('03-expanded');
    await pinch(65);
    await waitFor(()=>!filters.expanded);
    await pinch(145);
    await waitFor(()=>filters.expanded);
    const center=await layout.boundingBox();
    await page.mouse.move(center.x+15,center.y+15);
    await page.mouse.down();
    await btn('Recargar feed',modal).waitFor();
    await page.mouse.up();
    await shot('04-menu');
    await btn('Recargar feed',modal).click();
    await waitFor(()=>releaseRefresh);
    assert.ok(requests('news_page').at(-1).refresh);
    assert.equal(await first.isVisible(),true);
    releaseRefresh();
    await waitFor(async()=>!(await page.locator('.news-status').innerText()).includes('Cargando'));
    await first.waitFor();
    await layout.click({button:'right'});
    await btn('Marcar todo como leído',modal).click();
    await waitFor(()=>actions('read_all').length===1);
    await first.locator('.news-media').click();
    await page.locator('.media-viewer[open] video').waitFor({state:'attached'});
    await waitFor(()=>actions('open_media').length===1);
    await page.waitForFunction(()=>document.querySelector('.media-viewer video')?.currentTime>0);
    await page.keyboard.press('Escape');
    await page.locator('.media-viewer').waitFor({state:'detached'});
    await btn('Para ti').click();
    await waitFor(()=>filters.section==='for_you');
    await page.locator('.news-interests').waitFor();
    await layout.click();
    await shot('05-interests');
    const interests=page.locator('.news-interests');
    await btn(/Ciencia/,interests).click();
    await btn('Guardar',interests).click();
    await waitFor(()=>settings.selected.includes(3));
    await interests.waitFor();
    assert.equal(await btn(/Ciencia/,interests).getAttribute('aria-pressed'),'true');
    await btn('Mostrar original',scope).click();
    assert.match(await post(2).innerText(),/Original language/);
    await btn('Mostrar traducción',scope).click();
    const cacheReads=requests('news_kept').length;
    await feedSearch.fill('biblioteca');
    await waitFor(()=>requests('news_page').at(-1).query==='biblioteca');
    await post(3).waitFor();
    await waitFor(async()=>await page.locator('.news-rail').count()===1);
    assert.equal(requests('news_kept').length,cacheReads);
    await feedSearch.clear();
    await post(1).waitFor();
    await feedSearch.blur();
    await swipe(1,125);
    await waitFor(()=>actions('more').length===1);
    assert.equal(await page.locator('.media-viewer').count(),0);
    await swipe(2,-125);
    await btn('Deshacer').waitFor();
    await shot('06-undo');
    await btn('Deshacer').click();
    assert.equal(actions('less').length,0);
    assert.ok(await post(2).isVisible());
    const rect=await post(2).boundingBox();
    await page.mouse.move(rect.x+140,rect.y+30);
    await page.mouse.down();
    await page.locator('.news-popover').waitFor();
    await page.mouse.up();
    await modal.getByText('Otra publicación del canal').waitFor();
    await shot('07-preview');
    assert.equal(requests('open').length,0);
    await btn(/Menos así/,modal).click();
    await btn(/No mostrar posts de El observatorio/).click();
    await waitFor(()=>actions('hide_channel').length===1);
    assert.equal(actions('less').length,0);
    await post(2).waitFor({state:'detached'});
    await btn('Añadidos').click();
    assert.equal(await post(2).count(),0);
    await feedSearch.fill('observatorio');
    assert.equal(await page.locator('.news-rail:visible').count(),0);
    await feedSearch.clear();
    await btn('Para ti').click();
    await post(6).click({button:'right'});
    await page.locator('.news-popover').waitFor();
    assert.equal(await btn('Compartir',modal).count(),0);
    await page.keyboard.press('Escape');
    await page.evaluate(()=>tgNews.openNewsSettings());
    await modal.getByText('Canales ocultos').waitFor();
    await shot('08-settings');
    await btn(/Canales ocultos/,modal).click();
    await modal.getByRole('searchbox').fill('observatorio');
    await waitFor(()=>requests('news_hidden').at(-1).query==='observatorio');
    await btn('Mostrar canal',modal).click();
    await waitFor(()=>actions('show_channel').length===1);
    await modal.getByText('No hay canales ocultos').or(modal.getByText('Sin resultados.')).waitFor();
    await btn('Volver',modal).click();
    await btn(/Canales de carpetas/,modal).click();
    await btn('Noticias locales',modal).click();
    await btn('Guardar',modal).click();
    await waitFor(()=>filters.folder_ids[0]===90);
    await modal.getByRole('switch',{name:'Incluir canales archivados'}).click();
    await waitFor(()=>filters.include_archived);
    await btn(/No traducir posts en/,modal).click();
    await btn('Italiano',modal).click();
    await btn('Guardar',modal).click();
    await waitFor(()=>filters.skip_languages.includes('it'));
    await modal.getByRole('combobox').selectOption('pt');
    await waitFor(()=>filters.translate_to==='pt');
    await modal.getByRole('switch',{name:'Traducir posts'}).click();
    await waitFor(()=>filters.translate_to==='');
    await btn(/Intereses/,modal).click();
    await btn(/Música/,modal).click();
    await btn('Guardar',modal).click();
    await waitFor(()=>settings.selected.includes(4));
    await btn('Cerrar',modal).click();
    await post(1).waitFor();
    const updates=requests('news_update').length;
    await page.evaluate(data=>EVENTS.news_settings(data),{...filters,expanded:true});
    await page.locator('.news-feed.expanded').waitFor();
    assert.equal(requests('news_update').length,updates);
    await btn('Mostrar más',scope).click();
    assert.equal(await post(4).locator('.complete').count(),1);
    assert.equal(await post(3).getByRole('link').count(),1);
    await post(4).click({button:'right'});
    await btn(/Menos así/,modal).click();
    await btn(/No mostrar posts como este/).click();
    await waitFor(()=>actions('less').length===1);
    await btn('Añadidos').click();
    await post(3).waitFor();
    assert.equal(await post(4).count(),0);
    await btn('Para ti').click();

    // Failed dismissals must restore all matching posts, even when both sets of
    // results have changed while waiting for the server.
    for(const action of ['hide_channel','less']){
      failAction=action;
      reject=null;
      await post(3).click({button:'right'});
      await btn(/Menos así/,modal).click();
      await btn(action==='less'?/No mostrar posts como este/:/No mostrar posts de Ciudad abierta/).click();
      await waitFor(()=>!!reject);
      await btn('Añadidos').click();
      await feedSearch.fill('biblioteca');
      assert.equal(await page.locator('.news-rail:visible').count(),0);
      await btn('Para ti').click();
      const previous=requests('news_page').length;
      await feedSearch.fill('biblioteca');
      await waitFor(()=>requests('news_page').length>previous);
      await post(3).waitFor({state:'attached'});
      assert.equal(await post(3).isVisible(),false);
      reject();
      await post(3).waitFor();
      await feedSearch.clear();
      await post(1).waitFor();
      await btn('Añadidos').click();
      assert.equal(await page.locator('.news-rail:visible').count(),1);
      assert.ok(await post(3).isVisible());
      await feedSearch.clear();
      await btn('Para ti').click();
    }
    await post(5).click({button:'right'});
    await btn(/Menos así/,modal).click();
    await page.evaluate(()=>{state.settingsTab='chats';go('settings');});
    await waitFor(()=>actions('less').length===3);
    await btn('Ajustes de Noticias').click();
    await modal.getByText('Canales ocultos').waitFor();
    await page.evaluate(()=>{state.account='demo2';state.accountRevision++;go('chats');});
    await modal.waitFor({state:'hidden'});
    assert.ok(calls.filter(c=>c.name.startsWith('news_')).every(c=>c.args.account==='demo'));
    assert.equal(requests('send').length,0);

    // Check native browser touch sequences on iOS, where the global back gesture
    // would otherwise consume a horizontal swipe starting in the leading third.
    filters.expanded=false;
    filters.section='added';
    await page.goto(origin+'/?platform=iOS&t=fixture');
    await page.waitForFunction(()=>state.started&&state.chats.length);
    await news.click();
    await post(1).waitFor();
    const client=await page.context().newCDPSession(page);
    const touch=(type,...xs)=>client.send('Input.dispatchTouchEvent',{
      type,touchPoints:xs.map((x,id)=>({x,y:176,id})),
    });
    await touch('touchStart',70);
    await touch('touchMove',110);
    await touch('touchMove',175);
    await touch('touchEnd');
    await waitFor(()=>actions('more').length===2);
    assert.equal(await page.evaluate(()=>state.view),'news');
    await touch('touchStart',140,240);
    await touch('touchMove',95,285);
    await touch('touchEnd');
    await waitFor(()=>filters.expanded);
    assert.equal(await page.locator('.news-popover').count(),0);
    assert.equal(requests('open').length,0);
    await post(1).click({button:'right'});
    await btn('Compartir',modal).click();
    await waitFor(()=>actions('forward').length===1);
    assert.deepEqual(await page.evaluate(()=>state.forwarding),{account:'demo',peer:rows[0].peer,id:rows[0].id});
    assert.equal(requests('forward').length,0);
    console.log('News controls, viewer, recommendations, preview, undo, per-account settings and events verified.');
    assert.deepEqual(errors,[]);
    assert.deepEqual(external,[]);
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
