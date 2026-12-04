import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,extname,sep,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium}=await import(process.env.OFFICE_PLAYWRIGHT_MODULE||'playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const repo='hungle2006/AI-powered-writing-office-for-journalism';
let mode='anonymous';const pages=[];
const catalog={checked_at:'2026-12-04T03:00:00Z',has_more:true,warnings:[],items:[{id:'release-1',source:'release',name:'installer-windows-x64.exe',version:'fixture-build',commit:'a'.repeat(40),status:'available',download_url:`https://github.com/${repo}/releases/download/fixture/installer-windows-x64.exe`,size_bytes:3600000,created_at:'2026-12-04T03:00:00Z',requires_github_login:false,digest:'sha256:'+'b'.repeat(64)},{id:'expired-2',source:'artifact',name:'Expired <img src=x onerror=alert(1)>',status:'expired',download_url:null,requires_github_login:true}],runs:[{name:'Windows Desktop Preview',status:'completed',conclusion:'success',commit:'a'.repeat(40),branch:'fixture',details_url:`https://github.com/${repo}/actions/runs/1`}]};
const server=createServer(async(req,res)=>{
 try{if(req.url==='/api/cloud'){
  let body='';for await(const chunk of req)body+=chunk;
  const data=JSON.parse(body);res.setHeader('Content-Type','application/json');
  if(mode==='anonymous'){res.writeHead(401);res.end(JSON.stringify({error:'Cần đăng nhập'}));return}
  if(data.action==='status'){res.end(JSON.stringify({user:{id:'fixture',email:'fixture@example.invalid'}}));return}
  if(data.action==='list'){res.end('{"projects":[]}');return}
  if(mode==='error'){res.writeHead(503);res.end('{"error":"GitHub tạm thời chưa sẵn sàng"}');return}
  pages.push(data.page);res.end(JSON.stringify({...catalog,has_more:data.page===1}));return;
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
 mode='authenticated';await page.locator('#downloads-refresh').click();await page.locator('#downloads-content').waitFor({state:'visible'});assert.equal(await page.locator('#desktop-download a').textContent(),'Tải Desktop cho Windows ↓');assert.equal(await page.locator('#download-list img').count(),0);assert.equal(await page.locator('.download-row').nth(1).locator('a').count(),0);
 await page.locator('#download-filter').selectOption('release');assert.equal(await page.locator('.download-row').count(),1);
 await page.locator('#downloads-next').click();await page.waitForFunction(()=>document.getElementById('downloads-page').textContent==='Trang 2');assert.ok(pages.includes(2));
 await page.setViewportSize({width:390,height:844});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 mode='error';await page.locator('#downloads-refresh').click();await page.waitForFunction(()=>document.getElementById('downloads-status').dataset.state==='error');assert.match(await page.locator('#downloads-status').innerText(),/GitHub/);
 mode='anonymous';await page.locator('#downloads-refresh').click();await page.locator('#downloads-auth').waitFor({state:'visible'});assert.equal(await page.locator('#download-list a').count(),0);assert.equal(await page.locator('#desktop-download a').count(),0);
 mode='authenticated';await page.goto(origin+'/cloud.html');await page.locator('#cloud-downloads').waitFor({state:'visible'});assert.equal(await page.locator('#cloud-downloads a').getAttribute('href'),'./downloads.html');
 await page.goto(origin+'/downloads.html');await page.locator('#downloads-content').waitFor({state:'visible'});await page.screenshot({path:process.env.OFFICE_DOWNLOAD_SCREENSHOT||'downloads-preview.png',fullPage:true});
 assert.deepEqual(external,[]);console.log('Downloads browser fixture PASS: login gate, direct installer, expiry, safe text, filter, pagination, mobile, error, revoked session, Cloud shortcut, no external requests');
}finally{await browser?.close();await new Promise(r=>server.close(r))}
