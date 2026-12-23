import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,dirname,extname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium,webkit} from 'playwright-core';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const snapshot={schema:'office.graphify.web.v1',commit:'a'.repeat(40),created_at:'2026-12-14T12:00:00Z',graphify_version:'0.9.130',total_nodes:2,total_edges:1,nodes:[['Harness','web/vercel-office/harness.py',1,0],['Evidence','web/vercel-office/evidence.py',2,1]],edges:[[0,1,'INFERRED','calls']],changed:['web/vercel-office/harness.py']};
for(let i=0;i<14;i++)snapshot.nodes.push(['Fixture '+i,'web/vercel-office/fixture'+i+'.py',1,2]);
snapshot.nodes.push(['Harness Runtime','web/vercel-office/harness_runtime.py',2,0]);
snapshot.total_nodes=snapshot.nodes.length;
for(let i=3;i<=9;i++) snapshot.edges.push([i,2,'EXTRACTED','calls'],[2,i,'INFERRED','references']);
snapshot.edges.push([2,3,'EXTRACTED','calls']); // Prefer extracted when a direction has multiple relations.
snapshot.total_edges=snapshot.edges.length;
let mode='anonymous';const calls=[],errors=[],external=[];
const server=createServer(async(req,res)=>{try{
 if(req.url==='/api/cloud'){let body='';for await(const c of req)body+=c;calls.push(JSON.parse(body));if(mode!=='authenticated')await new Promise(r=>setTimeout(r,300));res.setHeader('Content-Type','application/json');if(mode==='anonymous'){res.writeHead(401);return res.end('{"error":"Cần đăng nhập"}')}if(mode==='error'){res.writeHead(503);return res.end('{"error":"GitHub chưa sẵn sàng"}')}return res.end(JSON.stringify({snapshot,freshness:'match',deployment_commit:snapshot.commit}))}
 const p=resolve(root,'.'+new URL(req.url,'http://localhost').pathname);if(!p.startsWith(root+sep))throw Error('path');res.setHeader('Content-Type',{'.html':'text/html','.css':'text/css','.mjs':'text/javascript'}[extname(p)]||'application/octet-stream');res.end(await readFile(p))
 }catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;
let browser;try{
 browser=process.env.OFFICE_CHROMIUM_PATH?await chromium.launch({headless:true,executablePath:process.env.OFFICE_CHROMIUM_PATH,args:['--no-sandbox']}):await webkit.launch({headless:true});const page=await browser.newPage({viewport:{width:1366,height:900}});page.on('pageerror',e=>errors.push(e.message));await page.route('**/*',route=>{if(!route.request().url().startsWith(origin+'/')){external.push(route.request().url());return route.abort()}return route.continue()});
 await page.goto(origin+'/graphify.html');await page.locator('#auth').waitFor({state:'visible'});assert.equal(await page.locator('#workspace').isVisible(),false);
 assert.deepEqual(await page.locator('.nav-dock a').evaluateAll(els=>els.map(e=>e.getAttribute('href'))),['./intelligence.html','./harness.html','./agent.html','./graphify.html','./cloud.html']);
 assert.equal(await page.locator('.nav-dock a[aria-current=page]').textContent(),'Graphify');
 assert.equal(await page.locator('.brand').getAttribute('href'),'./index.html#dashboard');
 assert.deepEqual(await page.evaluate(()=>{const css=s=>getComputedStyle(document.querySelector(s));return [css('#auth .primary').backgroundColor,css('#auth .primary').color,css('.nav-dock a[aria-current=page]').borderTopColor]}),['rgb(255, 255, 255)','rgb(20, 27, 40)','rgb(241, 169, 206)']);
 for(const width of [320,390,768,1024,1366]){
  await page.setViewportSize({width,height:900});
  const nav=await page.locator('.topbar-inner').evaluate(el=>{
   const r=el.getBoundingClientRect(),hero=document.querySelector('.hero').getBoundingClientRect();
   return {left:r.left,right:r.right,heroLeft:hero.left,heroRight:hero.right,radius:parseFloat(getComputedStyle(el).borderTopLeftRadius),
    scroll:getComputedStyle(document.documentElement).scrollbarWidth,
    links:[...el.querySelectorAll('.nav-dock a')].map(a=>{const b=a.getBoundingClientRect();return {left:b.left,right:b.right,height:b.height,icons:a.querySelectorAll('svg').length};})};
  });
  assert.ok(Math.abs(nav.left-nav.heroLeft)<=1&&Math.abs(nav.right-nav.heroRight)<=1,'dock aligns with Graphify hero');
  assert.ok(nav.radius>=26&&nav.links.every(a=>a.left>=nav.left&&a.right<=nav.right&&a.height>=44&&a.icons===1),'responsive navigation at '+width);
  assert.equal(nav.scroll,'none');
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'no horizontal overflow at '+width);
 }
 await page.setViewportSize({width:1366,height:900});
 mode='authenticated';await page.locator('#reload').click();await page.locator('#workspace').waitFor({state:'visible'});
 assert.equal(await page.locator('#selection-empty').isVisible(),true);
 const quick=page.locator('[data-example="harness_runtime.py"]');
 await quick.click();assert.equal(await quick.getAttribute('aria-pressed'),'true');
 assert.equal(await page.locator('[data-example][aria-pressed="true"]').count(),1);
 await page.locator('#search').fill('different query');assert.equal(await quick.getAttribute('aria-pressed'),'false');
 await quick.click();await page.locator('#reset-search').click();
 assert.equal(await page.locator('[data-example][aria-pressed="true"]').count(),0);

 assert.equal(await page.locator('#selection').isVisible(),false);
 assert.match(await page.locator('#status').innerText(),/commit aaaaaaaaaaaa · tạo lúc 14\/12\/2026 12:00 UTC · Khớp/);
 const firstPage = await page.locator('.result strong').allTextContents();
 assert.equal(firstPage.length,8);
 const resultsBefore = await page.locator('#results').boundingBox();
 assert.equal(await page.locator('#prev-results').isDisabled(),true);
 await page.locator('#next-results').click();
 const secondPage = await page.locator('.result strong').allTextContents();
 assert.equal(secondPage.length,8);
 assert.equal(secondPage.some(x=>firstPage.includes(x)),false);
 assert.match(await page.locator('#count').innerText(),/9–16 \/ 17/);
 assert.equal(await page.locator('.result').first().evaluate(e=>document.activeElement===e),true);
 assert.ok((await page.locator('#results').boundingBox()).height<=resultsBefore.height+1);
 await page.locator('#next-results').click();
 assert.equal(await page.locator('.result').count(),1);
 assert.equal(await page.locator('#next-results').isDisabled(),true);
 assert.equal(await page.locator('#result-page').innerText(),'Trang 3/3');
 await page.locator('#prev-results').click();
 assert.deepEqual(await page.locator('.result strong').allTextContents(),secondPage);
 await page.locator('.filters summary').click();
 await page.locator('#group').selectOption('2');
 assert.equal(await page.locator('#result-page').innerText(),'Trang 1/2');
 await page.locator('#next-results').click();
 assert.equal(await page.locator('.result').count(),6);
 for(const width of [320,390,768,1366]){
   await page.setViewportSize({width,height:844});
   const pager=await page.locator('#result-pages').boundingBox();
   assert.ok(pager.x>=0&&pager.x+pager.width<=width+1,'Pager overflow at '+width);
 }
 await page.locator('.filters summary').click();
 await page.getByRole('button',{name:'Điều phối',exact:true}).click();
 assert.equal(await page.locator('#search').inputValue(),'harness_runtime.py');
 assert.equal(await page.locator('#result-pages').isVisible(),false);
 assert.equal(await page.locator('.result').count(),1);
 await page.locator('#search').fill('no-match-fixture');
 assert.match(await page.locator('#results').innerText(),/Không tìm thấy/);
 await page.locator('#reset-search').click();
 assert.equal(await page.locator('.result').count(),8);
 await page.locator('#search').fill('Evidence');
 assert.equal(await page.locator('.result').count(),1);
 await page.locator('.result').click();
 assert.equal(await page.locator('#inspect-title').evaluate(e=>document.activeElement===e),true);
 assert.equal(await page.locator('#list-view').isVisible(),true);
 assert.match(await page.locator('#neighbors').innerText(),/Liên kết đến/);
 await page.locator('#show-map').click();
 assert.equal(await page.locator('#map-view').isVisible(),true);
 assert.equal(await page.locator('#list-view').isVisible(),false);
 assert.equal(await page.locator('.map-focus strong').innerText(),'Evidence');
 assert.equal(await page.locator('.map-lane.outgoing .map-node').count(),0);
 await page.locator('#map .map-node').focus();
 await page.keyboard.press('Enter');
 assert.equal(await page.locator('#selected-name').innerText(),'Harness');
 assert.equal(await page.locator('#trail').isVisible(),true);
 assert.equal(await page.locator('#trail .trail-current').innerText(),'Harness');
 await page.locator('#trail .trail-step').click();
 assert.equal(await page.locator('#selected-name').innerText(),'Evidence');
 assert.equal(await page.locator('#trail').isVisible(),false);
 await page.locator('#reset-search').click();
 await page.locator('#search').fill('Evidence');
 await page.locator('.result').click();
 await page.locator('#context-panel summary').click();
 assert.match(await page.locator('#context').inputValue(),/INFERRED/);
 assert.match(await page.locator('#context').inputValue(),/Harness/);
 assert.match(await page.locator('#selected a').getAttribute('href'),/evidence.py#L2$/);
 await page.locator('#search').fill('fixture0.py');
 await page.locator('.result').click();
 assert.equal(await page.locator('.map-focus strong').innerText(),'Fixture 0');
 assert.equal(await page.locator('.incoming .map-node').count(),4);
 assert.equal(await page.locator('.outgoing .map-node').count(),4);
 assert.equal(await page.locator('.outgoing .map-node').first().locator('.node-kind').innerText(),'Trích xuất');
 const polish=await page.evaluate(()=>{
   const read=el=>{const s=getComputedStyle(el);return {fill:s.backgroundColor,image:s.backgroundImage,radius:s.borderRadius,top:s.borderTopWidth,left:s.borderLeftWidth,style:s.borderTopStyle}};
   return {kicker:document.querySelectorAll('.hero .eyebrow').length,
    brand:parseFloat(getComputedStyle(document.querySelector('.brand-name')).fontSize),
    focus:parseFloat(getComputedStyle(document.querySelector('.map-focus small')).fontSize),
    nested:[...document.querySelectorAll('.selected-card,#map,.map-lane')].map(read),
    focusCard:read(document.querySelector('.map-focus')),
    nodes:[...document.querySelectorAll('.map-node')].map(el=>({...read(el),inferred:el.classList.contains('inferred'),size:parseFloat(getComputedStyle(el.querySelector('.node-kind')).fontSize)})),
    backgrounds:[document.body,document.querySelector('.hero'),document.querySelector('#map')].map(el=>getComputedStyle(el).backgroundImage)};
 });
 assert.equal(polish.kicker,0);assert.ok(polish.brand>=12&&polish.focus>=13);
 assert.ok(polish.nested.every(s=>s.fill==='rgba(0, 0, 0, 0)'&&s.image==='none'&&s.radius==='0px'));
 assert.equal(polish.focusCard.fill,'rgb(23, 36, 56)');
 assert.equal(polish.focusCard.top,'3px');assert.equal(polish.focusCard.left,'1px');
 await page.locator('#map .gf-link').first().waitFor({state:'attached'});
 const geometry=await page.evaluate(()=>{
   const box=document.querySelector('#map').getBoundingClientRect(),focus=document.querySelector('.map-focus').getBoundingClientRect();
   const links=[...document.querySelectorAll('.gf-link')], nodes=[...document.querySelectorAll('.map-node')];
   return links.map((link,i)=>{
     const path=link.querySelector('path'),start=path.getPointAtLength(0),end=path.getPointAtLength(path.getTotalLength());
     const node=nodes[i],r=node.getBoundingClientRect(),incoming=node.closest('.map-lane').classList.contains('incoming');
     return {startError:Math.abs(start.x-((incoming?r.right:focus.right)-box.left)),
       endError:Math.abs(end.x-((incoming?focus.left:r.left)-box.left)),
       inferred:node.classList.contains('inferred'),markers:[...link.querySelectorAll('.gf-endpoint')].map(e=>e.tagName),
       dash:getComputedStyle(path).strokeDasharray};
   });
 });
 assert.equal(geometry.length,8);
 assert.ok(geometry.every(g=>g.startError<.1&&g.endError<.1&&g.markers.length===2&&
   g.markers.every(m=>m===(g.inferred?'polygon':'rect'))&&(g.inferred?g.dash!=='none':g.dash==='none')));
 await page.locator('.map-node').first().focus();
 await page.locator('.gf-link.gf-highlight').waitFor({state:'attached'});
 assert.equal(await page.locator('.gf-link.gf-highlight').count(),1);
 const baselineSize=await page.locator('.map-node strong').first().evaluate(el=>parseFloat(getComputedStyle(el).fontSize));
 await page.locator('[data-zoom="10"]').click();
 await page.waitForFunction(size=>parseFloat(getComputedStyle(document.querySelector('.map-node strong')).fontSize)>size,baselineSize);
 await page.locator('[data-zoom="-10"]').click();
 await page.locator('[data-filter="inferred"]').click();
 await page.waitForFunction(()=>document.querySelectorAll('.gf-link.gf-inferred').length===4&&document.querySelectorAll('.gf-link:not(.gf-inferred)').length===0);
 assert.equal(await page.locator('.incoming .map-node').count(),0);
 assert.match(await page.locator('.incoming .lane-empty').innerText(),/phù hợp bộ lọc/);
 assert.equal(await page.locator('.outgoing .map-node').count(),4);
 assert.equal(await page.locator('.incoming .lane-count').innerText(),'0/7');
 assert.equal(await page.locator('.outgoing .lane-count').innerText(),'7/7');
 await page.locator('[data-filter="all"]').click();
 await page.waitForFunction(()=>document.querySelectorAll('.gf-link').length===8);
 assert.ok(polish.nodes.every(n=>n.top===n.left&&n.size>=12&&n.style===(n.inferred?'dashed':'solid')));
 assert.ok(polish.backgrounds.every(s=>!s.includes('radial-gradient')));
 for(const width of [320,390,768,1024,1366]){
   await page.setViewportSize({width,height:844});
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Graphify diagram overflow at '+width);
   if(width===390){const focus=await page.locator('.map-focus').boundingBox(), incoming=await page.locator('.incoming').boundingBox();assert.ok(focus.y+focus.height<=incoming.y,'Selected item comes first on mobile')}
 }
 await page.locator('.outgoing .map-more').click();
 assert.equal(await page.locator('#list-view').isVisible(),true);
 assert.equal(await page.locator('[data-direction="→"]').getAttribute('aria-pressed'),'true');
 assert.equal(await page.locator('.neighbor').count(),8);
 assert.equal(await page.locator('#neighbor-pages').isVisible(),false);
 await page.locator('[data-direction=""]').click();
 assert.equal(await page.locator('#neighbor-count').innerText(),'Đang hiện 1–12 / 15 liên kết');
 assert.equal(await page.locator('.neighbor').count(),12);
 await page.locator('#next-neighbors').click();
 assert.equal(await page.locator('.neighbor').count(),3);
 assert.equal(await page.locator('#neighbor-count').innerText(),'Đang hiện 13–15 / 15 liên kết');
 assert.equal(await page.locator('#next-neighbors').isDisabled(),true);
 assert.equal(await page.locator('.neighbor').first().evaluate(e=>document.activeElement===e),true);
 await page.locator('#prev-neighbors').click();
 assert.equal(await page.locator('.neighbor').count(),12);
 await page.locator('.snapshot summary').click();
 assert.match(await page.locator('#freshness').innerText(),/Khớp/);
 for(const width of [320,390,768,1366]){
   await page.setViewportSize({width,height:844});
   const layout=await page.evaluate(()=>({
     viewport:innerWidth,
     full:document.documentElement.scrollWidth,
     overflowing:[...document.querySelectorAll('main *')].filter(el=>el.getBoundingClientRect().right>innerWidth+1)
       .slice(0,8).map(el=>[el.tagName,el.id,el.className,Math.round(el.getBoundingClientRect().right)])
   }));
   assert.ok(layout.full<=layout.viewport+1,'Graphify overflow at '+width+': '+JSON.stringify(layout));
 }
 // Keyboard activation retains the reload target through a slow denial or failure.
 const reload=page.locator('#reload');
 for(const outcome of ['error','anonymous']){
  mode=outcome;
  await reload.focus();
  const before=calls.length;
  await page.keyboard.press('Enter');
  await page.waitForFunction(()=>{const el=document.getElementById('reload');return el.disabled||el.getAttribute('aria-disabled')==='true';});
  await page.keyboard.press('Enter');
  await page.locator('#status').filter({hasText:outcome==='error'?'GitHub chưa sẵn sàng':'Cần đăng nhập'}).waitFor();
  assert.equal(await page.locator('#workspace').isVisible(),false);
  assert.equal(await page.locator('#auth').isVisible(),outcome==='anonymous');
  assert.equal(await reload.evaluate(el=>document.activeElement===el),true);
  assert.equal(await reload.isEnabled(),true);
  assert.equal(calls.length,before+1,'no duplicate request while reload is busy');
  if(outcome==='anonymous'){
   await page.keyboard.press('Tab');
   assert.equal(await page.locator('#auth .primary').evaluate(el=>document.activeElement===el),true);
  }
 }
 const home = await browser.newContext({javaScriptEnabled:false,viewport:{width:390,height:844}});
 try{
   const homePage=await home.newPage();
   await homePage.goto(origin+'/index.html');
   const shortcut=homePage.getByRole('link',{name:'Graphify Bản đồ mã nguồn'});
   assert.equal(await shortcut.count(),1);
   assert.equal(await shortcut.getAttribute('href'),'./graphify.html');
   const team=homePage.getByRole('link',{name:'12 nhân sự Agent Intelligence Center'});
   assert.equal(await team.count(),1);
   assert.equal(await team.getAttribute('href'),'./intelligence.html');
   for(const width of [320,390,768,1366]){
     await homePage.setViewportSize({width,height:844});
     const sizes=await homePage.locator('.dashboard-quick-links .dashboard-shortcut').evaluateAll(els=>els.map(e=>{const r=e.getBoundingClientRect();return {top:r.top,h:r.height,w:r.width,left:r.left,right:r.right}}));
     assert.equal(sizes.length,2);
     assert.ok(sizes.every(s=>s.h>=44&&s.w>0&&s.left>=-1&&s.right<=width+1),'quick links outside viewport '+JSON.stringify(sizes));
     assert.ok(Math.abs(sizes[0].top-sizes[1].top)<=1&&Math.abs(sizes[0].h-sizes[1].h)<=1&&Math.abs(sizes[0].w-sizes[1].w)<=1,'unaligned shortcuts '+JSON.stringify(sizes));
   }
   await homePage.setViewportSize({width:390,height:844});
   await shortcut.click();
   await homePage.waitForURL('**/graphify.html');
   await homePage.getByRole('heading',{name:'Bản đồ mã nguồn',exact:true}).waitFor();
   await homePage.goto(origin+'/cloud.html');
   const cloudCard=homePage.locator('.cloud-graphify-card');
   assert.equal(await cloudCard.count(),1);
   assert.equal(await cloudCard.getAttribute('href'),'./graphify.html');
   assert.equal(await homePage.locator('.cloud-graphify-entry.desktop-download-banner').count(),0);
 }finally{await home.close()}
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.ok(calls.every(x=>JSON.stringify(x)==='{"action":"graphify_snapshot"}'));console.log('Graphify browser PASS: owner gate, graph search, dependency context, source link, mobile widths, error and revoked session')
}finally{await browser?.close();await new Promise(r=>server.close(r))}
