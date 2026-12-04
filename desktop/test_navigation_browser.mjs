import assert from 'node:assert/strict';
import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {resolve,extname,sep,dirname} from 'node:path';import {fileURLToPath} from 'node:url';
const {chromium}=await import('playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const server=createServer(async(req,res)=>{try{const pathname=new URL(req.url,'http://localhost').pathname;if(pathname.startsWith('/api/')){res.writeHead(401,{'Content-Type':'application/json'});res.end('{"error":"fixture"}');return}const file=resolve(root,'.'+(pathname==='/'?'/index.html':pathname));if(!file.startsWith(root+sep))throw Error();const data=await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp'}[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;let browser;
const routes=[['/index.html#dashboard','Tổng quan'],['/index.html#writing','Bàn biên tập'],['/agent.html','Agent'],['/ai-settings.html','Cấu hình AI'],['/cloud.html','Cloud'],['/hybrid.html','Không gian tệp'],['/downloads.html','Download'],['/devices.html','Không gian tệp'],['/evidence-review.html','Không gian tệp']];
const expected=['Tổng quan','Văn phòng 3D','Bàn biên tập','Cấu hình AI','Agent','Không gian tệp','Cloud','Download'];
try{
 browser=await chromium.launch({channel:'msedge',headless:true});
 for(const viewport of [{width:1530,height:864},{width:1366,height:900},{width:1024,height:768},{width:390,height:844}]){
  const page=await browser.newPage({viewport});
  await page.route('**/app.mjs?*',r=>r.fulfill({contentType:'text/javascript',body:'// no WebGL required for nav QA'}));
  for(const [path,active] of routes){
   await page.goto(origin+path,{waitUntil:'load'});await page.waitForFunction(()=>document.querySelectorAll('#office-global-nav > :is(a,button) .liquid-nav-icon svg').length===8);
   const actual=await page.evaluate(()=>{const nav=document.getElementById('office-global-nav'),header=nav.parentElement;const items=[...nav.children];const rects=items.map(x=>x.getBoundingClientRect());const bounds=nav.getBoundingClientRect(),head=header.getBoundingClientRect();return {labels:items.map(x=>x.textContent.trim()),active:items.filter(x=>x.getAttribute('aria-pressed')==='true'||['page','location'].includes(x.getAttribute('aria-current'))).map(x=>x.textContent.trim()),rows:new Set(rects.map(r=>Math.round(r.top))).size,allInside:rects.every(r=>r.width>0&&r.height>0&&r.left>=bounds.left-1&&r.right<=bounds.right+1&&r.top>=bounds.top-1&&r.bottom<=bounds.bottom+1),headerHeight:head.height,overflow:document.documentElement.scrollWidth>innerWidth+2}});
   assert.deepEqual(actual.labels,expected,path);assert.deepEqual(actual.active,[active],path);
   assert.equal(actual.rows,viewport.width<=800?2:1,path+' nav row count');assert.equal(actual.allInside,true,path+' clipped nav');assert.equal(actual.overflow,false,path+' page overflow');
   if(viewport.width>=1200)assert.ok(actual.headerHeight<=85,path+' desktop header too tall: '+actual.headerHeight);
   console.log('NAV PASS '+JSON.stringify({path,viewport:viewport.width,rows:actual.rows,height:actual.headerHeight,active}));
  }
  if(viewport.width===1366){
   await page.goto(origin+'/index.html#dashboard');
   await page.locator('#office-global-nav .liquid-nav-icon').last().waitFor();
   await page.locator('#writing-tab').click();
   await page.locator('#writing-tab.liquid-nav-pop').waitFor();
   assert.equal(await page.locator('#writing-tab').getAttribute('aria-pressed'),'true');
   assert.match(await page.locator('#writing-tab .liquid-nav-icon').evaluate(el=>getComputedStyle(el).animationName),/office-liquid-lift/);
   await page.locator('#writing-tab.liquid-nav-pop').waitFor({state:'detached'});
   await page.locator('#agent-tab').click();
   await page.waitForURL('**/agent.html');
   await page.locator('#office-global-nav a[aria-current=page].liquid-nav-pop').waitFor();
   await page.locator('#office-global-nav .liquid-nav-pop').waitFor({state:'detached'});
   await page.emulateMedia({reducedMotion:'reduce'});
   await page.goto(origin+'/index.html#dashboard');await page.locator('#writing-tab .liquid-nav-icon').waitFor();
   await page.locator('#writing-tab').click();
   assert.equal(await page.locator('#office-global-nav .liquid-nav-pop').count(),0);
   assert.equal(await page.locator('#writing-tab .liquid-nav-icon').evaluate(el=>getComputedStyle(el).animationName),'none');
   console.log('LIQUID_NAV PASS local motion, native cross-page replay, reduced motion');
  }
  await page.close();
 }
}finally{await browser?.close();await new Promise(r=>server.close(r))}
