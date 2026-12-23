/** Real WebGL smoke in a headless software renderer. No physical-device FPS claim. */
import assert from 'node:assert/strict';
import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {resolve,extname,sep,dirname} from 'node:path';import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
const {chromium}=await import(process.env.OFFICE_PLAYWRIGHT_MODULE||'playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
// Exercise the deployed policy: GLTFLoader fetches decoded binary blob URLs.
const deployment=JSON.parse(await readFile(resolve(root,'../vercel.json'),'utf8'));
const csp=deployment.headers.find(rule=>rule.source==='/(.*)').headers.find(header=>header.key==='Content-Security-Policy').value;
// Substitute only the HTTP response for app.mjs; never modify the pinned file on disk.
const candidate=process.env.OFFICE_3D_CANDIDATE_PATH?await readFile(resolve(process.env.OFFICE_3D_CANDIDATE_PATH)):null;
if(candidate)console.log('UNACCEPTED_3D_CANDIDATE '+JSON.stringify({bytes:candidate.length,sha256:createHash('sha256').update(candidate).digest('hex')}));
let readHarnessFixture;
const assetTrace=[];
const server=createServer(async(req,res)=>{try{const pathname=new URL(req.url,'http://localhost').pathname;
 if(/^\/(characters|room|details|textures)\//.test(pathname)){const entry={pathname,start:performance.now(),end:null};assetTrace.push(entry);res.once('finish',()=>{entry.end=performance.now()});}
 if(pathname==='/api/cloud'&&req.method==='POST'&&readHarnessFixture){
  let body='';for await(const chunk of req){body+=chunk;if(body.length>512)throw Error('Unexpected fixture request size');}
  const snapshot=readHarnessFixture(JSON.parse(body));
  res.writeHead(200,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify(snapshot));return;
 }
 const file=resolve(root,'.'+(pathname==='/'?'/index.html':pathname));if(!file.startsWith(root+sep))throw Error();const data=candidate&&pathname==='/app.mjs'?candidate:await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp','.glb':'model/gltf-binary'}[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
server.prependListener('request',(_req,res)=>res.setHeader('Content-Security-Policy',csp));
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;let browser;
try{
 const args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'];
 browser=await chromium.launch(process.env.OFFICE_BROWSER_PATH?{executablePath:process.env.OFFICE_BROWSER_PATH,headless:true,args:[...args,'--no-sandbox']}:{channel:'msedge',headless:true,args});
 const page=await browser.newPage({viewport:{width:1024,height:700},deviceScaleFactor:1});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(origin+'/#office',{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>document.getElementById('viewport').dataset.graphics!==undefined||document.getElementById('status').dataset.state==='error',{},{timeout:90000});
 const graphics=await page.locator('#viewport').getAttribute('data-graphics');
 if(graphics==='unavailable'){
  assert.notEqual(process.env.OFFICE_REQUIRE_WEBGL,'1','CI must exercise real WebGL');
  await page.locator('#writing-tab').click();await page.locator('#writing-panel').waitFor({state:'visible'});assert.deepEqual(errors,[]);console.log('REAL_3D_SMOKE SKIPPED: runner has no WebGL; editor fallback passed');
 }else{
  assert.equal(graphics,'webgl');
  await page.waitForFunction(()=>['ready','error'].includes(document.getElementById('status').dataset.state),{},{timeout:180000});
  assert.equal(await page.locator('#status').getAttribute('data-state'),'ready');
  assert.equal(await page.locator('#viewport').getAttribute('data-agents'),'12');
  if(!candidate){
   // Exact pinned path: model and tailoring download must overlap rather than
   // waiting for geometry, texture decode and GLTF parsing before requesting details.
   const roster=JSON.parse(await readFile(resolve(root,'agents.json'),'utf8'));
   assert.equal(roster.agents.length,12);
   for(const agent of roster.agents){
    const bin='/'+agent.asset.replace(/\.gltf\.zst$/,'.bin.zst');
    const geometry=assetTrace.filter(x=>x.pathname===bin);
    const tailoring=assetTrace.filter(x=>x.pathname==='/details/'+agent.id+'.glb');
    assert.equal(geometry.length,1,agent.id+' binary fetched once');
    assert.equal(tailoring.length,1,agent.id+' tailoring fetched once');
    assert.ok(tailoring[0].start<=geometry[0].end,agent.id+' tailoring started before geometry response finished');
   }
   assert.equal(await page.locator('#agents [data-tailoring=error]').count(),0);
   console.log('PARALLEL_3D_ASSETS PASS: 12 model and detail request pairs overlap; no repeated binary requests');
  }
  await page.waitForFunction(()=>window.officeDiagnostics?.().renderedFrames>0,{},{timeout:30000});
  assert.deepEqual(await page.locator('.studio-dock button').evaluateAll(nodes=>nodes.map(n=>n.id)),['light','team-toggle']);
  assert.equal(await page.locator('.studio-dock details,#reset,#face-view,#motion-toggle,#quality,#natural-toggle,#mobile-team-open').count(),0);
  if(!candidate){
   await page.locator('#team-toggle').click();
   await page.locator('#agents [data-id=iris]').click();
   await page.getByRole('combobox',{name:'Thành viên trao đổi'}).selectOption('kai');
   await page.getByRole('button',{name:'Mô phỏng trao đổi',exact:true}).click();
   await page.waitForFunction(()=>window.officeSocialDiagnostics()?.phase==='approach');
   const first=await page.evaluate(()=>window.officeSocialDiagnostics());
   await page.waitForFunction(start=>{const s=window.officeSocialDiagnostics();return s?.actualPosition&&Math.hypot(s.actualPosition[0]-start[0],s.actualPosition[2]-start[2])>.18},first.actualPosition,{timeout:30000});
   const moving=await page.evaluate(()=>window.officeSocialDiagnostics());
   assert.ok(Math.hypot(moving.actualPosition[0]-moving.position.x,moving.actualPosition[2]-moving.position.z)<.35);
   assert.ok((await page.evaluate(()=>window.officeSurfaceDiagnostics())).every(a=>a.meshes.every(m=>m.finite)));
   await page.getByRole('button',{name:'Dừng trao đổi',exact:true}).click();
   assert.equal(await page.evaluate(()=>window.officeSocialDiagnostics()),null);
   await page.locator('#team-close').click();
   console.log('OFFICE_SOCIAL_WALK PASS: real rig moves along checked room path, finite bones and explicit stop');
  }
  // Real renderer + mocked authenticated summary; no real user or provider access.
  let summaryRequests=0;
  const empty={total:0,reserved:0,completed:0,failed:0,paused:0,review:0,waiting_approval:0,approved:0,rejected:0,revision_requested:0};
  const counts={...empty,total:2,reserved:1,completed:1,waiting_approval:1};
  await page.route('**/api/cloud',async route=>{summaryRequests++;assert.deepEqual(route.request().postDataJSON(),{action:'ai_account_overview'});await route.fulfill({contentType:'application/json',body:JSON.stringify({schema:'office.command-summary.v1',scope:'saved_v1_tasks',as_of:1796300000,totals:counts,roles:['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'].map((role,i)=>({role,...(i?empty:counts)}))})})});
  assert.equal(summaryRequests,0);await page.locator('#team-toggle').click();
  await page.locator('#office-task-refresh').click();
  await page.locator('#agents [data-id="atlas"] .cloud-role-status').waitFor({state:'visible'});
  assert.equal(await page.locator('#agents [data-id="atlas"]').getAttribute('data-cloud-task-state'),'attention');
  assert.equal(await page.locator('#agents .cloud-role-status').count(),12);
  await page.locator('#agents [data-id="atlas"]').click();
  assert.match(await page.locator('#office-task-detail').innerText(),/Chờ duyệt: 1/);
  await page.locator('#team-close').click();
  await page.waitForFunction(()=>document.querySelectorAll('#agents .cloud-role-status').length===0);
  assert.equal(summaryRequests,1);
  console.log('OFFICE_TASK_SNAPSHOT PASS: real renderer roles, explicit fixture refresh, selected detail, clear on close');
  let runtimeState='writing',runtimeReads=0;
  const trigger=async type=>page.evaluate(type=>{const channel=new BroadcastChannel('office-harness');channel.postMessage({type});channel.close()},type);
  const readMotion=()=>page.evaluate(()=>window.officeBehaviorDiagnostics().agents.find(a=>a.id==='sofia'));
  await page.unroute('**/api/cloud');
  // Keep checkpoint reads on the loopback server. Playwright interception
  // uses extra browser/driver messages while software WebGL is busy.
  readHarnessFixture=body=>{
   assert.deepEqual(body,{action:'ai_account_harness_overview'});
   runtimeReads++;
   const as_of=Math.floor(Date.now()/1000),t={agent_id:'sofia',state:runtimeState,timestamp:as_of,task_id:'fixture',workflow_id:'fixture',goal:'Synthetic browser fixture'};
   if(runtimeState==='expired'){t.state='writing';t.timestamp-=241;}
   return {schema:'office.harness-overview.v1',as_of,tasks:[t]};
  };
  await page.locator('#team-toggle').click();
  // Select before reading: scrolling the drawer and moving the WebGL
  // camera no longer delay the first badge check until a polling cycle.
  const sofia=page.locator('#agents [data-id=sofia]');
  await sofia.click();
  assert.equal(await sofia.getAttribute('aria-pressed'),'true');
  const checkpoint=page.waitForResponse(response=>response.ok()&&response.url()===origin+'/api/cloud'&&
   response.request().postDataJSON()?.action==='ai_account_harness_overview');
  await page.getByRole('button',{name:'Đọc trạng thái',exact:true}).click();
  await checkpoint;
  const writing=sofia.locator('.harness-role-status').filter({hasText:'Đang tạo bản nháp'});
  try{
   await writing.waitFor({state:'visible'});
   await page.locator('#natural-status').filter({hasText:'Đang tạo bản nháp · theo checkpoint D1'}).waitFor({state:'attached'});
  }catch(error){
   const status=await page.locator('[aria-label="Unified Harness"] [role="status"]').textContent();
   const badge=await sofia.locator('.harness-role-status').allTextContents();
   throw new Error('Writing checkpoint failed to render: '+JSON.stringify({runtimeReads,status,badge}),{cause:error});
  }
  await page.waitForFunction(()=>window.officeBehaviorDiagnostics().agents.find(a=>a.id==='sofia')?.motion.active);
  const live=await readMotion();assert.equal(live.motion.source,'checkpoint');
  const reports=page.getByRole('region',{name:'Trao đổi và báo cáo'});
  await reports.locator('summary').filter({hasText:'Báo cáo checkpoint đã đọc (1)'}).waitFor();
  await reports.locator('summary').click();
  assert.match(await reports.locator('ol').innerText(),/Synthetic browser fixture/);
  assert.match(await reports.locator('ol').innerText(),/Đang tạo bản nháp/);
  await reports.locator('summary').click();

  await page.waitForFunction(start=>window.officeBehaviorDiagnostics().agents.find(a=>a.id==='sofia').clipTime!==start,live.clipTime);
  await page.locator('#team-close').click();
  assert.equal((await readMotion()).motion.active,true,'Scene remains visible even with the details drawer closed');
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.waitForFunction(()=>window.officeBehaviorDiagnostics().reducedMotion);
  const still=await readMotion();await page.waitForTimeout(300);assert.equal((await readMotion()).clipTime,still.clipTime);
  await page.emulateMedia({reducedMotion:'no-preference'});
  runtimeState='waiting_approval';await trigger('changed');
  await page.waitForFunction(()=>window.officeBehaviorDiagnostics().agents.find(a=>a.id==='sofia')?.motion.active===false);
  assert.match((await readMotion()).motion.label,/Chờ xác nhận/);
  runtimeState='expired';await trigger('execution-requested');
  await page.waitForFunction(()=>window.officeBehaviorDiagnostics().agents.find(a=>a.id==='sofia')?.motion.source==='stale');
  assert.equal((await readMotion()).motion.active,false);
  runtimeState='completed';await trigger('changed');
  await page.waitForFunction(()=>window.officeBehaviorDiagnostics().agents.find(a=>a.id==='sofia')?.motion.label.startsWith('Đã ghi nhận kết quả'));
  await page.locator('#writing-tab').click();
  await page.locator('#writing-panel').waitFor({state:'visible'});
  await page.locator('#office-panel').waitFor({state:'hidden'});
  await page.waitForFunction(()=>window.officeBehaviorDiagnostics().agents.find(a=>a.id==='sofia')?.motion.source==='ambient');
  // Count new browser requests only after the route transition, not a request already
  // issued while visible whose interception callback runs during navigation.
  let hiddenReads=0;
  const observeHidden=req=>{if(req.url().endsWith('/api/cloud'))hiddenReads++};
  page.on('request',observeHidden);
  await trigger('execution-requested');
  await page.waitForTimeout(300);
  page.off('request',observeHidden);
  assert.equal(hiddenReads,0,'Hidden office does not start checkpoint requests');
  assert.equal((await readMotion()).motion.source,'ambient');
  await page.locator('#office-tab').click();
  console.log('OFFICE_CHECKPOINT_MOTION PASS: actual GLTF clip time, confirmed runtime, expiry, reduced motion and no hidden reads');

  const background=()=>page.locator('#viewport').evaluate(el=>getComputedStyle(el).backgroundImage);
  async function checkPalette(width, height, expected) {
   await page.setViewportSize({width,height});
   const dock=await page.locator('.studio-dock').boundingBox();const team=await page.locator('#team-toggle').boundingBox();
   assert.ok(dock&&team&&team.width>=44&&team.height>=44&&dock.x>=0&&dock.x+dock.width<=width+1);
   const day=await background();
   assert.match(day,/radial-gradient/,`${width}px day blush must be a gradient`);
   assert.match(day,/rgba\(217, 152, 180, [^)]+\)/,`${width}px day blush`);
   assert.ok(day.includes(expected.dayBase),`${width}px day navy: ${day}`);
   await page.locator('#light').click();
   assert.equal(await page.locator('.stage').getAttribute('data-night'),'true');
   const night=await background();
   assert.match(night,/rgba\(185, 122, 157, [^)]+\)/,`${width}px night blush`);
   assert.ok(night.includes(expected.nightBase),`${width}px night navy: ${night}`);
   assert.notEqual(day,night);
   await page.locator('#light').click();
   assert.equal(await background(),day,`${width}px restores the day palette`);
  }
  await checkPalette(1024,700,{dayBase:'rgb(36, 55, 79)',nightBase:'rgb(18, 30, 50)'});
  await checkPalette(390,844,{dayBase:'rgb(44, 70, 95)',nightBase:'rgb(30, 50, 75)'});
  await page.setViewportSize({width:1024,height:700});
  console.log('SCENE_BACKGROUND PASS: desktop and mobile blush/navy day and night palettes');
  const before=await page.evaluate(()=>window.officeDiagnostics());const surfaces=await page.evaluate(()=>window.officeSurfaceDiagnostics());
  assert.equal(surfaces.length,12);assert.ok(surfaces.every(s=>s.meshes.length>0&&s.meshes.every(m=>m.finite)));
  await page.locator('#writing-tab').click();await page.locator('#writing-panel').waitFor({state:'visible'});await page.waitForTimeout(500);
  const stopped=await page.evaluate(()=>window.officeDiagnostics().renderedFrames);await page.waitForTimeout(700);assert.equal(await page.evaluate(()=>window.officeDiagnostics().renderedFrames),stopped);
  await page.locator('#office-tab').click();await page.waitForFunction(n=>window.officeDiagnostics().renderedFrames>n,stopped,{timeout:30000});
  assert.deepEqual(errors,[]);console.log('REAL_3D_SMOKE PASS '+JSON.stringify({roomReadyMs:before.roomReadyMs,allAgentsReadyMs:before.allAgentsReadyMs,drawCalls:before.drawCalls,triangles:before.triangles,hiddenRenderedFrames:0,agents:surfaces.length,gpu:'headless software; not physical GPU'}));
 }
}finally{await browser?.close();await new Promise(r=>server.close(r))}
