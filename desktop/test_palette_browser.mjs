import assert from 'node:assert/strict';
import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {resolve,extname,sep,dirname} from 'node:path';import {fileURLToPath} from 'node:url';
const {chromium}=await import('playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const server=createServer(async(req,res)=>{try{const pathname=new URL(req.url,'http://localhost').pathname;if(pathname.startsWith('/api/')){res.writeHead(401,{'Content-Type':'application/json'});res.end('{"error":"fixture"}');return}const file=resolve(root,'.'+(pathname==='/'?'/index.html':pathname));if(!file.startsWith(root+sep))throw Error();const data=await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp'}[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;let browser;
async function assertNoHeaderMask(page,label){
 const overlay=await page.locator('header.office-global-header').evaluate(header=>{
  const style=getComputedStyle(header,'::before');
  return {position:style.position,content:style.content,display:style.display};
 });
 assert.ok(overlay.position!=='fixed'||overlay.content==='none'||overlay.display==='none',
  label+' must not paint a viewport-wide fixed mask above the floating header '+JSON.stringify(overlay));
}
async function assertNoCanvasSeam(page,label){
 const canvas=await page.evaluate(()=>{
  const root=getComputedStyle(document.documentElement),body=getComputedStyle(document.body);
  return {bodyStart:document.body.getBoundingClientRect().top+scrollY,
   rootColor:root.backgroundColor,rootImage:root.backgroundImage,
   bodyFirstColor:body.backgroundImage.match(/rgb\(\d+,\s*\d+,\s*\d+\)/)?.[0]??body.backgroundColor};
 });
 // With a transparent root the body background paints the document canvas.
 // If the root paints an exposed margin above body, it must match the body top.
 if(canvas.bodyStart>1){
  assert.ok(canvas.rootImage==='none'&&(canvas.rootColor==='rgba(0, 0, 0, 0)'||canvas.rootColor===canvas.bodyFirstColor),
   label+' must not expose a contrasting top canvas '+JSON.stringify(canvas));
 }
}
const routes=[['/index.html#dashboard','.welcome-card'],['/index.html#writing','.prepare-pane'],['/agent.html','.agent-access-card'],['/ai-settings.html','.settings-people'],['/cloud.html','.cloud-entry'],['/hybrid.html','#desk-files'],['/downloads.html','.auth-card'],['/devices.html','.layout>section'],['/evidence-review.html','.layout>section']];
try{
 browser=await chromium.launch({...(process.env.OFFICE_BROWSER_PATH?{executablePath:process.env.OFFICE_BROWSER_PATH}:{channel:'msedge'}),headless:true});
 for(const viewport of [{width:1366,height:900},{width:390,height:844}]){
  const page=await browser.newPage({viewport});
  await page.route('**/app.mjs?*',r=>r.fulfill({contentType:'text/javascript',body:'// no WebGL needed for palette QA'}));
  for(const [path,selector] of routes){
   let initialRoster;
   if(path==='/ai-settings.html'){
    let releaseModule;
    const moduleGate=new Promise(resolve=>{releaseModule=resolve;});
    const routeGlob='**/settings-studio.mjs?*';
    const holdModule=async route=>{await moduleGate;await route.continue();};
    await page.route(routeGlob,holdModule);
    try{
     await page.goto(origin+path,{waitUntil:'commit'});
     await page.locator('#people-caption').waitFor({state:'attached'});
     initialRoster=await page.locator('#people > .person-button').evaluateAll(rows=>rows.map(row=>({
      name:row.querySelector('strong').textContent,role:row.querySelector('small').textContent,disabled:row.disabled,
     })));
     assert.deepEqual(initialRoster.map(row=>row.name),['Atlas','Sofia','Leo','Oliver','Mia','Noah','Eva','Kai','Emma','Luna','Hugo','Iris']);
     assert.ok(initialRoster.every(row=>row.role&&row.disabled),'first paint roster stays inert before module load');
    }finally{releaseModule();}
    await page.waitForLoadState('load');
    await page.unroute(routeGlob,holdModule);
   }else await page.goto(origin+path,{waitUntil:'load'});
   await page.waitForFunction(()=>[...document.styleSheets].some(s=>s.href?.includes('editorial-palette.css')));
   if(path==='/agent.html'){
    await page.locator(selector).waitFor({state:'visible'});
    assert.equal(await page.locator('.agent-heading .eyebrow').count(),0,'no redundant agent heading kicker');
    assert.equal(await page.getByRole('heading',{name:'Trung tâm điều phối AI',exact:true}).count(),1);
    const oldHalo=await page.evaluate(async()=>{
     const link=document.querySelector('link[href*="editorial-palette.css"]');
     const css=await (await fetch(link.href)).text();
     return /radial-gradient\([^;]*#294652/i.test(css);
    });
    assert.equal(oldHalo,false,'legacy halo removed from shared CSS');
   }
   const actual=await page.evaluate(selector=>{const el=document.querySelector(selector),body=getComputedStyle(document.body),style=getComputedStyle(el);return {palette:document.body.dataset.officePalette,body:body.backgroundImage,background:style.backgroundImage,position:style.position,overflow:document.documentElement.scrollWidth>innerWidth+2,animation:getComputedStyle(document.body,'::after').animationName,visible:el.getClientRects().length>0}},selector);
   assert.ok(actual.palette,path);assert.match(actual.body,/linear-gradient/,path);assert.doesNotMatch(actual.body,/radial-gradient/,path+' no page-level radial halo');if(path==='/agent.html')assert.equal(actual.background,'none',path+' flat sign-in card: no card inside a card');else assert.match(actual.background,/gradient/,path+' '+selector);
   assert.equal(actual.animation,'none',path+' background animation');assert.equal(actual.overflow,false,path+' horizontal overflow');
   console.log('PALETTE PASS '+JSON.stringify({path,viewport:viewport.width,...actual}));
   await assertNoHeaderMask(page,path+' @'+viewport.width);
   await assertNoCanvasSeam(page,path+' @'+viewport.width);
   if(path==='/index.html#dashboard'){
    for(const id of ['writing-tab','office-tab','dashboard-tab']){
     const tab=page.locator('#'+id);
     await tab.click();
     assert.equal(await tab.getAttribute('aria-pressed'),'true',id+' selected');
     await assertNoHeaderMask(page,id+' @'+viewport.width);
     await assertNoCanvasSeam(page,id+' @'+viewport.width);
     assert.match(await page.evaluate(()=>getComputedStyle(document.body).backgroundImage),/linear-gradient/,id+' preserves body gradient');
    }
   }
   if(path==='/ai-settings.html'){
    const disclosure=page.locator('#vault-details > summary');
    await disclosure.waitFor({state:'visible'});
    const target=await disclosure.boundingBox();
    assert.ok(target.width>=44&&target.height>=44,'vault diagnostic disclosure target at '+viewport.width);
    await disclosure.focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.locator('#vault-details').getAttribute('open'),'');
    await page.keyboard.press('Enter');
    assert.equal(await page.locator('#vault-details').getAttribute('open'),null);
    const people=page.locator('#people > .person-button');
    for(const [i,{name,role}] of initialRoster.entries()){
     await people.nth(i).click();
     assert.equal(await page.locator('#person-name').textContent(),name);
     assert.equal(await page.locator('#person-role').textContent(),role);
     assert.equal(await people.nth(i).getAttribute('aria-pressed'),'true');
    }
    await page.locator('#search').fill('nghien cuu');
    assert.equal(await people.count(),1);
    assert.equal(await people.first().locator('strong').textContent(),'Sofia');
    await page.locator('#search').fill('');
    assert.equal(await people.count(),12);
   }
   if(path==='/hybrid.html'){
    const polish=await page.evaluate(()=>{
     const css=s=>getComputedStyle(document.querySelector(s));
     return {kickers:document.querySelectorAll('.hero .eyebrow,.layout .head .eyebrow').length,
      icon:document.querySelectorAll('.pick .folder-icon').length,
      panels:['#desk-files','#desk-task','#desk-results'].map(s=>({top:css(s).borderTopWidth,left:css(s).borderLeftWidth})),
      nested:['.pick','.stats > div','#fileList','.desk-empty-files','#output'].map(s=>({fill:css(s).backgroundColor,radius:css(s).borderRadius,left:css(s).borderLeftWidth}))};
    });
    assert.equal(polish.kickers,0);assert.equal(polish.icon,0);
    assert.ok(polish.panels.every(p=>p.top===p.left),'uniform desk panel borders');
    assert.ok(polish.nested.every(p=>p.fill==='rgba(0, 0, 0, 0)'&&p.radius==='0px'&&p.left==='0px'),'flat desk content surfaces');
   }
   const scrollTargets={
    '/index.html#writing':['#writing-panel .paper','#project-list'],
    '/hybrid.html':['#fileList','#output'],
    '/ai-settings.html':['#people','.settings-detail'],
   }[path];
   if(scrollTargets){
    const hidden=await page.evaluate(selectors=>selectors.map(s=>
     getComputedStyle(document.querySelector(s)).scrollbarWidth),['html',...scrollTargets]);
    assert.ok(hidden.every(x=>x==='none'),path+' should not show a vertical track '+JSON.stringify(hidden));
    await page.emulateMedia({forcedColors:'active'});
    assert.notEqual(await page.evaluate(()=>getComputedStyle(document.documentElement).scrollbarWidth),'none',path+' system scrollbar');
    await page.emulateMedia({forcedColors:'none'});
   }

  }
  // Use an authenticated synthetic vault only in this isolated browser fixture.
  // Never use real accounts, credentials or provider calls.
  await page.route('**/api/cloud',async route=>{
   const d=route.request().postDataJSON();
   const payload=d?.action==='ai_account_vault_list'?{enabled:true,owner_id:'fixture-owner',roles:[]}:{enabled:false,freeOnly:true,code:'account_disabled',remainingRequests:0,approvedConnections:[]};
   await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(payload)});
  });
  await page.goto(origin+'/ai-settings.html',{waitUntil:'load'});
  await page.waitForFunction(()=>!document.getElementById('primary-provider').disabled);
  // Real long-form scroll: the shared header becomes an icon-only floating navigator.
  const sticky=page.locator('header.office-global-header');
  const orb=page.locator('#office-floating-toggle'),menu=page.locator('#office-floating-menu');
  const resting=await sticky.evaluate(el=>el.getBoundingClientRect().top);
  assert.ok(resting>=8,'preserve header margin at rest');
  await orb.waitFor({state:'hidden'});
  await page.evaluate(()=>window.scrollTo(0,320));
  await page.waitForFunction(()=>window.scrollY>=100);
  await orb.waitFor();await page.waitForFunction(()=>document.querySelector('header.office-global-header').hasAttribute('data-floating-collapsed'));
  assert.equal(await sticky.evaluate(el=>getComputedStyle(el).visibility),'hidden');
  await page.waitForFunction(()=>document.querySelector('#office-floating-toggle').getAnimations().every(a=>a.playState==='finished'));
  const first=await orb.boundingBox();assert.ok(first&&first.x<=13,'default position at left');
  await orb.click();await menu.waitFor();
  const choices=menu.locator('.office-floating-item');
  assert.equal(await choices.count(),8);
  assert.equal(await choices.filter({hasText:/\S/}).count(),0,'icon-only controls');
  assert.equal(await choices.locator('[aria-hidden=true]').count(),8);
  assert.equal(await menu.getByRole('link',{name:'Cấu hình AI',exact:true}).getAttribute('aria-current'),'location');
  await page.keyboard.press('Escape');await menu.waitFor({state:'hidden'});
  await page.mouse.move(first.x+26,first.y+26);await page.mouse.down();
  await page.mouse.move(Math.min(viewport.width-35,first.x+150),Math.min(viewport.height-35,first.y+145),{steps:12});await page.mouse.up();
  const moved=await orb.boundingBox();assert.ok(moved&&moved.x>first.x+40,'orb should be draggable');
  await menu.waitFor({state:'hidden'});
  await orb.click();await menu.waitFor();
  const panel=await menu.boundingBox();assert.ok(panel&&panel.x>=0&&panel.y>=0&&panel.x+panel.width<=viewport.width+1&&panel.y+panel.height<=viewport.height+1);
  await menu.getByRole('button',{name:'Hiện thanh điều hướng đầy đủ'}).click();await orb.waitFor({state:'hidden'});
  assert.equal(await sticky.evaluate(el=>getComputedStyle(el).visibility),'visible');
  await page.evaluate(()=>window.scrollTo(0,0));
  await page.waitForFunction(()=>window.scrollY===0&&!document.querySelector('header.office-global-header').hasAttribute('data-floating-manual'));
  assert.ok(Math.abs(await sticky.evaluate(el=>el.getBoundingClientRect().top)-resting)<=1,'header restores original inset');
  await page.evaluate(()=>window.scrollTo(0,320));await orb.waitFor();
  await page.waitForFunction(()=>document.querySelector('#office-floating-toggle').getAnimations().every(a=>a.playState==='finished'));
  const remembered=await orb.boundingBox();assert.ok(remembered&&Math.abs(remembered.x-moved.x)<=1);
  await orb.click();await menu.getByRole('link',{name:'Agent',exact:true}).click();await page.waitForURL('**/agent.html');
  await page.goto(origin+'/ai-settings.html',{waitUntil:'load'});await page.waitForFunction(()=>!document.getElementById('primary-provider').disabled);
  await page.evaluate(()=>window.scrollTo(0,0));
  console.log('FLOATING_NAV PASS '+JSON.stringify({width:viewport.width,resting,moved,remembered}));
  const settingsPolish=await page.evaluate(()=>{
   const css=s=>getComputedStyle(document.querySelector(s));
   const people=css('.settings-people'),main=css('.main-connection');
   return {kickers:document.querySelectorAll('.settings-page-heading .eyebrow,.live-ai-kicker').length,peopleTop:people.borderTopWidth,peopleLeft:people.borderLeftWidth,mainShadow:main.boxShadow,backupShadow:css('.backup-connection').boxShadow,vault:css('#vault-card').backgroundColor,status:css('.live-ai-status').backgroundColor,notes:[...document.querySelectorAll('.live-ai-field > small')].map(el=>parseFloat(getComputedStyle(el).fontSize))};
  });
  assert.equal(settingsPolish.kickers,0);
  assert.equal(settingsPolish.peopleTop,settingsPolish.peopleLeft);
  assert.equal(settingsPolish.mainShadow,'none');assert.equal(settingsPolish.backupShadow,'none');
  assert.equal(settingsPolish.vault,'rgba(0, 0, 0, 0)');assert.equal(settingsPolish.status,'rgba(0, 0, 0, 0)');
  assert.ok(settingsPolish.notes.length===2&&settingsPolish.notes.every(n=>n>=13));
  const fallback=page.locator('#fallback-details');
  assert.equal(await fallback.getAttribute('open'),null);
  for(const scheme of ['light','dark']){
   await page.emulateMedia({colorScheme:scheme});
   for(const id of ['primary-provider','fallback-provider']){
    const select=page.locator('#'+id);
    if(id==='fallback-provider'&&!await select.isVisible())await fallback.locator(':scope > summary').click();
    await select.scrollIntoViewIfNeeded();await select.focus();
    const a=await select.evaluate(e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect(),c=e.closest('.connection-card').getBoundingClientRect();return {appearance:s.appearance,outlineOffset:parseFloat(s.outlineOffset),radius:parseFloat(s.borderRadius),height:r.height,contained:r.left>=c.left&&r.right<=c.right,scheme:s.colorScheme,arrow:s.backgroundImage,paddingRight:parseFloat(s.paddingRight),options:[...e.options].map(o=>({value:o.value,disabled:o.disabled}))}});
    assert.equal(a.appearance,'none');assert.ok(a.outlineOffset<=0);assert.ok(a.radius>=9);assert.equal(a.contained,true);assert.equal(a.scheme,'dark');assert.match(a.arrow,/data:image\/svg\+xml/);assert.ok(a.paddingRight>=36);assert.deepEqual(a.options.map(o=>o.value),['','Groq','Google Gemini','OpenRouter Free','Cloudflare Workers AI','Cohere','SambaNova','Z.ai','Mistral AI','NVIDIA NIM']);assert.deepEqual(a.options.map(o=>o.disabled),[false,false,false,false,true,true,true,true,true,true]);
    if(viewport.width<=800)assert.ok(a.height>=48);
    await select.selectOption('Groq');assert.equal(await select.inputValue(),'Groq');
    assert.equal(await page.locator('#'+id.replace('-provider','-model')).isDisabled(),false);
    await select.selectOption('');
    console.log('PROVIDER PICKER PASS '+JSON.stringify({id,scheme,viewport:viewport.width,...a}));
   }
  }
  await page.goto(origin+'/harness.html',{waitUntil:'load'});
  await assertNoHeaderMask(page,'/harness.html @'+viewport.width);
  await assertNoCanvasSeam(page,'/harness.html @'+viewport.width);
  // The specialist pages keep their own navigation labels and links.
  for(const path of ['/intelligence.html','/graphify.html']){
   await page.goto(origin+path,{waitUntil:'load'});
   await page.locator('#office-floating-nav').waitFor({state:'attached'});
   await page.evaluate(()=>{const spacer=document.createElement('div');spacer.style.height='150vh';document.body.append(spacer);window.scrollTo(0,320)});
   await page.locator('#office-floating-toggle').waitFor();await page.locator('#office-floating-toggle').click();
   const special=page.locator('#office-floating-menu');await special.waitFor();
   assert.equal(await special.locator('.office-floating-item').count(),6);
   for(const name of ['Tổng quan','Điều phối','Harness','Giao việc','Graphify','Cloud'])assert.equal(await special.getByRole('link',{name,exact:true}).count(),1);
   await page.keyboard.press('Escape');await special.waitFor({state:'hidden'});
   await page.evaluate(()=>window.scrollTo(0,0));await page.locator('#office-floating-toggle').waitFor({state:'hidden'});
   console.log('SPECIAL_FLOATING_NAV PASS '+path+' width='+viewport.width);
  }
  await page.close();
 }
}finally{await browser?.close();await new Promise(r=>server.close(r))}
