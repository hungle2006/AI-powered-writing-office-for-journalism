import assert from 'node:assert/strict';
import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {resolve,extname,sep,dirname} from 'node:path';import {fileURLToPath} from 'node:url';
const {chromium}=await import(process.env.OFFICE_PLAYWRIGHT_MODULE||'playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const server=createServer(async(req,res)=>{try{const pathname=new URL(req.url,'http://localhost').pathname;const file=resolve(root,'.'+(pathname==='/'?'/index.html':pathname));if(!file.startsWith(root+sep))throw Error();const data=await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp'}[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;let browser;
try{
 browser=await chromium.launch(process.env.OFFICE_BROWSER_PATH?{executablePath:process.env.OFFICE_BROWSER_PATH,headless:true,args:['--no-sandbox']}:{channel:'msedge',headless:true});
 const page=await browser.newPage({viewport:{width:1366,height:900}});const errors=[];page.on('pageerror',e=>errors.push(e.message));let requests=0;
 // Fixture proves lazy loading and UI isolation; it is not a real GPU benchmark.
 await page.route('**/app.mjs?*',async route=>{requests++;await route.fulfill({contentType:'text/javascript',body:'window.fixtureOfficeLoaded=true;'})});
 // Root entry must never fetch the WebGL bundle or assets without explicit choice.
 let assets=0;
 page.on('request',req=>{if(/\/(?:characters|textures|room|details)\//.test(new URL(req.url()).pathname))assets++});
 await page.goto(origin+'/');await page.locator('#dashboard-tab[aria-pressed=true]').waitFor();
 await page.waitForTimeout(500);
 assert.equal(requests,0);assert.equal(assets,0);assert.equal(await page.locator('.stage').isVisible(),false);
 await page.locator('#dashboard-write').click();await page.locator('#writing-panel').waitFor({state:'visible'});
 assert.equal(requests,0);assert.equal(assets,0);
 await page.goto(origin+'/#writing');await page.locator('#writing-panel').waitFor({state:'visible'});
 await page.waitForTimeout(300);assert.equal(requests,0);
 await page.locator('#topic').fill('Kiểm thử lưu bản thảo');const before=await page.locator('.project-entry').count();
 await page.locator('#draft-edit').click();await page.locator('#draft').fill('# Nội dung kiểm thử');
 await page.locator('#draft-read').click();assert.match(await page.locator('#draft-preview').innerText(),/Nội dung kiểm thử/);assert.equal(await page.locator('.project-entry').count(),before);
 await page.reload();await page.locator('#writing-panel').waitFor({state:'visible'});assert.equal(await page.locator('#topic').inputValue(),'Kiểm thử lưu bản thảo');assert.equal(await page.locator('#draft').inputValue(),'# Nội dung kiểm thử');assert.equal(requests,0);
 await page.locator('#office-tab').click();await page.waitForFunction(()=>window.fixtureOfficeLoaded===true);assert.equal(requests,1);
 await page.locator('#writing-tab').click();await page.locator('#office-tab').click();assert.equal(requests,1);
 const mobile=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
 let mobileRequests=0,mobileAssets=0;const mobileErrors=[];mobile.on('pageerror',e=>mobileErrors.push(e.message));
 mobile.on('request',req=>{if(/\/(?:characters|textures|room|details)\//.test(new URL(req.url()).pathname))mobileAssets++});
 await mobile.route('**/app.mjs?*',async route=>{mobileRequests++;await route.fulfill({contentType:'text/javascript',body:'window.fixtureOfficeLoaded=true;'})});
 await mobile.goto(origin+'/');await mobile.locator('#dashboard-tab[aria-pressed=true]').waitFor();
 await mobile.waitForTimeout(500);assert.equal(mobileRequests,0);assert.equal(mobileAssets,0);
 // Native root scrolling must reach the last card on narrow and short screens.
 for(const viewport of [{width:390,height:844},{width:320,height:568},{width:844,height:390}]){
  await mobile.setViewportSize(viewport);
  const layout=await mobile.evaluate(()=>{
   const panel=document.getElementById('office-panel'),overview=document.querySelector('.dashboard-overview');
   const cards=[...document.querySelectorAll('.dashboard-stats article')];
   const rail=document.getElementById('office-global-nav');
   const nav=[...rail.querySelectorAll(':scope > :is(a,button)')].filter(el=>el.getClientRects().length);
   return {panelOverflow:getComputedStyle(panel).overflowY,overviewOverflow:getComputedStyle(overview).overflowY,
    blur:cards.map(c=>getComputedStyle(c).backdropFilter),targets:nav.map(c=>c.getBoundingClientRect().height),
    railOverflow:rail.scrollWidth>rail.clientWidth,horizontalOverflow:document.documentElement.scrollWidth>innerWidth+2};
  });
  assert.equal(layout.panelOverflow,'visible');assert.equal(layout.overviewOverflow,'visible');
  assert.ok(layout.blur.every(x=>x==='none'));assert.equal(layout.targets.length,8);assert.equal(layout.railOverflow,viewport.width<=800);assert.ok(layout.targets.every(x=>x>=44));
  assert.equal(layout.horizontalOverflow,false);
  await mobile.locator('.dashboard-stats article').last().scrollIntoViewIfNeeded();
  const last=await mobile.locator('.dashboard-stats article').last().boundingBox();
  assert.ok(last&&last.y+last.height<=viewport.height+2,'last dashboard card unreachable');
 }
 console.log('MOBILE_FLUID_FIXTURE PASS: 390px, 320px and short landscape; native scroll, no live blur, 44px touch targets');
 await mobile.setViewportSize({width:390,height:844});
 await mobile.goto(origin+'/#office');await mobile.waitForFunction(()=>window.fixtureOfficeLoaded===true);
 assert.equal(mobileRequests,1);assert.deepEqual(mobileErrors,[]);await mobile.close();
 console.log('FAST_STARTUP_FIXTURE PASS: desktop/mobile root zero 3D requests, explicit office entry works');
 assert.deepEqual(errors,[]);console.log('PERFORMANCE_FIXTURE PASS: writing route skips heavy 3D bundle, draft persisted, single lazy import, no page errors');
 // A busy editorial request should not recreate source fields or lose their values.
 const sourcePage=await browser.newPage({viewport:{width:1366,height:900}});
 await sourcePage.route('**/api/editorial',async route=>{await route.fulfill({contentType:'application/json',body:JSON.stringify({draft:'# Fixture',notes:[],checks:[],stats:{sources:1,excerpts:1},status:'awaiting_approval'})})});
 await sourcePage.goto(origin+'/#writing');await sourcePage.locator('#writing-panel').waitFor({state:'visible'});
 await sourcePage.locator('#topic').fill('Source fixture');
 await sourcePage.locator('#source-list input').first().fill('Fixture title');
 await sourcePage.locator('#source-list textarea').fill('Fixture source text with enough characters.');
 await sourcePage.evaluate(()=>{window.originalSource=document.querySelector('#source-list textarea')});
 await sourcePage.locator('#editor-run').click();
 await sourcePage.waitForFunction(()=>document.getElementById('draft').value==='# Fixture'&&!document.getElementById('editor-run').disabled);
 assert.equal(await sourcePage.evaluate(()=>window.originalSource===document.querySelector('#source-list textarea')),true);
 assert.equal(await sourcePage.locator('#source-list textarea').inputValue(),'Fixture source text with enough characters.');
 assert.equal(await sourcePage.locator('#source-list textarea').isEnabled(),true);
 assert.equal(await sourcePage.locator('#source-list button').isDisabled(),true);
 console.log('SOURCE_DOM_FIXTURE PASS: existing source nodes survive busy transitions');
 await sourcePage.close();
 // Browser-only acceptance of the editor handoff; mocked authorized HTTP, no provider.
 const editor=await browser.newPage({viewport:{width:1366,height:900},acceptDownloads:true});const editorErrors=[];editor.on('pageerror',e=>editorErrors.push(e.message));editor.on('dialog',d=>d.accept());
 const id='aaaaaaaa-1111-1111-1111-111111111111';let imports=0;
 await editor.route('**/api/cloud',async route=>{imports++;assert.deepEqual(route.request().postDataJSON(),{action:'ai_account_task',request_id:id});await route.fulfill({contentType:'application/json',body:JSON.stringify({task:{request_id:id,status:'completed',draft:'# Bản nháp Agent',role:'mia',model:'fixture',review_decision:'approved'}})})});
 await editor.goto(origin+'/?importTask='+id+'#writing');await editor.locator('#writing-panel').waitFor({state:'visible'});
 assert.equal(imports,0);const count=await editor.locator('.project-entry').count();
 await editor.locator('#import-agent-draft').click();await editor.waitForFunction(()=>document.getElementById('draft').value==='# Bản nháp Agent');assert.equal(imports,1);assert.equal(await editor.locator('.project-entry').count(),count+1);assert.equal(await editor.locator('#export-draft').isDisabled(),true);
 await editor.locator('#draft-versions summary').click();await editor.locator('#save-draft-version').click();
 await editor.locator('#draft-edit').click();await editor.locator('#draft').fill('# Đã chỉnh sửa');
 await editor.locator('#draft-version-list').selectOption('0');await editor.locator('#restore-draft-version').click();assert.equal(await editor.locator('#draft').inputValue(),'# Bản nháp Agent');
 await editor.locator('#request-draft-review').click();await editor.locator('#approve-draft').click();assert.equal(await editor.locator('#export-draft-html').isEnabled(),true);
 const download=editor.waitForEvent('download');await editor.locator('#export-draft-html').click();assert.match((await download).suggestedFilename(),/\.html$/);
 await editor.locator('#draft').fill('# Sau duyệt');assert.equal(await editor.locator('#export-draft-html').isDisabled(),true);
 assert.deepEqual(editorErrors,[]);console.log('EDITOR_FIXTURE PASS: explicit authenticated import fixture, versions, local approval, HTML download and approval invalidation');
}finally{await browser?.close();await new Promise(r=>server.close(r))}
