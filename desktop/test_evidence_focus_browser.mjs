/** Local Chromium regression for focus during a resize/orientation change, not a physical keyboard test. */
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,extname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium}=await import(process.env.OFFICE_PLAYWRIGHT_MODULE||'playwright-core');
const root=process.env.OFFICE_PUBLIC_ROOT||fileURLToPath(new URL('../web/vercel-office/public',import.meta.url));
const mime={'.html':'text/html','.css':'text/css','.mjs':'text/javascript','.woff2':'font/woff2'};
const server=createServer(async(req,res)=>{
 const file=resolve(root,'.'+new URL(req.url,'http://127.0.0.1').pathname);
 if(req.method!=='GET'||!file.startsWith(root.replace(/[/\\]$/,'')+sep))return res.writeHead(404).end();
 try{const bytes=await readFile(file);res.writeHead(200,{'Content-Type':mime[extname(file)]||'application/octet-stream'}).end(bytes);}
 catch{res.writeHead(404).end();}
});
await new Promise(done=>server.listen(0,'127.0.0.1',done));
const origin='http://127.0.0.1:'+server.address().port;
let browser;
try{
 browser=await chromium.launch({headless:true});
 for(const viewport of [{width:390,height:520},{width:844,height:390}]){
  for(const id of ['ev-topic','ev-audit-text','ev-kind']){
   const context=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,reducedMotion:'reduce'});
   try{
    await context.route('**/*',route=>route.request().url().startsWith(origin+'/')?route.continue():route.abort());
    const page=await context.newPage(),errors=[];page.on('pageerror',error=>errors.push(error.message));
    await page.goto(origin+'/evidence-review.html');
    const field=page.locator('#'+id);
    if(id==='ev-kind')await field.focus();else await field.tap();
    assert.equal(await field.evaluate(el=>document.activeElement===el),true);
    await page.setViewportSize(viewport);
    await page.waitForFunction(id=>{
     const field=document.getElementById(id),r=field.getBoundingClientRect(),v=visualViewport;
     const top=Math.max(v.offsetTop,document.querySelector('.office-global-header').getBoundingClientRect().bottom);
     return document.activeElement===field&&r.top>=top-1&&r.bottom<=v.offsetTop+v.height+1;
    },id,{timeout:3000});
    if(id==='ev-topic'){await page.keyboard.type('abc');assert.equal(await field.inputValue(),'abc');}
    await page.keyboard.press('Tab');
    assert.notEqual(await field.evaluate(el=>document.activeElement===el),true);
    assert.deepEqual(errors,[]);
   }finally{await context.close();}
  }
 }
 // A resize alone must not impose scrolling when no editable control is focused.
 const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
 await page.goto(origin+'/evidence-review.html');await page.setViewportSize({width:390,height:520});
 await page.evaluate(()=>new Promise(requestAnimationFrame));
 assert.equal(await page.evaluate(()=>scrollY),0);
 console.log('Evidence focus: 6/6 edited-field viewport cases and untouched page resize PASS');
}finally{await browser?.close();await new Promise(done=>server.close(done));}
