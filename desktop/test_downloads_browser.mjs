import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,extname,sep,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium}=await import(process.env.OFFICE_PLAYWRIGHT_MODULE||'playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const repo='hungle2006/AI-powered-writing-office-for-journalism';
let mode='anonymous';const pages=[];
const catalog={schema:'office.downloads.v2',checked_at:'2026-12-04T03:00:00Z',has_more:false,warnings:[],items:[{id:'release-1',source:'release',name:'installer-123-AI-Writing-Office-Desktop_0.30.1_x64-setup.exe',version:'0.30.1',platform:'windows-x64',commit:'a'.repeat(40),run_id:123,status:'available',download_url:`https://github.com/${repo}/releases/download/fixture/installer-123-AI-Writing-Office-Desktop_0.30.1_x64-setup.exe`,size_bytes:3600000,created_at:'2026-12-04T03:00:00Z',requires_github_login:false,digest:'sha256:'+'b'.repeat(64)}]};
const server=createServer(async(req,res)=>{
 try{if(req.url==='/api/cloud'){
  let body='';for await(const chunk of req)body+=chunk;
  const data=JSON.parse(body);res.setHeader('Content-Type','application/json');
  if(mode==='anonymous'){res.writeHead(401);res.end(JSON.stringify({error:'Cần đăng nhập'}));return}
  if(data.action==='status'){res.end(JSON.stringify({user:{id:'fixture',email:'fixture@example.invalid'}}));return}
  if(data.action==='list'){res.end('{"projects":[]}');return}
  if(mode==='error'){res.writeHead(503);res.end('{"error":"GitHub tạm thời chưa sẵn sàng"}');return}
  pages.push(data.page);res.end(JSON.stringify(catalog));return;
 }
 const path=resolve(root,'.'+new URL(req.url,'http://localhost').pathname);if(!path.startsWith(root+sep))throw Error();
 const bytes=await readFile(path);const types={'.html':'text/html','.mjs':'text/javascript','.css':'text/css','.woff2':'font/woff2'};
 res.writeHead(200,{'Content-Type':types[extname(path)]||'application/octet-stream'});res.end(bytes);
 }catch{res.writeHead(404);res.end()}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;
let browser;try{
 browser=await chromium.launch(process.env.OFFICE_BROWSER_PATH?{executablePath:process.env.OFFICE_BROWSER_PATH,headless:true,args:['--no-sandbox']}:{channel:'msedge',headless:true});
 const page=await browser.newPage({viewport:{width:1366,height:900}});const external=[];
 await page.route('**/*',route=>{if(!route.request().url().startsWith(origin+'/')){external.push(route.request().url());return route.abort()}return route.continue()});
 await page.goto(origin+'/downloads.html');await page.locator('#downloads-auth').waitFor({state:'visible'});assert.equal(await page.locator('#downloads-content').isVisible(),false);
 mode='authenticated';await page.locator('#downloads-refresh').click();await page.locator('#downloads-content').waitFor({state:'visible'});assert.equal(await page.locator('#desktop-download a').textContent(),'Tải Desktop cho Windows ↓');assert.equal(await page.locator('#desktop-download a').count(),1);assert.equal(await page.locator('#download-list,#run-list,#download-filter,#downloads-next').count(),0);assert.equal(await page.locator('#desktop-integrity').count(),1);
 for(const width of [1366,390]){
  await page.setViewportSize({width,height:900});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  const polish=await page.evaluate(()=>{
   const read=el=>{const s=getComputedStyle(el);return {fill:s.backgroundColor,radius:s.borderRadius,left:s.borderLeftWidth,shadow:s.boxShadow}};
   return {kickers:document.querySelectorAll('.page-heading .eyebrow,.desktop-copy .eyebrow,.desktop-requirements .eyebrow').length,
    metadata:[...document.querySelectorAll('#desktop-release-meta > div')].map(read),requirements:read(document.querySelector('.desktop-requirements')),
    integrity:read(document.querySelector('#desktop-integrity'))};
  });
  assert.equal(polish.kickers,0);assert.equal(polish.metadata.length,3);
  assert.ok([...polish.metadata,polish.requirements,polish.integrity].every(v=>v.fill==='rgba(0, 0, 0, 0)'&&v.radius==='0px'&&v.shadow==='none'),'flat installer sections');
  assert.ok(polish.metadata.every(v=>v.left==='0px'));
 }
 assert.equal(await page.locator('#desktop-version').textContent(),'v0.30.1');
 const smoke=page.locator('#desktop-smoke-status');
 assert.match(await smoke.textContent(),/Chưa có kết quả/);
 catalog.items[0].windows_ci_smoke_run_id=49930002391;
 await page.locator('#downloads-refresh').click();await page.locator('#downloads-content').waitFor({state:'visible'});
 assert.match(await smoke.textContent(),/máy Windows CI có WebView2/);
 assert.equal(await smoke.locator('a').getAttribute('href'),`https://github.com/${repo}/actions/runs/49930002391`);
 assert.match(await page.locator('.release-note strong').textContent(),/chưa ký mã/);
 delete catalog.items[0].windows_ci_smoke_run_id;
 await page.locator('#downloads-refresh').click();await page.locator('#downloads-content').waitFor({state:'visible'});
 assert.match(await smoke.textContent(),/Chưa có kết quả/);
 assert.equal(await smoke.locator('a').count(),0);
 await page.locator('#desktop-integrity > summary').click();
 assert.equal(await page.locator('#desktop-checksum').textContent(),catalog.items[0].digest);
 // Clipboard fixture: only the verified digest is written, never a URL or API key.
 await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{window.digestCopied=text}}}));
 await page.locator('#desktop-copy-checksum').click();
 await page.waitForFunction(()=>document.getElementById('desktop-copy-status').textContent.includes('Đã sao chép'));
 assert.equal(await page.evaluate(()=>window.digestCopied),catalog.items[0].digest);
 await page.evaluate(()=>{
  Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw Error('blocked')}}});
  document.execCommand=()=>false;
 });
 await page.locator('#desktop-copy-checksum').click();
 await page.waitForFunction(()=>document.getElementById('desktop-copy-status').textContent.includes('Ctrl+C'));
 assert.equal(await page.evaluate(()=>window.getSelection().toString()),catalog.items[0].digest);

 await page.locator('#desktop-integrity > summary').click();
 mode='error';await page.locator('#downloads-refresh').click();await page.waitForFunction(()=>document.getElementById('downloads-status').dataset.state==='error');assert.match(await page.locator('#downloads-status').innerText(),/GitHub/);
 mode='anonymous';await page.locator('#downloads-refresh').click();await page.locator('#downloads-auth').waitFor({state:'visible'});assert.equal(await page.locator('#desktop-download a').count(),0);
 mode='authenticated';await page.goto(origin+'/cloud.html');await page.locator('#cloud-downloads').waitFor({state:'visible'});assert.equal(await page.locator('#cloud-downloads a').getAttribute('href'),'./downloads.html');
 await page.goto(origin+'/downloads.html');await page.locator('#downloads-content').waitFor({state:'visible'});await page.screenshot({path:process.env.OFFICE_DOWNLOAD_SCREENSHOT||'downloads-preview.png',fullPage:true});
 assert.deepEqual(external,[]);console.log('Downloads browser fixture PASS: login gate, one approved installer, no build history, mobile, error, revoked session, Cloud shortcut, no external requests');
}finally{await browser?.close();await new Promise(r=>server.close(r))}
