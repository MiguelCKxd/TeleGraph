"""Browser regression coverage using local fixtures, without Telegram or personal data."""
from pathlib import Path
import shutil
import subprocess
import unittest

WEB = Path(__file__).resolve().parents[1] / 'src/tg_ascii_mobile/web'
NODE = shutil.which('node')


@unittest.skipUnless(NODE, 'Requires Node')
class ComposerWeb521(unittest.TestCase):
    def test_select_format_dates_edited_targets_and_reminders(self):
        result = subprocess.run([NODE, '-'], input=BROWSER, text=True, cwd=WEB,
                                capture_output=True, timeout=50)
        if result.returncode == 77:
            self.skipTest('Requires Playwright and Chromium')
        self.assertEqual(result.returncode, 0, result.stderr)


BROWSER = r"""
const fs = require('node:fs'), assert = require('node:assert/strict');
let chromium;
try { ({chromium} = require('playwright')); } catch { process.exit(77); }
const executablePath = process.env.CHROME || chromium.executablePath();
if (!fs.existsSync(executablePath)) process.exit(77);
(async () => {
  const browser = await chromium.launch({executablePath, headless:true});
  try {
    const page = await browser.newPage({viewport:{width:390,height:844},hasTouch:true,isMobile:true,reducedMotion:'reduce'});
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/*', route => {
      const file = new URL(route.request().url()).pathname.slice(1) || 'index.html';
      if (file === 'events') return route.fulfill({contentType:'text/event-stream',body:': ok\n\n'});
      if (file.startsWith('api/')) {
        const fixture = {state:{account:'a',language:'en',stage:'ready',locked:false,accounts:[],
          settings:{font_size:14},appearance:{},lock:{}},strings:{},chats:[],folders:[],windows:[],calls:[]};
        return route.fulfill({json:{ok:true,result:fixture[file.slice(4)] ?? null}});
      }
      if (!/^[\w.]+$/.test(file) || !fs.existsSync(file)) return route.fulfill({status:404});
      return route.fulfill({path:file});
    });
    await page.goto('http://127.0.0.1/?t=fixture');
    await page.waitForFunction(() => state.started);
    await page.evaluate(() => {
      source.close();
      window.calls = [];
      window.premium = false;
      window.fail = false;
      api = async (method, params) => {
        calls.push({method,params});
        if (method === 'premium') return {premium};
        if (method === 'scheduled') return [];
        if (fail && method.endsWith('_reminder')) throw Error('Offline');
        return {ok:true};
      };
      state.open = {peer:7,chat:{id:7,kind:'user',self:true},isSelf:true,messages:[]};
      state.appearance.presentation = {format_position:'below',format_visibility:'selection'};
      const log = h('div', {id:'messages'});
      document.getElementById('app').replaceChildren(h('div',{style:'display:flex;flex-direction:column;width:100%;height:100%'},
        h('div',{id:'scroll',style:'flex:1;overflow:auto'}, log), composer()));
      window.field = document.getElementById('field');
      composerMode();
    });
    const field = page.locator('#field'), bar = page.locator('#format-bar');
    const trigger = page.locator('#selection-format'), submit = page.locator('#sheet-layer button.primary');
    const text = '😀 Hi\nsecond line\nthird';
    await field.fill(text);
    assert(await bar.isHidden());
    await field.click({clickCount:3});
    await bar.waitFor({state:'visible'});
    assert.deepEqual(await field.evaluate(e=>[e.selectionStart,e.selectionEnd]),[0,text.length]);
    assert((await bar.boundingBox()).y > (await field.boundingBox()).y);
    await bar.locator('[aria-label="Bold"]').click();
    assert.deepEqual(await page.evaluate(()=>draftContents(7,field.value).formats),[[0,text.length-1,'bold','']]);
    await page.evaluate(()=>{
      state.appearance.presentation = {format_position:'above',format_visibility:'always'};
      composerMode();
    });
    assert((await bar.boundingBox()).y < (await field.boundingBox()).y);
    await page.evaluate(()=>{
      state.appearance.presentation = {format_position:'menu',format_visibility:'always'};
      field.focus();field.setSelectionRange(3,5);composerMode();
    });
    assert(await bar.isHidden());
    await trigger.waitFor({state:'visible'});
    await trigger.click();
    assert.deepEqual(await page.locator('#sheet-layer .item').allTextContents().then(xs=>xs.slice(0,10)),
      ['Quote','Spoiler','Bold','Italic','Mono','Link','Date','Strikethrough','Underline','Code']);
    await page.locator('#sheet-layer .item').filter({hasText:/^Date$/}).click();
    await submit.click();
    const [range] = await page.evaluate(()=>draftContents(7,field.value).formats);
    assert.deepEqual(range.slice(0,3),[2,4,'date']);
    assert(/^\d+$/.test(range[3]));
    assert.equal(await field.inputValue(), text);
    await page.evaluate(()=>{
      const sample = {id:123,date:1800000000,text:'date\nx = 1',sender:'QA',formats:[[0,4,'date','1800000000'],[5,10,'pre','swift']]};
      state.open.messages=[sample];
      window.log = document.getElementById('messages');
      log.replaceChildren(messageNode(sample));
    });
    assert.equal(await page.locator('#messages .formatted-date').textContent(),'date');
    assert.equal(await page.locator('#messages code').textContent(),'x = 1');
    assert.equal(await page.locator('#messages .code-head button').count(),1);
    const date=page.locator('#messages .formatted-date');
    const action = text => page.locator('#sheet-layer .item').filter({hasText:text}).first().click();
    await date.click();
    const downloaded = page.waitForEvent('download');
    await action('Add to calendar');
    const file = await downloaded;
    const event=fs.readFileSync(await file.path(),'utf8');
    assert(event.includes('DTSTART:20270115T080000Z') && !event.includes('x = 1'));
    await date.click();
    await action('Create a reminder');
    const later = await page.evaluate(()=>localMinute(new Date(Date.now()+3600000)));
    await page.locator('#sheet-layer [type=datetime-local]').fill(later);
    await page.locator('#sheet-layer [type=checkbox]').check();
    await page.locator('#sheet-layer select').selectOption('604800');
    await submit.click();
    assert.equal(await page.evaluate(()=>calls.filter(x=>x.method==='date_reminder').length),0);
    await page.evaluate(()=>{window.premium=true;});
    await submit.click();
    await submit.waitFor({state:'hidden'});
    const forward=await page.evaluate(()=>calls.filter(x=>x.method==='date_reminder'));
    assert.equal(forward.length,1);
    assert.equal(forward[0].params.message,123);
    assert.equal(forward[0].params.peer,7);
    assert.equal(forward[0].params.repeat_period,604800);
    assert.equal(forward[0].params.silent,true);
    await page.evaluate(()=>scheduledList(state.open.chat));
    await action('Create a reminder');
    await page.locator('#sheet-layer textarea').fill('Independent note');
    await submit.click();
    await page.locator('#sheet-layer .item').first().waitFor();
    assert.equal(await field.inputValue(),text);
    await page.evaluate(()=>{closeSheet(true);window.fail=true;scheduleSheet();});
    await submit.click();
    assert.equal(await field.inputValue(),text);
    assert(await submit.isVisible());
    await page.evaluate(()=>{window.fail=false;});
    await submit.click();
    await submit.waitFor({state:'hidden'});
    assert.equal(await field.inputValue(),'');
    assert.deepEqual(await page.evaluate(()=>calls.filter(x=>x.method==='note_reminder').map(x=>x.params.text)),
      ['Independent note',text,text]);
    assert(await page.evaluate(()=>NO_RETRY.has('date_reminder') && NO_RETRY.has('note_reminder')));
    await page.evaluate(()=>{
      window.menus=[];
      messageMenu = row=>menus.push(row.text);
      window.change = text=>{
        const item={id:123,text,date:1800000000,sender:'QA',edited:true};
        state.open.messages=[item];log.replaceChildren(messageNode(item));
      };
      change('old text');
    });
    const node=page.locator('#m123');
    await node.hover();
    await page.mouse.down();
    await page.evaluate(()=>change('edited text'));
    await page.waitForTimeout(600);
    await page.mouse.up();
    assert.deepEqual(await page.evaluate(()=>menus),['edited text']);
    await node.hover();await page.mouse.down();
    await page.evaluate(()=>{state.open.messages=[];log.replaceChildren();});
    await page.waitForTimeout(600);await page.mouse.up();
    assert.deepEqual(await page.evaluate(()=>menus),['edited text']);
    await page.evaluate(()=>{
      state.appearance.presentation = {format_position:'below',format_visibility:'keyboard'};
      field.focus();composerMode();
    });
    await bar.waitFor({state:'visible'});
    await field.blur();
    await bar.waitFor({state:'hidden'});
    await page.evaluate(()=>{state.appearance.presentation.format_visibility='typing';composerMode();});
    assert(await bar.isHidden());
    await field.fill('Hi');
    await bar.waitFor({state:'visible'});
    await page.evaluate(()=>{
      state.appearance.presentation.format_position='menu';composerMode();
      field.value='one\ntwo\nthree';resizeComposer(field);
    });
    for (let i=0;i<3;i++) await field.tap({position:{x:15,y:16}});
    await trigger.waitFor({state:'visible'});
    assert.deepEqual(await field.evaluate(e=>[e.selectionStart,e.selectionEnd]),[0,13]);
    const floating=await page.evaluate(()=>{
      const win={opened:true,draftReady:true,account:state.account,peer:12,
        draft:{...emptyDraft(),text:'😀test',custom:[[0,1,'42','😀']]}};
      const editor=h('textarea',{...draftGestures()});
      editor.value=win.draft.text;state.windows.push(win);
      win.node=h('div',{class:'wincompose'}, formatBar(editor,win),
        h('div',{class:'composer-field'},editor,selectionFormat(editor,win)));
      document.getElementById('app').append(win.node);
      editor.focus();editor.setSelectionRange(2,6);updateFormatUI(editor);
      applyFormat('pre',editor,win);
      return win.draft;
    });
    assert.deepEqual(floating.formats,[[1,5,'pre','']]);
    assert.deepEqual(floating.custom,[[0,1,'42','😀']]);
    assert.deepEqual(errors,[]);
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exit(1);});
"""
