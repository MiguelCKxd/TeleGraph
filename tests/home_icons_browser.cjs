// Synthetic images only. The test server is isolated from Telegram.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const web = path.join(__dirname, '../src/tg_ascii_mobile/web');
const initial = {account:'a', stage:'ready', language:'en', locked:false, connection:'online',
  accounts:[{key:'a',label:'Example'}], chats:[], appearance:{}, lock:{}, settings:{font_size:12}};
let staged;
const server = http.createServer((req,res) => {
  const route = new URL(req.url,'http://localhost').pathname;
  const send = result => {res.writeHead(200,{'Content-Type':'application/json'}); res.end(JSON.stringify({ok:true,result}));};
  if (route === '/events') {res.writeHead(200,{'Content-Type':'text/event-stream'});res.write(': ready\n\n');return;}
  if (route === '/upload') {
    const data=[];req.on('data',d => data.push(d));req.on('end',() => {staged = Buffer.concat(data);send({key:'png'});});return;
  }
  if (route.startsWith('/api/')) return send(({'/api/state':initial,'/api/strings':{},'/api/open_home_icons':false,
    '/api/qr_export':{opened:true}, '/api/logo_catalogue':{variants:[],colors:[]}})[route] ?? []);
  const file = path.join(web,route === '/' ? 'index.html' : route);
  if (!file.startsWith(web + path.sep)) return res.end();
  fs.readFile(file,(error,data) => {
    res.writeHead(error?404:200,{'Content-Type':route.endsWith('.js')?'text/javascript':route.endsWith('.css')?'text/css':'text/html'});
    res.end(error?'':data);
  });
});
(async () => {
  await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
  let browser;
  try {
    browser = await chromium.launch({headless:true,executablePath:process.env.CHROME || undefined});
    for (const platform of ['Web','iOS']) {
      const page = await browser.newPage({viewport:{width:320,height:640}});
      const errors = [];
      page.on('pageerror',e => errors.push(e.message));
      await page.goto('http://127.0.0.1:'+server.address().port+'/?t=test&platform='+platform);
      await page.waitForFunction(() => state.started);
      await page.evaluate(() => {
        source.close();
        const controls = logoSettings();
        controls[1].querySelector('button').click();
      });
      const ui = page.locator('.icon-studio');
      await ui.waitFor({timeout:3000});
      const canvas = ui.locator('canvas');
      const pixel = (x,y) => canvas.evaluate((el,[i,j]) => Array.from(el.getContext('2d').getImageData(i,j,1,1).data),[x,y]);
      const load = await page.evaluate(() => {
        const c = document.createElement('canvas');c.width=128;c.height=128;
        const g=c.getContext('2d'); g.fillStyle='red';g.fillRect(0,0,64,128);g.fillStyle='blue';g.fillRect(64,0,64,128);
        return c.toDataURL().split(',')[1];
      });
      const choose = page.waitForEvent('filechooser');
      await ui.getByText('Files',{exact:true}).click();
      await (await choose).setFiles({name:'sample.png',mimeType:'image/png',buffer:Buffer.from(load,'base64')});
      const wait = () => page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      await page.waitForFunction(() => !document.querySelector('.icon-studio .actions button:last-child').disabled);
      await wait();
      assert.deepEqual(await pixel(300,600),[255,0,0,255]);
      await ui.getByText('Rotate',{exact:true}).click();await wait();
      assert.deepEqual(await pixel(300,600),[0,0,255,255]);
      await ui.locator('select').first().selectOption('circle');await wait();
      assert.equal((await pixel(0,0))[3],0);
      await ui.locator('input[type=range]').first().fill('45');
      await ui.locator('select').last().selectOption('gradient');await wait();
      assert.notDeepEqual(await pixel(110,510),await pixel(914,510));
      const size = await ui.evaluate(el => [el.clientWidth,el.scrollWidth]);
      assert.ok(size[1] <= size[0]+1, String(size));
      if (platform === 'Web') {
        const saved = page.waitForEvent('download');
        await ui.getByText('Export icon',{exact:true}).click();
        const png = fs.readFileSync(await (await saved).path());
        assert.equal(png.readUInt32BE(16),1024);assert.equal(png.readUInt32BE(20),1024);
        assert.equal(png.includes(Buffer.from('eXIf')),false);
      } else {
        assert.match(await ui.innerText(),/Shortcuts/);
        await ui.getByText('Export icon',{exact:true}).click();
        await ui.getByText('Image exported.',{exact:true}).waitFor({timeout:3000});
        assert.equal(staged.readUInt32BE(16),1024);
      }
      await ui.getByText('Reset',{exact:true}).click();await wait();
      assert.deepEqual(await pixel(10,10),[255,0,0,255]);
      await page.evaluate(() => {window.released = document.querySelector('.icon-studio canvas'); closeSheet(true);});
      assert.equal(await page.evaluate(() => released.width),0);
      assert.deepEqual(errors,[]);
      console.log(platform,'OK');
      await page.close();
    }
  } finally { if (browser) await browser.close(); server.close(); }
})().catch(err => {console.error(err); process.exitCode = 1;});
