import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,extname,sep,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {webkit,devices} from 'playwright-core';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const mime={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp','.json':'application/json'};
const server=createServer(async(req,res)=>{try{const path=new URL(req.url,'http://localhost').pathname;if(path.startsWith('/api/')){res.writeHead(401,{'Content-Type':'application/json'});res.end('{"error":"fixture"}');return}const file=resolve(root,'.'+(path==='/'?'/index.html':path));if(!file.startsWith(root+sep))throw Error('invalid path');const data=await readFile(file);res.writeHead(200,{'Content-Type':mime[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const origin='http://127.0.0.1:'+server.address().port;
let browser;
try{
 browser=await webkit.launch({headless:true});
 const {defaultBrowserType,...device}=devices['iPhone 13'];
 for(const viewport of [{width:320,height:568},{width:390,height:844},{width:844,height:390}]){
  const context=await browser.newContext({...device,viewport,screen:viewport});
  try{
   const page=await context.newPage(),errors=[];let heavy=0,imports=0;
   page.on('pageerror',e=>errors.push(e.message));
   page.on('request',r=>{if(/\/(?:characters|textures|room|details)\//.test(new URL(r.url()).pathname))heavy++});
   await page.route('**/app.mjs?*',async route=>{imports++;await route.fulfill({contentType:'text/javascript',body:'window.fixtureOfficeLoaded=true;'})});
   await page.goto(origin+'/',{waitUntil:'load'});
   await page.locator('#dashboard-tab[aria-pressed=true]').waitFor();
   await page.locator('#office-global-nav.liquid-ready').waitFor();
   await page.waitForTimeout(500);
   assert.equal(imports,0);assert.equal(heavy,0);assert.equal(await page.locator('.stage').isVisible(),false);
   const layout=await page.evaluate(()=>{const nav=[...document.querySelectorAll('#office-global-nav > :is(a,button)')];const cards=[...document.querySelectorAll('.dashboard-stats article')];const center=r=>r.left+r.width/2;return {width:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth+2,panel:getComputedStyle(document.getElementById('office-panel')).overflowY,overview:getComputedStyle(document.querySelector('.dashboard-overview')).overflowY,blur:cards.map(c=>getComputedStyle(c).backdropFilter||getComputedStyle(c).webkitBackdropFilter),nav:nav.map(el=>({height:el.getBoundingClientRect().height,dotError:Math.abs(center(el.getBoundingClientRect())-center(el.querySelector('.liquid-nav-dot').getBoundingClientRect()))}))}});
   assert.equal(layout.width,viewport.width);assert.equal(layout.overflow,false);assert.equal(layout.panel,'visible');assert.equal(layout.overview,'visible');
   assert.equal(layout.nav.length,8);assert.ok(layout.nav.every(x=>x.height>=44&&x.dotError<=1.5));assert.ok(layout.blur.every(x=>x==='none'));
   await page.locator('.dashboard-stats article').last().scrollIntoViewIfNeeded();const last=await page.locator('.dashboard-stats article').last().boundingBox();assert.ok(last&&last.y>=-2&&last.y+last.height<=viewport.height+2,'last card unreachable');
   await page.locator('#dashboard-write').click();await page.locator('#writing-panel').waitFor({state:'visible'});
   assert.equal(imports,0);assert.equal(heavy,0);
   await page.locator('#topic').fill('WebKit fixture');
   const font=await page.locator('#topic').evaluate(el=>parseFloat(getComputedStyle(el).fontSize));assert.ok(font>=16,'input font risks iOS auto-zoom');
   await page.locator('#dashboard-tab').click();await page.locator('#dashboard-tab[aria-pressed=true]').waitFor();
   await page.locator('#office-tab').click();await page.waitForFunction(()=>window.fixtureOfficeLoaded===true);
   assert.equal(imports,1);assert.deepEqual(errors,[]);
   console.log('MOBILE_WEBKIT PASS '+JSON.stringify({viewport,layout,inputFont:font,imports,heavy}));
  }finally{await context.close()}
 }
}finally{await browser?.close();await new Promise(r=>server.close(r))}
