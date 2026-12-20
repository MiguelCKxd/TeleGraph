// Real Web UI with synthetic metadata, isolated from Telegram and personal accounts.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const snapshot = {account:'qa', stage:'ready', language:'en', rtl:false, locked:false, connection:'online',
  accounts:[], appearance:{presentation:{}}, lock:{}, settings:{font_size:12, bubbles:true, reduce_animations:true}};
const calls = [];
const song = {id:'9212334455667788992', peer:20, message:17, title:'Song', performer:'Group', duration:90};
const server = http.createServer(async (req, res) => {
  const route = new URL(req.url, 'http://localhost').pathname;
  if (route === '/events') {res.writeHead(200, {'Content-Type':'text/event-stream'}); res.write(': ready\n\n'); return;}
  if (route.startsWith('/api/')) {
    let body = ''; for await (const chunk of req) body += chunk;
    calls.push([route.slice(5), body ? JSON.parse(body) : {}]);
    const result = route === '/api/state' ? snapshot : route === '/api/strings' ? {} :
      route === '/api/profile_music_search' ? [song] : route === '/api/profile_music_save' ? true : [];
    res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify({ok:true, result})); return;
  }
  fs.readFile(path.join(web, route === '/' ? 'index.html' : route), (error, data) => {
    res.writeHead(error ? 404 : 200, {'Content-Type':route.endsWith('.js') ? 'text/javascript' : route.endsWith('.css') ? 'text/css' : 'text/html'});
    res.end(error ? '' : data);
  });
});
(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await chromium.launch({headless:true, executablePath:process.env.CHROME || undefined});
  const page = await browser.newPage({viewport:{width:360, height:680}});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  try {
    page.setDefaultTimeout(5000);
    await page.goto('http://127.0.0.1:' + server.address().port + '/?t=qa&platform=iOS');
    await page.waitForFunction(() => state.stage === 'ready' && state.started);
    await page.evaluate(() => { state.me = {first:'A',last:'B'}; document.getElementById("app").replaceChildren(myProfileSection()); });
    await page.getByText('Add music', {exact:true}).click();
    const picker = page.locator('.profile-music-picker');
    await picker.getByText('Group – Song').waitFor();
    await page.locator('#sheet-layer input').fill('Song');
    await page.locator('#sheet-layer input').press('Enter');
    await picker.getByText('Add to profile').click();
    await picker.waitFor({state:'detached'});
    assert.deepEqual(calls.filter(([name]) => name === 'profile_music_save').map(([,args]) => args), [
      {account:'qa',peer:20,id:'17',expected:song.id}]);
    assert.deepEqual(calls.filter(([name]) => name === 'profile_music_search').map(([,args]) => args.query), ['', 'Song']);
    await page.evaluate(() => {
      state.open = {peer:20, chat:{kind:'user'}, messages:[]};
      const voice = {id:11,kind:'audio',voice:true,media_unread:true};
      const audio = fileNode(voice);
      document.body.append(audio);
      const player = audio.querySelector('audio');
      player.dispatchEvent(new Event('loadeddata'));
      player.dispatchEvent(new Event('playing'));
      player.dispatchEvent(new Event('playing'));
      if (voice.media_unread) throw Error('Voice not read');
      for (const flags of [{voice:true},{protected:true}]) {
        if (fileNode({kind:'audio', id:9, ...flags}).textContent.includes('Add to profile')) throw Error('Protected action');
      }
      const node = fileNode({kind:'audio', id:12});
      [...node.querySelectorAll('button')].find(b => b.textContent === 'Add to profile').click();
      const clip = {kind:'video', round:true, media_unread:true, visual:true, id:13};
      state.open.messages.push(clip);
      viewer(clip, 20);
      const video = document.querySelector('.media-viewer video');
      video.dispatchEvent(new Event('loadeddata'));
      if (!clip.media_unread) throw Error('Marked before playback');
      video.dispatchEvent(new Event('playing'));
      video.dispatchEvent(new Event('playing'));
      if (clip.media_unread) throw Error('Video not read');
      document.querySelector('.media-viewer').close();
    });
    await page.evaluate(async () => await api('barrier'));
    assert.deepEqual(calls.filter(([name]) => name === 'played').map(([,args]) => args.id).sort(), [11,13]);
    assert.deepEqual(calls.filter(([name]) => name === 'profile_music_save').at(-1)[1], {account:'qa', peer:20, id:'12'});
    assert.deepEqual(errors, []);
    console.log('Music picker, chat saving, protected controls and first audible playback OK');
  } finally { await browser.close(); server.closeAllConnections(); server.close(); }
})().catch(error => { console.error(error); process.exit(1); });
