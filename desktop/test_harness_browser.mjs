import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {resolve,extname,sep,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {performance} from 'node:perf_hooks';
import {webkit,chromium} from 'playwright-core';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');

const mime={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp','.json':'application/json'};
const server=createServer(async(req,res)=>{try{const path=new URL(req.url,'http://localhost').pathname;if(path.startsWith('/api/')){res.writeHead(401,{'Content-Type':'application/json'});res.end('{"error":"fixture"}');return}const file=resolve(root,'.'+(path==='/'?'/index.html':path));if(!file.startsWith(root+sep))throw Error('invalid path');const data=await readFile(file);res.writeHead(200,{'Content-Type':mime[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const origin='http://127.0.0.1:'+server.address().port;
let browser;

try{
 browser=process.env.OFFICE_CHROMIUM_PATH?await chromium.launch({headless:true,executablePath:process.env.OFFICE_CHROMIUM_PATH,args:['--no-sandbox']}):await webkit.launch({headless:true});
 for(const viewport of [{width:320,height:568},{width:390,height:844},{width:844,height:390},{width:1440,height:900}]){
  const context=await browser.newContext({viewport});const page=await context.newPage(),errors=[];let executed=0,wf=null,backgroundEnabled=false,backgroundGrants=0,backgroundRequests=0,backgroundFailure=null,heldReply=false,holdRun=false,releaseRun,runStarted=false,nativeEnabled=true,assistedEnabled=true;
  page.on('pageerror',e=>errors.push(e.message));
  const owner='11111111-1111-1111-1111-111111111111',pid='33333333-3333-3333-3333-333333333333';
  const revisedText='Bản sửa 🧪\r\n\r\n12 người [S1].\u2028Chưa xuất bản.\r\n';
  const revisedSha=createHash('sha256').update(revisedText).digest('hex');
  const calls=[];let signInAgent=false,linkedRecovery=false,adviceEnabled=false,adviceExecuted=0,repairEnabled=false,repairSaved=0;
  let simulateBootstrap=false,peakReads=0,activeReads=0;
  const bootstrapReads=new Set(['ai_account_decision_status','list','ai_account_harness_list','ai_account_harness_get']);
  const waitForHarness=()=>page.locator('#hr-status').filter({hasText:'Đã đăng nhập · Các bước AI dùng Free Only.'}).waitFor();
  const cloudFixture=async route=>{
   const d=route.request().postDataJSON();calls.push(d);
   if((await route.request().headerValue('referer'))?.endsWith('/agent.html')){
    if(!signInAgent)return route.fulfill({status:401,contentType:'application/json',body:'{}'});
    const value=d.action==='status'?{user:{id:owner}}:d.action==='ai_account_status'?{freeOnly:true,enabled:false}:d.action==='ai_account_tasks'||d.action==='agent_list'?{tasks:[]}:{};
    return route.fulfill({json:value});
   }
   if(simulateBootstrap&&bootstrapReads.has(d.action)){
    peakReads=Math.max(peakReads,++activeReads);
    await new Promise(resolve=>setTimeout(resolve,80));
    activeReads--;
   }
   let value;
   const action=d.action.replace('ai_account_harness_','');
   if(d.action==='status')value={user:{id:owner}};
   else if(d.action==='list')value={projects:[{id:pid,topic:'Fixture project',revision:1}]};
   else if(d.action==='get')value={project:{id:pid,revision:1,topic:'Fixture project',sources:[{title:'Nguồn mẫu A'},{title:'Nguồn mẫu B'}]}};
   else if(d.action==='ai_account_decision_status')value={clefStatus:'approval_expired',clefEnabled:false};
   else if(action==='catalog')value={enabled:true,ncbi_evidence:nativeEnabled,assisted:assistedEnabled,recovery:linkedRecovery,tool_advice:adviceEnabled,role_context:true,tools:[{tool_id:'native_search',available:nativeEnabled},...(repairEnabled?[{tool_id:'evidence',available:true}]:[])],roles:['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'].map(agent_id=>({agent_id,tools:repairEnabled&&['sofia','kai'].includes(agent_id)?['knowledge','evidence']:['knowledge']}))};
   else if(action==='assisted_tool_advice_plan'){
    assert.equal(adviceEnabled,true);assert.equal(d.free,true);
    value={execution:false,nodes:[{id:'assisted_tool_advice',role:'atlas',kind:'model'}]};
   }
   else if(action==='assisted_plan'&&linkedRecovery){
    assert.equal(d.inputs.public_value,'dieu tra dan so');assert.equal(d.inputs.write_draft,true);
    value={missing:[],nodes:[
     {id:'native_search',role:'sofia',kind:'tool',tool:'native_search',parameters:{query:d.inputs.public_value,approved_public_value:d.inputs.public_value}},
     {id:'assisted_draft',role:'mia',kind:'model',deps:['native_search']},
     {id:'review',role:'eva',kind:'tool',tool:'review',deps:['assisted_draft']},
    ]};
   }
   else if(action==='assisted_plan'){assert.equal(d.free,true);assert.deepEqual(d.inputs.values,[2,4]);value={nodes:[{id:'statistics',role:'leo',kind:'tool',tool:'statistics',parameters:{values:[2,4]}}],missing:[]}}
   else if(action==='quality'){
    assert.equal(d.workflow_id,wf.workflow_id);
    if(d.review_id==='repair_final'){
     value={workflow_version:wf.version,review_id:'repair_final',draft_id:'repair_final',review_version:2,draft_version:2,
      quality:{draft_sha256:revisedSha,publication_approved:false,gates:[],issues:[]},evidence_packet:{items:[]}};
    }else{
    assert.equal(d.review_id,'review');
    value={workflow_version:wf.version,review_id:'review',quality:{gates:[{
     name:'Numerical Consistency',status:'WARNING',checked_scope:'Recorded numerical findings',
     not_checked:['Scientific interpretation'],issue_ids:['unknown-issue','issue-evidence','issue-evidence']
    }],issues:[{
     issue_id:'issue-evidence',paragraph_id:'p0001',severity:'WARNING',assigned_agent:'eva',reason:'wrong_number',line:1,
     evidence_references:['ev-1','S2','S3','missing']}]},evidence_packet:{items:[
     {evidence_id:'ev-1',source_id:'S1',title:'Đoạn đã lưu thứ nhất',excerpt:'Nguồn thứ nhất <em>literal</em>',excerpt_sha256:'a'},
     {evidence_id:'ev-2',source_id:'S2',title:'Đoạn đã lưu thứ hai',excerpt:'Nguồn thứ hai',excerpt_sha256:'b'},
     {evidence_id:'ev-3',source_id:'S3',title:'Đoạn thứ ba',excerpt:'Nguồn ba',excerpt_sha256:'c'},
     {evidence_id:'ev-4',source_id:'S3',title:'Đoạn thứ tư',excerpt:'Nguồn bốn',excerpt_sha256:'d'},
    ]}};
    }
   }
   else if(action==='delegate'){
    assert.equal(repairEnabled,true);assert.equal(d.expected_owner,owner);assert.equal(d.consent,true);assert.equal(d.free,true);
    assert.equal(d.workflow_id,wf.workflow_id);assert.equal(d.version,wf.version);
    assert.equal(d.sender,'eva');assert.equal(d.receiver,'sofia');assert.equal(d.source_task_id,'review');
    assert.equal(d.tool,'evidence');assert.deepEqual(d.parameters,{query:'dân số'});
    assert.equal(d.reason,'Rà soát bằng chứng · dòng 1');
    repairSaved++;wf.version++;wf.nodes.push({task_id:'repair_evidence',role:'sofia',kind:'tool',tool:'evidence',
     state:'queued',version:1,attempts:0,input:{deps:['review'],parameters:d.parameters},events:[]});
    wf.progress.total++;value={appended:true,receipt:{task_id:'repair_evidence',version:1}};
   }
   else if(action==='assisted_append'){
    assert.equal(d.consent,true);assert.equal(d.free,true);assert.equal(d.expected_owner,owner);assert.equal(d.reason,'Nguồn bổ sung');
    assert.deepEqual(d.inputs,{public_value:'nguon cong khai moi',project_query:'',values:[]});
    wf.revisions=[{version:1,reason:d.reason,task_id:'next'}];value={receipt:{version:1}};
   }
   else if(action==='assisted_observe'&&adviceEnabled){
    assert.equal(d.workflow_id,wf.workflow_id);assert.equal(adviceExecuted,1);
    value={next_action:'finish',observations:[{agent_id:'atlas',task_id:'assisted_tool_advice',category:'tool_suggestion_advisory_only'}],
           tool_suggestion:{schema:'office.harness-tool-advice.v1',status:'suggested',tool:'native_search',execution:false}};
   }
   else if(action==='assisted_observe'){assert.equal(d.workflow_id,wf.workflow_id);value={next_action:'finish',observations:[{task_id:'statistics',category:'computed_statistics'}]}}
   else if(action==='run_bounded'){assert.equal(d.consent,true);assert.equal(d.free,true);assert.equal(d.approvals[0].input_sha256,'a'.repeat(64));executed++;wf.nodes[0].state='completed';wf.nodes[0].attempts=1;wf.progress.completed=1;wf.state='completed';value={workflow:wf,reason:'batch_complete',receipts:[{task_id:'statistics',status:'completed'}]}}
   else if(action==='list')value={workflows:wf?[
    {workflow_id:wf.workflow_id,goal:wf.goal,control:wf.control,priority:wf.priority},
    {workflow_id:'55555555-5555-5555-5555-555555555555',goal:'Another saved workflow',control:'queued',priority:0},
   ]:[]};
   else if(action==='memory_list')value={memories:[]};
   else if(action==='create'&&adviceEnabled){
    assert.equal(d.execution_mode,'assisted');
    assert.deepEqual(d.nodes,[{id:'assisted_tool_advice',role:'atlas',kind:'model'}]);
    assert.equal(d.consent,true);
    wf={workflow_id:d.workflow_id,project_id:pid,project_revision:1,goal:d.goal,priority:0,control:'queued',version:1,
        state:'queued',execution_policy:{mode:'assisted'},progress:{completed:0,total:1},events:[],nodes:[
         {task_id:'assisted_tool_advice',role:'atlas',kind:'model',state:'queued',version:1,attempts:0,
          input:{id:'assisted_tool_advice',deps:[],priority:0,route:{primary:{provider:'Gemini',model:'fixture'}}},events:[]}
        ]};
    value={workflow:wf};
   }
   else if(action==='create'&&linkedRecovery){
    assert.equal(d.recovery_from,wf.workflow_id);assert.equal(d.execution_mode,'assisted');
    assert.equal(d.expected_owner,owner);assert.equal(d.consent,true);
    assert.equal(d.nodes[1].deps[0],'native_search');
    const recovery={parent_workflow_id:wf.workflow_id};
    wf={...wf,workflow_id:d.workflow_id,recovery,nodes:d.nodes.map(n=>({
     task_id:n.id,role:n.role,kind:n.kind,tool:n.tool,state:n.deps?.length?'waiting_dependency':'queued',
     version:1,attempts:0,input:{...n,deps:n.deps||[],priority:0},events:[],
    })),progress:{completed:0,total:3}};
    value={workflow:wf};
   }
   else if(action==='create'){assert.equal(d.expected_owner,owner);assert.equal(d.consent,true);assert.equal(d.execution_mode,d.goal==='Tính thống kê mô tả'?'assisted':undefined);wf={workflow_id:d.workflow_id,project_id:pid,project_revision:1,goal:d.goal,priority:0,control:'queued',version:1,state:'queued',progress:{completed:0,total:1},events:[],nodes:d.nodes.map(n=>({task_id:n.id,role:n.role,kind:n.kind,tool:n.tool,state:'queued',version:1,attempts:0,input:{...n,deps:[],priority:0},events:[]}))};value={workflow:wf}}
   else if(action==='preview'&&adviceEnabled){
    assert.equal(d.task_id,'assisted_tool_advice');assert.equal(adviceExecuted,0);
    wf.nodes[0].state='waiting_approval';wf.nodes[0].version=2;
    value={version:2,input_sha256:'a'.repeat(64),
           preview:{workflow_id:wf.workflow_id,task_id:d.task_id,payload:{free:true,task:wf.goal}}};
   }
   else if(action==='preview'){wf.nodes[0].state='waiting_approval';wf.nodes[0].version=2;value={version:2,input_sha256:'a'.repeat(64),preview:{workflow_id:wf.workflow_id,task_id:'statistics',parameters:wf.nodes[0].input.parameters,payload:null},...(backgroundEnabled?{background:{protocol:'office.harness-background.v1',job_version:wf.version}}:{})}}
   else if(action==='background_approve'){
    assert.equal(d.expected_owner,owner);assert.equal(d.consent,true);assert.equal(d.free,true);
    assert.equal(d.input_sha256,'a'.repeat(64));assert.equal(d.job_version,wf.version);
    assert.equal(d.task_id,wf.nodes[0].task_id);assert.equal(d.version,wf.nodes[0].version);
    backgroundRequests++;
    if(backgroundFailure)return route.fulfill({status:409,json:{error:backgroundFailure}});
    backgroundGrants++;wf.nodes[0].background_expires_at=1797189600;
    value={recorded:true,dispatched:false,expires_at:1797189600};
   }
   else if(action==='control'){assert.equal(d.version,wf.version);wf.control='cancelled';wf.state='cancelled';wf.version++;wf.nodes.forEach(n=>n.state='cancelled');value={controlled:true}}
   else if(action==='run_ready'&&adviceEnabled){
    assert.equal(d.approvals[0].task_id,'assisted_tool_advice');
    assert.equal(d.consent,true);assert.equal(d.free,true);
    adviceExecuted++;
    wf.nodes[0].state='completed';wf.nodes[0].result={text:'{"v":1,"tool":"native_search"}'};
    wf.state='completed';wf.progress.completed=1;value={workflow:wf};
   }
   else if(action==='run_ready'&&heldReply){value={workflow:wf,results:[{task_id:wf.nodes[0].task_id,status:'held',http_status:409,error:'Approve this exact current payload'}]}}
   else if(action==='run_ready'){runStarted=true;if(holdRun)await new Promise(r=>releaseRun=r);assert.equal(d.consent,true);assert.equal(d.free,true);assert.equal(d.approvals[0].input_sha256,'a'.repeat(64));executed++;wf.nodes[0].state=wf.control==='cancelled'?'cancelled':'completed';wf.nodes[0].result={scientific:{mean:3},llm_calls:0,ai_tokens:0};wf.state=wf.control==='cancelled'?'cancelled':'completed';wf.progress.completed=wf.control==='cancelled'?0:1;value={workflow:wf}}
   else if(action==='get')value={workflow:wf};else throw Error('Unexpected fixture action '+d.action);
   await route.fulfill({contentType:'application/json',body:JSON.stringify(value)});
  };
  if(viewport.width===1440){
   // Hold the synthetic session response until the initial toolbar has painted.
   let releaseStatus;
   const decision=new Promise(resolve=>{releaseStatus=resolve;});
   const deny=async route=>{await decision;return route.fulfill({status:401,json:{error:'Cần đăng nhập'}})};
   const measure=()=>page.locator('.harness-toolbar').evaluate(el=>{
    const nav=el.querySelector('.coordination-nav').getBoundingClientRect();
    const status=el.querySelector('.harness-status').getBoundingClientRect();
    return {x:status.left-nav.left,y:status.top-nav.bottom,navWidth:nav.width};
   });
   await page.route('**/api/cloud',deny);
   try{
    await page.goto(origin+'/harness.html');
    await page.locator('#hr-status').filter({hasText:'Đang kiểm tra phiên và cấu hình'}).waitFor();
    const pending=await measure();
    assert.equal(await page.locator('#hr-login').isVisible(),false);
    assert.equal(await page.locator('#hr-workspace').isVisible(),false);
    releaseStatus();
    await page.locator('#hr-login').waitFor();
    const denied=await measure();
    assert.ok(Math.abs(pending.x)<=1&&Math.abs(denied.x)<=1&&pending.y>=0,'session status must expand below the navigation without moving sideways');
    assert.ok(Math.abs(pending.y-denied.y)<=1&&Math.abs(pending.navWidth-denied.navWidth)<=1,'settling the session must not move the toolbar');
    assert.equal(await page.locator('#hr-workspace').isVisible(),false);
   }finally{releaseStatus();await page.unroute('**/api/cloud',deny);}
  }
  await page.route('**/api/cloud',cloudFixture);
  await page.goto(origin+'/agent.html');
  assert.equal(await page.locator('#plan-in-harness').isVisible(),false);
  signInAgent=true;await page.reload();
  const prompt=page.locator('#prompt'),handoff=page.getByRole('button',{name:'Lập quy trình nhiều bước'});
  await prompt.waitFor();assert.equal(await handoff.isEnabled(),false);
  assert.ok(await handoff.evaluate(el=>{
   const r=el.getBoundingClientRect(),form=el.closest('form').getBoundingClientRect();
   return r.height>=44&&r.left>=form.left&&r.right<=form.right+1;
  }),'Agent handoff button clipped or below touch size');
  await prompt.fill('x'.repeat(1501));await handoff.click();
  await page.locator('#plan-in-harness-status').filter({hasText:'1.500'}).waitFor();
  assert.equal((await prompt.inputValue()).length,1501);
  const goal='Soạn báo cáo riêng: ⟨số liệu & trích dẫn⟩';
  await prompt.fill(goal);await handoff.click();
  await page.locator('#hr-entry-note').waitFor();
  await waitForHarness();
  assert.equal(page.url(),origin+'/harness.html');
  assert.equal(await page.locator('#hr-goal').inputValue(),goal);
  assert.equal(await page.locator('#hr-template').inputValue(),'assisted');
  assert.equal(await page.locator('#hr-query').inputValue(),'');
  assert.equal(await page.locator('#hr-project').inputValue(),'');
  assert.equal(await page.locator('#hr-store-consent').isChecked(),false);
  const beforeResourceDetails=calls.length;
  await page.locator('#hr-free-runtime > summary').click();
  const infra=page.locator('#hr-free-runtime-rows');
  assert.equal(await infra.locator('li').count(),9);
  for(const [name,state] of [['Modal · 2 Browser Worker','Chưa nối vào Harness'],['Clef','Hết hạn phê duyệt'],['Appwrite','Chưa tích hợp'],['Fermyon','Chưa tích hợp']]){
   const row=infra.locator('li').filter({hasText:name});
   assert.equal(await row.locator('span').innerText(),state);
  }
  assert.match(await infra.innerText(),/Render Free.*Chưa bật cho tài khoản/s);
  assert.match(await infra.innerText(),/Modal Jeeves.*Không tự dùng trong Free Only/s);
  assert.equal(await infra.locator('button,a').count(),0);
  assert.equal(calls.length,beforeResourceDetails);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
  await page.locator('#hr-free-runtime > summary').click();
  assert.equal(await page.evaluate(()=>sessionStorage.getItem('office.harness-entry.v1')),null);
  assert.ok(calls.every(d=>!JSON.stringify(d).includes(goal)));
  assert.equal(calls.some(d=>/ai_account_run|harness_(create|step|run_ready|assisted_plan)$/.test(d.action)),false);
  await page.reload();
  await waitForHarness();assert.equal(await page.locator('#hr-goal').inputValue(),'');
  await page.evaluate(goal=>sessionStorage.setItem('office.harness-entry.v1',JSON.stringify({owner:'different-owner',goal,expires:Date.now()+60000})),goal);
  await page.reload();
  await waitForHarness();assert.equal(await page.locator('#hr-goal').inputValue(),'');
  assert.equal(await page.evaluate(()=>sessionStorage.getItem('office.harness-entry.v1')),null);
  await page.goto(origin+'/agent.html');
  const entry=page.getByRole('navigation',{name:'Công cụ điều phối AI'}).getByRole('link',{name:/Điều phối Harness/});
  await entry.click();await page.locator('#hr-workspace').waitFor({state:'visible'});
  assert.match(page.url(),/harness\.html$/);
  const plan=page.getByRole('button',{name:'Lập kế hoạch',exact:true});
  const follow=page.getByRole('button',{name:'Theo dõi',exact:true});
  const memoryPane=page.getByRole('button',{name:'Ghi nhớ',exact:true});
  assert.equal(await plan.getAttribute('aria-pressed'),'true');
  assert.equal(await page.locator('#hr-query').isVisible(),false);
  await memoryPane.click();assert.equal(await page.locator('#hr-memory-fields').isVisible(),false);
  await plan.click();
  if(process.env.HARNESS_SHOTS)await page.screenshot({path:process.env.HARNESS_SHOTS+'/plan-'+viewport.width+'.png'});
  await page.locator('#hr-project').selectOption(pid);
  await page.locator('#hr-project-note').filter({hasText:'2 nguồn đã lưu'}).waitFor();
  await page.locator('#hr-template').selectOption('knowledge');
  await page.locator('#hr-goal').fill('Verify source-scoped saved retrieval');
  await page.locator('#hr-query').fill('observations');
  await page.locator('#hr-knowledge-source').selectOption('S2');
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('source_ids'));
  assert.deepEqual(JSON.parse(await page.locator('#hr-plan').inputValue())[0].parameters,
   {query:'observations',source_ids:['S2']});
  await page.locator('#hr-knowledge-source').selectOption('');
  assert.deepEqual(JSON.parse(await page.locator('#hr-plan').inputValue()),[]);
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('observations'));
  assert.deepEqual(JSON.parse(await page.locator('#hr-plan').inputValue())[0].parameters,{query:'observations'});
  await page.locator('#hr-template').selectOption('statistics');
  assert.equal(await page.locator('#hr-knowledge-source').isVisible(),false);
  await page.locator('#hr-goal').fill('Verify explicit statistical plan');
  await page.locator('#hr-stat-method').selectOption('descriptive');
  await page.locator('#hr-values').fill('1, 2, 4');
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('include_variance'));
  assert.deepEqual(JSON.parse(await page.locator('#hr-plan').inputValue())[0].parameters,
   {include_variance:true,values:[1,2,4]});
  await page.locator('#hr-stat-method').selectOption('spearman');
  await page.locator('#hr-values').fill('1, 2, 2, 4');
  await page.locator('#hr-stat-second').fill('4, 1, 1, 3');
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('spearman'));
  const rankPlan=JSON.parse(await page.locator('#hr-plan').inputValue());
  assert.equal(rankPlan[0].role,'leo');
  assert.deepEqual(rankPlan[0].parameters,{method:'spearman',values:[1,2,2,4],paired_values:[4,1,1,3]});
  await page.locator('#hr-stat-method').selectOption('mann_whitney_u');
  await page.locator('#hr-values').fill('1, 2, 2');
  await page.locator('#hr-stat-second').fill('2, 3, 4, 5');
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('mann_whitney_u'));
  const mannWhitneyPlan=JSON.parse(await page.locator('#hr-plan').inputValue());
  assert.deepEqual(mannWhitneyPlan[0].parameters,{method:'mann_whitney_u',values:[1,2,2],paired_values:[2,3,4,5]});
  await page.locator('#hr-stat-method').selectOption('wilcoxon_signed_rank');
  await page.locator('#hr-values').fill('0, 0, 0, 0');
  await page.locator('#hr-stat-second').fill('0, 1, -1, 2');
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('wilcoxon_signed_rank'));
  const signedRankPlan=JSON.parse(await page.locator('#hr-plan').inputValue());
  assert.deepEqual(signedRankPlan[0].parameters,{method:'wilcoxon_signed_rank',values:[0,0,0,0],paired_values:[0,1,-1,2]});
  await page.locator('#hr-stat-method').selectOption('kruskal_wallis');
  const independentGroups=[[1,2,3,4,5],[6,7,8,9,10],[11,12,13,14,15]];
  await page.locator('#hr-stat-groups').fill(JSON.stringify(independentGroups));
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('kruskal_wallis'));
  const groupedRankPlan=JSON.parse(await page.locator('#hr-plan').inputValue());
  assert.deepEqual(groupedRankPlan[0].parameters,{method:'kruskal_wallis',groups:independentGroups});
  await page.locator('#hr-stat-method').selectOption('levene_median');
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('levene_median'));
  assert.deepEqual(JSON.parse(await page.locator('#hr-plan').inputValue())[0].parameters,
    {method:'levene_median',groups:independentGroups});
  await page.locator('#hr-stat-method').selectOption('normal_z_power_one_sample');
  assert.equal(await page.locator('#hr-power-fields').isVisible(),true);
  assert.equal(await page.locator('#hr-stat-values').isVisible(),false);
  await page.locator('#hr-planned-n').fill('25');
  await page.locator('#hr-planned-effect').fill('0.5');
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('normal_z_power_one_sample'));
  assert.deepEqual(JSON.parse(await page.locator('#hr-plan').inputValue())[0].parameters,
    {method:'normal_z_power_one_sample',planned_sample_size:25,standardized_effect:0.5,alpha:0.05});
  assert.equal(executed,0);
  await page.locator('#hr-stat-method').selectOption('descriptive');
  await page.locator('#hr-values').fill('1, 2, 3, 4, 5');
  await page.locator('#hr-project').selectOption(pid);await page.locator('#hr-project-note').filter({hasText:'Phiên bản 1'}).waitFor();await page.locator('#hr-goal').fill('Compute fixture values');await page.locator('#hr-suggest').click();await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('statistics'));
  assert.match(await page.locator('#hr-plan-summary').innerText(),/Leo · Tính thống kê/);
  assert.equal(await page.locator('#hr-plan').isVisible(),false);
  assert.equal(executed,0);assert.equal(await page.locator('#hr-create').isEnabled(),false);await page.locator('#hr-store-consent').check();await page.locator('#hr-create').click();await page.locator('#hr-nodes li').waitFor();assert.equal(await follow.getAttribute('aria-pressed'),'true');
  assert.equal(await page.locator('#hr-title-run').evaluate(e=>document.activeElement===e),true);
  assert.equal(await page.locator('#hr-run-consent').isVisible(),false);
  const roleContext=page.locator('#hr-role-context');
  assert.equal(await roleContext.isChecked(),false);
  await roleContext.check();await page.locator('#hr-batch').click();await page.locator('#hr-preview-box').waitFor({state:'visible'});
  assert.equal(calls.filter(x=>x.action==='ai_account_harness_preview').at(-1).role_context,true);
  await roleContext.uncheck();
  assert.equal(await page.locator('#hr-preview-box').isVisible(),false);
  assert.equal(executed,0);await page.locator('#hr-batch').click();await page.locator('#hr-preview-box').waitFor({state:'visible'});assert.equal(executed,0);assert.equal(await page.locator('#hr-run').isEnabled(),false);await page.locator('#hr-run-consent').check();await page.locator('#hr-run').click();await page.waitForFunction(()=>document.getElementById('hr-progress').textContent.includes('1/1'));assert.equal(executed,1);
  const readsStart=calls.length;
  simulateBootstrap=true;const bootStarted=performance.now();
  await page.goto(origin+'/harness.html?workflow='+wf.workflow_id);await waitForHarness();
  const bootMs=Math.round(performance.now()-bootStarted);simulateBootstrap=false;
  const bootCalls=calls.slice(readsStart);
  assert.equal(bootCalls.filter(d=>d.action==='ai_account_harness_get').length,1);
  const baseline=process.env.HARNESS_PERF_EXPECT_BASELINE==='1';
  assert.equal(peakReads,baseline?1:4,'independent initial reads in one wave');
  console.log('HARNESS_BOOTSTRAP_FIXTURE '+JSON.stringify({viewport:viewport.width,simulatedReadDelayMs:80,peakReads,bootMs}));
  assert.equal(await follow.getAttribute('aria-pressed'),'true');await page.waitForFunction(()=>document.getElementById('hr-progress').textContent.includes('1/1'));assert.equal(executed,1);
  assert.match(await page.locator('#hr-list option:checked').textContent(),/Đã ghi nhận kết quả/);
  assert.match(await page.locator('#hr-list option[value="55555555-5555-5555-5555-555555555555"]').textContent(),/· Đã lưu ·/);
  await page.getByRole('button',{name:'Xem checkpoint'}).click();
  assert.equal(await page.locator('#hr-result-heading').evaluate(e=>document.activeElement===e),true);
  assert.match(await page.locator('#hr-result-summary').innerText(),/Trung bình: 3/);
  const resultBox=page.locator('#hr-result-data');
  assert.equal(await resultBox.isVisible(),false,'technical result remains closed by default');
  await page.locator('#hr-result-detail > summary').click();
  assert.match(await resultBox.innerText(),/"mean": 3/);
  assert.ok(await resultBox.evaluate(el=>
   getComputedStyle(el).overflowY==='auto'&&['html','#hr-preview','#hr-result','#hr-result-data','#hr-events'].every(sel=>{
    const pane=document.querySelector(sel);
    return getComputedStyle(pane).scrollbarWidth==='none'||getComputedStyle(pane,'::-webkit-scrollbar').display==='none';
   })));
  if(viewport.width===1440){
   const original=await resultBox.textContent();
   // Layout-only fixture: exercise the existing focusable box with a long checkpoint.
   await resultBox.evaluate(el=>{el.textContent+='\n'+'Dòng kiểm tra cuộn.\n'.repeat(100)+'Dòng cuối';});
   await resultBox.evaluate(el=>{el.scrollIntoView({block:'center'});el.scrollTop=0;});
   const checkpoint=await resultBox.boundingBox();
   const outerBefore=await page.evaluate(()=>scrollY);
   assert.ok(outerBefore>100,'checkpoint fixture is below scrollable page content');
   await page.mouse.move(checkpoint.x+checkpoint.width/2,checkpoint.y+checkpoint.height/2);
   if(process.env.HARNESS_SHOTS)await page.screenshot({path:process.env.HARNESS_SHOTS+'/wheel-boundary-before.png'});
   await page.mouse.wheel(0,-180);
   await page.waitForFunction(y=>scrollY<y-100,outerBefore,{timeout:3000});
   if(process.env.HARNESS_SHOTS)await page.screenshot({path:process.env.HARNESS_SHOTS+'/wheel-boundary-after.png'});
   console.log('HARNESS_CHECKPOINT_WHEEL '+JSON.stringify({before:outerBefore,after:await page.evaluate(()=>scrollY)}));
   await resultBox.focus();
   await page.keyboard.press('PageDown');
   await page.waitForFunction(()=>document.querySelector('#hr-result-data').scrollTop>20);
   await resultBox.evaluate((el,value)=>{el.textContent=value;el.scrollTop=0;},original);
   console.log('HARNESS_CHECKPOINT_SCROLL PASS hidden tracks, native PageDown');
  }

  assert.equal(await page.locator('#hr-progress-bar').getAttribute('value'),'1');
  if(process.env.HARNESS_SHOTS)await page.screenshot({path:process.env.HARNESS_SHOTS+'/run-'+viewport.width+'.png'});
  await memoryPane.click();assert.match(await page.locator('#hr-memory-project').innerText(),/Fixture project/);
  assert.equal(await page.locator('#hr-memory-save').isEnabled(),false);
  await plan.click();
  // A second fixture request stays in flight while the same tab cancels it.
  await page.locator('#hr-project').selectOption(pid);await page.locator('#hr-goal').fill('Cancel held fixture');await page.locator('#hr-suggest').click();await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('statistics'));await page.locator('#hr-store-consent').check();await page.locator('#hr-create').click();await page.locator('#hr-batch:not([disabled])').waitFor();await page.locator('#hr-batch').click();await page.locator('#hr-preview-box').waitFor({state:'visible'});
  heldReply=true;const beforeHeld=executed;await page.locator('#hr-run-consent').check();await page.locator('#hr-run').click();
  await page.locator('#hr-status').filter({hasText:'Đã giữ 1 bước trước thực thi'}).waitFor();
  assert.equal(executed,beforeHeld);assert.match(await page.locator('#hr-result-summary').innerText(),/Bước chưa được gửi/);
  await page.locator('#hr-result-detail > summary').click();assert.match(await page.locator('#hr-result-data').innerText(),/Approve this exact current payload/);
  heldReply=false;await page.locator('#hr-batch').click();await page.locator('#hr-preview-box').waitFor({state:'visible'});holdRun=true;runStarted=false;await page.locator('#hr-run-consent').check();await page.locator('#hr-run').click();
  await page.locator('#hr-run:disabled').waitFor({state:'attached'});assert.equal(await page.locator('#hr-use-skills').isEnabled(),false);assert.equal(await page.locator('#hr-use-handoff').isEnabled(),false);assert.equal(await page.locator('#hr-cancel').isEnabled(),true,'cancel remains enabled during dispatch');await page.locator('#hr-cancel').click();await page.waitForFunction(()=>document.getElementById('hr-progress').textContent.includes('Đã dừng'));while(!runStarted)await new Promise(r=>setTimeout(r,5));releaseRun();await page.locator('#hr-refresh:not([disabled])').waitFor();assert.match(await page.locator('#hr-progress').innerText(),/Đã dừng/);
  // NCBI creates a tool plan only, with a separate fixed exact destination.
  await plan.click();
  await page.locator('#hr-template').selectOption('ncbi_evidence');
  assert.match(await page.locator('label[for=hr-query]').innerText(),/PMCID công khai/);
  await page.locator('#hr-query').fill('PMC9992853');
  await page.locator('#hr-suggest').click();
  await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('pmc_provider'));
  assert.deepEqual(JSON.parse(await page.locator('#hr-plan').inputValue()),[{id:'evidence',role:'sofia',kind:'tool',tool:'evidence',
    parameters:{pmcid:'PMC9992853',approved_public_value:'PMC9992853',pmc_provider:'ncbi',approved_destination:'pmc.ncbi.nlm.nih.gov'}}]);
  assert.equal(executed,2);
  assert.equal(await page.locator('#hr-store-consent').isChecked(),false);
  // Native plan creation and preview remain separate from explicit execution.
  await plan.click();await page.locator('#hr-template').selectOption('native_search');await page.locator('#hr-query').fill('example domain');await page.locator('#hr-goal').fill('Find a reviewed public example');await page.locator('#hr-suggest').click();await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('native_search'));const nativePlan=JSON.parse(await page.locator('#hr-plan').inputValue());assert.equal(nativePlan[0].role,'sofia');assert.deepEqual(nativePlan[0].parameters,{query:'example domain',approved_public_value:'example domain'});assert.equal(executed,2);nativeEnabled=false;await page.goto(origin+'/harness.html');await page.locator('#hr-workspace').waitFor({state:'visible'});assert.equal(await page.locator('#hr-template option[value=native_search]').evaluate(el=>el.disabled),true);assert.equal(await page.locator('#hr-template option[value=ncbi_evidence]').evaluate(el=>el.disabled),true);assert.equal(await page.locator('#hr-template').inputValue(),'statistics');assert.equal(executed,2);
  await page.locator('#hr-project').selectOption(pid);await page.locator('#hr-template').selectOption('assisted');await page.locator('#hr-goal').fill('Tính thống kê mô tả');await page.locator('#hr-assist-values').fill('2,4');await page.locator('#hr-suggest').click();await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('statistics'));assert.equal(executed,2);
  await page.locator('#hr-store-consent').check();await page.locator('#hr-create').click();await page.locator('#hr-offline-batch:not([disabled])').waitFor();await page.locator('#hr-offline-batch').click();await page.locator('#hr-run-offline').waitFor();assert.equal(await page.locator('#hr-run-offline').isEnabled(),false);assert.equal(executed,2);
  await page.locator('#hr-run-consent').check();await page.locator('#hr-run-offline').click();await page.waitForFunction(()=>document.getElementById('hr-progress').textContent.includes('1/1'));assert.equal(executed,3);
  await page.locator('#hr-assist-review').click();await page.locator('#hr-assist-note').filter({hasText:'Không đồng nghĩa'}).waitFor();assert.match(await page.locator('#hr-events').textContent(),/computed_statistics/);
  assert.match(await page.locator('#hr-observations').innerText(),/Đã tính thống kê/);
  await page.locator('#hr-revision-box summary').click();
  await page.locator('#hr-revision-public').fill('nguon cong khai moi');
  await page.locator('#hr-revision-reason').fill('Nguồn bổ sung');
  await page.locator('#hr-append').click();
  await page.locator('#hr-revisions').filter({hasText:'Nguồn bổ sung'}).waitFor();
  assert.equal(executed,3);
  // An expired plan clears only the stale preview. It cannot approve or run again.
  backgroundEnabled=true;
  async function prepareBackgroundFixture(goal,showPlan){
   if(showPlan)await plan.click();
   await page.locator('#hr-template').selectOption('statistics');
   await page.locator('#hr-goal').fill(goal);
   await page.locator('#hr-values').fill('3,4,5');await page.locator('#hr-suggest').click();
   await page.waitForFunction(()=>document.getElementById('hr-plan').value.includes('statistics'));
   await page.locator('#hr-store-consent').check();await page.locator('#hr-create').click();
   await page.locator('#hr-batch:not([disabled])').waitFor();await page.locator('#hr-batch').click();
   await page.locator('#hr-run-background').waitFor();
   assert.equal(await page.locator('#hr-run-background').isEnabled(),false);
  }
  await prepareBackgroundFixture('Expired background fixture',true);
  const expiredWorkflow=wf.workflow_id;
  await page.locator('#hr-run-consent').check();
  backgroundFailure='Workflow changed; preview again before background approval';
  await page.locator('#hr-run-background').click();
  await page.locator('#hr-status').filter({hasText:backgroundFailure}).waitFor();
  assert.equal(await page.locator('#hr-preview-box').isVisible(),true);
  backgroundFailure='Background approval deadline reached';
  await page.locator('#hr-run-background').click();
  await page.locator('#hr-status').filter({hasText:'Tạo kế hoạch mới nếu muốn chạy nền'}).waitFor({timeout:4000});
  assert.equal(await page.locator('#hr-preview-box').isVisible(),false);
  assert.equal(await page.locator('#hr-run-consent').isChecked(),false);
  assert.equal(wf.workflow_id,expiredWorkflow);
  assert.equal(backgroundRequests,2);assert.equal(backgroundGrants,0);assert.equal(executed,3);
  // A separately created and exactly confirmed plan still queues without running in the tab.
  backgroundFailure=null;
  await prepareBackgroundFixture('Background statistics fixture',true);
  assert.notEqual(wf.workflow_id,expiredWorkflow);
  await page.locator('#hr-run-consent').check();await page.locator('#hr-run-background').click();
  await page.locator('#hr-nodes').filter({hasText:'Đã duyệt · chờ chạy nền'}).waitFor();
  assert.equal(backgroundGrants,1);assert.equal(executed,3);
  const deadline=page.locator('.hr-background-deadline');
  assert.match(await deadline.innerText(),/Hạn này không dừng bước đã bắt đầu/);
  assert.equal(await deadline.locator('time').getAttribute('datetime'),new Date(1797189600*1000).toISOString());
  wf.nodes[0]={...wf.nodes[0],state:'computing',version:3,events:[{state:'computing',dispatch:'background'}]};
  await page.locator('#hr-refresh').click();
  await page.locator('#hr-nodes').filter({hasText:'Đã nhận bước chạy nền'}).waitFor();
  assert.equal(await deadline.count(),0);
  const modelNode={...wf.nodes[0],kind:'model',tool:null,role:'mia',state:'writing',version:4,
   events:[{state:'writing',dispatch:'background',claim_version:4}]};
  wf.nodes[0]=modelNode;
  const pill=page.locator('#hr-nodes .hr-pill');
  await page.locator('#hr-refresh').click();
  await pill.filter({hasText:'Đã nhận bước chạy nền · Đang tạo bản nháp'}).waitFor();
  assert.equal(await deadline.count(),0);
  // A later foreground attempt must not inherit a historical background event.
  wf.nodes[0]={...modelNode,version:5,events:[...modelNode.events,{state:'writing'}]};
  await page.locator('#hr-refresh').click();
  await pill.filter({hasText:/^Đang tạo bản nháp$/}).waitFor();
  assert.equal(backgroundGrants,1);assert.equal(executed,3);
  backgroundEnabled=false;
  // Empty search results must not offer a runnable model step or copy a public query.
  linkedRecovery=true;nativeEnabled=true;
  wf={...wf,goal:'Tìm nguồn cho bài về dân số',control:'queued',state:'queued',
   execution_policy:{mode:'assisted'},progress:{completed:1,total:3},nodes:[
    {task_id:'native_search',role:'sofia',kind:'tool',tool:'native_search',state:'completed',attempts:1,input:{id:'native_search',deps:[]},events:[],result:{native_search:{packet:{sources:[]}}}},
    {task_id:'assisted_draft',role:'mia',kind:'model',state:'waiting_dependency',attempts:0,input:{id:'assisted_draft',deps:['native_search']},events:[]},
    {task_id:'review',role:'eva',kind:'tool',tool:'review',state:'waiting_dependency',attempts:0,input:{id:'review',deps:['assisted_draft']},events:[]},
   ]};
  await page.goto(origin+'/harness.html?workflow='+wf.workflow_id);
  const held=page.locator('#hr-nodes li').filter({hasText:'Chờ trích đoạn phù hợp'});
  await waitForHarness();await held.waitFor();assert.equal(await held.getByRole('button',{name:'Xem dữ liệu bước'}).isEnabled(),false);
  const beforeRecovery=calls.length;
  await held.getByRole('button',{name:'Tạo kế hoạch với truy vấn khác'}).click();
  assert.equal(await page.locator('#hr-goal').inputValue(),wf.goal);
  assert.equal(await page.locator('#hr-query').inputValue(),'');
  assert.equal(await page.locator('#hr-store-consent').isChecked(),false);
  assert.equal(await page.locator('#hr-create').isEnabled(),false);
  assert.equal(calls.length,beforeRecovery);
  const originalID=wf.workflow_id;
  await page.locator('#hr-query').fill('dieu tra dan so');await page.locator('#hr-suggest').click();
  await page.locator('#hr-plan-summary li').last().waitFor();
  await page.locator('#hr-store-consent').check();await page.locator('#hr-create').click();
  const backlink=page.getByRole('link',{name:/Xem workflow gốc/});await backlink.waitFor();
  assert.equal(await backlink.getAttribute('href'),'./harness.html?workflow='+originalID);
  assert.equal(await page.locator('#hr-run-consent').isVisible(),false);assert.equal(executed,3);
  linkedRecovery=false;
  // Opening Eva's saved review only renders it; no inferred approval or dispatch.
  const [native,draft,review]=wf.nodes;
  native.result={native_search:{schema:'office.harness-native.v1',packet:{schema:'office.web-evidence.v1',
   sources:Array.from({length:5},(_,i)=>({evidence_id:'web-'+'a'.repeat(24)+'-'+i,
    title:'Nguồn '+(i+1),excerpt:'Đoạn nguồn '+(i+1)+' <em>literal</em>',verification:'retrieved_not_fact_verified',
    url:i===0?'javascript:alert(1)':'https://example.org/source-'+i}))}}};
  Object.assign(draft,{state:'completed',attempts:1,result:{text:'25 người [S1].'}});
  Object.assign(review,{state:'completed',attempts:1,result:{scientific:{
   citation_audit:{warning_lines:0,warnings:[]},numeric_trace:{items:[
    {line:1,value:'25',status:'numeric_context_requires_review',context_warnings:['different_explicit_unit'],
     matches:[{source_id:'S1',text:'25 years <em>literal</em>'}]},
   ]},
  }}});
  wf={...wf,state:'completed',control:'completed',progress:{completed:3,total:3},
   nodes:[review,draft,{...native,state:'completed',events:[{state:'completed',timestamp:1797300000}]}]};
  await page.goto(origin+'/harness.html?workflow='+wf.workflow_id);
  await waitForHarness();await page.locator('#hr-nodes li').filter({hasText:'Eva'}).waitFor();
  const displayed=await page.locator('#hr-nodes > li .hr-step-detail strong').allTextContents();
  assert.deepEqual(displayed.map(line=>line.split(' · ')[0]),['Sofia','Mia','Eva']);
  assert.match(await page.locator('#hr-nodes > li').nth(1).textContent(),/Sau Bước 01/);
  assert.match(await page.locator('#hr-nodes > li').nth(2).textContent(),/Sau Bước 02/);
  assert.match(await page.locator('#hr-timeline .hr-event').first().textContent(),/Bước 01/);
  const beforeReading=calls.length;
  await page.locator('#hr-nodes li').filter({hasText:'Sofia'}).getByRole('button',{name:'Xem checkpoint'}).click();
  const excerpts=page.locator('#hr-saved-excerpts');
  await excerpts.getByText('Nguồn 1',{exact:true}).waitFor();
  assert.equal(await excerpts.locator('summary').count(),4);
  assert.equal(await excerpts.locator('blockquote').first().isVisible(),false);
  await excerpts.getByText('Nguồn 1',{exact:true}).click();
  assert.match(await excerpts.locator('blockquote').first().innerText(),/<em>literal<\/em>/);
  assert.equal(await excerpts.locator('details').first().locator('a').count(),0);
  assert.equal(await excerpts.locator('em').count(),0);
  await excerpts.getByRole('button',{name:'Trang sau'}).press('Enter');
  await excerpts.getByText('Nguồn 5',{exact:true}).waitFor();
  await excerpts.getByText('Nguồn 5',{exact:true}).click();
  assert.equal(await excerpts.getByRole('link',{name:'Mở trang gốc'}).getAttribute('href'),'https://example.org/source-4');
  assert.equal(await excerpts.getByRole('button',{name:'Trang sau'}).isDisabled(),true);
  if(process.env.HARNESS_SHOTS)await excerpts.screenshot({path:process.env.HARNESS_SHOTS+'/sources-'+viewport.width+'.png'});
  await page.locator('#hr-nodes li').filter({hasText:'Eva'}).getByRole('button',{name:'Xem checkpoint'}).click();
  const reviewPanel=page.locator('#hr-citation-review');
  assert.equal(await excerpts.isVisible(),false);
  assert.equal(await excerpts.locator('blockquote').count(),0);
  await reviewPanel.getByRole('heading',{name:'Kết quả đối chiếu của Eva'}).waitFor();
  assert.match(await reviewPanel.textContent(),/Dòng 1.*khác đơn vị/);
  const repairPanel=reviewPanel.locator('.harness-repair-triage');
  await repairPanel.getByText('Việc cần rà soát theo nhân sự',{exact:true}).waitFor();
  await repairPanel.getByText('Xem phân công đề xuất (1 nhóm)',{exact:true}).click();
  await repairPanel.getByText('Eva · Đối chiếu số liệu với nguồn',{exact:true}).waitFor();
  assert.match(await repairPanel.innerText(),/Dòng cần xem: 1/);
  assert.match(await repairPanel.innerText(),/chưa cấp quyền chạy, chưa sửa bản thảo/);
  assert.equal(calls.length,beforeReading);
  assert.equal(await reviewPanel.locator('blockquote').textContent(),'25 years <em>literal</em>');
  assert.equal(await reviewPanel.locator('em').count(),0);
  assert.equal(await resultBox.isVisible(),false);
  assert.equal(await page.locator('#hr-result').isVisible(),false);
  assert.match(await page.locator('#hr-result-heading').innerText(),/Eva/);
  assert.match(await page.locator('#hr-result-summary').innerText(),/Bản nháp vẫn cần người duyệt/);
  if(process.env.HARNESS_SHOTS)await page.locator('.harness-result-desk').screenshot({path:process.env.HARNESS_SHOTS+'/review-'+viewport.width+'.png'});
  await reviewPanel.getByText('Đối chiếu số liệu (1 mục cần xem)',{exact:true}).click();
  await reviewPanel.getByText('25 years <em>literal</em>',{exact:true}).waitFor();
  await page.locator('#hr-result-detail > summary').click();
  assert.match(await resultBox.innerText(),/numeric_context_requires_review/);
  await page.locator('#hr-nodes li').filter({hasText:'Mia'}).getByRole('button',{name:'Xem checkpoint'}).click();
  assert.equal(await page.locator('#hr-result-detail').isVisible(),false);
  assert.equal(await resultBox.textContent(),'');
  assert.equal(await page.locator('#hr-result').innerText(),'25 người [S1].');
  await reviewPanel.getByRole('heading',{name:'Đối chiếu trích dẫn trước khi duyệt'}).waitFor();
  assert.equal(calls.length,beforeReading);
  // A completed workflow has no writable repair action. A queued workflow
  // with an actual source warning can append exactly one explicit local step.
  repairEnabled=true;wf={...wf,control:'queued',state:'queued',version:wf.version+1};
  review.result.scientific.citation_audit={warning_lines:1,warnings:[{line:1,reasons:['numeric_line_without_source_id']}]};
  await page.goto(origin+'/harness.html?workflow='+wf.workflow_id);await waitForHarness();
  await page.locator('#hr-nodes li').filter({hasText:'Eva'}).getByRole('button',{name:'Xem checkpoint'}).click();
  await page.getByRole('button',{name:'Mở bảy cổng chất lượng',exact:true}).click();
  const quality=page.getByRole('heading',{name:'Bảy cổng chất lượng'}).locator('..');
  const beforeGateJump=calls.length;
  await quality.getByRole('button',{name:'Đến vấn đề',exact:true}).press('Enter');
  const issue=quality.locator('input[value="issue-evidence"]');
  assert.equal(await issue.evaluate(el=>document.activeElement===el&&!el.checked),true);
  assert.equal(calls.length,beforeGateJump);
  const references=quality.getByText('Bằng chứng liên quan (4)',{exact:true});
  await references.click();
  const beforeEvidenceOpen=calls.length;
  await quality.getByRole('button',{name:'Mở đoạn trích ev-1'}).press('Enter');
  const firstSource=quality.getByText('Đoạn đã lưu thứ nhất',{exact:true});
  assert.equal(await firstSource.evaluate(node=>node.parentElement.open&&document.activeElement===node),true);
  assert.equal(await quality.getByText('Nguồn thứ nhất <em>literal</em>',{exact:true}).isVisible(),true);
  assert.equal(await quality.locator('pre em').count(),0);
  await quality.getByRole('button',{name:'Mở đoạn trích S2'}).click();
  assert.equal(await quality.getByText('Nguồn thứ hai',{exact:true}).isVisible(),true);
  for(const ref of ['S3','missing']){
   assert.equal(await quality.getByRole('button',{name:'Mở đoạn trích '+ref}).count(),0);
   assert.equal(await quality.getByText(ref+' · không xác định được một đoạn trích đã lưu',{exact:true}).isVisible(),true);
  }
  assert.equal(await quality.locator('input:checked').count(),0);
  assert.equal(await quality.getByRole('button',{name:'Lưu bước sửa vào Harness'}).isDisabled(),true);
  assert.equal(calls.length,beforeEvidenceOpen);
  const repair=page.locator('.harness-repair-triage');await repair.getByText('Xem phân công đề xuất (2 nhóm)',{exact:true}).click();
  const readCount=calls.length;await repair.getByText('Thêm bước tra cứu nội bộ',{exact:true}).click();
  const field=repair.getByRole('searchbox');await field.fill('dân số');
  assert.equal(calls.length,readCount);assert.equal(repairSaved,0);
  await repair.getByRole('button',{name:'Lưu bước bổ sung · chưa chạy'}).click();
  await page.locator('#hr-status').filter({hasText:'Đã lưu bước tra cứu nội bộ cho Sofia'}).waitFor();
  assert.equal(repairSaved,1);assert.equal(executed,3);
  assert.equal(calls.slice(readCount).filter(d=>d.action==='ai_account_harness_delegate').length,1);
  assert.equal(calls.slice(readCount).some(d=>/harness_(step|run_ready|run_bounded|preview)$/.test(d.action)),false);
  assert.equal(wf.nodes.at(-1).attempts,0);
  wf={...wf,version:wf.version+1,nodes:[...wf.nodes,{task_id:'repair_final',role:'emma',kind:'model',tool:'model',
   state:'completed',version:2,attempts:1,input:{deps:['assisted_draft','review'],parameters:{},
    repair:{paragraphs:[{paragraph_id:'p0002',text:'25 người [S1].'}]}},
   result:{text:revisedText,revision:{result_draft_sha256:revisedSha,unselected_content_preserved:true}},events:[]}]};
  await page.goto(origin+'/harness.html?workflow='+wf.workflow_id);await waitForHarness();
  await page.locator('#hr-nodes li').filter({hasText:'Emma'}).getByRole('button',{name:'Xem checkpoint'}).click();
  const draftDownload=page.getByRole('button',{name:'Tải Markdown (.md)',exact:true});
  assert.equal(await draftDownload.count(),0);
  await page.getByRole('button',{name:'Mở bảy cổng chất lượng',exact:true}).click();
  await draftDownload.waitFor();
  assert.equal(await draftDownload.isDisabled(),true);
  const beforeLocalDownload=calls.length;
  await page.getByLabel('Tôi đã xem bản sửa và muốn tải bản nháp.').check();
  const [revisedFile]=await Promise.all([page.waitForEvent('download'),draftDownload.click()]);
  assert.equal(revisedFile.suggestedFilename(),'manuscript-revised-draft.md');
  assert.equal(await readFile(await revisedFile.path(),'utf8'),revisedText);
  assert.equal(await draftDownload.isDisabled(),true);
  assert.equal(calls.length,beforeLocalDownload);
  await page.locator('#hr-nodes li').filter({hasText:'Eva'}).getByRole('button',{name:'Xem checkpoint'}).click();
  assert.equal(await draftDownload.count(),0);
  for(const mode of ['paused','cancelled','expired']){
   wf={...wf,version:wf.version+1,control:mode==='expired'?'queued':mode,state:mode==='expired'?'completed':mode,
    execution_policy:{...wf.execution_policy,expired:mode==='expired'}};
   await page.goto(origin+'/harness.html?workflow='+wf.workflow_id);await waitForHarness();
   await page.locator('#hr-nodes li').filter({hasText:'Emma'}).getByRole('button',{name:'Xem checkpoint'}).click();
   const readCount=calls.length;
   await page.getByRole('button',{name:'Mở bảy cổng chất lượng',exact:true}).click();
   await page.getByText('Chỉ đọc. Workflow không nhận bước sửa mới; kết quả đã lưu vẫn xem được.',{exact:true}).waitFor();
   assert.equal(await page.getByRole('button',{name:'Lưu bước sửa vào Harness'}).count(),0);
   assert.equal(await draftDownload.isDisabled(),true);
   await page.getByLabel('Tôi đã xem bản sửa và muốn tải bản nháp.').check();
   const [archivedFile]=await Promise.all([page.waitForEvent('download'),draftDownload.click()]);
   assert.equal(await readFile(await archivedFile.path(),'utf8'),revisedText);
   assert.deepEqual(calls.slice(readCount).map(d=>d.action),['ai_account_harness_quality']);
   assert.equal(await draftDownload.isDisabled(),true);
  }
  repairEnabled=false;
  // This is one distinct approval for a model suggestion, not for the suggested tool.
  adviceEnabled=true;
  await page.goto(origin+'/harness.html');await waitForHarness();
  await page.locator('#hr-project').selectOption(pid);
  await page.locator('#hr-project-note').filter({hasText:'Phiên bản 1'}).waitFor();
  await page.locator('#hr-template').selectOption('assisted_tool_advice');
  await page.locator('#hr-goal').fill('Tìm một nguồn dân số có thể đối chiếu');
  await page.locator('#hr-suggest').click();await page.locator('#hr-plan-summary li').last().waitFor();
  assert.equal(adviceExecuted,0);assert.equal(await page.locator('#hr-create').isEnabled(),false);
  await page.locator('#hr-store-consent').check();await page.locator('#hr-create').click();
  await page.locator('#hr-batch:not([disabled])').waitFor();
  await page.locator('#hr-batch').click();await page.locator('#hr-preview-box').waitFor();
  assert.equal(adviceExecuted,0);assert.equal(await page.locator('#hr-run').isEnabled(),false);
  await page.locator('#hr-run-consent').check();await page.locator('#hr-run').click();
  await page.locator('#hr-assist-review:not([disabled])').waitFor();
  assert.equal(adviceExecuted,1);assert.equal(await page.locator('#hr-revision-box').isVisible(),false);
  await page.locator('#hr-assist-review').click();
  await page.locator('#hr-tool-advice-summary').filter({hasText:'Đề xuất: Tìm nguồn'}).waitFor();
  await page.locator('#hr-assist-review:not([disabled])').waitFor();
  const beforeAdviceDraft=calls.length;
  await page.locator('#hr-tool-advice-use').click();
  assert.equal(await page.locator('#hr-template').inputValue(),'native_search');
  assert.equal(await page.locator('#hr-query').inputValue(),'');
  assert.equal(await page.locator('#hr-store-consent').isChecked(),false);
  assert.equal(await page.locator('#hr-create').isEnabled(),false);
  assert.equal(calls.length,beforeAdviceDraft);
  assert.equal(executed,3);assert.equal(adviceExecuted,1);
  adviceEnabled=false;
  if(viewport.width===1440&&!process.env.HARNESS_PERF_EXPECT_BASELINE){
   // Simulate an already-running checkpoint recovered on reload. Advance
   // the browser clock, not a real timer or any live execution.
   await page.clock.install();
   wf={...wf,state:'analyzing',progress:{completed:0,total:1},
     nodes:[{task_id:'statistics',role:'leo',kind:'tool',tool:'statistics',state:'computing',version:7,attempts:1,
       input:{id:'statistics',deps:[],priority:0},events:[]}]};
   await page.goto(origin+'/harness.html?workflow='+wf.workflow_id);await waitForHarness();
   await page.locator('#hr-nodes li').first().evaluate(el=>el.dataset.pollFixture='stable');
   const pollCalls=calls.length;
   const pollResponse=page.waitForResponse(r=>r.url().endsWith('/api/cloud')&&r.request().postDataJSON()?.action==='ai_account_harness_get');
   await page.clock.fastForward(31000);await pollResponse;
   // Fence the completed poll by waiting for the response; state and version
   // have not changed, so the same existing row still represents the read.
   await page.waitForFunction(()=>document.querySelector('#hr-nodes li')?.dataset.pollFixture==='stable');
   assert.deepEqual(calls.slice(pollCalls).map(d=>d.action),['ai_account_harness_get']);
   await plan.click();const backgroundCalls=calls.length;
   await page.clock.fastForward(61000);assert.equal(calls.length,backgroundCalls);
   await follow.click();
   const hide=hidden=>page.evaluate(value=>{
    Object.defineProperty(document,'hidden',{configurable:true,value});
    document.dispatchEvent(new Event('visibilitychange'));
   },hidden);
   await hide(true);
   wf.nodes[0].version++;wf.nodes[0].state='completed';wf.progress.completed=1;wf.state='completed';
   await page.clock.fastForward(61000);assert.equal(calls.length,backgroundCalls);
   await hide(false);
   await page.clock.fastForward(100);
   await page.locator('#hr-progress').filter({hasText:'1/1'}).waitFor();
   assert.deepEqual(calls.slice(backgroundCalls).map(d=>d.action),['ai_account_harness_get']);
   assert.equal(await page.locator('#hr-nodes li').first().getAttribute('data-poll-fixture'),null);
   const afterCompletion=calls.length;
   await hide(true);await hide(false);
   await page.clock.fastForward(61000);
   assert.equal(calls.length,afterCompletion);
   await page.evaluate(()=>{delete document.hidden});
   assert.equal(executed,3);assert.equal(adviceExecuted,1);
   console.log('HARNESS_POLL_FIXTURE '+JSON.stringify({backgroundReads:0,activeReadsPerTick:1,readsOnReturn:1,completedReadsOnReturn:0,workflowListReadsPerTick:0,noReplay:true}));
   // A fresh browser context has no tab storage, clock, or prior approval.
   // Opening the completed checkpoint must use only reads, not replay a step.
   const secondContext=await browser.newContext({viewport});
   try{
    const second=await secondContext.newPage(),secondErrors=[];
    second.on('pageerror',e=>secondErrors.push(e.message));
    const checkpointUrl=origin+'/harness.html?workflow='+wf.workflow_id;
    const signedOutCalls=[];
    let signedIn=false;
    await second.route('**/api/cloud',route=>{
     if(signedIn)return cloudFixture(route);
     signedOutCalls.push(route.request().postDataJSON());
     return route.fulfill({json:{user:null}});
    });
    await second.goto(checkpointUrl);
    await second.locator('#hr-login').waitFor({state:'visible'});
    assert.deepEqual(signedOutCalls,[{action:'status',expected_owner:null}]);
    assert.equal(await second.locator('#hr-workspace').isVisible(),false);
    signedIn=true;
    const reopenedCalls=calls.length;
    await second.reload();
    await second.locator('#hr-status').filter({hasText:'Đã đăng nhập · Các bước AI dùng Free Only.'}).waitFor();
    await second.locator('#hr-progress').filter({hasText:'1/1 bước'}).waitFor();
    assert.equal(await second.locator('#hr-run-consent').isChecked(),false);
    assert.equal(await second.locator('#hr-run-background').isVisible(),false);
    const restored=calls.slice(reopenedCalls);
    const reads=new Set(['status','ai_account_harness_catalog','ai_account_decision_status','list','ai_account_harness_list','ai_account_harness_get','get','ai_account_harness_memory_list']);
    assert.ok(restored.every(d=>reads.has(d.action)));
    assert.deepEqual(restored.filter(d=>d.action==='ai_account_harness_get').map(d=>[d.expected_owner,d.workflow_id]),[[owner,wf.workflow_id]]);
    assert.equal(executed,3);
    assert.equal(adviceExecuted,1);
    assert.deepEqual(secondErrors,[]);
    console.log('HARNESS_FRESH_CONTEXT_FIXTURE PASS · checkpoint read once, no approval reuse or replay');
   }finally{await secondContext.close()}

  }
  // A saved in-stream failure is a read-only diagnostic even though headers were HTTP 200.
  if(!process.env.HARNESS_PERF_EXPECT_BASELINE){
   wf={...wf,state:'retryable_error',control:'queued',progress:{completed:0,total:1},
    nodes:[{task_id:'draft',role:'mia',kind:'model',state:'retryable_error',version:4,attempts:1,error_code:'stream_error',
     input:{id:'draft',deps:[],priority:0,route:{primary:{provider:'Google Gemini',model:'fixture'}}},events:[],
     result:{diagnostic:{provider:'Google Gemini',code:'stream_error',http_status:200,stream_error_http_code:503,stream_error_status:'UNAVAILABLE'}}}]};
   const beforeStream=executed;
   await page.goto(origin+'/harness.html?workflow='+wf.workflow_id);await waitForHarness();
   await page.locator('#hr-nodes').getByRole('button',{name:'Xem checkpoint'}).click();
   assert.match(await page.locator('#hr-result-summary').innerText(),/HTTP 200 chỉ xác nhận đã mở luồng/);
   assert.match(await page.locator('#hr-result-summary').innerText(),/HTTP 503 · UNAVAILABLE/);
   assert.match(await page.locator('#hr-result-summary').innerText(),/không tự gửi lại/);
   assert.equal(await page.locator('#hr-result-data').isVisible(),false);
   assert.equal(await page.locator('#hr-nodes').getByRole('button',{name:'Xem dữ liệu bước'}).isEnabled(),false);
   assert.equal(executed,beforeStream);assert.equal(adviceExecuted,1);
  }
  if(viewport.width===1440&&!process.env.HARNESS_PERF_EXPECT_BASELINE){
   const content='Đoạn đã lưu [S1].\r\n\tNhãn bản nháp.\n';
   const publication={operation:'publication',filename:'manuscript-draft.md',format:'markdown',content,
    sha256:createHash('sha256').update(content).digest('hex')};
   const step={task_id:'export',role:'iris',kind:'tool',tool:'publication',state:'completed',version:8,attempts:1,
    input:{id:'export',deps:[],priority:0},events:[],result:{scientific:{...publication,content:content+'changed'}}};
   wf={...wf,state:'completed',control:'queued',progress:{completed:1,total:1},nodes:[step]};
   await page.goto(origin+'/harness.html?workflow='+wf.workflow_id);await waitForHarness();
   await page.locator('#hr-nodes').getByRole('button',{name:'Xem checkpoint'}).click();
   const dl=page.locator('#hr-download');
   let downloads=0;page.on('download',()=>downloads++);
   await dl.click();
   await page.locator('#hr-status').filter({hasText:'Tệp không khớp mã kiểm tra'}).waitFor();
   assert.equal(downloads,0);
   step.version++;step.result={scientific:publication};wf.version++;
   await page.reload();await waitForHarness();
   await page.locator('#hr-nodes').getByRole('button',{name:'Xem checkpoint'}).click();
   const [file]=await Promise.all([page.waitForEvent('download'),dl.click()]);
   assert.equal(file.suggestedFilename(),publication.filename);
   assert.deepEqual(await readFile(await file.path()),Buffer.from(content));
   assert.equal(downloads,1);assert.equal(executed,3);assert.equal(adviceExecuted,1);
  }
  assistedEnabled=false;await page.goto(origin+'/harness.html');await waitForHarness();assert.equal(await page.locator('#hr-template option[value=assisted]').evaluate(el=>el.disabled),true);assert.equal(await page.locator('#hr-offline-batch').isVisible(),false);assert.equal(executed,3);
  for(const pane of [plan,follow,memoryPane]){
   await pane.click();
   const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2);
   assert.equal(overflow,false,'horizontal overflow '+viewport.width+' '+await pane.innerText());
  }assert.deepEqual(errors,[]);console.log('HARNESS_BROWSER_FIXTURE PASS '+JSON.stringify(viewport));await context.close();
 }
}finally{await browser?.close();server.close()}
