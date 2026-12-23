// Real browser layout and animation. Only the transport and touch path are synthetic.
const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');

verify(()=>[], async ({page})=>{
  for (const width of [320,390,820,1024]) {
    await page.setViewportSize({width,height:710});
    // Wait for the responsive pane to be replaced before starting a new gesture.
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
    await page.evaluate(()=>{
      Object.assign(state.appearance.presentation ??= {}, {chat_swipe_mode:'folders'});
      state.settings.reduce_animations=false;
      state.chats=Array.from({length:35},(_,i)=>({id:i+1,name:'Chat '+i,kind:'user',preview:'Text '+i}));
      state.folders=[{id:7,title:'Source',chats:state.chats.slice(0,20).map(c=>c.id),pins:[1,2]},
                     {id:8,title:'Destination',chats:state.chats.slice(20).map(c=>c.id),pins:[21]}];
      state.foldersLoaded=true;
      state.folder=7;
      state.view=state.list='chats';
      drawFolderTabs();
      drawChatList();
      const html=document.documentElement;
      html.setAttribute('data-list-blur','');
      html.style.setProperty('--ui-row-height','87px');
      html.style.setProperty('--ui-avatar-size','51px');
      const list=document.getElementById('chatlist');
      window.touchFolder = (type,pct)=>{
        const list=document.getElementById('chatlist'),rect=list.parentElement.getBoundingClientRect();
        const point=new Touch({identifier:1,target:list,clientX:rect.left+rect.width*pct,clientY:rect.top+185});
        list.dispatchEvent(new TouchEvent('touch'+type,{
          touches:['end','cancel'].includes(type)?[]:[point],changedTouches:[point],bubbles:true,cancelable:true
        }));
      };
      list.parentElement.scrollTop=115;
      window.coords=sel=>{
        const {x,y,width,height}=document.querySelector(sel).getBoundingClientRect();
        return [x,y,width,height].map(v=>Math.round(v));
      };
    });
    await page.waitForFunction(()=>{const tabs=document.querySelector('#tabs').getBoundingClientRect();return tabs.height>0&&Math.abs(document.querySelector('.chat-list-edge').getBoundingClientRect().top-tabs.bottom)<1;});
    await page.evaluate(()=>Promise.all(document.getAnimations().filter(a=>a.effect.getTiming().iterations===1).map(a=>a.finished.catch(()=>{}))));
    const before=await page.evaluate(()=>[coords('#tabs'),coords('.chat-list-edge')]);
    await page.evaluate(()=>{touchFolder('start',.66);touchFolder('move',.21);});
    await page.waitForFunction(()=>document.getElementById('chatlist').style.transform);
    const drag=await page.evaluate(()=>[coords('#tabs'),coords('.chat-list-edge'),coords('.folder-peek .row'),coords('.folder-peek .avatar')]);
    assert.deepEqual(drag.slice(0,2),before);
    assert.equal(drag[2][3],87);
    assert.equal(drag[3][2],51);
    // Reverse on lift, without a final move notification.
    await page.evaluate(()=>touchFolder('end',.75));
    assert.deepEqual(await page.evaluate(()=>[state.folder,document.querySelectorAll('.folder-peek').length]),[7,0]);
    await page.evaluate(()=>{touchFolder('start',.7);touchFolder('move',.1);touchFolder('end',.1);state.accountRevision++;});
    await page.waitForFunction(()=>!document.querySelector('.folder-peek'));
    assert.equal(await page.evaluate(()=>state.folder),7);
    await page.evaluate(()=>{touchFolder('start',.7);touchFolder('move',.1);touchFolder('end',.1);});
    await page.waitForFunction(()=>state.folder===8);
    assert.deepEqual(await page.evaluate(()=>[coords('#chatlist .row')[3],coords('#chatlist .avatar')[2]]),[87,51]);
    await page.evaluate(()=>{sheet('First',[],null,false);closeSheet();sheet('Second',[],null,false);});
    await page.waitForFunction(()=>!document.querySelector('#sheet-layer .sheet')?.getAnimations().length);
    assert.equal(await page.locator('#sheet-layer:not([hidden]) h3').textContent(),'Second');
    await page.evaluate(()=>closeSheet(true));
  }
}).catch(error=>{console.error(error);process.exitCode=1;});
