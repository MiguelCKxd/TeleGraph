"""Telegram's web AI editor. No account, Telegram connection or system webview needed."""
from pathlib import Path
import shutil
import subprocess
import unittest


WEB = Path(__file__).resolve().parents[1] / 'src/tg_ascii_mobile/web'
NODE = shutil.which('node')


class AIWriterWeb(unittest.TestCase):
    def test_existing_actions_stay_available_and_editor_never_sends_directly(self):
        index = (WEB / 'index.html').read_text('utf-8')
        self.assertIn('href="ai_writer.css"', index)
        self.assertLess(index.index('src="ai_writer.js"'), index.index('src="app.js"'))
        app = (WEB / 'app.js').read_text('utf-8')
        original = app.split('function composeAI() {')[1].split('function openComments(')[0]
        self.assertIn("api('compose_ai'", original)
        self.assertIn('window.tgAIWriter.classic(field)', original)
        self.assertIn('window.tgAIWriter?.options()', app)
        self.assertIn('window.tgAIWriter?.update(field)', app)
        source = (WEB / 'ai_writer.js').read_text('utf-8')
        for action in ('create', 'update', 'save', 'remove', 'delete', 'resolve', 'example',
                       'chat_style', 'set_chat_style', 'applied'):
            self.assertIn(f"'{action}'", source)
        for method in ('ai_tone', 'ai_write'):
            self.assertIn(f"NO_RETRY.add('{method}')", source)
        self.assertNotRegex(source, r"\bsend\s*\(|['\"]send(?:_files)?['\"]")

    @unittest.skipUnless(NODE, 'Requires Node')
    def test_line_count_unicode_styles_duplicate_emoji_and_server_diff(self):
        writer = (WEB / 'ai_writer.js').read_text('utf-8')
        functions = (writer[writer.index('  const available'):writer.index('  function update(')] +
                     writer[writer.index('  function formatted('):writer.index('  const textBox')])
        program = functions + r"""
const assert = require('node:assert/strict');
const state = {open:{chat:{kind:'group'}}};
const unavailableWindow = () => false;
const getComputedStyle = () => ({paddingTop:'9.5px', paddingBottom:'9.5px', lineHeight:'20.25px'});
const field = {isConnected:true, value:'a long line without a hard break', scrollHeight:80};
assert(canWrite(field)); assert(!multiline(field));
field.scrollHeight = 100; assert(multiline(field));
state.open.chat.kind='secret'; assert(!canWrite(field));
state.open.chat.kind='group'; state.editing={}; assert(!canWrite(field));
state.editing=null; field.value='  \n\n\n\n  '; assert(!canWrite(field));
const formatText = (text, formats, emojis, open) => [{text, formats, emojis, open}];
const draft = {text:'😀Hi😀!',draft_formats:[[1,3,'bold','']],custom:[[3,4,'9223372036854775806','😀']]};
const runs = formatted(draft);
assert.deepEqual(runs, [
  {text:'😀Hi',formats:[[2,4,'bold','']],emojis:[],open:false},
  {text:'😀',formats:[],emojis:[['9223372036854775806','😀']],open:false},
  {text:'!',formats:[],emojis:[],open:false}
]);
assert.deepEqual(formatted({...draft,formats:[[2,4,'bold','']]}), runs);
const h = (tag, attrs, value) => [tag, value];
assert.deepEqual(changes({text:'😀ABC',changes:[[4,5,'delete'],[2,3,'replace','XYZ'],[3,4,'insert']]}),
  ['😀',['del','XYZ'],['ins','A'],'',['ins','B'],'',['del','C'],'']);
"""
        subprocess.run([NODE, '-'], input=program, text=True, check=True, cwd=WEB)

    @unittest.skipUnless(NODE, 'Requires Node')
    def test_real_composer_preview_and_stale_results(self):
        """As in the other *_browser.cjs tests use Playwright, optionally with CHROME."""
        result = subprocess.run([NODE, '-'], input=BROWSER, text=True, cwd=WEB,
                                capture_output=True, timeout=40)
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
    const page = await browser.newPage({viewport:{width:390,height:844},reducedMotion:'reduce'});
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
    const result = await page.evaluate(async () => {
      source.close();
      const calls = [], events = [];
      const record = (key, value) => events.push([key, value]);
      const tick = () => new Promise(resolve => setTimeout(resolve, 0));
      const answer = {text:'😀Hi😀!',formats:[[2,4,'bold','']],draft_formats:[[1,3,'bold','']],
        custom:[[3,4,'9223372036854775806','😀']],emojis:[['9223372036854775806','😀']]};
      let finish;
      api = async (method, params) => {
        calls.push({method,params});
        if (method === 'ai_write') return new Promise(resolve => {finish = () => resolve(answer);});
        if (method === 'ai_tones') return {tones:[{title:'Short',key:'default:brief'}],title_max:12,prompt_max:120};
      };
      const sheetButton = text => [...document.querySelectorAll('#sheet-layer button')].find(
        item => item.textContent.endsWith(text));
      const press = async text => {sheetButton(text).click();await tick();};
      state.open = {peer:7,chat:{kind:'group'},messages:[]};
      document.getElementById('app').replaceChildren(composer());
      const field = document.getElementById('field');
      const set = text => {field.value=text;resizeComposer(field);composerMode();};
      set('a\nb\nc');
      const trigger = document.querySelector('.ai-writer-trigger');
      record('three', trigger.hidden);
      set('a\nb\nc\nd'); record('four', !trigger.hidden);
      record('noOverlap', trigger.getBoundingClientRect().bottom <=
        document.querySelector('#composer-line > .btn').getBoundingClientRect().top + 1);
      set('A long line '.repeat(16));record('wrapped', !trigger.hidden);
      state.open.chat.kind='secret';composerMode();
      record('secret', trigger.hidden && !window.tgAIWriter.options().length);
      state.open.chat.kind='group';
      const original = {text:'😀Hola😀',formats:[[1,5,'italic','']],custom:[[5,6,'123','😀']],
        files:[{key:'photo.png',name:'photo.png',size:3}],photo_quality:'hd',reply:23};
      restoreComposer(field, original);
      state.reply = {id:23,sender:'Ada',text:'Question'};
      composeAI();
      await press('Proofread');
      record('rich', calls.at(-1));
      finish(); await tick();
      record('preview', field.value === original.text && calls.every(c => c.method !== 'draft'));
      await press('Apply');
      record('applied', draftContents(7,field.value));
      record('reply', state.reply.text);
      sendOptions();await press('Writing tones');await press('Short');  // Choosing a tone now previews it directly.
      record('tone', calls.at(-1).params.tone);
      finish();await tick();
      state.formats[7]=[];
      await press('Apply');
      record('staleFormat', state.formats[7].length === 0);
      for (const reason of ['account','thread','dismiss']) {
        composeAI(); await press('Add emojis');
        if (reason === 'account') {state.accountRevision++;state.account='b';}
        if (reason === 'thread') state.open.thread={root:42};
        if (reason === 'dismiss') sheet('Replacement', []);
        finish(); await tick();
        record(reason, !sheetButton('Apply'));
        closeSheet(true);state.account='a';state.open.thread=null;
      }
      record('writes', calls.filter(c => c.method === 'draft').length);
      record('noSend', calls.every(c => !c.method.startsWith('send')));
      return Object.fromEntries(events);
    });
    assert.deepEqual(errors,[]);
    for (const key of ['three','four','wrapped','noOverlap','secret','preview','staleFormat',
                       'account','thread','dismiss','noSend']) assert.equal(result[key],true,key);
    assert.deepEqual(result.rich,{method:'ai_write',params:{account:'a',text:'😀Hola😀',tone:'',prompt:'',
      proofread:true,emojify:false,language:'',formats:[[1,5,'italic','']],custom:[[5,6,'123','😀']]}});
    assert.deepEqual(result.applied,{text:'😀Hi😀!',formats:[[1,3,'bold','']],custom:[[3,4,'9223372036854775806','😀']],
      files:['photo.png'],photo_quality:'hd',reply:23});
    assert.equal(result.reply,'Question'); assert.equal(result.tone,'default:brief'); assert.equal(result.writes,1);
    const editor = await page.evaluate(async () => {
      const field = document.getElementById('field');
      const calls = [], observed = {};
      const tick = () => new Promise(resolve => setTimeout(resolve, 0));
      const get = selector => document.querySelector('.ai-writer ' + selector);
      const click = async control => { control.click(); await tick(); };
      const press = async text => click([...document.querySelectorAll('.ai-writer button')].find(
        node => node.textContent.endsWith(text) || node.getAttribute('aria-label') === text));
      const change = async (control, value) => {
        control.value = value;
        control.dispatchEvent(new Event(control.matches('textarea') ? 'input' : 'change'));
        await tick();
      };
      const toggle = () => get('[role=switch]');
      const invoke = async () => { window.tgAIWriter.options()[0][1](); await tick(); };
      const writes = () => calls.filter(c => c.method === 'ai_write');
      const sends = () => calls.filter(c => c.method.startsWith('send'));
      const styleWrites = () => calls.filter(c => c.params?.action === 'set_chat_style');
      const tones = ['Formal','Short','Tribal','Corp','Biblical','Viking','Zen','My style'].map((title,i) =>
        ({title,key:i===7?'id:8123':'default:server-'+i,creator:i===7,saved:true}));
      let preference = {enabled:false}, fail = false, defer = false, release;
      const answer = {text:'😀Hi😀!',formats:[[2,4,'bold','']],draft_formats:[[1,3,'bold','']],
        custom:[[3,4,'9223372036854775806','😀']],emojis:[['9223372036854775806','😀']]};
      api = async (method,params) => {
        calls.push({method,params});
        if (method === 'ai_tones') return {tones,title_max:12,prompt_max:120,examples:3};
        if (method === 'sticker_packs') return [];
        if (method === 'sticker_library') return params.section === 'settings' ? {current:'👍'} : {packs:[],count:0};
        if (method === 'sticker_documents') return [{id:'1234567890123456789',emoji:'😀'}];
        if (method === 'ai_tone') {
          if (params.action === 'create' || params.action === 'update') {
            return {tone:{...params.values,key:'id:123',saved:true,creator:true}};
          }
          if (params.action === 'resolve') return {tone:{key:'id:456',title:'Shared',saved:false}};
          if (params.action === 'example') return {before:answer,after:answer};
          if (params.action === 'chat_style' && fail) throw Error('Read failed');
          if (params.action === 'set_chat_style') {
            if (fail) throw Error('Rejected');
            preference = params.values;
          }
          if (params.action === 'applied') {
            if (defer) return new Promise(resolve => {release = () => resolve({ok:true});});
            return {ok:true};
          }
          return preference;
        }
        if (method === 'ai_write') return answer;
      };
      state.open = {peer:7,chat:{kind:'group'},messages:[],thread:{root:42}};
      const original = {text:'😀Hola😀',formats:[[1,5,'italic','']],custom:[[5,6,'123','😀']],
        files:[{key:'photo.png',name:'photo.png',size:3}],photo_quality:'hd',reply:23};
      const plain = {...original,files:[]};
      restoreComposer(field, plain);
      await invoke();
      observed.titles = [...document.querySelectorAll('.ai-writer-tones bdi')].map(e=>e.textContent);
      observed.idle = !writes().length && !styleWrites().length && toggle().disabled;
      await press('Create');
      observed.newStyle = !!get('input[type=text]') && !!get('textarea') && !get('input[type=checkbox]').checked;
      const type = (input, value) => { input.value = value; input.dispatchEvent(new Event('input')); };
      type(get('input[type=text]'),'Crisp');
      type(get('textarea'),'Make it clear.');
      await click(get('input[type=checkbox]'));
      await press('Choose an emoji');
      await click(document.querySelector('.sticker-panel .picker-gear'));
      await click(document.querySelector('.library-back'));
      await click(document.querySelector('.picker-close'));
      observed.emojiCancel = get('input[type=text]')?.value === 'Crisp' &&
        get('textarea')?.value === 'Make it clear.' && !!get('input[type=checkbox]')?.checked;
      if (!observed.emojiCancel) throw new Error('Tone editor lost after visiting sticker settings');
      await press('Choose an emoji');
      await click(document.querySelector('.sticker-cell'));
      await press('Create');
      observed.created = calls.find(c=>c.params?.action==='create')?.params.values;
      await press('Example'); await press('Another example'); await press('Volver');
      await press('Edit tone');
      type(get('input[type=text]'),'Clear');
      await press('Save tone');
      const own = get('.ai-writer-tones button:last-child');
      own.dispatchEvent(new Event('contextmenu',{cancelable:true}));
      await press('Delete tone'); await press('Delete tone');
      await press('Tone link');
      type(get('input'),'https://t.me/addstyle/lucid');
      await press('Open');
      observed.unsaved = toggle().disabled;
      await press('Save tone');
      observed.saved = !toggle().disabled;
      await press('Remove tone');
      observed.library = calls.filter(c=>c.method==='ai_tone').map(c=>c.params.action);
      observed.noGeneration = !writes().length;
      await press('Formal');
      await click(get('input[type=checkbox]'));  // Emojify
      observed.toggleOff = !styleWrites().length;
      await click(toggle());
      observed.formal = preference;
      await press('Translate');
      observed.languages = !!get('option[value=af]') && !get('option[value=de]');
      await change(get('select[aria-label=Translation]'), 'af');
      await change(get('select[aria-label=Style]'), 'id:8123');
      observed.translate = preference;
      observed.translateRequest = writes().at(-1).params;
      closeSheet(true);
      const before = writes().length;
      await invoke();
      observed.restored = toggle().checked && !toggle().disabled && get('select').value === 'af'
        && get('select[aria-label=Style]').value === 'id:8123' && writes().length === before;
      await press('Proofread');
      observed.proofread = preference;
      await press('Style');
      await press('Prompt');
      const fieldPrompt = get('textarea');
      const start = writes().length, changes = styleWrites().length;
      await change(fieldPrompt,'Write this more clearly.');
      observed.noPromptLeak = writes().length === start && styleWrites().length === changes;
      await press('Generate');
      await press('Regenerate');
      observed.prompt = writes().at(-1).params;
      observed.regenerated = writes().length === start + 2 && styleWrites().length === changes;
      await change(get('textarea'), 'Replace');
      observed.invalidated = !get('[aria-label="Send now"]') && field.value === original.text;
      await click(toggle());
      observed.off = !toggle().checked && toggle().disabled && !preference.enabled;
      closeSheet(true);
      preference = {enabled:true,tone:'id:unavailable'};
      await invoke();
      observed.unknown = toggle().checked && !toggle().disabled;
      fail = true;
      const attempts = styleWrites().length;
      await click(toggle());
      observed.failedOnce = toggle().checked && styleWrites().length === attempts+1 && get('[role=status]').textContent==='Rejected';
      fail = false;
      await click(toggle());
      await press('My style');
      await click(toggle());
      observed.beforeSubmit = !sends().length && !calls.some(c=>c.params?.action==='applied');
      defer = true;
      await press('Send now');
      observed.waiting = field.value === original.text && !sends().length;
      state.attachments = original.files;
      release(); await tick();
      observed.stale = field.value === original.text && !sends().length;
      defer = false;
      restoreComposer(field, plain);
      await invoke();
      await press('Generate');
      await press('Apply');
      observed.applied = field.value === answer.text && !sends().length && calls.at(-2).params?.action === 'applied';
      restoreComposer(field, plain); await saveDraft();
      await invoke();
      await press('Generate');
      const plane = get('[aria-label="Send now"]');
      plane.click(); plane.click(); await tick();
      observed.order = calls.slice(-3).map(c => c.params?.action || c.method);
      restoreComposer(field, original); await saveDraft();
      await invoke();
      await press('Generate');
      await press('Send now');
      observed.fileOrder = calls.slice(-3).map(c => c.params?.action || c.method);
      observed.send = sends();
      preference = {enabled:true,language:'de-DE'};
      await invoke();
      observed.remoteExcluded = toggle().checked && !toggle().disabled && !get('option[value="de-DE"]');
      await click(toggle());
      await press('Translate');
      observed.remoteExcluded &&= !get('option[value=de]') && !get('option[value="de-DE"]') && !preference.enabled;
      closeSheet(true);
      for (const scenario of ['disabled', 'unavailable', 'quick']) {
        fail = scenario !== 'disabled';
        restoreComposer(field, plain); await saveDraft();
        const from = calls.length;
        if (scenario === 'quick') {
          composeAI();
          await click([...document.querySelectorAll('#sheet-layer button')].find(el=>el.textContent.endsWith('Proofread')));
        } else {
          await invoke();
          await press('Proofread');
        }
        await press('Apply');
        observed[scenario] = calls.slice(from).map(c=>c.params?.action || c.method);
      }
      return observed;
    });
    assert.deepEqual(errors,[]);
    assert.deepEqual(editor.titles,['Prompt','Create','Formal','Short','Tribal','Corp','Biblical','Viking','Zen','My style']);
    assert.deepEqual(editor.created,{title:'Crisp',prompt:'Make it clear.',emoji_id:'1234567890123456789',display_author:true});
    assert.deepEqual(editor.library,['chat_style','create','example','example','update','delete','resolve','save','remove']);
    for (const key of ['idle','newStyle','unsaved','saved','noGeneration','toggleOff','restored',
                       'noPromptLeak','regenerated','invalidated','languages','remoteExcluded',
                       'off','unknown','failedOnce','beforeSubmit','waiting','stale','applied']) assert.equal(editor[key],true,key);
    assert.deepEqual(editor.formal,{peer:7,enabled:true,tone:'default:server-0',emojify:true,proofread:false,language:''});
    assert.deepEqual(editor.translate,{...editor.formal,tone:'id:8123',language:'af'});
    assert.equal(editor.translateRequest.tone,'id:8123');
    assert.equal(editor.translateRequest.language,'af');
    assert.deepEqual(editor.proofread,{...editor.formal,tone:'',emojify:false,proofread:true});
    assert.equal(editor.prompt.tone,'');
    assert.equal(editor.prompt.prompt,'Write this more clearly.');
    assert.deepEqual(editor.disabled,['ai_tones','chat_style','ai_write','applied','draft']);
    assert.deepEqual(editor.unavailable,editor.disabled);
    assert.deepEqual(editor.quick,['ai_write','applied','draft']);
    assert.deepEqual(editor.order,['applied','draft','send']);
    assert.deepEqual(editor.fileOrder,['ai_write','draft','send_files']);
    assert.equal(editor.send.length,2);
    assert.equal(editor.send[0].params.text,'😀Hi😀!');
    assert.deepEqual(editor.send[1].params,{account:'a',peer:7,thread_root:42,reply_to:23,topic_id:undefined,keys:['photo.png'],
      caption:'😀Hi😀!',spans:[[1,3,'bold','']],custom:[[3,4,'9223372036854775806','😀']],photo_quality:'hd'});
  } finally {await browser.close();}
})().catch(err => {console.error(err);process.exitCode=1;});
"""
