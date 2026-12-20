// A customised two-row header with no online status. The connection alert must
// remain in the title row, including after several drops, resizes and RTL flips.
const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
verify(()=>[], async ({page})=>{
  for (const width of [280,320,375,430]) {
    await page.setViewportSize({width,height:720});
    for (const font of [12,16,22,40]) for (const rtl of [false,true]) {
      const result = await page.evaluate(async ({font,rtl})=>{
        state.view='chats';state.connection='online';state.rtl=rtl;
        state.settings.font_size=font;state.settings.ascii_text=false;
        state.accounts=[{current:true,key:'a',label:'Account',emoji_status:'123'}];
        state.appearance.presentation={show_online:false, primary_action:'compose', header_alignment:'center',
          header_font_size:font===12 || font===16 ? 72 : 0,header_left:'edit,search',header_right:'settings,archive',list_status:true,
          list_title_mode:'custom',list_title:'ABC '.repeat(20)};
        applySettings();render();
        document.documentElement.dir=rtl ? 'rtl' : 'ltr';
        const bar=document.querySelector('.custom-chat-header');
        const controls=[...bar.querySelectorAll('button:not(.emoji-status)')].filter(n=>n.getBoundingClientRect().width);
        const box=n=>n.getBoundingClientRect();
        const inside=(child,parent)=>child.top>=parent.top-.5 && child.left>=parent.left-.5 &&
          child.bottom<=parent.bottom+.5 && child.right<=parent.right+.5;
        const overlap=(a,b)=>a.left<b.right-.5 && b.left<a.right-.5 && a.top<b.bottom-.5 && b.top<a.bottom-.5;
        const settle=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
        await settle();
        const original=controls.map(box), before=box(bar);
        for (const connection of ['offline','reconnecting','online']) {
          state.connection=connection;updateStatus();await settle();
          const alert=document.getElementById('connection-alert');
          if (controls.some((node,i)=>Math.abs(box(node).left-original[i].left)>.5 ||
              Math.abs(box(node).top-original[i].top)>.5) || Math.abs(before.height-box(bar).height)>.5) return 'controls shifted';
          if (connection==='online') {
            if (!alert.hidden || bar.querySelector('.connection-cell')) return 'stale alert';
            continue;
          }
          if (alert.hidden || !inside(box(alert),box(bar)) || box(alert).width<44 || box(alert).height<44) return 'alert bounds';
          const interactive=[...bar.querySelectorAll('button:not(#connection-alert),.title .label')].filter(n=>box(n).width);
          if (interactive.some(node=>overlap(box(node),box(alert)))) return 'alert overlaps a button or label';
          const title=bar.querySelector('.title');
          if (parseFloat(getComputedStyle(title).paddingInlineEnd)<box(alert).width) return 'unprotected title';
          if (bar.scrollWidth>bar.clientWidth) return 'header overflow';
        }
        return 'ok';
      },{font,rtl});
      assert.equal(result,'ok',JSON.stringify({width,font,rtl,result}));
    }
  }
}).catch(error=>{console.error(error);process.exitCode=1;});
