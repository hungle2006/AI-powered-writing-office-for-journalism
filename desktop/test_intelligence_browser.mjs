import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,dirname,extname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
import {chromium,webkit} from 'playwright-core';
const base=resolve(dirname(fileURLToPath(import.meta.url)),'..'),root=resolve(base,'web/vercel-office/public');
const profiles=JSON.parse(execFileSync('python',['-c','import json; from agent_workspaces import profiles; print(json.dumps(profiles()))'],{env:{...process.env,PYTHONPATH:resolve(base,'web/vercel-office')},encoding:'utf8'}));
const tasks=[{agent_id:'leo',workflow_id:'fixture-only',task_id:'stats',kind:'tool',tool:'statistics',state:'completed',version:2,goal:'<img src=x onerror=alert(1)>',usage:{prompt_tokens:0,completion_tokens:0,total_tokens:0}}, {agent_id:'sofia',workflow_id:'fixture-only',task_id:'search',kind:'model',model:'fixture-model',state:'retryable_error',version:3,goal:'Search fixture',error_code:'outcome_unknown'}];
for(let i=1;i<=8;i++) tasks.push({agent_id:'atlas',workflow_id:'fixture-only',task_id:'atlas-'+i,state:i%2?'queued':'waiting_approval',kind:'tool',tool:'native-search',version:i,timestamp:1797264000,goal:'Công việc Atlas '+i});
const snapshot={owner_id:'11111111-1111-1111-1111-111111111111',schema:'office.agent-intelligence.v1',as_of:1797264000,profiles,tasks,tools:profiles.flatMap(p=>p.tool_permissions.map(tool_id=>({tool_id,available:true})))};
for(const tool of snapshot.tools)tool.roles=profiles.filter(p=>p.tool_permissions.includes(tool.tool_id)).map(p=>p.agent_id);
let mode='anonymous',journalMode='ok',releaseOverview;const calls=[],errors=[],external=[];
const server=createServer(async(req,res)=>{try{
 if(req.url==='/api/cloud'){let body='';for await(const c of req)body+=c;calls.push(JSON.parse(body));res.setHeader('Content-Type','application/json');if(mode==='anonymous'){res.writeHead(401);return res.end('{"error":"Cần đăng nhập"}')}if(mode==='error'){res.writeHead(503);return res.end('{"error":"D1 unavailable"}')}const action=calls.at(-1).action;if(mode==='delayed')await new Promise(resolve=>{releaseOverview=resolve});if(action==='ai_account_harness_list')return res.end(JSON.stringify({workflows:[{workflow_id:'fixture-only',goal:'Communication fixture'}]}));
 if(action==='ai_account_harness_sessions')return res.end(JSON.stringify({workflow_id:'fixture-only',workflow_version:1,sessions:[{agent_id:'leo',session_id:'derived-session',tasks:[{task_id:'stats',version:2,state:'completed'}]}],inbox:[]}));
 if(action==='ai_account_harness_events'){
  if(journalMode==='error'){res.writeHead(503);return res.end('{"error":"Nhật ký gián đoạn"}');}
  return res.end(JSON.stringify({schema:'office.runtime-events.v1',
   events:journalMode==='empty'?[]:Array.from({length:14},(_,i)=>({kind:i===0?'evidence.missing':'task.completed',
    timestamp:1797300000-i,task_id:i===0?'<img src=x>':'event-step-'+(i+1),
    payload:{agent_id:'leo',version:2,state:'completed'}})),
   automation:{next_action:'finish',execution:false}}));
 }
 if(action==='ai_account_harness_delegate'){const d=calls.at(-1);assert.equal(d.sender,'leo');assert.equal(d.receiver,'kai');assert.equal(d.tool,'knowledge');assert.equal(d.consent,true);assert.deepEqual(d.parameters,{query:'sample'});return res.end(JSON.stringify({receipt:{task_id:'delegated-fixture'}}));}
 if(action==='ai_account_harness_experience_preview')return res.end(JSON.stringify({record:{schema:'office.experience.v1',status:'replay_validated'},record_sha256:'a'.repeat(64),memory_id:'fixture'}));if(action==='ai_account_harness_experience_save')return res.end(JSON.stringify({saved:true,memory_id:'fixture'}));return res.end(JSON.stringify(snapshot))}
 const path=resolve(root,'.'+new URL(req.url,'http://localhost').pathname);if(!path.startsWith(root+sep))throw Error('path');res.setHeader('Content-Type',{'.html':'text/html','.css':'text/css','.mjs':'text/javascript'}[extname(path)]||'application/octet-stream');res.end(await readFile(path));
 }catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;
let browser;try{
 browser=process.env.OFFICE_CHROMIUM_PATH?await chromium.launch({headless:true,executablePath:process.env.OFFICE_CHROMIUM_PATH,args:['--no-sandbox']}):await webkit.launch({headless:true});
 const page=await browser.newPage({viewport:{width:1366,height:900}});page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',route=>{if(!route.request().url().startsWith(origin+'/')){external.push(route.request().url());return route.abort()}return route.continue()});
 await page.goto(origin+'/intelligence.html');await page.locator('#auth').waitFor({state:'visible'});assert.equal(await page.locator('#workspace').isVisible(),false);
 assert.deepEqual(await page.locator('.nav-dock a').evaluateAll(els=>els.map(e=>e.getAttribute('href'))),['./intelligence.html','./harness.html','./agent.html','./graphify.html','./cloud.html']);
 assert.equal(await page.locator('.nav-dock a[aria-current=page]').textContent(),'Điều phối');
 assert.equal(await page.locator('.brand').getAttribute('href'),'./index.html#dashboard');
 for(const width of [320,390,768,1024,1366]){
  await page.setViewportSize({width,height:900});
  const nav=await page.locator('.topbar-inner').evaluate(el=>{
   const r=el.getBoundingClientRect(),hero=document.querySelector('.hero').getBoundingClientRect();
   return {left:r.left,right:r.right,heroLeft:hero.left,heroRight:hero.right,radius:parseFloat(getComputedStyle(el).borderTopLeftRadius),
    links:[...el.querySelectorAll('.nav-dock a')].map(a=>{const b=a.getBoundingClientRect();return {left:b.left,right:b.right,height:b.height,icons:a.querySelectorAll('svg').length};})};
  });
  assert.ok(Math.abs(nav.left-nav.heroLeft)<=1&&Math.abs(nav.right-nav.heroRight)<=1,'dock aligns with EVA hero');
  assert.ok(nav.radius>=26&&nav.links.every(a=>a.left>=nav.left&&a.right<=nav.right&&a.height>=44&&a.icons===1),'accessible responsive navigation at '+width);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'no horizontal overflow at '+width);
 }
 await page.setViewportSize({width:1366,height:900});
 mode='ok';await page.locator('#refresh').click();await page.locator('#workspace').waitFor({state:'visible'});
 const eva=page.locator('#overview-noa');
 await eva.locator('xpath=..').scrollIntoViewIfNeeded();
 await page.waitForFunction(()=>document.getElementById('overview-noa')?.dataset.noa==='ready',{},{timeout:15000});
 assert.equal(await page.locator('.hero-mark').count(),0);
 assert.ok(await eva.evaluate(el=>el.width>0&&el.height>0&&getComputedStyle(el).display==='block'));
 assert.ok(await page.locator('.hero').evaluate(el=>parseFloat(getComputedStyle(el).borderTopLeftRadius)>=32));
 await page.mouse.move(10,100);
 await page.waitForFunction(()=>Number(document.getElementById('overview-noa').dataset.noaYaw)<-.25);
 await page.mouse.move(1350,100);
 await page.waitForFunction(()=>Number(document.getElementById('overview-noa').dataset.noaYaw)>.15);
 assert.equal(await page.locator('#roster button').count(),12);
 const scrollUI=await page.evaluate(()=>({width:getComputedStyle(document.documentElement).scrollbarWidth,viewport:innerWidth,client:document.documentElement.clientWidth,hero:document.querySelector('.hero').getBoundingClientRect().height}));
 assert.equal(scrollUI.width,'none','page scrollbar hidden');
 assert.equal(scrollUI.client,scrollUI.viewport,'no scrollbar gutter');
 assert.ok(scrollUI.hero<=230,'compact desktop hero');
 await page.evaluate(()=>window.scrollTo(0,0));
 await page.mouse.move(600,450);
 await page.mouse.wheel(0,650);
 await page.waitForFunction(()=>window.scrollY>0);
 await page.evaluate(()=>window.scrollTo(0,0));
 await page.waitForFunction(()=>window.scrollY===0);
 assert.equal(await page.locator('#tasks article').count(),6);
 const polish=await page.evaluate(()=>{
   const read=el=>{const s=getComputedStyle(el);return {fill:s.backgroundColor,radius:s.borderRadius,shadow:s.boxShadow,left:s.borderLeftWidth}};
   const chosen=document.querySelector('.roster-button[aria-pressed=true]');
   return {kickers:document.querySelectorAll('.hero .eyebrow,.agent-heading .eyebrow').length,
     selected:read(chosen),body:getComputedStyle(document.body).backgroundImage,
     nested:[...document.querySelectorAll('#tasks article.task,#profile > details.foldout')].map(read)};
 });
 assert.equal(polish.kickers,0);assert.equal(polish.selected.shadow,'none');
 assert.doesNotMatch(polish.body,/radial-gradient/);
 assert.ok(polish.nested.length>=8&&polish.nested.every(s=>s.fill==='rgba(0, 0, 0, 0)'&&s.radius==='0px'&&s.left==='0px'),'flat task and profile disclosures');
 await page.locator('#next-task').click(); assert.equal(await page.locator('#tasks article').count(),2);
 assert.match(await page.locator('#tasks summary').first().innerText(),/Công việc Atlas 7/);
 assert.match(await page.locator('#tasks summary').first().innerText(),/Bước atlas-7/);
 assert.equal(await page.locator('#next-task').isDisabled(),true);
 await page.locator('#tasks summary').first().click();
 await page.locator('#tasks summary').first().click();
 assert.equal(await page.locator('#task-page').innerText(),'Trang 2/2');
 assert.equal(await page.locator('#tasks article').count(),2);
 await page.locator('#task-search').fill('cong viec atlas 2');
 assert.equal(await page.locator('#tasks article').count(),1);
 assert.match(await page.locator('#tasks summary').first().innerText(),/Công việc Atlas 2/);
 assert.equal(await page.locator('#task-pages').isVisible(),false);
 await page.locator('#task-search').fill('');
 await page.locator('#roster button').filter({hasText:'Leo'}).click();
 assert.equal(await page.locator('#tasks article').count(),1);
 assert.match(await page.locator('#tasks summary').innerText(),/0 token/);
 assert.equal(await page.locator('#tasks img').count(),0);
 const task=page.locator('#tasks details');
 assert.equal(await task.evaluate(e=>e.open),false);
 assert.equal(await page.locator('.task-facts').isVisible(),false);
 await task.locator('summary').focus();await page.keyboard.press('Enter');
 assert.match(await page.locator('.task-facts').innerText(),/fixture-only/);
 assert.match(await page.locator('.usage-facts').innerText(),/Tổng token\s+0/);
 assert.doesNotMatch(await page.locator('.task-facts').innerText(),/Model/);
 assert.equal(await page.locator('.model-source-note').count(),0);

 await page.getByRole('button',{name:'Đề xuất kinh nghiệm từ checkpoint'}).click();await page.locator('#experience-preview').filter({hasText:'office.experience.v1'}).waitFor();assert.equal(await page.locator('#experience-save').isEnabled(),false);assert.equal(calls.filter(c=>c.action==='ai_account_harness_experience_save').length,0);await page.locator('#experience-consent').check();await page.locator('#experience-save').click();await page.locator('#experience-status').filter({hasText:'Đã lưu'}).waitFor();assert.equal(calls.at(-1).record_sha256,'a'.repeat(64));assert.equal(calls.at(-1).consent,true);
 await page.locator('#state').selectOption('retryable_error');assert.equal(await page.locator('#tasks article').count(),0);await page.locator('#roster button').filter({hasText:'Sofia'}).click();
 assert.equal(await page.locator('.task-error').isVisible(),false);
 await page.locator('#tasks summary').click();assert.match(await page.locator('.task-error').innerText(),/outcome_unknown/);
 assert.match(await page.locator('.usage-facts').innerText(),/Chưa ghi nhận/);
 assert.match(await page.locator('.task-facts').innerText(),/Model trong bản ghi\s+fixture-model/);
 assert.match(await page.locator('.model-source-note').innerText(),/cấu hình hoặc kết quả đã lưu.*không xác nhận AI đã chạy/i);
 await page.locator('#filter').fill('iris');assert.equal(await page.locator('#roster button').count(),1);await page.locator('#filter').fill('');
 for(const width of [1366,1024,768,390,320]){
   await page.setViewportSize({width,height:844});
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true,'Intelligence overflow at '+width);
   if(width>870) await page.locator('#roster button').filter({hasText:'Iris'}).click();
   else await page.locator('#agent-select').selectOption('iris');
   assert.equal(await page.locator('#agent-name').innerText(),'Iris');
   if(width<=870){
     await page.locator('#agent-select').selectOption('sofia');
     await page.locator('#tasks summary').click();
     assert.equal(await page.locator('.task-error').isVisible(),true);
     assert.equal(await page.locator('.model-source-note').isVisible(),true);
     assert.match(await page.locator('#tasks summary').innerText(),/Cần kiểm tra trước khi chạy mới/);
     assert.equal(await page.locator('#state').evaluate(select=>select.selectedOptions[0].text),'Cần kiểm tra');
     if(width<=420){
       const identity=await page.locator('.agent-heading').boundingBox();
       const action=await page.locator('.profile-head .button').boundingBox();
       assert(action.y>=identity.y+identity.height && action.height>=44,'Mobile Harness action must sit below the identity');
     }
     assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true,'Expanded task overflow at '+width);
   }
 }
 await page.setViewportSize({width:1366,height:900});await page.locator('#roster button').filter({hasText:'Leo'}).click();
 await page.locator('#cm-open').click();await page.locator('#cm-workflow').selectOption('fixture-only');await page.locator('#cm-read').click();
 await page.locator('#cm-status').filter({hasText:'Đã đọc 1 phiên'}).waitFor();
 await page.getByText('Sự kiện và đề xuất xử lý',{exact:true}).click();
 const events=page.locator('#cm-events li');
 const eventReads=calls.filter(c=>c.action==='ai_account_harness_events').length;
 assert.equal(await events.count(),6);
 assert.match(await events.first().innerText(),/Thiếu bằng chứng.*<img src=x>/s);
 assert.equal(await page.locator('#cm-events img').count(),0);
 assert.equal(await events.first().locator('pre').isVisible(),false);
 await events.first().locator('summary').click();
 assert.match(await events.first().locator('pre').innerText(),/evidence.missing/);
 await page.locator('#cm-event-next').click();
 assert.equal(await events.count(),6);
 assert.match(await events.first().innerText(),/event-step-7/);
 await page.locator('#cm-event-next').click();
 assert.equal(await events.count(),2);
 assert.match(await events.first().innerText(),/event-step-13/);
 assert.equal(await page.locator('#cm-event-page').innerText(),'Trang 3/3');
 assert.equal(await page.locator('#cm-event-prev').evaluate(el=>el===document.activeElement),true);
 assert.equal(calls.filter(c=>c.action==='ai_account_harness_events').length,eventReads);
 await page.locator('#cm-workflow').selectOption('');
 assert.equal(await events.count(),0);
 await page.locator('#cm-workflow').selectOption('fixture-only');await page.locator('#cm-read').click();
 await page.locator('#cm-status').filter({hasText:'Đã đọc 1 phiên'}).waitFor();
 assert.equal(await page.locator('#cm-event-page').innerText(),'Trang 1/3');
 assert.equal(await events.count(),6);
 await page.getByText('Phân công một bước công cụ',{exact:true}).click();
 await page.locator('#dg-source').selectOption('stats');await page.locator('#dg-receiver').selectOption('kai');await page.locator('#dg-tool').selectOption('knowledge');
 await page.locator('#dg-parameters').fill('{"query":"sample"}');await page.locator('#dg-reason').fill('Inspect checkpoint');assert.equal(await page.locator('#dg-save').isEnabled(),false);
 await page.locator('#dg-consent').check();await page.locator('#dg-reason').fill('Inspect selected checkpoint');assert.equal(await page.locator('#dg-consent').isChecked(),false);
 await page.locator('#dg-consent').check();await page.locator('#dg-save').click();await page.locator('#cm-status').filter({hasText:'Đã thêm bước delegated-fixture'}).waitFor();
 assert.equal(calls.filter(c=>c.action==='ai_account_harness_delegate').length,1);
 for(const width of [390,320]){await page.setViewportSize({width,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true,'Communication overflow at '+width);}
 journalMode='empty';await page.locator('#cm-read').click();
 await page.locator('#cm-event-status').filter({hasText:'Chưa có sự kiện'}).waitFor();
 assert.equal(await events.count(),0);assert.equal(await page.locator('#cm-event-pages').isVisible(),false);
 journalMode='error';await page.locator('#cm-read').click();
 await page.locator('#cm-event-status').filter({hasText:'Nhật ký gián đoạn'}).waitFor();
 await page.locator('#cm-status').filter({hasText:'Đã đọc 1 phiên'}).waitFor();
 assert.equal(await events.count(),0);
 mode='error';await page.locator('#refresh').click();await page.locator('#status').filter({hasText:'D1 unavailable'}).waitFor();assert.equal(await page.locator('#workspace').isVisible(),false);
 mode='anonymous';await page.locator('#refresh').click();await page.locator('#auth').waitFor({state:'visible'});assert.equal(await page.locator('#tasks article').count(),0);
 mode='delayed';
 await page.locator('#refresh').click();
 await page.waitForFunction(()=>document.getElementById('refresh').disabled);
 await page.evaluate(()=>window.dispatchEvent(new PageTransitionEvent('pagehide')));
 const staleResponse=page.waitForResponse(r=>r.url().endsWith('/api/cloud'));
 for(let i=0;i<40&&!releaseOverview;i++) await new Promise(r=>setTimeout(r,25));
 assert.equal(typeof releaseOverview,'function');
 mode='ok';releaseOverview();await (await staleResponse).finished();
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 assert.equal(await page.locator('#workspace').isVisible(),false);
 await page.evaluate(()=>window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true})));
 await page.locator('#workspace').waitFor({state:'visible'});
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert(calls.every(c=>['ai_account_harness_intelligence','ai_account_harness_experience_preview','ai_account_harness_experience_save','ai_account_harness_list','ai_account_harness_sessions','ai_account_harness_events','ai_account_harness_delegate'].includes(c.action)));console.log('Agent workspace browser fixture passed: auth, 12 profiles, scoped tasks, pagination, keyboard detail, literal text, zero vs unknown usage, responsive filters, consent, failure clearing; no live acceptance.');
}finally{await browser?.close();await new Promise(r=>server.close(r));}
