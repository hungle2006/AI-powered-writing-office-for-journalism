/** Real WebGL smoke in a headless software renderer. No physical-device FPS claim. */
import assert from 'node:assert/strict';
import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {resolve,extname,sep,dirname} from 'node:path';import {fileURLToPath} from 'node:url';
const {chromium}=await import(process.env.OFFICE_PLAYWRIGHT_MODULE||'playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const server=createServer(async(req,res)=>{try{const pathname=new URL(req.url,'http://localhost').pathname;const file=resolve(root,'.'+(pathname==='/'?'/index.html':pathname));if(!file.startsWith(root+sep))throw Error();const data=await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp','.glb':'model/gltf-binary'}[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;let browser;
try{
 const args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'];
 browser=await chromium.launch(process.env.OFFICE_BROWSER_PATH?{executablePath:process.env.OFFICE_BROWSER_PATH,headless:true,args:[...args,'--no-sandbox']}:{channel:'msedge',headless:true,args});
 const page=await browser.newPage({viewport:{width:1024,height:700},deviceScaleFactor:1});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(origin+'/',{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>document.getElementById('viewport').dataset.graphics!==undefined||document.getElementById('status').dataset.state==='error',{},{timeout:90000});
 const graphics=await page.locator('#viewport').getAttribute('data-graphics');
 if(graphics==='unavailable'){
  await page.locator('#writing-tab').click();await page.locator('#writing-panel').waitFor({state:'visible'});assert.deepEqual(errors,[]);console.log('REAL_3D_SMOKE SKIPPED: runner has no WebGL; editor fallback passed');
 }else{
  assert.equal(graphics,'webgl');
  await page.waitForFunction(()=>['ready','error'].includes(document.getElementById('status').dataset.state),{},{timeout:180000});
  assert.equal(await page.locator('#status').getAttribute('data-state'),'ready');
  assert.equal(await page.locator('#viewport').getAttribute('data-agents'),'12');
  await page.waitForFunction(()=>window.officeDiagnostics?.().renderedFrames>0,{},{timeout:30000});
  const background=()=>page.locator('#viewport').evaluate(el=>getComputedStyle(el).backgroundImage);
  const day=await background();assert.match(day,/rgb\(96, 70, 117\)/);assert.match(day,/rgb\(41, 100, 102\)/);
  await page.locator('#light').click();assert.equal(await page.locator('.stage').getAttribute('data-night'),'true');
  const night=await background();assert.match(night,/rgb\(65, 52, 89\)/);assert.notEqual(day,night);
  await page.locator('#light').click();assert.equal(await background(),day);
  console.log('SCENE_BACKGROUND PASS: day and night static CSS palette');
  const before=await page.evaluate(()=>window.officeDiagnostics());const surfaces=await page.evaluate(()=>window.officeSurfaceDiagnostics());
  assert.equal(surfaces.length,12);assert.ok(surfaces.every(s=>s.meshes.length>0&&s.meshes.every(m=>m.finite)));
  await page.locator('#writing-tab').click();await page.locator('#writing-panel').waitFor({state:'visible'});await page.waitForTimeout(500);
  const stopped=await page.evaluate(()=>window.officeDiagnostics().renderedFrames);await page.waitForTimeout(700);assert.equal(await page.evaluate(()=>window.officeDiagnostics().renderedFrames),stopped);
  await page.locator('#office-tab').click();await page.waitForFunction(n=>window.officeDiagnostics().renderedFrames>n,stopped,{timeout:30000});
  assert.deepEqual(errors,[]);console.log('REAL_3D_SMOKE PASS '+JSON.stringify({roomReadyMs:before.roomReadyMs,allAgentsReadyMs:before.allAgentsReadyMs,drawCalls:before.drawCalls,triangles:before.triangles,hiddenRenderedFrames:0,agents:surfaces.length,gpu:'headless software; not physical GPU'}));
 }
}finally{await browser?.close();await new Promise(r=>server.close(r))}
