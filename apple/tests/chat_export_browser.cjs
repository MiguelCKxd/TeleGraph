// Exercise the real menus, form, account guards and event stream with a synthetic HTTP transport.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const http = require('node:http');
const path = require('node:path');
const {chromium} = require('playwright');
const web = path.resolve(__dirname, '../src/tg_ascii_mobile/web');
const requests = [];
const chat = {id: 42, name: 'Chat QA', kind:'user', unread:0};
const snapshot = {account:'qa',stage:'ready',locked:false,language:'es',settings:{},
  accounts:[],appearance:{},connection:'online', lock:{}};
let job, links = new Set();
const server = http.createServer(async (req,res) => {
  const name = new URL(req.url,'http://localhost').pathname;
  if (name === '/events') {
    res.writeHead(200, {'Content-Type':'text/event-stream'});res.write(': ok\n\n');
    links.add(res);req.on('close', () => links.delete(res));return;
  }
  if (!name.startsWith('/api/')) {
    try {const file = await fs.readFile(path.join(web,name === '/' ? 'index.html' : name));
      res.writeHead(200, {'Content-Type':name.endsWith('.js') ? 'text/javascript' : name.endsWith('.css') ? 'text/css' : 'text/html'});res.end(file);}
    catch {res.writeHead(404);res.end();}
    return;
  }
  let raw='';for await (const part of req) raw+=part;
  const args=JSON.parse(raw || '{}'), route=name.slice(5);
  requests.push({route,args});
  let result={};
  if(route==='state')result=snapshot;
  if(route==='chats')result=[chat];
  if(route==='export_info')result={name:chat.name,peer:chat.id,account:'qa',job};
  if(route==='export_start')job=result={id:'synthetic',account:'qa',peer:42,revision:0,state:'working',messages:0,files:0,bytes:0,skipped:0};
  if(route==='export_status')result=job;
  if(route==='export_open')result={opened:true};
  if(route==='export_cancel')result=job={...job,state:'cancelled',revision:job.revision+1};
  if(route==='export_discard') {job=null; result=true;}
  res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify({ok:true,result}));
});
(async () => {
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const browser=await chromium.launch({executablePath:process.env.CHROME || undefined,headless:true});
  try {
    for(const platform of ['Android','iOS']) {
      const page=await browser.newPage();job=null;
      const errors=[];page.on('pageerror',err=>errors.push(String(err)));
      await page.goto('http://127.0.0.1:'+server.address().port+'/?platform='+platform);
      await page.locator('#chatlist > :first-child').first().waitFor();
      await page.locator('#chatlist > :first-child').first().click({button:'right'});
      await page.getByText('Exportar chat',{exact:true}).click();
      await page.getByLabel('Formato').selectOption('json');
      await page.getByLabel('Incluir archivos multimedia').check();
      await page.getByLabel('Tamaño máximo por archivo (MiB)').fill('3');
      await page.getByRole('button',{name:'Exportar chat',exact:true}).click();
      await page.waitForFunction(()=>document.querySelector('[role=status]')?.textContent.includes('Mensajes'));
      assert.deepEqual(requests.filter(x=>x.route==='export_start').at(-1).args,
        {peer:42,account:'qa',format:'json',include_media:true,max_file_bytes:3*1048576});
      await page.getByRole('button',{name:'Cancelar',exact:true}).click();
      await page.getByText('Cancelado',{exact:true}).waitFor();
      await page.getByRole('button',{name:'Descartar',exact:true}).click();
      const before=requests.filter(r=>r.route==='export_start').length;
      await page.evaluate(()=>EVENTS.companion_export_request({source:'apple_tv',request_id:'x',account:'wrong',peer:42}));
      await page.evaluate(()=>EVENTS.companion_export_request({source:'apple_watch',request_id:'x',account:'qa',peer:42}));
      await page.getByText('Apple Watch · Chat QA').waitFor();
      assert.equal(requests.filter(r=>r.route==='export_start').length,before);
      await page.getByRole('button',{name:'Exportar chat',exact:true}).click();
      await page.getByRole('status').filter({hasText:'Mensajes'}).waitFor();
      assert.equal(job?.state,'working');
      job={...job,revision:3,state:'ready',scope:'own',messages:8};
      await page.evaluate(payload=>EVENTS.chat_export(payload),job);
      await page.getByRole('button',{name:'Compartir',exact:true}).waitFor();
      await page.getByRole('button',{name:platform==='Android'?'Guardar como…':'Compartir',exact:true}).click();
      await page.waitForTimeout(100);
      assert.equal(requests.filter(x=>x.route==='export_open').at(-1).args.action,platform==='Android'?'choose':'share');
      assert.deepEqual(errors,[]);
      await page.close();
    }
    console.log('Android and iOS menu, options, cancellation, companion confirmation, progress and destination verified');
  } finally {await browser.close();for(const link of links)link.end();server.closeAllConnections();server.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
