import assert from 'node:assert/strict';
import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {resolve,extname,sep,dirname} from 'node:path';import {fileURLToPath} from 'node:url';
const {chromium}=await import('playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const server=createServer(async(req,res)=>{try{const pathname=new URL(req.url,'http://localhost').pathname;if(pathname.startsWith('/api/')){res.writeHead(401,{'Content-Type':'application/json'});res.end('{"error":"fixture"}');return}const file=resolve(root,'.'+(pathname==='/'?'/index.html':pathname));if(!file.startsWith(root+sep))throw Error();const data=await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp'}[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;let browser;
const routes=[['/index.html#dashboard','.welcome-card'],['/index.html#writing','.prepare-pane'],['/agent.html','.auth-story'],['/ai-settings.html','.settings-people'],['/cloud.html','.sign-in-story'],['/hybrid.html','#desk-files'],['/downloads.html','.auth-card'],['/devices.html','.layout>section'],['/evidence-review.html','.layout>section']];
try{
 browser=await chromium.launch({channel:'msedge',headless:true});
 for(const viewport of [{width:1366,height:900},{width:390,height:844}]){
  const page=await browser.newPage({viewport});
  await page.route('**/app.mjs?*',r=>r.fulfill({contentType:'text/javascript',body:'// no WebGL needed for palette QA'}));
  for(const [path,selector] of routes){
   await page.goto(origin+path,{waitUntil:'load'});
   await page.waitForFunction(()=>[...document.styleSheets].some(s=>s.href?.includes('editorial-palette.css')));
   const actual=await page.evaluate(selector=>{const el=document.querySelector(selector),body=getComputedStyle(document.body),style=getComputedStyle(el);return {palette:document.body.dataset.officePalette,body:body.backgroundImage,background:style.backgroundImage,position:style.position,overflow:document.documentElement.scrollWidth>innerWidth+2,animation:getComputedStyle(document.body,'::after').animationName,visible:el.getClientRects().length>0}},selector);
   assert.ok(actual.palette,path);assert.match(actual.body,/gradient/,path);assert.match(actual.background,/gradient/,path+' '+selector);
   assert.equal(actual.animation,'none',path+' background animation');assert.equal(actual.overflow,false,path+' horizontal overflow');
   console.log('PALETTE PASS '+JSON.stringify({path,viewport:viewport.width,...actual}));
  }await page.close();
 }
}finally{await browser?.close();await new Promise(r=>server.close(r))}
