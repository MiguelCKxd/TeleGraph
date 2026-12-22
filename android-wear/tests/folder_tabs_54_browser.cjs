// Real browser touch, keyboard and sheet events against an isolated mock transport.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const web=path.join(__dirname,'../src/tg_ascii_mobile/web');
const chats=[1,2,3].map(id=>({id,kind:'user',name:'Chat '+id,photo:'0',unread:id===1?10:0,
  unread_mark:id===3,muted:id===3,preview:'Preview'}));
let folders=[{id:2,title:'Personal',chats:[1,2],pins:[],all_chats:1,can_share:true},
  {id:3,title:'Work',chats:[3],pins:[],all_chats:1}];
const appearance={presentation:{header_stories:true,navigation:'tabs',tab_style:'custom',chat_swipe_mode:'mixed'}};
const resultState={stage:'ready',locked:false,account:'qa',accounts:[{key:'qa',current:true,premium:true}],
  appearance,language:'en',lock:{},connection:'online',settings:{font_size:14,bubbles:true,reduce_animations:true}};
let externalActive=false,replyToWatch, resolveWatch;
const requests=[],errors=[],composites=[];
const seen=key=>requests.filter(([method])=>method===key).map(([,args])=>args);
const api=(method,args)=>{
  requests.push([method,args]);
  switch(method) {
    case 'state':return resultState;
    case 'strings':return {};
    case 'chats':case 'contacts':return chats;
    case 'folders':return folders;
    case 'reorder_folders':
      folders=args.order.filter(Boolean).map(id=>({...folders.find(f=>f.id===id),all_chats:args.order.indexOf(0)}));
      return folders;
    case 'open':return {chat:chats[0],messages:[],outbox:{items:[]}};
    case 'calls':return {items:chats.slice(0,2).map(c=>({...c,peer:c.id,missed:c.id===2,date:1700000000})),more:false};
    case 'stories':return [{peer:1,name:'First',kind:'user',read_max:0,stories:[
      {id:15,date:Date.now()/1000-1,expires:Date.now()/1000+86400,kind:'photo'}]}];
    case 'story_options':return {...(externalActive ? {active_rtmp:'mock',active_rtmp_peer:0} : {}),targets:[{peer:0,name:'Me'},{peer:-100,name:'Team'}],remaining:2,allowed:true,
      albums:[{id:4,title:'Album'}],live:false,rtmp:true,caption_limit:200,periods:[86400],reactions:1,weekly:3,monthly:10,active_limit:1};
    case 'story_live':return args.action==='rtmp'?{key:'fake',url:'rtmps://example.invalid'}:args.action==='start'?
      {token:'mock',rtmp:true}:args.action==='status'?{viewers:0,comments:[],stars:0,messages_enabled:true}:true;
    case 'pick_files':return [{key:'fake.jpg',name:'sample.jpg'}];
    case 'publish_story':case 'close':return true;
    case 'appearance':{
      const data=args.values,ui=appearance.presentation, old=ui.animate_color_stops;
      Object.assign(ui,data.presentation_changes,data.presentation);
      if ('side_width' in data) appearance.side_width=data.side_width;
      if (ui.animate_color_stops!==old) ui.color_motion_exceptions='';
      appearance.color_stops={...appearance.color_stops,...data.color_stops};
      return appearance;
    }
    default:return [];
  }
};
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME,headless:true});
  try {
    const page=await browser.newPage({viewport:{width:390,height:844},hasTouch:true});
    page.setDefaultTimeout(5000);
    page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
    await page.addInitScript(()=>{window.EventSource=class{addEventListener(){} close(){}};});
    await page.route('**/*',async r=>{
      const u=new URL(r.request().url()), name=u.pathname;
      if(u.hostname!=='test.invalid')return r.abort();
      if(name==='/api/story_live' && r.request().postDataJSON().action==='watch') {
        requests.push(['story_live',r.request().postDataJSON()]);
        resolveWatch();
        await replyToWatch;
        return r.fulfill({json:{ok:true,result:{group:{token:'listener',state:'active',view_only:true,live_story:true}}}});
      }
      if(name.startsWith('/api/')) return r.fulfill({json:{ok:true,result:api(name.slice(5),r.request().postDataJSON()||{})}});
      if(name==='/staged')return r.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="60" height="90"><rect width="60" height="90" fill="red"/></svg>'});
      if(name==='/upload') {
        composites.push([u.searchParams.get('name'),r.request().postDataBuffer()]);
        return r.fulfill({json:{ok:true,result:{key:'collage.jpg',name:'Collage.jpg'}}});
      }
      if(name==='/avatar')return r.fulfill({status:404});
      try { await r.fulfill({path:path.join(web,name==='/'?'index.html':name)}); } catch {await r.abort();}
    });
    const sh=page.locator('#sheet-layer');
    const exact=(text)=>sh.getByText(text,{exact:true});
    const tabs=page.locator('#tabs .tab');
    await page.goto('http://test.invalid/?t=test&platform=Android');
    await page.waitForFunction(()=>state.started && document.querySelectorAll('#tabs .tab').length===3);
    const counter=page.locator('.chats-tab-counter');
    assert.equal(await counter.innerText(),'1');
    assert.ok((await tabs.nth(1).getAttribute('class')).includes('on'));
    await tabs.first().click({button:'right'});
    assert.equal(await page.evaluate(()=>state.folder),null);
    await exact('Show unread').click();
    assert.equal(await page.locator('#chatlist .row').count(),1);
    assert.equal(seen('folder_bulk').length,0);
    await tabs.first().click();await tabs.nth(1).click();
    const cdp=await page.context().newCDPSession(page);
    const swipe=async(x1,x2,selector='#chatlist .row')=>{
      const rect=await page.locator(selector).first().boundingBox();
      const send=(type,x)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:type==='touchEnd'?[]:[{x,y:rect.y+rect.height/2}]});
      await send('touchStart',x1);
      for(let i=1;i<=7;i++)await send('touchMove',x1+(x2-x1)*i/7);
      await send('touchEnd',x2);
    };
    await swipe(205,32);await page.waitForFunction(()=>state.folder===3);
    assert.equal(seen('open').length,0);
    await swipe(207,34);
    await page.locator('.news-scroll').waitFor();
    const view=()=>page.evaluate(()=>state.view);
    assert.equal(await view(),'news');
    await page.evaluate(()=>{
      const child=document.createElement('div');
      child.id='embedded';
      child.style.cssText='display:block;width:100%;height:64px;overflow-x:auto';
      child.innerHTML='<div style="width:700px;height:40px"></div>';
      document.querySelector('.news-scroll').prepend(child);
    });
    await swipe(157,346,'#embedded');
    assert.equal(await view(),'news');
    await page.evaluate(()=>document.querySelector('#embedded').remove());
    await swipe(158,353,'.news-scroll');
    assert.deepEqual(await page.evaluate(()=>[state.view,state.folder]),['chats',3]);
    // Test the mounted order (search does not count), both end stops,
    // another section, RTL and the folder-only gesture without folders.
    await page.evaluate(()=>{
      Object.assign(state.appearance.presentation,{tab_order:'contacts,chats,stories,calls',tab_search:true,chat_swipe_mode:'folders'});
      render();
    });
    await swipe(215,30);
    await page.locator('.scroll.stories .story-row').first().waitFor();
    await swipe(215,30,'.scroll.stories');assert.equal(await view(),'calls');
    await swipe(215,30,'.scroll.calls');assert.equal(await view(),'calls');
    await swipe(145,351,'.scroll.calls');assert.equal(await view(),'stories');
    await page.locator('.scroll.stories .story-row').first().waitFor();
    await swipe(145,351,'.scroll.stories');assert.equal(await view(),'chats');
    await page.evaluate(()=>{
      state.rtl=true; document.documentElement.dir='rtl';
      state.folders=[]; state.folder=null; render();
    });
    await swipe(215,30);assert.equal(await view(),'contacts');
    await page.locator('#contactlist .row').first().waitFor();
    await swipe(215,30,'#contactlist');assert.equal(await view(),'contacts');
    await page.evaluate(()=>{state.contactSelection=new Set([1]);});
    await swipe(148,353,'#contactlist');assert.equal(await view(),'contacts');
    await page.evaluate(()=>{state.contactSelection=null;});
    await page.evaluate(()=>document.documentElement.toggleAttribute('data-keyboard',true));
    await swipe(148,353,'#contactlist');assert.equal(await view(),'contacts');
    await page.evaluate(()=>document.documentElement.removeAttribute('data-keyboard'));
    await swipe(148,353,'#contactlist');assert.equal(await view(),'chats');
    await page.evaluate(async()=>{
      state.rtl=false;document.documentElement.dir='ltr';
      await fetchFolders(true);state.folder=3;
      state.appearance.presentation.chat_swipe_mode='telegram_android';render();
    });
    await swipe(201,30);assert.equal(await view(),'chats');
    await page.evaluate(()=>{
      Object.assign(state.appearance.presentation,{tab_order:'',tab_search:false,chat_swipe_mode:'mixed',navigation:'menu'});
      render();
    });
    await swipe(201,30);assert.equal(await view(),'chats');
    await page.evaluate(()=>{state.appearance.presentation.navigation='tabs';render();});
    assert.equal(seen('open').length,0);
    assert.equal(seen('mark_read_chat').length,0);
    console.log('Folder edges, adjacent sections, custom order, RTL, keyboard and disabled bar OK');
    await swipe(142,349);await page.waitForFunction(()=>state.folder===null);
    await tabs.first().click({button:'right'});
    await exact('Reorder tabs').click();
    assert.equal(await page.locator('#chatlist').evaluate(el=>el.inert),true);
    await page.locator('[data-order="2"] .tab-grip').press('ArrowRight');
    await page.locator('.tab-order-controls').getByText('Done').click();
    await page.waitForFunction(()=>!document.getElementById('chatlist').inert);
    assert.deepEqual(seen('reorder_folders').at(-1).order,[0,2,3]);
    console.log('Folder selection, mixed swipe, filter and reorder OK');
    await page.locator('.story-stack').click();
    await page.locator('.chat-story-create').click();
    const entry=await sh.locator('.item').allTextContents();
    await exact('Collage').click();
    const collage=sh.locator('.story-collage');
    const attach=sh.locator('.actions .primary');
    assert.equal(await attach.isDisabled(),true);
    const cell=collage.getByRole('button').first();
    assert.notEqual(await cell.evaluate(el=>getComputedStyle(el).backgroundColor),'rgba(0, 0, 0, 0)');
    await sh.locator('select').first().selectOption('6');
    assert.equal(await collage.getByRole('button').count(),6);
    await sh.locator('select').first().selectOption('0');
    for(let i=0;i<2;++i){
      await collage.getByRole('button').nth(i).click();
      await collage.locator('canvas').nth(i).waitFor();
    }
    await attach.click();
    await exact('Allow screenshots').waitFor();
    assert.equal(composites.length,1);
    assert.equal(composites[0][0],'Collage.jpg');
    assert.equal(composites[0][1].readUInt16BE(0),0xffd8);
    assert.equal(seen('publish_story').length,0);
    await page.evaluate(()=>closeSheet(true));
    await page.locator('.chat-story-create').click();
    await exact('Photo library').click();
    await exact('Allow screenshots').waitFor();
    assert.equal(seen('pick_files').at(-1).kind,'gallery');
    await sh.locator('textarea').fill('Story');
    await exact('Story elements').click();await exact('Add reaction').click();
    assert.equal(await sh.locator('.story-pin').count(),1);
    await sh.locator('.actions .primary').click();
    await page.waitForFunction(()=>!currentSheetPanel);
    assert.equal(seen('publish_story').length,1);
    assert.equal(seen('publish_story')[0].options.areas[0].type,'reaction');
    assert.equal(seen('publish_story')[0].audience,'contacts');
    await page.evaluate(()=>openStories());
    await page.locator('.story-tools .primary').first().click();
    assert.deepEqual(await sh.locator('.item').allTextContents(),entry);
    await exact('Live').click(); await exact('Show stream key').waitFor();
    assert.equal(await sh.locator('[type=password]').inputValue(),'fake');
    assert.equal(seen('story_live').length,1);
    await sh.locator('.actions .primary').click();
    await sh.locator('[role=alertdialog]').getByRole('button').first().click();
    assert.equal(seen('story_live').length,1);
    await sh.locator('.actions .primary').click();
    await sh.locator('[role=alertdialog]').getByText('Confirm',{exact:true}).click();
    await exact('End live stream').waitFor();
    assert.equal(seen('story_live').filter(x=>x.action==='start').length,1);
    externalActive=true;
    await page.evaluate(()=>{closeSheet();storyBroadcast=null;storyComposePanel(null);});
    await exact('End live stream').click();
    assert.equal(seen('story_live').filter(x=>x.action==='start').length,1);
    assert.equal(seen('story_live').filter(x=>x.action==='rtmp').length,1);
    await sh.locator('[role=alertdialog]').getByText('Confirm',{exact:true}).click();
    await page.waitForFunction(()=>!currentSheetPanel);
    assert.equal(seen('story_live').at(-1).action,'stop');
    assert.equal(seen('story_live').at(-1).token,'mock');
    externalActive=false;
    const watchStarted=new Promise(resolve=>{resolveWatch=resolve;});
    let unpause;
    replyToWatch=new Promise(resolve=>{unpause=resolve;});
    await page.evaluate(()=>storyViewer([{peer:3,name:'Channel',read_max:0,stories:[
      {id:67,kind:'live',date:Date.now()/1000,expires:Date.now()/1000+120}]}],0));
    const join=page.locator('.story-viewer').getByText('Join call',{exact:true});
    await join.waitFor();
    assert.equal(seen('story_live').filter(x=>x.action==='watch').length,0);
    await join.click();
    await watchStarted;
    await page.evaluate(()=>document.querySelector('.story-viewer').close());
    unpause();
    for(let i=0;i<50 && !seen('group_call_action').some(x=>x.token==='listener');i++) await page.waitForTimeout(20);
    assert.deepEqual(seen('group_call_action').at(-1),{action:'leave',token:'listener'});
    assert.equal(seen('story_live').filter(x=>x.action==='watch').length,1);
    assert.equal(seen('story_read').length,0);
    console.log('Shared creator, media, reaction, recovery and live viewer cancellation OK');
    await page.evaluate(()=>{state.settingsTab='appearance';go('settings');});
    const key='p:tab_badge_text_color';
    const picker=page.locator('[data-ramp="'+key+'"]').first();
    await picker.evaluate(el=>{while(el){if(el.tagName==='DETAILS')el.open=true;el=el.parentElement;}});
    await picker.click();
    assert.equal(await sh.locator('.ramp-toggle').isVisible(),false);
    await sh.getByLabel('Add',{exact:true}).click();
    await sh.locator('.ramp-toggle input').check();
    await sh.locator('.actions .primary').click();
    await page.evaluate(()=>appearanceWrites);
    assert.equal(appearance.presentation.color_motion_exceptions,key);
    assert.equal(await page.evaluate(()=>rampMoves('p:title_color')),false);
    await page.evaluate(()=>{state.settings.reduce_animations=false;applySettings();});
    assert.equal(await page.evaluate(()=>document.documentElement.hasAttribute('data-ramp-motion')),true);
    assert.equal(await page.evaluate(()=>getComputedStyle(document.documentElement).animationName),'tg-ramp-turn');
    await page.emulateMedia({reducedMotion:'reduce'});
    assert.equal(await page.evaluate(()=>getComputedStyle(document.documentElement).animationName),'none');
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.evaluate(()=>saveLook({presentation_changes:{tab_badge_shape:'number',animate_color_stops:true}}));
    assert.equal(appearance.presentation.color_motion_exceptions,'');
    assert.equal(await counter.evaluate(el=>getComputedStyle(el).backgroundImage),'none');
    assert.equal(await counter.evaluate(el=>el.querySelector('bdi').classList.contains('multicolor')),true);
    console.log('Counter, gradient toggles and reduced motion OK');
    await page.setViewportSize({width:980,height:768});
    await page.evaluate(async()=>{
      await saveLook({side_width:360,presentation_changes:{split_sections:'chats,settings',
        tab_order:'chats,settings,contacts',chat_swipe_mode:'mixed',navigation:'tabs'}});
      state.appearance.layout='double';go('chats',{folder:3});await openChat(1);
    });
    await page.waitForFunction(()=>state.open?.peer===1);
    const divider=page.getByRole('separator',{name:'Double view'});
    const side=page.locator('.pane.side');
    const beforeOpen=seen('open').length;
    const beforeClose=seen('close').length;
    const mounted=await page.locator('#field').elementHandle();
    const press=await divider.boundingBox();
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:press.x+3,y:press.y+250}]});
    await exact('Swap panels').waitFor();
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    await exact('Swap panels').click();
    await page.evaluate(()=>appearanceWrites);
    assert.equal(appearance.presentation.swap_panels,true);
    assert.ok((await side.boundingBox()).x>600);
    assert.equal((await side.boundingBox()).width,360);
    await swipe(616,706,'.divider');
    await page.evaluate(()=>appearanceWrites);
    assert.equal(appearance.side_width,270);
    await divider.press('ArrowLeft');
    await page.evaluate(()=>appearanceWrites);
    assert.equal(appearance.side_width,294);
    await divider.press('Enter');
    await exact('Reset panel sizes').click();
    await page.evaluate(()=>appearanceWrites);
    assert.equal(appearance.side_width,0);
    assert.equal(appearance.presentation.swap_panels,true);
    assert.ok(await mounted.evaluate(node=>node===document.querySelector('#field')));
    assert.equal(seen('open').length,beforeOpen);
    assert.equal(seen('close').length,beforeClose);
    await page.evaluate(()=>{state.rtl=true;document.documentElement.dir='rtl'; render();});
    assert.equal((await side.boundingBox()).x,0);
    const rtlWidth=(await side.boundingBox()).width;
    await divider.press('ArrowRight');
    await page.evaluate(()=>appearanceWrites);
    assert.equal(appearance.side_width,Math.round(rtlWidth)+24);
    await page.evaluate(()=>{state.rtl=false;document.documentElement.dir='ltr'; render();});
    await swipe(424,221,'.pane.main .chat-scroll');
    assert.equal(await view(),'chat');
    await swipe(822,658);
    await page.waitForFunction(()=>state.view==='settings');
    assert.equal(await page.evaluate(()=>state.open?.peer),1);
    const count=seen('close').length;
    await swipe(822,658,'#settings-scroll');
    await page.waitForFunction(()=>state.open===null);
    await page.evaluate(()=>go('chats'));
    await page.waitForFunction(()=>state.open?.peer===1);
    assert.equal(seen('close').length,count+1);
    assert.ok((await side.boundingBox()).x>600);
    await divider.click({button:'right'});
    await exact('Swap panels').click();
    await page.evaluate(()=>appearanceWrites);
    assert.equal((await side.boundingBox()).x,0);
    console.log('Long press, keyboard, resize, RTL, preserved composer and swapped sections OK');
    await page.evaluate(()=>{state.settings.show_seconds=true;callsView(false);});
    await page.locator('.call-group .missed').waitFor();
    await page.locator('.call-group button[aria-label="Call details"]').first().click();
    await exact('Open chat').waitFor();
    const timestamp=await page.evaluate(()=>new Date(1700000000000).toLocaleString(state.language || undefined,
      {dateStyle:'short',timeStyle:'medium'}));
    assert.equal(await page.locator('.call-group .when').first().textContent(),timestamp);
    assert.ok((await sh.locator('.call-options .scroll p').first().textContent()).includes(timestamp));
    assert.deepEqual(errors,[]);
    console.log('Split views and calls OK');
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
