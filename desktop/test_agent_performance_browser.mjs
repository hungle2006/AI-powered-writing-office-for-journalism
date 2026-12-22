// Synthetic owner-scoped reads only: no production, providers, or mutation.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,extname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {performance} from 'node:perf_hooks';
import {chromium} from 'playwright-core';

const candidateRoot=fileURLToPath(new URL('../web/vercel-office/public',import.meta.url));
const owner='11111111-1111-4111-8111-111111111111',pid='22222222-2222-4222-8222-222222222222',wid='33333333-3333-4333-8333-333333333333';
const roles=['atlas','sofia','leo','oliver','mia','noah','eva','emma','kai','luna','hugo','iris'];
const totals={total:0,reserved:0,completed:0,failed:0,paused:0,review:0,waiting_approval:0,approved:0,rejected:0,revision_requested:0};
const project={id:pid,topic:'Fixture project',revision:1,sources:[]};
const workflow={workflow_id:wid,project_id:pid,project_revision:1,goal:'Fixture workflow',version:1,state:'completed',control:'completed',priority:0,progress:{completed:0,total:0},nodes:[],events:[]};
const responses={
 status:{user:{id:owner}},
 ai_account_status:{freeOnly:true,enabled:false},
 ai_account_overview:{schema:'office.command-summary.v1',scope:'saved_v1_tasks',as_of:1796300000,totals,roles:roles.map(role=>({role,...totals}))},
 ai_account_history:{tasks:[]},agent_list:{tasks:[]},
 ai_account_decision_status:{},ai_account_workflow_list:{enabled:false,owner_id:owner,workflows:[]},
 ai_account_harness_catalog:{enabled:true,roles:[],tools:[]},
 list:{projects:[project]},get:{project},
 ai_account_harness_list:{workflows:[workflow]},ai_account_harness_get:{workflow},
 ai_account_harness_memory_list:{memories:[]},
};
const mime={'.html':'text/html; charset=utf-8','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.json':'application/json','.webp':'image/webp'};
const RTT=120, delay=ms=>new Promise(r=>setTimeout(r,ms));
async function fixture(root){
 const calls=[],modules=[];
 const server=createServer(async(req,res)=>{
  try{
   const path=new URL(req.url,'http://127.0.0.1').pathname;
   if(path==='/api/cloud'){
    let raw='';for await(const chunk of req)raw+=chunk;
    const {action}=JSON.parse(raw),call={action,start:performance.now()};calls.push(call);
    await delay(RTT);call.end=performance.now();
    if(!Object.hasOwn(responses,action)){res.writeHead(422,{'Content-Type':'application/json'});return res.end('{}')}
    res.writeHead(200,{'Content-Type':'application/json'});return res.end(JSON.stringify(responses[action]));
   }
   const file=resolve(root,'.'+path);
   if(!file.startsWith(resolve(root)+sep))throw Error('invalid path');
   const b=await readFile(file);
   if(extname(file)==='.mjs')modules.push({url:req.url,bytes:b.length});
   res.writeHead(200,{'Content-Type':mime[extname(file)]??'application/octet-stream'});res.end(b);
  }catch{res.writeHead(404).end()}
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 return {server,origin:'http://127.0.0.1:'+server.address().port,calls,modules};
}
const elapsed=calls=>Math.round(Math.max(...calls.map(c=>c.end))-Math.min(...calls.map(c=>c.start)));
async function sample(browser,root,optimized){
 const f=await fixture(root),context=await browser.newContext({viewport:{width:1366,height:900}}),page=await context.newPage(),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>new URL(r.request().url()).origin===f.origin?r.continue():r.abort());
 try{
  await page.goto(f.origin+'/agent.html');
  await page.waitForFunction(()=>document.body.dataset.agentAuth==='ready'&&document.querySelector('#task-list').getAttribute('aria-busy')==='false');
  const first=f.calls.slice(),initial=f.modules.slice();
  assert.equal(first.length,5);assert.equal(first.filter(c=>c.action==='ai_account_overview').length,1);
  const overview=first.find(c=>c.action==='ai_account_overview'),history=first.find(c=>c.action==='ai_account_history');
  if(optimized){
   assert.ok(history.start<overview.end,'history should overlap overview');
   assert.ok(!initial.some(m=>m.url.includes('/workflow-ui.mjs')),'closed optional panel must not load module');
   assert.ok(!initial.some(m=>m.url.includes('ai-task-shared.mjs?v=2')),'no duplicate helper load');
  }
  await page.locator('#workflow-panel > summary').click();
  await page.locator('#workflow-status').filter({hasText:'Bộ điều phối chưa bật'}).waitFor();
  assert.equal(f.modules.filter(m=>m.url.includes('/workflow-ui.mjs')).length,1);
  assert.equal(await page.locator('#workflow-panel .workflow-body').evaluate(n=>n.inert),false);
  await page.locator('#workflow-panel > summary').click();await page.locator('#workflow-panel > summary').click();
  assert.equal(f.modules.filter(m=>m.url.includes('/workflow-ui.mjs')).length,1);
  assert.equal(f.calls.filter(c=>!Object.hasOwn(responses,c.action)).length,0,'no mutation allowed');
  const agent={api_ms:elapsed(first),requests:first.length,module_requests:initial.length,module_bytes:initial.reduce((n,m)=>n+m.bytes,0)};
  // Separate page, active checkpoint refresh. The list and detail are independent.
  const h=await context.newPage();h.on('pageerror',e=>errors.push(e.message));
  await h.route('**/*',r=>new URL(r.request().url()).origin===f.origin?r.continue():r.abort());
  await h.goto(f.origin+'/harness.html?workflow='+wid);
  await h.locator('#hr-status').filter({hasText:'Đã đăng nhập · Các bước AI dùng Free Only.'}).waitFor();
  const start=f.calls.length;await h.locator('#hr-refresh').click();
  await h.waitForFunction(()=>!document.querySelector('#hr-refresh').disabled);
  // Wait for exactly the detail/list pair to finish, even if UI allows earlier interaction.
  let refresh;
  for(let i=0;i<50;i++){refresh=f.calls.slice(start).filter(c=>['ai_account_harness_get','ai_account_harness_list'].includes(c.action));if(refresh.length===2&&refresh.every(c=>Number.isFinite(c.end)))break;await delay(20)}
  assert.equal(refresh.length,2);assert.ok(refresh.every(c=>Number.isFinite(c.end)));
  if(optimized){const detail=refresh.find(c=>c.action==='ai_account_harness_get'),list=refresh.find(c=>c.action==='ai_account_harness_list');assert.ok(list.start<detail.end,'refresh list should overlap detail')}
  assert.deepEqual(errors,[]);
  return {agent,harness:{api_ms:elapsed(refresh),requests:refresh.length}};
 }finally{await context.close();await new Promise(r=>f.server.close(r))}
}
const browser=await chromium.launch({headless:true,...(process.env.OFFICE_CHROMIUM_PATH?{executablePath:process.env.OFFICE_CHROMIUM_PATH}:{channel:'msedge'})});
try{
 const baseline=process.env.OFFICE_BASELINE_PUBLIC;
 if(baseline){const before=[],after=[];for(let i=0;i<3;i++){before.push(await sample(browser,baseline,false));after.push(await sample(browser,candidateRoot,true))}console.log(JSON.stringify({fixture_rtt_ms:RTT,before,after}))}
 else console.log(JSON.stringify({fixture_rtt_ms:RTT,after:await sample(browser,candidateRoot,true)}));
}finally{await browser.close()}
