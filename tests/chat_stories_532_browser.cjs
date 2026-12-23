// Synthetic state, delayed media and a delayed account response. Every URL is intercepted.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const photo = {contentType:'image/svg+xml', body:'<svg xmlns="http://www.w3.org/2000/svg" width="60" height="90"><rect width="60" height="90" fill="gold"/></svg>'};
const now = Math.floor(Date.now()/1000);
const story = (id, expires = now + 60) => ({id,kind:'photo',date:now-50,expires,caption:'Test',reactions:[]});
const groups = [
  {peer:1,name:'First',kind:'user',read_max:4,stories:[story(3),story(4),story(5)]},
  {peer:2,name:'Second',kind:'user',read_max:7,stories:[story(7)]},
  {peer:3,name:'Expired',kind:'user',read_max:0,stories:[story(2,now-1)]},
  {peer:4,name:'Hidden',kind:'user',hidden:true,read_max:0,stories:[story(6)]},
];
const chats = Array.from({length:34}, (_,i) => ({id:i+1,name:'Chat '+(i+1),kind:'user',photo:i===0?'576':'0',unread:i===0?8:0,
  unread_mark:i===1,muted:i===1,pinned:i<3,preview:'Preview'}));
const folders = [{id:15,title:'Family',chats:[1,2,3],pins:[1]},{id:18,title:'Other',chats:[2,3]}];

(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME,headless:true});
  try {
    const page = await browser.newPage({viewport:{width:390,height:844},hasTouch:true});
    page.setDefaultTimeout(5000);
    const errors = [], reads = [], opened = [], requests = [];
    let release, releaseOld, mediaReady;
    const pendingPhoto = new Promise(resolve => {mediaReady = resolve;});
    page.on('pageerror', err => errors.push(err.message));
    await page.addInitScript(() => {window.EventSource = class {addEventListener() {} close() {}};});
    await page.route('**/*',async route => {
      const url = new URL(route.request().url()), name = url.pathname;
      if (url.hostname !== 'test.invalid') return route.abort();
      if (name.startsWith('/api/')) {
        const method = name.slice(5), args = route.request().postDataJSON();
        let result = null;
        if (method === 'state') result = {stage:'ready',account:'qa',language:'en',connection:'online',accounts:[],
          settings:{font_size:15,reduce_animations:true,advanced_features:{stories:true}},
          appearance:{presentation:{telegram_blur:true,top_gradient:true,pinned_background:true}}};
        if (method === 'chats') result = chats;
        if (method === 'app_visible') result = {locked:false};
        if (method === 'strings') result = {};
        if (method === 'folders') result = folders;
        if (method === 'stories') {
          requests.push(args.account);
          if (args.account === 'old') await new Promise(resolve => { releaseOld = resolve; });
          result = args.account === 'new' ? [] : groups;
        }
        if (method === 'story_read') {reads.push(args); result = true;}
        if (method === 'open' || method === 'read') opened.push(args);
        return route.fulfill({json:{ok:true,result}});
      }
      if (name === '/story') {
        assert.equal(url.searchParams.get('id'),'5');
        await new Promise(resolve => {release = resolve; mediaReady();});
        return route.fulfill(photo);
      }
      if (name === '/avatar') return route.fulfill({...photo,body:photo.body.replace('gold','black')});
      return route.fulfill({path:path.join(web,name==='/'?'index.html':name)}).catch(()=>route.fulfill({status:404}));
    });
    await page.goto('http://test.invalid/?platform=iOS&t=fixture');
    const rings = page.locator('#chatlist .story-avatar'), stack = page.locator('#chat-list-title .story-stack');
    await rings.first().waitFor();
    assert.equal(await rings.count(),2);
    assert.equal(await page.locator('#chatlist .story-avatar.unread').count(),1);
    const checkPhoto = async owner => {
      const loaded = owner.locator('.avatar.photo').first();
      await loaded.waitFor();
      assert.equal(await loaded.evaluate(el => getComputedStyle(el).backgroundImage), 'none');
    };
    await checkPhoto(rings.first());
    assert.match(await rings.last().locator('.avatar').evaluate(el=>getComputedStyle(el).backgroundImage), /linear-gradient/);
    assert.equal(await stack.count(),0);
    await page.locator('#tabs .tab').nth(1).click();
    assert.equal(await page.locator('#chatlist .row').count(),3);
    await page.locator('#tabs .tab').first().click();
    assert.equal(await page.locator('#chatlist .row').count(),34);
    assert.deepEqual(await page.locator('#tabs .folder-unread').allTextContents(),['2','1']);
    assert.equal(await page.locator('#tabs .folder-unread.muted').count(),1);
    await page.evaluate(() => {
      state.appearance.presentation.header_stories = true;
      state.chats[0].unread = 0;
      tgPresentation.apply();
      for (let i=0;i<40;i++) drawChatList();
    });
    await stack.waitFor();
    await checkPhoto(stack);
    assert.deepEqual(await page.locator('#tabs .folder-unread').allTextContents(),['1','1']);
    assert.equal(await page.locator('#tabs .folder-unread.muted').count(),2);
    await page.evaluate(() => {
      const list = document.querySelector('.chat-list-scroll');
      for (const [type,y] of [['touchstart',30],['touchmove',95]]) {
        const point = new Touch({identifier:1,target:list,clientX:80,clientY:y});
        list.dispatchEvent(new TouchEvent(type,{touches:[point],bubbles:true}));
      }
    });
    await page.locator('.chat-story-strip.expanded').waitFor();
    assert.equal(await page.locator('.chat-story-item').count(),2);
    await checkPhoto(page.locator('.chat-story-item').first());
    assert.deepEqual(requests,['qa']);
    assert.deepEqual(reads,[]); assert.equal(release,undefined);
    await page.locator('.chat-story-item').first().press('Escape');
    assert.equal(await stack.getAttribute('aria-expanded'),'false');
    await stack.click();
    assert.equal(await stack.getAttribute('aria-expanded'),'true');
    await page.evaluate(() => {
      const strip = document.getElementById('chat-story-strip');
      strip.parentElement.scrollTop = strip.offsetHeight + 10;
    });
    await page.waitForFunction(() => document.getElementById('chat-story-strip').offsetHeight === 0);
    assert.equal(await page.locator('.chat-list-scroll').evaluate(el => el.scrollTop),10);
    await rings.first().click();
    await page.waitForSelector('.story-viewer[open] .story-stage img');
    assert.deepEqual(reads,[]);
    await pendingPhoto;
    await page.evaluate(() => {Object.defineProperty(document,'hidden',{value:true, configurable:true});});
    release();
    await page.waitForFunction(() => document.querySelector('.story-stage img')?.naturalWidth > 0);
    assert.deepEqual(reads,[]);
    await page.evaluate(() => {delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));});
    await page.waitForFunction(() => !document.querySelector('#chatlist .story-avatar.unread'));
    assert.equal(reads.length,1); assert.equal(reads[0].peer,1); assert.equal(reads[0].id,5);
    assert.deepEqual(opened,[]);
    // Profile and chat are different destinations. Neither route is allowed
    // to act on a different account after the viewer has been presented.
    await page.evaluate(() => {
      window.routes = []; window.originalOpen = [openChat,openProfile];
      openChat = id => routes.push(['chat',id]);
      openProfile = peer => routes.push(['profile',peer.id]);
    });
    const author = page.locator('.story-viewer[open] button.story-author');
    await checkPhoto(author);
    await author.locator('.name').click();
    assert.deepEqual(await page.evaluate(() => routes),[['chat',1]]);
    await page.evaluate(groups => {
      state.appearance.presentation.story_open_profile = true;
      storyViewer(groups,0,2);
    }, groups);
    await author.locator('.avatar').click();
    assert.deepEqual(await page.evaluate(() => routes),[['chat',1],['profile',1]]);
    await page.evaluate(groups => {
      storyViewer(groups,0,2);
      ++state.accountRevision;
      document.querySelector('.story-viewer[open] .story-author').click();
      document.querySelector('.story-viewer[open]').close();
      --state.accountRevision;
      [openChat,openProfile] = originalOpen;
    }, groups);
    assert.deepEqual(await page.evaluate(() => routes),[['chat',1],['profile',1]]);
    await page.evaluate(() => {document.querySelector('.chat-list-scroll').scrollTop=110;});
    await page.waitForFunction(() => {
      const list = document.querySelector('#chatlist');
      return list.pinFraction === 1 && getComputedStyle(list.previousElementSibling).opacity === '1' &&
        Math.abs(parseFloat(getComputedStyle(list.previousElementSibling).top)-document.querySelector('#tabs').offsetHeight)<1;
    });
    await page.evaluate(() => {
      state.folders = []; drawFolderTabs(); drawChatList();
    });
    await page.waitForFunction(() => getComputedStyle(document.querySelector('.chat-list-edge')).top === '0px');
    await page.evaluate(() => {
      document.querySelector('.chat-list-scroll').scrollTop = 500;
      state.settings.advanced_features.stories = false; drawChatList();
    });
    await page.waitForFunction(() => document.querySelector('#chatlist').pinFraction === 0);
    assert.equal(await rings.count(),0); assert.equal(await stack.count(),0);
    const stale = page.waitForRequest(req => req.url().endsWith('/api/stories') && req.postDataJSON().account === 'old');
    await page.evaluate(() => {
      state.settings.advanced_features.stories = true;
      state.account = 'old'; state.accountRevision++; drawChatList();
    });
    await stale;
    const fresh = page.waitForResponse(res => res.url().endsWith('/api/stories') && res.request().postDataJSON().account === 'new');
    await page.evaluate(() => {state.account = 'new';state.accountRevision++;drawChatList();});
    await fresh;
    assert.equal(typeof releaseOld,'function');
    const old = page.waitForResponse(response => response.url().endsWith('/api/stories') && response.request().postDataJSON().account === 'old');
    releaseOld(); await old;
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => {drawChatList();resolve();})));
    assert.equal(await rings.count(),0); assert.equal(await stack.count(),0);
    assert.deepEqual(requests,['qa','old','new']);
    assert.equal(reads.length,1); assert.deepEqual(opened,[]); assert.deepEqual(errors,[]);
    console.log('Story rings, pull, visibility, reads, stale accounts, folder counts and pinned fade OK');
  } finally {await browser.close();}
})().catch(err => {console.error(err); process.exitCode = 1;});
